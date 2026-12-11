"""Strategies and their versions (PRD §9.2; services/strategies.py): read only and
owner-scoped. Versions are registered by runs, never through this API."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlmodel import Session

from quanta.api.dependencies import owner
from quanta.db.session import get_session
from quanta.services import strategies as service

router = APIRouter(prefix="/api/v1/research", tags=["Research registry"])


@router.get("/strategies")
def strategies(account: str = Depends(owner), db: Session = Depends(get_session)):
    """The owner's strategies, oldest first, each with its version count and latest."""
    return service.list_strategies(db, account)


@router.get("/strategies/{strategy_id}")
def strategy(strategy_id: str, account: str = Depends(owner), db: Session = Depends(get_session)):
    """One strategy and its versions, oldest first, without their code."""
    return service.get_strategy(db, account, strategy_id)


@router.get("/strategy-versions/{version_id}")
def strategy_version(
    version_id: str, account: str = Depends(owner), db: Session = Depends(get_session)
):
    """One version with its code and signature, and the experiments and runs using it."""
    return service.get_version(db, account, version_id)
