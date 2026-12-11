"""The Research Workbench hub (labs M15B): owner-scoped, read-only lists across experiments.

The experiment page shows one experiment's studies and validation. The hub shows every
experiment's at once, so these lists exist to spare the web app one request per
experiment. Each is paginated (`offset`, `limit`) and reports its `total`.

- `overview`: counts, and the newest runs of any kind.
- `list_studies`: hyperparameter studies, with the frozen settings (a gp study's
  acquisition included), the best trial and the study-wide deflated Sharpe ratio and PBO.
- `list_walk_forward`: completed runs whose specification asked for a single or nested
  walk-forward, with each one's out-of-sample aggregate (or the reason it was skipped).
- `list_runs`: runs of any kind, optionally by status, to pick for a comparison.

A row is lean: no specification, provenance or results. Results are read only for the
rows of the page being returned. Rows are shown only when their experiment belongs to
the same owner as the run. Like `GET /experiments`, a list reports a run whose worker
vanished as interrupted (`experiments._settle`).
"""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import defer
from sqlmodel import Session, select

from quanta.db.models import Artifact, Model, ResearchExperiment, ResearchRun
from quanta.domain.research.hpo.study import GP_SETTINGS
from quanta.services import experiments, reproducibility
from quanta.services.studies import STUDY

PAGE_LIMIT, PAGE_MAX = 20, 100
RECENT = 8
OOS_METRICS = ("sharpe", "total_return", "cagr", "max_drawdown")


# ---------------------------------------------------------------- helpers


def _owned_runs(owner: str):
    """Runs of the owner whose experiment is also the owner's."""
    mine = select(ResearchExperiment.id).where(ResearchExperiment.owner == owner)
    return select(ResearchRun).where(
        ResearchRun.owner == owner, ResearchRun.experiment_id.in_(mine)
    )


def _newest(query):
    return query.options(defer(ResearchRun.results)).order_by(
        ResearchRun.created_at.desc(), ResearchRun.id.desc()
    )


def _count(db: Session, query) -> int:
    return db.exec(select(func.count()).select_from(query.subquery())).one()


def _experiments(db: Session, owner: str, runs: list[ResearchRun]) -> dict[str, dict]:
    ids = {run.experiment_id for run in runs}
    if not ids:
        return {}
    rows = db.exec(
        select(ResearchExperiment.id, ResearchExperiment.number, ResearchExperiment.title).where(
            ResearchExperiment.owner == owner, ResearchExperiment.id.in_(ids)
        )
    ).all()
    return {row[0]: {"id": row[0], "number": row[1], "title": row[2]} for row in rows}


def _results(db: Session, runs: list[ResearchRun]) -> dict[str, dict]:
    """The stored results of these runs only, in one query."""
    ids = [run.id for run in runs]
    if not ids:
        return {}
    rows = db.exec(select(ResearchRun.id, ResearchRun.results).where(ResearchRun.id.in_(ids))).all()
    return {row[0]: row[1] or {} for row in rows}


def _dataset(run: ResearchRun) -> dict:
    """What the run read, and whether it was generated (simulated) data.

    A completed run's provenance says what it actually read, which a data-lab run can
    differ on; before that, the specification says what it will read."""
    spec = (run.spec or {}).get("experiment") or {}
    source = (run.provenance or {}).get("dataset") or {}
    kind = source.get("kind") or (spec.get("dataset") or {}).get("kind")
    try:
        label = source.get("label") or experiments._dataset_label(spec)
    except KeyError, TypeError:
        label = None
    return {
        "kind": kind,
        "label": label,
        "synthetic": kind == "synthetic" or source.get("synthetic") is True,
        # The dataset version it read (labs M18A), once it has run: runs on different
        # versions can then be told apart when picking a comparison.
        "key": source.get("key"),
        "version": source.get("version"),
    }


def _row(run: ResearchRun, experiment: dict) -> dict:
    strategy = (run.spec or {}).get("strategy") or {}
    summary = run.summary or {}
    return {
        "id": run.id,
        "number": run.number,
        "kind": run.kind,
        "status": run.status,
        "stage": run.stage,
        "progress": {
            "done": (run.progress or {}).get("done", 0),
            "total": (run.progress or {}).get("total"),
        },
        "error": run.error,
        "experiment": experiment,
        "strategy": {"name": strategy.get("name"), "version": strategy.get("version")},
        "dataset": _dataset(run),
        "risk": summary.get("risk"),
        "metrics": summary.get("metrics"),
        "created_at": run.created_at,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "duration_ms": run.duration_ms,
    }


