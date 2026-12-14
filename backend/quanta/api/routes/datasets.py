"""Data lab API: owner-scoped datasets, point-in-time reads and quality checks (M4);
ingestion jobs, version diffs, deletion and quotas (M5). An ingestion, started or
resumed, runs as a queued lab job (labs item 9): the request answers with the job's
record when it ends within `wait` seconds, as before, and otherwise with the lab job
(202; GET /api/v1/labs/jobs/{id}, or the record's `job`).

Every response about synthetic data carries `synthetic: true` and a label saying it is
not historical; user-supplied data carries `origin: user_supplied` and its own label,
never "historical, verified" (docs/DATA_LAB.md).
"""

from __future__ import annotations

import json
from typing import Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlmodel import Session

from quanta.api.dependencies import key, owner
from quanta.api.routes.lab_jobs import IdempotencyKey, Wait
from quanta.core import auth
from quanta.core.limits import limiter
from quanta.db.models import User
from quanta.db.session import get_session
from quanta.domain.data.quality import QualityConfig
from quanta.services import adapters, dataset_diff, ingestion, labjobs
from quanta.services import datasets as service

router = APIRouter(prefix="/api/v1/data", tags=["Data lab"])

AsOf = Query(
    None,
    max_length=40,
    description="A date (end of that day, UTC) or an ISO-8601 time with a time zone; default now.",
)


def _limit(request: Request, user: User | None):
    # Loading a fixture, materializing a snapshot, ingesting or deleting writes rows and files.
    limiter.check(key(request, "data", user), maximum=20, seconds=60)


