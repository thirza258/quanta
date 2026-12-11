"""The lab worker: claims queued lab jobs (simulations, risk reports, ingestion) and runs them.

It runs beside the research worker (execution/worker.py): in the API process
(QUANTA_WORKER=embedded, the default) or in `python -m quanta.execution.worker`
(QUANTA_WORKER=external), which hosts both. Lab jobs never share threads or claims
with research jobs, and each kind has its own capacity (`QUANTA_<KIND>_JOB_CONCURRENCY`),
so a long simulation blocks neither a research run nor a risk report.

A control thread, about every second:

- trips the job's control at its deadline, or when its owner cancelled it;
- renews the lease every LEASE_SECONDS / 3 and writes the progress the job reported;
- notices a job it no longer holds and stops working on it.

The work stops at its next safe point (`core.cancel.checkpoint`): the simulation's
event loop, each Monte Carlo step and resample batch, each ingestion page. Each kind's
runner stores its result and closes the job in one transaction (`labjobs.complete`).
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from fastapi import HTTPException

from quanta.core import cancel
from quanta.execution.control import Stopped
from quanta.services import jobs, labjobs

log = logging.getLogger("quanta.labs")


def runner(kind: str):
    """The function that does one kind's work for a claim."""
    if kind == labjobs.SIMULATION:
        from quanta.services import market_sim

        return market_sim.run_job
    if kind == labjobs.RISK_REPORT:
        from quanta.services import risk

        return risk.run_job
    if kind == labjobs.INGESTION:
        from quanta.services import ingestion

        return ingestion.run_job
    if kind == labjobs.STREAM:
        from quanta.services import streams

        return streams.run_job
    raise ValueError(f"unknown lab job kind {kind!r}")


def _message(detail) -> str:
    if isinstance(detail, dict):
        return str(detail.get("message") or detail.get("reason") or detail)
    return str(detail)


def execute(engine, held: labjobs.Claim) -> None:
    """Run one claimed job and close it: completed, failed (with the refusal the
    synchronous path would have raised), cancelled, or given back to the queue."""
    held.control.begin()

    def checkpoint(done=None, total=None, unit=None) -> None:
        if done is not None:
            progress = {"done": done, "total": total, "unit": unit}
            if total:
                progress["fraction"] = round(min(1.0, max(0.0, done / total)), 4)
            held.progress = progress
        held.control.check()

    try:
        with cancel.watching(checkpoint):
            outcome = runner(held.kind)(engine, held)
    except Stopped as stop:
        _stopped(engine, held, stop.reason)
    except labjobs.Lost:
        log.info("lab job %s was taken over; its result was not stored", held.job_id)
    except HTTPException as error:
        labjobs.finish(
            engine,
            held,
            labjobs.FAILED,
            _message(error.detail),
            {"status": error.status_code, "detail": error.detail},
        )
    except Exception:
        log.exception("lab job %s failed", held.job_id)
        labjobs.finish(engine, held, labjobs.FAILED, labjobs.UNEXPECTED)
    else:
        if outcome is None:
            labjobs.finish(engine, held, labjobs.COMPLETED)
        else:
            labjobs.finish(engine, held, outcome[0], outcome[1])


def deadline_message(held: labjobs.Claim) -> str:
    noun = labjobs.NOUN[held.kind][0]
    return f"The {noun} exceeded its {held.deadline_seconds:g}-second deadline and was stopped."


def _stopped(engine, held: labjobs.Claim, reason: str) -> None:
    if reason == "cancelled":
        labjobs.finish(engine, held, labjobs.CANCELLED, labjobs.CANCELLED_RUNNING)
    elif reason == "deadline":
        labjobs.finish(engine, held, labjobs.FAILED, deadline_message(held))
    elif reason == "released":
        labjobs.release(engine, held)
    # "lost": another attempt holds the job now. Write nothing.


