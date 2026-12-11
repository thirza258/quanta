"""Content-addressed dataset bytes and the artifact registry.

Two stores live here:

- **Dataset bytes.** A historical dataset version keeps the exact bytes it was
  registered with, at `STORAGE/datasets/<sha256[:2]>/<sha256>`. The path derives from
  the version's existing SHA-256, so the database records nothing new. Bytes are kept
  only after they hash to that SHA-256, and are checked again on every read. Keeping
  them is best-effort: a storage error is logged, never turned into a failed run, and
  the version then reports "content not retained".
- **Artifacts.** One `Artifact` row per output: a completed run's results document,
  each distinct research note exported from an experiment, each model version's
  validation report (M8) and each stored risk report, with its checksum, size, media
  type, where its bytes are kept, what produced it, and a lineage summary.

A run's lineage (`linked_to_run`) is what it produced plus the artifacts whose
provenance names it: notes exported from it, validation reports of model versions
trained by it, and risk reports linked to it.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import tempfile
import uuid
from pathlib import Path

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from quanta.core.config import STORAGE
from quanta.db.models import Artifact
from quanta.domain.research import provenance

log = logging.getLogger("quanta.research")

DATASETS = STORAGE / "datasets"
SHA256 = re.compile(r"[0-9a-f]{64}")
RUN_RESULTS, RESEARCH_NOTE = "run_results", "research_note"
RUN, EXPERIMENT = "research_run", "research_experiment"
# A model version's validation report (M8), kept inline on the version.
VALIDATION_REPORT, MODEL_VERSION = "validation_report", "model_version"
# A stored risk report, kept inline on its `riskreport` row; kind and producer kind.
RISK_REPORT = "risk_report"
# A market simulation linked to a run as its execution (labs M18A): a receipt whose
# producer is the simulation and whose provenance names the run and freezes the
# realized slippage and fill ratio measured when it was linked.
SIMULATED_EXECUTION = "simulated_execution"
# Kinds whose provenance may name a run (`run_id`) that did not produce them.
RUN_LINKED_KINDS = (RESEARCH_NOTE, VALIDATION_REPORT, RISK_REPORT, SIMULATED_EXECUTION)


class ContentNotRetained(LookupError):
    """The version was registered without its bytes, before they were kept."""


class ContentMismatch(ValueError):
    """The bytes found no longer hash to the version's SHA-256."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- dataset bytes


def dataset_path(sha256: str) -> Path:
    """Where a version's bytes are kept. Only a full lowercase SHA-256 names a path."""
    if not SHA256.fullmatch(sha256):
        raise ValueError("A dataset store key is a lowercase hexadecimal SHA-256.")
    return DATASETS / sha256[:2] / sha256


def _write_atomically(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=target.parent, prefix=".partial-")
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def retain_dataset(source: Path, sha256: str) -> bool:
    """Keep `source`'s bytes under `sha256` if they still hash to it; True when kept.

    The source may have changed since its SHA-256 was taken, so the bytes are hashed
    again here and kept only on a match. A kept copy that no longer verifies is
    replaced. Never raises for an I/O error: it logs and returns False.
    """
    target = dataset_path(sha256)
    try:
        if target.is_file() and _sha256(target.read_bytes()) == sha256:
            return True
        data = source.read_bytes()
        if _sha256(data) != sha256:
            log.warning(
                "dataset %s: %s changed since it was hashed; its bytes were not kept",
                sha256[:12],
                source.name,
            )
            return False
        _write_atomically(target, data)
        return True
    except OSError as error:
        log.warning("dataset %s: could not keep its bytes (%s)", sha256[:12], error)
        return False


def keep_dataset(data: bytes) -> str:
    """Keep bytes Quanta produced (a data-lab store or snapshot) and return their SHA-256.

    Same store and checks as `retain_dataset`, but the caller holds the bytes, so there
    is no source file to change under it. Unlike `retain_dataset`, an I/O error is
    raised: the dataset cannot be registered without its bytes."""
    sha256 = _sha256(data)
    target = dataset_path(sha256)
    if not (target.is_file() and _sha256(target.read_bytes()) == sha256):
        _write_atomically(target, data)
    return sha256


def read_dataset(sha256: str) -> bytes:
    """The kept bytes of a version, verified against its SHA-256."""
    try:
        data = dataset_path(sha256).read_bytes()
    except FileNotFoundError:
        raise ContentNotRetained(
            f"Dataset version {sha256[:12]}: content not retained. It was registered "
            "before Quanta kept dataset bytes, or they have been removed."
        ) from None
    if _sha256(data) != sha256:
        raise ContentMismatch(
            f"Dataset version {sha256[:12]}: the stored bytes do not match its SHA-256 "
            "and were refused."
        )
    return data


# ---------------------------------------------------------------- artifacts


def results_artifact(
    *,
    run_id: str,
    owner: str,
    experiment_id: str,
    number: int,
    kind: str,
    rerun_of: str | None,
    results: dict,
    prov: dict,
) -> Artifact:
    """The artifact for a completed run's results document.

    The document is stored inline on the run; its digest is the run's `result_sha256`,
    taken over the canonical JSON whose length is the size.
    """
    dataset = prov["dataset"]
    return Artifact(
        id=str(uuid.uuid4()),
        owner=owner,
        kind=RUN_RESULTS,
        sha256=prov["result_sha256"],
        size=len(provenance.canonical(results)),
        media_type="application/json",
        storage_ref=f"researchrun:{run_id}#results",
        producer_kind=RUN,
        producer_id=run_id,
        provenance={
            "experiment_id": experiment_id,
            "run_id": run_id,
            "run_number": number,
            "run_kind": kind,
            "rerun_of": rerun_of,
            "dataset": {
                "key": dataset["key"],
                "version": dataset["version"],
                "version_id": dataset.get("version_id"),
                "version_sha256": dataset["version_sha256"],
                "sha256": dataset["sha256"],
            },
            "strategy": prov["strategy"],
            "config_sha256": prov["config_sha256"],
            "engine_sha256": prov["engine"]["sha256"],
            "environment_sha256": prov["environment"]["sha256"],
            "git_commit": prov.get("git_commit"),
            "code_revision_source": prov.get("code_revision_source"),
        },
    )


