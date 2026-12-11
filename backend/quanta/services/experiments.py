"""Experiment registry: ownership, versions, the run queue and reproduction.

An experiment holds a hypothesis, a specification and a write-up. Each run
freezes the specification and gets a job (services.jobs) that a worker claims and
executes (the sandbox calls in parallel, results in submission order); the run
stores results with provenance. Status, progress and a heartbeat live in the
database, so any request can follow a run, and a run whose worker died is
recovered or reported as interrupted instead of spinning for ever. Every query is
scoped to the owner: a signed-in account or the signed guest cookie the simulator
already uses.
"""

from __future__ import annotations

import copy
import json
import logging
import os
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import defer
from sqlmodel import Session, select

import quanta
from quanta.contracts import ids
from quanta.core.config import DATA_DIR
from quanta.db.models import (
    DatasetVersion,
    ExperimentEdit,
    ExperimentLink,
    Model,
    ModelVersion,
    ResearchExperiment,
    ResearchJob,
    ResearchRun,
    ResearchTrial,
    StrategyVersion,
)
from quanta.db.session import engine
from quanta.domain.analytics import DatasetParams
from quanta.domain.research import evaluation, pipeline, provenance, redteam, report
from quanta.domain.research.diagnostics import data_quality
from quanta.domain.research.spec import (
    INDICATORS,
    MAX_CONFIGURATIONS,
    MAX_PARAMETERS,
    MAX_VALUES,
    TEMPLATES,
    ExperimentSpec,
    expand_grid,
)
from quanta.execution import control as job_control
from quanta.execution import runner
from quanta.services import artifacts, datasets, jobs, market_data, strategies, studies

log = logging.getLogger("quanta.research")
if not log.handlers:
    _handler = logging.StreamHandler(sys.stderr)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(_handler)
    log.setLevel(logging.INFO)
    log.propagate = False

WORKERS = max(1, int(os.getenv("QUANTA_RESEARCH_WORKERS", str(min(4, os.cpu_count() or 2)))))
# Embedded mode runs jobs here (services.jobs); the external worker has its own pool.
JOBS = ThreadPoolExecutor(max_workers=2, thread_name_prefix="quanta-research")
SANDBOX = ThreadPoolExecutor(max_workers=WORKERS, thread_name_prefix="quanta-research-sandbox")
# Active jobs (queued, running, cancelling) across every process before starts are refused.
MAX_PENDING = int(os.getenv("QUANTA_RESEARCH_QUEUE", "8"))
MAX_EXPERIMENTS = 200
STALE_RUNNING = 90
STALE_QUEUED = 600
ACTIVE = ("queued", "running")
# Runs that repeat an original's frozen specification: a rerun reads the current data, a
# reproduction the dataset version the original read (pinned in its spec). Both name the
# original in `rerun_of` and are compared with it.
COPIES = ("rerun", "reproduce")
FORK, FORK_SUFFIX = "fork", " (fork)"
TITLE_MAX, HYPOTHESIS_MIN, HYPOTHESIS_MAX, NOTEBOOK_MAX = 120, 12, 2000, 8000
_version_lock = threading.Lock()
# Jobs this process submitted to JOBS (embedded mode) that have not returned yet.
_dispatched: set[str] = set()
_dispatch_lock = threading.Lock()
SUMMARY_METRICS = ("cagr", "sharpe", "max_drawdown", "turnover", "total_return")


class NotebookUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    conclusion: str | None = Field(None, max_length=NOTEBOOK_MAX)
    limitations: str | None = Field(None, max_length=NOTEBOOK_MAX)
    decision: Literal["trust", "reject", "inconclusive", ""] | None = None


class ExperimentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=TITLE_MAX)
    hypothesis: str = Field(min_length=HYPOTHESIS_MIN, max_length=HYPOTHESIS_MAX)
    spec: ExperimentSpec = Field(default_factory=ExperimentSpec)
    run: bool = True
    # Optional (revision 0010): one of the owner's strategy versions, whose name and code
    # replace the specification's; the rest of the specification is the request's.
    strategy_version_id: str | None = Field(None, max_length=64)


class ExperimentFork(BaseModel):
    """Optional overrides for a fork; by default it takes the parent's title and hypothesis."""

    model_config = ConfigDict(str_strip_whitespace=True)
    title: str | None = Field(None, min_length=1, max_length=TITLE_MAX)
    hypothesis: str | None = Field(None, min_length=HYPOTHESIS_MIN, max_length=HYPOTHESIS_MAX)


class RunRequest(BaseModel):
    """Optional body of a run request. `store` reads one member of an as-of universe
    from a data lab store (M4) instead of the specification's dataset; it is frozen
    beside the specification, never inside it, so no fingerprint moves."""

    store: datasets.StoreSource | None = None


class ExperimentUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str | None = Field(None, min_length=1, max_length=TITLE_MAX)
    hypothesis: str | None = Field(None, min_length=HYPOTHESIS_MIN, max_length=HYPOTHESIS_MAX)
    spec: ExperimentSpec | None = None
    notebook: NotebookUpdate | None = None
    # Optional (revision 0010): as in ExperimentCreate, applied after `spec`.
    strategy_version_id: str | None = Field(None, max_length=64)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------- options


def options() -> dict:
    with Session(engine) as db:
        versions = db.exec(
            select(DatasetVersion)
            .where(DatasetVersion.kind == "historical")
            .order_by(DatasetVersion.version)
        ).all()
    history = {}
    for row in versions:
        history.setdefault(row.key.split(":", 1)[1], []).append(
            {"version": row.version, "sha256": row.sha256, "created_at": row.created_at}
        )
    synthetic = market_data.provider("synthetic").symbols()
    return {
        "defaults": ExperimentSpec().model_dump(mode="json"),
        "limits": {
            "parameters": MAX_PARAMETERS,
            "values": MAX_VALUES,
            "configurations": MAX_CONFIGURATIONS,
            "code": 20000,
            "title": TITLE_MAX,
            "hypothesis_min": HYPOTHESIS_MIN,
            "hypothesis_max": HYPOTHESIS_MAX,
            "notebook": NOTEBOOK_MAX,
        },
        "synthetic": {
            "models": [
                {"id": s["id"], "label": s["label"]} for s in synthetic if s["kind"] == "model"
            ],
            "scenarios": [
                {"id": s["id"], "label": s["label"]} for s in synthetic if s["kind"] == "scenario"
            ],
        },
        "historical": [
            {"symbol": s["id"], "versions": history.get(s["id"], [])}
            for s in market_data.provider("historical").symbols()
        ],
        "indicators": [
            {"name": name, "signature": signature, "description": description}
            for name, signature, description in INDICATORS
        ],
        "templates": list(TEMPLATES),
    }


# ---------------------------------------------------------------- views


def _stale(run: ResearchRun) -> bool:
    if run.status not in ACTIVE:
        return False
    limit = STALE_QUEUED if run.status == "queued" else STALE_RUNNING
    return time.time() - run.heartbeat_at > limit


def _settle(db: Session, runs: list[ResearchRun]) -> None:
    """Report runs whose worker vanished (restart, reload, crash) as interrupted.

    Their jobs end with them, in the same transaction, which frees the owner's slot.
    A live worker keeps its run's heartbeat fresh, so only a dead one gets here."""
    stale = [run for run in runs if _stale(run)]
    if not stale:
        return
    for run in stale:
        run.status = "interrupted"
        run.error = jobs.INTERRUPTED
        run.finished_at = _now()
        db.add(run)
    jobs.close_for_runs(db, [run.id for run in stale], "failed", jobs.INTERRUPTED)
    db.commit()


def _runs(db: Session, experiment_id: str, full: bool = False) -> list[ResearchRun]:
    query = select(ResearchRun).where(ResearchRun.experiment_id == experiment_id)
    if not full:
        query = query.options(defer(ResearchRun.results))
    runs = list(db.exec(query.order_by(ResearchRun.number.desc())).all())
    _settle(db, runs)
    return runs


