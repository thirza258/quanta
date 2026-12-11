"""Model registry (labs M8): versioned models with an audited lifecycle.

A *model* is a name, per owner, that groups numbered *versions*. A version is a
configuration of Quanta's built-in strategy types, never user-supplied training code:
the experiment's own strategy with fixed parameters, registered from the completed run
that trained it. That run is an experiment run (its train/test-selected or its base
configuration) or an M7 study (the parameters of one complete trial, the best by
default; a multi-objective study has no best, so its version names a trial of its
Pareto front, labs M14). Each version keeps its lineage (PRD §9.3): the training experiment and run,
the study trial, the dataset version it read, the strategy version, the code revision
and environment, the artifacts, and a validation report frozen at registration.

The lifecycle (PRD §6.2 E) is a state machine:

    Development -> Validation -> Approved -> Staging -> Production-ready
    each stage   -> Archived       Archived -> Development (an audited restore)
    and one step back: Validation -> Development, Approved -> Validation,
    Staging -> Approved, Production-ready -> Approved

- Approval needs the validation report's out-of-sample result, with at least
  `min_oos_bars()` bars, and a passed look-ahead test. Labs M18A adds risk thresholds
  (`gate()`): the out-of-sample maximum drawdown, the deflated Sharpe ratio and the
  probability of backtest overfitting. The gate applies to a move from Validation to
  Approved only, so a version approved before keeps its stage. Each approval leaves a
  receipt (an M1 `Artifact` of kind `model_approval`, no stored bytes) recording the
  thresholds it was checked against and the values it had.
- Staging and Production-ready have at most one version per model: promoting another
  demotes the holder to Approved. A rollback re-promotes the previous holder.
- Every change writes a `ModelStageEvent` row: from, to, actor, reason and time.
- Staging and Production-ready are labels only. Quanta runs research and simulations; it
  deploys nothing and connects to no broker (PRD §4.2).

Rows never change after they are written, except a version's stage (audited) and a
model's description (an annotation); `quanta.db.models` refuses any other update.

**Deletion (M13).** A model with no version in Staging or Production-ready can be
deleted with its versions, their stage events and their validation-report artifacts.
Its stage events go with it, so the deletion leaves a receipt: an M1 `Artifact` of kind
`model_deletion` (no stored bytes) whose provenance records the model, the actor, the
time, the number of stage events and each version's stage, training run and report
digest. The training experiments can then be deleted again.
"""

from __future__ import annotations

import math
import os
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from quanta.db.models import (
    Artifact,
    ImmutableRow,
    Model,
    ModelStageEvent,
    ModelVersion,
    ResearchExperiment,
    ResearchRun,
    ResearchTrial,
)
from quanta.domain.research import provenance, redteam
from quanta.services import artifacts, comparison, experiments, studies

__all__ = ["ImmutableRow"]

Stage = Literal["development", "validation", "approved", "staging", "production_ready", "archived"]
LABELS = {
    "development": "Development",
    "validation": "Validation",
    "approved": "Approved",
    "staging": "Staging",
    "production_ready": "Production-ready",
    "archived": "Archived",
}
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "development": ("validation", "archived"),
    "validation": ("development", "approved", "archived"),
    "approved": ("validation", "staging", "archived"),
    "staging": ("approved", "production_ready", "archived"),
    "production_ready": ("approved", "archived"),
    # Terminal, except for a restore, which re-enters at the start of the lifecycle.
    "archived": ("development",),
}
SINGLE_HOLDER = ("staging", "production_ready")
DEMOTED_TO = "approved"
# The stages a previous holder may be rolled back from: it passed approval.
ROLLBACK_FROM = {"staging": ("approved",), "production_ready": ("approved", "staging")}
NOTICE = (
    "Staging and Production-ready are labels only. Quanta runs research and simulations: "
    "there is no live deployment, broker connection or real-money trading (PRD §4.2), so "
    "a Production-ready model is not deployed anywhere."
)
# Per owner. Guests keep a few models with a few versions each. A model can be deleted
# (M13), so these bound what one owner keeps at a time.
LIMITS = {
    "account": {"models": 50, "versions": 50},
    "guest": {"models": 5, "versions": 10},
}
NAME_MAX, DESCRIPTION_MAX, NOTE_MAX, REASON_MAX = 80, 2000, 2000, 500
# About six months of daily bars.
MIN_OOS_BARS = 126
# Labs M18A risk thresholds of the approval gate, each overridable by its environment
# variable (read on every check). Conservative by default: the red team's pass marks for
# the deflated Sharpe ratio and PBO (`redteam.DSR_THRESHOLD`, `PBO_THRESHOLD`), and an
# out-of-sample drawdown of at most a quarter of equity. A threshold at its loosest value
# (drawdown 1, DSR 0, PBO 1) switches its check off.
THRESHOLDS = {
    "max_drawdown": ("QUANTA_MODEL_MAX_DRAWDOWN", 0.25),
    "min_dsr": ("QUANTA_MODEL_MIN_DSR", redteam.DSR_THRESHOLD),
    "max_pbo": ("QUANTA_MODEL_MAX_PBO", redteam.PBO_THRESHOLD),
}
APPROVAL = "model_approval"
CHANGED = "The model changed meanwhile. Reload it and try again."
# The receipt a model's deletion leaves (an M1 artifact with no stored bytes).
DELETION, MODEL = "model_deletion", "model"


def min_oos_bars() -> int:
    """The approval gate: the fewest out-of-sample bars a validation report must cover.

    `QUANTA_MODEL_MIN_OOS_BARS` overrides the default; it is read on every check."""
    try:
        return max(1, int(os.getenv("QUANTA_MODEL_MIN_OOS_BARS", str(MIN_OOS_BARS))))
    except ValueError:
        return MIN_OOS_BARS


def _threshold(name: str) -> float:
    variable, default = THRESHOLDS[name]
    try:
        value = float(os.getenv(variable, str(default)))
    except ValueError:
        return default
    return min(1.0, max(0.0, value)) if math.isfinite(value) else default