def validation_report_artifact(
    *, version_id: str, owner: str, model_id: str, number: int, report: dict, lineage: dict
) -> Artifact:
    """The artifact for a model version's validation report (M8).

    The report is stored inline on the version and never changes; its digest is the
    version's `evaluation_sha256`, taken over the canonical JSON whose length is the size.
    """
    return Artifact(
        id=str(uuid.uuid4()),
        owner=owner,
        kind=VALIDATION_REPORT,
        sha256=provenance.digest(report),
        size=len(provenance.canonical(report)),
        media_type="application/json",
        storage_ref=f"modelversion:{version_id}#evaluation",
        producer_kind=MODEL_VERSION,
        producer_id=version_id,
        provenance={"model_id": model_id, "version": number, **lineage},
    )


def risk_report_artifact(*, report_id: str, owner: str, document: dict, lineage: dict) -> Artifact:
    """The artifact for a stored risk report.

    The report is stored inline on its row; `document` is what it computed
    (configuration, results and methodology), whose canonical JSON gives the digest and
    the size. `lineage` names its portfolio, scenario, seeds, methodology, code revision
    and any research run it is linked to (`run_id`)."""
    return Artifact(
        id=str(uuid.uuid4()),
        owner=owner,
        kind=RISK_REPORT,
        sha256=provenance.digest(document),
        size=len(provenance.canonical(document)),
        media_type="application/json",
        storage_ref=f"riskreport:{report_id}",
        producer_kind=RISK_REPORT,
        producer_id=report_id,
        provenance={"report_id": report_id, **lineage},
    )


def linked_to_run(db: Session, owner: str, run_id: str) -> list[Artifact]:
    """A run's lineage: the owner's artifacts it produced, then those whose provenance
    names it, oldest first.

    The run link is read from each candidate's provenance in Python, not with a JSON
    path in SQL, so it behaves the same on SQLite and Postgres; the candidates are the
    owner's artifacts of the few kinds that carry one."""
    produced = [a for a in produced_by(db, RUN, run_id) if a.owner == owner]
    candidates = db.exec(
        select(Artifact)
        .where(Artifact.owner == owner, Artifact.kind.in_(RUN_LINKED_KINDS))
        .order_by(Artifact.created_at)
    ).all()
    named = [a for a in candidates if (a.provenance or {}).get("run_id") == run_id]
    return produced + named


def produced_by(db: Session, producer_kind: str, producer_id: str) -> list[Artifact]:
    return list(
        db.exec(
            select(Artifact)
            .where(Artifact.producer_kind == producer_kind, Artifact.producer_id == producer_id)
            .order_by(Artifact.created_at)
        ).all()
    )


def produced_by_any(db: Session, producer_kind: str, producer_ids: list[str]) -> list[Artifact]:
    if not producer_ids:
        return []
    return list(
        db.exec(
            select(Artifact).where(
                Artifact.producer_kind == producer_kind, Artifact.producer_id.in_(producer_ids)
            )
        ).all()
    )


def record_note(
    db: Session,
    *,
    owner: str,
    experiment_id: str,
    run: dict,
    content: str,
    media_type: str,
    filename: str,
    fmt: str,
) -> Artifact:
    """Register an exported research note once per distinct content.

    The note is generated on request and its bytes are not kept: the artifact is a
    receipt that proves which note left the registry, and from which run.
    """
    data = content.encode()
    sha = _sha256(data)
    query = select(Artifact).where(
        Artifact.producer_kind == EXPERIMENT,
        Artifact.producer_id == experiment_id,
        Artifact.kind == RESEARCH_NOTE,
        Artifact.sha256 == sha,
    )
    found = db.exec(query).first()
    if found:
        return found
    row = Artifact(
        id=str(uuid.uuid4()),
        owner=owner,
        kind=RESEARCH_NOTE,
        sha256=sha,
        size=len(data),
        media_type=media_type,
        storage_ref=None,
        producer_kind=EXPERIMENT,
        producer_id=experiment_id,
        provenance={
            "experiment_id": experiment_id,
            "run_id": run["id"],
            "run_number": run["number"],
            "result_sha256": (run.get("provenance") or {}).get("result_sha256"),
            "format": fmt,
            "filename": filename,
        },
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        # The same note was registered by a concurrent download.
        db.rollback()
        return db.exec(query).one()
    db.refresh(row)
    return row


def delete_for_experiment(db: Session, owner: str, experiment_id: str, run_ids: list[str]):
    """Stage the deletion of an experiment's artifacts: its runs' and its notes', and the
    simulated executions linked to its runs (labs M18A).

    The caller commits, in the same transaction that deletes the experiment.
    """
    query = select(Artifact).where(
        Artifact.owner == owner,
        or_(
            and_(Artifact.producer_kind == RUN, Artifact.producer_id.in_(run_ids)),
            and_(Artifact.producer_kind == EXPERIMENT, Artifact.producer_id == experiment_id),
        ),
    )
    for row in db.exec(query).all():
        db.delete(row)
    links = select(Artifact).where(Artifact.owner == owner, Artifact.kind == SIMULATED_EXECUTION)
    for row in db.exec(links).all():
        if (row.provenance or {}).get("run_id") in run_ids:
            db.delete(row)