def _current(runs: list[ResearchRun]) -> ResearchRun | None:
    return next((r for r in runs if r.kind == "run" and r.status == "completed"), None)


def _reproduction(runs: list[ResearchRun], current: ResearchRun | None) -> dict | None:
    """The verdict of the latest completed rerun or reproduction of the current run."""
    if current is None:
        return None
    rerun = next(
        (
            r
            for r in runs
            if r.kind in COPIES and r.rerun_of == current.id and r.status == "completed"
        ),
        None,
    )
    return rerun.reproduction if rerun else None


def _documented(notebook: dict) -> bool:
    return bool(
        notebook.get("conclusion") and notebook.get("limitations") and notebook.get("decision")
    )


def _lifecycle(exp: ResearchExperiment, runs, current, reproduction) -> dict:
    active = any(r.status in ACTIVE for r in runs)
    reproduced = bool(reproduction and reproduction["verdict"] in ("identical", "equivalent"))
    documented = _documented(exp.notebook)
    steps = [
        {"id": "configured", "label": "Hypothesis registered", "done": True},
        {"id": "completed", "label": "Backtested", "done": current is not None},
        {"id": "validated", "label": "Red-teamed", "done": current is not None},
        {"id": "documented", "label": "Documented", "done": current is not None and documented},
        {"id": "reproducible", "label": "Reproduced", "done": reproduced},
    ]
    if active:
        status = "RUNNING"
    elif current is None:
        # A study (M7) is not the experiment's run: its failure fails no experiment.
        latest = next((r for r in runs if r.kind != studies.STUDY), None)
        status = "FAILED" if latest and latest.status in ("failed", "interrupted") else "CONFIGURED"
    elif documented and reproduced:
        status = "REPRODUCIBLE"
    elif documented:
        status = "DOCUMENTED"
    else:
        status = "PASSED" if current.summary.get("risk") == "LOW" else "WARNINGS"
    return {"status": status, "steps": steps}


def _dataset_label(spec: dict) -> str:
    params = spec["dataset"]["params"]
    if spec["dataset"]["kind"] == "historical":
        return f"{params.get('symbol')} · imported · {params['years']}y"
    scenario = params["scenario"]
    name = (
        market_data.SCENARIOS[scenario]
        if scenario != "custom"
        else market_data.MODELS[params["model"]]
    )
    return f"{name} · seed {params['seed']} · {params['years']}y"


def _run_view(run: ResearchRun, full: bool = False, job: ResearchJob | None = None) -> dict:
    view = {
        "id": run.id,
        "experiment_id": run.experiment_id,
        "number": run.number,
        "kind": run.kind,
        "rerun_of": run.rerun_of,
        "status": run.status,
        "stage": run.stage,
        "progress": {"done": run.progress.get("done", 0), "total": run.progress.get("total")},
        "summary": run.summary or {},
        "reproduction": run.reproduction,
        "strategy": run.spec["strategy"],
        # Revision 0010 (contracts/ids.py); null for a run stored before it and not
        # backfilled, and `environment_id` until the run has recorded its environment.
        "strategy_version_id": run.strategy_version_id,
        "execution_config_id": run.execution_config_id,
        "environment_id": run.environment_id,
        "error": run.error,
        "created_at": run.created_at,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "duration_ms": run.duration_ms,
        # How the run executes: state, attempts, deadline and usage (None before M3).
        "job": jobs.view(job),
    }
    if full:
        view.update(spec=run.spec, provenance=run.provenance, results=run.results)
    return view


def _summary(exp: ResearchExperiment, runs: list[ResearchRun]) -> dict:
    current = _current(runs)
    reproduction = _reproduction(runs, current)
    return {
        "id": exp.id,
        "number": exp.number,
        "title": exp.title,
        "strategy": exp.spec["strategy"]["name"],
        # The registered version of the specification's code, or null (revision 0010).
        "strategy_version_id": exp.strategy_version_id,
        "dataset": _dataset_label(exp.spec),
        "status": _lifecycle(exp, runs, current, reproduction)["status"],
        "risk": current.summary.get("risk") if current else None,
        "metrics": current.summary.get("metrics") if current else None,
        "run_count": sum(1 for r in runs if r.kind == "run"),
        "active": any(r.status in ACTIVE for r in runs),
        "created_at": exp.created_at,
        "updated_at": exp.updated_at,
    }


def _detail(db: Session, exp: ResearchExperiment) -> dict:
    runs = _runs(db, exp.id)
    job_of = jobs.for_runs(db, [run.id for run in runs])
    current = _current(runs)
    full = db.get(ResearchRun, current.id) if current else None
    reproduction = _reproduction(runs, current)
    versions = db.exec(
        select(StrategyVersion)
        .where(
            StrategyVersion.owner == exp.owner, StrategyVersion.name == exp.spec["strategy"]["name"]
        )
        .order_by(StrategyVersion.version)
    ).all()
    active = next((r for r in runs if r.status in ACTIVE), None)
    parent, children = _lineage(db, exp)
    strategy_id = strategies.strategy_id_of(db, versions[0]) if versions else None
    return {
        **_summary(exp, runs),
        "hypothesis": exp.hypothesis,
        "hypothesis_registered_at": exp.hypothesis_registered_at,
        "hypothesis_locked": current is not None,
        "spec": exp.spec,
        "notebook": exp.notebook,
        "lifecycle": _lifecycle(exp, runs, current, reproduction),
        "quality": redteam.quality(
            full.results if full else None,
            {**exp.notebook, "hypothesis": exp.hypothesis},
            reproduction,
        ),
        "spec_changed": bool(full)
        and provenance.digest(full.spec["experiment"]) != provenance.digest(exp.spec),
        "strategy_id": strategy_id,
        "strategy_versions": [
            {"id": v.id, "version": v.version, "sha256": v.sha256, "created_at": v.created_at}
            for v in versions
        ],
        "runs": [_run_view(r, job=job_of.get(r.id)) for r in runs],
        "active_run": _run_view(active, job=job_of.get(active.id)) if active else None,
        "current": _full_view(db, exp.owner, full, job_of.get(full.id)) if full else None,
        "reproduction": reproduction,
        # Lineage (M2): the experiment this one was forked from, and those forked from it.
        "parent": parent,
        "children": children,
        # Audited edits after the first result (item 13), newest first.
        "edits": _edits_summary(db, exp.id),
    }


def _edits_summary(db: Session, experiment_id: str) -> dict:
    count = db.exec(
        select(func.count())
        .select_from(ExperimentEdit)
        .where(ExperimentEdit.experiment_id == experiment_id)
    ).one()
    rows = db.exec(
        select(ExperimentEdit)
        .where(ExperimentEdit.experiment_id == experiment_id)
        .order_by(ExperimentEdit.number.desc())
        .limit(EDITS_SHOWN)
    ).all()
    return {"count": count, "items": [_edit_view(row) for row in rows]}


def _links(db: Session, experiment_id: str) -> list[ExperimentLink]:
    return list(
        db.exec(
            select(ExperimentLink).where(
                or_(
                    ExperimentLink.child_id == experiment_id,
                    ExperimentLink.parent_id == experiment_id,
                )
            )
        ).all()
    )


def _lineage(db: Session, exp: ResearchExperiment) -> tuple[dict | None, list[dict]]:
    """The parent ({id, number, title, relation} or None) and the children, oldest first.

    Only the owner's experiments that still exist are shown."""
    links = _links(db, exp.id)
    if not links:
        return None, []
    ids = {link.parent_id if link.child_id == exp.id else link.child_id for link in links}
    found = {
        e.id: e
        for e in db.exec(
            select(ResearchExperiment).where(
                ResearchExperiment.id.in_(ids), ResearchExperiment.owner == exp.owner
            )
        ).all()
    }

    def brief(other: ResearchExperiment, relation: str) -> dict:
        return {"id": other.id, "number": other.number, "title": other.title, "relation": relation}

    parent = next(
        (
            brief(found[link.parent_id], link.relation)
            for link in links
            if link.child_id == exp.id and link.parent_id in found
        ),
        None,
    )
    children = sorted(
        (
            brief(found[link.child_id], link.relation)
            for link in links
            if link.parent_id == exp.id and link.child_id in found
        ),
        key=lambda child: child["number"],
    )
    return parent, children


