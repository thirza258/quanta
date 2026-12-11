"""Simulated executions of research runs (labs M18A, PRD §6.2 D "Execution").

The research backtest fills every order at the next bar's open with fixed costs, so a
run has no realized slippage and no fill ratio of its own. A stored market simulation
(M10) can be linked to a completed run as its execution: the owner asserts that the
simulation's parent orders (TWAP, VWAP, POV or implementation shortfall agents) stand for
the run's trades. Nothing is inferred: a run with no link is "not simulated".

- **The link** is an M1 `Artifact` of kind `simulated_execution`, a receipt with no
  stored bytes. Its producer is the simulation; its provenance names the run (so it is
  part of the run's lineage, `artifacts.linked_to_run`) and freezes what was measured
  when it was linked, from the simulation's execution report
  (`domain/marketsim/analytics.py`). The comparison reads the frozen figures, so a
  deleted simulation or a large result file never changes or slows it.
- **Realized slippage** is the parent orders' slippage in bps against the arrival mid,
  weighted by the quantity each filled. **Fill ratio** is the quantity filled over the
  quantity the parent orders asked for. Both are measured on the simulated book: they
  are simulated, not market data.
- A simulation with no parent order is linked but "not measured"; one whose parent
  orders filled nothing has a fill ratio of 0 and no slippage.
- Linking the same simulation to the same run again returns the existing link. A run's
  latest link is the one the comparison shows. Deleting the run's experiment deletes its
  links (`artifacts.delete_for_experiment`).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from quanta.db.models import Artifact
from quanta.domain.marketsim import analytics
from quanta.domain.research import provenance
from quanta.services import artifacts, datasets

NOT_SIMULATED = (
    "Not simulated: no market-simulator execution is linked to this run, and the research "
    "backtest fills every order at the next open with fixed costs."
)
NOT_MEASURED = (
    "Not measured: the linked simulation has no parent order (TWAP, VWAP, POV or "
    "implementation shortfall), so there is no slippage or fill ratio to measure."
)
NO_FILLS = "Undefined: the linked simulation's parent orders filled nothing."


class LinkRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    simulation_id: str = Field(min_length=1, max_length=64)


def summarize(rows: list[dict]) -> dict:
    """Realized slippage and fill ratio over a simulation report's parent orders."""
    if not rows:
        return {
            "measured": False,
            "orders": 0,
            "quantity": 0,
            "filled": 0,
            "fill_ratio": None,
            "slippage_bps": None,
            "total_cost_bps": None,
            "reason": NOT_MEASURED,
        }
    quantity = sum(row["quantity"] for row in rows)
    filled = sum(row["filled"] for row in rows)
    priced = [row for row in rows if row.get("slippage_bps") is not None and row["filled"]]
    weight = sum(row["filled"] for row in priced)
    return {
        "measured": True,
        "orders": len(rows),
        "quantity": quantity,
        "filled": filled,
        "fill_ratio": filled / quantity if quantity else None,
        "slippage_bps": sum(row["slippage_bps"] * row["filled"] for row in priced) / weight
        if weight
        else None,
        "total_cost_bps": sum(row["total_cost_bps"] * row["filled"] for row in priced) / weight
        if weight
        else None,
        "reason": None if weight else NO_FILLS,
    }


def _view(row: Artifact) -> dict:
    p = row.provenance
    return {
        "id": row.id,
        "run_id": p["run_id"],
        "simulation_id": p["simulation_id"],
        "linked_at": p["linked_at"],
        "simulated": True,
        "label": p["label"],
        **p["execution"],
    }


def _links(db: Session, owner: str) -> list[Artifact]:
    return list(
        db.exec(
            select(Artifact)
            .where(Artifact.owner == owner, Artifact.kind == artifacts.SIMULATED_EXECUTION)
            .order_by(Artifact.created_at, Artifact.id)
        ).all()
    )


def for_runs(db: Session, owner: str, run_ids: list[str]) -> dict[str, dict]:
    """Each run's latest linked execution, by run id; runs with none are left out."""
    wanted = set(run_ids)
    found: dict[str, dict] = {}
    for row in _links(db, owner):  # oldest first: a later link replaces an earlier one
        run_id = (row.provenance or {}).get("run_id")
        if run_id in wanted:
            found[run_id] = _view(row)
    return found


def link(db: Session, owner: str, run_id: str, payload: LinkRequest) -> dict:
    """Link one of the owner's stored simulations to one of their completed runs (201)."""
    from quanta.services import experiments, market_sim

    run = experiments._owned_run(db, owner, run_id)
    experiments._settle(db, [run])
    if run.status != "completed":
        raise HTTPException(
            409, f"Run {run.number} is {run.status}. Only a completed run takes an execution."
        )
    row = market_sim._row(db, owner, payload.simulation_id)
    report = market_sim.report(db, owner, payload.simulation_id)
    measured = summarize(report["execution"])
    record = {
        "run_id": run.id,
        "run_number": run.number,
        "experiment_id": run.experiment_id,
        "simulation_id": row.id,
        "simulation_sha256": row.sha256,
        "simulation_result_sha256": row.provenance.get("result_sha256"),
        "market_model_version": report.get("market_model_version"),
        "label": analytics.LABEL,
        "execution": measured,
    }
    sha256 = provenance.digest(record)
    query = select(Artifact).where(
        Artifact.producer_kind == datasets.SIMULATION,
        Artifact.producer_id == row.id,
        Artifact.kind == artifacts.SIMULATED_EXECUTION,
        Artifact.sha256 == sha256,
    )
    found = db.exec(query).first()
    if found is not None:
        return _view(found)
    linked = Artifact(
        id=str(uuid.uuid4()),
        owner=owner,
        kind=artifacts.SIMULATED_EXECUTION,
        sha256=sha256,
        size=len(provenance.canonical(record)),
        media_type="application/json",
        storage_ref=None,
        producer_kind=datasets.SIMULATION,
        producer_id=row.id,
        provenance={**record, "linked_at": datetime.now(timezone.utc).isoformat()},
    )
    db.add(linked)
    try:
        db.commit()
    except IntegrityError:
        # The same link was made by a concurrent request.
        db.rollback()
        return _view(db.exec(query).one())
    db.refresh(linked)
    return _view(linked)
