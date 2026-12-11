"""Lab jobs: market simulations, risk reports and ingestion as queued work (labs item 9).

PRD §10.4, §12.2 and §17: long lab work runs as a job with a deadline and can be
cancelled, in its own slot, so it never blocks a research run. Research runs keep
their own queue (services/jobs.py, table `researchjob`), unchanged; lab jobs live in
the sibling table `labjob` and are executed by `execution/lab_worker.py`, in the
same worker process as research jobs but with their own claims and threads.

**A job.** `submit` registers one `LabJob` row of a kind (simulation, risk_report,
ingestion) for a subject id the result will carry. A worker claims a queued job of
one kind atomically (Postgres skips rows another transaction locked, `FOR UPDATE SKIP
LOCKED`; the UPDATE applies only while the row is still queued, which is what protects
SQLite), holds it under a lease it renews, and closes it in the same transaction that
stores the result (`complete`), fenced by its worker id and attempt. States: queued ->
running -> completed | failed | cancelled, with running -> cancelling -> cancelled when
the owner cancels, and running -> queued when a lease expires with attempts left.

**Kinds and policies.** Each kind has its own deadline (guests get the smaller of the
two, as research runs do), retry cap, threads per worker (its concurrency slot), cap
on active jobs per owner and cap on active jobs in all (`POLICIES`, from the
environment; docs/LABS_OPERATIONS.md). `research_run` is listed beside them with the
research queue's own settings, which this module never changes.

**Admission.** An active job holds one of its owner's slots of its kind:
`active_slot` is `<owner>|<kind>|<n>` for n below the cap, unique in the table, so the
cap holds across processes. Over the cap: 429. Over the kind's queue cap: 503. An
`Idempotency-Key` returns the job an earlier request with the same key started; the
same key for a different request is a 409.

**Waiting.** A POST waits up to `wait` seconds (default `QUANTA_LAB_JOB_WAIT`, 30) for
its job, then answers with the finished resource exactly as the synchronous path did
(201, or the same error status and detail), or with the job (202) when it has not
finished. `wait=0` answers 202 at once: the web app does that and polls the job.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone

from fastapi import HTTPException, Response
from sqlalchemy import func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session
from sqlmodel import select as model_select

from quanta.db.models import LabJob, ResearchJob, ResearchRun
from quanta.execution.control import Control, Stopped
from quanta.services import jobs

log = logging.getLogger("quanta.labs")

SIMULATION, RISK_REPORT, INGESTION = "simulation", "risk_report", "ingestion"
STREAM = "stream"  # a stream pipeline run (services/streams.py)
RESEARCH_RUN = "research_run"
KINDS = (SIMULATION, RISK_REPORT, INGESTION, STREAM)
ALL_KINDS = (RESEARCH_RUN, *KINDS)
NOUN = {
    SIMULATION: ("simulation", "simulations"),
    RISK_REPORT: ("risk report", "risk reports"),
    INGESTION: ("ingestion", "ingestions"),
    STREAM: ("stream run", "stream runs"),
    RESEARCH_RUN: ("research run", "research runs"),
}
PREFIX = {SIMULATION: "SIM", RISK_REPORT: "RISK", INGESTION: "INGEST", STREAM: "STREAM"}

QUEUED, RUNNING, CANCELLING = jobs.QUEUED, jobs.RUNNING, jobs.CANCELLING
COMPLETED, FAILED, CANCELLED = "completed", "failed", "cancelled"
ACTIVE = (QUEUED, RUNNING, CANCELLING)
CLAIMED = (RUNNING, CANCELLING)
TERMINAL = (COMPLETED, FAILED, CANCELLED)
STATES = (*ACTIVE, *TERMINAL)

INTERRUPTED = "The server stopped before this job finished. Start it again."
CANCELLED_QUEUED = jobs.CANCELLED_QUEUED
CANCELLED_RUNNING = jobs.CANCELLED_RUNNING
UNEXPECTED = "The job stopped unexpectedly. Start it again."
KEY_REUSED = "This Idempotency-Key was already used for another request."

# How long a POST waits for its job by default before answering 202, and at most.
WAIT_SECONDS = float(os.getenv("QUANTA_LAB_JOB_WAIT", "30"))
MAX_WAIT = 120.0


def _env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return float(raw)


@dataclass(frozen=True)
class Policy:
    """How one kind of job runs. Deadlines are seconds per attempt, from its claim."""

    kind: str
    deadline: float
    guest_deadline: float
    attempts: int
    concurrency: int
    active: int
    guest_active: int
    queue: int

    def deadline_for(self, owner: str) -> float:
        if owner.startswith("guest:"):
            return min(self.deadline, self.guest_deadline)
        return self.deadline

    def cap_for(self, owner: str) -> int:
        return self.guest_active if owner.startswith("guest:") else self.active

    def view(self) -> dict:
        return {
            "kind": self.kind,
            "deadline_seconds": self.deadline,
            "guest_deadline_seconds": min(self.deadline, self.guest_deadline),
            "attempts": self.attempts,
            "concurrency": self.concurrency,
            "active_per_owner": self.active,
            "active_per_guest": self.guest_active,
            "queue": self.queue,
        }


def _policy(kind: str, deadline: float, guest: float, attempts: int, active: int) -> Policy:
    p = f"QUANTA_{PREFIX[kind]}_JOB_"
    return Policy(
        kind=kind,
        deadline=_env(p + "DEADLINE", deadline),
        guest_deadline=_env(p + "GUEST_DEADLINE", guest),
        attempts=max(1, int(_env(p + "ATTEMPTS", attempts))),
        concurrency=max(1, int(_env(p + "CONCURRENCY", 2))),
        active=max(1, int(_env(p + "ACTIVE", active))),
        guest_active=max(1, int(_env(p + "GUEST_ACTIVE", 1))),
        queue=max(1, int(_env(p + "QUEUE", 32))),
    )


POLICIES: dict[str, Policy] = {
    SIMULATION: _policy(SIMULATION, 300, 120, 2, 2),
    RISK_REPORT: _policy(RISK_REPORT, 300, 120, 2, 2),
    # An attempt that dies resumes from the ingestion's last saved page.
    INGESTION: _policy(INGESTION, 900, 120, 3, 2),
    # A run is bounded by its own event and wall-clock limits well inside this.
    STREAM: _policy(STREAM, 120, 60, 2, 2),
}


def policy(kind: str) -> Policy:
    if kind == RESEARCH_RUN:
        # The research queue's own settings (services/jobs.py, services/experiments.py).
        from quanta.services import experiments

        return Policy(
            kind=RESEARCH_RUN,
            deadline=jobs.RUN_DEADLINE,
            guest_deadline=jobs.GUEST_RUN_DEADLINE,
            attempts=jobs.MAX_ATTEMPTS,
            concurrency=int(os.getenv("QUANTA_WORKER_CONCURRENCY", "2")),
            active=1,
            guest_active=1,
            queue=experiments.MAX_PENDING,
        )
    return POLICIES[kind]


def policies() -> dict:
    return {
        "kinds": {kind: policy(kind).view() for kind in ALL_KINDS},
        "wait_seconds": WAIT_SECONDS,
        "max_wait_seconds": MAX_WAIT,
        "lease_seconds": jobs.LEASE_SECONDS,
        "states": list(STATES),
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(value) -> str:
    """The request a job runs, as a digest: what an Idempotency-Key is checked against."""
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(data).hexdigest()


table = LabJob.__table__
c = table.c


@dataclass
class Claim:
    """One attempt at a lab job, held by one worker; `attempts` and `worker_id` fence it."""

    job_id: str
    kind: str
    subject_id: str
    owner: str
    payload: dict
    worker_id: str
    attempts: int
    deadline_at: float
    deadline_seconds: float
    control: Control = field(default_factory=Control)
    renewed: float = field(default_factory=time.time)
    progress: dict = field(default_factory=dict)
    written: dict = field(default_factory=dict)
    started: float = field(default_factory=time.perf_counter)
    cpu: float = field(default_factory=time.thread_time)

    def usage(self) -> dict:
        return {
            "wall_seconds": round(time.perf_counter() - self.started, 3),
            "cpu_seconds": round(max(0.0, time.thread_time() - self.cpu), 3),
        }


class Lost(Exception):
    """This attempt no longer holds its job: nothing it computed may be stored."""


# ---------------------------------------------------------------- views and lookups


def result_link(kind: str, subject_id: str) -> str:
    return {
        SIMULATION: f"/api/v1/simulator/markets/{subject_id}",
        RISK_REPORT: f"/api/v1/risk/reports/{subject_id}",
        INGESTION: f"/api/v1/data/jobs/{subject_id}",
        STREAM: f"/api/v1/data/streams/runs/{subject_id}",
        RESEARCH_RUN: f"/api/v1/research/runs/{subject_id}",
    }[kind]


def view(job: LabJob | None) -> dict | None:
    """The job as the API shows it. The worker's identity stays internal."""
    if job is None:
        return None
    links = {
        "self": f"/api/v1/labs/jobs/{job.id}",
        "cancel": f"/api/v1/labs/jobs/{job.id}/cancel",
    }
    if job.state == COMPLETED or job.kind == INGESTION:
        links["result"] = result_link(job.kind, job.subject_id)
    return {
        "id": job.id,
        "kind": job.kind,
        "subject_id": job.subject_id,
        "state": job.state,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "deadline_seconds": job.deadline_seconds,
        "deadline_at": job.deadline_at,
        "heartbeat_at": job.heartbeat_at,
        "progress": job.progress or {},
        "error": job.error,
        "refusal": job.refusal,
        "usage": job.usage or {},
        "created_at": job.created_at,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
        "links": links,
    }