def gate() -> dict:
    """The approval gate's thresholds as they stand now: the fewest out-of-sample bars,
    the deepest out-of-sample drawdown (a positive fraction), the lowest deflated Sharpe
    ratio and the highest probability of backtest overfitting."""
    return {
        "min_oos_bars": min_oos_bars(),
        "max_drawdown": _threshold("max_drawdown"),
        "min_dsr": _threshold("min_dsr"),
        "max_pbo": _threshold("max_pbo"),
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _limits(owner: str) -> dict:
    return LIMITS["guest" if owner.startswith("guest:") else "account"]


def _listed(stages) -> str:
    names = [LABELS[s] for s in stages]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}"


# ---------------------------------------------------------------- requests


class VersionSource(BaseModel):
    """What a version is registered from: a completed run, and for a study one trial."""

    model_config = ConfigDict(str_strip_whitespace=True)
    run_id: str = Field(min_length=1, max_length=64)
    # A study's trial; omitted, the study's best trial. Required for a multi-objective
    # study, and on its Pareto front.
    trial_number: int | None = Field(None, ge=0)
    # An experiment run's configuration; omitted, the train/test selection when there is one.
    configuration: Literal["selected", "base"] | None = None
    note: str = Field("", max_length=NOTE_MAX)


class ModelCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=NAME_MAX)
    description: str = Field("", max_length=DESCRIPTION_MAX)
    version: VersionSource


class ModelUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    description: str = Field(max_length=DESCRIPTION_MAX)


class TransitionRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    to: Stage
    reason: str = Field("", max_length=REASON_MAX)
    # The stage the client saw; a different current stage is refused (409).
    expected_stage: Stage | None = None


class RollbackRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    stage: Literal["staging", "production_ready"]
    reason: str = Field("", max_length=REASON_MAX)


# ---------------------------------------------------------------- reading


def _owned_model(db: Session, owner: str, model_id: str) -> Model:
    model = db.get(Model, model_id)
    if model is None or model.owner != owner:
        raise HTTPException(404, "Model not found.")
    return model


def _versions(db: Session, model_id: str) -> list[ModelVersion]:
    return list(
        db.exec(
            select(ModelVersion)
            .where(ModelVersion.model_id == model_id)
            .order_by(ModelVersion.version.desc())
        ).all()
    )


def _version(db: Session, model: Model, number: int) -> ModelVersion:
    found = db.exec(
        select(ModelVersion).where(
            ModelVersion.model_id == model.id, ModelVersion.version == number
        )
    ).first()
    if found is None:
        raise HTTPException(404, f"Version {number} of this model was not found.")
    return found


def _events(db: Session, model_id: str) -> list[ModelStageEvent]:
    return list(
        db.exec(
            select(ModelStageEvent)
            .where(ModelStageEvent.model_id == model_id)
            .order_by(ModelStageEvent.number.desc())
        ).all()
    )


def _event_view(event: ModelStageEvent) -> dict:
    return {
        "number": event.number,
        "version": event.version,
        "kind": event.kind,
        "from": event.from_stage,
        "to": event.to_stage,
        "actor": event.actor,
        "reason": event.reason,
        "created_at": event.created_at,
    }


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def checks(version: ModelVersion, thresholds: dict | None = None) -> list[dict]:
    """Every check of the approval gate on the version's validation report, in order:
    `{id, label, status ("pass", "fail" or "off"), value, threshold, reason}`. A failed
    check's reason says why; a check whose threshold is at its loosest is off."""
    thresholds = thresholds or gate()
    report = version.evaluation
    found = report.get("out_of_sample")
    out = []

    def add(check, label, status, value, threshold, reason=None):
        out.append(
            {
                "id": check,
                "label": label,
                "status": status,
                "value": value,
                "threshold": threshold,
                "reason": reason if status == "fail" else None,
            }
        )

    need = thresholds["min_oos_bars"]
    bars = found["bars"] if found else None
    if found is None:
        reason = f"Approval needs an out-of-sample result. {report.get('missing') or ''}".strip()
        add("out_of_sample_bars", "Out-of-sample bars", "fail", None, need, reason)
    elif bars < need:
        reason = (
            f"Approval needs at least {need} out-of-sample bars; the validation report has "
            f"{bars} out-of-sample bars ({found['label']})."
        )
        add("out_of_sample_bars", "Out-of-sample bars", "fail", bars, need, reason)
    else:
        add("out_of_sample_bars", "Out-of-sample bars", "pass", bars, need)
    passed = (report.get("look_ahead") or {}).get("passed")
    add(
        "look_ahead",
        "Look-ahead test",
        "fail" if passed is False else "pass",
        passed,
        True,
        "The look-ahead test failed: the strategy's signals changed when later data "
        "was visible, so its results cannot be trusted.",
    )

    limit = thresholds["max_drawdown"]
    depth = (found or {}).get("metrics", {}).get("max_drawdown") if found else None
    depth = None if depth is None else abs(depth)
    label = "Out-of-sample maximum drawdown"
    if limit >= 1:
        add("max_drawdown", label, "off", depth, limit)
    elif depth is None:
        add(
            "max_drawdown",
            label,
            "fail",
            None,
            limit,
            f"Approval needs an out-of-sample maximum drawdown of at most {_percent(limit)}; "
            "the validation report has no out-of-sample drawdown to check.",
        )
    elif depth > limit:
        add(
            "max_drawdown",
            label,
            "fail",
            depth,
            limit,
            f"The out-of-sample maximum drawdown is {_percent(depth)}; approval allows at "
            f"most {_percent(limit)}.",
        )
    else:
        add("max_drawdown", label, "pass", depth, limit)

    minimum = thresholds["min_dsr"]
    dsr = (report.get("deflated_sharpe") or {}).get("dsr")
    label = "Deflated Sharpe ratio"
    if minimum <= 0:
        add("deflated_sharpe", label, "off", dsr, minimum)
    elif dsr is None:
        add(
            "deflated_sharpe",
            label,
            "fail",
            None,
            minimum,
            f"Approval needs a deflated Sharpe ratio of at least {_percent(minimum)}; the "
            "validation report has none (the run or study did not compute one).",
        )
    elif dsr < minimum:
        add(
            "deflated_sharpe",
            label,
            "fail",
            dsr,
            minimum,
            f"The deflated Sharpe ratio is {_percent(dsr)}; approval needs at least "
            f"{_percent(minimum)}, given every configuration tried.",
        )
    else:
        add("deflated_sharpe", label, "pass", dsr, minimum)

    maximum = thresholds["max_pbo"]
    pbo = report.get("pbo")
    label = "Probability of backtest overfitting"
    if maximum >= 1:
        add("pbo", label, "off", pbo, maximum)
    elif pbo is None:
        add(
            "pbo",
            label,
            "fail",
            None,
            maximum,
            f"Approval needs a probability of backtest overfitting of at most "
            f"{_percent(maximum)}; the validation report has none (it needs at least two "
            "configurations that completed).",
        )
    elif pbo > maximum:
        add(
            "pbo",
            label,
            "fail",
            pbo,
            maximum,
            f"The probability of backtest overfitting is {_percent(pbo)}; approval allows "
            f"at most {_percent(maximum)}.",
        )
    else:
        add("pbo", label, "pass", pbo, maximum)
    return out


