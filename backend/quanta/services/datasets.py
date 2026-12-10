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
"""

from __future__ import annotations

import json
import tempfile
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import duckdb
from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from quanta.db.models import (
    CorporateAction,
    DataQualityResult,
    Dataset,
    DatasetVersion,
    DatasetVersionLink,
    PitObservation,
    Security,
    SymbolHistory,
    UniverseMembership,
)
from quanta.domain.data import corporate_actions, fixtures, pit, quality, timeline
from quanta.domain.data import universe as identity
from quanta.domain.research import provenance
from quanta.services import artifacts

SCHEMA_VERSION = 1
STORE, SNAPSHOT = "security_store", "universe_snapshot"
# Per owner and kind. Snapshots have their own budget because a run on a new instant or
# view makes one: research runs must never use up the room fixtures need. Nothing
# deletes datasets yet (M5), so an owner at a limit stays there.
MAX_DATASETS = 50
MAX_SNAPSHOTS = 200
LIMITS = {STORE: MAX_DATASETS, SNAPSHOT: MAX_SNAPSHOTS}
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
REFERENCE = (
    ("securities", Security),
    ("symbol_history", SymbolHistory),
    ("actions", CorporateAction),
    ("observations", PitObservation),
    ("membership", UniverseMembership),
)
TABLES = ("securities", "symbol_history", "bars", "actions", "observations", "membership")
LIST_LABEL = "Synthetic datasets are labelled one by one: not market data and not historical."


def _id():
    return Field(min_length=1, max_length=80)


class FixtureCreate(BaseModel):
    seed: int = Field(fixtures.SEED, ge=0, le=2**32 - 1)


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


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def _labelled(dataset: Dataset, body: dict) -> dict:
    return {**body, "synthetic": dataset.synthetic, "label": dataset.label}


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
    results = db.exec(
        select(DataQualityResult)
        .where(DataQualityResult.dataset_id == dataset.id)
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
                }
                for link, version in versions
            ],
            "quality": [
                {"id": r.id, "status": r.status, "trigger": r.trigger, "created_at": r.created_at}
                for r in results
            ],
        },
    )


def _summary(db: Session, dataset: Dataset) -> dict:
    versions = _versions(db, dataset.id)
    latest = versions[-1][1] if versions else None
    return _labelled(
        dataset,
        {
            "id": dataset.id,
            "name": dataset.name,
            "kind": dataset.kind,
            "created_at": dataset.created_at,
            "version": _version_ref(latest) if latest else None,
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


def _rows(db: Session, model, dataset_id: str, **where) -> list[dict]:
    query = select(model).where(model.dataset_id == dataset_id)
    for column, value in where.items():
        query = query.where(getattr(model, column) == value)
    rows = [r.model_dump(exclude={"dataset_id"}) for r in db.exec(query).all()]
    if model is Security:
        rows = [{"security_id": r.pop("id"), **r} for r in rows]
    return rows


def _tables(db: Session, dataset: Dataset, version: DatasetVersion) -> dict:
    tables = {name: _rows(db, model, dataset.id) for name, model in REFERENCE}
    tables["bars"] = _read(version.meta["bars"]["sha256"], BAR_TYPES)
    return tables


# ---------------------------------------------------------------- registration


def _check(tables: dict) -> None:
    missing = [name for name in TABLES if name not in tables]
    if missing:
        raise ValueError(f"A store needs the tables {', '.join(missing)}.")
    for action in tables["actions"]:
        if action["type"] in corporate_actions.DEFERRED:
            raise ValueError(
                f"{action['type']} actions are not supported yet (docs/DATA_LAB.md, limits)."
            )
        if action["type"] not in corporate_actions.TYPES:
            raise ValueError(f"Unknown corporate action type {action['type']!r}.")


def _reference_row(model, dataset_id: str, row: dict):
    if model is Security:
        row = {**row, "id": row["security_id"]}
        row.pop("security_id")
    return model(dataset_id=dataset_id, **row)


def _store_quality(
    db: Session, owner: str, dataset: Dataset, version: DatasetVersion, result: dict, trigger: str
) -> DataQualityResult:
    row = DataQualityResult(
        id=str(uuid.uuid4()),
        owner=owner,
        dataset_id=dataset.id,
        version_id=version.id,
        trigger=trigger,
        status=result["status"],
        config=result["config"],
        config_sha256=result["config_sha256"],
        results={"rules": result["rules"], "rows": result["rows"]},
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
    bars_sha = artifacts.keep_dataset(bars_bytes)
    reference = {name: tables[name] for name, _ in REFERENCE}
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
            "rows": {name: len(tables[name]) for name in TABLES},
            "start": sessions[0] if sessions else None,
            "end": sessions[-1] if sessions else None,
            "universes": identity.universes(tables["membership"]),
        },
    )
    checked = quality.evaluate(tables)
    version.quality = {"status": checked["status"], "config_sha256": checked["config_sha256"]}
    result = _store_quality(db, owner, dataset, version, checked, "registration")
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
                    "rows": {name: len(tables[name]) for name in TABLES},
                },
                {"step": "quality", "result_id": result.id, "status": checked["status"]},
            ],
        },
    )
    db.add(dataset)
    db.add(version)
    db.add(link)
    for table, model in REFERENCE:
        for row in tables[table]:
            db.add(_reference_row(model, dataset.id, row))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise
    db.refresh(dataset)
    return _detail(db, dataset)


def create_fixture(db: Session, owner: str, payload: FixtureCreate) -> tuple[dict, bool]:
    """Load the synthetic fixture for `owner`, once per seed: (detail, created)."""
    name = f"{fixtures.NAME} · seed {payload.seed}"
    existing = _named(db, owner, name)
    if existing is not None:
        return _detail(db, existing), False
    fixture = fixtures.synthetic_equities(payload.seed)
    try:
        detail = register_store(
            db,
            owner,
            fixture.tables,
            name=name,
            settings={"fixture": fixtures.NAME, "seed": payload.seed},
            source_ids=[f"quanta-fixture:{fixtures.NAME}:seed={payload.seed}"],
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


def _delistings(db: Session, dataset_id: str, at: datetime) -> dict[str, str]:
    actions = _rows(db, CorporateAction, dataset_id, type="delisting")
    return {a["security_id"]: a["ex_date"] for a in corporate_actions.visible_actions(actions, at)}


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
                "delisted_on": delisted.get(sid),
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
) -> dict:
    """One security's bars under a view, as computable at `as_of`; raw data untouched."""
    dataset = _owned(db, owner, dataset_id, STORE)
    if db.get(Security, (dataset_id, security_id)) is None:
        raise HTTPException(404, "Security not found.")
    at = _instant(as_of)
    version = _latest(db, dataset)
    bars = _read(version.meta["bars"]["sha256"], BAR_TYPES, security_id)
    actions = _rows(db, CorporateAction, dataset_id, security_id=security_id)
    try:
        adjusted = corporate_actions.adjust(bars, actions, view, at)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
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
            "bars": adjusted["bars"],
        },
    )