def _research_view(job: ResearchJob, run: ResearchRun | None) -> dict:
    """A research run's job in the lab jobs' shape (read-only: research keeps its routes)."""
    progress = dict(run.progress or {}) if run is not None else {}
    if run is not None and run.stage:
        progress.setdefault("stage", run.stage)
    return {
        **jobs.view(job),
        "kind": RESEARCH_RUN,
        "subject_id": job.run_id,
        "max_attempts": jobs.MAX_ATTEMPTS,
        "deadline_seconds": jobs.deadline_for(job.owner),
        "progress": progress,
        "refusal": None,
        "links": {
            "self": result_link(RESEARCH_RUN, job.run_id),
            "cancel": f"/api/v1/research/runs/{job.run_id}/cancel",
            "result": result_link(RESEARCH_RUN, job.run_id),
        },
    }


def get(db: Session, owner: str, job_id: str) -> LabJob:
    job = db.get(LabJob, job_id)
    if job is None or job.owner != owner:
        raise HTTPException(404, "Job not found.")
    return job


def latest_for(db: Session, kind: str, subject_id: str) -> LabJob | None:
    return db.exec(
        model_select(LabJob)
        .where(LabJob.kind == kind, LabJob.subject_id == subject_id)
        .order_by(LabJob.created_at.desc(), LabJob.id)
    ).first()