def approval(version: ModelVersion, thresholds: dict | None = None) -> list[str]:
    """Why the version cannot be approved now; empty when it can."""
    return [c["reason"] for c in checks(version, thresholds) if c["status"] == "fail"]


def _approval_view(version: ModelVersion, thresholds: dict, receipts: list[Artifact]) -> dict:
    found = checks(version, thresholds)
    reasons = [c["reason"] for c in found if c["status"] == "fail"]
    return {
        "ready": not reasons,
        "reasons": reasons,
        "checks": found,
        # The records of the version's approvals, newest first, with the thresholds each
        # was checked against: an earlier gate may have been looser than today's.
        "records": [
            {"id": row.id, **{k: row.provenance[k] for k in ("approved_at", "event", "gate")}}
            | {"checks": row.provenance["checks"]}
            for row in sorted(receipts, key=lambda r: r.created_at, reverse=True)
        ],
    }


def _context(db: Session, versions: list[ModelVersion]) -> tuple[dict, dict]:
    """The experiments and runs the versions name, read once."""
    exp_ids = {v.experiment_id for v in versions}
    run_ids = {v.run_id for v in versions}
    exps = (
        {
            e.id: e
            for e in db.exec(
                select(ResearchExperiment).where(ResearchExperiment.id.in_(exp_ids))
            ).all()
        }
        if exp_ids
        else {}
    )
    runs = (
        {
            run_id: (number, kind)
            for run_id, number, kind in db.exec(
                select(ResearchRun.id, ResearchRun.number, ResearchRun.kind).where(
                    ResearchRun.id.in_(run_ids)
                )
            ).all()
        }
        if run_ids
        else {}
    )
    return exps, runs


def _receipts(db: Session, versions: list[ModelVersion]) -> dict[str, list[Artifact]]:
    """The approval records of these versions, by version id."""
    found: dict[str, list[Artifact]] = {}
    for row in artifacts.produced_by_any(db, artifacts.MODEL_VERSION, [v.id for v in versions]):
        if row.kind == APPROVAL:
            found.setdefault(row.producer_id, []).append(row)
    return found


def signature_view(signature: dict, schema: dict) -> dict:
    """The version's signature with its feature schema (labs M18A).

    A version registered since labs M18A stores its features. An earlier one stored the
    fixed name `sma_50` whatever the SMA window: its features are inferred from the
    window its strategy schema froze, and marked so."""
    found = signature.get("input") or {}
    if "features" in found:
        return signature
    window = ((schema.get("dataset") or {}).get("params") or {}).get("window", DEFAULT_WINDOW)
    inferred = signature_input(window)
    return {
        **signature,
        "input": {
            **found,
            "features": inferred["features"],
            "features_inferred": True,
            "features_note": (
                "Registered before the feature schema named the SMA window: its `derived` "
                f"list says sma_50, but the column sma_50 holds SMA({window}) of the close."
            ),
        },
    }


def _version_view(
    version: ModelVersion,
    exps: dict,
    runs: dict,
    thresholds: dict | None = None,
    receipts: list[Artifact] | None = None,
) -> dict:
    exp = exps.get(version.experiment_id)
    number, kind = runs.get(version.run_id, (None, None))
    thresholds = thresholds or gate()
    return {
        "id": version.id,
        "version": version.version,
        "stage": version.stage,
        "allowed": list(TRANSITIONS[version.stage]),
        "note": version.note,
        "selection": version.selection,
        "parameters": version.parameters,
        "synthetic": version.synthetic,
        "created_at": version.created_at,
        "experiment": {
            "id": version.experiment_id,
            "number": exp.number if exp else None,
            "title": exp.title if exp else None,
        },
        "run": {"id": version.run_id, "number": number, "kind": kind},
        "trial": None
        if version.trial_id is None
        else {"id": version.trial_id, "number": version.trial_number},
        "dataset": version.evaluation.get("dataset"),
        "strategy": version.strategy_schema.get("strategy"),
        "schema": version.strategy_schema,
        "signature": signature_view(version.signature, version.strategy_schema),
        "code_revision": version.code_revision,
        "environment": version.environment,
        "evaluation": version.evaluation,
        "evaluation_sha256": version.evaluation_sha256,
        "artifacts": version.artifacts,
        "approval": _approval_view(version, thresholds, receipts or []),
    }


def _previous_holder(
    versions: list[ModelVersion], events: list[ModelStageEvent], stage: str
) -> ModelVersion | None:
    """The version that held `stage` before its current holder, or last if none holds it."""
    by_id = {v.id: v for v in versions}
    holder = next((v for v in versions if v.holds == stage), None)
    for event in events:  # newest first
        if event.to_stage == stage and (holder is None or event.version_id != holder.id):
            return by_id.get(event.version_id)
    return None


