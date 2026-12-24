"""The data lab's store: owned datasets, their versions and lineage, and point-in-time reads.

Storage (docs/DATA_LAB.md):

- **Rows (revision 0004).** A `Dataset` with its owner, `DatasetVersionLink` rows tying
  it to `DatasetVersion` (whose columns do not change), the security master, ticker
  history, raw corporate actions, point-in-time observations, universe membership
  events and stored quality results. They are written once, when a store is
  registered, and never updated.
- **Raw bars.** One Parquet file per store version, written through DuckDB and kept in
  the content-addressed dataset store (`STORAGE/datasets/<sha256[:2]>/<sha256>`, M1),
  verified on every read. Never under DATA_DIR, so the historical provider never lists
  it as an import.
- **Adjusted views** are computed on read (`domain/data/corporate_actions.py`); nothing
  adjusted is stored, except in a universe snapshot, which is a new dataset whose
  lineage names the store version and the actions it applied.

Every read checks `Dataset.owner`: another owner's dataset is a 404. Synthetic datasets
carry `synthetic: true` and a label saying they are not historical, in every response.

M5 adds (docs/DATA_LAB.md):

- **Ingested versions.** An upload or REST ingestion (services/ingestion.py) becomes a
  new version of a user-supplied store: its bars in a new content-addressed Parquet
  file, its securities and ticker intervals added to the store's rows (a union over
  versions; rows are still never rewritten). Every version stays readable.
- **Quotas, deletion and collection.** Retained bytes are capped per owner. A dataset or
  a version that no run, portfolio or derived dataset references can be deleted; its
  blobs are then deleted unless another version (of any owner) names the same hash.
- **The simulator's bars** (gap analysis risk 5): kept in the same content-addressed
  store as a `trading_bars` dataset version; runs stored with `TradingDataset` rows
  stay readable.

Build-queue items 2 and 8 (docs/DATA_LAB.md) add:

- **A default universe for ingested stores.** `ALL` holds every security of the
  latest version from its first to its last observation, and out from a delisting,
  merger or acquisition the store records. It is derived on read from the bars and
  actions, never stored, so every ingested version (old ones included) has it.
- **Action and statement files.** An ingested corporate-action or financial-statement
  file adds rows to a user-supplied store as a new version that reuses the latest
  bars. Each row records the version that added it (`version`); reads of an earlier
  version ignore later rows.
- **Sectors**, point in time, and the corporate-events fixture.

Build-queue item 4 (PRD §8.2H) adds:

- **Audited restore.** Restoring version k of a store registers a new version whose
  content is version k's (the same bars blob; no row changes), marked `restored_from`
  k, with a `datasetrestore` audit row: who, when, from which version, why. Versions
  are never rewritten. Restoring the latest version, or content the latest already
  holds, is a 409, as is a version some later version added actions or statements to.
  A restored version's `sha256` is unique to it; `content_sha256` is its content's.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import duckdb
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import String, cast, func, or_
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from quanta.db.models import (
    Artifact,
    CorporateAction,
    DataQualityResult,
    Dataset,
    DatasetRestore,
    DatasetVersion,
    DatasetVersionLink,
    PitObservation,
    Portfolio,
    ResearchRun,
    SectorClassification,
    Security,
    SymbolHistory,
    TradingDataset,
    UniverseMembership,
)
from quanta.domain.data import (
    corporate_actions,
    drift,
    fixtures,
    ingest,
    ingest_events,
    ingest_reference,
    pit,
    quality,
    reconcile,
    sectors,
    timeline,
)
from quanta.domain.data import universe as identity
from quanta.domain.research import provenance
from quanta.services import artifacts, blob_store

log = logging.getLogger("quanta.data")

SCHEMA_VERSION = 1
STORE, SNAPSHOT = "security_store", "universe_snapshot"
# Per owner and kind. Snapshots have their own budget because a run on a new instant or
# view makes one: research runs must never use up the room fixtures need. An owner at a
# limit deletes a dataset to make room (M5).
MAX_DATASETS = 50
MAX_SNAPSHOTS = 200
LIMITS = {STORE: MAX_DATASETS, SNAPSHOT: MAX_SNAPSHOTS}
RESTORE_REASON_MAX = 500
View = Literal["raw", "split_adjusted", "dividend_adjusted", "total_return"]
BAR_TYPES = {
    "security_id": "VARCHAR",
    "time": "DATE",
    "open": "DOUBLE",
    "high": "DOUBLE",
    "low": "DOUBLE",
    "close": "DOUBLE",
    "volume": "BIGINT",
}
# A snapshot's adjusted volumes are fractional (a volume times a split ratio).
SNAPSHOT_TYPES = {"security_id": "VARCHAR", "ticker": "VARCHAR", **BAR_TYPES, "volume": "DOUBLE"}
# Uploaded volumes may be fractional (crypto, FX), and are kept as given.
INGESTED_TYPES = {**BAR_TYPES, "volume": "DOUBLE"}
# A bar's own ingestion time (PRD 8.2A) is kept beside the bars, in a receipts file of
# its own: ingestion time describes when Quanta received a bar, not the market, so it
# stays out of the bars file and of every content digest. A version without receipts (a
# fixture, or one ingested before receipts) counts as received when it was created.
RECEIPT_TYPES = {"security_id": "VARCHAR", "time": "DATE", "ingested_at": "VARCHAR"}
TRADING = "trading_bars"
USER_SUPPLIED = "user_supplied"
# Retained dataset bytes per owner (M5). Read at call time, so a deployment can change
# them without a release; guests get a small allowance.
QUOTA_ENV, GUEST_QUOTA_ENV = "QUANTA_DATA_QUOTA_BYTES", "QUANTA_DATA_GUEST_QUOTA_BYTES"
DEFAULT_QUOTA, DEFAULT_GUEST_QUOTA = 1024**3, 64 * 1024**2
INGESTION_JOB = "ingestion_job"
# A stored market simulation (services/market_sim.py): its result file counts toward the
# same byte quota (labs M13).
SIMULATION = "market_simulation"
# A stored stream pipeline run (services/streams.py): its document counts the same way.
STREAM_RUN = "stream_run"
REFERENCE = (
    ("securities", Security),
    ("symbol_history", SymbolHistory),
    ("actions", CorporateAction),
    ("observations", PitObservation),
    ("membership", UniverseMembership),
    ("sectors", SectorClassification),
)
TABLES = ("securities", "symbol_history", "bars", "actions", "observations", "membership")
# Tables a store may lack: left out of its content digest when empty, so the digest of a
# store without them is what it always was.
OPTIONAL = ("sectors",)
# Rows that record the version that added them: an ingested file adds them later.
VERSIONED = (CorporateAction, PitObservation, SectorClassification)
# The universe every ingested store has (derived on read, never stored).
DEFAULT_UNIVERSE = "ALL"
DEFAULT_RULE = (
    "Every security of the store's latest version, from its first to its last observation. "
    "It joins at 00:00 UTC on its first session. It leaves from 00:00 UTC on the ex-date of "
    "a delisting, merger or acquisition the store records, as published; or, when its bars "
    "stop before the store's last session, from the first session it misses, known at that "
    "session's close (21:00 UTC). A security that trades to the store's last session stays."
)
FIXTURES = {
    fixtures.NAME: (fixtures.synthetic_equities, fixtures.LABEL, fixtures.SOURCE),
    fixtures.EVENTS_NAME: (
        fixtures.synthetic_corporate_events,
        fixtures.EVENTS_LABEL,
        fixtures.EVENTS_SOURCE,
    ),
}
SCHEME_LABELS = {fixtures.SECTOR_SCHEME: fixtures.SECTOR_LABEL}
LIST_LABEL = "Synthetic datasets are labelled one by one: not market data and not historical."


def _id():
    return Field(min_length=1, max_length=80)


class FixtureCreate(BaseModel):
    seed: int = Field(fixtures.SEED, ge=0, le=2**32 - 1)
    fixture: Literal["synthetic-equities", "synthetic-corporate-events"] = fixtures.NAME


class SnapshotCreate(BaseModel):
    as_of: str = Field(min_length=10, max_length=40)
    view: View = "total_return"


class StoreSource(BaseModel):
    """What a research run reads from the store: one member of an as-of universe."""

    dataset_id: str = _id()
    universe: str = _id()
    as_of: str = Field(min_length=10, max_length=40)
    view: View = "total_return"
    security_id: str = _id()


class RestoreRequest(BaseModel):
    """Optional body of a restore: why, for the audit trail."""

    model_config = ConfigDict(str_strip_whitespace=True)
    reason: str = Field("", max_length=RESTORE_REASON_MAX)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def content_sha256(version: DatasetVersion) -> str:
    """The digest of a version's content. A restored version's `sha256` is unique to it
    (the store keeps one row per digest); its content digest is its source's."""
    return (version.meta or {}).get("content_sha256") or version.sha256


def _instant(value: str | None) -> datetime:
    try:
        return timeline.instant(value)
    except TypeError, ValueError:
        raise HTTPException(
            422, "as_of must be a date (YYYY-MM-DD) or an ISO-8601 time with a time zone."
        ) from None


# ---------------------------------------------------------------- bytes


def _parquet(rows: list[dict], types: dict[str, str]) -> bytes:
    """Rows as Parquet bytes, in the order given, with exactly these column types.

    The rows go to DuckDB as newline-delimited JSON with a declared schema: missing
    values become NULL, floats round-trip exactly, and the same rows give the same bytes."""
    columns = ", ".join(f"'{name}': '{kind}'" for name, kind in types.items())
    with tempfile.TemporaryDirectory(prefix="quanta-store-") as folder, duckdb.connect() as db:
        source, target = Path(folder) / "rows.jsonl", Path(folder) / "rows.parquet"
        with source.open("w") as file:
            for row in rows:
                file.write(json.dumps({name: row.get(name) for name in types}) + "\n")
        definition = ", ".join(f"{name} {kind}" for name, kind in types.items())
        db.execute(f"CREATE TABLE rows ({definition})")
        if rows:
            db.execute(
                "INSERT INTO rows SELECT * FROM read_json(?, format = 'newline_delimited', "
                f"columns = {{{columns}}})",
                [str(source)],
            )
        db.execute("COPY rows TO ? (FORMAT PARQUET)", [str(target)])
        return target.read_bytes()


def _read(sha256: str, types: dict[str, str], security_id: str | None = None) -> list[dict]:
    """Rows of a kept Parquet file, verified first, in stored order."""
    artifacts.read_dataset(sha256)
    names = list(types)
    query = f"SELECT {', '.join(names)} FROM read_parquet(?, file_row_number = true)"
    params: list = [str(artifacts.dataset_path(sha256))]
    if security_id is not None:
        query += " WHERE security_id = ?"
        params.append(security_id)
    with duckdb.connect() as db:
        rows = db.execute(query + " ORDER BY file_row_number", params).fetchall()
    out = []
    for row in rows:
        record = dict(zip(names, row))
        record["time"] = record["time"].isoformat()
        out.append(record)
    return out


def snapshot_bars(data: bytes, security_id: str) -> list[dict]:
    """One member's bars from a snapshot's verified bytes, for a research run."""
    with tempfile.TemporaryDirectory(prefix="quanta-snapshot-") as folder:
        path = Path(folder) / "snapshot.parquet"
        path.write_bytes(data)
        with duckdb.connect() as db:
            rows = db.execute(
                "SELECT time, open, high, low, close, volume FROM read_parquet(?) "
                "WHERE security_id = ? ORDER BY time",
                [str(path), security_id],
            ).fetchall()
    if len(rows) < 2:
        raise ValueError(f"The snapshot holds fewer than two bars of {security_id}.")
    return [
        dict(zip(("time", "open", "high", "low", "close", "volume"), (r[0].isoformat(), *r[1:])))
        for r in rows
    ]


# ---------------------------------------------------------------- views


def origin(dataset: Dataset) -> str:
    """What the data is: `synthetic`, or `user_supplied` (uploaded or fetched by an owner).

    Nothing is `historical, verified`: Quanta cannot prove the provenance of data an
    owner supplies, so such data is never labelled verified history."""
    return "synthetic" if dataset.synthetic else USER_SUPPLIED


def _labelled(dataset: Dataset, body: dict) -> dict:
    return {
        **body,
        "synthetic": dataset.synthetic,
        "label": dataset.label,
        "origin": origin(dataset),
    }


def _version_ref(version: DatasetVersion) -> dict:
    return {
        "id": version.id,
        "key": version.key,
        "version": version.version,
        "sha256": version.sha256,
    }


def _quality_view(row: DataQualityResult, dataset: Dataset) -> dict:
    return _labelled(
        dataset,
        {
            "id": row.id,
            "dataset_id": row.dataset_id,
            "version_id": row.version_id,
            "trigger": row.trigger,
            "status": row.status,
            "config": row.config,
            "config_sha256": row.config_sha256,
            "rules": row.results.get("rules", []),
            "rows": row.results.get("rows", {}),
            "validation": row.results.get("validation"),
            "config_version": row.results.get("config_version"),
            "created_at": row.created_at,
        },
    )


