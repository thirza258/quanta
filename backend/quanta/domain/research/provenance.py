"""Fingerprints that make a run reproducible, and a changed input visible.

A run records SHA-256 digests of its dataset, strategy source, configuration,
research engine and environment, and of its own deterministic output. A rerun
repeats the stored specification and compares both sides: identical inputs
should give an identical output digest, and a different digest is explained by
whichever input changed.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np

ENGINE_NAME = "quanta-research"
ENGINE_VERSION = "1.0.0"
PACKAGE = Path(__file__).resolve().parents[2]
PROJECT = PACKAGE.parents[1]
# Every source file whose behaviour can change a research result.
ENGINE_SOURCES = (
    "domain/analytics.py",
    "domain/research/__init__.py",
    "domain/research/diagnostics.py",
    "domain/research/evaluation.py",
    "domain/research/metrics.py",
    "domain/research/nested.py",
    "domain/research/pipeline.py",
    "domain/research/redteam.py",
    "domain/research/robustness.py",
    "domain/research/spec.py",
    "domain/research/validation.py",
    "domain/risk/performance.py",
    "execution/native_worker.py",
    "execution/runner.py",
    "execution/sandbox_worker.py",
)
TOLERANCE = 1e-9
# The pinned dependency set: in the checkout, and where the API image copies it.
LOCKFILES = (PROJECT / "backend" / "requirements.lock", PROJECT / "requirements.lock")


def canonical(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def digest(value) -> str:
    data = value if isinstance(value, bytes) else canonical(value)
    return hashlib.sha256(data).hexdigest()


def _engine() -> dict:
    hasher = hashlib.sha256()
    for name in ENGINE_SOURCES:
        hasher.update(name.encode() + b"\0")
        hasher.update((PACKAGE / name).read_bytes() + b"\0")
    return {"name": ENGINE_NAME, "version": ENGINE_VERSION, "sha256": hasher.hexdigest()}


def _environment() -> dict:
    info = {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "numpy": np.__version__,
        "platform": f"{platform.system()}-{platform.machine()}",
    }
    return {**info, "sha256": digest(info)}


# Hashed once, when the code that produced the result was loaded.
ENGINE = _engine()
ENVIRONMENT = _environment()


@lru_cache(maxsize=1)
def code_revision() -> tuple[str | None, str]:
    """The deployed commit and where it came from.

    The source is `env` (QUANTA_GIT_COMMIT), `git` (the checkout) or `unknown`, in
    which case the commit is None.
    """
    configured = os.getenv("QUANTA_GIT_COMMIT", "").strip()
    if configured:
        return configured[:64], "env"
    if not (PROJECT / ".git").exists():
        return None, "unknown"
    try:
        result = subprocess.run(
            ["git", "-C", str(PROJECT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None, "unknown"
    commit = result.stdout.strip()
    if result.returncode == 0 and len(commit) == 40:
        return commit, "git"
    return None, "unknown"


def git_commit() -> str | None:
    """The deployed commit, from QUANTA_GIT_COMMIT or the checkout; None when unknowable."""
    return code_revision()[0]


def _file_sha256(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _engine_library() -> tuple[int | None, str | None]:
    """The C++ engine's ABI and library digest; None for whatever cannot be read."""
    try:
        from quanta import engine as native

        path = Path(os.environ.get("QUANTA_ENGINE_LIB") or native.LIBRARY)
    except Exception:
        return None, None
    library_sha = _file_sha256(path)
    try:
        abi = int(native.library().qs_abi_version())
    except Exception:
        abi = None
    return abi, library_sha


@lru_cache(maxsize=1)
def lineage_environment() -> dict:
    """Environment facts recorded for lineage, beside ENVIRONMENT.

    They are deliberately not part of ENVIRONMENT["sha256"], and `compare` never reads
    them, so runs stored before they existed keep their verdicts. Read once per process,
    on the first run, so the engine library is not loaded at import. Nothing here may
    fail a run: an unreadable fact is None.
    """
    abi, library_sha = _engine_library()
    image = os.getenv("QUANTA_IMAGE", "").strip()
    return {
        "lockfile_sha256": next(filter(None, map(_file_sha256, LOCKFILES)), None),
        "engine_abi": abi,
        "engine_lib_sha256": library_sha,
        "image": image[:256] or None,
        "cpu_count": os.cpu_count(),
    }