def active_for(db: Session, kind: str, subject_id: str) -> LabJob | None:
    return db.exec(
        model_select(LabJob).where(
            LabJob.kind == kind, LabJob.subject_id == subject_id, LabJob.state.in_(ACTIVE)
        )
    ).first()


def list_jobs(
    db: Session, owner: str, kind: str | None = None, active: bool = False, limit: int = 50
) -> dict:
    """The owner's jobs, newest first: lab jobs and, unless another kind is asked for,
    research runs' jobs in the same shape."""
    out: list[dict] = []
    if kind != RESEARCH_RUN:
        query = model_select(LabJob).where(LabJob.owner == owner)
        if kind is not None:
            query = query.where(LabJob.kind == kind)
        if active:
            query = query.where(LabJob.state.in_(ACTIVE))
        rows = db.exec(query.order_by(LabJob.created_at.desc(), LabJob.id).limit(limit)).all()
        out.extend(view(row) for row in rows)
    if kind in (None, RESEARCH_RUN):
        query = model_select(ResearchJob).where(ResearchJob.owner == owner)
        if active:
            query = query.where(ResearchJob.state.in_(jobs.ACTIVE))
        found = db.exec(
            query.order_by(ResearchJob.created_at.desc(), ResearchJob.id).limit(limit)
        ).all()
        runs = {
            run.id: run
            for run in db.exec(
                model_select(ResearchRun).where(ResearchRun.id.in_([j.run_id for j in found]))
            ).all()
        }
        out.extend(_research_view(j, runs.get(j.run_id)) for j in found)
    out.sort(key=lambda j: (j["created_at"], j["id"]), reverse=True)
    return {"jobs": out[:limit], "kinds": list(ALL_KINDS)}


