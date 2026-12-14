"""A general audit log of lab write requests (PRD §12.1; revision 0013).

`request_guards` (`core/http.py`) calls `record` after each response. A POST, PUT,
PATCH or DELETE under a lab prefix is kept as an `AuditEvent`: the owner the route
resolved (`api/dependencies.owner` sets `request.state.owner`; a route without an owner
records none), the method, the route template, the path, its path parameters (which
name the resource) and the status code. Bodies and query strings are never kept: a body
can be a whole upload, and neither is needed to say who changed what.

Writing the row never fails or changes the request: it uses its own session, and an
error is logged and dropped. Reads are not logged (their volume would swamp the log);
the endpoints that change state are. A request refused before routing (a disallowed
origin, a body over the size cap) is not recorded either.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete
from sqlmodel import Session, func, select

from quanta.db import session as db_session
from quanta.db.models import AuditEvent

log = logging.getLogger(__name__)

WRITES = frozenset({"POST", "PUT", "PATCH", "DELETE"})
PREFIXES = (
    "/api/v1/data/",
    "/api/v1/research/",
    "/api/v1/risk/",
    "/api/v1/simulator/markets",
    "/api/v1/labs/",
    "/api/v1/contracts/",
)
LIMIT = 500


def audited(method: str, path: str) -> bool:
    return method in WRITES and path.startswith(PREFIXES)


def retention_days() -> int:
    try:
        return max(1, int(os.getenv("QUANTA_AUDIT_RETENTION_DAYS", "365")))
    except ValueError:
        return 365


def _resource(scope: dict) -> dict:
    params = scope.get("path_params") or {}
    return {str(k)[:40]: str(v)[:200] for k, v in list(params.items())[:8]}


def event_of(request, status_code: int, started: float) -> AuditEvent:
    route = request.scope.get("route")
    return AuditEvent(
        id=str(uuid.uuid4()),
        owner=getattr(request.state, "owner", None),
        method=request.method,
        route=getattr(route, "path", None) or "(unmatched)",
        path=request.url.path[:500],
        resource=_resource(request.scope),
        status_code=int(status_code),
        duration_ms=max(0, round((time.perf_counter() - started) * 1000)),
    )


def write(event: AuditEvent) -> None:
    try:
        with Session(db_session.engine) as db:
            db.add(event)
            db.commit()
    except Exception:  # noqa: BLE001 - the audit log must never break a request
        log.warning(
            "audit event for %s %s was not recorded", event.method, event.path, exc_info=True
        )


def prune(now: datetime | None = None) -> int:
    """Delete events older than the retention period; returns how many."""
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=retention_days())
    try:
        with Session(db_session.engine) as db:
            result = db.exec(delete(AuditEvent).where(AuditEvent.created_at < cutoff.isoformat()))
            db.commit()
            return result.rowcount or 0
    except Exception:  # noqa: BLE001
        log.warning("audit log was not pruned", exc_info=True)
        return 0


def view(row: AuditEvent) -> dict:
    return {
        "id": row.id,
        "method": row.method,
        "route": row.route,
        "path": row.path,
        "resource": row.resource,
        "status_code": row.status_code,
        "duration_ms": row.duration_ms,
        "created_at": row.created_at,
    }


def events(
    db: Session,
    owner: str,
    *,
    limit: int = 100,
    offset: int = 0,
    method: str | None = None,
    prefix: str | None = None,
) -> dict:
    """The owner's events, newest first. Only the caller's own rows are ever read."""
    query = select(AuditEvent).where(AuditEvent.owner == owner)
    count = select(func.count()).select_from(AuditEvent).where(AuditEvent.owner == owner)
    if method:
        query = query.where(AuditEvent.method == method)
        count = count.where(AuditEvent.method == method)
    if prefix:
        query = query.where(AuditEvent.route.startswith(prefix, autoescape=True))
        count = count.where(AuditEvent.route.startswith(prefix, autoescape=True))
    rows = db.exec(
        query.order_by(AuditEvent.created_at.desc(), AuditEvent.id).offset(offset).limit(limit)
    ).all()
    return {
        "events": [view(r) for r in rows],
        "total": db.exec(count).one(),
        "limit": limit,
        "offset": offset,
        "retention_days": retention_days(),
        "scope": "Write requests (POST, PUT, PATCH, DELETE) to the lab APIs; reads are "
        "not logged, and no body or query string is kept.",
    }
