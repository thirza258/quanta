"""Research jobs: the database-backed queue that runs research runs.

Every run gets one `ResearchJob` row when it is enqueued. A worker
(quanta.execution.worker) claims a queued job atomically, renews a lease while it
works, and writes the job's final state in the same transaction as the run's. The
table is also the admission state: the queue cap counts active jobs, and one active
job per owner is a unique constraint (`active_owner`), so both hold across processes.

States: queued -> running -> completed | failed | cancelled, with running ->
cancelling -> cancelled when the owner cancels, and running -> queued when a lease
expires with attempts left. Every terminal state clears `active_owner`.

Where the worker runs (`QUANTA_WORKER`):
- embedded (default): in a background thread pool of the API process;
- external: in `python -m quanta.execution.worker`; the API only enqueues.
"""

from __future__ import annotations

import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.engine import Engine
from sqlmodel import Session
from sqlmodel import select as model_select

from quanta.db.models import ResearchJob, ResearchRun
from quanta.execution.control import Control

MODES = ("embedded", "external")
MODE = os.getenv("QUANTA_WORKER", "embedded")
# A claimed job's lease. A worker renews it every LEASE_SECONDS / 3; a job whose lease
# ran out is recovered by any worker. Shorter than the run's STALE_RUNNING (90 s), so a
# live worker's run is never reported interrupted.
LEASE_SECONDS = float(os.getenv("QUANTA_JOB_LEASE", "30"))
# Claims a job may have. A lease that runs out with attempts left re-queues the job;
# at MAX_ATTEMPTS it fails and its run is reported interrupted.
MAX_ATTEMPTS = max(1, int(os.getenv("QUANTA_JOB_ATTEMPTS", "2")))
# Wall-clock budget of one attempt, from its claim.
RUN_DEADLINE = float(os.getenv("QUANTA_RUN_DEADLINE", "900"))
# Guests get no long jobs (user decision, 2026-12-10): their deadline is the smaller of the
# two, and matches the guest study wall-time cap by default.
GUEST_RUN_DEADLINE = float(os.getenv("QUANTA_GUEST_RUN_DEADLINE", "600"))

# How often a worker checks its jobs for cancellation, the deadline and the lease.
CONTROL_SECONDS = 1.0
# How often an idle worker looks for queued jobs and expired leases.
POLL_SECONDS = float(os.getenv("QUANTA_WORKER_POLL", "1"))

QUEUED, RUNNING, CANCELLING = "queued", "running", "cancelling"
ACTIVE = (QUEUED, RUNNING, CANCELLING)
CLAIMED = (RUNNING, CANCELLING)
TERMINAL = ("cancelled", "failed", "completed")


def deadline_for(owner: str) -> float:
    """Seconds a job may run: guests get the smaller of the run and guest deadlines."""
    if owner.startswith("guest:"):
        return min(RUN_DEADLINE, GUEST_RUN_DEADLINE)
    return RUN_DEADLINE


KEY_MAX = 200

INTERRUPTED = "The server stopped before this run finished. Start it again."
CANCELLED_QUEUED = "Cancelled by its owner before it started."
CANCELLED_RUNNING = "Cancelled by its owner before it finished."

table = ResearchJob.__table__
c = table.c


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def mode() -> str:
    if MODE not in MODES:
        raise RuntimeError(f"QUANTA_WORKER must be one of {', '.join(MODES)}, not {MODE!r}.")
    return MODE


@dataclass
class Claim:
    """One attempt at a job, held by one worker. `attempts` and `worker_id` fence it:
    a write succeeds only while the job still records both."""

    job_id: str
    run_id: str
    worker_id: str
    attempts: int
    deadline_at: float
    deadline_seconds: float
    control: Control = field(default_factory=Control)
    renewed: float = field(default_factory=time.time)
    executing: bool = False
    shared: bool = False


# ---------------------------------------------------------------- views and lookups


def view(job: ResearchJob | None) -> dict | None:
    """The job as the API shows it. The worker's identity stays internal."""
    if job is None:
        return None
    return {
        "id": job.id,
        "state": job.state,
        "attempts": job.attempts,
        "deadline_at": job.deadline_at,
        "heartbeat_at": job.heartbeat_at,
        "error": job.error,
        "usage": job.usage or {},
        "created_at": job.created_at,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
    }


def for_runs(db: Session, run_ids: list[str]) -> dict[str, ResearchJob]:
    if not run_ids:
        return {}
    rows = db.exec(model_select(ResearchJob).where(ResearchJob.run_id.in_(run_ids))).all()
    return {job.run_id: job for job in rows}