def _detail(db: Session, model: Model) -> dict:
    versions = _versions(db, model.id)
    events = _events(db, model.id)
    exps, runs = _context(db, versions)
    thresholds, receipts = gate(), _receipts(db, versions)
    rollback = {}
    for stage in SINGLE_HOLDER:
        previous = _previous_holder(versions, events, stage)
        eligible = previous is not None and previous.stage in ROLLBACK_FROM[stage]
        rollback[stage] = previous.version if eligible else None
    return {
        "id": model.id,
        "name": model.name,
        "description": model.description,
        "created_at": model.created_at,
        "versions": [
            _version_view(v, exps, runs, thresholds, receipts.get(v.id)) for v in versions
        ],
        "holders": {
            stage: next((v.version for v in versions if v.holds == stage), None)
            for stage in SINGLE_HOLDER
        },
        "rollback": rollback,
        "history": [_event_view(e) for e in events],
        "gate": thresholds,
        "notice": NOTICE,
    }


def list_models(db: Session, owner: str) -> dict:
    """The owner's models, newest first, with their version count, latest version and
    stage holders. Light enough for a read-only listing (the desktop client, M13)."""
    models = db.exec(
        select(Model).where(Model.owner == owner).order_by(Model.created_at.desc())
    ).all()
    rows = db.exec(
        select(
            ModelVersion.model_id,
            ModelVersion.version,
            ModelVersion.stage,
            ModelVersion.holds,
            ModelVersion.synthetic,
            ModelVersion.created_at,
        ).where(ModelVersion.owner == owner)
    ).all()
    grouped: dict[str, list] = {}
    for row in rows:
        grouped.setdefault(row[0], []).append(row)
    listed = []
    for model in models:
        mine = sorted(grouped.get(model.id, []), key=lambda r: r[1])
        latest = mine[-1] if mine else None
        listed.append(
            {
                "id": model.id,
                "name": model.name,
                "description": model.description,
                "created_at": model.created_at,
                "versions": len(mine),
                "latest": None
                if latest is None
                else {"version": latest[1], "stage": latest[2], "created_at": latest[5]},
                "holders": {
                    stage: next((r[1] for r in mine if r[3] == stage), None)
                    for stage in SINGLE_HOLDER
                },
                "synthetic": any(r[4] for r in mine),
            }
        )
    return {"models": listed, "limits": {**_limits(owner), **gate()}}


def get_model(db: Session, owner: str, model_id: str) -> dict:
    return _detail(db, _owned_model(db, owner, model_id))


def get_version(db: Session, owner: str, model_id: str, number: int) -> dict:
    model = _owned_model(db, owner, model_id)
    version = _version(db, model, number)
    exps, runs = _context(db, [version])
    events = db.exec(
        select(ModelStageEvent)
        .where(ModelStageEvent.version_id == version.id)
        .order_by(ModelStageEvent.number.desc())
    ).all()
    return {
        **_version_view(version, exps, runs, receipts=_receipts(db, [version]).get(version.id)),
        "model": {"id": model.id, "name": model.name},
        "history": [_event_view(e) for e in events],
        "notice": NOTICE,
    }


def history(db: Session, owner: str, model_id: str) -> dict:
    model = _owned_model(db, owner, model_id)
    return {"events": [_event_view(e) for e in _events(db, model.id)]}


# ---------------------------------------------------------------- registration


def _completed(section: dict | None) -> dict | None:
    return section if section and section.get("status") == "completed" else None


class _Training:
    """The run (and trial) a version is registered from, and the parameters it fixes."""

    def __init__(self, run: ResearchRun, trial: ResearchTrial | None, params: dict, selection):
        self.run, self.trial, self.params, self.selection = run, trial, params, selection


def _training(db: Session, owner: str, source: VersionSource) -> _Training:
    run = experiments._owned_run(db, owner, source.run_id)
    experiments._settle(db, [run])
    if run.status != "completed" or run.results is None:
        raise HTTPException(
            409,
            f"Run {run.number} is {run.status}, not completed. A model version needs a "
            "completed training run.",
        )
    results = run.results
    if studies.is_study(run):
        if source.configuration is not None:
            raise HTTPException(
                422,
                "A study's version takes the parameters of one of its trials: give "
                "`trial_number`, not `configuration`.",
            )
        number = source.trial_number
        front = _front(results)
        if front is not None and number is None:
            raise HTTPException(
                422,
                "A multi-objective study has no single best trial. Choose a trial from its "
                f"Pareto front: give `trial_number`, one of {sorted(front)}.",
            )
        if number is None:
            number = (results.get("best") or {}).get("number")
        if number is None:
            raise HTTPException(
                409, "The study has no best trial. Choose a complete trial to register."
            )
        trial = db.exec(
            select(ResearchTrial).where(
                ResearchTrial.run_id == run.id, ResearchTrial.number == number
            )
        ).first()
        if trial is None:
            raise HTTPException(404, f"Trial {number} was not found in this study.")
        if trial.status != "complete":
            raise HTTPException(
                409, f"Trial {number} is {trial.status}. Only a complete trial can be registered."
            )
        if front is not None and number not in front:
            raise HTTPException(
                409,
                f"Trial {number} is not on the study's Pareto front: another trial is at least "
                f"as good on every objective. Choose one of {sorted(front)}.",
            )
        # The strategy received exactly these parameters, nothing merged into them.
        return _Training(run, trial, dict(trial.params), "trial")
    if source.trial_number is not None:
        raise HTTPException(
            422, "Only a study has trials. Register this run without `trial_number`."
        )
    split = _completed(results["validation"].get("train_test"))
    choice = source.configuration or ("selected" if split else "base")
    if choice == "selected" and split is None:
        raise HTTPException(
            409,
            "This run's train/test split was skipped, so it selected no configuration. "
            "Register its base configuration instead.",
        )
    params = (
        split["selected"]["params"]
        if choice == "selected"
        else run.spec["experiment"]["strategy"]["base"]
    )
    return _Training(run, None, dict(params), choice)


