"""Market simulator API (M10): owner-scoped simulations of agents around the order book.

Under the existing simulator prefix, so the no-store rule for `/api/v1/simulator`
already covers it. Simulations run as queued lab jobs within hard limits (labs item
9): a create answers with the stored simulation when its job ends within `wait`
seconds, as before, and otherwise with the job (202; GET /api/v1/labs/jobs/{id}).
Every response is labelled simulated (docs/MARKET_SIMULATOR.md, "API").
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlmodel import Session

from quanta.api.dependencies import key, owner
from quanta.api.routes.lab_jobs import IdempotencyKey, Wait
from quanta.core import auth
from quanta.core.limits import limiter
from quanta.db.models import User
from quanta.db.session import get_session
from quanta.domain.marketsim.config import SimulationConfig
from quanta.services import labjobs, model_signals
from quanta.services import market_sim as service

router = APIRouter(prefix="/api/v1/simulator/markets", tags=["Market simulator"])


def _limit(request: Request, user: User | None):
    # Each create or replay runs a whole simulation in the request; a delete shares the budget.
    limiter.check(key(request, "marketsim", user), maximum=20, seconds=60)


@router.get("/defaults")
def defaults():
    """The default configuration, the agent kinds, the hard limits and the refusal codes."""
    return service.defaults()


@router.post("/signal-agent")
def signal_agent(
    payload: model_signals.FromModel,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """A `signal` agent that replays a registered model version's positions.

    The version must be the caller's and in Staging or Production-ready (PRD §6.2E:
    staging is "available for controlled simulation"); otherwise 404 or 409. Its
    strategy runs in the sandbox on the dataset version it was trained on, and the
    answer is an agent configuration to add to a simulation: it stores no simulation."""
    _limit(request, user)
    return model_signals.signal_agent(db, account, payload)


@router.post("", status_code=201)
def create(
    payload: SimulationConfig,
    request: Request,
    response: Response,
    wait: float | None = Wait,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
    idempotency_key: str | None = IdempotencyKey,
):
    """Queue a simulation, then keep it. Over a hard limit: 422 with the limit's code.

    201 with the stored simulation when its job ends within `wait` seconds; otherwise
    202 with the job. An Idempotency-Key returns the job an earlier request started."""
    _limit(request, user)
    job = service.submit(db, account, payload, idempotency_key)
    return labjobs.respond(
        db, account, response, job, wait, lambda sid: service.summary(db, account, sid)
    )


@router.get("")
def simulations(account: str = Depends(owner), db: Session = Depends(get_session)):
    return service.list_simulations(db, account)


@router.get("/{simulation_id}")
def simulation(
    simulation_id: str, account: str = Depends(owner), db: Session = Depends(get_session)
):
    """Configuration, versions, session phases, auctions and every participant's account."""
    return service.get(db, account, simulation_id)


@router.get("/{simulation_id}/tape")
def tape(
    simulation_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(service.PAGE, ge=1, le=service.MAX_PAGE),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """The trades, in order, a page at a time."""
    return service.tape(db, account, simulation_id, offset, limit)


@router.get("/{simulation_id}/snapshots")
def snapshots(
    simulation_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(service.PAGE, ge=1, le=service.MAX_PAGE),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """L2 snapshots (with the indicative price during a call), a page at a time."""
    return service.snapshots(db, account, simulation_id, offset, limit)


@router.get("/{simulation_id}/l3")
def order_book(
    simulation_id: str,
    index: int = Query(0, ge=0),
    levels: int = Query(5, ge=1, le=service.l3.MAX_LEVELS),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """The resting orders of the top levels at snapshot `index`, with queue positions,
    rebuilt from the stored event log. Others' hidden quantity is never sent."""
    return service.order_book(db, account, simulation_id, index, levels)


@router.get("/{simulation_id}/analytics")
def analytics(
    simulation_id: str, account: str = Depends(owner), db: Session = Depends(get_session)
):
    """Execution cost, impact and participation, measured on the simulated book."""
    return service.report(db, account, simulation_id)


@router.post("/{simulation_id}/replay")
def replay(
    simulation_id: str,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Run the stored configuration and seed again and say whether the result is identical."""
    _limit(request, user)
    return service.replay(db, account, simulation_id)


@router.delete("/{simulation_id}", status_code=204)
def delete(
    simulation_id: str,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Delete a simulation; its stored result goes too unless another simulation shares it."""
    _limit(request, user)
    service.delete(db, account, simulation_id)
    return Response(status_code=204)
