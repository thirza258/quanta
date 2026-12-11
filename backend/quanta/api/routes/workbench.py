"""Research Workbench hub (labs M15B), under the research prefix.

Read-only lists across every experiment of the owner, paginated by `offset` and `limit`.
Another owner's runs are never counted or listed."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from quanta.api.dependencies import owner
from quanta.db.session import get_session
from quanta.services import workbench as service

router = APIRouter(prefix="/api/v1/research/workbench", tags=["Research workbench"])

RunStatus = Literal["queued", "running", "completed", "failed", "interrupted"]


def _offset():
    return Query(0, ge=0)


def _limit():
    return Query(service.PAGE_LIMIT, ge=1, le=service.PAGE_MAX)


@router.get("")
def overview(account: str = Depends(owner), db: Session = Depends(get_session)):
    """Counts of experiments, runs, studies, walk-forward results, models and artifacts,
    and the newest runs of any kind."""
    return service.overview(db, account)


@router.get("/studies")
def studies(
    offset: int = _offset(),
    limit: int = _limit(),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Every hyperparameter study, newest first: settings, status, best trial, DSR and PBO."""
    return service.list_studies(db, account, offset=offset, limit=limit)


@router.get("/walk-forward")
def walk_forward(
    mode: Literal["single", "nested"] | None = None,
    offset: int = _offset(),
    limit: int = _limit(),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Completed runs that asked for a single or nested walk-forward, newest first, with
    each one's out-of-sample aggregate or the reason it was skipped."""
    return service.list_walk_forward(db, account, mode=mode, offset=offset, limit=limit)


@router.get("/runs")
def runs(
    status: RunStatus | None = None,
    offset: int = _offset(),
    limit: int = _limit(),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Runs of every kind, newest first, to pick two or more for a comparison."""
    return service.list_runs(db, account, status=status, offset=offset, limit=limit)