def _owned(db: Session, owner: str, experiment_id: str) -> ResearchExperiment:
    exp = db.get(ResearchExperiment, experiment_id)
    if exp is None or exp.owner != owner:
        raise HTTPException(404, "Experiment not found.")
    return exp


# ---------------------------------------------------------------- experiments


def list_experiments(db: Session, owner: str) -> dict:
    experiments = db.exec(
        select(ResearchExperiment)
        .where(ResearchExperiment.owner == owner)
        .order_by(ResearchExperiment.updated_at.desc())
    ).all()
    runs = db.exec(
        select(ResearchRun)
        .where(ResearchRun.owner == owner)
        .options(defer(ResearchRun.results))
        .order_by(ResearchRun.number.desc())
    ).all()
    _settle(db, list(runs))
    grouped: dict[str, list[ResearchRun]] = {}
    for run in runs:
        grouped.setdefault(run.experiment_id, []).append(run)
    return {"experiments": [_summary(e, grouped.get(e.id, [])) for e in experiments]}


def get_experiment(db: Session, owner: str, experiment_id: str) -> dict:
    return _detail(db, _owned(db, owner, experiment_id))


def create(db: Session, owner: str, payload: ExperimentCreate, key: str | None = None) -> dict:
    if payload.run and key:
        replayed = _replay(db, owner, key, "run")
        if replayed is not None:
            return _detail(db, _owned(db, owner, replayed[0].experiment_id))
    count = db.exec(
        select(func.count())
        .select_from(ResearchExperiment)
        .where(ResearchExperiment.owner == owner)
    ).one()
    if count >= MAX_EXPERIMENTS:
        raise HTTPException(
            409, f"Delete an experiment first: the registry holds {MAX_EXPERIMENTS}."
        )
    spec = _with_version(db, owner, payload.spec, payload.strategy_version_id)
    if payload.run:
        _guard_active(db, owner)
    number = (
        db.exec(
            select(func.max(ResearchExperiment.number)).where(ResearchExperiment.owner == owner)
        ).one()
        or 0
    ) + 1
    now = _now()
    exp = ResearchExperiment(
        id=str(uuid.uuid4()),
        owner=owner,
        number=number,
        title=payload.title,
        hypothesis=payload.hypothesis,
        hypothesis_registered_at=now,
        spec=spec.model_dump(mode="json"),
        notebook={},
        created_at=now,
        updated_at=now,
        strategy_version_id=_registered(db, owner, spec),
    )
    db.add(exp)
    db.commit()
    db.refresh(exp)
    if payload.run:
        try:
            run, _ = _enqueue(db, owner, exp, spec, "run", key=key, same_experiment=False)
        except HTTPException:
            # The queue refused the run before inserting it (full, or another run won the
            # race): register nothing, so retrying the request cannot leave a duplicate.
            db.delete(exp)
            db.commit()
            raise
        if run.experiment_id != exp.id:
            # The same request, sent twice at once: the other copy registered it.
            db.delete(exp)
            db.commit()
            return _detail(db, _owned(db, owner, run.experiment_id))
    return _detail(db, exp)


EDITS_SHOWN = 50


def _audited(exp: ResearchExperiment) -> dict:
    """The parts of an experiment an edit after its first result is recorded for."""
    return {
        "title": exp.title,
        "spec_sha256": provenance.digest(exp.spec),
        "strategy_version_id": exp.strategy_version_id,
        "conclusion": exp.notebook.get("conclusion") or "",
        "limitations": exp.notebook.get("limitations") or "",
        "decision": exp.notebook.get("decision") or "",
    }


def _record_edit(db: Session, exp: ResearchExperiment, before: dict, current: str) -> None:
    """Keep the change as an audited edit (PRD §14), numbered per experiment."""
    after = _audited(exp)
    fields = [key for key in before if before[key] != after[key]]
    if not fields:
        return
    last = db.exec(
        select(func.max(ExperimentEdit.number)).where(ExperimentEdit.experiment_id == exp.id)
    ).one()
    db.add(
        ExperimentEdit(
            id=str(uuid.uuid4()),
            experiment_id=exp.id,
            owner=exp.owner,
            number=(last or 0) + 1,
            fields=fields,
            before={key: before[key] for key in fields},
            after={key: after[key] for key in fields},
            current_run_id=current,
        )
    )


def _edit_view(row: ExperimentEdit) -> dict:
    return {
        "number": row.number,
        "fields": row.fields,
        "before": row.before,
        "after": row.after,
        "current_run_id": row.current_run_id,
        "created_at": row.created_at,
    }


def edits(db: Session, owner: str, experiment_id: str) -> dict:
    """Every audited edit of an experiment, newest first."""
    exp = _owned(db, owner, experiment_id)
    rows = db.exec(
        select(ExperimentEdit)
        .where(ExperimentEdit.experiment_id == exp.id)
        .order_by(ExperimentEdit.number.desc())
    ).all()
    return {"experiment_id": exp.id, "edits": [_edit_view(row) for row in rows]}


def update(db: Session, owner: str, experiment_id: str, payload: ExperimentUpdate) -> dict:
    exp = _owned(db, owner, experiment_id)
    current = _current(_runs(db, exp.id))
    # After the first result, the experiment's metadata changes only by audited edits.
    before = _audited(exp) if current is not None else None
    data = payload.model_dump(exclude_unset=True)
    pointed = payload.strategy_version_id
    if pointed is not None:
        # Checked before anything changes: another owner's version is a 404.
        strategies.owned_version(db, owner, pointed)
    if data.get("hypothesis") is not None and data["hypothesis"] != exp.hypothesis:
        if current is not None:
            raise HTTPException(
                409,
                "The hypothesis was registered before the first result and is now locked. "
                "Record what you learned in the conclusion instead.",
            )
        exp.hypothesis = data["hypothesis"]
        exp.hypothesis_registered_at = _now()
    if data.get("title") is not None:
        exp.title = data["title"]
    if payload.spec is not None or pointed is not None:
        spec = payload.spec or ExperimentSpec.model_validate(exp.spec)
        spec = _with_version(db, owner, spec, pointed)
        exp.spec = spec.model_dump(mode="json")
        # Editing registers nothing: the reference is to an existing version or null.
        exp.strategy_version_id = _registered(db, owner, spec)
    if payload.notebook is not None:
        exp.notebook = {**exp.notebook, **payload.notebook.model_dump(exclude_unset=True)}
    exp.updated_at = _now()
    if before is not None:
        _record_edit(db, exp, before, current.id)
    db.add(exp)
    try:
        db.commit()
    except IntegrityError:
        # Two edits numbered at once: neither is lost silently; the later one is refused.
        db.rollback()
        raise HTTPException(
            409, "The experiment was edited at the same time. Reload it and try again."
        ) from None
    db.refresh(exp)
    return _detail(db, exp)


def delete(db: Session, owner: str, experiment_id: str) -> dict:
    exp = _owned(db, owner, experiment_id)
    runs = _runs(db, exp.id)
    if any(r.status in ACTIVE for r in runs):
        raise HTTPException(409, "Wait for the run in progress to finish before deleting.")
    _guard_registered(db, exp)
    artifacts.delete_for_experiment(db, owner, exp.id, [run.id for run in runs])
    jobs.delete_for_runs(db, [run.id for run in runs])
    studies.delete_for_runs(db, [run.id for run in runs])
    # Its links go with it, as parent and as child; its children remain, without a parent.
    for link in _links(db, exp.id):
        db.delete(link)
    for row in db.exec(select(ExperimentEdit).where(ExperimentEdit.experiment_id == exp.id)):
        db.delete(row)
    for run in runs:
        db.delete(run)
    db.flush()
    db.delete(exp)
    db.commit()
    return {"ok": True}


