"""The research worker: claims queued research jobs and runs them.

Run it as `python -m quanta.execution.worker` (QUANTA_WORKER=external in the API), or
let the API host one (QUANTA_WORKER=embedded, the default). Either way the same
`Worker` claims jobs atomically from the job table (services.jobs), runs the existing
orchestration (services.experiments._execute) on them, and keeps a control thread
that, about every second:

- stops a job its owner cancelled, or one past its deadline (no new sandbox process
  starts, and running ones are killed);
- renews the lease and the run's heartbeat every LEASE_SECONDS / 3;
- notices a job it no longer holds and stops working on it.

The external worker also recovers expired leases on every poll. On SIGTERM or SIGINT
it stops claiming, waits up to QUANTA_WORKER_GRACE seconds for its jobs to finish,
then releases the rest to the queue and exits.

The same process hosts a lab worker (execution/lab_worker.py) for queued market
simulations, risk reports and ingestion (labs item 9), with its own claims and
threads per kind, so lab work never takes a research job's slot.

Embedded mode differs in how a job reaches the worker: the API submits "claim this
job" to experiments.JOBS when it enqueues, instead of the worker polling for any job.
The control thread also polls, every POLL_SECONDS, for expired leases and for queued
jobs nobody in this process has taken yet (a restart, a re-queued job).
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import socket
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from quanta.services import jobs

log = logging.getLogger("quanta.research")

GRACE_SECONDS = float(os.getenv("QUANTA_WORKER_GRACE", "20"))
# After the grace period, how long released jobs get to unwind before the worker
# releases them itself and exits.
UNWIND_SECONDS = 5.0
HEALTH_FILE = os.getenv("QUANTA_WORKER_HEALTH_FILE")


def worker_id() -> str:
    return f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"


class Worker:
    def __init__(
        self,
        *,
        engine=None,
        capacity: int = 2,
        executor=None,
        name: str | None = None,
        embedded: bool = False,
    ):
        if engine is None:
            from quanta.db.session import engine
        self.engine = engine
        self.id = name or worker_id()
        self.capacity = max(1, capacity)
        self.executor = executor
        self.embedded = embedded
        self.claims: dict[str, jobs.Claim] = {}
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.closed = threading.Event()
        self.wake = threading.Event()
        self._control: threading.Thread | None = None
        self._polled = 0.0

    # ------------------------------------------------------------ jobs

    def busy(self) -> int:
        with self.lock:
            return len(self.claims)

    def run_job(self, job_id: str | None = None) -> bool:
        """Claim `job_id` (or the oldest queued job) and run it in this thread."""
        if self.stopping.is_set():
            return False
        held = jobs.claim(self.engine, self.id, job_id)
        if held is None:
            return False
        self._hold(held)
        self._run(held)
        return True

    def poll_once(self) -> int:
        """Recover expired leases, then claim jobs while there is capacity."""
        jobs.recover(self.engine)
        started = 0
        while not self.stopping.is_set() and self.busy() < self.capacity:
            held = jobs.claim(self.engine, self.id)
            if held is None:
                break
            self._hold(held)
            try:
                self._executor().submit(self._run, held)
            except BaseException:
                jobs.release(self.engine, held)
                self._drop(held)
                raise
            started += 1
        return started

    def _executor(self):
        if self.executor is not None:
            return self.executor
        from quanta.services import experiments

        return experiments.JOBS

    def _hold(self, held: jobs.Claim) -> None:
        with self.lock:
            if self.claims:
                # Jobs that overlap share the process's child usage (control.usage).
                held.shared = True
                for other in self.claims.values():
                    other.shared = True
            self.claims[held.job_id] = held
        self.start()

    def _drop(self, held: jobs.Claim) -> None:
        with self.lock:
            self.claims.pop(held.job_id, None)
        self.wake.set()

    def _run(self, held: jobs.Claim) -> None:
        from quanta.services import experiments

        try:
            experiments._execute(held.run_id, held)
        except Exception:
            log.exception("research job %s failed in the worker", held.job_id)
        finally:
            self._drop(held)

    # ------------------------------------------------------------ control thread

    def start(self) -> None:
        with self.lock:
            if self._control is not None and self._control.is_alive():
                return
            self.closed.clear()
            self._control = threading.Thread(
                target=self._control_loop, name="quanta-research-control", daemon=True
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
                log.exception("research worker control check failed")

    def check(self) -> None:
        """Stop cancelled, overdue and lost jobs; renew leases that are due."""
        with self.lock:
            held = list(self.claims.values())
        now = time.time()
        for one in held:
            if now >= one.deadline_at:
                one.control.trip("deadline")
            # The lease is renewed even for a stopped job while its thread unwinds, so
            # recovery never re-queues a job that its deadline or its owner ended.
            state = jobs.renew(self.engine, one, extend=now - one.renewed >= jobs.LEASE_SECONDS / 3)
            if state is None:
                one.control.trip("lost")
            elif state == jobs.CANCELLING:
                one.control.trip("cancelled")

    def _maintain(self) -> None:
        """Embedded mode: recover expired leases and take queued jobs left behind."""
        if jobs.MODE != "embedded" or time.time() - self._polled < jobs.POLL_SECONDS:
            return
        self._polled = time.time()
        from quanta.services import experiments

        jobs.recover(self.engine)
        for job_id in jobs.queued_ids(self.engine):
            experiments._dispatch(job_id)

    # ------------------------------------------------------------ the process

    def serve(self, once: bool = False) -> None:
        """Poll until stop() (or, with `once`, until no job is queued or running)."""
        self.start()
        while not self.stopping.is_set():
            _touch(HEALTH_FILE)
            started = self.poll_once()
            if once and not started and not self.busy():
                return
            self.wake.wait(jobs.POLL_SECONDS)
            self.wake.clear()

    def stop(self) -> None:
        self.stopping.set()
        self.wake.set()

    def shutdown(self, grace: float = GRACE_SECONDS) -> dict:
        """Stop claiming, let running jobs finish for `grace` seconds, release the rest."""
        self.stop()
        finished = _wait(lambda: not self.busy(), grace)
        released = 0
        if not finished:
            with self.lock:
                held = list(self.claims.values())
            for one in held:
                one.control.trip("released")
            if not _wait(lambda: not self.busy(), UNWIND_SECONDS):
                # A job still computing outside a sandbox call: give it back regardless.
                # Its thread can no longer write: the job no longer records this worker.
                for one in held:
                    jobs.release(self.engine, one)
            released = len(held)
        self.close()
        return {"finished": finished, "released": released}


def _wait(condition, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while True:
        if condition():
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)


def _touch(path: str | None) -> None:
    if path:
        try:
            Path(path).touch()
        except OSError:
            pass


# ---------------------------------------------------------------- embedded mode

_embedded: Worker | None = None
_embedded_lock = threading.Lock()


def embedded() -> Worker:
    """The API process's own worker (QUANTA_WORKER=embedded)."""
    global _embedded
    with _embedded_lock:
        if _embedded is None:
            _embedded = Worker(capacity=2, name=worker_id(), embedded=True)
        _embedded.start()
        return _embedded


