"""Back up, verify and restore Quanta's state: the database and the storage volume.

    python -m quanta.ops.backup create  quanta-backup.tar.gz
    python -m quanta.ops.backup verify  quanta-backup.tar.gz
    python -m quanta.ops.backup restore quanta-backup.tar.gz --storage /new/storage

docs/LABS_OPERATIONS.md#backup says what is kept and why both parts go together.
The archive holds `database/quanta.db` (an online SQLite backup, consistent on its
own), `storage/...` (every file of the storage volume except the live database) and
`manifest.json` (each file's size and SHA-256, the migration revision and row counts).

`verify` checks the manifest against the bytes, and that every stored file a row of the
archived database names (a dataset version's blob, a simulation's or stream's result)
is in the archive (a store version's bars and layer files). A copy taken while the API was writing can miss a file collected
between the database snapshot and the storage copy: verify reports it, so stop the API
and workers for a backup you will rely on.

Postgres is backed up with `pg_dump`; `--storage-only` then archives the volume alone.
The archive contains the session signing key (`jwt-secret`) when the server generated
one: keep it as private as the key. It is written with mode 0600.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tarfile
import tempfile
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

FORMAT = 1
DATABASE = "database/quanta.db"
MANIFEST = "manifest.json"
SQLITE_SIDECARS = ("", "-wal", "-shm", "-journal")


class BackupError(RuntimeError):
    """A backup, verification or restore that cannot go on; the message says why."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sqlite_path(url: str) -> Path | None:
    """The file of a `sqlite:///` URL; None for another database."""
    if not url.startswith("sqlite:///"):
        return None
    return Path(url.removeprefix("sqlite:///"))


def _revision(path: Path) -> str | None:
    with sqlite3.connect(path) as db:
        try:
            row = db.execute("SELECT version_num FROM alembic_version").fetchone()
        except sqlite3.OperationalError:
            return None
    return row[0] if row else None


def _row_counts(path: Path) -> dict[str, int]:
    with sqlite3.connect(path) as db:
        tables = [
            name
            for (name,) in db.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                "ORDER BY name"
            )
        ]
        return {t: db.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}


