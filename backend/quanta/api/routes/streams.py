"""Stream pipelines API (PRD §8.2E): templates, validation and owner-scoped runs.

Runs are queued lab jobs (services/labjobs.py, kind `stream`): a start answers with the
stored run when its job ends within `wait` seconds and otherwise with the job (202;
GET /api/v1/labs/jobs/{id}). Every run is labelled with what it read: a simulated
source is synthetic, never market data (docs/DATA_LAB.md, "Streaming pipelines").
"""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from sqlmodel import Session

from quanta.api.dependencies import key, owner
from quanta.api.routes.lab_jobs import IdempotencyKey, Wait
from quanta.core import auth
from quanta.core.limits import limiter
from quanta.db.models import User
from quanta.db.session import get_session
from quanta.services import labjobs, market_sim
from quanta.services import streams as service

router = APIRouter(prefix="/api/v1/data/streams", tags=["Stream pipelines"])


def _limit(request: Request, user: User | None):
    # Each start runs a pipeline (or a simulation); a delete shares the budget.
    limiter.check(key(request, "streams", user), maximum=20, seconds=60)


@router.get("/templates")
def templates():
    """The starting pipelines, the node types, dead-letter reasons and a run's limits."""
    return service.templates()


@router.post("/validate")
def validate(spec: dict = Body(...)):
    """Every problem with a specification as `{path, message}`, without running it, and
    the stages' order when it is valid."""
    return service.validate(spec)


@router.post("/runs", status_code=201)
def start(
    payload: service.RunRequest,
    request: Request,
    response: Response,
    wait: float | None = Wait,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
    idempotency_key: str | None = IdempotencyKey,
):
    """Queue a run, then keep it. An invalid specification: 422 with every problem.

    201 with the stored run when its job ends within `wait` seconds; otherwise 202 with
    the job. An Idempotency-Key returns the job an earlier request started."""
    _limit(request, user)
    job = service.submit(db, account, payload, idempotency_key)
    return labjobs.respond(
        db, account, response, job, wait, lambda rid: service.summary(db, account, rid)
    )


@router.get("/runs")
def runs(account: str = Depends(owner), db: Session = Depends(get_session)):
    return service.list_runs(db, account)


@router.get("/runs/{run_id}")
def run(run_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """The run and its document: stage metrics, timeline, dead letters, late events,
    sink events and any simulation configuration a simulator sink made ready."""
    return service.get(db, account, run_id)


@router.post("/runs/{run_id}/simulations", status_code=201)
def simulate(
    run_id: str,
    request: Request,
    response: Response,
    sink: str | None = Query(None, description="The simulator sink (default: the first)."),
    wait: float | None = Wait,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
    idempotency_key: str | None = IdempotencyKey,
):
    """Queue the market simulation a simulator sink made ready, as POST
    /api/v1/simulator/markets would; its provenance names this run."""
    _limit(request, user)
    job = service.simulate(db, account, run_id, sink, idempotency_key)
    return labjobs.respond(
        db, account, response, job, wait, lambda sid: market_sim.summary(db, account, sid)
    )


@router.delete("/runs/{run_id}", status_code=204)
def delete(
    run_id: str,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Delete a run; its document goes too unless another run shares it."""
    _limit(request, user)
    service.delete(db, account, run_id)
    return Response(status_code=204)