RUN_SOURCES = (
    ("nested_walk_forward", "nested", "Nested walk-forward: the outer test windows (M6)"),
    ("walk_forward", "walk_forward", "Walk-forward: the stitched test windows"),
    ("train_test", "train_test", "Train/test split: the held-out test window"),
)


def _run_sources(results: dict, selection: str) -> list[dict]:
    """Every out-of-sample result of the run for this configuration, preferred first.

    For the selected configuration, the walk-forward results re-run the grid's selection
    in each training window: they validate the selection that chose the parameters. For
    the base configuration, they are its own results on the same test windows."""
    found = []
    for source, key, label in RUN_SOURCES:
        section = _completed(results["validation"].get(key))
        if section is None:
            continue
        if key == "train_test":
            metrics = section["selected" if selection == "selected" else "base"]["out_of_sample"]
        else:
            arm = "out_of_sample" if selection == "selected" else "base_out_of_sample"
            metrics = section["aggregate"][arm]
        span = section["out_of_sample"]
        found.append(
            {
                "source": source,
                "label": label,
                "bars": span["bars"],
                "span": span,
                "metrics": metrics,
            }
        )
    return found


def _front(results: dict) -> dict[int, dict] | None:
    """A multi-objective study's Pareto-front trials by number (labs M14); None otherwise."""
    front = results.get("pareto_front")
    return None if front is None else {m["number"]: m for m in front["members"]}


def _tested(results: dict, number: int) -> dict | None:
    """The study's record of trial `number` on the test window: the best trial, or a
    Pareto-front trial; None when that trial was not run there."""
    front = _front(results)
    if front is not None:
        return front.get(number)
    best = results.get("best") or {}
    return best if best.get("number") == number else None


def _study_sources(results: dict, trial: ResearchTrial) -> tuple[list[dict], str | None]:
    best = _tested(results, trial.number)
    if best is None:
        return [], (
            f"Only the study's best trial (trial {(results.get('best') or {}).get('number')}) "
            f"was evaluated on the test window; trial {trial.number} was not, so it has no "
            "out-of-sample result. Run an experiment with these parameters to validate it."
        )
    if best.get("out_of_sample") is None:
        if _front(results) is not None and "error" not in best:
            evaluated = results["pareto_front"]["evaluated"]
            return [], (
                f"Only the first {evaluated} Pareto-front trials by the first objective were "
                f"run on the test window; trial {trial.number} was not. Run an experiment "
                "with these parameters to validate it."
            )
        return [], f"The trial's run on the test window failed: {best.get('error')}"
    test = results["selection"]["test"]
    span = {"start": test["start"], "end": test["end"], "bars": test["bars"]}
    return [
        {
            "source": "study_test_window",
            "label": "Study: the test window, never shown to the search",
            "bars": test["bars"],
            "span": span,
            "metrics": best["out_of_sample"],
        }
    ], None


def _report(owner: str, training: _Training, dataset: dict) -> dict:
    """The validation report: frozen at registration, read by the approval gate."""
    run, trial, results = training.run, training.trial, training.run.results
    name = run.spec["experiment"]["strategy"]["name"]
    tried = experiments.tried(owner, name)
    if trial is not None:
        sources, missing = _study_sources(results, trial)
        tested = _tested(results, trial.number) or {}
        look_ahead = {
            "test": "The trial's signals before the test window did not change once "
            "the test window was visible.",
            "passed": tested.get("causal"),
        }
        in_sample = trial.metrics
        run_trials, deflation_n = results["trials"]["total"], None
        deflated = pbo = risk = None
        # Labs M14: the study's own multiple-testing diagnostics, over its trials. Older
        # studies have none.
        found = results.get("diagnostics") or {}
        own = tested.get("deflated_sharpe") if _front(results) else found.get("deflated_sharpe")
        own = _completed(own) if tested else None
        if own is not None:
            deflated = {
                k: own[k] for k in ("dsr", "psr", "sharpe", "expected_max_sharpe", "trials")
            }
            deflation_n = found["trials"]["total"]
        overfit = _completed(found.get("pbo"))
        pbo = None if overfit is None else overfit["pbo"]
        extra = {"trial": {"feasible": trial.feasible, "violations": trial.violations}}
        if _front(results) is not None:
            extra["pareto_front"] = {
                "size": results["pareto_front"]["size"],
                "evaluated": results["pareto_front"]["evaluated"],
            }
    else:
        sources = _run_sources(results, training.selection)
        missing = (
            None
            if sources
            else "The run has no completed walk-forward or train/test result: the data was "
            "too short for either."
        )
        split = _completed(results["validation"].get("train_test"))
        arm = "selected" if training.selection == "selected" else "base"
        in_sample = split[arm]["in_sample"] if split else None
        look_ahead = {
            "test": "The strategy's signals did not change when later data was visible.",
            "passed": bool(results.get("valid")),
        }
        counts = results["diagnostics"]["trials"]
        run_trials, deflation_n = counts["run"], counts["strategy_configurations"]
        found = _completed(results["diagnostics"].get("deflated_sharpe"))
        deflated = (
            None
            if found is None
            else {k: found[k] for k in ("dsr", "psr", "sharpe", "expected_max_sharpe", "trials")}
        )
        found = _completed(results["diagnostics"].get("pbo"))
        pbo = None if found is None else found["pbo"]
        risk = results["redteam"]["risk"]["level"]
        extra = {}
    return {
        "schema": 1,
        "selection": training.selection,
        "parameters": training.params,
        "out_of_sample": sources[0] if sources else None,
        "sources": sources,
        "missing": missing,
        "in_sample": in_sample,
        "look_ahead": look_ahead,
        "trials": {
            # Configurations this run tried, or the study's trials.
            "run": run_trials,
            # Earlier trials frozen with the run when it was queued.
            "prior_trials": run.spec.get("prior_trials", 0),
            # The N its deflated Sharpe ratio used (none for a study).
            "deflation_n": deflation_n,
            # Distinct configurations of this strategy tried by now, study trials included.
            "at_registration": tried,
            "undercounted": deflation_n is not None and tried["total"] > deflation_n,
        },
        "deflated_sharpe": deflated,
        "pbo": pbo,
        "risk": risk,
        "dataset": dataset,
        **extra,
    }


