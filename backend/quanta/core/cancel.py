"""Safe points where queued lab work can be stopped and report its progress.

Long lab computations (a market simulation's event loop, Monte Carlo steps and
bootstrap resamples, ingestion pages) call `checkpoint()` at points where stopping
leaves nothing half-written. Outside a job it does nothing. Inside one, the lab
worker (execution/lab_worker.py) has installed a callback for the job's thread with
`watching()`: it records the progress and raises `control.Stopped` when the job was
cancelled, passed its deadline, or was released or lost by its worker.

A checkpoint never changes what the computation does, so a job computes exactly what
the synchronous path computes for the same input and seed.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_current: ContextVar[Callable[..., None] | None] = ContextVar("quanta_checkpoint", default=None)


def checkpoint(done: float | None = None, total: float | None = None, unit: str | None = None):
    """Report progress, and stop here if the job was told to stop."""
    callback = _current.get()
    if callback is not None:
        callback(done, total, unit)


def active() -> bool:
    """Whether the calling thread runs inside a job (a callback is installed)."""
    return _current.get() is not None


@contextmanager
def watching(callback: Callable[..., None]) -> Iterator[None]:
    """Install `callback` as this thread's checkpoint for the duration of the block."""
    token = _current.set(callback)
    try:
        yield
    finally:
        _current.reset(token)
