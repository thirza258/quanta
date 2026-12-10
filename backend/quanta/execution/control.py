"""Stopping one research job: cancellation, the run deadline and worker shutdown.

A `Control` travels with a job from the worker into the sandbox calls. Tripping it
(cancelled, deadline, released or lost) refuses every sandbox process the job would
start next and kills the ones it is running, so the orchestration unwinds at its next
check with `Stopped`. It also measures what the job used.

Kept outside the research engine sources (provenance.ENGINE_SOURCES): stopping a job
never changes what a completed job computes.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time

try:
    import resource
except ImportError:  # not POSIX: usage records wall time only
    resource = None

REASONS = ("cancelled", "deadline", "released", "lost")


class Stopped(Exception):
    """The job was told to stop. Not a ValueError: it is never a strategy error."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class Metered(subprocess.Popen):
    """A process that keeps its own resource usage when it is reaped.

    Reaping uses os.wait4, which returns the rusage of exactly this child; the
    process-wide RUSAGE_CHILDREN cannot tell parallel children apart. Where wait4 is
    missing (not POSIX), `rusage` stays None."""

    rusage = None

    def _try_wait(self, wait_flags):
        if not hasattr(os, "wait4"):
            return super()._try_wait(wait_flags)
        try:
            pid, status, usage = os.wait4(self.pid, wait_flags)
        except ChildProcessError:
            return self.pid, 0  # as Popen does: the child is gone, its status unknown
        if pid == self.pid:
            self.rusage = usage
        return pid, status


def spawn(command: list[str], **options) -> subprocess.Popen:
    """Start one sandbox process (a seam the tests slow down)."""
    return Metered(command, **options)


def cpu_seconds(process: subprocess.Popen) -> float | None:
    """User plus system CPU time of a reaped sandbox process, when it was metered."""
    usage = getattr(process, "rusage", None)
    return None if usage is None else usage.ru_utime + usage.ru_stime


def _megabytes(maxrss: int) -> float:
    # ru_maxrss is in bytes on macOS and in KiB on Linux.
    return round(maxrss / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)


def _children() -> tuple[float, int]:
    if resource is None:
        return 0.0, 0
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime, usage.ru_maxrss


class Control:
    def __init__(self):
        self._lock = threading.Lock()
        self._processes: set[subprocess.Popen] = set()
        self.reason: str | None = None
        self.processes = 0
        self._wall = time.perf_counter()
        self._cpu = time.thread_time()
        self._children = _children()
        self._local = threading.local()

    @property
    def tripped(self) -> bool:
        return self.reason is not None

    def check(self) -> None:
        if self.reason is not None:
            raise Stopped(self.reason)

    def trip(self, reason: str) -> bool:
        """Stop the job for `reason`; the first reason wins. Returns whether this call did."""
        if reason not in REASONS:
            raise ValueError(f"unknown stop reason {reason!r}")
        with self._lock:
            if self.reason is not None:
                return False
            self.reason = reason
            running = list(self._processes)
        for process in running:
            try:
                process.kill()
            except OSError:
                pass  # it ended on its own meanwhile
        return True

    def spawn(self, command: list[str], **options) -> subprocess.Popen:
        """Start a sandbox process for this job, unless the job was stopped."""
        with self._lock:
            # Under the lock, so trip() either sees this process or refuses it.
            if self.reason is not None:
                raise Stopped(self.reason)
            process = spawn(command, **options)
            self._processes.add(process)
            self.processes += 1
        return process

    def done(self, process: subprocess.Popen) -> None:
        with self._lock:
            self._processes.discard(process)
        self._local.cpu = cpu_seconds(process)

    def take_process_cpu(self) -> float | None:
        """CPU seconds of the last sandbox process this thread ran, once; None if unknown.

        A study charges each trial its own process's CPU time this way, even while
        other trials' processes run in parallel."""
        value = getattr(self._local, "cpu", None)
        self._local.cpu = None
        return value

    def begin(self) -> None:
        """Start measuring on the thread that runs the job's orchestration."""
        self._wall = time.perf_counter()
        self._cpu = time.thread_time()
        self._children = _children()

    def usage(self, *, shared: bool = False) -> dict:
        """What the job used since begin(), from the thread that called it.

        `cpu_seconds` adds the orchestration thread's CPU time and the CPU time of the
        sandbox processes reaped meanwhile. The operating system reports child usage for
        the whole process, so with other jobs running at once (`shared`) the sandbox
        figures include theirs. Peak RSS values are high-water marks: the worker process,
        and the largest sandbox process it has reaped so far.
        """
        orchestration = time.thread_time() - self._cpu
        children_cpu, children_rss = _children()
        sandbox = max(0.0, children_cpu - self._children[0])
        usage = {
            "wall_seconds": round(time.perf_counter() - self._wall, 3),
            "cpu_seconds": round(orchestration + sandbox, 3),
            "orchestration_cpu_seconds": round(orchestration, 3),
            "sandbox_cpu_seconds": round(sandbox, 3),
            "sandbox_processes": self.processes,
            "shared": shared,
        }
        if resource is not None:
            usage["peak_rss_mb"] = _megabytes(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            usage["sandbox_peak_rss_mb"] = _megabytes(children_rss)
        return usage