def _versions(db: Session, dataset_id: str) -> list[tuple[DatasetVersionLink, DatasetVersion]]:
    links = db.exec(
        select(DatasetVersionLink)
        .where(DatasetVersionLink.dataset_id == dataset_id)
        .order_by(DatasetVersionLink.number)
    ).all()
    return [(link, db.get(DatasetVersion, link.version_id)) for link in links]


def _detail(db: Session, dataset: Dataset) -> dict:
    versions = _versions(db, dataset.id)
    # The store's own checks (registration, ingestion, request). A reconciliation compares
    # it with another source and is listed by GET /quality, not here, so a detail's
    # newest result (which the desktop shows as the store's status) stays its own.
    results = db.exec(
        select(DataQualityResult)
        .where(
            DataQualityResult.dataset_id == dataset.id,
            DataQualityResult.trigger != "reconciliation",
        )
        .order_by(DataQualityResult.created_at.desc())
        .limit(20)
    ).all()
    return _labelled(
        dataset,
        {
            "id": dataset.id,
            "name": dataset.name,
            "kind": dataset.kind,
            "source": dataset.source,
            "schema_version": dataset.schema_version,
            "lineage": dataset.lineage,
            "created_at": dataset.created_at,
            "universes": _universe_names(db, dataset, versions),
            "versions": [
                {
                    "number": link.number,
                    "version_id": version.id,
                    "key": version.key,
                    "version": version.version,
                    "sha256": version.sha256,
                    "kind": version.kind,
                    "meta": version.meta,
                    "lineage": link.lineage,
                    "created_at": link.created_at,
                    # Item 4: the version this one was restored from, or null, and the
                    # digest of its content (its own sha256 unless it is a restore).
                    "restored_from": (link.lineage or {}).get("restored_from"),
                    "content_sha256": content_sha256(version),
                }
                for link, version in versions
            ],
            "restores": [_restore_view(row) for row in _restores(db, dataset.id)],
            "quality": [
                {"id": r.id, "status": r.status, "trigger": r.trigger, "created_at": r.created_at}
                for r in results
            ],
        },
    )


def _summary(db: Session, dataset: Dataset) -> dict:
    versions = _versions(db, dataset.id)
    latest = versions[-1][1] if versions else None
    blobs = dict(blob for _, version in versions for blob in _blobs_of(version))
    return _labelled(
        dataset,
        {
            "id": dataset.id,
            "name": dataset.name,
            "kind": dataset.kind,
            "source": dataset.source,
            "created_at": dataset.created_at,
            "version": _version_ref(latest) if latest else None,
            "versions": len(versions),
            "number": versions[-1][0].number if versions else None,
            "size": sum(blobs.values()),
            "start": latest.meta.get("start") if latest else None,
            "end": latest.meta.get("end") if latest else None,
            "quality": (latest.quality or {}).get("status") if latest else None,
            "parents": sorted(
                {
                    p["dataset_id"]
                    for link, _ in versions
                    for p in (link.lineage or {}).get("parents") or []
                }
            ),
        },
    )


# ---------------------------------------------------------------- ownership


def _owned(db: Session, owner: str, dataset_id: str, kind: str | None = None) -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None or dataset.owner != owner:
        raise HTTPException(404, "Dataset not found.")
    if kind is not None and dataset.kind != kind:
        raise HTTPException(409, f"This needs a {kind.replace('_', ' ')}, not a {dataset.kind}.")
    return dataset


def _latest(db: Session, dataset: Dataset) -> DatasetVersion:
    versions = _versions(db, dataset.id)
    if not versions:
        raise HTTPException(409, "This dataset has no version.")
    return versions[-1][1]


def _version(db: Session, dataset: Dataset, number: int | None) -> DatasetVersion:
    """Version `number` of a dataset, or its latest when `number` is None."""
    if number is None:
        return _latest(db, dataset)
    link = db.get(DatasetVersionLink, (dataset.id, number))
    version = db.get(DatasetVersion, link.version_id) if link else None
    if version is None:
        raise HTTPException(404, f"Version {number} of this dataset not found.")
    return version


def _capacity(db: Session, owner: str, kind: str) -> None:
    count = db.exec(
        select(func.count())
        .select_from(Dataset)
        .where(Dataset.owner == owner, Dataset.kind == kind)
    ).one()
    if count >= LIMITS[kind]:
        noun = "data stores" if kind == STORE else "universe snapshots"
        raise HTTPException(409, f"An owner can keep {LIMITS[kind]} {noun}.")


def _named(db: Session, owner: str, name: str) -> Dataset | None:
    return db.exec(select(Dataset).where(Dataset.owner == owner, Dataset.name == name)).first()


def _rows(db: Session, model, dataset_id: str, number: int | None = None, **where) -> list[dict]:
    """A store's reference rows as dicts. `number` reads them as of that version: rows a
    later version added are left out (None: every row, which is the latest version's)."""
    query = select(model).where(model.dataset_id == dataset_id)
    for column, value in where.items():
        query = query.where(getattr(model, column) == value)
    if number is not None and model in VERSIONED:
        query = query.where(or_(model.version.is_(None), model.version <= number))
    rows = [r.model_dump(exclude={"dataset_id", "version"}) for r in db.exec(query).all()]
    if model is Security:
        rows = [{"security_id": r.pop("id"), **r} for r in rows]
    return rows


def _tables(db: Session, dataset: Dataset, version: DatasetVersion) -> dict:
    tables = {name: _rows(db, model, dataset.id) for name, model in REFERENCE}
    tables["bars"] = _read(version.meta["bars"]["sha256"], BAR_TYPES)
    return tables


def _number_of(db: Session, dataset: Dataset, version: DatasetVersion) -> int:
    link = db.exec(
        select(DatasetVersionLink).where(
            DatasetVersionLink.dataset_id == dataset.id,
            DatasetVersionLink.version_id == version.id,
        )
    ).first()
    return link.number if link else version.version


def _ingested(dataset: Dataset) -> bool:
    return dataset.kind == STORE and bool((dataset.lineage or {}).get("ingested"))


def _universe_names(db: Session, dataset: Dataset, versions: list | None = None) -> list[str]:
    """The universes a store can answer for: recorded ones, plus ALL when ingested."""
    if dataset.kind != STORE:
        return []
    versions = versions if versions is not None else _versions(db, dataset.id)
    names = {u for _, v in versions for u in (v.meta or {}).get("universes") or []}
    if _ingested(dataset):
        names.add(DEFAULT_UNIVERSE)
    return sorted(names)


def _spans(sha256: str) -> tuple[dict[str, tuple[str, str]], list[str]]:
    """Each security's first and last session in a kept bars file, and its sessions."""
    artifacts.read_dataset(sha256)
    path = str(artifacts.dataset_path(sha256))
    with duckdb.connect() as db:
        rows = db.execute(
            "SELECT security_id, min(time), max(time) FROM read_parquet(?) GROUP BY 1", [path]
        ).fetchall()
        days = db.execute("SELECT DISTINCT time FROM read_parquet(?) ORDER BY 1", [path]).fetchall()
    spans = {sid: (first.isoformat(), last.isoformat()) for sid, first, last in rows}
    return spans, [d[0].isoformat() for d in days]


def _default_events(db: Session, dataset: Dataset) -> list[dict]:
    """The ALL universe's membership events, derived from the latest version."""
    version = _latest(db, dataset)
    spans, days = _spans(version.meta["bars"]["sha256"])
    exits = [
        a for a in _rows(db, CorporateAction, dataset.id) if a["type"] in corporate_actions.EXITS
    ]
    return identity.default_membership(DEFAULT_UNIVERSE, spans, days, exits)


# ---------------------------------------------------------------- registration


def _check(tables: dict) -> None:
    missing = [name for name in TABLES if name not in tables]
    if missing:
        raise ValueError(f"A store needs the tables {', '.join(missing)}.")
    for action in tables["actions"]:
        if action["type"] not in corporate_actions.TYPES:
            raise ValueError(f"Unknown corporate action type {action['type']!r}.")


def _reference_row(model, dataset_id: str, row: dict):
    if model is Security:
        row = {**row, "id": row["security_id"]}
        row.pop("security_id")
    return model(dataset_id=dataset_id, **row)


def _store_quality(
    db: Session,
    owner: str,
    dataset: Dataset,
    version: DatasetVersion,
    result: dict,
    trigger: str,
    validation: dict | None = None,
    config_version: int | None = None,
) -> DataQualityResult:
    # The saved configuration's version the run used (0: the default), or None for an
    # ad hoc configuration sent with the request.
    results = {"rules": result["rules"], "rows": result["rows"], "config_version": config_version}
    if validation is not None:
        # An ingestion's record-level validation: what was rejected, and why.
        results["validation"] = validation
    row = DataQualityResult(
        id=str(uuid.uuid4()),
        owner=owner,
        dataset_id=dataset.id,
        version_id=version.id,
        trigger=trigger,
        status=result["status"],
        config=result["config"],
        config_sha256=result["config_sha256"],
        results=results,
    )
    db.add(row)
    return row


def register_store(
    db: Session,
    owner: str,
    tables: dict,
    *,
    name: str,
    settings: dict,
    label: str = fixtures.LABEL,
    source: str = fixtures.SOURCE,
    synthetic: bool = True,
    source_ids: list[str] | None = None,
) -> dict:
    """Register a security store: its rows, its raw bars and a first quality check.

    The tables are stored as given, including any fault the quality check reports:
    raw data is kept, never repaired. Returns the dataset detail."""
    _check(tables)
    _capacity(db, owner, STORE)
    bars_bytes = _parquet(tables["bars"], BAR_TYPES)
    bars_sha = hashlib.sha256(bars_bytes).hexdigest()
    ensure_room(db, owner, len(bars_bytes), sha=bars_sha)
    reference = {
        name: tables.get(name, [])
        for name, _ in REFERENCE
        if name not in OPTIONAL or tables.get(name)
    }
    content = {"schema_version": SCHEMA_VERSION, "bars_sha256": bars_sha, "reference": reference}
    dataset = Dataset(
        id=str(uuid.uuid4()),
        owner=owner,
        name=name,
        kind=STORE,
        synthetic=synthetic,
        label=label,
        source=source,
        schema_version=SCHEMA_VERSION,
        lineage={"settings": settings},
    )
    sessions = sorted({b["time"] for b in tables["bars"]})
    version = DatasetVersion(
        id=str(uuid.uuid4()),
        key=f"store:{dataset.id}",
        version=1,
        sha256=provenance.digest(content),
        kind=STORE,
        meta={
            "label": label,
            "source": source,
            "synthetic": synthetic,
            "schema_version": SCHEMA_VERSION,
            "settings": settings,
            "bars": {"sha256": bars_sha, "rows": len(tables["bars"]), "size": len(bars_bytes)},
            "rows": {name: len(tables.get(name, [])) for name in (*TABLES, *OPTIONAL)},
            "start": sessions[0] if sessions else None,
            "end": sessions[-1] if sessions else None,
            "universes": identity.universes(tables["membership"]),
        },
    )
    # A write runs the saved rules (the default for a new store) and the schema check.
    saved, config_version = quality.saved_config(dataset.lineage)
    checked = _run_rules(db, dataset, 1, tables, quality.write_config(saved))
    version.quality = {"status": checked["status"], "config_sha256": checked["config_sha256"]}
    result = _store_quality(
        db, owner, dataset, version, checked, "registration", config_version=config_version
    )
    code, _ = provenance.code_revision()
    link = DatasetVersionLink(
        dataset_id=dataset.id,
        number=1,
        version_id=version.id,
        lineage={
            "source": source,
            "source_ids": source_ids or [],
            "schema_version": SCHEMA_VERSION,
            "parents": [],
            "code_revision": code,
            "adjustment": "None: raw records only. Adjusted views are computed on read.",
            "steps": [
                {"step": "generate", "generator": source, "settings": settings},
                {
                    "step": "store_raw",
                    "bars_sha256": bars_sha,
                    "rows": {name: len(tables.get(name, [])) for name in (*TABLES, *OPTIONAL)},
                },
                {"step": "quality", "result_id": result.id, "status": checked["status"]},
            ],
        },
    )
    db.add(dataset)
    db.add(version)
    db.add(link)
    for table, model in REFERENCE:
        for row in tables.get(table, []):
            db.add(_reference_row(model, dataset.id, row))
    with blob_store.BLOBS.guard():
        blob_store.BLOBS.put(bars_bytes)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
    db.refresh(dataset)
    return _detail(db, dataset)