def _page(db: Session, owner: str, runs: list[ResearchRun]) -> tuple[list, dict]:
    """Settle the page's stale runs and name their experiments; drop orphans."""
    experiments._settle(db, runs)
    named = _experiments(db, owner, runs)
    return [run for run in runs if run.experiment_id in named], named


def _validation(run: ResearchRun) -> dict:
    return ((run.spec or {}).get("experiment") or {}).get("validation") or {}


def _asks_single(run: ResearchRun) -> bool:
    return bool(_validation(run).get("walk_forward"))


def _asks_nested(run: ResearchRun) -> bool:
    return _validation(run).get("nested") is not None


# ---------------------------------------------------------------- overview


def overview(db: Session, owner: str) -> dict:
    runs = list(db.exec(_newest(_owned_runs(owner))).all())
    experiments._settle(db, runs)
    tested = [r for r in runs if r.kind != STUDY]
    walked = [r for r in tested if r.status == "completed" and (_asks_single(r) or _asks_nested(r))]
    recent = runs[:RECENT]
    named = _experiments(db, owner, recent)
    return {
        "counts": {
            "experiments": _count(
                db, select(ResearchExperiment.id).where(ResearchExperiment.owner == owner)
            ),
            "runs": len(tested),
            "studies": sum(1 for r in runs if r.kind == STUDY),
            "walk_forward": len(walked),
            "nested": sum(1 for r in walked if _asks_nested(r)),
            "active": sum(1 for r in runs if r.status in experiments.ACTIVE),
            "models": _count(db, select(Model.id).where(Model.owner == owner)),
            "artifacts": _count(
                db,
                select(Artifact.id).where(
                    Artifact.owner == owner, Artifact.kind.in_(reproducibility.KINDS)
                ),
            ),
        },
        "recent": [_row(r, named[r.experiment_id]) for r in recent if r.experiment_id in named],
    }


# ---------------------------------------------------------------- studies


def _number(value):
    return value if isinstance(value, int | float) and not isinstance(value, bool) else None


def _study(run: ResearchRun, results: dict | None) -> dict:
    """The study's frozen settings and, once it completed, its best trial and diagnostics."""
    settings = (run.spec or {}).get("study") or {}
    summary = (run.summary or {}).get("study") or {}
    results = results or {}
    best = results.get("best") or None
    diagnostics = results.get("diagnostics") or {}
    deflated = diagnostics.get("deflated_sharpe") or {}
    pbo = diagnostics.get("pbo") or {}
    objectives = settings.get("objectives") or None
    return {
        "algorithm": settings.get("algorithm") or summary.get("algorithm"),
        "objective": settings.get("objective") or summary.get("objective"),
        "objectives": objectives,
        "direction": summary.get("direction") or (results.get("objective") or {}).get("direction"),
        "seed": settings.get("seed"),
        "max_trials": settings.get("max_trials"),
        # A gp study's acquisition, its xi or kappa, and its random startup trials
        # (labs M15A), as frozen; null for every other algorithm.
        **{key: settings.get(key) for key in GP_SETTINGS},
        "trials": summary.get("trials") or results.get("trials"),
        "best": None
        if best is None
        else {
            "number": best.get("number"),
            "value": best.get("value"),
            "params": best.get("params"),
            # The selection window is in sample to the study; the test window is not.
            "selection_sharpe": (best.get("selection") or {}).get("sharpe"),
            "out_of_sample_sharpe": (best.get("out_of_sample") or {}).get("sharpe"),
            "out_of_sample_return": (best.get("out_of_sample") or {}).get("total_return"),
            "decay": best.get("decay"),
        },
        "pareto_size": summary.get("pareto_size")
        or (results.get("pareto_front") or {}).get("size"),
        "deflated_sharpe": _number(deflated.get("dsr")),
        "pbo": _number(pbo.get("pbo")),
        # Why a diagnostic is missing, when the study recorded one.
        "diagnostics": {
            "deflated_sharpe": deflated.get("reason"),
            "pbo": pbo.get("reason"),
        }
        if diagnostics
        else None,
    }