# ---------------------------------------------------------------- command line


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m quanta.execution.worker",
        description="Run queued research jobs and lab jobs (simulations, risk reports, ingestion).",
    )
    parser.add_argument("--once", action="store_true", help="exit when no job is queued or running")
    parser.add_argument(
        "--concurrency",
        type=int,
        default=int(os.getenv("QUANTA_WORKER_CONCURRENCY", "2")),
        help="jobs run at once (default: QUANTA_WORKER_CONCURRENCY or 2)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)

    from quanta.db.session import initialize

    initialize()
    from quanta.execution import lab_worker

    pool = ThreadPoolExecutor(max_workers=max(1, args.concurrency), thread_name_prefix="quanta-job")
    worker = Worker(capacity=args.concurrency, executor=pool)
    labs = lab_worker.LabWorker(name=worker.id)
    lab_pools = lab_worker.pools(labs.capacity)
    labs.executors = lab_pools

    def stop(*_):
        worker.stop()
        labs.stop()

    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, stop)
    log.info(json.dumps({"event": "research_worker", "status": "started", "worker": worker.id}))
    lab_thread = threading.Thread(
        target=labs.serve, kwargs={"once": args.once}, name="quanta-lab-poll", daemon=True
    )
    lab_thread.start()
    worker.serve(once=args.once)
    if not args.once:
        labs.stop()
    lab_thread.join()
    outcome = worker.shutdown(GRACE_SECONDS)
    lab_outcome = labs.shutdown(GRACE_SECONDS)
    pool.shutdown(wait=False, cancel_futures=True)
    for one in lab_pools.values():
        one.shutdown(wait=False, cancel_futures=True)
    log.info(
        json.dumps(
            {"event": "research_worker", "status": "stopped", **outcome, "lab_jobs": lab_outcome}
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
