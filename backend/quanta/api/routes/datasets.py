"""Data lab API (M4): owner-scoped datasets, point-in-time reads and quality checks.

Only the labelled synthetic fixture can be loaded so far; every response about it
carries `synthetic: true` and a label saying it is not historical (docs/DATA_LAB.md).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlmodel import Session

from quanta.api.dependencies import key, owner
from quanta.core import auth
from quanta.core.limits import limiter
from quanta.db.models import User
from quanta.db.session import get_session
from quanta.domain.data.quality import QualityConfig
from quanta.services import datasets as service

router = APIRouter(prefix="/api/v1/data", tags=["Data lab"])

AsOf = Query(
    None,
    max_length=40,
    description="A date (end of that day, UTC) or an ISO-8601 time with a time zone; default now.",
)


def _limit(request: Request, user: User | None):
    # Loading a fixture or materializing a snapshot writes rows and files.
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
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Bars under `view` (raw, split_adjusted, dividend_adjusted, total_return), computed
    on read from the raw records known at `as_of`, with the methodology and action ids."""
    return service.series(db, account, dataset_id, security_id, view, as_of)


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


@router.post("/datasets/{dataset_id}/quality", status_code=201)
def run_quality(
    dataset_id: str,
    payload: QualityConfig | None = None,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Run the quality rules (all, with defaults, when no body is sent) and store the result."""
    return service.run_quality(db, account, dataset_id, payload)


@router.get("/datasets/{dataset_id}/quality")
def quality_results(
    dataset_id: str, account: str = Depends(owner), db: Session = Depends(get_session)
):
    return service.quality_results(db, account, dataset_id)