def create_fixture(db: Session, owner: str, payload: FixtureCreate) -> tuple[dict, bool]:
    """Load a synthetic fixture for `owner`, once per fixture and seed: (detail, created).

    `synthetic-equities` is the M4 fixture; `synthetic-corporate-events` holds the rights
    issue, spin-off, mergers and acquisition. Both are labelled synthetic."""
    name = f"{payload.fixture} · seed {payload.seed}"
    existing = _named(db, owner, name)
    if existing is not None:
        return _detail(db, existing), False
    generate, label, source = FIXTURES[payload.fixture]
    fixture = generate(payload.seed)
    try:
        detail = register_store(
            db,
            owner,
            fixture.tables,
            name=name,
            settings={"fixture": payload.fixture, "seed": payload.seed},
            label=label,
            source=source,
            source_ids=[f"quanta-fixture:{payload.fixture}:seed={payload.seed}"],
        )
    except IntegrityError:
        # Loaded at the same moment by another request of the same owner.
        existing = _named(db, owner, name)
        if existing is None:
            raise HTTPException(503, "Could not register the dataset. Try again.") from None
        return _detail(db, existing), False
    return detail, True


# ---------------------------------------------------------------- reads


def list_datasets(db: Session, owner: str) -> dict:
    rows = db.exec(
        select(Dataset).where(Dataset.owner == owner).order_by(Dataset.created_at, Dataset.id)
    ).all()
    return {
        "datasets": [_summary(db, d) for d in rows],
        # True when any listed dataset is synthetic; each entry carries its own label.
        "synthetic": any(d.synthetic for d in rows),
        "label": LIST_LABEL if any(d.synthetic for d in rows) else None,
    }


def get_dataset(db: Session, owner: str, dataset_id: str) -> dict:
    return _detail(db, _owned(db, owner, dataset_id))


def _delistings(db: Session, dataset_id: str, at: datetime) -> dict[str, dict]:
    """Securities a delisting, merger or acquisition ended by `at`: the first one known."""
    actions = [
        a for a in _rows(db, CorporateAction, dataset_id) if a["type"] in corporate_actions.EXITS
    ]
    found: dict[str, dict] = {}
    for action in corporate_actions.visible_actions(actions, at):
        found.setdefault(action["security_id"], action)
    return found


def securities(
    db: Session, owner: str, dataset_id: str, as_of: str | None = None, ticker: str | None = None
) -> dict:
    """The security master as of an instant: listed and delisted securities alike."""
    dataset = _owned(db, owner, dataset_id, STORE)
    at = _instant(as_of)
    history = _rows(db, SymbolHistory, dataset_id)
    delisted = _delistings(db, dataset_id, at)
    found = identity.resolve(history, ticker, at) if ticker else None
    out = []
    for security in sorted(_rows(db, Security, dataset_id), key=lambda s: s["security_id"]):
        sid = security["security_id"]
        if security["listed_on"] > at.date().isoformat():
            continue  # not listed yet
        if found is not None and sid not in found:
            continue
        out.append(
            {
                **security,
                "ticker": identity.ticker_on(history, sid, at),
                "tickers": identity.tickers(history, sid, at),
                "status": "delisted" if sid in delisted else "listed",
                "delisted_on": delisted[sid]["ex_date"] if sid in delisted else None,
                "exit_type": delisted[sid]["type"] if sid in delisted else None,
            }
        )
    return _labelled(
        dataset, {"dataset_id": dataset_id, "as_of": timeline.iso(at), "securities": out}
    )


def series(
    db: Session,
    owner: str,
    dataset_id: str,
    security_id: str,
    view: str = "raw",
    as_of: str | None = None,
    number: int | None = None,
) -> dict:
    """One security's bars under a view, as computable at `as_of`; raw data untouched.

    `number` reads an earlier version of the store; the latest by default."""
    dataset = _owned(db, owner, dataset_id, STORE)
    if db.get(Security, (dataset_id, security_id)) is None:
        raise HTTPException(404, "Security not found.")
    at = _instant(as_of)
    version = _version(db, dataset, number)
    read = _number_of(db, dataset, version) if number is not None else None
    sha = version.meta["bars"]["sha256"]
    bars = _read(sha, BAR_TYPES, security_id)
    actions = _rows(db, CorporateAction, dataset_id, read, security_id=security_id)
    related = {
        other: _read(sha, BAR_TYPES, other)
        for other in corporate_actions.related_securities(actions)
    }
    try:
        adjusted = corporate_actions.adjust(bars, actions, view, at, related)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    received, source = bar_ingestion_times(version, security_id)
    history = _rows(db, SymbolHistory, dataset_id, security_id=security_id)
    return _labelled(
        dataset,
        {
            "dataset_id": dataset_id,
            "version": _version_ref(version),
            "security_id": security_id,
            "tickers": identity.tickers(history, security_id, at),
            "as_of": timeline.iso(at),
            "view": adjusted["view"],
            "methodology": adjusted["methodology"],
            "applied_actions": adjusted["applied_actions"],
            "actions": corporate_actions.visible_actions(actions, at),
            "delisting": adjusted["delisting"],
            "factors": adjusted["factors"],
            # PRD 8.2A: a version without receipts was received at its creation time.
            "ingestion_time": source,
            "received_at": version.created_at,
            "bars": [
                {**bar, "ingested_at": received.get(bar["time"], version.created_at)}
                for bar in adjusted["bars"]
            ]
            if source == "bar"
            else adjusted["bars"],
        },
    )


def _members(db: Session, dataset: Dataset, name: str, at: datetime) -> list[str]:
    events = _rows(db, UniverseMembership, dataset.id, universe=name)
    if not events and name == DEFAULT_UNIVERSE and _ingested(dataset):
        events = _default_events(db, dataset)
    if not events:
        raise HTTPException(404, "Universe not found.")
    return identity.members(events, name, at)


def universe(db: Session, owner: str, dataset_id: str, name: str, as_of: str | None = None) -> dict:
    """A universe's members at an instant; delisted securities until their delisting."""
    dataset = _owned(db, owner, dataset_id, STORE)
    at = _instant(as_of)
    ids = _members(db, dataset, name, at)
    history = _rows(db, SymbolHistory, dataset_id)
    names = {s["security_id"]: s["name"] for s in _rows(db, Security, dataset_id)}
    return _labelled(
        dataset,
        {
            "dataset_id": dataset_id,
            "universe": name,
            "as_of": timeline.iso(at),
            "members": [
                {
                    "security_id": sid,
                    "ticker": identity.ticker_on(history, sid, at),
                    "name": names.get(sid),
                }
                for sid in ids
            ],
        },
    )


def observations(
    db: Session,
    owner: str,
    dataset_id: str,
    as_of: str | None = None,
    security_id: str | None = None,
    field: str | None = None,
) -> dict:
    """The latest revision of each fact published (and in effect) by `as_of`."""
    dataset = _owned(db, owner, dataset_id, STORE)
    at = _instant(as_of)
    where = {k: v for k, v in (("security_id", security_id), ("field", field)) if v}
    rows = _rows(db, PitObservation, dataset_id, **where)
    try:
        found = identity.observations(rows, at)
    except pit.AmbiguousRevision as error:
        raise HTTPException(409, str(error)) from None
    return _labelled(
        dataset, {"dataset_id": dataset_id, "as_of": timeline.iso(at), "observations": found}
    )


def actions(
    db: Session,
    owner: str,
    dataset_id: str,
    as_of: str | None = None,
    security_id: str | None = None,
    kind: str | None = None,
) -> dict:
    """The raw corporate actions public and in effect at `as_of`, with the ticker each
    security traded under then. Nothing here is adjusted."""
    dataset = _owned(db, owner, dataset_id, STORE)
    at = _instant(as_of)
    if kind is not None and kind not in corporate_actions.TYPES:
        raise HTTPException(422, f"type must be one of {', '.join(corporate_actions.TYPES)}.")
    where = {k: v for k, v in (("security_id", security_id), ("type", kind)) if v}
    rows = _rows(db, CorporateAction, dataset_id, **where)
    history = _rows(db, SymbolHistory, dataset_id)
    found = [
        {**a, "ticker": identity.ticker_on(history, a["security_id"], at)}
        for a in corporate_actions.visible_actions(rows, at)
    ]
    return _labelled(
        dataset,
        {
            "dataset_id": dataset_id,
            "as_of": timeline.iso(at),
            "types": list(corporate_actions.TYPES),
            "actions": found,
        },
    )


def sector_classes(
    db: Session,
    owner: str,
    dataset_id: str,
    as_of: str | None = None,
    security_id: str | None = None,
    scheme: str | None = None,
) -> dict:
    """Each security's sector in force at `as_of` and published by then (domain/data/sectors)."""
    dataset = _owned(db, owner, dataset_id, STORE)
    at = _instant(as_of)
    where = {k: v for k, v in (("security_id", security_id), ("scheme", scheme)) if v}
    rows = _rows(db, SectorClassification, dataset_id, **where)
    try:
        found = sectors.in_force(rows, at)
    except pit.AmbiguousRevision as error:
        raise HTTPException(409, str(error)) from None
    history = _rows(db, SymbolHistory, dataset_id)
    names = sectors.schemes(_rows(db, SectorClassification, dataset_id))
    labels = [SCHEME_LABELS[name] for name in names if name in SCHEME_LABELS]
    return _labelled(
        dataset,
        {
            "dataset_id": dataset_id,
            "as_of": timeline.iso(at),
            "schemes": names,
            "scheme_label": " ".join(labels) or None,
            "sectors": [
                {**row, "ticker": identity.ticker_on(history, row["security_id"], at)}
                for row in found
            ],
        },
    )


# ---------------------------------------------------------------- quality


def run_quality(
    db: Session, owner: str, dataset_id: str, config: quality.QualityConfig | None = None
) -> dict:
    """Run the quality rules on a store's latest version and store the result: the
    store's saved configuration when `config` is None, else `config` as an ad hoc run."""
    dataset = _owned(db, owner, dataset_id, STORE)
    version = _latest(db, dataset)
    if config is None:
        config, config_version = quality.saved_config(dataset.lineage)
    else:
        config_version = None
    number = _number_of(db, dataset, version)
    result = _run_rules(db, dataset, number, _tables(db, dataset, version), config)
    row = _store_quality(
        db, owner, dataset, version, result, "request", config_version=config_version
    )
    db.commit()
    db.refresh(row)
    return _quality_view(row, dataset)


def _version_numbered(db: Session, dataset: Dataset, number: int | None):
    """(number, version) of a store: `number`, or the latest when None."""
    versions = _versions(db, dataset.id)
    if not versions:
        raise HTTPException(409, f"{dataset.name} has no version.")
    if number is None:
        link, version = versions[-1]
        return link.number, version
    for link, version in versions:
        if link.number == number:
            return number, version
    raise HTTPException(404, f"{dataset.name} has no version {number}.")


def reconcile_with(
    db: Session,
    owner: str,
    dataset_id: str,
    reference_dataset_id: str,
    *,
    version: int | None = None,
    reference_version: int | None = None,
    params: dict | None = None,
) -> dict:
    """Reconcile a store version's bars with another store version's (cross-source
    reconciliation, `domain/data/reconcile.py`) and keep the result as a quality result
    of the checked version (trigger `reconciliation`). Both stores must be the owner's."""
    if reference_dataset_id == dataset_id and reference_version == version:
        raise HTTPException(422, "Reconcile with another dataset or another version.")
    try:
        checked = reconcile.validate(params)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    dataset = _owned(db, owner, dataset_id, STORE)
    other = _owned(db, owner, reference_dataset_id, STORE)
    number, found = _version_numbered(db, dataset, version)
    other_number, other_found = _version_numbered(db, other, reference_version)
    try:
        mine, theirs = _tables(db, dataset, found), _tables(db, other, other_found)
    except (artifacts.ContentNotRetained, artifacts.ContentMismatch) as error:
        raise HTTPException(409, str(error)) from None
    entry = reconcile.reconcile(mine, theirs, checked)
    config = {
        "reconciliation": {
            "version": number,
            "reference": {
                "dataset_id": other.id,
                "name": other.name,
                "number": other_number,
                "version_id": other_found.id,
                "sha256": other_found.sha256,
                "synthetic": other.synthetic,
            },
            "params": checked,
            "match": "ticker as of each session (symbol history), then session",
        }
    }
    status = entry["status"]
    result = {
        "status": status,
        "config": config,
        "config_sha256": provenance.digest(config),
        "rules": [entry],
        "rows": {"bars": len(mine["bars"]), "reference_bars": len(theirs["bars"])},
    }
    row = _store_quality(db, owner, dataset, found, result, "reconciliation")
    db.commit()
    db.refresh(row)
    return _quality_view(row, dataset)


def _reference(db: Session, dataset: Dataset, number: int) -> dict | None:
    """Version `number` of a store as a rule's earlier version ({number, bars})."""
    link = db.get(DatasetVersionLink, (dataset.id, number))
    version = db.get(DatasetVersion, link.version_id) if link else None
    if version is None:
        return None
    return {"number": number, "bars": _read(version.meta["bars"]["sha256"], BAR_TYPES)}


