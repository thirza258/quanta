"""Artifact Explorer and the current environment (labs M14b; PRD §6.3, §6.2D, §6.2F).

- **Artifacts.** The owner's output artifacts, listed newest first and filterable by kind,
  run and experiment, with a detail that adds the provenance and links to the producer,
  and a download of the bytes where they are kept. The run filter is the run's lineage
  (`artifacts.linked_to_run`): what the run produced, and the notes, validation reports
  and risk reports whose provenance names it. A download is digested again on every
  request and served only when it still matches the artifact's SHA-256. Every query is
  filtered by owner, and the producer's own owner is checked too, so another owner's
  artifact is a 404 wherever it is named.
- **Environment.** What this API process would record about its environment, in the
  shape of a run's provenance, so the Reproducibility Report can show drift.

Only output kinds are shown. An ingestion job keeps its state in the artifact table, but
it is a job record that the data lab shows; it is never listed or served here.
"""

from __future__ import annotations

import os
import re
from typing import Literal, get_args

from fastapi import HTTPException
from sqlmodel import Session, select

import quanta
from quanta.contracts import ids
from quanta.core.config import STORAGE
from quanta.db.models import (
    Artifact,
    Model,
    ModelVersion,
    ResearchExperiment,
    ResearchRun,
    RiskReport,
)
from quanta.domain.research import provenance
from quanta.services import artifacts, datasets, jobs

# The output kinds the explorer shows, with their labels, in display order.
KINDS: dict[str, str] = {
    artifacts.RUN_RESULTS: "Run results",
    artifacts.RESEARCH_NOTE: "Research note",
    artifacts.VALIDATION_REPORT: "Validation report",
    artifacts.RISK_REPORT: "Risk report",
    datasets.SIMULATION: "Market simulation",
    "model_deletion": "Model deletion record",
    # Labs M18A: a market simulation linked to a run as its execution, and the record of
    # a model version's approval with the thresholds the gate applied.
    artifacts.SIMULATED_EXECUTION: "Simulated execution",
    "model_approval": "Model approval record",
    # Labs item 11: a stream pipeline run, its document kept by content (services/streams.py).
    datasets.STREAM_RUN: "Stream pipeline run",
}
Kind = Literal[
    "run_results",
    "research_note",
    "validation_report",
    "risk_report",
    "market_simulation",
    "model_deletion",
    "simulated_execution",
    "model_approval",
    "stream_run",
]
assert set(get_args(Kind)) == set(KINDS), "Kind and KINDS name the same kinds"
LIST_LIMIT, LIST_MAX = 200, 500

# Where a kept artifact's bytes are. Anything else is a receipt: no bytes are kept.
RUN_REF = re.compile(r"researchrun:([0-9a-f-]{36})#results")
MODEL_REF = re.compile(r"modelversion:([0-9a-f-]{36})#evaluation")
RISK_REF = re.compile(r"riskreport:([0-9a-f-]{36})")
FILE_REF = re.compile(r"(simulations|streams)/([0-9a-f]{2})/([0-9a-f]{64})")

RECEIPT = (
    "This artifact's bytes are not kept: its SHA-256 is a receipt that proves what left "
    "the registry, not a copy of it."
)
GONE = "This artifact's bytes are no longer available: what produced them has been deleted."
MISMATCH = (
    "The stored bytes no longer match this artifact's SHA-256, so they were refused. "
    "Nothing was served."
)


def _not_found() -> HTTPException:
    return HTTPException(404, "Artifact not found.")


def _run_id(row: Artifact) -> str | None:
    """The run whose lineage holds this artifact, as `artifacts.linked_to_run` reads it."""
    if row.producer_kind == artifacts.RUN:
        return row.producer_id
    if row.kind not in artifacts.RUN_LINKED_KINDS:
        return None
    run_id = (row.provenance or {}).get("run_id")
    return run_id if isinstance(run_id, str) else None


def _experiment_id(row: Artifact) -> str | None:
    if row.producer_kind == artifacts.EXPERIMENT:
        return row.producer_id
    experiment_id = (row.provenance or {}).get("experiment_id")
    return experiment_id if isinstance(experiment_id, str) else None


def _downloadable(row: Artifact) -> bool:
    ref = row.storage_ref or ""
    return any(pattern.fullmatch(ref) for pattern in (RUN_REF, MODEL_REF, RISK_REF, FILE_REF))


