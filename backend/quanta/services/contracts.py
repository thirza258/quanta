"""Stored simulations read as the shared contracts (PRD §9.2; contracts/schemas.py).

Read only. A market simulation is loaded through the market simulator's own owner
check and digest check, a paper-trading run through the stock simulator's owner check;
neither service changes, and nothing is written. Another owner's simulation is a 404.
"""

from __future__ import annotations

from sqlmodel import Session

from quanta.contracts import adapters
from quanta.domain.marketsim import analytics
from quanta.services import market_sim, simulator_queries

PAGE, MAX_PAGE = 500, 5_000


def _page(simulation, orders, executions, total: int, offset: int, limit: int) -> dict:
    return {
        "simulation": simulation.model_dump(mode="json"),
        "orders": [o.model_dump(mode="json") for o in orders],
        "executions": [e.model_dump(mode="json") for e in executions],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


def market_simulation(db: Session, owner: str, simulation_id: str, offset: int, limit: int):
    """A stored market simulation, its user's orders and one page of its executions."""
    row = market_sim._row(db, owner, simulation_id)
    result = market_sim._result(row)
    scale = adapters.market_sim_price_scale(row.provenance["config"])
    simulation = adapters.market_sim_simulation(
        simulation_id=row.id,
        created_at=row.created_at,
        recorded=row.provenance,
        label=analytics.LABEL,
        result=result,
    )
    return _page(
        simulation,
        adapters.market_sim_orders(result, price_scale=scale),
        adapters.market_sim_executions(result, price_scale=scale, offset=offset, limit=limit),
        simulation.executions,
        offset,
        limit,
    )


def paper_run(db: Session, owner: str, run_id: str, offset: int, limit: int):
    """A paper-trading run, its orders and one page of its fills."""
    run = simulator_queries.run_for(db, run_id, owner)
    state = run.state
    fills = state.get("fills", [])
    return _page(
        adapters.paper_simulation(run_id=run.id, created_at=run.created_at, state=state),
        [adapters.paper_order(order) for order in state.get("orders", [])],
        [adapters.paper_execution(fill) for fill in fills[offset : offset + limit]],
        len(fills),
        offset,
        limit,
    )