@router.post("/datasets/fixtures", status_code=201)
def load_fixture(
    request: Request,
    response: Response,
    payload: service.FixtureCreate | None = None,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Load the synthetic fixture (201), or return the one already loaded for this seed (200)."""
    _limit(request, user)
    detail, created = service.create_fixture(db, account, payload or service.FixtureCreate())
    if not created:
        response.status_code = 200
    return detail


@router.get("/datasets")
def datasets(account: str = Depends(owner), db: Session = Depends(get_session)):
    return service.list_datasets(db, account)


@router.get("/datasets/{dataset_id}")
def dataset(dataset_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """A dataset with its versions, their lineage and its recent quality results."""
    return service.get_dataset(db, account, dataset_id)


@router.get("/datasets/{dataset_id}/securities")
def securities(
    dataset_id: str,
    as_of: str | None = AsOf,
    ticker: str | None = Query(None, max_length=40),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """The security master as of an instant, delisted securities included; `ticker`
    resolves a ticker to the security it named on that day."""
    return service.securities(db, account, dataset_id, as_of, ticker)


@router.get("/datasets/{dataset_id}/securities/{security_id}/series")
def series(
    dataset_id: str,
    security_id: str,
    view: service.View = "raw",
    as_of: str | None = AsOf,
    version: int | None = Query(None, ge=1, description="A version number; the latest by default."),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Bars under `view` (raw, split_adjusted, dividend_adjusted, total_return), computed
    on read from the raw records known at `as_of`, with the methodology and action ids."""
    return service.series(db, account, dataset_id, security_id, view, as_of, version)


@router.get("/datasets/{dataset_id}/universes/{universe}")
def universe(
    dataset_id: str,
    universe: str,
    as_of: str | None = AsOf,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    return service.universe(db, account, dataset_id, universe, as_of)


@router.post("/datasets/{dataset_id}/universes/{universe}/snapshots", status_code=201)
def snapshot(
    dataset_id: str,
    universe: str,
    payload: service.SnapshotCreate,
    request: Request,
    response: Response,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Materialize the universe as of an instant under a view as a new dataset (201),
    or return the one already made for the same request (200)."""
    _limit(request, user)
    detail, created = service.snapshot(db, account, dataset_id, universe, payload)
    if not created:
        response.status_code = 200
    return detail


@router.get("/datasets/{dataset_id}/observations")
def observations(
    dataset_id: str,
    as_of: str | None = AsOf,
    security_id: str | None = Query(None, max_length=80),
    field: str | None = Query(None, max_length=40),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """The latest revision of each fact published by `as_of`, never a later one."""
    return service.observations(db, account, dataset_id, as_of, security_id, field)


@router.get("/datasets/{dataset_id}/layers/{kind}")
def layer(
    dataset_id: str,
    kind: Literal["trades", "quotes", "book", "indicators", "rates", "fx", "commodities"],
    version: int | None = Query(None, ge=1),
    security_id: str | None = Query(None, max_length=80),
    series: str | None = Query(
        None, max_length=40, description="Indicator, curve, pair (EUR/USD) or commodity."
    ),
    start: str | None = Query(None, max_length=40, description="Events from (inclusive)."),
    end: str | None = Query(None, max_length=40, description="Events until (exclusive)."),
    as_of: str | None = Query(None, max_length=40, description="Series layers."),
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """A store version's layer of trades, quotes, book levels, indicators, rates, FX or
    commodities. Events filter by security and time; series by their id, and `as_of`
    gives the latest revision of each fact published by then."""
    return service.layer_view(
        db,
        account,
        dataset_id,
        kind,
        version=version,
        security_id=security_id,
        series=series,
        start=start,
        end=end,
        as_of=as_of,
        limit=limit,
        offset=offset,
    )


@router.get("/quality/rules")
def quality_rules():
    """Every quality rule: label, description, defaults, bounds, whether it is a default
    rule, uses the calendar or compares versions; the calendar presets; the default."""
    return service.quality_rules()


@router.get("/datasets/{dataset_id}/quality/config")
def quality_config(
    dataset_id: str, account: str = Depends(owner), db: Session = Depends(get_session)
):
    """The store's saved quality configuration and its version (0: the default)."""
    return service.quality_config(db, account, dataset_id)


@router.put("/datasets/{dataset_id}/quality/config")
def save_quality_config(
    dataset_id: str,
    payload: QualityConfig,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Save the store's quality configuration as a new version (unchanged when equal to
    the current one). Runs on request without a body, and every write, use it."""
    return service.save_quality_config(db, account, dataset_id, payload)


@router.get("/datasets/{dataset_id}/quality/drift")
def quality_drift(
    dataset_id: str,
    mode: Literal["window", "version"] = "window",
    recent_sessions: int | None = Query(None, ge=2, le=100_000),
    reference_sessions: int | None = Query(None, ge=2, le=100_000),
    base: int | None = Query(None, ge=1, description="Version mode: the earlier version."),
    security_id: str | None = None,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Distribution drift per security: KS on returns and PSI on volume, recent sessions
    against the ones before them or this version against an earlier one."""
    return service.drift_view(
        db,
        account,
        dataset_id,
        mode=mode,
        recent_sessions=recent_sessions,
        reference_sessions=reference_sessions,
        base=base,
        security_id=security_id,
    )


class ReconcileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference_dataset_id: str = Field(max_length=80)
    version: int | None = Field(None, ge=1, description="The checked version; the latest.")
    reference_version: int | None = Field(None, ge=1, description="Default: the latest.")
    params: dict[str, bool | int | float] | None = None


@router.post("/datasets/{dataset_id}/reconcile", status_code=201)
def reconcile(
    dataset_id: str,
    payload: ReconcileRequest,
    request: Request,
    user: User | None = Depends(auth.optional_user),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Reconcile a store version's bars with another of the owner's stores, matched by
    ticker and session, with tolerances; the result is kept as a quality result of the
    checked version (trigger `reconciliation`)."""
    _limit(request, user)
    return service.reconcile_with(
        db,
        account,
        dataset_id,
        payload.reference_dataset_id,
        version=payload.version,
        reference_version=payload.reference_version,
        params=payload.params,
    )


@router.post("/datasets/{dataset_id}/quality", status_code=201)
def run_quality(
    dataset_id: str,
    payload: dict | None = Body(
        None,
        description="A QualityConfig for an ad hoc run. Without a body (or with {}), the "
        "store's saved configuration runs and its version is recorded.",
    ),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Run the quality rules and store the result."""
    config = None
    if payload:
        try:
            config = QualityConfig.model_validate(payload)
        except ValidationError as error:
            raise RequestValidationError(error.errors(include_url=False)) from None
    return service.run_quality(db, account, dataset_id, config)


@router.get("/datasets/{dataset_id}/quality")
def quality_results(
    dataset_id: str, account: str = Depends(owner), db: Session = Depends(get_session)
):
    return service.quality_results(db, account, dataset_id)


@router.get("/datasets/{dataset_id}/actions")
def actions(
    dataset_id: str,
    as_of: str | None = AsOf,
    security_id: str | None = Query(None, max_length=80),
    type: str | None = Query(None, max_length=40),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """The raw corporate actions public and in effect at `as_of`, never adjusted."""
    return service.actions(db, account, dataset_id, as_of, security_id, type)


@router.get("/datasets/{dataset_id}/sectors")
def sectors(
    dataset_id: str,
    as_of: str | None = AsOf,
    security_id: str | None = Query(None, max_length=80),
    scheme: str | None = Query(None, max_length=40),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Each security's sector in force at `as_of` and published by then, never a
    classification published later (synthetic schemes only; not GICS or ICB)."""
    return service.sector_classes(db, account, dataset_id, as_of, security_id, scheme)


# ---------------------------------------------------------------- M5: versions and deletion


@router.get("/datasets/{dataset_id}/diff")
def diff(
    dataset_id: str,
    base: int = Query(ge=1),
    target: int = Query(ge=1),
    against: str | None = Query(None, max_length=80),
    change: Literal["added", "removed", "changed"] | None = None,
    security_id: str | None = Query(None, max_length=80),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=dataset_diff.MAX_LIMIT),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Added, removed and changed bars between version `base` and version `target`
    (of `against`, when given), with a summary and one page of changes."""
    return dataset_diff.diff(
        db,
        account,
        dataset_id,
        base,
        target,
        against=against,
        change=change,
        security_id=security_id,
        offset=offset,
        limit=limit,
    )


@router.delete("/datasets/{dataset_id}", status_code=204)
def delete_dataset(
    dataset_id: str,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Delete a dataset no run, portfolio or derived dataset uses (409 otherwise)."""
    _limit(request, user)
    service.delete_dataset(db, account, dataset_id)
    return Response(status_code=204)


@router.delete("/datasets/{dataset_id}/versions/{number}", status_code=204)
def delete_version(
    dataset_id: str,
    number: int,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Delete one version that nothing uses, when the dataset has others."""
    _limit(request, user)
    service.delete_version(db, account, dataset_id, number)
    return Response(status_code=204)


@router.post("/datasets/{dataset_id}/versions/{number}/restore", status_code=201)
def restore_version(
    dataset_id: str,
    number: int,
    request: Request,
    payload: service.RestoreRequest | None = None,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Register version `number`'s content as a new version, with an audit record.

    Versions are never rewritten. 409 when the version is the latest, when the latest
    already holds its content, or when later versions added actions or statements;
    404 for another owner's dataset or a missing version."""
    _limit(request, user)
    reason = payload.reason if payload is not None else ""
    return service.restore_version(db, account, dataset_id, number, reason)


@router.get("/usage")
def usage(account: str = Depends(owner), db: Session = Depends(get_session)):
    """Retained bytes against the quota, counts against their limits, ingestion caps."""
    return ingestion.usage(db, account)


# ---------------------------------------------------------------- M5: ingestion


def _settings(model, **fields):
    try:
        return model(**{k: v for k, v in fields.items() if v is not None})
    except ValidationError as error:
        detail = "; ".join(
            f"{'.'.join(str(p) for p in e['loc']) or 'settings'}: {e['msg']}"
            for e in error.errors(include_url=False, include_context=False, include_input=False)
        )
        raise HTTPException(422, detail) from None


@router.post("/ingest", status_code=201)
async def ingest(
    request: Request,
    response: Response,
    format: Literal["csv", "parquet", "sqlite"] = "csv",
    kind: Literal[
        "bars",
        "actions",
        "statements",
        "trades",
        "quotes",
        "book",
        "indicators",
        "rates",
        "fx",
        "commodities",
    ] = "bars",
    rate_unit: Literal["percent", "decimal", "bps"] | None = None,
    table: str | None = Query(None, max_length=64, description="The SQLite file's table."),
    name: str | None = Query(None, max_length=120),
    dataset_id: str | None = Query(None, max_length=80),
    filename: str | None = Query(None, max_length=120),
    symbol: str | None = Query(None, max_length=40),
    timezone: str | None = Query(None, max_length=64),
    currency: str | None = Query(None, max_length=3),
    asset_class: str | None = Query(None, max_length=40),
    delimiter: str | None = Query(None, max_length=1),
    synthetic: bool = False,
    page_rows: int | None = Query(None, ge=1, le=50_000),
    columns: str | None = Query(None, max_length=2000, description="JSON: field -> column."),
    wait: float | None = Wait,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
    idempotency_key: str | None = IdempotencyKey,
):
    """Ingest the request body, a CSV, Parquet or SQLite file (one base `table` of the
    SQLite file), as a new dataset (`name`) or a new
    version of one (`dataset_id`). Runs as a queued job under the owner's caps; returns
    the record once the job ends within `wait` seconds: `completed`, `paused` (resume
    it) or `failed` (see `error`); otherwise 202 with the lab job.

    `kind` says what the file holds: bars (the default), corporate actions, financial
    statements, trades, quotes, order-book levels, economic indicators, interest
    rates (`rate_unit` says what a rates file's values are), FX rates or commodity
    prices. All but bars go into an ingested dataset (`dataset_id`)."""
    _limit(request, user)
    caps = ingestion.limits(account)
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > caps["upload_bytes"]:
        raise HTTPException(413, f"An upload is at most {caps['upload_bytes']} bytes.")
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > caps["upload_bytes"]:
            raise HTTPException(413, f"An upload is at most {caps['upload_bytes']} bytes.")
    if not body:
        raise HTTPException(422, "The request body is the file to ingest; it is empty.")
    try:
        mapping = json.loads(columns) if columns else None
    except ValueError:
        raise HTTPException(
            422, "columns must be a JSON object of field names to columns."
        ) from None
    settings = _settings(
        adapters.IngestSettings,
        name=name,
        dataset_id=dataset_id,
        format=format,
        kind=kind,
        rate_unit=rate_unit,
        table=table,
        symbol=symbol,
        timezone=timezone,
        currency=currency,
        asset_class=asset_class,
        delimiter=delimiter,
        synthetic=synthetic,
        page_rows=page_rows,
        columns=mapping,
    )
    adapter = adapters.build(settings, bytes(body), None, filename or f"upload.{format}")
    job = await run_in_threadpool(ingestion.submit, db, account, adapter, settings, idempotency_key)
    return await run_in_threadpool(
        labjobs.respond, db, account, response, job, wait, lambda i: ingestion.job(db, account, i)
    )


@router.post("/ingest/rest", status_code=201)
def ingest_rest(
    payload: dict,
    request: Request,
    response: Response,
    wait: float | None = Wait,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
    idempotency_key: str | None = IdempotencyKey,
):
    """Ingest JSON pages from an allowed https REST source (signed-in owners only)."""
    _limit(request, user)
    if service.is_guest(account):
        raise HTTPException(403, "Sign in to ingest from a REST source.")
    request_ = _settings(adapters.RestIngest, **payload)
    ingestion.check_rest(account, request_.url)
    settings = adapters.IngestSettings(**request_.model_dump(exclude={"url"}))
    adapter = adapters.RestAdapter(request_.url, settings)
    job = ingestion.submit(db, account, adapter, adapter.settings, idempotency_key)
    return labjobs.respond(
        db, account, response, job, wait, lambda i: ingestion.job(db, account, i)
    )


@router.get("/jobs")
def jobs(account: str = Depends(owner), db: Session = Depends(get_session)):
    return ingestion.jobs(db, account)


@router.get("/jobs/{job_id}")
def job(job_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    return ingestion.job(db, account, job_id)


@router.post("/jobs/{job_id}/resume")
def resume(
    job_id: str,
    request: Request,
    response: Response,
    wait: float | None = Wait,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
    idempotency_key: str | None = IdempotencyKey,
):
    """Continue a paused or failed job from its last checkpoint, without duplicating rows.

    Queued as a lab job: 200 with the record when it ends within `wait` seconds,
    otherwise 202 with the lab job."""
    _limit(request, user)
    found = ingestion.job(db, account, job_id)
    if found["format"] == "rest":
        ingestion.check_rest(account, found["source"]["url"] or "")
    job = ingestion.submit_resume(db, account, job_id, idempotency_key)
    return labjobs.respond(
        db, account, response, job, wait, lambda i: ingestion.job(db, account, i), status=200
    )


@router.post("/jobs/{job_id}/cancel", status_code=202)
def cancel(job_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """Cancel the queued or running lab job of an ingestion; the record keeps its last
    saved page and can be resumed. 409 when no job works on it."""
    return ingestion.cancel_job(db, account, job_id)


@router.get("/jobs/{job_id}/dead-letters")
def dead_letters(
    job_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """The records a job rejected, by row, each with its reason."""
    return ingestion.dead_letters(db, account, job_id, offset, limit)


@router.delete("/jobs/{job_id}", status_code=204)
def delete_job(
    job_id: str,
    request: Request,
    account: str = Depends(owner),
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    """Delete a job, its staged files and its dead letters; its dataset version stays."""
    _limit(request, user)
    ingestion.delete(db, account, job_id)
    return Response(status_code=204)