def list_studies(db: Session, owner: str, offset: int = 0, limit: int = PAGE_LIMIT) -> dict:
    query = _owned_runs(owner).where(ResearchRun.kind == STUDY)
    total = _count(db, query)
    runs = list(db.exec(_newest(query).offset(offset).limit(limit)).all())
    runs, named = _page(db, owner, runs)
    stored = _results(db, [r for r in runs if r.status == "completed"])
    return {
        "studies": [
            {**_row(r, named[r.experiment_id]), "study": _study(r, stored.get(r.id))} for r in runs
        ],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


# ---------------------------------------------------------------- walk-forward


def _walk(block: dict | None, nested: bool) -> dict | None:
    """A walk-forward block reduced to its out-of-sample summary, or why it was skipped."""
    if not block:
        return None
    if block.get("status") != "completed":
        return {"status": block.get("status"), "reason": block.get("reason")}
    aggregate = block.get("aggregate") or {}
    oos = aggregate.get("out_of_sample") or {}
    view = {
        "status": "completed",
        "reason": None,
        "mode": block.get("mode"),
        "folds": len(block.get("folds") or []),
        "train_bars": block.get("train_bars"),
        "test_bars": block.get("test_bars"),
        "out_of_sample": {key: oos.get(key) for key in OOS_METRICS},
        "base_out_of_sample_sharpe": (aggregate.get("base_out_of_sample") or {}).get("sharpe"),
        "mean_in_sample_sharpe": aggregate.get("mean_in_sample_sharpe"),
        "decay": aggregate.get("decay"),
        "positive_folds": aggregate.get("positive_folds"),
        "distinct_choices": aggregate.get("distinct_choices"),
        "span": block.get("out_of_sample"),
    }
    if nested:
        view.update(
            mean_inner_validation_sharpe=aggregate.get("mean_inner_validation_sharpe"),
            inner_validation_decay=aggregate.get("inner_validation_decay"),
            modal_share=(block.get("stability") or {}).get("modal_share"),
        )
    return view


def list_walk_forward(
    db: Session, owner: str, mode: str | None = None, offset: int = 0, limit: int = PAGE_LIMIT
) -> dict:
    """Completed runs (not studies) whose specification asked for a walk-forward.

    The request is read from the frozen specification, which is JSON: its paths differ
    between SQLite and Postgres, so the filter applies here rather than in SQL."""
    done = _owned_runs(owner).where(ResearchRun.kind != STUDY, ResearchRun.status == "completed")
    runs = list(db.exec(_newest(done)).all())
    # The experiment's current run: its latest completed run of kind `run`.
    current: dict[str, ResearchRun] = {}
    for run in runs:
        best = current.get(run.experiment_id)
        if run.kind == "run" and (best is None or run.number > best.number):
            current[run.experiment_id] = run
    wanted = {
        None: lambda r: _asks_single(r) or _asks_nested(r),
        "single": _asks_single,
        "nested": _asks_nested,
    }[mode]
    listed = [run for run in runs if wanted(run)]
    page, named = _page(db, owner, listed[offset : offset + limit])
    stored = _results(db, page)
    rows = []
    for run in page:
        validation = (stored.get(run.id) or {}).get("validation") or {}
        rows.append(
            {
                **_row(run, named[run.experiment_id]),
                "current": current.get(run.experiment_id) is run,
                "walk_forward": _walk(validation.get("walk_forward"), nested=False)
                if _asks_single(run)
                else None,
                "nested": _walk(validation.get("nested"), nested=True)
                if _asks_nested(run)
                else None,
            }
        )
    return {"runs": rows, "total": len(listed), "offset": offset, "limit": limit}


# ---------------------------------------------------------------- runs


def list_runs(
    db: Session, owner: str, status: str | None = None, offset: int = 0, limit: int = PAGE_LIMIT
) -> dict:
    query = _owned_runs(owner)
    if status:
        query = query.where(ResearchRun.status == status)
    total = _count(db, query)
    runs = list(db.exec(_newest(query).offset(offset).limit(limit)).all())
    runs, named = _page(db, owner, runs)
    return {
        "runs": [_row(r, named[r.experiment_id]) for r in runs],
        "total": total,
        "offset": offset,
        "limit": limit,
    }