def _cpu_model() -> str | None:
    """The processor's marketing name, or None when the platform does not say."""
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as cpuinfo:
            for line in cpuinfo:
                if line.lower().startswith(("model name", "hardware", "processor\t: ")):
                    name = line.split(":", 1)[1].strip()
                    if name and not name.isdigit():
                        return name[:200]
    except OSError:
        pass
    if platform.system() == "Darwin":
        try:
            result = subprocess.run(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()[:200]
        except (OSError, subprocess.TimeoutExpired):
            pass
    return (platform.processor() or "").strip()[:200] or None


def _memory_bytes() -> int | None:
    """Physical memory of the host, or None."""
    try:
        pages, size = os.sysconf("SC_PHYS_PAGES"), os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and size > 0:
            return int(pages * size)
    except (ValueError, OSError, AttributeError):
        pass
    if platform.system() == "Darwin":
        try:
            result = subprocess.run(
                ["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=2
            )
            if result.returncode == 0 and result.stdout.strip().isdigit():
                return int(result.stdout.strip())
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def _memory_limit_bytes() -> int | None:
    """A container's memory limit (cgroup v2, then v1), or None when there is none."""
    for path in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            value = Path(path).read_text().strip()
        except OSError:
            continue
        if value.isdigit() and int(value) < 1 << 60:
            return int(value)
    return None


@lru_cache(maxsize=1)
def hardware() -> dict:
    """The machine a run executed on: CPU model, logical CPUs and memory.

    Recorded beside the environment snapshot, never inside it: `environment_id`
    (contracts/ids.py) and rerun verdicts do not depend on the hardware, and runs stored
    before these facts existed show them as not recorded. Nothing here may fail a run."""
    return {
        "cpu_model": _cpu_model(),
        "cpu_count": os.cpu_count(),
        "memory_bytes": _memory_bytes(),
        "memory_limit_bytes": _memory_limit_bytes(),
    }


@lru_cache(maxsize=1)
def packages() -> dict:
    """The Python distributions installed where the run executed, as `name==version`.

    Sorted by normalised name, with their count and a SHA-256 over the list, so two runs
    compare by digest and a report can list the differences. Beside the environment
    snapshot, like `hardware`."""
    from importlib import metadata

    found: dict[str, str] = {}
    for dist in metadata.distributions():
        name = (dist.metadata.get("Name") or "").strip()
        if name:
            found.setdefault(name.lower().replace("_", "-"), f"{name}=={dist.version}")
    items = [found[key] for key in sorted(found)]
    return {"count": len(items), "sha256": digest(items), "items": items}


def package_changes(recorded: list[str] | None, current: list[str] | None) -> dict | None:
    """The packages that differ between two `name==version` lists, by name; None when
    either list is missing (a run stored before item 13)."""
    if not isinstance(recorded, list) or not isinstance(current, list):
        return None

    def by_name(items: list[str]) -> dict[str, str]:
        return {item.split("==")[0].lower().replace("_", "-"): item for item in items}

    before, now = by_name(recorded), by_name(current)
    changed = [
        {
            "name": before[name].split("==")[0],
            "from": before[name].split("==", 1)[1] if "==" in before[name] else "",
            "to": now[name].split("==", 1)[1] if "==" in now[name] else "",
        }
        for name in sorted(before.keys() & now.keys())
        if before[name] != now[name]
    ]
    return {
        "added": [now[name] for name in sorted(now.keys() - before.keys())],
        "removed": [before[name] for name in sorted(before.keys() - now.keys())],
        "changed": changed,
    }


def compare(original: dict, rerun: dict) -> dict:
    """Explain whether a rerun reproduced the original, and if not, which input moved."""
    first, second = original["provenance"], rerun["provenance"]
    inputs = []
    for key, label, a, b in (
        ("dataset", "Dataset", first["dataset"]["sha256"], second["dataset"]["sha256"]),
        ("strategy", "Strategy source", first["strategy"]["sha256"], second["strategy"]["sha256"]),
        ("config", "Configuration", first["config_sha256"], second["config_sha256"]),
        ("engine", "Research engine", first["engine"]["sha256"], second["engine"]["sha256"]),
        (
            "environment",
            "Environment",
            first["environment"]["sha256"],
            second["environment"]["sha256"],
        ),
        ("runtime", "Python runtime", first["runtime"], second["runtime"]),
        (
            "trials",
            "Earlier trials counted",
            str(first.get("prior_trials", "not recorded")),
            str(second.get("prior_trials", "not recorded")),
        ),
    ):
        inputs.append({"id": key, "label": label, "same": a == b, "original": a, "rerun": b})
    same_output = first["result_sha256"] == second["result_sha256"]
    differences = []
    if not same_output:
        a = original["results"]["headline"]["metrics"]
        b = rerun["results"]["headline"]["metrics"]
        for key in sorted(set(a) | set(b)):
            x, y = a.get(key), b.get(key)
            if isinstance(x, (int, float)) and isinstance(y, (int, float)):
                scale = max(abs(x), abs(y), 1e-12)
                if abs(x - y) / scale > 0:
                    differences.append({"metric": key, "original": x, "rerun": y})
            elif x != y:
                differences.append({"metric": key, "original": x, "rerun": y})
    largest = max(
        (
            abs(d["original"] - d["rerun"]) / max(abs(d["original"]), abs(d["rerun"]), 1e-12)
            for d in differences
            if isinstance(d["original"], (int, float)) and isinstance(d["rerun"], (int, float))
        ),
        default=0.0,
    )
    changed = [i["label"] for i in inputs if not i["same"]]
    numeric = all(
        isinstance(d["original"], (int, float)) and isinstance(d["rerun"], (int, float))
        for d in differences
    )
    if same_output:
        verdict = "identical"
    elif differences and numeric and largest <= TOLERANCE:
        verdict = "equivalent"
    else:
        # Includes a metric turning undefined (None) on one side: that is never rounding.
        verdict = "different"
    return {
        "verdict": verdict,
        "inputs": inputs,
        "changed_inputs": changed,
        "output_identical": same_output,
        "metric_differences": differences[:20],
        "largest_relative_difference": largest,
    }