def by_key(db: Session, owner: str, key: str) -> ResearchJob | None:
    return db.exec(
        model_select(ResearchJob).where(
            ResearchJob.owner == owner, ResearchJob.idempotency_key == key
        )
    ).first()


def active_count(db: Session) -> int:
    return db.exec(
        model_select(func.count()).select_from(ResearchJob).where(ResearchJob.state.in_(ACTIVE))
    ).one()


def queued_ids(engine: Engine, limit: int = 32) -> list[str]:
    with engine.connect() as connection:
        return list(
            connection.execute(
                select(c.id).where(c.state == QUEUED).order_by(c.created_at, c.id).limit(limit)
            ).scalars()
        )


def new(owner: str, run_id: str, key: str | None) -> ResearchJob:
    return ResearchJob(
        id=str(uuid.uuid4()),
        run_id=run_id,
        owner=owner,
        active_owner=owner,
        state=QUEUED,
        idempotency_key=key,
        usage={},
    )


def close(job: ResearchJob, state: str, error: str | None = None, usage: dict | None = None):
    """Move a job to a terminal state in the caller's transaction, freeing its slot."""
    job.state = state
    job.active_owner = None
    job.lease_until = None
    job.finished_at = _now()
    job.error = error
    if usage is not None:
        job.usage = usage


def close_for_runs(db: Session, run_ids: list[str], state: str, error: str) -> None:
    """Close the active jobs of runs a reader settled (see experiments._settle)."""
    for job in for_runs(db, run_ids).values():
        if job.state in ACTIVE:
            close(job, state, error)
            db.add(job)


def delete_for_runs(db: Session, run_ids: list[str]) -> None:
    for job in for_runs(db, run_ids).values():
        db.delete(job)


# ---------------------------------------------------------------- worker side


def claim(engine: Engine, worker_id: str, job_id: str | None = None) -> Claim | None:
    """Claim the oldest queued job, or `job_id` if it is still queued. Exactly one worker
    wins a job: Postgres skips rows another transaction has locked (FOR UPDATE SKIP
    LOCKED), and the UPDATE only applies while the row is still queued, which is what
    protects SQLite, where FOR UPDATE is not rendered."""
    for _ in range(8):
        with engine.begin() as connection:
            query = select(c.id, c.owner).where(c.state == QUEUED)
            if job_id is not None:
                query = query.where(c.id == job_id)
            query = query.order_by(c.created_at, c.id).limit(1).with_for_update(skip_locked=True)
            picked = connection.execute(query).first()
            if picked is None:
                return None
            found = picked.id
            now = time.time()
            deadline = deadline_for(picked.owner)
            claimed = connection.execute(
                update(table)
                .where(c.id == found, c.state == QUEUED)
                .values(
                    state=RUNNING,
                    worker_id=worker_id,
                    attempts=c.attempts + 1,
                    lease_until=now + LEASE_SECONDS,
                    heartbeat_at=now,
                    deadline_at=now + deadline,
                    started_at=func.coalesce(c.started_at, _now()),
                    error=None,
                )
            )
            if claimed.rowcount == 1:
                row = connection.execute(
                    select(c.run_id, c.attempts, c.deadline_at).where(c.id == found)
                ).one()
                return Claim(
                    job_id=found,
                    run_id=row.run_id,
                    worker_id=worker_id,
                    attempts=row.attempts,
                    deadline_at=row.deadline_at,
                    deadline_seconds=deadline,
                )
        if job_id is not None:
            return None  # another worker took it
    return None


def owned(db: Session, held: Claim) -> ResearchJob | None:
    """The job, if this attempt still holds it."""
    job = db.get(ResearchJob, held.job_id)
    if (
        job is None
        or job.state not in CLAIMED
        or job.worker_id != held.worker_id
        or job.attempts != held.attempts
    ):
        return None
    return job


def renew(engine: Engine, held: Claim, extend: bool) -> str | None:
    """Check on a claimed job; with `extend`, renew its lease and its run's heartbeat.

    Returns the job's state, or None when this attempt no longer holds it (its lease ran
    out and it was recovered, or a reader settled its run)."""
    with Session(engine) as db:
        job = owned(db, held)
        if job is None:
            return None
        if extend:
            now = time.time()
            job.lease_until = now + LEASE_SECONDS
            job.heartbeat_at = now
            db.add(job)
            if held.executing:
                run = db.get(ResearchRun, held.run_id)
                if run is not None and run.status == "running":
                    run.heartbeat_at = now
                    db.add(run)
            db.commit()
            held.renewed = now
        return job.state


