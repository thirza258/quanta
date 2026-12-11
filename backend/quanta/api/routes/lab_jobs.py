"""Lab jobs API (labs item 9): the status and cancellation of queued lab work.

Market simulations, risk reports and ingestion run as jobs (services/labjobs.py).
Their POST routes answer with the finished resource when the job ends within `wait`
seconds, and otherwise with the job (202), whose state and progress are read here
until it ends. Every job is its owner's: another owner's is a 404.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query
from sqlmodel import Session

from quanta.api.dependencies import owner
from quanta.db.session import get_session
from quanta.services import jobs, labjobs

router = APIRouter(prefix="/api/v1/labs/jobs", tags=["Lab jobs"])

# The research routes' key rule: printable ASCII, no spaces, at most jobs.KEY_MAX.
IdempotencyKey = Header(
    None,
    alias="Idempotency-Key",
    min_length=1,
    max_length=jobs.KEY_MAX,
    pattern=r"^[\x21-\x7e]+$",
)
# How long a POST waits for its job before answering 202; 0 answers 202 at once.
Wait = Query(
    None,
    ge=0,
    le=labjobs.MAX_WAIT,
    description="Seconds to wait for the job before answering 202 with it "
    f"(default {labjobs.WAIT_SECONDS:g}; 0 answers at once).",
)


@router.get("")
def list_jobs(
    kind: str | None = Query(None, pattern="^(research_run|simulation|risk_report|ingestion)$"),
    active: bool = Query(False, description="Only queued, running and cancelling jobs."),
    limit: int = Query(50, ge=1, le=200),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """The owner's jobs of every kind, newest first (research runs' jobs read-only)."""
    return labjobs.list_jobs(db, account, kind, active, limit)


@router.get("/policies")
def policies():
    """Each kind's deadline, guest deadline, attempts, concurrency and caps."""
    return labjobs.policies()


@router.get("/{job_id}")
def job(job_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """State (queued, running, cancelling, completed, failed, cancelled), progress, error."""
    return labjobs.view(labjobs.get(db, account, job_id))


@router.post("/{job_id}/cancel", status_code=202)
def cancel(job_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """Cancel a job: a queued one at once, a running one at its next safe point
    (`cancelling` until then). An ended job is left as it is."""
    return labjobs.view(labjobs.cancel(db, account, job_id))