def by_key(db: Session, owner: str, key: str) -> LabJob | None:
    return db.exec(
        model_select(LabJob).where(LabJob.owner == owner, LabJob.idempotency_key == key)
    ).first()


def replay(db: Session, owner: str, key: str | None, kind: str, request: str) -> LabJob | None:
    """The job an earlier request with this key started; 409 for a different request."""
    if not key:
        return None
    job = by_key(db, owner, key)
    if job is None:
        return None
    if job.kind != kind or job.request_sha256 != request:
        raise HTTPException(409, KEY_REUSED)
    return job


def active_count(db: Session, kind: str, owner: str | None = None) -> int:
    query = (
        model_select(func.count())
        .select_from(LabJob)
        .where(LabJob.kind == kind, LabJob.state.in_(ACTIVE))
    )
    if owner is not None:
        query = query.where(LabJob.owner == owner)
    return db.exec(query).one()


def queued_ids(engine: Engine, kind: str, limit: int = 32) -> list[str]:
    with engine.connect() as connection:
        return list(
            connection.execute(
                select(c.id)
                .where(c.kind == kind, c.state == QUEUED)
                .order_by(c.created_at, c.id)
                .limit(limit)
            ).scalars()
        )


def delete_for(db: Session, kind: str, subject_id: str) -> None:
    """Forget the ended jobs of a deleted subject (the caller commits)."""
    for job in db.exec(
        model_select(LabJob).where(LabJob.kind == kind, LabJob.subject_id == subject_id)
    ).all():
        if job.state in TERMINAL:
            db.delete(job)


# ---------------------------------------------------------------- owner side


def submit(
    db: Session,
    owner: str,
    kind: str,
    payload: dict,
    *,
    subject_id: str | None = None,
    key: str | None = None,
    request: str | None = None,
    rows: tuple = (),
) -> tuple[LabJob, bool]:
    """Queue a job, with `rows` written in the same transaction. Returns the job and
    whether this request created it (False: the Idempotency-Key named an earlier one).

    Refused with 429 when the owner already has the cap of active jobs of this kind,
    503 when the kind's queue is full, 409 when the key was used for another request."""
    rule = policy(kind)
    request = request or digest({"kind": kind, "payload": payload})
    earlier = replay(db, owner, key, kind, request)
    if earlier is not None:
        return earlier, False
    if active_count(db, kind) >= rule.queue:
        noun = NOUN[kind][1]
        raise HTTPException(503, f"The queue of {noun} is full. Try again in a minute.")
    cap = rule.cap_for(owner)
    subject_id = subject_id or str(uuid.uuid4())
    for _ in range(cap + 2):
        taken = set(
            db.exec(
                model_select(LabJob.active_slot).where(
                    LabJob.owner == owner, LabJob.kind == kind, LabJob.state.in_(ACTIVE)
                )
            ).all()
        )
        free = [n for n in range(cap) if _slot(owner, kind, n) not in taken]
        if not free:
            break
        job = LabJob(
            id=str(uuid.uuid4()),
            kind=kind,
            subject_id=subject_id,
            owner=owner,
            active_slot=_slot(owner, kind, free[0]),
            state=QUEUED,
            max_attempts=rule.attempts,
            deadline_seconds=rule.deadline_for(owner),
            idempotency_key=key,
            request_sha256=request,
            payload=payload,
            progress={},
            usage={},
        )
        for row in rows:
            db.add(row)
        db.add(job)
        try:
            db.commit()
        except IntegrityError:
            # Another request took the slot, or the same key, meanwhile (maybe in
            # another process): look again.
            db.rollback()
            earlier = replay(db, owner, key, kind, request)
            if earlier is not None:
                return earlier, False
            continue
        db.refresh(job)
        if jobs.mode() == "embedded":
            dispatch(job.kind, job.id)
        return job, True
    raise over_cap(kind, cap)