def _guard_registered(db: Session, exp: ResearchExperiment) -> None:
    """Refuse (409) to delete an experiment whose runs trained a registered model version.

    Every version keeps its training run (PRD §9.3), archived versions included."""
    backing = db.exec(
        select(Model.name, ModelVersion.version)
        .join(Model, Model.id == ModelVersion.model_id)
        .where(ModelVersion.experiment_id == exp.id)
        .order_by(Model.name, ModelVersion.version)
    ).all()
    if backing:
        named = ", ".join(f"{name} v{version}" for name, version in backing[:5])
        more = f" and {len(backing) - 5} more" if len(backing) > 5 else ""
        raise HTTPException(
            409,
            f"Registered model versions were trained by this experiment's runs ({named}{more}). "
            "The model registry keeps every version's training run, so the experiment "
            "cannot be deleted.",
        )


def fork(db: Session, owner: str, experiment_id: str, payload: ExperimentFork | None) -> dict:
    """Copy an experiment's specification into a new experiment, linked to it as a fork.

    The fork has no runs and an empty write-up. Its hypothesis, the parent's unless one is
    given, is registered now. It starts no run, so it spends no run budget."""
    parent = _owned(db, owner, experiment_id)
    payload = payload or ExperimentFork()
    count = db.exec(
        select(func.count())
        .select_from(ResearchExperiment)
        .where(ResearchExperiment.owner == owner)
    ).one()
    if count >= MAX_EXPERIMENTS:
        raise HTTPException(
            409, f"Delete an experiment first: the registry holds {MAX_EXPERIMENTS}."
        )
    number = (
        db.exec(
            select(func.max(ResearchExperiment.number)).where(ResearchExperiment.owner == owner)
        ).one()
        or 0
    ) + 1
    title = payload.title or (parent.title[: TITLE_MAX - len(FORK_SUFFIX)].rstrip() + FORK_SUFFIX)
    now = _now()
    child = ResearchExperiment(
        id=str(uuid.uuid4()),
        owner=owner,
        number=number,
        title=title,
        hypothesis=payload.hypothesis or parent.hypothesis,
        hypothesis_registered_at=now,
        spec=copy.deepcopy(parent.spec),
        notebook={},
        created_at=now,
        updated_at=now,
        strategy_version_id=_registered(db, owner, ExperimentSpec.model_validate(parent.spec)),
    )
    db.add(child)
    db.add(ExperimentLink(child_id=child.id, parent_id=parent.id, relation=FORK, created_at=now))
    db.commit()
    db.refresh(child)
    return _detail(db, child)


# ---------------------------------------------------------------- runs


def _guard_active(db: Session, owner: str) -> None:
    runs = list(
        db.exec(
            select(ResearchRun)
            .where(ResearchRun.owner == owner, ResearchRun.status.in_(ACTIVE))
            .options(defer(ResearchRun.results))
        ).all()
    )
    _settle(db, runs)
    if any(r.status in ACTIVE for r in runs):
        raise HTTPException(409, "A research run is already in progress. Wait for it to finish.")


def _with_version(
    db: Session, owner: str, spec: ExperimentSpec, version_id: str | None
) -> ExperimentSpec:
    """The specification with the name and code of the owner's strategy version, if one is
    named (404 for another owner's); otherwise unchanged."""
    if version_id is None:
        return spec
    version = strategies.owned_version(db, owner, version_id)
    strategy = spec.strategy.model_copy(update={"name": version.name, "code": version.code})
    return spec.model_copy(update={"strategy": strategy})


def _registered(db: Session, owner: str, spec: ExperimentSpec) -> str | None:
    """The id of the registered version of the specification's code, or None."""
    found = strategies.find(db, owner, spec.strategy.name, spec.strategy.code)
    return found.id if found else None


def _replay(
    db: Session,
    owner: str,
    key: str,
    kind: str,
    experiment_id: str | None = None,
    rerun_of: str | None = None,
) -> tuple[ResearchRun, ResearchJob] | None:
    """The run an earlier request with this Idempotency-Key started, if any.

    The same key for a different request (another experiment, kind or original) is a
    client error: it is refused rather than answered with an unrelated run."""
    job = jobs.by_key(db, owner, key)
    if job is None:
        return None
    run = db.get(ResearchRun, job.run_id)
    if (
        run is None
        or run.kind != kind
        or (experiment_id is not None and run.experiment_id != experiment_id)
        or (rerun_of is not None and run.rerun_of != rerun_of)
    ):
        raise HTTPException(409, "This Idempotency-Key was already used for another request.")
    _settle(db, [run])
    return run, job


def _enqueue(
    db,
    owner,
    exp,
    spec: ExperimentSpec,
    kind: str,
    rerun_of: str | None = None,
    key: str | None = None,
    same_experiment: bool = True,
    pin: dict | None = None,
    extra: dict | None = None,
) -> tuple[ResearchRun, ResearchJob]:
    """Register a run and its job in one transaction, then hand the job to a worker.

    Admission lives in the job table, so it holds across API processes: the queue cap
    counts active jobs, and a second active job for the owner violates the
    `active_owner` unique constraint. `same_experiment` is False for a create-and-run,
    whose duplicate registered its own experiment. `pin`, for a reproduction, is the
    dataset version to read, frozen beside the specification and never inside it, so
    neither `config_sha256` nor the random-timing seed moves (gap analysis risk 2).
    `extra` adds keys beside the specification the same way: a study's settings (M7)."""
    _guard_active(db, owner)
    if jobs.active_count(db) >= MAX_PENDING:
        raise HTTPException(503, "The research queue is full. Try again in a minute.")
    strategy = strategies.register(db, owner, spec.strategy.name, spec.strategy.code)
    # The trial count is history, not specification: freeze it with the run so
    # that a rerun repeats the original's multiple-testing context exactly. The
    # comparison measures (labs M18A) are frozen the same way: a copy measures what its
    # original measured, so a rerun of a run stored before them still matches it.
    if kind in COPIES:
        prior = db.get(ResearchRun, rerun_of).spec.get("prior_trials", 0)
        measures = db.get(ResearchRun, rerun_of).spec.get("evaluation")
    else:
        prior = _prior_trials(owner, spec, strategy.sha256, pin)
        measures = evaluation.VERSION
    number = (
        db.exec(
            select(func.max(ResearchRun.number)).where(ResearchRun.experiment_id == exp.id)
        ).one()
        or 0
    ) + 1
    run = ResearchRun(
        id=str(uuid.uuid4()),
        experiment_id=exp.id,
        owner=owner,
        number=number,
        kind=kind,
        rerun_of=rerun_of,
        status="queued",
        stage="queued",
        progress={"done": 0, "total": None},
        spec={
            "experiment": spec.model_dump(mode="json"),
            "prior_trials": prior,
            "strategy": {
                "id": strategy.id,
                "name": strategy.name,
                "version": strategy.version,
                "sha256": strategy.sha256,
            },
            **({"dataset_version": pin} if pin is not None else {}),
            **({"evaluation": measures} if measures else {}),
            **(extra or {}),
        },
        heartbeat_at=time.time(),
        strategy_version_id=strategy.id,
    )
    # Known now: it depends on the frozen specification only (contracts/ids.py).
    run.execution_config_id = ids.execution_config_id(run.spec)
    job = jobs.new(owner, run.id, key)
    exp_id = exp.id
    db.add(run)
    db.add(job)
    exp.updated_at = _now()
    current = exp.spec["strategy"]
    if (
        current["name"] == strategy.name
        and strategies.code_sha256(current["code"]) == strategy.sha256
    ):
        # The run registered the experiment's own code (a rerun may freeze older code).
        exp.strategy_version_id = strategy.id
    db.add(exp)
    try:
        db.commit()
    except IntegrityError:
        # Another request won the race: the same Idempotency-Key, or another run of
        # this owner's that became active meanwhile (possibly in another process).
        db.rollback()
        replayed = (
            _replay(
                db,
                owner,
                key,
                kind,
                experiment_id=exp_id if same_experiment else None,
                rerun_of=rerun_of,
            )
            if key
            else None
        )
        if replayed is not None:
            return replayed
        raise HTTPException(
            409, "A research run is already in progress. Wait for it to finish."
        ) from None
    db.refresh(run)
    db.refresh(job)
    if jobs.mode() == "embedded":
        _dispatch(job.id)
    return run, job