# The window of the SMA a strategy reads as data["sma_50"] when a specification sets
# none (`DatasetParams.window`).
DEFAULT_WINDOW = 50


def signature_input(window: int) -> dict:
    """What a version's strategy reads (labs M18A): the bars and the derived columns.

    `analytics.strategy_data` names the trailing SMA column `sma_50` whatever the
    window, and strategies read it by that name, so each feature records both its name,
    `sma_{window}`, and the column that holds it."""
    return {
        "type": "bars",
        "frequency": "daily",
        "columns": ["open", "high", "low", "close", "volume"],
        "derived": [f"sma_{window}", "sma_200", "returns"],
        "features": [
            {
                "name": f"sma_{window}",
                "column": "sma_50",
                "window": window,
                "definition": f"Mean of the last {window} closes (of all closes so far "
                "before the window fills).",
            },
            {
                "name": "sma_200",
                "column": "sma_200",
                "window": 200,
                "definition": "Mean of the last 200 closes (of all closes so far before "
                "the window fills).",
            },
            {
                "name": "returns",
                "column": "returns",
                "window": None,
                "definition": "Close-to-close return; 0 on the first bar.",
            },
        ],
    }


SIGNATURE_OUTPUT = {
    "type": "signal",
    "values": "One boolean per bar: true holds the asset (long), false holds cash.",
    "execution": "A change of signal trades at the next bar's open, with the run's costs.",
}


def _kind_of(value) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    return "string"


def _prepare(db: Session, owner: str, training: _Training, note: str) -> dict:
    """Every field of a new version except its model and number."""
    run = training.run
    prov = run.provenance or {}
    read = experiments._version_read_by(db, run)
    source = prov.get("dataset") or {}
    synthetic = source.get("kind") == "synthetic" or source.get("synthetic") is True
    dataset = {
        "id": read.id,
        "key": read.key,
        "version": read.version,
        "sha256": read.sha256,
        "label": source.get("label"),
        "source": source.get("source"),
        "synthetic": synthetic,
    }
    frozen = run.spec["experiment"]
    report = _report(owner, training, dataset)
    trial = training.trial
    return {
        "run": run,
        "trial": trial,
        "fields": {
            "note": note,
            "selection": training.selection,
            "experiment_id": run.experiment_id,
            "run_id": run.id,
            "trial_id": trial.id if trial else None,
            "trial_number": trial.number if trial else None,
            "dataset_version_id": read.id,
            "parameters": training.params,
            "strategy_schema": {
                "kind": "signal_rule",
                "strategy": run.spec["strategy"],
                "parameters": frozen["strategy"]["parameters"],
                "base": frozen["strategy"]["base"],
                "search_space": (run.spec.get("study") or {}).get("search_space"),
                "dataset": frozen["dataset"],
                "costs": frozen["costs"],
            },
            "signature": {
                "input": signature_input(frozen["dataset"]["params"]["window"]),
                "parameters": {k: _kind_of(v) for k, v in training.params.items()},
                "output": SIGNATURE_OUTPUT,
            },
            "code_revision": {
                "commit": prov.get("git_commit"),
                "source": prov.get("code_revision_source"),
            },
            "environment": {
                **(prov.get("environment") or {}),
                "engine": prov.get("engine"),
                "runtime": prov.get("runtime"),
                "quanta_version": prov.get("quanta_version"),
                # Recorded by runs since item 13; null for runs stored before.
                "hardware": prov.get("hardware"),
                "packages": prov.get("packages"),
            },
            "evaluation": report,
            "evaluation_sha256": provenance.digest(report),
            "synthetic": synthetic,
        },
    }


def _artifact_ref(row) -> dict:
    return {
        "id": row.id,
        "kind": row.kind,
        "sha256": row.sha256,
        "size": row.size,
        "media_type": row.media_type,
        "storage_ref": row.storage_ref,
    }


class _Audit:
    """Writes a model's stage changes and their audit rows, numbered in order."""

    def __init__(self, db: Session, model: Model, actor: str):
        self.db, self.model, self.actor = db, model, actor
        self.number = (
            db.exec(
                select(func.max(ModelStageEvent.number)).where(ModelStageEvent.model_id == model.id)
            ).one()
            or 0
        )

    def record(self, version: ModelVersion, kind: str, before: str | None, after: str, reason):
        self.number += 1
        self.db.add(
            ModelStageEvent(
                id=str(uuid.uuid4()),
                model_id=self.model.id,
                number=self.number,
                owner=self.model.owner,
                version_id=version.id,
                version=version.version,
                kind=kind,
                from_stage=before,
                to_stage=after,
                actor=self.actor,
                reason=reason,
                created_at=_now(),
            )
        )

    def move(self, version: ModelVersion, stage: str, kind: str, reason: str) -> None:
        before = version.stage
        version.stage = stage
        version.holds = stage if stage in SINGLE_HOLDER else None
        self.db.add(version)
        self.record(version, kind, before, stage, reason)
        # Flushed one at a time: a demotion must release its stage before the promotion
        # takes it, or the (model_id, holds) constraint would refuse the promotion.
        self.db.flush()

    def demote(self, holder: ModelVersion | None, reason: str) -> None:
        if holder is not None:
            self.move(holder, DEMOTED_TO, "demotion", reason)