def _slot(owner: str, kind: str, n: int) -> str:
    return f"{owner}|{kind}|{n}"


def over_cap(kind: str, cap: int) -> HTTPException:
    one, many = NOUN[kind]
    held = f"{cap} {one if cap == 1 else many}"
    return HTTPException(
        429,
        f"You already have {held} queued or running, the most one owner may have at "
        f"once. Wait for {'it' if cap == 1 else 'one'} to finish or cancel it, then "
        "start again.",
        headers={"Retry-After": "5"},
    )


def _terminal(state: str, error: str | None, refusal: dict | None = None) -> dict:
    return {
        "state": state,
        "active_slot": None,
        "lease_until": None,
        "finished_at": _now(),
        "error": error,
        "refusal": refusal,
    }


def cancel(db: Session, owner: str, job_id: str) -> LabJob:
    """Cancel a job. A queued job is cancelled at once; a running one becomes cancelling
    and its worker stops it at its next safe point. Ended jobs are left as they are, so
    repeating the request changes nothing. Returns the job as this request left it."""
    job = get(db, owner, job_id)
    for _ in range(3):
        if job.state not in (QUEUED, RUNNING):
            return job
        if job.state == QUEUED:
            values, expected = _terminal(CANCELLED, CANCELLED_QUEUED), QUEUED
        else:
            values, expected = {"state": CANCELLING}, RUNNING
        changed = db.exec(update(table).where(c.id == job.id, c.state == expected).values(**values))
        if changed.rowcount == 1:
            if expected == QUEUED:
                _settled(db, job, CANCELLED, CANCELLED_QUEUED)
            db.commit()
            db.expire_all()
            return db.get(LabJob, job.id)
        db.rollback()  # a worker moved it meanwhile: look again
        db.expire_all()
        job = db.get(LabJob, job_id)
    return job


def _settled(db: Session, job: LabJob, outcome: str, message: str) -> None:
    """Tell the kind a job ended without its worker (cancelled while queued, recovered):
    an ingestion record says so. Simulations and reports have nothing to undo."""
    if job.kind == INGESTION:
        from quanta.services import ingestion

        ingestion.job_settled(db, job.subject_id, outcome, message)


def wait(engine: Engine, job_id: str, seconds: float) -> LabJob | None:
    """The job once it ended, or as it is after `seconds`."""
    deadline = time.monotonic() + max(0.0, seconds)
    pause = 0.02
    while True:
        with Session(engine) as db:
            job = db.get(LabJob, job_id)
            if job is None or job.state in TERMINAL or time.monotonic() >= deadline:
                if job is not None:
                    db.expunge(job)
                return job
        time.sleep(min(pause, max(0.0, deadline - time.monotonic())))
        pause = min(0.25, pause * 1.5)


def respond(
    db: Session,
    owner: str,
    response: Response,
    job: LabJob,
    seconds: float | None,
    resource,
    status: int = 201,
):
    """Answer a POST that queued (or replayed) `job`: wait up to `seconds`, then return
    what the synchronous path returned (`resource(subject_id)`, with `status`), raise
    the refusal it would have raised, or return the job (202) if it has not ended."""
    from quanta.db.session import engine

    seconds = WAIT_SECONDS if seconds is None else min(seconds, MAX_WAIT)
    ended = wait(engine, job.id, seconds) if seconds > 0 else job
    ended = ended or job
    if ended.state in TERMINAL:
        if ended.refusal:
            raise HTTPException(ended.refusal["status"], ended.refusal["detail"])
        if ended.state == COMPLETED or ended.kind == INGESTION:
            db.expire_all()
            response.status_code = status
            return resource(ended.subject_id)
        if ended.state == CANCELLED:
            raise HTTPException(409, ended.error or CANCELLED_RUNNING)
        raise HTTPException(500, ended.error or UNEXPECTED)
    response.status_code = 202
    response.headers["Location"] = f"/api/v1/labs/jobs/{ended.id}"
    return view(ended)


# ---------------------------------------------------------------- worker side