def _run_rules(
    db: Session,
    dataset: Dataset,
    number: int,
    tables: dict,
    config: quality.QualityConfig,
    write_check: dict | None = None,
) -> dict:
    """Run `config` on version `number`'s tables with what its rules need: the version's
    number, the store's schema version, an ingestion's schema step and, for a rule that
    compares versions, the earlier version's bars."""
    context: dict = {"number": number, "schema_version": dataset.schema_version}
    if write_check is not None:
        context["write_check"] = write_check
    wanted = quality.reference_version(config)
    if wanted is not None:
        earlier = number - 1 if wanted == 0 else wanted
        if 1 <= earlier < number:
            reference = _reference(db, dataset, earlier)
            if reference is not None:
                context["reference"] = reference
    return quality.evaluate(tables, config, context)


def _schema_step(steps: list[dict]) -> dict | None:
    """An ingestion's write-time schema check, which the schema rule records."""
    return next((s for s in steps if s.get("step") == "validate_schema"), None)


def _config_view(dataset: Dataset, unchanged: bool | None = None) -> dict:
    config, version = quality.saved_config(dataset.lineage)
    entry = (dataset.lineage or {}).get("quality_config") or {}
    dumped = config.model_dump(mode="json")
    view = {
        "dataset_id": dataset.id,
        "version": version,
        "default": version == 0,
        "config": dumped,
        "sha256": provenance.digest(dumped),
        "saved_at": entry.get("saved_at"),
        "history": [
            {k: h[k] for k in ("version", "sha256", "saved_at")} for h in entry.get("history", [])
        ],
    }
    if unchanged is not None:
        view["unchanged"] = unchanged
    return _labelled(dataset, view)


def quality_config(db: Session, owner: str, dataset_id: str) -> dict:
    """A store's saved quality configuration, or the default (version 0)."""
    return _config_view(_owned(db, owner, dataset_id, STORE))


def save_quality_config(
    db: Session, owner: str, dataset_id: str, config: quality.QualityConfig
) -> dict:
    """Save a store's quality configuration as its next version. Saving the current
    configuration again changes nothing. Runs on request and on each write use it."""
    dataset = _owned(db, owner, dataset_id, STORE)
    current, version = quality.saved_config(dataset.lineage)
    dumped = config.model_dump(mode="json")
    sha = provenance.digest(dumped)
    if version and provenance.digest(current.model_dump(mode="json")) == sha:
        return _config_view(dataset, unchanged=True)
    lineage = dict(dataset.lineage or {})
    entry = lineage.get("quality_config") or {}
    saved_at = _now()
    number = version + 1
    history = [
        *entry.get("history", []),
        {"version": number, "sha256": sha, "saved_at": saved_at, "config": dumped},
    ]
    lineage["quality_config"] = {
        "version": number,
        "config": dumped,
        "sha256": sha,
        "saved_at": saved_at,
        "history": history,
    }
    dataset.lineage = lineage
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return _config_view(dataset, unchanged=False)


def quality_rules() -> dict:
    """Every quality rule with its defaults and bounds, the calendars and the default."""
    return quality.catalog()


def drift_view(
    db: Session,
    owner: str,
    dataset_id: str,
    *,
    mode: Literal["window", "version"] = "window",
    recent_sessions: int | None = None,
    reference_sessions: int | None = None,
    base: int | None = None,
    security_id: str | None = None,
) -> dict:
    """The distribution-drift comparison of a store's latest version, per security: the
    last sessions against the ones before them, or against an earlier version (`base`,
    default the previous one). With `security_id`, that security's histograms."""
    dataset = _owned(db, owner, dataset_id, STORE)
    version = _latest(db, dataset)
    number = _number_of(db, dataset, version)
    params: dict = {"compare_versions": mode == "version"}
    if recent_sessions is not None:
        params["recent_sessions"] = recent_sessions
    if reference_sessions is not None:
        params["reference_sessions"] = reference_sessions
    context: dict = {"number": number}
    if mode == "version":
        earlier = number - 1 if base is None else base
        reference = _reference(db, dataset, earlier) if earlier >= 1 else None
        if reference is None:
            raise HTTPException(404, f"Version {earlier} of this dataset not found.")
        params["reference_version"] = earlier
        context["reference"] = reference
    try:
        rule = quality.RuleConfig(id="distribution_drift", params=params)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    config = quality.QualityConfig(rules=[rule])
    tables = _tables(db, dataset, version)
    ctx = quality.context_for(config, context)
    windows, rows, skipped = quality.drift_rows(tables, rule.params, ctx)
    view = {
        "dataset_id": dataset.id,
        "version": number,
        **windows,
        "params": rule.params,
        "securities": rows,
        "skipped": skipped,
    }
    if security_id is not None:
        _, samples = quality.drift_samples(tables, rule.params, ctx)
        if security_id not in samples:
            raise HTTPException(404, "Security not found in this dataset's bars.")
        recent_r, reference_r, recent_v, reference_v = samples[security_id]
        if not (recent_r and reference_r and recent_v and reference_v):
            raise HTTPException(409, "This security has no returns in one of the windows.")
        volume = drift.psi_table(reference_v, recent_v, int(rule.params["psi_buckets"]))
        view["security"] = {
            "security_id": security_id,
            "row": next((r for r in rows if r["security_id"] == security_id), None),
            "returns": drift.histogram(reference_r, recent_r),
            "volume": {k: volume[k] for k in ("edges", "reference", "recent", "psi", "k")},
        }
    return _labelled(dataset, view)


def quality_results(db: Session, owner: str, dataset_id: str) -> dict:
    dataset = _owned(db, owner, dataset_id)
    rows = db.exec(
        select(DataQualityResult)
        .where(DataQualityResult.dataset_id == dataset_id)
        .order_by(DataQualityResult.created_at.desc())
        .limit(100)
    ).all()
    return _labelled(
        dataset, {"dataset_id": dataset_id, "results": [_quality_view(r, dataset) for r in rows]}
    )


# ---------------------------------------------------------------- snapshots


def _snapshot_name(store: Dataset, name: str, at: datetime, view: str, number: int = 1) -> str:
    """One snapshot per (store version, universe, instant, view). Version 1 keeps the name
    snapshots always had, so existing ones are found again."""
    suffix = f" · v{number}" if number > 1 else ""
    return f"{name} as of {timeline.iso(at)} · {view} · from {store.id}{suffix}"


def snapshot(
    db: Session, owner: str, dataset_id: str, name: str, payload: SnapshotCreate
) -> tuple[dict, bool]:
    """Materialize a universe as of an instant under a view, as a new dataset version.

    Idempotent per (store, universe, instant, view): the same request returns the same
    snapshot. Returns (detail, created)."""
    store = _owned(db, owner, dataset_id, STORE)
    at = _instant(payload.as_of)
    versions = _versions(db, store.id)
    if not versions:
        raise HTTPException(409, "This dataset has no version.")
    parent_link, parent = versions[-1]
    title = _snapshot_name(store, name, at, payload.view, parent_link.number)
    existing = _named(db, owner, title)
    if existing is not None:
        return _detail(db, existing), False
    ids = _members(db, store, name, at)
    if not ids:
        raise HTTPException(422, f"{name} has no members as of {timeline.iso(at)}.")
    _capacity(db, owner, SNAPSHOT)
    bars = defaultdict(list)
    for bar in _read(parent.meta["bars"]["sha256"], BAR_TYPES):
        bars[bar["security_id"]].append(bar)
    actions = defaultdict(list)
    for action in _rows(db, CorporateAction, store.id):
        actions[action["security_id"]].append(action)
    history = _rows(db, SymbolHistory, store.id)
    rows, members, applied, factors = [], [], {}, {}
    for sid in ids:
        related = {o: bars[o] for o in corporate_actions.related_securities(actions[sid])}
        try:
            adjusted = corporate_actions.adjust(bars[sid], actions[sid], payload.view, at, related)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        ticker = identity.ticker_on(history, sid, at)
        rows += [{"security_id": sid, "ticker": ticker, **b} for b in adjusted["bars"]]
        applied[sid] = adjusted["applied_actions"]
        if adjusted["factors"]:
            factors[sid] = adjusted["factors"]
        members.append(
            {
                "security_id": sid,
                "ticker": ticker,
                "bars": len(adjusted["bars"]),
                "start": adjusted["bars"][0]["time"] if adjusted["bars"] else None,
                "end": adjusted["bars"][-1]["time"] if adjusted["bars"] else None,
                "applied_actions": adjusted["applied_actions"],
            }
        )
    data = _parquet(rows, SNAPSHOT_TYPES)
    sha = hashlib.sha256(data).hexdigest()
    ensure_room(db, owner, len(data), sha=sha)
    parent_ref = {
        "dataset_id": store.id,
        "version_id": parent.id,
        "key": parent.key,
        "version": parent.version,
        "sha256": parent.sha256,
    }
    settings = {"universe": name, "as_of": timeline.iso(at), "view": payload.view}
    source = f"As-of universe snapshot of dataset {store.name}"
    dataset = Dataset(
        id=str(uuid.uuid4()),
        owner=owner,
        name=title,
        kind=SNAPSHOT,
        synthetic=store.synthetic,
        label=store.label,
        source=source,
        schema_version=SCHEMA_VERSION,
        lineage={"settings": settings},
    )
    times = sorted({r["time"] for r in rows})
    version = DatasetVersion(
        id=str(uuid.uuid4()),
        key=f"snapshot:{dataset.id}",
        version=1,
        sha256=sha,
        kind=SNAPSHOT,
        meta={
            "label": store.label,
            "source": source,
            "synthetic": store.synthetic,
            "schema_version": SCHEMA_VERSION,
            **settings,
            "methodology": corporate_actions.METHODOLOGY[payload.view],
            "members": members,
            "bars": len(rows),
            "size": len(data),
            "start": times[0] if times else None,
            "end": times[-1] if times else None,
            "parent": parent_ref,
        },
    )
    code, _ = provenance.code_revision()
    link = DatasetVersionLink(
        dataset_id=dataset.id,
        number=1,
        version_id=version.id,
        lineage={
            "source": source,
            "source_ids": [f"{parent.key}@v{parent.version}"],
            "schema_version": SCHEMA_VERSION,
            "parents": [parent_ref],
            "code_revision": code,
            "adjustment": corporate_actions.METHODOLOGY[payload.view],
            "steps": [
                {
                    "step": "universe_as_of",
                    "universe": name,
                    "as_of": timeline.iso(at),
                    "members": ids,
                },
                {
                    "step": "adjust",
                    "view": payload.view,
                    "methodology": corporate_actions.METHODOLOGY[payload.view],
                    "applied_actions": applied,
                    # The PAF of each rights issue and spin-off, with its inputs.
                    "factors": factors,
                },
                {"step": "materialize", "format": "parquet", "sha256": sha, "rows": len(rows)},
            ],
        },
    )
    db.add(dataset)
    db.add(version)
    db.add(link)
    with blob_store.BLOBS.guard():
        blob_store.BLOBS.put(data)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = None
        else:
            existing = dataset
    if existing is None:
        existing = _named(db, owner, title)
        if existing is None:
            raise HTTPException(503, "Could not register the snapshot. Try again.") from None
        return _detail(db, existing), False
    db.refresh(dataset)
    return _detail(db, dataset), True


# ---------------------------------------------------------------- research runs


def run_source(db: Session, owner: str, source: StoreSource) -> tuple[DatasetVersion, dict]:
    """The snapshot version a research run reads, and what the run should record.

    The security must be a member of the universe at `as_of`; otherwise nothing is
    materialized (422)."""
    store = _owned(db, owner, source.dataset_id, STORE)
    at = _instant(source.as_of)
    if source.security_id not in _members(db, store, source.universe, at):
        raise HTTPException(
            422,
            f"{source.security_id} is not a member of {source.universe} as of {timeline.iso(at)}.",
        )
    detail, _ = snapshot(
        db, owner, store.id, source.universe, SnapshotCreate(as_of=source.as_of, view=source.view)
    )
    version = db.get(DatasetVersion, detail["versions"][-1]["version_id"])
    return version, {
        "security_id": source.security_id,
        "store": {
            "dataset_id": store.id,
            "universe": source.universe,
            "as_of": timeline.iso(at),
            "view": source.view,
            "security_id": source.security_id,
            "snapshot_dataset_id": detail["id"],
        },
    }


def describe_snapshot(version: DatasetVersion, pin: dict) -> dict:
    """The provenance description of a run on one member of a snapshot."""
    meta, sid = version.meta, pin["security_id"]
    member = next((m for m in meta["members"] if m["security_id"] == sid), {})
    prefix = (
        "Synthetic fixture (not historical) · "
        if meta.get("synthetic")
        else "User-supplied, unverified · "
    )
    return {
        "kind": SNAPSHOT,
        "key": version.key,
        "label": (
            f"{prefix}{member.get('ticker') or sid} ({sid}) in {meta['universe']} as of "
            f"{meta['as_of'][:10]} · {meta['view']}"
        ),
        "source": meta["source"],
        "settings": {"universe": meta["universe"], "as_of": meta["as_of"], "view": meta["view"]},
        "store": pin["store"],
        "synthetic": bool(meta.get("synthetic")),
    }


# ---------------------------------------------------------------- ingested versions (M5)

