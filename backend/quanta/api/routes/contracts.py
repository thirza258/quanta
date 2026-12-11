"""Shared contracts API (PRD §9.2): stored simulations read as `Simulation`, `Order` and
`Execution` (contracts/schemas.py). Read only and owner-scoped; another owner's
simulation is a 404. The market simulator and the stock simulator keep their own APIs
and stored formats unchanged."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from quanta.api.dependencies import owner
from quanta.db.session import get_session
from quanta.services import contracts as service

router = APIRouter(prefix="/api/v1/contracts", tags=["Shared contracts"])

Offset = Query(0, ge=0, description="The first execution to return.")
Limit = Query(service.PAGE, ge=1, le=service.MAX_PAGE, description="Executions per page.")


@router.get("/simulations/market/{simulation_id}")
def market_simulation(
    simulation_id: str,
    offset: int = Offset,
    limit: int = Limit,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """A stored market simulation as a `Simulation`, the scripted user's orders as
    `Order`s, and one page of its tape as `Execution`s (two per trade, buy side first)."""
    return service.market_simulation(db, account, simulation_id, offset, limit)


@router.get("/simulations/paper/{run_id}")
def paper_run(
    run_id: str,
    offset: int = Offset,
    limit: int = Limit,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """A paper-trading run as a `Simulation`, its orders as `Order`s and one page of its
    fills as `Execution`s."""
    return service.paper_run(db, account, run_id, offset, limit)