def claim(engine: Engine, worker_id: str, kind: str, job_id: str | None = None) -> Claim | None:
    """Claim the oldest queued job of `kind`, or `job_id` if it is still queued.

    Exactly one worker wins a job: Postgres skips rows another transaction has locked
    (FOR UPDATE SKIP LOCKED), and the UPDATE only applies while the row is still
    queued, which is what protects SQLite, where FOR UPDATE is not rendered."""
    for _ in range(8):
        with engine.begin() as connection:
            query = select(c.id, c.deadline_seconds).where(c.kind == kind, c.state == QUEUED)
            if job_id is not None:
                query = query.where(c.id == job_id)
            query = query.order_by(c.created_at, c.id).limit(1).with_for_update(skip_locked=True)
            picked = connection.execute(query).first()
            if picked is None:
                return None
            now = time.time()
            claimed = connection.execute(
                update(table)
                .where(c.id == picked.id, c.state == QUEUED)
                .values(
                    state=RUNNING,
                    worker_id=worker_id,
                    attempts=c.attempts + 1,
                    lease_until=now + jobs.LEASE_SECONDS,
                    heartbeat_at=now,
                    deadline_at=now + picked.deadline_seconds,
                    started_at=func.coalesce(c.started_at, _now()),
                    error=None,
                )
            )
            if claimed.rowcount == 1:
                row = connection.execute(
                    select(
                        c.subject_id, c.owner, c.payload, c.attempts, c.deadline_at, c.progress
                    ).where(c.id == picked.id)
                ).one()
                return Claim(
                    job_id=picked.id,
                    kind=kind,
                    subject_id=row.subject_id,
                    owner=row.owner,
                    payload=row.payload,
                    worker_id=worker_id,
                    attempts=row.attempts,
                    deadline_at=row.deadline_at,
                    deadline_seconds=picked.deadline_seconds,
                    progress=dict(row.progress or {}),
                    written=dict(row.progress or {}),
                )
        if job_id is not None:
            return None  # another worker took it
    return None


def _held(held: Claim):
    """The WHERE clause of a write this attempt may make: it still holds the job."""
    return (
        c.id == held.job_id,
        c.state.in_(CLAIMED),
        c.worker_id == held.worker_id,
        c.attempts == held.attempts,
    )


def renew(engine: Engine, held: Claim, extend: bool) -> str | None:
    """Check on a claimed job; with `extend` renew its lease; write new progress.

    Returns the job's state, or None when this attempt no longer holds it."""
    with engine.begin() as connection:
        state = connection.execute(select(c.state).where(*_held(held))).scalar()
        if state is None:
            return None
        values = {}
        now = time.time()
        if extend:
            values.update(lease_until=now + jobs.LEASE_SECONDS, heartbeat_at=now)
        progress = dict(held.progress)
        if progress != held.written:
            values["progress"] = progress
        if values:
            connection.execute(update(table).where(*_held(held)).values(**values))
            if extend:
                held.renewed = now
            held.written = progress
        return state


def complete(db: Session, held: Claim) -> None:
    """Close the job as completed in the caller's transaction, which stores its result.

    Raises Lost when this attempt no longer holds the job: the caller rolls back, so a
    worker whose lease ran out never stores a second result. Raises Stopped("cancelled")
    when the owner cancelled after the job's last safe point but before this commit: the
    caller rolls back, the worker closes the job as cancelled, and nothing is stored."""
    values = _terminal(COMPLETED, None) | {"usage": held.usage(), "progress": dict(held.progress)}
    changed = db.exec(update(table).where(*_held(held), c.state == RUNNING).values(**values))
    if changed.rowcount == 1:
        return
    state = db.exec(select(c.state).where(*_held(held))).first()
    if state is not None and state[0] == CANCELLING:
        raise Stopped("cancelled")
    raise Lost(held.job_id)


def finish(
    engine: Engine,
    held: Claim,
    state: str,
    error: str | None = None,
    refusal: dict | None = None,
) -> bool:
    """Close a claimed job (fenced). False when it was closed already or is no longer
    this attempt's (a `complete` in the result's transaction, or a recovery)."""
    values = _terminal(state, error, refusal) | {
        "usage": held.usage(),
        "progress": dict(held.progress),
    }
    with engine.begin() as connection:
        changed = connection.execute(update(table).where(*_held(held)).values(**values))
        return changed.rowcount == 1