def _requeue_run(run: ResearchRun) -> None:
    run.status, run.stage = "queued", "queued"
    run.progress = {"done": 0, "total": None}
    run.started_at = None
    run.heartbeat_at = time.time()


def release(engine: Engine, held: Claim) -> bool:
    """Give a claimed job back to the queue (worker shutdown); its run waits again.

    A release is not a failed attempt, so the attempt count goes back down."""
    with Session(engine) as db:
        job = owned(db, held)
        if job is None:
            return False
        job.state, job.worker_id, job.lease_until = QUEUED, None, None
        job.attempts = max(0, job.attempts - 1)
        db.add(job)
        run = db.get(ResearchRun, held.run_id)
        if run is not None and run.status in ("queued", "running"):
            _requeue_run(run)
            db.add(run)
        db.commit()
        return True


def abandon(engine: Engine, held: Claim, error: str) -> None:
    """Fail a claimed job whose run cannot execute (it was no longer queued)."""
    with Session(engine) as db:
        job = owned(db, held)
        if job is not None:
            close(job, "failed", error)
            db.add(job)
            db.commit()


def recover(engine: Engine) -> dict:
    """Recover jobs whose lease ran out: their worker died or lost the database.

    With attempts left the job is queued again and its run waits again. Otherwise the
    job fails and its run is reported interrupted, as a reader would report it. A job
    being cancelled is cancelled. Each change applies only if the row is unchanged since
    it was read, so concurrent recoverers and workers never undo each other."""
    now = time.time()
    counts = {"requeued": 0, "failed": 0, "cancelled": 0}
    with Session(engine) as db:
        expired = db.exec(
            model_select(ResearchJob).where(
                ResearchJob.state.in_(CLAIMED), ResearchJob.lease_until < now
            )
        ).all()
        for job in expired:
            run = db.get(ResearchRun, job.run_id)
            live = run is not None and run.status in ("queued", "running")
            if job.state == CANCELLING:
                outcome, values = "cancelled", _terminal("cancelled", CANCELLED_RUNNING)
            elif job.attempts < MAX_ATTEMPTS and live:
                outcome = "requeued"
                values = {"state": QUEUED, "worker_id": None, "lease_until": None}
            else:
                outcome, values = "failed", _terminal("failed", INTERRUPTED)
            changed = db.exec(
                update(table)
                .where(
                    c.id == job.id,
                    c.state == job.state,
                    c.worker_id == job.worker_id,
                    c.attempts == job.attempts,
                    c.lease_until < now,
                )
                .values(**values)
            )
            if changed.rowcount != 1:
                continue
            if live:
                if outcome == "requeued":
                    _requeue_run(run)
                elif outcome == "cancelled":
                    _end_run(run, "failed", "cancelled", CANCELLED_RUNNING)
                else:
                    _end_run(run, "interrupted", run.stage, INTERRUPTED)
                db.add(run)
            counts[outcome] += 1
        db.commit()
    return counts


def _terminal(state: str, error: str) -> dict:
    return {
        "state": state,
        "active_owner": None,
        "lease_until": None,
        "finished_at": _now(),
        "error": error,
    }


def _end_run(run: ResearchRun, status: str, stage: str | None, error: str) -> None:
    run.status, run.stage, run.error = status, stage, error
    run.finished_at = _now()


# ---------------------------------------------------------------- owner side


def cancel(db: Session, run: ResearchRun) -> ResearchJob | None:
    """Cancel a run's job. A queued job is cancelled at once, with its run; a running one
    becomes cancelling, and its worker stops it. Ended jobs are left as they are, so
    repeating the request changes nothing.

    Returns the job as this request left it (detached), not as a worker may have moved
    it since: the answer to a running job is always `cancelling`."""
    job = None
    for _ in range(3):
        job = db.exec(model_select(ResearchJob).where(ResearchJob.run_id == run.id)).first()
        if job is None or job.state not in (QUEUED, RUNNING):
            return job
        if job.state == QUEUED:
            values = _terminal("cancelled", CANCELLED_QUEUED)
            expected = QUEUED
        else:
            values = {"state": CANCELLING}
            expected = RUNNING
        changed = db.exec(update(table).where(c.id == job.id, c.state == expected).values(**values))
        if changed.rowcount == 1:
            if expected == QUEUED and run.status in ("queued", "running"):
                _end_run(run, "failed", "cancelled", CANCELLED_QUEUED)
                db.add(run)
            db.expunge(job)
            for key, value in values.items():
                setattr(job, key, value)
            db.commit()
            if expected == QUEUED:
                db.refresh(run)
            return job
        db.rollback()  # a worker moved it meanwhile: look again
        db.expire_all()
    return job
