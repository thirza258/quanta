"""The general audit log of lab write requests (core/audit.py, revision 0013)."""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from quanta.core import audit, auth
from quanta.db import session as db_session
from quanta.db.models import AuditEvent, ImmutableRow
from quanta.main import app
from sqlmodel import Session, select
from test_api import signup
from test_data_ingestion import bar_row, completed_job, csv_rows

AUDIT = "/api/v1/labs/audit"


def guest_of(client) -> str:
    token = client.cookies.get("quanta_trading_guest")
    claims = jwt.decode(
        token, auth.SECRET, algorithms=["HS256"], audience="quanta-trading-guest", issuer="quanta"
    )
    return "guest:" + claims["sub"]


def rows_of(owner: str) -> list[AuditEvent]:
    with Session(db_session.engine) as db:
        return list(db.exec(select(AuditEvent).where(AuditEvent.owner == owner)).all())


def test_a_guest_write_is_recorded_for_the_guest_the_request_created(client):
    job = completed_job(client, csv_rows(bar_row("2024-01-02", 10, "AUD.A")), name="audit-a")
    dataset = job["dataset_id"]
    owner = guest_of(client)
    deleted = client.delete(f"/api/v1/data/datasets/{dataset}")
    assert deleted.status_code == 204

    stored = rows_of(owner)
    assert stored and all(r.owner == owner for r in stored)
    body = client.get(AUDIT).json()
    assert body["total"] == len(stored)
    newest = body["events"][0]
    assert newest["method"] == "DELETE"
    assert newest["route"] == "/api/v1/data/datasets/{dataset_id}"
    assert newest["resource"] == {"dataset_id": dataset}
    assert newest["status_code"] == 204
    assert any(e["route"] == "/api/v1/data/ingest" for e in body["events"])
    # The read itself, and the job polling, are not recorded.
    assert not any(e["method"] == "GET" for e in body["events"])
    # No body or query string is kept.
    assert all("?" not in e["path"] for e in body["events"])
    only = client.get(AUDIT, params={"method": "DELETE"}).json()
    assert [e["method"] for e in only["events"]] == ["DELETE"]
    data = client.get(AUDIT, params={"prefix": "/api/v1/data"}).json()
    assert data["total"] == body["total"]
    assert client.get(AUDIT, params={"prefix": "/api/v1/risk"}).json()["total"] == 0


def test_a_signed_in_user_s_writes_are_recorded_under_the_user(client):
    signup(client)
    user = client.get("/api/v1/auth/me").json()
    response = client.post("/api/v1/data/datasets/fixtures", json={})
    assert response.status_code in (200, 201), response.text
    stored = rows_of(user["id"])
    assert [r.route for r in stored] == ["/api/v1/data/datasets/fixtures"]
    assert client.get(AUDIT).json()["events"][0]["status_code"] == response.status_code


def test_one_owner_never_sees_another_s_events(client):
    completed_job(client, csv_rows(bar_row("2024-01-02", 10, "AUD.B")), name="audit-b")
    assert client.get(AUDIT).json()["total"] >= 1
    with TestClient(app) as other:
        assert other.get(AUDIT).json() == {**other.get(AUDIT).json(), "total": 0, "events": []}


def test_writes_outside_the_labs_and_refused_requests_are_not_recorded(client):
    before = client.get(AUDIT).json()["total"]
    owner = guest_of(client)
    client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "x" * 12})
    refused = client.post(
        "/api/v1/data/datasets/fixtures", json={}, headers={"Origin": "https://evil.example"}
    )
    assert refused.status_code == 403
    assert client.get(AUDIT).json()["total"] == before
    assert len(rows_of(owner)) == before


def test_a_failed_write_is_recorded_with_its_status(client):
    # An error response carries no new guest cookie, so the guest exists first.
    assert client.get(AUDIT).json()["total"] == 0
    response = client.post(
        "/api/v1/data/datasets/missing-id/reconcile", json={"reference_dataset_id": "x"}
    )
    assert response.status_code == 404
    newest = client.get(AUDIT).json()["events"][0]
    assert newest["status_code"] == 404
    assert newest["resource"] == {"dataset_id": "missing-id"}


def test_the_log_never_breaks_a_request(client, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("database is gone")

    monkeypatch.setattr(audit, "Session", broken)
    response = client.post("/api/v1/data/datasets/fixtures", json={})
    assert response.status_code in (200, 201)


def test_events_are_immutable_and_pruned_after_the_retention_period(monkeypatch):
    old = (datetime.now(timezone.utc) - timedelta(days=400)).isoformat()
    owner = f"guest:{uuid.uuid4()}"
    with Session(db_session.engine) as db:
        for created in (old, datetime.now(timezone.utc).isoformat()):
            db.add(
                AuditEvent(
                    id=str(uuid.uuid4()), owner=owner, method="POST", route="/r", path="/r",
                    resource={}, status_code=201, duration_ms=1, created_at=created,
                )
            )  # fmt: skip
        db.commit()
        row = db.exec(select(AuditEvent).where(AuditEvent.owner == owner)).first()
        row.status_code = 500
        with pytest.raises(ImmutableRow):
            db.commit()
    monkeypatch.setenv("QUANTA_AUDIT_RETENTION_DAYS", "365")
    assert audit.prune() >= 1
    assert [r.created_at for r in rows_of(owner)] != [old]
    assert len(rows_of(owner)) == 1


@pytest.mark.parametrize(
    ("method", "path", "expected"),
    [
        ("POST", "/api/v1/data/ingest", True),
        ("DELETE", "/api/v1/research/experiments/x", True),
        ("PATCH", "/api/v1/simulator/markets/abc", True),
        ("GET", "/api/v1/data/catalog", False),
        ("POST", "/api/v1/auth/login", False),
        ("POST", "/api/v1/simulator/orders", False),
    ],
)
def test_which_requests_are_audited(method, path, expected):
    assert audit.audited(method, path) is expected