def _summary(row: Artifact) -> dict:
    return {
        "id": row.id,
        "kind": row.kind,
        "label": KINDS.get(row.kind, row.kind),
        "sha256": row.sha256,
        "size": row.size,
        "media_type": row.media_type,
        "producer_kind": row.producer_kind,
        "producer_id": row.producer_id,
        "run_id": _run_id(row),
        "experiment_id": _experiment_id(row),
        "downloadable": _downloadable(row),
        "created_at": row.created_at,
    }


def _visible(db: Session, owner: str) -> list[Artifact]:
    query = select(Artifact).where(Artifact.owner == owner, Artifact.kind.in_(KINDS))
    return list(db.exec(query.order_by(Artifact.created_at.desc(), Artifact.id)).all())


def _run_facets(db: Session, owner: str, rows: list[Artifact]) -> list[dict]:
    """The owner's runs that have artifacts, newest experiment and run first."""
    run_ids = {run_id for row in rows if (run_id := _run_id(row))}
    if not run_ids:
        return []
    runs = db.exec(
        select(ResearchRun.id, ResearchRun.number, ResearchRun.experiment_id).where(
            ResearchRun.owner == owner, ResearchRun.id.in_(run_ids)
        )
    ).all()
    titles = {
        e.id: e
        for e in db.exec(
            select(ResearchExperiment).where(
                ResearchExperiment.owner == owner,
                ResearchExperiment.id.in_({run.experiment_id for run in runs}),
            )
        ).all()
    }
    facets = [
        {
            "run_id": run.id,
            "run_number": run.number,
            "experiment_id": run.experiment_id,
            "experiment_number": titles[run.experiment_id].number,
            "experiment_title": titles[run.experiment_id].title,
        }
        for run in runs
        if run.experiment_id in titles
    ]
    return sorted(facets, key=lambda f: (-f["experiment_number"], -f["run_number"]))


def run_artifacts(db: Session, owner: str, run_id: str) -> list[dict]:
    """A run's output artifacts as the explorer lists them (labs M18A): what it produced,
    then what names it, oldest first."""
    return [
        _summary(row) for row in artifacts.linked_to_run(db, owner, run_id) if row.kind in KINDS
    ]


def list_artifacts(
    db: Session,
    owner: str,
    *,
    kind: str | None = None,
    run_id: str | None = None,
    experiment_id: str | None = None,
    limit: int = LIST_LIMIT,
) -> dict:
    """The owner's artifacts, newest first, with the kinds and runs to filter by.

    The run filter is the run's lineage (`artifacts.linked_to_run`). Run and experiment
    filters read the provenance, so they apply here rather than in SQL: JSON paths differ
    between SQLite and Postgres."""
    everything = _visible(db, owner)
    counts: dict[str, int] = {}
    for row in everything:
        counts[row.kind] = counts.get(row.kind, 0) + 1
    rows = [row for row in everything if not kind or row.kind == kind]
    if run_id:
        lineage = {row.id for row in artifacts.linked_to_run(db, owner, run_id)}
        rows = [row for row in rows if row.id in lineage]
    if experiment_id:
        rows = [row for row in rows if _experiment_id(row) == experiment_id]
    return {
        "artifacts": [_summary(row) for row in rows[:limit]],
        "total": len(rows),
        "limit": limit,
        "kinds": [
            {"kind": key, "label": label, "count": counts[key]}
            for key, label in KINDS.items()
            if counts.get(key)
        ],
        "runs": _run_facets(db, owner, everything),
    }


def _owned(db: Session, owner: str, artifact_id: str) -> Artifact:
    row = db.get(Artifact, artifact_id)
    if row is None or row.owner != owner or row.kind not in KINDS:
        raise _not_found()
    return row


def _links(db: Session, owner: str, row: Artifact) -> dict:
    links: dict = {"experiment": None, "run": None, "model": None, "risk_report": None}
    experiment_id, run_id = _experiment_id(row), _run_id(row)
    if experiment_id:
        exp = db.get(ResearchExperiment, experiment_id)
        if exp is not None and exp.owner == owner:
            links["experiment"] = {"id": exp.id, "number": exp.number, "title": exp.title}
    if run_id:
        run = db.get(ResearchRun, run_id)
        if run is not None and run.owner == owner:
            links["run"] = {"id": run.id, "number": run.number, "kind": run.kind}
    if row.producer_kind == artifacts.MODEL_VERSION:
        version = db.get(ModelVersion, row.producer_id)
        if version is not None and version.owner == owner:
            links["model"] = {"id": version.model_id, "version": version.version}
    elif row.producer_kind == artifacts.RISK_REPORT:
        report = db.get(RiskReport, row.producer_id)
        if report is not None and report.owner == owner:
            links["risk_report"] = {
                "id": report.id,
                "portfolio_id": report.portfolio_id,
                "created_at": report.created_at,
            }
    elif row.kind == "model_deletion":
        model = db.get(Model, row.producer_id)
        if model is not None and model.owner == owner:
            links["model"] = {"id": model.id, "version": None}
    return links