def start_run(
    db: Session,
    owner: str,
    experiment_id: str,
    key: str | None = None,
    store: datasets.StoreSource | None = None,
) -> dict:
    """Queue a run of the current specification, on its dataset or, with `store`, on one
    member of an as-of universe snapshot from the data lab (materialized now)."""
    exp = _owned(db, owner, experiment_id)
    replayed = key and _replay(db, owner, key, "run", experiment_id=exp.id)
    if not replayed:
        spec = ExperimentSpec.model_validate(exp.spec)
        pin = None
        if store is not None:
            _guard_active(db, owner)
            pin = _store_pin(db, owner, store)
        replayed = _enqueue(db, owner, exp, spec, "run", key=key, pin=pin)
    run, job = replayed
    return _run_view(run, job=job)


def _store_pin(db: Session, owner: str, store: datasets.StoreSource) -> dict:
    """The snapshot version a store run reads, frozen like a reproduction's pin, with
    the member it reads and the request that made it (for a rerun to repeat)."""
    version, extra = datasets.run_source(db, owner, store)
    return {**_pin(version), **extra}


def _store_request(run: ResearchRun) -> datasets.StoreSource | None:
    frozen = (run.spec or {}).get("dataset_version") or {}
    request = frozen.get("store")
    if not request:
        return None
    fields = ("dataset_id", "universe", "as_of", "view", "security_id")
    return datasets.StoreSource(**{name: request[name] for name in fields})


def _original(db: Session, owner: str, run_id: str) -> tuple[ResearchRun, ResearchExperiment]:
    """The completed run a rerun or reproduction repeats; a copy resolves to its original."""
    original = db.get(ResearchRun, run_id)
    if original is None or original.owner != owner:
        raise HTTPException(404, "Run not found.")
    if original.kind in COPIES and original.rerun_of:
        original = db.get(ResearchRun, original.rerun_of)
    if original is None or original.status != "completed":
        raise HTTPException(409, "Only a completed run can be reproduced.")
    if studies.is_study(original):
        raise HTTPException(
            409,
            "A study is not rerun. Start another study with the same settings and seed: "
            "it repeats the same trial sequence.",
        )
    return original, _owned(db, owner, original.experiment_id)


def rerun(db: Session, owner: str, run_id: str, key: str | None = None) -> dict:
    """Run a completed run's frozen specification again on the current data."""
    original, exp = _original(db, owner, run_id)
    replayed = key and _replay(db, owner, key, "rerun", rerun_of=original.id)
    if not replayed:
        spec = ExperimentSpec.model_validate(original.spec["experiment"])
        # A store run reruns on the store as it is now: the same request, materialized
        # again (the same snapshot while the store is unchanged).
        store = _store_request(original)
        pin = _store_pin(db, owner, store) if store is not None else None
        replayed = _enqueue(db, owner, exp, spec, "rerun", rerun_of=original.id, key=key, pin=pin)
    run, job = replayed
    return _run_view(run, job=job)


def reproduce(db: Session, owner: str, run_id: str, key: str | None = None) -> dict:
    """Run a completed run's frozen specification again on the dataset version it read.

    The run reads that version's retained bytes, verified by SHA-256, never the current
    file; generated data is regenerated from the version's settings. The request is
    refused (409, nothing registered) when the bytes cannot be had."""
    original, exp = _original(db, owner, run_id)
    replayed = key and _replay(db, owner, key, "reproduce", rerun_of=original.id)
    if not replayed:
        version = _version_read_by(db, original)
        _ensure_retained(version)
        spec = ExperimentSpec.model_validate(original.spec["experiment"])
        pin = _pin(version)
        if version.kind == datasets.SNAPSHOT:
            frozen = original.spec["dataset_version"]
            pin.update(security_id=frozen["security_id"], store=frozen["store"])
        replayed = _enqueue(
            db, owner, exp, spec, "reproduce", rerun_of=original.id, key=key, pin=pin
        )
    run, job = replayed
    return _run_view(run, job=job)


def _pin(version: DatasetVersion) -> dict:
    return {
        "id": version.id,
        "key": version.key,
        "version": version.version,
        "sha256": version.sha256,
        "kind": version.kind,
    }


def _version_read_by(db: Session, run: ResearchRun) -> DatasetVersion:
    """The dataset version a completed run read: by its row id since M1, otherwise (a
    run stored before M1) by its key and content digest, which identify it too."""
    dataset = (run.provenance or {}).get("dataset") or {}
    version = db.get(DatasetVersion, dataset["version_id"]) if dataset.get("version_id") else None
    if version is None and dataset.get("key") and dataset.get("version_sha256"):
        version = db.exec(
            select(DatasetVersion).where(
                DatasetVersion.key == dataset["key"],
                DatasetVersion.sha256 == dataset["version_sha256"],
            )
        ).first()
    if version is None or version.sha256 != dataset.get("version_sha256"):
        raise HTTPException(
            409,
            "The dataset version this run read is not registered, so it cannot be "
            "reproduced with its original data. Rerun it to use the current data.",
        )
    return version


def _ensure_retained(version: DatasetVersion) -> None:
    """Refuse (409) a historical version whose bytes cannot be read back and verified.

    Bytes never kept (a version registered before M1) are first kept from the current
    file when it still hashes to the version, as any run reading it would (M1's
    backfill). Kept bytes that no longer verify are refused, never silently replaced.
    Generated data keeps no bytes: the worker regenerates and verifies it. A data-lab
    snapshot always kept its bytes, and has no file to keep them from again."""
    if version.kind == datasets.SNAPSHOT:
        try:
            artifacts.read_dataset(version.sha256)
            return
        except (artifacts.ContentNotRetained, artifacts.ContentMismatch) as error:
            raise HTTPException(
                409, f"{error} This run cannot be reproduced with its original data."
            ) from None
    if version.kind != "historical":
        return
    name = f"{version.key} v{version.version}"
    try:
        artifacts.read_dataset(version.sha256)
        return
    except artifacts.ContentNotRetained:
        symbol = version.key.split(":", 1)[1]
        if artifacts.retain_dataset(DATA_DIR / f"{symbol}.parquet", version.sha256):
            return
        reason = (
            f"Dataset version {name}: content not retained. It was registered before Quanta "
            "kept dataset bytes, and its file has changed since"
        )
        advice = "Rerun it to use the current data instead."
    except artifacts.ContentMismatch:
        reason = f"Dataset version {name}: the stored bytes do not match its SHA-256"
        advice = (
            "A run that reads the file keeps them again while the file still holds this "
            "version; otherwise, rerun it to use the current data."
        )
    raise HTTPException(
        409, f"{reason}, so this run cannot be reproduced with its original data. {advice}"
    )


def _owned_run(db: Session, owner: str, run_id: str) -> ResearchRun:
    run = db.get(ResearchRun, run_id)
    if run is None or run.owner != owner:
        raise HTTPException(404, "Run not found.")
    return run