ADAPTER_VERSION = 1
SOURCES = {
    "csv": "a CSV upload",
    "sqlite": "a table of a SQLite file upload",
    "parquet": "a Parquet upload",
    "rest": "a REST source",
    "stream": "a stream pipeline",
}


def ingested_label(fmt: str, synthetic: bool) -> str:
    """The label of user-supplied data: never "historical, verified" (PRD §12.3)."""
    if synthetic:
        return (
            f"User-supplied synthetic data from {SOURCES[fmt]}: Synthetic, "
            "not market data and not historical."
        )
    return f"User-supplied data from {SOURCES[fmt]}: provenance not verified by Quanta."


def ingestion_target(db: Session, owner: str, name: str | None, dataset_id: str | None):
    """Where an ingestion goes, checked before it starts: an existing user-supplied store
    of this owner (a new version), or None for a new store with a free name."""
    if dataset_id:
        dataset = _owned(db, owner, dataset_id, STORE)
        if not (dataset.lineage or {}).get("ingested"):
            raise HTTPException(
                409, "Only an ingested dataset takes new versions; a synthetic fixture does not."
            )
        return dataset
    if _named(db, owner, name or "") is not None:
        raise HTTPException(
            409, f"A dataset named {name!r} exists; pass its dataset_id to add a version."
        )
    _capacity(db, owner, STORE)
    return None


def _ingested_reference(bars: list[dict], settings: dict) -> dict:
    """Securities and ticker intervals implied by one version's bars.

    The source names each security by its symbol (or a security_id column); a ticker is
    taken as valid from the security's first session, published at the start of it."""
    first: dict[str, tuple[str, str]] = {}
    for bar in bars:
        sid = bar["security_id"]
        if sid not in first or bar["time"] < first[sid][0]:
            first[sid] = (bar["time"], bar["ticker"])
    securities, history = [], []
    for sid, (day, ticker) in sorted(first.items()):
        securities.append(
            {
                "security_id": sid,
                "name": ticker,
                "asset_class": settings.get("asset_class", "equity"),
                "currency": settings.get("currency", "USD"),
                "listed_on": day,
            }
        )
        history.append(
            {
                "security_id": sid,
                "valid_from": day,
                "ticker": ticker,
                "valid_to": None,
                "published_at": timeline.iso(timeline.start_of_day(day)),
            }
        )
    return {
        "securities": securities,
        "symbol_history": history,
        "actions": [],
        "observations": [],
        "membership": [],
    }


def _add_reference_rows(db: Session, dataset_id: str, reference: dict) -> None:
    """Add the securities and ticker intervals the store does not have yet.

    Rows are never rewritten. A security first seen in this version is added; a version
    that starts a security's bars earlier than any interval adds an interval for the
    earlier days."""
    known = {s["security_id"] for s in _rows(db, Security, dataset_id)}
    starts: dict[str, str] = {}
    for row in _rows(db, SymbolHistory, dataset_id):
        sid = row["security_id"]
        starts[sid] = min(starts.get(sid, row["valid_from"]), row["valid_from"])
    for security in reference["securities"]:
        if security["security_id"] not in known:
            db.add(_reference_row(Security, dataset_id, security))
    for interval in reference["symbol_history"]:
        start = starts.get(interval["security_id"])
        if start is None:
            db.add(SymbolHistory(dataset_id=dataset_id, **interval))
        elif interval["valid_from"] < start:
            db.add(SymbolHistory(dataset_id=dataset_id, **{**interval, "valid_to": start}))


def _receipts(version: DatasetVersion) -> dict | None:
    """A store version's receipts file (each bar's ingestion time), or None."""
    bars = (version.meta or {}).get("bars")
    found = bars.get("receipts") if isinstance(bars, dict) else None
    return found if isinstance(found, dict) and found.get("sha256") else None


def _bar_key(bar: dict) -> tuple:
    """A bar's identity for its first receipt: the same values on the same session."""
    return tuple(bar.get(field) for field in INGESTED_TYPES)


def _bar_receipts(version: DatasetVersion) -> dict[tuple, str]:
    """When each bar of `version` was first received: its receipt, or the version's time."""
    try:
        bars = _read(version.meta["bars"]["sha256"], INGESTED_TYPES)
        kept = _receipts(version)
        if kept is None:
            return {_bar_key(b): version.created_at for b in bars}
        times = {(r["security_id"], r["time"]): r["ingested_at"] for r in _read(
            kept["sha256"], RECEIPT_TYPES
        )}
    except artifacts.ContentNotRetained, artifacts.ContentMismatch:
        return {}
    return {
        _bar_key(b): times.get((b["security_id"], b["time"])) or version.created_at for b in bars
    }


def bar_ingestion_times(version: DatasetVersion, security_id: str) -> tuple[dict[str, str], str]:
    """Each session's ingestion time for one security, and where it comes from: `bar`
    (the version's receipts) or `version` (its creation time: every fixture, and bars
    ingested before receipts were kept)."""
    kept = _receipts(version)
    if kept is None:
        return {}, "version"
    rows = _read(kept["sha256"], RECEIPT_TYPES, security_id)
    return {r["time"]: r["ingested_at"] for r in rows if r["ingested_at"]}, "bar"


def register_ingested(
    db: Session,
    owner: str,
    *,
    dataset_id: str | None,
    name: str | None,
    bars: list[dict],
    settings: dict,
    source: dict,
    steps: list[dict],
    job_id: str,
    parents: list[dict] | None = None,
    before_commit=None,
) -> dict:
    """Register ingested bars as a new immutable version of a user-supplied store.

    `bars` are deduplicated and ordered (`domain/data/ingest.assemble`). Content equal to
    an existing version of the dataset registers nothing and returns that version, with
    `unchanged` true. Version numbers are never reused, even after a delete. `parents`
    are the versions the bars were derived from (a stream pipeline's replayed source).

    `before_commit(result)`, when given, runs in the same transaction just before the
    version is committed (a stream run adds its own row and closes its job there, so
    the version, the run and the job's close commit together or not at all). It is not
    called when the content is unchanged: nothing is written then."""
    dataset = ingestion_target(db, owner, name, dataset_id)
    fmt, synthetic = settings["format"], bool(settings.get("synthetic"))
    rows = [{field: bar[field] for field in INGESTED_TYPES} for bar in bars]
    reference = _ingested_reference(bars, settings)
    bars_bytes = _parquet(rows, INGESTED_TYPES)
    bars_sha = hashlib.sha256(bars_bytes).hexdigest()
    content = {"schema_version": SCHEMA_VERSION, "bars_sha256": bars_sha, "reference": reference}
    raw_base = provenance.digest(content)
    added = _added_rows(db, dataset.id) if dataset is not None else _no_rows()
    existing = _versions(db, dataset.id) if dataset is not None else []
    # Layers of events and series stay, as added actions and statements do.
    carried = _layers(existing[-1][1]) if existing else {}
    base_sha = _with_layers(raw_base, carried)
    version_sha = _version_digest(base_sha, added)
    # The newest version holding this content: a restore, when one repeated it. Its
    # receipts stand: a repeated file is not received again.
    for link, version in reversed(existing):
        if content_sha256(version) == version_sha:
            return {
                "dataset_id": dataset.id,
                "number": link.number,
                "version_id": version.id,
                "sha256": version.sha256,
                "unchanged": True,
            }
    ensure_room(db, owner, len(bars_bytes), sha=bars_sha, exclude_job=job_id)
    # Bars stamped with the time Quanta read them get receipts; a bar repeated unchanged
    # from the latest version keeps the time it was first received.
    receipts, receipts_bytes = None, b""
    if any(bar.get("ingested_at") for bar in bars):
        first = _bar_receipts(existing[-1][1]) if existing else {}
        stamped = [
            {
                "security_id": bar["security_id"],
                "time": bar["time"],
                "ingested_at": first.get(_bar_key(bar), bar.get("ingested_at")),
            }
            for bar in bars
        ]
        receipts_bytes = _parquet(stamped, RECEIPT_TYPES)
        receipts_sha = hashlib.sha256(receipts_bytes).hexdigest()
        ensure_room(db, owner, len(bars_bytes) + len(receipts_bytes), sha=None, exclude_job=job_id)
        receipts = {"sha256": receipts_sha, "rows": len(stamped), "size": len(receipts_bytes)}
    label = ingested_label(fmt, synthetic)
    if dataset is None:
        dataset = Dataset(
            id=str(uuid.uuid4()),
            owner=owner,
            name=name,
            kind=STORE,
            synthetic=synthetic,
            label=label,
            source=source["name"],
            schema_version=SCHEMA_VERSION,
            lineage={"settings": settings, "ingested": True, "origin": USER_SUPPLIED},
        )
        db.add(dataset)
    issued = max([dataset.lineage.get("last_version", 0), *(link.number for link, _ in existing)])
    number = issued + 1
    sessions = sorted({b["time"] for b in rows})
    counts = {"bars": len(rows), **{k: len(v) for k, v in {**reference, **added}.items()}}
    version = DatasetVersion(
        id=str(uuid.uuid4()),
        key=f"store:{dataset.id}",
        version=number,
        sha256=version_sha,
        kind=STORE,
        meta={
            "label": label,
            "source": source["name"],
            "synthetic": synthetic,
            "origin": USER_SUPPLIED,
            "schema_version": SCHEMA_VERSION,
            "settings": settings,
            "bars": {
                "sha256": bars_sha,
                "rows": len(rows),
                "size": len(bars_bytes),
                **({"receipts": receipts} if receipts else {}),
            },
            "rows": counts,
            "start": sessions[0] if sessions else None,
            "end": sessions[-1] if sessions else None,
            "universes": [DEFAULT_UNIVERSE],
            "securities": [s["security_id"] for s in reference["securities"]],
            "source_file": {k: source.get(k) for k in ("sha256", "size", "filename", "url")},
            "ingestion": {"job_id": job_id, "format": fmt},
            "base_sha256": base_sha,
            **({"layers": carried, "layers_base_sha256": raw_base} if carried else {}),
        },
    )
    saved, config_version = quality.saved_config(dataset.lineage)
    checked = _run_rules(
        db,
        dataset,
        number,
        {**reference, **added, "bars": rows},
        quality.write_config(saved),
        _schema_step(steps),
    )
    version.quality = {"status": checked["status"], "config_sha256": checked["config_sha256"]}
    result = _store_quality(
        db, owner, dataset, version, checked, "ingestion", config_version=config_version
    )
    previous = existing[-1][1] if existing else None
    code, _ = provenance.code_revision()
    link = DatasetVersionLink(
        dataset_id=dataset.id,
        number=number,
        version_id=version.id,
        lineage={
            "source": source["name"],
            "source_ids": source["ids"],
            "provenance": "user-supplied",
            "schema_version": SCHEMA_VERSION,
            "parents": parents or [],
            "previous": _version_ref(previous) if previous else None,
            "code_revision": code,
            "adjustment": "None: raw records only. Adjusted views are computed on read.",
            "adapter": {"kind": fmt, "version": ADAPTER_VERSION},
            "settings": settings,
            "checksum": {
                "source_sha256": source["sha256"],
                "bars_sha256": bars_sha,
                "base_sha256": base_sha,
                "version_sha256": version_sha,
            },
            "ingestion": {"job_id": job_id},
            "default_universe": _default_universe(),
            "steps": [
                *steps,
                {"step": "store_raw", "bars_sha256": bars_sha, "rows": counts},
                {"step": "quality", "result_id": result.id, "status": checked["status"]},
            ],
        },
    )
    dataset.lineage = {**dataset.lineage, "last_version": number}
    db.add(version)
    db.add(link)
    _add_reference_rows(db, dataset.id, reference)
    result = {
        "dataset_id": dataset.id,
        "number": number,
        "version_id": version.id,
        "sha256": version_sha,
        "unchanged": False,
        "quality": checked["status"],
    }
    with blob_store.BLOBS.guard():
        blob_store.BLOBS.put(bars_bytes)
        if receipts:
            blob_store.BLOBS.put(receipts_bytes)
        if before_commit is not None:
            try:
                before_commit(result)
            except BaseException:
                db.rollback()
                # unless a committed version shares them
                collect(db, {bars_sha, *([receipts["sha256"]] if receipts else [])})
                raise
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                409, "The dataset changed while this version was registered. Resume the job."
            ) from None
    return result


def _default_universe() -> dict:
    """How an ingested version's universe is made, for its lineage."""
    return {
        "universe": DEFAULT_UNIVERSE,
        "rule": DEFAULT_RULE,
        "stored": "Derived on read from the bars and the exits the store records.",
    }


# ---------------------------------------------------------------- action and statement files
#
# An ingested corporate-action or financial-statement file adds rows to a user-supplied
# store as a new version. The version reuses the latest version's bars and securities.
# Its digest combines that version's bars-and-securities digest (`base_sha256`, the M5
# formula) with every ingested action and statement row up to it; a store with none keeps
# the M5 digest byte for byte.

