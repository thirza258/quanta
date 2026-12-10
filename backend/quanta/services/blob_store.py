"""Where the data lab keeps bytes: two small interfaces over the local storage volume.

- **Blobs** (`BlobStore`): immutable, content-addressed bytes named by their SHA-256.
  Dataset versions (a store's raw bars, a snapshot, the simulator's imported bars) are
  kept here. `LocalBlobStore` is M1's dataset store, `STORAGE/datasets/<sha[:2]>/<sha>`,
  reached through `services/artifacts.py`, whose functions keep working unchanged.
- **Scratch** (`ScratchStore`): mutable working files grouped in areas, one area per
  ingestion job (`STORAGE/ingestion/<job id>/`): the staged source, the staged pages and
  the dead letters. An area is removed with its job.

An object store can replace either by implementing the same methods. `local_path` is the
one local-filesystem assumption: DuckDB reads a blob from a path, so an object store
would download the blob to a private temporary file there.

**Collection.** A blob is deleted only when no dataset version names it
(`datasets.collect`). Registering a version writes its blob and then commits the version
row; collecting checks the rows and then deletes the blob. Both run inside `guard()`, a
lock held across threads and processes on this volume, so a collection never deletes a
blob between another registration's write and its commit.
"""

from __future__ import annotations

import fcntl
import os
import re
import shutil
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol

from quanta.core.config import STORAGE
from quanta.services import artifacts

AREA = re.compile(r"[0-9a-f-]{8,64}")
NAME = re.compile(r"[A-Za-z0-9._-]{1,80}")


class BlobStore(Protocol):
    def put(self, data: bytes) -> str: ...

    def get(self, sha256: str) -> bytes: ...

    def exists(self, sha256: str) -> bool: ...

    def size(self, sha256: str) -> int | None: ...

    def delete(self, sha256: str) -> bool: ...

    def local_path(self, sha256: str) -> Path: ...

    def guard(self): ...


class ScratchStore(Protocol):
    def write(self, area: str, name: str, data: bytes) -> None: ...

    def read(self, area: str, name: str) -> bytes: ...

    def names(self, area: str) -> list[str]: ...

    def remove(self, area: str, name: str) -> None: ...

    def drop(self, area: str) -> None: ...

    def size(self, area: str) -> int: ...

    def size_of(self, area: str, name: str) -> int: ...

    def lock(self, area: str, stale_seconds: float): ...


# ---------------------------------------------------------------- blobs


class LocalBlobStore:
    """M1's content-addressed dataset store on the local volume."""

    def __init__(self) -> None:
        self._thread_lock = threading.RLock()
        self._depth = threading.local()

    def put(self, data: bytes) -> str:
        """Keep `data` (verified, written atomically) and return its SHA-256."""
        return artifacts.keep_dataset(data)

    def get(self, sha256: str) -> bytes:
        """The verified bytes; raises artifacts.ContentNotRetained or ContentMismatch."""
        return artifacts.read_dataset(sha256)

    def exists(self, sha256: str) -> bool:
        return artifacts.dataset_path(sha256).is_file()

    def size(self, sha256: str) -> int | None:
        try:
            return artifacts.dataset_path(sha256).stat().st_size
        except FileNotFoundError:
            return None

    def delete(self, sha256: str) -> bool:
        path = artifacts.dataset_path(sha256)
        try:
            path.unlink()
        except FileNotFoundError:
            return False
        try:
            path.parent.rmdir()  # only when empty
        except OSError:
            pass
        return True

    def local_path(self, sha256: str) -> Path:
        return artifacts.dataset_path(sha256)

    @contextmanager
    def guard(self) -> Iterator[None]:
        """Serialise "write a blob, commit its version" against collection.

        Re-entrant within a thread: only the outermost holder takes the file lock."""
        with self._thread_lock:
            depth = getattr(self._depth, "value", 0)
            if depth:
                self._depth.value = depth + 1
                try:
                    yield
                finally:
                    self._depth.value = depth
                return
            artifacts.DATASETS.mkdir(parents=True, exist_ok=True)
            with open(artifacts.DATASETS / ".guard", "a+b") as handle:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
                self._depth.value = 1
                try:
                    yield
                finally:
                    self._depth.value = 0
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


# ---------------------------------------------------------------- scratch


class Busy(RuntimeError):
    """Another request holds the area's lock."""


class LocalScratchStore:
    """Working files on the local volume, one directory per area."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _area(self, area: str) -> Path:
        if not AREA.fullmatch(area):
            raise ValueError("A scratch area is named by a job id.")
        return self.root / area

    def _file(self, area: str, name: str) -> Path:
        if not NAME.fullmatch(name) or name.startswith("."):
            raise ValueError("A scratch file name is a plain file name.")
        return self._area(area) / name

    def write(self, area: str, name: str, data: bytes) -> None:
        target = self._file(area, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=target.parent, prefix=".partial-")
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, target)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise

    def read(self, area: str, name: str) -> bytes:
        return self._file(area, name).read_bytes()

    def names(self, area: str) -> list[str]:
        folder = self._area(area)
        if not folder.is_dir():
            return []
        return sorted(
            p.name for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")
        )

    def remove(self, area: str, name: str) -> None:
        self._file(area, name).unlink(missing_ok=True)

    def drop(self, area: str) -> None:
        shutil.rmtree(self._area(area), ignore_errors=True)

    def size(self, area: str) -> int:
        folder = self._area(area)
        if not folder.is_dir():
            return 0
        return sum(p.stat().st_size for p in folder.iterdir() if p.is_file())

    def size_of(self, area: str, name: str) -> int:
        try:
            return self._file(area, name).stat().st_size
        except FileNotFoundError:
            return 0

    @contextmanager
    def lock(self, area: str, stale_seconds: float) -> Iterator[None]:
        """Hold the area exclusively; a lock older than `stale_seconds` is broken.

        Raises Busy when another request holds a fresh lock."""
        folder = self._area(area)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / ".lock"
        for _ in range(2):
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except FileExistsError:
                try:
                    age = time.time() - path.stat().st_mtime
                except FileNotFoundError:
                    continue
                if age <= stale_seconds:
                    raise Busy("This job is already being worked on.") from None
                path.unlink(missing_ok=True)  # its holder died
        else:
            raise Busy("This job is already being worked on.")
        os.close(fd)
        try:
            yield
        finally:
            path.unlink(missing_ok=True)


BLOBS: BlobStore = LocalBlobStore()
SCRATCH: ScratchStore = LocalScratchStore(STORAGE / "ingestion")