def _full_view(db: Session, owner: str, run: ResearchRun, job: ResearchJob | None) -> dict:
    """A run with its specification, provenance and results, and (labs M18A) its output
    artifacts: what it produced and what names it."""
    from quanta.services import reproducibility

    view = _run_view(run, full=True, job=job)
    return {**view, "artifacts": reproducibility.run_artifacts(db, owner, run.id)}


def get_run(db: Session, owner: str, run_id: str) -> dict:
    run = _owned_run(db, owner, run_id)
    _settle(db, [run])
    return _full_view(db, owner, run, jobs.for_runs(db, [run.id]).get(run.id))


def cancel_run(db: Session, owner: str, run_id: str) -> dict:
    """Cancel a queued or running run. Repeating it, or cancelling an ended run, changes
    nothing and answers with the run as it is."""
    run = _owned_run(db, owner, run_id)
    _settle(db, [run])
    job = jobs.cancel(db, run)
    return _run_view(run, job=job)


# ---------------------------------------------------------------- the job


class _Progress:
    """Throttled, thread-safe progress and heartbeat writes from a running job.

    Each report is also where a stopped job (cancelled, past its deadline, released)
    leaves the pipeline: `control.check()` raises Stopped."""

    def __init__(self, run_id: str, control: job_control.Control | None = None):
        self.run_id, self.lock, self.stage, self.last = run_id, threading.Lock(), None, 0.0
        self.control = control

    def __call__(self, stage: str, done: int, total: int) -> None:
        if self.control is not None:
            self.control.check()
        with self.lock:
            now = time.time()
            if stage == self.stage and now - self.last < 0.4 and done < total:
                return
            self.stage, self.last = stage, now
            with Session(engine) as db:
                run = db.get(ResearchRun, self.run_id)
                if run is None or run.status != "running":
                    return
                run.stage, run.progress, run.heartbeat_at = (
                    stage,
                    {"done": done, "total": total},
                    now,
                )
                db.add(run)
                db.commit()


def _run_many(code: str, control: job_control.Control | None = None):
    def run_many(calls, on_done):
        def one(call):
            if control is not None:
                control.check()  # a stopped job starts no further sandbox process
            data, params = call
            try:
                output = runner.run(code, data, params, control=control)
            except runner.ExecutionError as error:
                output = {"error": str(error)}
            on_done()
            return output

        return list(SANDBOX.map(one, calls))

    return run_many


def _dataset_version(described: dict, kind: str, bars: list[dict], bars_sha: str) -> DatasetVersion:
    """Register the dataset's content as a version, reusing it when the content is unchanged.

    A historical version's file bytes are kept under its SHA-256, so the version can be
    read back after the file changes. That covers a new version and, when the file still
    hashes to it, a version registered before bytes were kept (a backfill).
    """
    if kind == "historical":
        source = market_data.provider("historical")
        version_sha = described["file_sha256"]
        full = None
        artifacts.retain_dataset(
            DATA_DIR / f"{described['settings']['symbol']}.parquet", version_sha
        )
    else:
        version_sha, full = bars_sha, bars
    key = described["key"]
    query = select(DatasetVersion).where(
        DatasetVersion.key == key, DatasetVersion.sha256 == version_sha
    )
    with _version_lock, Session(engine) as db:
        for _ in range(5):
            found = db.exec(query).first()
            if found:
                return found
            if full is None:
                full = source.full(described["settings"]["symbol"])
            latest = (
                db.exec(
                    select(func.max(DatasetVersion.version)).where(DatasetVersion.key == key)
                ).one()
                or 0
            )
            row = _dataset_row(key, latest + 1, version_sha, kind, described, full)
            db.add(row)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                continue
            db.refresh(row)
            return row
    raise ValueError("Could not register the dataset version. Try again.")


def _dataset_row(key, version, version_sha, kind, described, full) -> DatasetVersion:
    return DatasetVersion(
        id=str(uuid.uuid4()),
        key=key,
        version=version,
        sha256=version_sha,
        kind=kind,
        meta={
            "label": described["label"],
            "source": described["source"],
            "settings": described["settings"],
            "bars": len(full),
            "start": full[0]["time"],
            "end": full[-1]["time"],
            "retrieved": described.get("file_modified") or _now(),
        },
        quality=data_quality(full),
    )


def load_version(version: DatasetVersion) -> bytes:
    """The bytes a dataset version was registered with, verified against its SHA-256.

    For an import: the Parquet file as it was kept. For generated data, which keeps no
    bytes: the canonical JSON of the bars regenerated from the version's settings, the
    same bytes its SHA-256 was taken over. Raises artifacts.ContentNotRetained when an
    import's bytes were never kept, and artifacts.ContentMismatch when the bytes no
    longer hash to the version.
    """
    if version.kind in ("historical", datasets.SNAPSHOT):
        return artifacts.read_dataset(version.sha256)
    if version.kind != "synthetic":
        raise ValueError(f"Dataset version {version.key} has no single file to load.")
    return provenance.canonical(_regenerated(version))


def _regenerated(version: DatasetVersion) -> list[dict]:
    """A generated version's bars, rebuilt from its settings and verified against its SHA-256."""
    params = DatasetParams(**version.meta["settings"])
    bars = market_data.provider("synthetic").bars(params)
    if provenance.digest(bars) != version.sha256:
        raise artifacts.ContentMismatch(
            f"Dataset version {version.key}@v{version.version}: the regenerated bars do "
            "not match its SHA-256 and were refused."
        )
    return bars


def _pinned(pin: dict, spec: ExperimentSpec) -> tuple[DatasetVersion, dict, list[dict]]:
    """A reproduction's dataset: the pinned version, its description and its bars.

    The bars come from the version's retained bytes, verified again here because they may
    have changed since the request, or are regenerated and verified for generated data.
    The current file is never read, and no version is registered."""
    with Session(engine) as db:
        version = db.get(DatasetVersion, pin["id"])
    if version is None or version.sha256 != pin["sha256"]:
        raise ValueError(
            f"Dataset version {pin['key']} v{pin['version']} is no longer registered, so the "
            "run cannot be reproduced with its original data."
        )
    if version.kind == datasets.SNAPSHOT:
        bars = datasets.snapshot_bars(load_version(version), pin["security_id"])
        return version, datasets.describe_snapshot(version, pin), bars
    params = spec.dataset.params
    if version.kind == "historical":
        source = market_data.provider("historical")
        return (
            version,
            source.identity(params),
            source.bars_from(load_version(version), params.years),
        )
    described = market_data.provider("synthetic").describe(params)
    return version, described, _regenerated(version)


SINGLE_PATH = "Historical data has a single path; rely on walk-forward."
SNAPSHOT_PATH = "A data-lab snapshot is a single path of its own data; rely on walk-forward."


def _single_path(spec: ExperimentSpec) -> ExperimentSpec:
    """The specification as the pipeline must see a data-lab run.

    The run reads snapshot bars, not the specification's dataset, so the pipeline must
    not generate alternative synthetic paths (or report a dataset seed) from that unread
    dataset. Marking the copy single-path does that without touching the pipeline,
    whose source is fingerprinted (gap analysis risk 3). The copy is not validated and
    never stored: the run keeps the frozen specification, and `config_sha256` is taken
    from it. The random-timing seed derives from this copy, so it differs from a run of
    the same specification on its own synthetic data, and is the same for every rerun
    and reproduction of the store run."""
    return spec.model_copy(
        update={"dataset": spec.dataset.model_copy(update={"kind": "historical"})}
    )