FILES = {"actions": ("actions", CorporateAction), "statements": ("observations", PitObservation)}
# Layers (build-queue item 15): a store version may keep one Parquet file per kind of
# intraday event or macro series (domain/data/ingest_events.py). Times are naive UTC
# with microseconds; point-in-time instants are ISO strings, as in the tables.
LAYER_TYPES = {
    "trades": {
        "security_id": "VARCHAR",
        "ticker": "VARCHAR",
        "time": "TIMESTAMP",
        "price": "DOUBLE",
        "size": "DOUBLE",
        "side": "VARCHAR",
        "trade_id": "VARCHAR",
        "venue": "VARCHAR",
        "ingested_at": "VARCHAR",
    },
    "quotes": {
        "security_id": "VARCHAR",
        "ticker": "VARCHAR",
        "time": "TIMESTAMP",
        "bid": "DOUBLE",
        "ask": "DOUBLE",
        "bid_size": "DOUBLE",
        "ask_size": "DOUBLE",
        "venue": "VARCHAR",
        "ingested_at": "VARCHAR",
    },
    "book": {
        "security_id": "VARCHAR",
        "ticker": "VARCHAR",
        "time": "TIMESTAMP",
        "side": "VARCHAR",
        "level": "INTEGER",
        "price": "DOUBLE",
        "size": "DOUBLE",
        "ingested_at": "VARCHAR",
    },
    "indicators": {
        "series_id": "VARCHAR",
        "period": "VARCHAR",
        "value": "DOUBLE",
        "event_time": "VARCHAR",
        "published_at": "VARCHAR",
        "effective_at": "VARCHAR",
        "unit": "VARCHAR",
        "ingested_at": "VARCHAR",
    },
    "rates": {
        "curve_id": "VARCHAR",
        "tenor": "VARCHAR",
        "years": "DOUBLE",
        "as_of": "DATE",
        "value": "DOUBLE",
        "published_at": "VARCHAR",
        "ingested_at": "VARCHAR",
    },
    "fx": {
        "pair": "VARCHAR",
        "base": "VARCHAR",
        "quote": "VARCHAR",
        "time": "VARCHAR",
        "rate": "DOUBLE",
        "bid": "DOUBLE",
        "ask": "DOUBLE",
        "fixing": "VARCHAR",
        "published_at": "VARCHAR",
        "ingested_at": "VARCHAR",
    },
    "commodities": {
        "commodity": "VARCHAR",
        "delivery": "VARCHAR",
        "as_of": "DATE",
        "price": "DOUBLE",
        "unit": "VARCHAR",
        "venue": "VARCHAR",
        "published_at": "VARCHAR",
        "ingested_at": "VARCHAR",
    },
}


def _with_layers(base_sha256: str, layers: dict[str, dict]) -> str:
    """A version's base digest with its layers folded in; unchanged without layers, so
    every version made before layers keeps its digest."""
    if not layers:
        return base_sha256
    return provenance.digest(
        {
            "schema_version": SCHEMA_VERSION,
            "base_sha256": base_sha256,
            "layers": {kind: layers[kind]["sha256"] for kind in sorted(layers)},
        }
    )


ADDED = (("actions", CorporateAction), ("observations", PitObservation))


def _no_rows() -> dict[str, list[dict]]:
    return {name: [] for name, _ in ADDED}


def _added_rows(db: Session, dataset_id: str) -> dict[str, list[dict]]:
    return {
        name: sorted(_rows(db, model, dataset_id), key=lambda r: r["id"]) for name, model in ADDED
    }


def _version_digest(base_sha256: str, added: dict[str, list[dict]]) -> str:
    if not any(added.values()):
        return base_sha256
    return provenance.digest(
        {"schema_version": SCHEMA_VERSION, "base_sha256": base_sha256, **added}
    )


def _record_key(kind: str, row: dict) -> tuple:
    if kind == "actions":
        return (row["security_id"], row["type"], row["ex_date"])
    return (row["security_id"], row["field"], row["period"], row["published_at"])


def resolve_reference(
    db: Session, owner: str, dataset_id: str, kind: str, records: list[dict]
) -> tuple[list[dict], list[dict], int]:
    """Accepted action or statement records as rows of a user-supplied store:
    (new rows, dead letters, records already stored).

    A record names a security by its id or by a ticker the store has; one the store does
    not have is a dead letter (`unknown_security`), as is the other security of a
    spin-off or deal. A record already stored is a repeat; one that shares its key
    (an action's security, type and ex-date; a statement revision's security, field,
    period and publication) with a stored row but differs is a dead letter
    (`duplicate_conflict`): stored rows are never rewritten."""
    ingestion_target(db, owner, None, dataset_id)
    _, model = FILES[kind]
    ids = {s["security_id"] for s in _rows(db, Security, dataset_id)}
    tickers: dict[str, set[str]] = defaultdict(set)
    for interval in _rows(db, SymbolHistory, dataset_id):
        tickers[interval["ticker"]].add(interval["security_id"])

    def find(name: str | None) -> str | None:
        if name in ids:
            return name
        found = tickers.get(name or "", set())
        return next(iter(found)) if len(found) == 1 else None

    stored = _rows(db, model, dataset_id)
    by_key = {_record_key(kind, r): r for r in stored}
    by_id = {r["id"]: r for r in stored}
    rows, letters, repeats = [], [], 0

    def reject(record: dict, reason: str, message: str) -> None:
        plain = {k: v for k, v in record.items() if k != "row"}
        letters.append(ingest._letter(record["row"], plain, reason, message))

    for record in records:
        sid = find(record["security"])
        if sid is None:
            reject(record, "unknown_security", f"{record['security']!r} is not in this dataset.")
            continue
        other = None
        if kind == "actions" and record.get("other_security_id"):
            other = find(record["other_security_id"])
            if other is None:
                reject(
                    record,
                    "unknown_security",
                    f"The other security {record['other_security_id']!r} is not in this dataset.",
                )
                continue
        row = ingest_reference.row(kind, sid, record, other)
        found = by_key.get(_record_key(kind, row)) or by_id.get(row["id"])
        if found is not None:
            if ingest_reference.same_row(kind, found, row):
                repeats += 1
            else:
                reject(
                    record,
                    "duplicate_conflict",
                    f"The dataset has {found['id']} with the same key and other values; "
                    "stored rows are never rewritten.",
                )
            continue
        rows.append(row)
        by_key[_record_key(kind, row)] = by_id[row["id"]] = row
    return rows, letters, repeats


def register_reference(
    db: Session,
    owner: str,
    *,
    dataset_id: str,
    kind: str,
    rows: list[dict],
    settings: dict,
    source: dict,
    steps: list[dict],
    job_id: str,
    validation: dict,
) -> dict:
    """Register ingested action or statement rows as a new version of a user-supplied
    store, reusing its latest bars. No new row registers nothing: the latest version is
    returned with `unchanged` true."""
    dataset = ingestion_target(db, owner, None, dataset_id)
    versions = _versions(db, dataset.id)
    if not versions:
        raise HTTPException(409, "This dataset has no version.")
    _, latest = versions[-1]
    table, model = FILES[kind]
    added = _added_rows(db, dataset.id)
    added[table] = sorted([*added[table], *rows], key=lambda r: r["id"])
    base_sha = latest.meta.get("base_sha256") or latest.sha256
    version_sha = _version_digest(base_sha, added)
    for link, version in reversed(versions):
        if content_sha256(version) == version_sha:
            return {
                "dataset_id": dataset.id,
                "number": link.number,
                "version_id": version.id,
                "sha256": version.sha256,
                "unchanged": True,
            }
    issued = max([dataset.lineage.get("last_version", 0), *(link.number for link, _ in versions)])
    number = issued + 1
    bars_sha = latest.meta["bars"]["sha256"]
    tables = {
        "securities": _rows(db, Security, dataset.id),
        "symbol_history": _rows(db, SymbolHistory, dataset.id),
        "bars": _read(bars_sha, BAR_TYPES),
        "membership": [],
        **added,
    }
    counts = {**(latest.meta.get("rows") or {}), **{k: len(v) for k, v in added.items()}}
    version = DatasetVersion(
        id=str(uuid.uuid4()),
        key=f"store:{dataset.id}",
        version=number,
        sha256=version_sha,
        kind=STORE,
        meta={
            **latest.meta,
            "rows": counts,
            "universes": [DEFAULT_UNIVERSE],
            "source_file": {k: source.get(k) for k in ("sha256", "size", "filename", "url")},
            "ingestion": {"job_id": job_id, "format": settings["format"], "kind": kind},
            "base_sha256": base_sha,
        },
    )
    saved, config_version = quality.saved_config(dataset.lineage)
    checked = _run_rules(
        db, dataset, number, tables, quality.write_config(saved), _schema_step(steps)
    )
    version.quality = {"status": checked["status"], "config_sha256": checked["config_sha256"]}
    result = _store_quality(
        db,
        owner,
        dataset,
        version,
        checked,
        "ingestion",
        validation,
        config_version=config_version,
    )
    code, _ = provenance.code_revision()
    link = DatasetVersionLink(
        dataset_id=dataset.id,
        number=number,
        version_id=version.id,
        lineage={
            "source": source["name"],
            "source_ids": source["ids"],
            "provenance": "user-supplied",
            "schema_version": SCHEMA_VERSION,
            "parents": [],
            "previous": _version_ref(latest),
            "code_revision": code,
            "adjustment": "None: raw records only. Adjusted views are computed on read.",
            "adapter": {"kind": settings["format"], "version": ADAPTER_VERSION},
            "settings": settings,
            "checksum": {
                "source_sha256": source["sha256"],
                "bars_sha256": bars_sha,
                "base_sha256": base_sha,
                "version_sha256": version_sha,
            },
            "ingestion": {"job_id": job_id, "kind": kind},
            "default_universe": _default_universe(),
            "steps": [
                *steps,
                {
                    "step": "store_reference",
                    "table": table,
                    "added": len(rows),
                    "version": number,
                    "reuses_bars_of": _version_ref(latest),
                    "rule": "Rows are added, never rewritten; reads of an earlier version "
                    "leave them out.",
                },
                {"step": "quality", "result_id": result.id, "status": checked["status"]},
            ],
        },
    )
    dataset.lineage = {**dataset.lineage, "last_version": number}
    db.add(version)
    db.add(link)
    for row in rows:
        db.add(model(dataset_id=dataset.id, version=number, **row))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "The dataset changed while this version was registered. Resume the job."
        ) from None
    return {
        "dataset_id": dataset.id,
        "number": number,
        "version_id": version.id,
        "sha256": version_sha,
        "unchanged": False,
        "quality": checked["status"],
    }


# ---------------------------------------------------------------- event and series layers


def _layer_cell(field: str, kind: str, value):
    """A record's value as written to its layer file."""
    if field == "time" and LAYER_TYPES[kind]["time"] == "TIMESTAMP" and isinstance(value, str):
        return value.removesuffix("+00:00")  # naive UTC, microseconds kept
    return value