def get_artifact(db: Session, owner: str, artifact_id: str) -> dict:
    row = _owned(db, owner, artifact_id)
    return {
        **_summary(row),
        "storage_ref": row.storage_ref,
        "provenance": row.provenance or {},
        "links": _links(db, owner, row),
    }


def _bytes(db: Session, owner: str, row: Artifact) -> bytes:
    """The artifact's bytes, from wherever its reference says they are kept."""
    ref = row.storage_ref or ""
    if match := RUN_REF.fullmatch(ref):
        run = db.get(ResearchRun, match.group(1))
        if run is not None and run.owner != owner:
            raise _not_found()
        if run is None or run.results is None:
            raise HTTPException(409, GONE)
        return provenance.canonical(run.results)
    if match := MODEL_REF.fullmatch(ref):
        version = db.get(ModelVersion, match.group(1))
        if version is not None and version.owner != owner:
            raise _not_found()
        if version is None:
            raise HTTPException(409, GONE)
        return provenance.canonical(version.evaluation)
    if match := RISK_REF.fullmatch(ref):
        report = db.get(RiskReport, match.group(1))
        if report is not None and report.owner != owner:
            raise _not_found()
        if report is None:
            raise HTTPException(409, GONE)
        # The document the risk lab digested when it registered the report.
        return provenance.canonical(
            {"config": report.config, "results": report.results, "methodology": report.methodology}
        )
    if match := FILE_REF.fullmatch(ref):
        folder, prefix, sha256 = match.groups()
        if sha256 != row.sha256:
            raise HTTPException(409, MISMATCH)
        try:
            return (STORAGE / folder / prefix / sha256).read_bytes()
        except OSError:
            raise HTTPException(409, GONE) from None
    raise HTTPException(409, RECEIPT)


def download(db: Session, owner: str, artifact_id: str) -> tuple[bytes, str, str, str]:
    """(bytes, media type, filename, sha256), served only when the bytes still verify."""
    row = _owned(db, owner, artifact_id)
    data = _bytes(db, owner, row)
    if provenance.digest(data) != row.sha256:
        raise HTTPException(409, MISMATCH)
    extension = "json" if row.media_type == "application/json" else "bin"
    return data, row.media_type, f"quanta-{row.kind}-{row.sha256[:12]}.{extension}", row.sha256


def environment(db: Session | None = None, owner: str | None = None, run_id: str | None = None):
    """What this process would record about its environment, as a run's provenance has it.

    In external mode the workers execute runs, so their environment may differ; Compose
    builds both from one image.

    The installed packages are summarised by count and digest only: the full
    `name==version` list stays in owner-scoped run provenance. With `run_id` (one of the
    owner's runs; another owner's is a 404), `package_changes` lists the packages that
    differ from what that run recorded, or is null when it recorded none."""
    installed = provenance.packages()
    changes = None
    if run_id is not None and db is not None and owner is not None:
        run = db.get(ResearchRun, run_id)
        if run is None or run.owner != owner:
            raise HTTPException(404, "Run not found.")
        recorded = (run.provenance or {}).get("packages") or {}
        changes = provenance.package_changes(recorded.get("items"), installed["items"])
    commit, source = provenance.code_revision()
    snapshot = {
        "quanta_version": quanta.__version__,
        "engine": provenance.ENGINE,
        "environment": {**provenance.lineage_environment(), **provenance.ENVIRONMENT},
        "runtime": os.getenv("QUANTA_SANDBOX", "guided"),
        "git_commit": commit,
        "code_revision_source": source,
        "worker": jobs.MODE if jobs.MODE in jobs.MODES else "embedded",
        "hardware": provenance.hardware(),
        "packages": {"count": installed["count"], "sha256": installed["sha256"]},
    }
    # The id a run made here would record (contracts/ids.py): `worker`, `hardware` and
    # `packages` are not part of it.
    return {
        **snapshot,
        "environment_id": ids.environment_id(snapshot),
        "package_changes": changes,
    }
