"""Practical exercises of the four labs (labs M13; PRD §16): read-only content.

The exercises need no owner: they describe what to do with each lab's owner-scoped
endpoints and the labelled synthetic fixtures (services/lab_exercises.py).
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from quanta.services import lab_exercises as service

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