class LabWorker:
    def __init__(
        self,
        *,
        engine=None,
        capacity: dict[str, int] | None = None,
        executors: dict | None = None,
        name: str | None = None,
        embedded: bool = False,
    ):
        if engine is None:
            from quanta.db.session import engine
        from quanta.execution import worker

        self.engine = engine
        self.id = name or worker.worker_id()
        self.capacity = {
            kind: max(1, (capacity or {}).get(kind, labjobs.policy(kind).concurrency))
            for kind in labjobs.KINDS
        }
        self.executors = executors
        self.embedded = embedded
        self.claims: dict[str, labjobs.Claim] = {}
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.closed = threading.Event()
        self.wake = threading.Event()
        self._control: threading.Thread | None = None
        self._polled = 0.0

    # ------------------------------------------------------------ jobs

    def busy(self, kind: str | None = None) -> int:
        with self.lock:
            return sum(1 for held in self.claims.values() if kind in (None, held.kind))

    def run_job(self, kind: str, job_id: str | None = None) -> bool:
        """Claim `job_id` (or the oldest queued job of `kind`) and run it in this thread."""
        if self.stopping.is_set():
            return False
        held = labjobs.claim(self.engine, self.id, kind, job_id)
        if held is None:
            return False
        self._hold(held)
        self._run(held)
        return True

    def poll_once(self) -> int:
        """Recover expired leases, then claim jobs of each kind while it has capacity."""
        labjobs.recover(self.engine)
        started = 0
        for kind in labjobs.KINDS:
            while not self.stopping.is_set() and self.busy(kind) < self.capacity[kind]:
                held = labjobs.claim(self.engine, self.id, kind)
                if held is None:
                    break
                self._hold(held)
                try:
                    self._executor(kind).submit(self._run, held)
                except BaseException:
                    labjobs.release(self.engine, held)
                    self._drop(held)
                    raise
                started += 1
        return started

    def _executor(self, kind: str):
        if self.executors is not None:
            return self.executors[kind]
        return labjobs.executor(kind)

    def _hold(self, held: labjobs.Claim) -> None:
        with self.lock:
            self.claims[held.job_id] = held
        self.start()

    def _drop(self, held: labjobs.Claim) -> None:
        with self.lock:
            self.claims.pop(held.job_id, None)
        self.wake.set()

    def _run(self, held: labjobs.Claim) -> None:
        try:
            execute(self.engine, held)
        except Exception:
            log.exception("lab job %s failed in the worker", held.job_id)
        finally:
            self._drop(held)

    # ------------------------------------------------------------ control thread

    def start(self) -> None:
        with self.lock:
            if self._control is not None and self._control.is_alive():
                return
            self.closed.clear()
            self._control = threading.Thread(
                target=self._control_loop, name="quanta-lab-control", daemon=True
            )
            self._control.start()

    def close(self) -> None:
        self.closed.set()
        if self._control is not None:
            self._control.join(5)

    def _control_loop(self) -> None:
        while not self.closed.wait(jobs.CONTROL_SECONDS):
            try:
                self.check()
                if self.embedded:
                    self._maintain()
            except Exception:
                log.exception("lab worker control check failed")

    def check(self) -> None:
        """Stop cancelled, overdue and lost jobs; renew leases; write progress."""
        with self.lock:
            held = list(self.claims.values())
        now = time.time()
        for one in held:
            if now >= one.deadline_at:
                one.control.trip("deadline")
            # Renewed even for a stopped job while it unwinds, so recovery never
            # re-queues a job that its deadline or its owner ended.
            extend = now - one.renewed >= jobs.LEASE_SECONDS / 3
            state = labjobs.renew(self.engine, one, extend=extend)
            if state is None:
                one.control.trip("lost")
            elif state == labjobs.CANCELLING:
                one.control.trip("cancelled")

    def _maintain(self) -> None:
        """Embedded mode: recover expired leases and take queued jobs left behind."""
        if jobs.MODE != "embedded" or time.time() - self._polled < jobs.POLL_SECONDS:
            return
        self._polled = time.time()
        labjobs.recover(self.engine)
        for kind in labjobs.KINDS:
            for job_id in labjobs.queued_ids(self.engine, kind):
                labjobs.dispatch(kind, job_id)

    # ------------------------------------------------------------ the process

    def serve(self, once: bool = False) -> None:
        """Poll until stop() (or, with `once`, until no job is queued or running)."""
        self.start()
        while not self.stopping.is_set():
            started = self.poll_once()
            if once and not started and not self.busy():
                return
            self.wake.wait(jobs.POLL_SECONDS)
            self.wake.clear()

    def stop(self) -> None:
        self.stopping.set()
        self.wake.set()

    def shutdown(self, grace: float) -> dict:
        """Stop claiming, let running jobs finish for `grace` seconds, release the rest."""
        from quanta.execution import worker

        self.stop()
        finished = worker._wait(lambda: not self.busy(), grace)
        released = 0
        if not finished:
            with self.lock:
                held = list(self.claims.values())
            for one in held:
                one.control.trip("released")
            if not worker._wait(lambda: not self.busy(), worker.UNWIND_SECONDS):
                for one in held:
                    labjobs.release(self.engine, one)
            released = len(held)
        self.close()
        return {"finished": finished, "released": released}


# ---------------------------------------------------------------- embedded mode

_embedded: LabWorker | None = None
_embedded_lock = threading.Lock()


def embedded() -> LabWorker:
    """The API process's own lab worker (QUANTA_WORKER=embedded)."""
    global _embedded
    with _embedded_lock:
        if _embedded is None:
            from quanta.execution import worker

            _embedded = LabWorker(name=worker.worker_id(), embedded=True)
        _embedded.start()
        return _embedded


def pools(capacity: dict[str, int]) -> dict[str, ThreadPoolExecutor]:
    """One thread pool per kind, for an external worker."""
    return {
        kind: ThreadPoolExecutor(max_workers=capacity[kind], thread_name_prefix=f"quanta-{kind}")
        for kind in labjobs.KINDS
    }