def _insert(db: Session, owner: str, model: Model, prepared: dict, number: int) -> None:
    run, trial = prepared["run"], prepared["trial"]
    version_id = str(uuid.uuid4())
    report = prepared["fields"]["evaluation"]
    artifact = artifacts.validation_report_artifact(
        version_id=version_id,
        owner=owner,
        model_id=model.id,
        number=number,
        report=report,
        lineage={
            "experiment_id": run.experiment_id,
            "run_id": run.id,
            "trial_number": trial.number if trial else None,
            "dataset_version_id": prepared["fields"]["dataset_version_id"],
        },
    )
    refs = [_artifact_ref(a) for a in artifacts.produced_by(db, artifacts.RUN, run.id)]
    version = ModelVersion(
        id=version_id,
        model_id=model.id,
        owner=owner,
        version=number,
        stage="development",
        artifacts=[*refs, _artifact_ref(artifact)],
        created_at=_now(),
        **prepared["fields"],
    )
    source = (
        f"trial {trial.number} of study run {run.number}"
        if trial is not None
        else f"the {prepared['fields']['selection']} configuration of run {run.number}"
    )
    db.add(artifact)
    db.add(version)
    _Audit(db, model, owner).record(
        version, "register", None, "development", f"Registered from {source}."
    )


def create(db: Session, owner: str, payload: ModelCreate) -> dict:
    """Register a model with its first version (201)."""
    limit = _limits(owner)["models"]
    count = db.exec(select(func.count()).select_from(Model).where(Model.owner == owner)).one()
    if count >= limit:
        raise HTTPException(
            409,
            f"An owner can keep {limit} models. Register a new version of an existing model "
            "instead.",
        )
    taken = db.exec(select(Model).where(Model.owner == owner, Model.name == payload.name)).first()
    if taken is not None:
        raise HTTPException(
            409, f"A model named {payload.name!r} exists. Register a new version of it instead."
        )
    prepared = _prepare(db, owner, _training(db, owner, payload.version), payload.version.note)
    model = Model(
        id=str(uuid.uuid4()),
        owner=owner,
        name=payload.name,
        description=payload.description,
        created_at=_now(),
    )
    db.add(model)
    _insert(db, owner, model, prepared, 1)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, f"A model named {payload.name!r} was registered meanwhile."
        ) from None
    db.refresh(model)
    return _detail(db, model)


def add_version(db: Session, owner: str, model_id: str, source: VersionSource) -> dict:
    """Register the next version of a model (201)."""
    model = _owned_model(db, owner, model_id)
    limit = _limits(owner)["versions"]
    latest = (
        db.exec(
            select(func.max(ModelVersion.version)).where(ModelVersion.model_id == model.id)
        ).one()
        or 0
    )
    if latest >= limit:
        raise HTTPException(409, f"A model can keep {limit} versions for this owner.")
    prepared = _prepare(db, owner, _training(db, owner, source), source.note)
    _insert(db, owner, model, prepared, latest + 1)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, CHANGED) from None
    return _detail(db, model)


def update(db: Session, owner: str, model_id: str, payload: ModelUpdate) -> dict:
    """Change a model's description: an annotation, the only edit a model takes."""
    model = _owned_model(db, owner, model_id)
    model.description = payload.description
    db.add(model)
    db.commit()
    db.refresh(model)
    return _detail(db, model)


def delete(db: Session, owner: str, model_id: str) -> dict:
    """Delete a model with its versions, stage events and validation-report artifacts.

    Refused (409) while a version holds Staging or Production-ready: demote or archive
    it first. The deletion is recorded in a `model_deletion` receipt."""
    model = _owned_model(db, owner, model_id)
    versions = sorted(_versions(db, model.id), key=lambda v: v.version)
    holders = [v for v in versions if v.stage in SINGLE_HOLDER]
    if holders:
        named = ", ".join(f"version {v.version} is in {LABELS[v.stage]}" for v in holders)
        raise HTTPException(
            409,
            f"This model cannot be deleted: {named}. Move it to Approved or Archived first "
            "(Staging and Production-ready holders are never deleted).",
        )
    events = _events(db, model.id)
    record = {
        "model_id": model.id,
        "name": model.name,
        "description": model.description,
        "created_at": model.created_at,
        "deleted_at": _now(),
        "actor": owner,
        "events": len(events),
        "versions": [
            {
                "version": v.version,
                "stage": v.stage,
                "experiment_id": v.experiment_id,
                "run_id": v.run_id,
                "evaluation_sha256": v.evaluation_sha256,
            }
            for v in versions
        ],
    }
    reports = artifacts.produced_by_any(db, artifacts.MODEL_VERSION, [v.id for v in versions])
    for row in [*reports, *events, *versions]:
        db.delete(row)
    db.flush()
    db.delete(model)
    db.add(
        Artifact(
            id=str(uuid.uuid4()),
            owner=owner,
            kind=DELETION,
            sha256=provenance.digest(record),
            size=len(provenance.canonical(record)),
            media_type="application/json",
            storage_ref=None,
            producer_kind=MODEL,
            producer_id=model.id,
            provenance=record,
        )
    )
    db.commit()
    return record


# ---------------------------------------------------------------- lifecycle


def _holder(db: Session, model: Model, stage: str) -> ModelVersion | None:
    return db.exec(
        select(ModelVersion).where(ModelVersion.model_id == model.id, ModelVersion.holds == stage)
    ).first()


def transition(
    db: Session, owner: str, model_id: str, number: int, request: TransitionRequest
) -> dict:
    """Move a version to another stage: one audited step of the state machine."""
    model = _owned_model(db, owner, model_id)
    version = _version(db, model, number)
    current, target = version.stage, request.to
    if request.expected_stage is not None and request.expected_stage != current:
        raise HTTPException(
            409,
            f"Version {number} is in {LABELS[current]}, not {LABELS[request.expected_stage]}. "
            "Reload and try again.",
        )
    if target == current:
        raise HTTPException(409, f"Version {number} is already in {LABELS[current]}.")
    allowed = TRANSITIONS[current]
    if target not in allowed:
        raise HTTPException(
            409,
            f"Version {number} is in {LABELS[current]} and cannot move to {LABELS[target]}. "
            f"From {LABELS[current]} it can move to {_listed(allowed)}.",
        )
    record = None
    if target == "approved" and current == "validation":
        thresholds = gate()
        found = checks(version, thresholds)
        reasons = [c["reason"] for c in found if c["status"] == "fail"]
        if reasons:
            raise HTTPException(409, "Approval refused. " + " ".join(reasons))
        record = {"gate": thresholds, "checks": found}
    try:
        audit = _Audit(db, model, owner)
        if target in SINGLE_HOLDER:
            audit.demote(
                _holder(db, model, target),
                f"Replaced in {LABELS[target]} by version {number}.",
            )
        kind = "restore" if current == "archived" else "transition"
        audit.move(version, target, kind, request.reason)
        if record is not None:
            db.add(_approval_record(model, version, audit.number, owner, record))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, CHANGED) from None
    return _detail(db, model)


