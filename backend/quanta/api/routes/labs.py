"""Practical exercises of the four labs (labs M13; PRD §16).

The exercises themselves need no owner: they describe what to do with each lab's
owner-scoped endpoints and the labelled synthetic fixtures (services/lab_exercises.py).
Grading a challenge reads the caller's own linked results (services/lab_grading.py).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from quanta.api.dependencies import owner
from quanta.core import audit
from quanta.db.session import get_session
from quanta.services import lab_exercises as service
from quanta.services import lab_grading

router = APIRouter(prefix="/api/v1/labs", tags=["Lab exercises"])


@router.get("/exercises")
def exercises(
    lab: service.Lab | None = Query(None),
    mode: service.Mode | None = Query(None),
    full: bool = Query(False, description="Every field of each exercise, not a summary."),
):
    """The exercises, optionally of one lab and one mode (guided, research, challenge)."""
    return service.listing(lab, mode, full)


@router.get("/exercises/schema")
def schema():
    """The JSON Schema every exercise follows."""
    return service.schema()


@router.get("/exercises/{exercise_id}")
def exercise(exercise_id: str):
    """One exercise: objectives, prerequisites, datasets, steps, outputs and criteria."""
    return service.get(exercise_id)


@router.post("/exercises/{exercise_id}/evaluate", status_code=201)
def evaluate(
    exercise_id: str,
    payload: lab_grading.Submission,
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """Grade a challenge against the caller's linked simulations, runs or risk reports.
    Criteria with a check pass or fail; the rest are left to the learner (`self`)."""
    return lab_grading.evaluate(db, account, exercise_id, payload)


@router.get("/exercises/{exercise_id}/evaluations")
def evaluations(
    exercise_id: str, account: str = Depends(owner), db: Session = Depends(get_session)
):
    """The caller's evaluations of one challenge, newest first."""
    return lab_grading.evaluations(db, account, exercise_id)


@router.get("/audit")
def audit_log(
    limit: int = Query(100, ge=1, le=audit.LIMIT),
    offset: int = Query(0, ge=0),
    method: Literal["POST", "PUT", "PATCH", "DELETE"] | None = Query(None),
    prefix: str | None = Query(
        None, max_length=120, description="Only routes starting with this, e.g. /api/v1/data"
    ),
    account: str = Depends(owner),
    db: Session = Depends(get_session),
):
    """The caller's own audit log: every write request to a lab API, newest first."""
    return audit.events(db, account, limit=limit, offset=offset, method=method, prefix=prefix)
