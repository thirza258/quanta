"""A registered model as a market-simulator participant (labs PRD §6.2E: Staging means
"available for controlled simulation"; §9.1 step 5: simulate execution).

A model version is a strategy configuration trained on a dataset version. Its signals
are recomputed here: the version's frozen strategy code and parameters run in the
sandbox on the exact bars of the dataset version it read, verified by digest. The long
or flat signal of bar t sets the position held over bar t + 1, as in the research
backtest (`metrics.evaluate`). The positions become a `signal` agent's schedule of
target positions, one bar every `bar_ms` of simulated time.

The schedule is written into the agent's configuration with the version it came from,
so the simulation needs neither the registry nor the sandbox to replay: demoting or
archiving the model later changes nothing in a stored run.

What such a run measures: the cost and market impact of executing the model's position
changes in a simulated market. The signals come from the model's own dataset and the
prices from the simulation, so the run says nothing about the model's returns.
"""

from __future__ import annotations

import hashlib
import json

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session

from quanta.db.models import DatasetVersion, Model, ModelVersion, ResearchRun
from quanta.domain.analytics import strategy_data
from quanta.domain.marketsim.config import MAX_SESSION_S, MAX_SIGNAL_POINTS
from quanta.domain.research.spec import ExperimentSpec
from quanta.execution import runner
from quanta.services import artifacts, datasets, experiments

SIMULATION_STAGES = ("staging", "production_ready")
EVIDENCE = (
    "The target positions come from the model's own dataset and the prices from the "
    "simulation. The run measures the cost and market impact of executing the model's "
    "position changes, not the model's returns."
)


class FromModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_version_id: str = Field(min_length=1, max_length=64)
    # Shares held while the model is long; a multiple of the simulation's lot size.
    quantity: int = Field(1_000, ge=1, le=100_000_000)
    # Simulated time per research bar, and when the first bar starts.
    bar_ms: int = Field(30_000, ge=1_000, le=3_600_000)
    start_ms: int = Field(60_000, ge=0, le=MAX_SESSION_S * 1000)
    # The most recent bars to replay; the schedule must fit in the session.
    bars: int = Field(60, ge=2, le=MAX_SIGNAL_POINTS)
    # Largest order per decision; defaults to the whole position change.
    size: int | None = Field(None, ge=1, le=100_000_000)


def _owned(db: Session, owner: str, version_id: str) -> ModelVersion:
    version = db.get(ModelVersion, version_id)
    if version is None or version.owner != owner:
        raise HTTPException(404, "Model version not found.")
    return version


def _bars(db: Session, version: ModelVersion, run: ResearchRun, spec: ExperimentSpec):
    row = db.get(DatasetVersion, version.dataset_version_id)
    if row is None:
        raise HTTPException(
            409, "The dataset version this model was trained on is no longer registered."
        )
    pin = experiments._pin(row)
    if row.kind == datasets.SNAPSHOT:
        frozen = (run.spec or {}).get("dataset_version") or {}
        pin.update(security_id=frozen.get("security_id"), store=frozen.get("store"))
    try:
        _, _, bars = experiments._pinned(pin, spec)
    except (ValueError, artifacts.ContentNotRetained, artifacts.ContentMismatch) as error:
        raise HTTPException(409, f"The model's training data cannot be read: {error}") from None
    return bars


def signal_agent(db: Session, owner: str, request: FromModel) -> dict:
    """A `signal` agent configuration that replays a staging model's positions."""
    version = _owned(db, owner, request.model_version_id)
    if version.stage not in SIMULATION_STAGES:
        raise HTTPException(
            409,
            f"Version {version.version} is in {version.stage.replace('_', ' ')}. Only a "
            "version in Staging or Production-ready is available for simulation: promote "
            "it first.",
        )
    model = db.get(Model, version.model_id)
    run = db.get(ResearchRun, version.run_id)
    if model is None or run is None or not (run.spec or {}).get("experiment"):
        raise HTTPException(409, "The run this version was trained by is no longer available.")
    spec = ExperimentSpec.model_validate(run.spec["experiment"])
    bars = _bars(db, version, run, spec)
    data = strategy_data(bars, spec.dataset.params.window, spec.features)
    try:
        output = runner.run(spec.strategy.code, data, dict(version.parameters))
    except runner.ExecutionError as error:
        raise HTTPException(409, f"The model's strategy could not run: {error}") from None
    signals = [bool(s) for s in output["signals"]]
    if len(signals) != len(bars):
        raise HTTPException(409, "The model's strategy returned one signal per bar only partly.")
    # Bar t is held as signal t - 1 said (no position on the first bar).
    held = [False] + signals[:-1]
    window = list(range(max(0, len(bars) - request.bars), len(bars)))
    end_ms = request.start_ms + (len(window) - 1) * request.bar_ms
    if end_ms > MAX_SESSION_S * 1000:
        raise HTTPException(422, "The schedule ends after the longest session: use fewer bars.")
    points, previous = [], None
    for k, t in enumerate(window):
        target = request.quantity if held[t] else 0
        if target != previous:
            points.append({"at_ms": request.start_ms + k * request.bar_ms, "target": target})
            previous = target
    digest = hashlib.sha256(json.dumps(signals, separators=(",", ":")).encode()).hexdigest()
    name = f"{model.name} v{version.version}"[:60]
    return {
        "agent": {
            "kind": "signal",
            "name": name,
            "points": points,
            "size": request.size or request.quantity,
            "max_inventory": request.quantity,
            "source": {
                "model_id": model.id,
                "model_version_id": version.id,
                "version": version.version,
                "stage": version.stage,
                "dataset_version_id": version.dataset_version_id,
                "signals_sha256": digest,
                "bars": len(window),
                "bar_ms": request.bar_ms,
                "first_bar": str(bars[window[0]]["time"]),
                "last_bar": str(bars[window[-1]]["time"]),
                "synthetic": bool(version.synthetic),
            },
        },
        "schedule_end_ms": end_ms,
        "evidence": EVIDENCE,
    }