def _relabelled(value):
    """Results of a data-lab run without the pipeline's wording for imported history."""
    if isinstance(value, dict):
        return {k: _relabelled(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_relabelled(v) for v in value]
    return SNAPSHOT_PATH if value == SINGLE_PATH else value


def _configuration(spec_json: dict) -> dict:
    """What `config_sha256` covers (contracts/ids.py: the shape is frozen there)."""
    return ids.configuration(spec_json)


def _store_data(pin: dict | None) -> dict | None:
    """What a data-lab run read, for its trial keys: the snapshot and the member."""
    if not pin or "store" not in pin:
        return None
    return {"snapshot_sha256": pin["sha256"], "security_id": pin["security_id"]}


def _trial_keys(experiment: dict, strategy_sha: str, data: dict | None = None) -> set[str]:
    """One key per configuration a run evaluates: the code, the data it saw and its params.

    Re-running the same configuration is not a new trial, so keys, not run sizes, are
    what the multiple-testing count adds up. `data` replaces the specification's dataset
    for a run that read a data-lab snapshot; without it the keys are unchanged.
    """
    spec = ExperimentSpec.model_validate(experiment)
    dataset = data if data is not None else spec.dataset.model_dump(mode="json")
    return {
        _trial_key(strategy_sha, dataset, params)
        for params in expand_grid(spec.strategy.parameters)
    }


def _trial_key(strategy_sha: str, dataset: dict, params: dict) -> str:
    return provenance.digest({"strategy": strategy_sha, "dataset": dataset, "params": params})[:24]


# Study trials that count as tried: the search saw their result (labs M8). A pruned trial
# was stopped part-way and a cancelled one never finished, so neither counts.
COUNTED_TRIALS = ("complete", "failed")


def _tried(owner: str, name: str) -> tuple[set[str], set[str]]:
    """Keys of the configurations of strategy `name` the owner has tried: in completed
    runs of kind `run`, and in study trials that completed or failed.

    A study trial's key is built as a run configuration's is, from the study's strategy
    digest, its dataset and the trial's parameters. A grid study over the experiment's own
    grid therefore adds nothing that a run of that grid has already counted.
    """
    with Session(engine) as db:
        rows = db.exec(
            select(ResearchRun.id, ResearchRun.kind, ResearchRun.spec).where(
                ResearchRun.owner == owner,
                or_(
                    and_(ResearchRun.kind == "run", ResearchRun.status == "completed"),
                    ResearchRun.kind == studies.STUDY,
                ),
            )
        ).all()
        searched = {
            run_id: frozen
            for run_id, kind, frozen in rows
            if kind == studies.STUDY and frozen["experiment"]["strategy"]["name"] == name
        }
        trials = (
            db.exec(
                select(ResearchTrial.run_id, ResearchTrial.params).where(
                    ResearchTrial.run_id.in_(list(searched)),
                    ResearchTrial.status.in_(COUNTED_TRIALS),
                )
            ).all()
            if searched
            else []
        )
    runs: set[str] = set()
    for _, kind, frozen in rows:
        if kind == "run" and frozen["experiment"]["strategy"]["name"] == name:
            runs |= _trial_keys(
                frozen["experiment"],
                frozen["strategy"]["sha256"],
                _store_data(frozen.get("dataset_version")),
            )
    datasets = {
        run_id: ExperimentSpec.model_validate(frozen["experiment"]).dataset.model_dump(mode="json")
        for run_id, frozen in searched.items()
    }
    found = {
        _trial_key(searched[run_id]["strategy"]["sha256"], datasets[run_id], params)
        for run_id, params in trials
    }
    return runs, found


def tried(owner: str, name: str) -> dict:
    """How many distinct configurations of strategy `name` the owner has tried so far: in
    completed runs, in counted study trials, and in all (a configuration that was both run
    and studied counts once)."""
    runs, found = _tried(owner, name)
    return {"runs": len(runs), "study_trials": len(found), "total": len(runs | found)}


def _prior_trials(
    owner: str, spec: ExperimentSpec, strategy_sha: str, pin: dict | None = None
) -> int:
    """Distinct configurations of this strategy name tried in earlier completed runs and in
    study trials that completed or failed, excluding the ones this run repeats."""
    runs, found = _tried(owner, spec.strategy.name)
    mine = _trial_keys(spec.model_dump(mode="json"), strategy_sha, _store_data(pin))
    return len((runs | found) - mine)


def _finish(
    run_id: str,
    held: jobs.Claim | None = None,
    artifact=None,
    job_state: str = "completed",
    job_error: str | None = None,
    usage: dict | None = None,
    **changes,
) -> None:
    """Write a running run's final state, with its job's; `artifact`, if given, too.

    Fenced: with `held`, nothing is written unless this attempt still holds the job (its
    lease may have run out and another worker taken the run)."""
    with Session(engine) as db:
        job = jobs.owned(db, held) if held is not None else None
        if held is not None and job is None:
            return
        run = db.get(ResearchRun, run_id)
        # A reader may have declared the run interrupted (its heartbeat went quiet) and let
        # the owner start another; never bring it back, or two runs would be live at once.
        if run is None or run.status != "running":
            if job is not None:
                jobs.close(job, "failed", "The run ended before its job finished.", usage)
                db.add(job)
                db.commit()
            return
        for key, value in changes.items():
            setattr(run, key, value)
        run.heartbeat_at = time.time()
        db.add(run)
        if job is not None:
            jobs.close(job, job_state, job_error, usage)
            db.add(job)
        if artifact is not None:
            db.add(artifact)
        db.commit()


def summary_count(results: dict) -> int:
    """Configurations a run evaluated: its grid, or a study's trials."""
    if results.get("kind") == studies.STUDY:
        return results["trials"]["total"]
    return len(results["configurations"])


def _usage(held: jobs.Claim | None) -> dict | None:
    return held.control.usage(shared=held.shared) if held is not None else None


def _stopped(run_id: str, held: jobs.Claim | None, reason: str, started: float) -> None:
    """End a job its worker stopped: cancelled, past its deadline, released or lost."""
    duration = round((time.perf_counter() - started) * 1000)
    if reason == "cancelled":
        _finish(
            run_id,
            held,
            job_state="cancelled",
            job_error=jobs.CANCELLED_RUNNING,
            usage=_usage(held),
            status="failed",
            stage="cancelled",
            error=jobs.CANCELLED_RUNNING,
            finished_at=_now(),
            duration_ms=duration,
        )
    elif reason == "deadline":
        seconds = held.deadline_seconds if held is not None else jobs.RUN_DEADLINE
        message = f"The run exceeded its {seconds:g}-second deadline and was stopped."
        _finish(
            run_id,
            held,
            job_state="failed",
            job_error=message,
            usage=_usage(held),
            status="failed",
            stage="failed",
            error=message,
            finished_at=_now(),
            duration_ms=duration,
        )
    elif reason == "released" and held is not None:
        jobs.release(engine, held)
    # "lost": another worker, or a reader, owns the run now. Write nothing.


def _execute(run_id: str, held: jobs.Claim | None = None) -> None:
    """Run one research run: data, pipeline, provenance, then the final write.

    A worker calls it with the job it claimed (`held`); its control stops the run when
    the owner cancels it, the deadline passes or the worker shuts down."""
    control = held.control if held is not None else None
    if control is not None:
        control.begin()
    started = time.perf_counter()
    record = {"event": "research_run", "run_id": run_id}
    if held is not None:
        record.update(job_id=held.job_id, attempt=held.attempts)
    try:
        with Session(engine) as db:
            run = db.get(ResearchRun, run_id)
            if run is None or run.status != "queued":
                if held is not None:
                    jobs.abandon(engine, held, "The run was no longer queued when its job started.")
                record.update(status="skipped")
                return
            run.status, run.stage, run.started_at = "running", "data", _now()
            run.heartbeat_at = time.time()
            db.add(run)
            db.commit()
            spec = ExperimentSpec.model_validate(run.spec["experiment"])
            strategy = run.spec["strategy"]
            kind, rerun_of = run.kind, run.rerun_of
            owner, experiment_id, number = run.owner, run.experiment_id, run.number
            prior = run.spec.get("prior_trials", 0)
            measures = run.spec.get("evaluation")
            pin = run.spec.get("dataset_version")
            frozen_study = run.spec.get("study")
            record.update(
                experiment_id=run.experiment_id, kind=kind, strategy_version=strategy["version"]
            )
        if held is not None:
            held.executing = True
        if pin is None:
            source = market_data.provider(spec.dataset.kind)
            described = source.describe(spec.dataset.params)
            bars = source.bars(spec.dataset.params)
            bars_sha = provenance.digest(bars)
            version = _dataset_version(described, spec.dataset.kind, bars, bars_sha)
        else:
            version, described, bars = _pinned(pin, spec)
            bars_sha = provenance.digest(bars)
        record["dataset_version"] = f"{version.key}@v{version.version}"
        store_run = "store" in described
        study = None
        if kind == studies.STUDY:
            # A hyperparameter study (M7): its trials go to researchtrial as they end.
            results, study = studies.execute(
                run_id=run_id,
                experiment_id=experiment_id,
                owner=owner,
                spec=spec,
                frozen=frozen_study,
                bars=bars,
                control=control,
                held=held,
                progress=_Progress(run_id, control),
            )
        else:
            results = pipeline.execute(
                _single_path(spec) if store_run else spec,
                bars,
                _run_many(spec.strategy.code, control),
                _Progress(run_id, control),
                prior,
                measures,
            )
        if store_run:
            results = _relabelled(results)
        configuration = _configuration(spec.model_dump(mode="json"))
        commit, revision_source = provenance.code_revision()
        prov = {
            "quanta_version": quanta.__version__,
            "engine": provenance.ENGINE,
            # Lineage facts sit beside the fingerprinted ones; ENVIRONMENT goes last so its
            # sha256, the value reruns compare, can never be overwritten.
            "environment": {**provenance.lineage_environment(), **provenance.ENVIRONMENT},
            "runtime": os.getenv("QUANTA_SANDBOX", "guided"),
            "git_commit": commit,
            "code_revision_source": revision_source,
            # Beside the environment snapshot (contracts/ids.py), so `environment_id` and
            # rerun verdicts do not depend on them.
            "hardware": provenance.hardware(),
            "packages": provenance.packages(),
            "dataset": {
                "kind": datasets.SNAPSHOT if "store" in described else spec.dataset.kind,
                "key": version.key,
                "label": described["label"],
                "source": described["source"],
                "version": version.version,
                "version_id": version.id,
                "version_sha256": version.sha256,
                "sha256": bars_sha,
                "bars": len(bars),
                "start": bars[0]["time"],
                "end": bars[-1]["time"],
                # A reproduction read this version's retained bytes, not the current file.
                **({"pinned": True} if pin is not None else {}),
                # A data-lab run names the store, universe, instant, view and member.
                **(
                    {"store": described["store"], "synthetic": described["synthetic"]}
                    if "store" in described
                    else {}
                ),
            },
            "strategy": strategy,
            "config_sha256": provenance.digest(configuration),
            "seeds": results["seeds"] if study is None else {"study": results["seed"]},
            "configurations": summary_count(results),
            "prior_trials": prior,
            "result_sha256": provenance.digest(results),
            # A study's settings digest, its optimizer and the code it ran (M7).
            **({"study": study} if study is not None else {}),
        }
        reproduction = None
        if kind in COPIES and rerun_of:
            with Session(engine) as db:
                original = db.get(ResearchRun, rerun_of)
                if original is not None and original.results is not None:
                    reproduction = provenance.compare(
                        {"provenance": original.provenance, "results": original.results},
                        {"provenance": prov, "results": results},
                    )
        if study is not None:
            summary = studies.summary(results)
        else:
            headline = results["headline"]["metrics"]
            summary = {
                "risk": results["redteam"]["risk"]["level"],
                "valid": results["valid"],
                "configurations": len(results["configurations"]),
                "metrics": {key: headline.get(key) for key in SUMMARY_METRICS},
            }
        risk = summary["risk"]
        duration = round((time.perf_counter() - started) * 1000)
        _finish(
            run_id,
            held,
            usage=_usage(held),
            artifact=artifacts.results_artifact(
                run_id=run_id,
                owner=owner,
                experiment_id=experiment_id,
                number=number,
                kind=kind,
                rerun_of=rerun_of,
                results=results,
                prov=prov,
            ),
            status="completed",
            stage="completed",
            results=results,
            provenance=prov,
            environment_id=ids.environment_id(prov),
            reproduction=reproduction,
            summary=summary,
            finished_at=_now(),
            duration_ms=duration,
            error=None,
        )
        record.update(
            status="completed",
            risk=risk,
            configurations=summary["configurations"],
            engine_version=provenance.ENGINE["version"],
            result_sha256=prov["result_sha256"],
            verdict=(reproduction or {}).get("verdict"),
        )
    except job_control.Stopped as stopped:
        _stopped(run_id, held, stopped.reason, started)
        record.update(status=stopped.reason)
    except (
        pipeline.StrategyFailure,
        ValueError,
        ArithmeticError,
        artifacts.ContentNotRetained,
    ) as error:
        message = str(error)[:1000] or type(error).__name__
        _finish(
            run_id,
            held,
            job_state="failed",
            job_error=message,
            usage=_usage(held),
            status="failed",
            stage="failed",
            error=message,
            finished_at=_now(),
            duration_ms=round((time.perf_counter() - started) * 1000),
        )
        record.update(status="failed", error=message)
    except Exception:
        log.exception("research run %s failed", run_id)
        unexpected = "The research run failed unexpectedly. Try again; report it if it persists."
        _finish(
            run_id,
            held,
            job_state="failed",
            job_error=unexpected,
            usage=_usage(held),
            status="failed",
            stage="failed",
            error=unexpected,
            finished_at=_now(),
            duration_ms=round((time.perf_counter() - started) * 1000),
        )
        record.update(status="error")
    finally:
        record.update(duration_ms=round((time.perf_counter() - started) * 1000), workers=WORKERS)
        log.info(json.dumps(record, default=str))


# ---------------------------------------------------------------- embedded worker


def start_workers() -> None:
    """At API start-up: host the embedded worker, unless an external one runs the jobs."""
    if jobs.mode() == "embedded":
        from quanta.execution import worker

        worker.embedded()


def _dispatch(job_id: str) -> None:
    """Embedded mode: have this process's worker claim and run `job_id` on JOBS.

    Submitting is not claiming: until a JOBS thread claims it, the job stays queued and
    any worker may take it. A job already submitted here is not submitted twice."""
    with _dispatch_lock:
        if job_id in _dispatched:
            return
        _dispatched.add(job_id)
    try:
        JOBS.submit(_work, job_id)
    except BaseException:
        with _dispatch_lock:
            _dispatched.discard(job_id)
        raise


def _work(job_id: str) -> None:
    from quanta.execution import worker

    try:
        worker.embedded().run_job(job_id)
    except Exception:
        log.exception("research job %s failed", job_id)
    finally:
        with _dispatch_lock:
            _dispatched.discard(job_id)


def idle(timeout: float = 60.0) -> bool:
    """Wait until no job this process submitted is pending or running (used by tests)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        with _dispatch_lock:
            if not _dispatched:
                return True
        time.sleep(0.05)
    return False


# ---------------------------------------------------------------- reports


def report_file(db: Session, owner: str, experiment_id: str, fmt: str) -> tuple[str, str, str]:
    detail = get_experiment(db, owner, experiment_id)
    if detail["current"] is None:
        raise HTTPException(409, "Run the experiment before exporting its research note.")
    stem = f"quanta-experiment-{detail['number']}"
    current = detail["current"]
    if fmt == "html":
        exported = report.page(detail, current), "text/html; charset=utf-8", f"{stem}.html"
    else:
        exported = report.markdown(detail, current), "text/markdown; charset=utf-8", f"{stem}.md"
    content, media_type, filename = exported
    artifacts.record_note(
        db,
        owner=owner,
        experiment_id=experiment_id,
        run=current,
        content=content,
        media_type=media_type,
        filename=filename,
        fmt=fmt,
    )
    return exported