def _members(db: Session, dataset: Dataset, name: str, at: datetime) -> list[str]:
    events = _rows(db, UniverseMembership, dataset.id, universe=name)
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


# ---------------------------------------------------------------- quality


def run_quality(
    db: Session, owner: str, dataset_id: str, config: quality.QualityConfig | None = None
) -> dict:
    """Run the quality rules on a store's latest version and store the result."""
    dataset = _owned(db, owner, dataset_id, STORE)
    version = _latest(db, dataset)
    result = quality.evaluate(_tables(db, dataset, version), config)
    row = _store_quality(db, owner, dataset, version, result, "request")
    db.commit()
    db.refresh(row)
    return _quality_view(row, dataset)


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


def _snapshot_name(store: Dataset, name: str, at: datetime, view: str) -> str:
    return f"{name} as of {timeline.iso(at)} · {view} · from {store.id}"


def snapshot(
    db: Session, owner: str, dataset_id: str, name: str, payload: SnapshotCreate
) -> tuple[dict, bool]:
    """Materialize a universe as of an instant under a view, as a new dataset version.

    Idempotent per (store, universe, instant, view): the same request returns the same
    snapshot. Returns (detail, created)."""
    store = _owned(db, owner, dataset_id, STORE)
    at = _instant(payload.as_of)
    title = _snapshot_name(store, name, at, payload.view)
    existing = _named(db, owner, title)
    if existing is not None:
        return _detail(db, existing), False
    ids = _members(db, store, name, at)
    if not ids:
        raise HTTPException(422, f"{name} has no members as of {timeline.iso(at)}.")
    _capacity(db, owner, SNAPSHOT)
    parent = _latest(db, store)
    bars = defaultdict(list)
    for bar in _read(parent.meta["bars"]["sha256"], BAR_TYPES):
        bars[bar["security_id"]].append(bar)
    actions = defaultdict(list)
    for action in _rows(db, CorporateAction, store.id):
        actions[action["security_id"]].append(action)
    history = _rows(db, SymbolHistory, store.id)
    rows, members, applied = [], [], {}
    for sid in ids:
        try:
            adjusted = corporate_actions.adjust(bars[sid], actions[sid], payload.view, at)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        ticker = identity.ticker_on(history, sid, at)
        rows += [{"security_id": sid, "ticker": ticker, **b} for b in adjusted["bars"]]
        applied[sid] = adjusted["applied_actions"]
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
    sha = artifacts.keep_dataset(data)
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
                },
                {"step": "materialize", "format": "parquet", "sha256": sha, "rows": len(rows)},
            ],
        },
    )
    db.add(dataset)
    db.add(version)
    db.add(link)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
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
    prefix = "Synthetic fixture (not historical) · " if meta.get("synthetic") else ""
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