def _layer_out(field: str, value):
    if value is None:
        return None
    if field == "time" and isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc).isoformat(timespec="microseconds")
    if field == "as_of" and hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def read_layer(
    sha256: str,
    kind: str,
    *,
    security_id: str | None = None,
    series: str | None = None,
    start: str | None = None,
    end: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[list[dict], int]:
    """Rows of a layer file, verified first, in stored order: (rows, rows matched).

    Events filter by security and by time (`start` inclusive, `end` exclusive, ISO
    instants); a series by its id (`series`: an indicator, curve, pair or commodity)."""
    artifacts.read_dataset(sha256)
    types = LAYER_TYPES[kind]
    names = list(types)
    where, params = [], [str(artifacts.dataset_path(sha256))]
    if security_id is not None and "security_id" in types:
        where.append("security_id = ?")
        params.append(security_id)
    if series is not None:
        where.append(f"{ingest_events.SERIES_FIELD[kind]} = ?")
        params.append(series)
    for bound, operator in ((start, ">="), (end, "<")):
        if bound is not None and types.get("time") == "TIMESTAMP":
            moment = timeline.instant(bound).astimezone(timezone.utc).replace(tzinfo=None)
            where.append(f"time {operator} ?")
            params.append(moment)
    clause = f" WHERE {' AND '.join(where)}" if where else ""
    source = "read_parquet(?, file_row_number = true)"
    with duckdb.connect() as db:
        total = db.execute(f"SELECT count(*) FROM {source}{clause}", params).fetchone()[0]
        query = f"SELECT {', '.join(names)} FROM {source}{clause} ORDER BY file_row_number"
        page = list(params)
        if limit is not None:
            query += " LIMIT ? OFFSET ?"
            page += [limit, offset]
        rows = db.execute(query, page).fetchall()
    return [{n: _layer_out(n, v) for n, v in zip(names, row)} for row in rows], total


def _first_received(kind: str, record: dict) -> tuple:
    return tuple(record.get(f) for f in ingest_events.COLUMNS[kind])


def register_layer(
    db: Session,
    owner: str,
    *,
    dataset_id: str,
    kind: str,
    records: list[dict],
    settings: dict,
    source: dict,
    steps: list[dict],
    job_id: str,
    validation: dict,
) -> dict:
    """Register ingested events or series as a new version of a user-supplied store, with
    this kind's layer replaced by `records` and everything else kept.

    A record already in the layer keeps the ingestion time it was first received at, so
    ingesting the same file again registers nothing (`unchanged` true)."""
    dataset = ingestion_target(db, owner, None, dataset_id)
    versions = _versions(db, dataset.id)
    if not versions:
        raise HTTPException(409, "This dataset has no version.")
    _, latest = versions[-1]
    types = LAYER_TYPES[kind]
    previous = _layers(latest).get(kind)
    if previous:
        try:
            stored, _ = read_layer(previous["sha256"], kind)
        except artifacts.ContentNotRetained, artifacts.ContentMismatch:
            stored = []
        first: dict[tuple, str] = {}
        for row in stored:
            first.setdefault(_first_received(kind, row), row["ingested_at"])
        for record in records:
            record["ingested_at"] = first.get(_first_received(kind, record), record["ingested_at"])
    rows = [{f: _layer_cell(f, kind, record.get(f)) for f in types} for record in records]
    data = _parquet(rows, types)
    sha = hashlib.sha256(data).hexdigest()
    layer = {"kind": kind, "sha256": sha, "rows": len(rows), "size": len(data)}
    layers = {**_layers(latest), kind: layer}
    raw = latest.meta.get("layers_base_sha256") or latest.meta.get("base_sha256") or latest.sha256
    base = _with_layers(raw, layers)
    added = _added_rows(db, dataset.id)
    version_sha = _version_digest(base, added)
    for link, version in reversed(versions):
        if content_sha256(version) == version_sha:
            return {
                "dataset_id": dataset.id,
                "number": link.number,
                "version_id": version.id,
                "sha256": version.sha256,
                "unchanged": True,
            }
    ensure_room(db, owner, len(data), sha=sha, exclude_job=job_id)
    issued = max([dataset.lineage.get("last_version", 0), *(link.number for link, _ in versions)])
    number = issued + 1
    counts = {**(latest.meta.get("rows") or {}), kind: len(rows)}
    version = DatasetVersion(
        id=str(uuid.uuid4()),
        key=f"store:{dataset.id}",
        version=number,
        sha256=version_sha,
        kind=STORE,
        meta={
            **latest.meta,
            "rows": counts,
            "layers": layers,
            "layers_base_sha256": raw,
            "base_sha256": base,
            "source_file": {k: source.get(k) for k in ("sha256", "size", "filename", "url")},
            "ingestion": {"job_id": job_id, "format": settings["format"], "kind": kind},
        },
    )
    tables = {
        "securities": _rows(db, Security, dataset.id),
        "symbol_history": _rows(db, SymbolHistory, dataset.id),
        "bars": _read(latest.meta["bars"]["sha256"], BAR_TYPES),
        "membership": [],
        **added,
    }
    saved, config_version = quality.saved_config(dataset.lineage)
    checked = _run_rules(
        db, dataset, number, tables, quality.write_config(saved), _schema_step(steps)
    )
    version.quality = {"status": checked["status"], "config_sha256": checked["config_sha256"]}
    result = _store_quality(
        db,
        owner,
        dataset,
        version,
        checked,
        "ingestion",
        validation,
        config_version=config_version,
    )
    code, _ = provenance.code_revision()
    link = DatasetVersionLink(
        dataset_id=dataset.id,
        number=number,
        version_id=version.id,
        lineage={
            "source": source["name"],
            "source_ids": source["ids"],
            "provenance": "user-supplied",
            "schema_version": SCHEMA_VERSION,
            "parents": [],
            "previous": _version_ref(latest),
            "code_revision": code,
            "adjustment": "None: raw records only.",
            "adapter": {"kind": settings["format"], "version": ADAPTER_VERSION},
            "settings": settings,
            "checksum": {
                "source_sha256": source["sha256"],
                "layer_sha256": sha,
                "base_sha256": base,
                "version_sha256": version_sha,
            },
            "ingestion": {"job_id": job_id, "kind": kind},
            "default_universe": _default_universe(),
            "steps": [
                *steps,
                {
                    "step": "store_layer",
                    "layer": kind,
                    "rows": len(rows),
                    "sha256": sha,
                    "replaces": previous["sha256"] if previous else None,
                    "reuses_bars_of": _version_ref(latest),
                    "rule": "The layer is replaced as a whole; other layers, the bars and "
                    "added rows are kept. An earlier version keeps its own layer file.",
                },
                {"step": "quality", "result_id": result.id, "status": checked["status"]},
            ],
        },
    )
    dataset.lineage = {**dataset.lineage, "last_version": number}
    with blob_store.BLOBS.guard():
        blob_store.BLOBS.put(data)
        db.add(version)
        db.add(link)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            collect(db, {sha})  # unless a committed version shares it
            raise HTTPException(
                409, "The dataset changed while this version was registered. Resume the job."
            ) from None
    return {
        "dataset_id": dataset.id,
        "number": number,
        "version_id": version.id,
        "sha256": version_sha,
        "unchanged": False,
        "quality": checked["status"],
    }


def layer_view(
    db: Session,
    owner: str,
    dataset_id: str,
    kind: str,
    *,
    version: int | None = None,
    security_id: str | None = None,
    series: str | None = None,
    start: str | None = None,
    end: str | None = None,
    as_of: str | None = None,
    limit: int = 500,
    offset: int = 0,
) -> dict:
    """A store version's layer rows, filtered; a series layer as of an instant (the
    latest revision of each fact published by then)."""
    dataset = _owned(db, owner, dataset_id, STORE)
    versions = _versions(db, dataset.id)
    if not versions:
        raise HTTPException(404, "This dataset has no version.")
    chosen = (
        versions[-1]
        if version is None
        else next((pair for pair in versions if pair[0].number == version), None)
    )
    if chosen is None:
        raise HTTPException(404, f"Version {version} not found.")
    link, found = chosen
    layer = _layers(found).get(kind)
    if layer is None:
        raise HTTPException(404, f"Version {link.number} keeps no {kind}.")
    if (as_of is not None or series is not None) and kind not in ingest_events.SERIES:
        raise HTTPException(422, "as_of and series apply to series layers; filter events by time.")
    if kind in ingest_events.SERIES and (security_id, start, end) != (None, None, None):
        raise HTTPException(
            422, "security_id, start and end apply to events; read a series with as_of."
        )
    try:
        if as_of is not None:
            rows, _ = read_layer(layer["sha256"], kind, series=series)
            try:
                rows = ingest_events.as_of(kind, rows, as_of)
            except ValueError as error:
                raise HTTPException(422, str(error)) from None
            total, rows = len(rows), rows[offset : offset + limit]
        else:
            rows, total = read_layer(
                layer["sha256"],
                kind,
                security_id=security_id,
                series=series,
                start=start,
                end=end,
                limit=limit,
                offset=offset,
            )
    except (artifacts.ContentNotRetained, artifacts.ContentMismatch) as error:
        raise HTTPException(409, str(error)) from None
    except ValueError as error:
        raise HTTPException(422, f"A time bound is not an ISO date or time: {error}") from None
    return _labelled(
        dataset,
        {
            "dataset_id": dataset.id,
            "number": link.number,
            "kind": kind,
            "layer": layer,
            "as_of": as_of,
            "total": total,
            "offset": offset,
            "rows": rows,
        },
    )


# ---------------------------------------------------------------- usage and quotas (M5)


def is_guest(owner: str) -> bool:
    """Guests own data through the signed guest cookie (api/dependencies.owner)."""
    return owner.startswith("guest:")


def quota(owner: str) -> int:
    """The bytes an owner may retain: datasets, snapshots, staged ingestion files and
    stored market simulations."""
    name, default = (
        (GUEST_QUOTA_ENV, DEFAULT_GUEST_QUOTA)
        if is_guest(owner)
        else (
            QUOTA_ENV,
            DEFAULT_QUOTA,
        )
    )
    try:
        return max(0, int(os.getenv(name, str(default))))
    except ValueError:
        return default


def _blobs_of(version: DatasetVersion) -> list[tuple[str, int]]:
    """Every content-addressed file a version keeps, with its size: the bars or snapshot
    file, each layer's file and the bars' receipts. Collection, quotas, restores and backups use this;
    the bars diff uses `_blob_of`."""
    kept = _receipts(version) if version.kind == STORE else None
    found = [
        _blob_of(version),
        *((layer["sha256"], int(layer.get("size") or 0)) for layer in _layers(version).values()),
        *([(kept["sha256"], int(kept.get("size") or 0))] if kept else []),
    ]
    return [(sha, size) for sha, size in found if sha]


def _layers(version: DatasetVersion) -> dict[str, dict]:
    """A store version's layers of intraday events and macro series, by kind."""
    return dict((version.meta or {}).get("layers") or {})


def _blob_of(version: DatasetVersion) -> tuple[str | None, int]:
    """The bars or snapshot file a version keeps, and its size (not its layers')."""
    meta = version.meta or {}
    if version.kind == STORE:
        bars = meta.get("bars") if isinstance(meta.get("bars"), dict) else {}
        return bars.get("sha256"), int(bars.get("size") or 0)
    if version.kind == SNAPSHOT:
        return version.sha256, int(meta.get("size") or 0)
    return None, 0


def ingestion_jobs(db: Session, owner: str) -> list[Artifact]:
    return db.exec(
        select(Artifact)
        .where(Artifact.owner == owner, Artifact.kind == INGESTION_JOB)
        .order_by(Artifact.created_at.desc())
    ).all()


def _owner_blobs(db: Session, owner: str) -> dict[str, int]:
    versions = db.exec(
        select(DatasetVersion)
        .join(DatasetVersionLink, DatasetVersionLink.version_id == DatasetVersion.id)
        .join(Dataset, Dataset.id == DatasetVersionLink.dataset_id)
        .where(Dataset.owner == owner)
    ).all()
    blobs: dict[str, int] = {}
    for version in versions:
        blobs.update(_blobs_of(version))
    return blobs


def _owner_results(db: Session, owner: str, kind: str) -> tuple[dict[str, int], int]:
    """The owner's stored results of one kind (market simulations, stream runs), each
    distinct file once, and their count."""
    rows = db.exec(
        select(Artifact.sha256, Artifact.size).where(Artifact.owner == owner, Artifact.kind == kind)
    ).all()
    return {sha: int(size or 0) for sha, size in rows}, len(rows)


def usage(db: Session, owner: str, exclude_job: str | None = None) -> dict:
    """Retained bytes, each blob counted once, plus staged ingestion files, stored
    market simulations and stored stream runs (each result file counted once)."""
    blobs = _owner_blobs(db, owner)
    results, simulations = _owner_results(db, owner, SIMULATION)
    runs, stream_runs = _owner_results(db, owner, STREAM_RUN)
    staging = sum(
        blob_store.SCRATCH.size(job.id)
        for job in ingestion_jobs(db, owner)
        if job.id != exclude_job
    )
    counts = dict(
        db.exec(
            select(Dataset.kind, func.count()).where(Dataset.owner == owner).group_by(Dataset.kind)
        ).all()
    )
    stored = sum(blobs.values())
    simulated = sum(results.values())
    streamed = sum(runs.values())
    used = stored + staging + simulated + streamed
    cap = quota(owner)
    return {
        "datasets": stored,
        "staging": staging,
        "simulations": simulated,
        "streams": streamed,
        "used": used,
        "cap": cap,
        "free": max(0, cap - used),
        "blobs": len(blobs),
        "stores": counts.get(STORE, 0),
        "snapshots": counts.get(SNAPSHOT, 0),
        "simulation_count": simulations,
        "stream_run_count": stream_runs,
        # Dataset blobs, simulation results and stream runs live in different stores; a
        # digest names one file whichever it is.
        "_hashes": {**blobs, **results, **runs},
    }


def _megabytes(size: int) -> str:
    return f"{size / 1024**2:.1f} MB"


def ensure_room(
    db: Session, owner: str, size: int, *, sha: str | None = None, exclude_job: str | None = None
) -> None:
    """Refuse (409) bytes that would take the owner past its quota.

    A blob the owner already keeps costs nothing more."""
    current = usage(db, owner, exclude_job)
    if sha is not None and sha in current["_hashes"]:
        return
    if current["used"] + size > current["cap"]:
        raise HTTPException(
            409,
            f"This owner's data uses {_megabytes(current['used'])} of its "
            f"{_megabytes(current['cap'])} quota, and {_megabytes(size)} more does not fit. "
            "Delete datasets, versions, ingestion jobs, market simulations or stream runs to "
            "make room.",
        )


# ---------------------------------------------------------------- deletion and collection (M5)


def references(db: Session, owner: str, dataset: Dataset, version_ids: set[str]) -> list[str]:
    """What still reads these versions of `dataset`: research runs, risk portfolios and
    datasets derived from them. Read in Python: JSON queries differ between databases."""
    found = []
    runs = db.exec(
        select(ResearchRun.id, ResearchRun.spec, ResearchRun.provenance).where(
            ResearchRun.owner == owner
        )
    ).all()
    for run_id, spec, prov in runs:
        pin = (spec or {}).get("dataset_version") or {}
        read = (prov or {}).get("dataset") or {}
        store = {**(read.get("store") or {}), **(pin.get("store") or {})}
        if (
            pin.get("id") in version_ids
            or read.get("version_id") in version_ids
            or dataset.id in (store.get("dataset_id"), store.get("snapshot_dataset_id"))
        ):
            found.append(f"research run {run_id}")
    portfolios = db.exec(
        select(Portfolio.id).where(
            Portfolio.owner == owner,
            or_(Portfolio.dataset_id == dataset.id, Portfolio.dataset_version_id.in_(version_ids)),
        )
    ).all()
    found += [f"risk portfolio {pid}" for pid in portfolios]
    children = db.exec(
        select(Dataset, DatasetVersionLink)
        .join(DatasetVersionLink, DatasetVersionLink.dataset_id == Dataset.id)
        .where(Dataset.owner == owner, Dataset.id != dataset.id)
    ).all()
    for child, link in children:
        parents = (link.lineage or {}).get("parents") or []
        if any(p.get("version_id") in version_ids for p in parents):
            found.append(f"dataset {child.name!r} ({child.id})")
    return sorted(set(found))


def _refuse_if_referenced(db: Session, owner: str, dataset: Dataset, ids: set[str], what: str):
    found = references(db, owner, dataset, ids)
    if found:
        more = f" and {len(found) - 5} more" if len(found) > 5 else ""
        raise HTTPException(
            409,
            f"{what} cannot be deleted: it is used by {', '.join(found[:5])}{more}. "
            "Delete those first.",
        )


def _blob_referenced(db: Session, sha: str) -> bool:
    """Whether any dataset version, of any owner or kind, still names this blob."""
    if db.exec(select(DatasetVersion.id).where(DatasetVersion.sha256 == sha)).first():
        return True
    metas = db.exec(
        select(DatasetVersion).where(cast(DatasetVersion.meta, String).contains(sha))
    ).all()
    return any(sha in dict(_blobs_of(version)) for version in metas)


def collect(db: Session, candidates: set[str]) -> dict:
    """Delete the candidate blobs no version names any longer; keep shared ones."""
    deleted, kept = [], []
    with blob_store.BLOBS.guard():
        for sha in sorted(c for c in candidates if c):
            if _blob_referenced(db, sha):
                kept.append(sha)
            elif blob_store.BLOBS.delete(sha):
                deleted.append(sha)
    if deleted:
        log.info("collected %d dataset blob(s); kept %d shared", len(deleted), len(kept))
    return {"deleted": deleted, "kept": kept}


def delete_dataset(db: Session, owner: str, dataset_id: str) -> dict:
    """Delete a dataset, all its versions, rows and quality results, then its unshared blobs.

    Refused (409) while a research run, a risk portfolio or a derived dataset uses it."""
    dataset = _owned(db, owner, dataset_id)
    versions = _versions(db, dataset.id)
    _refuse_if_referenced(db, owner, dataset, {v.id for _, v in versions}, "This dataset")
    candidates = {sha for _, version in versions for sha, _ in _blobs_of(version)}
    for _, model in REFERENCE:
        for row in db.exec(select(model).where(model.dataset_id == dataset.id)).all():
            db.delete(row)
    for row in db.exec(
        select(DataQualityResult).where(DataQualityResult.dataset_id == dataset.id)
    ).all():
        db.delete(row)
    for row in _restores(db, dataset.id):
        db.delete(row)
    for link, version in versions:
        db.delete(link)
        db.delete(version)
    db.delete(dataset)
    db.commit()
    return {"dataset_id": dataset_id, "versions": len(versions), **collect(db, candidates)}


def delete_version(db: Session, owner: str, dataset_id: str, number: int) -> dict:
    """Delete one version of a dataset that has others, then its unshared blob.

    The store's securities and ticker intervals stay: they are shared by its versions.
    The actions and statements a version added go with it; such a version can only be
    deleted once no later version includes them (409 otherwise)."""
    dataset = _owned(db, owner, dataset_id)
    version = _version(db, dataset, number)
    if len(_versions(db, dataset.id)) == 1:
        raise HTTPException(409, "This is the dataset's only version: delete the dataset instead.")
    _refuse_if_referenced(db, owner, dataset, {version.id}, f"Version {number}")
    introduced = [
        row
        for model in VERSIONED
        for row in db.exec(
            select(model).where(model.dataset_id == dataset.id, model.version == number)
        ).all()
    ]
    later = max(link.number for link, _ in _versions(db, dataset.id))
    if introduced and number != later:
        raise HTTPException(
            409,
            f"Version {number} added actions or statements that later versions include: "
            "delete the later versions first.",
        )
    for row in introduced:
        db.delete(row)
    for row in db.exec(
        select(DataQualityResult).where(DataQualityResult.version_id == version.id)
    ).all():
        db.delete(row)
    db.delete(db.get(DatasetVersionLink, (dataset.id, number)))
    candidates = {sha for sha, _ in _blobs_of(version)}
    db.delete(version)
    db.commit()
    return {"dataset_id": dataset_id, "number": number, **collect(db, candidates)}


# ---------------------------------------------------------------- the simulator's bars (M5)
#
# Gap analysis risk 5: the simulator kept imported bars in its own table, TradingDataset.
# New runs keep them in the content-addressed dataset store instead, registered as a
# `trading_bars` dataset version. The run's `dataset_id` was always the SHA-256 of
# json.dumps(bars, sort_keys=True), which is exactly the blob's address, so stored runs
# need no change. A run stored before M5 still reads its TradingDataset row.


def keep_trading_bars(db: Session, symbol: str, bars: list[dict]) -> str:
    """Keep a simulator run's imported bars and return their id (their SHA-256)."""
    data = json.dumps(bars, sort_keys=True).encode()
    sha = hashlib.sha256(data).hexdigest()
    key = f"trading:{symbol}"
    with blob_store.BLOBS.guard():
        blob_store.BLOBS.put(data)
        for _ in range(5):
            if db.exec(
                select(DatasetVersion.id).where(
                    DatasetVersion.key == key, DatasetVersion.sha256 == sha
                )
            ).first():
                return sha
            latest = (
                db.exec(
                    select(func.max(DatasetVersion.version)).where(DatasetVersion.key == key)
                ).one()
                or 0
            )
            db.add(
                DatasetVersion(
                    id=str(uuid.uuid4()),
                    key=key,
                    version=latest + 1,
                    sha256=sha,
                    kind=TRADING,
                    meta={
                        "label": f"{symbol} · imported OHLCV for the trading simulator",
                        "source": "Locally imported OHLCV (DATA_DIR); prices used as supplied",
                        "symbol": symbol,
                        "format": "json",
                        "bars": len(bars),
                        "size": len(data),
                        "start": bars[0]["time"] if bars else None,
                        "end": bars[-1]["time"] if bars else None,
                    },
                )
            )
            try:
                db.commit()
                return sha
            except IntegrityError:
                db.rollback()
    raise HTTPException(503, "Could not register the run's data. Try again.")


def trading_bars(db: Session, dataset_id: str) -> list | None:
    """A simulator run's imported bars: the verified blob, else the TradingDataset row a
    run stored before M5 kept them in, else None."""
    try:
        return json.loads(blob_store.BLOBS.get(dataset_id))
    except artifacts.ContentNotRetained:
        pass
    except artifacts.ContentMismatch as error:
        log.warning("%s", error)
    except ValueError:
        pass  # not a SHA-256: a row id only
    row = db.get(TradingDataset, dataset_id)
    return row.bars if row else None


# ---------------------------------------------------------------- restore (item 4)


def _restores(db: Session, dataset_id: str) -> list[DatasetRestore]:
    return list(
        db.exec(
            select(DatasetRestore)
            .where(DatasetRestore.dataset_id == dataset_id)
            .order_by(DatasetRestore.created_at.desc(), DatasetRestore.number.desc())
        ).all()
    )


def _restore_view(row: DatasetRestore) -> dict:
    return {
        "id": row.id,
        "number": row.number,
        "version_id": row.version_id,
        "from_number": row.from_number,
        "from_version_id": row.from_version_id,
        "content_sha256": row.content_sha256,
        "actor": row.actor,
        "reason": row.reason,
        "created_at": row.created_at,
    }


# Lineage a restored version takes from its source: where the content came from.
RESTORED_LINEAGE = (
    "source",
    "source_ids",
    "provenance",
    "schema_version",
    "parents",
    "adjustment",
    "adapter",
    "settings",
    "default_universe",
)


def restore_version(
    db: Session, owner: str, dataset_id: str, number: int, reason: str = ""
) -> dict:
    """Register version `number`'s content as a new version of the store, with an audit
    row. Nothing existing changes. 404 for another owner's dataset or a missing version;
    409 when there is nothing to restore or the content cannot be restored."""
    dataset = _owned(db, owner, dataset_id)
    source = _version(db, dataset, number)
    if dataset.kind != STORE:
        raise HTTPException(409, "Only a data store's versions can be restored.")
    versions = _versions(db, dataset.id)
    latest_link, latest = versions[-1]
    if latest_link.number == number:
        raise HTTPException(
            409, f"Version {number} is the latest version: there is nothing to restore."
        )
    content = content_sha256(source)
    if content_sha256(latest) == content:
        raise HTTPException(
            409,
            f"The latest version ({latest_link.number}) already holds the content of "
            f"version {number}: there is nothing to restore.",
        )
    # Rows a later version added apply to every version after it, so a new version could
    # not leave them out (rows are never rewritten or copied).
    for model in VERSIONED:
        later = db.exec(
            select(model.id).where(model.dataset_id == dataset.id, model.version > number)
        ).first()
        if later is not None:
            raise HTTPException(
                409,
                f"Later versions added actions or statements to this store, and a restored "
                f"version cannot leave them out. Version {number} cannot be restored; "
                "delete the later versions that added them first.",
            )
    source_link = db.get(DatasetVersionLink, (dataset.id, number))
    blob, _ = _blob_of(source)
    issued = max([dataset.lineage.get("last_version", 0), *(link.number for link, _ in versions)])
    restored = issued + 1
    now = _now()
    audit_id = str(uuid.uuid4())
    origin_ref = {
        "number": number,
        "version_id": source.id,
        "sha256": source.sha256,
        "content_sha256": content,
    }
    version_sha = provenance.digest(
        {"schema_version": SCHEMA_VERSION, "restore_of": content, "number": restored}
    )
    version = DatasetVersion(
        id=str(uuid.uuid4()),
        key=source.key,
        version=restored,
        sha256=version_sha,
        kind=source.kind,
        meta={
            **source.meta,
            "base_sha256": source.meta.get("base_sha256") or content,
            "content_sha256": content,
            "restored_from": origin_ref,
        },
        quality=dict(source.quality or {}),
        created_at=now,
    )
    inherited = {k: v for k, v in (source_link.lineage or {}).items() if k in RESTORED_LINEAGE}
    code, _ = provenance.code_revision()
    link = DatasetVersionLink(
        dataset_id=dataset.id,
        number=restored,
        version_id=version.id,
        created_at=now,
        lineage={
            **inherited,
            "previous": _version_ref(latest),
            "code_revision": code,
            "checksum": {
                **((source_link.lineage or {}).get("checksum") or {}),
                "version_sha256": version_sha,
                "content_sha256": content,
            },
            "restored_from": origin_ref,
            "restore": {"id": audit_id, "actor": owner, "at": now, "reason": reason},
            "steps": [
                {
                    "step": "restore",
                    "from": origin_ref,
                    "bars_sha256": blob,
                    "rule": "A restore registers the earlier content as a new version; "
                    "no version is rewritten.",
                },
                {
                    "step": "quality",
                    "copied_from": number,
                    "status": (source.quality or {}).get("status"),
                },
            ],
        },
    )
    audit = DatasetRestore(
        id=audit_id,
        dataset_id=dataset.id,
        owner=owner,
        actor=owner,
        number=restored,
        version_id=version.id,
        from_number=number,
        from_version_id=source.id,
        content_sha256=content,
        reason=reason,
        created_at=now,
    )
    dataset.lineage = {**dataset.lineage, "last_version": restored}
    with blob_store.BLOBS.guard():
        # The restored version names its source's blobs (bars and any layers): verify
        # they are still retained and intact, under the guard, so collection cannot
        # remove them before the commit.
        for kept, _ in _blobs_of(source):
            try:
                blob_store.BLOBS.get(kept)
            except (artifacts.ContentNotRetained, artifacts.ContentMismatch) as error:
                raise HTTPException(409, f"Version {number} cannot be restored: {error}") from None
        db.add(version)
        db.add(link)
        db.add(audit)
        db.add(dataset)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                409, "The dataset changed while it was restored. Try again."
            ) from None
    return {
        "dataset_id": dataset.id,
        "number": restored,
        "version_id": version.id,
        "sha256": version_sha,
        "content_sha256": content,
        "restored_from": origin_ref,
        "restore": _restore_view(audit),
    }
