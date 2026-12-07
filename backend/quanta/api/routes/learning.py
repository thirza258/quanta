from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session

from quanta.api.dependencies import key
from quanta.core import auth
from quanta.core.limits import limiter
from quanta.db.models import User
from quanta.db.session import get_session
from quanta.domain.assessments import Answer, ExamAnswers
from quanta.services import learning as service

router = APIRouter(tags=["Learning"])


@router.post("/api/v1/exercises/{lesson_id}/submit")
def submit(
    lesson_id: str,
    payload: Answer,
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    return service.submit(lesson_id, payload, user, db)


@router.post("/api/v1/exams/{exam_id}/submit")
def submit_exam(
    exam_id: str,
    payload: ExamAnswers,
    request: Request,
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    limiter.check(key(request, "assessment", user), 60, 60)
    return service.submit_exam(exam_id, payload, user, db)


@router.get("/api/v1/exams/{exam_id}/attempts")
def exam_attempts(
    exam_id: str,
    user: User = Depends(auth.require_user),
    db: Session = Depends(get_session),
):
    return service.exam_attempts(exam_id, user, db)


@router.post("/api/v1/analytics/events")
def record_event(
    payload: dict,
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    return service.record_analytics_event(payload, user, db)


@router.get("/api/v1/analytics/events")
def list_events(
    course_id: str | None = None,
    event_type: str | None = None,
    user: User = Depends(auth.require_user),
    db: Session = Depends(get_session),
):
    """A signed-in account's own events.

    The POST above is deliberately open, because a guest's progress is worth
    recording. Reading is not: every row carries a user id, a session id and
    free-form client metadata, so answering an anonymous caller handed out
    other people's activity.
    """
    return service.list_analytics_events(course_id, event_type, user, db)


@router.post("/api/v1/courses/{course_id}/capstone")
def submit_capstone(
    course_id: str,
    payload: dict,
    user: User | None = Depends(auth.optional_user),
    db: Session = Depends(get_session),
):
    content = payload.get("content", "")
    return service.validate_capstone(course_id, content, user, db)