def release(engine: Engine, held: Claim) -> bool:
    """Give a claimed job back to the queue (worker shutdown). A release is not a failed
    attempt, so the attempt count goes back down."""
    with engine.begin() as connection:
        cancelled = connection.execute(
            update(table)
            .where(*_held(held), c.state == CANCELLING)
            .values(**_terminal(CANCELLED, CANCELLED_RUNNING), usage=held.usage())
        )
        if cancelled.rowcount == 1:
            # Its owner cancelled it meanwhile: it does not go back to the queue.
            with Session(bind=connection) as db:
                job = db.get(LabJob, held.job_id)
                if job is not None:
                    _settled(db, job, CANCELLED, CANCELLED_RUNNING)
                    db.flush()
            return True
        changed = connection.execute(
            update(table)
            .where(*_held(held))
            .values(
                state=QUEUED,
                worker_id=None,
                lease_until=None,
                attempts=max(0, held.attempts - 1),  # fenced: the row still has held.attempts
            )
        )
        return changed.rowcount == 1


def recover(engine: Engine) -> dict:
    """Recover jobs whose lease ran out: their worker died or lost the database.

    With attempts left the job is queued again (an ingestion resumes from its last
    saved page). Otherwise it fails. A job being cancelled is cancelled. Each change
    applies only if the row is unchanged since it was read, so concurrent recoverers
    and workers never undo each other."""
    now = time.time()
    counts = {"requeued": 0, "failed": 0, "cancelled": 0}
    with Session(engine) as db:
        expired = db.exec(
            model_select(LabJob).where(LabJob.state.in_(CLAIMED), LabJob.lease_until < now)
        ).all()
        for job in expired:
            if job.state == CANCELLING:
                outcome, values = CANCELLED, _terminal(CANCELLED, CANCELLED_RUNNING)
            elif job.attempts < job.max_attempts:
                outcome = "requeued"
                values = {"state": QUEUED, "worker_id": None, "lease_until": None}
            else:
                outcome, values = FAILED, _terminal(FAILED, INTERRUPTED)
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
            _settled(db, job, outcome, values.get("error") or "")
            counts[outcome] += 1
        db.commit()
    return counts


# ---------------------------------------------------------------- embedded mode

_executors: dict[str, ThreadPoolExecutor] = {}
_dispatched: set[str] = set()
_dispatch_lock = threading.Lock()


def executor(kind: str) -> ThreadPoolExecutor:
    """This process's threads for one kind: its concurrency slot (embedded mode)."""
    with _dispatch_lock:
        pool = _executors.get(kind)
        if pool is None:
            pool = ThreadPoolExecutor(
                max_workers=policy(kind).concurrency, thread_name_prefix=f"quanta-{kind}"
            )
            _executors[kind] = pool
        return pool


def dispatch(kind: str, job_id: str) -> None:
    """Embedded mode: have this process's lab worker claim and run `job_id`.

    Submitting is not claiming: until a thread claims it, the job stays queued and any
    worker may take it. A job already submitted here is not submitted twice."""
    with _dispatch_lock:
        if job_id in _dispatched:
            return
        _dispatched.add(job_id)
    try:
        executor(kind).submit(_work, kind, job_id)
    except BaseException:
        with _dispatch_lock:
            _dispatched.discard(job_id)
        raise


def _work(kind: str, job_id: str) -> None:
    from quanta.execution import lab_worker

    try:
        lab_worker.embedded().run_job(kind, job_id)
    except Exception:
        log.exception("lab job %s failed", job_id)
    finally:
        with _dispatch_lock:
            _dispatched.discard(job_id)


def idle(timeout: float = 60.0) -> bool:
    """Wait until no lab job this process submitted is pending or running (tests)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        with _dispatch_lock:
            if not _dispatched:
                return True
        time.sleep(0.05)
    return False


def start_workers() -> None:
    """At API start-up: host the embedded lab worker, unless an external one runs jobs."""
    if jobs.mode() == "embedded":
        from quanta.execution import lab_worker

        lab_worker.embedded()