def _approval_record(
    model: Model, version: ModelVersion, event: int, owner: str, found: dict
) -> Artifact:
    """The receipt of an approval: the thresholds the gate applied and the values the
    version had, beside the stage event (`event`) that approved it."""
    record = {
        "model_id": model.id,
        "version": version.version,
        "experiment_id": version.experiment_id,
        "event": event,
        "actor": owner,
        "approved_at": _now(),
        "evaluation_sha256": version.evaluation_sha256,
        **found,
    }
    return Artifact(
        id=str(uuid.uuid4()),
        owner=owner,
        kind=APPROVAL,
        sha256=provenance.digest(record),
        size=len(provenance.canonical(record)),
        media_type="application/json",
        storage_ref=None,
        producer_kind=artifacts.MODEL_VERSION,
        producer_id=version.id,
        provenance=record,
    )


def rollback(db: Session, owner: str, model_id: str, request: RollbackRequest) -> dict:
    """Re-promote the version that held a single-holder stage before its current holder;
    the current holder is demoted to Approved. Both changes are audited."""
    model = _owned_model(db, owner, model_id)
    stage, label = request.stage, LABELS[request.stage]
    versions = _versions(db, model.id)
    previous = _previous_holder(versions, _events(db, model.id), stage)
    if previous is None:
        raise HTTPException(
            409, f"No earlier version held {label}, so there is nothing to restore."
        )
    if previous.stage == "archived":
        raise HTTPException(
            409,
            f"Version {previous.version} held {label} before, but it is archived. Restore it "
            "and approve it again first.",
        )
    if previous.stage not in ROLLBACK_FROM[stage]:
        raise HTTPException(
            409,
            f"Version {previous.version} held {label} before, but it is now in "
            f"{LABELS[previous.stage]}. Only an approved version can be rolled back into {label}.",
        )
    holder = next((v for v in versions if v.holds == stage), None)
    try:
        audit = _Audit(db, model, owner)
        audit.demote(holder, f"Rolled back: version {previous.version} restored to {label}.")
        audit.move(
            previous,
            stage,
            "rollback",
            request.reason or f"Rolled back to version {previous.version}.",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, CHANGED) from None
    return _detail(db, model)


# ---------------------------------------------------------------- side-by-side evaluation


def _scopes(db: Session, version: ModelVersion, run: ResearchRun) -> dict:
    """The comparison scopes of the configuration a version registered."""
    results = run.results
    if version.selection == "trial":
        best = results.get("best") or {}
        if best.get("number") == version.trial_number:
            return comparison.scopes(results)
        member = (_front(results) or {}).get(version.trial_number)
        if member is not None:
            return {
                "full": None,
                "in_sample": member["selection"],
                "out_of_sample": member["out_of_sample"],
                "walk_forward": None,
            }
        trial = db.get(ResearchTrial, version.trial_id)
        return {
            "full": None,
            "in_sample": trial.metrics if trial else None,
            "out_of_sample": None,
            "walk_forward": None,
        }
    if version.selection == "selected":
        return comparison.scopes(results)
    split = _completed(results["validation"].get("train_test"))
    walk = _completed(results["validation"].get("walk_forward"))
    return {
        "full": results["headline"]["metrics"],
        "in_sample": split["base"]["in_sample"] if split else None,
        "out_of_sample": split["base"]["out_of_sample"] if split else None,
        "walk_forward": walk["aggregate"]["base_out_of_sample"] if walk else None,
    }


def _measures(version: ModelVersion, run: ResearchRun) -> dict | str:
    """The per-scope measures (labs M18A) of the configuration a version registered, or
    why it has none."""
    results = run.results
    if version.selection != "trial":
        return comparison.evaluated(
            results, "selected" if version.selection == "selected" else "base"
        )
    if (results.get("best") or {}).get("number") == version.trial_number:
        return comparison.evaluated(results)
    member = (_front(results) or {}).get(version.trial_number)
    if member is None or member.get("out_of_sample") is None:
        return comparison.NOT_RECORDED_TRIAL
    found = member.get("evaluation")
    if found is None:
        return comparison.NOT_RECORDED_STUDY
    return {
        "full": None,
        "in_sample": found["in_sample"],
        "out_of_sample": found["out_of_sample"],
        "walk_forward": None,
    }


VERSION_SCOPES = {
    "in_sample": "In sample (the version's configuration)",
    "out_of_sample": "Out of sample (the version's configuration)",
}


def compare(db: Session, owner: str, model_id: str, numbers: list[int]) -> dict:
    """Two to eight versions of a model side by side, through the M7 comparison."""
    model = _owned_model(db, owner, model_id)
    if len(set(numbers)) != len(numbers) or not 2 <= len(numbers) <= comparison.MAX_ITEMS:
        raise HTTPException(422, f"Compare between 2 and {comparison.MAX_ITEMS} distinct versions.")
    versions = [_version(db, model, number) for number in numbers]
    columns = []
    for version in versions:
        run = db.get(ResearchRun, version.run_id)
        columns.append((run, _scopes(db, version, run), _measures(version, run)))
    exps, runs = _context(db, versions)
    found = _receipts(db, versions)
    table = comparison.table(db, owner, columns)
    # Each column is the version's own configuration, selected, base or a trial.
    for scope in table["scopes"]:
        scope["label"] = VERSION_SCOPES.get(scope["id"], scope["label"])
    return {
        "model": {"id": model.id, "name": model.name},
        "versions": [_version_view(v, exps, runs, receipts=found.get(v.id)) for v in versions],
        **table,
    }