def create(out: Path, storage: Path, database_url: str | None, storage_only: bool = False) -> dict:
    """Write an archive of the database and the storage volume; returns its manifest."""
    storage = storage.resolve()
    if not storage.is_dir():
        raise BackupError(f"storage folder {storage} does not exist")
    database = None
    if not storage_only:
        database = sqlite_path(database_url or "")
        if database is None:
            raise BackupError(
                "the database is not SQLite: back it up with pg_dump "
                "(docs/LABS_OPERATIONS.md#backup) and pass --storage-only for the volume"
            )
        if not database.is_file():
            raise BackupError(f"database file {database} does not exist")
        database = database.resolve()
    skip = {Path(str(database) + suffix) for suffix in SQLITE_SIDECARS} if database else set()
    files = []
    with tempfile.TemporaryDirectory() as scratch:
        snapshot = None
        if database is not None:
            # An online backup: consistent even while the API writes.
            snapshot = Path(scratch) / "quanta.db"
            with sqlite3.connect(database) as source, sqlite3.connect(snapshot) as target:
                source.backup(target)
            files.append((DATABASE, snapshot))
        for path in sorted(storage.rglob("*")):
            if path.is_file() and not path.is_symlink() and path.resolve() not in skip:
                files.append((f"storage/{path.relative_to(storage).as_posix()}", path))
        manifest = {
            "format": FORMAT,
            "created_at": datetime.now(UTC).isoformat(),
            "database": "sqlite" if snapshot else None,
            "revision": _revision(snapshot) if snapshot else None,
            "rows": _row_counts(snapshot) if snapshot else {},
            "files": [
                {"path": name, "size": path.stat().st_size, "sha256": _sha256(path)}
                for name, path in files
            ],
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as raw, tarfile.open(fileobj=raw, mode="w:gz") as tar:
            body = json.dumps(manifest, indent=2, sort_keys=True).encode()
            info = tarfile.TarInfo(MANIFEST)
            info.size, info.mode = len(body), 0o600
            tar.addfile(info, io.BytesIO(body))
            for name, path in files:
                tar.add(path, arcname=name, recursive=False)
    return manifest


def _safe_name(name: str) -> bool:
    """A relative POSIX path in normal form: no absolute path, no empty, '.' or '..'
    part, no backslash, and the name as written is the name as normalised."""
    path = PurePosixPath(name)
    return (
        bool(name)
        and "\\" not in name
        and "\x00" not in name
        and not path.is_absolute()
        and path.as_posix() == name
        and all(part not in ("", ".", "..") for part in name.split("/"))
    )


def _members(tar: tarfile.TarFile) -> dict[str, tarfile.TarInfo]:
    """Every entry, refusing anything but regular files with safe, unique names."""
    members = {}
    for member in tar.getmembers():
        name = member.name
        if not member.isfile() or not _safe_name(name) or name in members:
            raise BackupError(f"unexpected archive entry {name!r}")
        if name != MANIFEST and name != DATABASE and not name.startswith("storage/"):
            raise BackupError(f"unexpected archive entry {name!r}")
        members[name] = member
    return members


def _confined(root: Path, relative: str) -> Path:
    """`root / relative`, refused when it leaves `root` or passes through a symlink."""
    if not _safe_name(relative):
        raise BackupError(f"unexpected archive entry {relative!r}")
    target = root / relative
    step = root
    for part in PurePosixPath(relative).parts:
        step = step / part
        if step.is_symlink():
            raise BackupError(f"{step} is a symbolic link; refusing to write through it")
    if not target.resolve().is_relative_to(root.resolve()):
        raise BackupError(f"unexpected archive entry {relative!r}")
    return target


def _write(target: Path, source) -> None:
    """Write a restored file without following a link at its own name."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(target, flags, 0o600)
    with os.fdopen(fd, "wb") as sink:
        shutil.copyfileobj(source, sink)
    os.chmod(target, 0o600)


def _expected_files(database: Path) -> set[str]:
    """Storage paths the archived database's rows name."""
    from sqlalchemy import create_engine
    from sqlmodel import Session, select

    from quanta.db.models import Artifact, DatasetVersion
    from quanta.services import datasets
    from quanta.services.reproducibility import FILE_REF

    engine = create_engine(f"sqlite:///{database}")
    expected = set()
    try:
        with Session(engine) as db:
            for version in db.exec(select(DatasetVersion)).all():
                for sha, _ in datasets._blobs_of(version):
                    expected.add(f"storage/datasets/{sha[:2]}/{sha}")
            for ref in db.exec(select(Artifact.storage_ref)).all():
                if ref and FILE_REF.fullmatch(ref):
                    expected.add(f"storage/{ref}")
    finally:
        engine.dispose()
    return expected


def verify(archive: Path) -> dict:
    """Check an archive; returns {"ok", "problems", "files", "revision"}."""
    problems = []
    with tarfile.open(archive, "r:gz") as tar:
        members = _members(tar)
        if MANIFEST not in members:
            raise BackupError("the archive has no manifest.json")
        manifest = json.loads(tar.extractfile(members[MANIFEST]).read())
        if manifest.get("format") != FORMAT:
            raise BackupError(f"unknown backup format {manifest.get('format')!r}")
        listed = {f["path"]: f for f in manifest["files"]}
        for name in sorted(set(members) - {MANIFEST} - set(listed)):
            problems.append(f"{name}: in the archive but not in the manifest")
        with tempfile.TemporaryDirectory() as scratch:
            for name, entry in sorted(listed.items()):
                if name not in members:
                    problems.append(f"{name}: in the manifest but not in the archive")
                    continue
                digest, size = hashlib.sha256(), 0
                handle = tar.extractfile(members[name])
                for chunk in iter(lambda handle=handle: handle.read(1 << 20), b""):
                    digest.update(chunk)
                    size += len(chunk)
                if size != entry["size"] or digest.hexdigest() != entry["sha256"]:
                    problems.append(f"{name}: its bytes do not match the manifest")
            if DATABASE in members and not any(p.startswith(DATABASE) for p in problems):
                copy = Path(scratch) / "quanta.db"
                copy.write_bytes(tar.extractfile(members[DATABASE]).read())
                for name in sorted(_expected_files(copy) - set(listed)):
                    problems.append(f"{name}: named by a database row but not in the archive")
    return {
        "ok": not problems,
        "problems": problems,
        "files": len(listed),
        "revision": manifest.get("revision"),
    }


def restore(archive: Path, storage: Path, database_url: str | None, force: bool = False) -> dict:
    """Verify the archive, then write its storage files and database. Refuses a non-empty
    target unless `force`, and an archive from a newer schema than this code knows."""
    report = verify(archive)
    if not report["ok"]:
        raise BackupError("the archive does not verify: " + "; ".join(report["problems"][:5]))
    storage = storage.resolve()
    if storage.exists() and any(storage.iterdir()) and not force:
        raise BackupError(f"{storage} is not empty; pass --force to write into it")
    if report["revision"] is not None:
        from alembic.script import ScriptDirectory

        from quanta.db import migrations

        known = {
            r.revision for r in ScriptDirectory.from_config(migrations.config()).walk_revisions()
        }
        if report["revision"] not in known:
            raise BackupError(
                f"the archive's database is at revision {report['revision']}, which this code "
                "does not know: restore it with the release that wrote it"
            )
    database = sqlite_path(database_url or f"sqlite:///{storage}/quanta.db")
    with tarfile.open(archive, "r:gz") as tar:
        members = _members(tar)
        if DATABASE in members and database is None:
            raise BackupError("the archive holds a SQLite database; --database must be SQLite")
        if DATABASE in members:
            # A journal left by the database being replaced would be replayed onto the
            # restored file when it is next opened, corrupting it.
            for suffix in SQLITE_SIDECARS[1:]:
                Path(str(database) + suffix).unlink(missing_ok=True)
        storage.mkdir(parents=True, exist_ok=True)
        if storage.is_symlink():
            raise BackupError(f"{storage} is a symbolic link; give the real folder")
        for name, member in sorted(members.items()):
            if name.startswith("storage/"):
                target = _confined(storage, name.removeprefix("storage/"))
            elif name == DATABASE:
                target = database
                if target.is_symlink():
                    raise BackupError(f"{target} is a symbolic link; refusing to write it")
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as source:
                _write(target, source)
    return report


def main(argv: list[str] | None = None) -> int:
    from quanta.core.config import STORAGE

    default_url = os.getenv("DATABASE_URL", f"sqlite:///{STORAGE}/quanta.db")
    parser = argparse.ArgumentParser(prog="python -m quanta.ops.backup", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    made = commands.add_parser("create", help="write an archive")
    made.add_argument("archive", type=Path)
    made.add_argument("--storage", type=Path, default=STORAGE)
    made.add_argument("--database", default=default_url)
    made.add_argument("--storage-only", action="store_true")
    checked = commands.add_parser("verify", help="check an archive")
    checked.add_argument("archive", type=Path)
    back = commands.add_parser("restore", help="verify, then restore an archive")
    back.add_argument("archive", type=Path)
    back.add_argument("--storage", type=Path, required=True)
    back.add_argument("--database", default=None)
    back.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            manifest = create(args.archive, args.storage, args.database, args.storage_only)
            print(f"wrote {args.archive}: {len(manifest['files'])} files")
            return 0
        if args.command == "verify":
            report = verify(args.archive)
        else:
            report = restore(args.archive, args.storage, args.database, args.force)
    except (BackupError, OSError, tarfile.TarError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for problem in report["problems"]:
        print(problem, file=sys.stderr)
    print(("ok" if report["ok"] else "FAILED") + f": {report['files']} files")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
