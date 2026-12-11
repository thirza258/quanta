"""Labs M13: deleting models, market simulations and risk rows, the byte quota that
counts stored simulations, and the guest caps of every lab (docs/LABS_OPERATIONS.md).

Every API test runs as a guest (the `client` fixture never signs in), so guest caps are
tested by lowering them with monkeypatch rather than by filling them.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from quanta.db.models import Artifact, Model, ModelStageEvent, ModelVersion
from quanta.db.session import engine
from quanta.main import app
from quanta.services import datasets, experiments, ingestion, market_sim, model_registry, risk
from quanta.services import studies as study_service
from sqlmodel import Session, select
from test_market_sim import MARKETS, api_config
from test_model_registry import MODELS, model, move, register, walk
from test_research_registry import API, completed, create, get

DATA = "/api/v1/data"
RISK = "/api/v1/risk"


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture(autouse=True)
def loose_gate(monkeypatch):
    """Models here are approved to test deletion, not the gate: the labs M18A risk
    thresholds are switched off (test_research_m18a.py tests them)."""
    monkeypatch.setenv("QUANTA_MODEL_MAX_DRAWDOWN", "1")
    monkeypatch.setenv("QUANTA_MODEL_MIN_DSR", "0")
    monkeypatch.setenv("QUANTA_MODEL_MAX_PBO", "1")


def ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def usage(client) -> dict:
    return ok(client.get(f"{DATA}/usage"))


# ---------------------------------------------------------------- market simulations


def test_deleting_a_simulation_collects_its_result_only_when_no_simulation_shares_it(client):
    config = api_config(seed=21)
    first = ok(client.post(MARKETS, json=config), 201)
    second = ok(client.post(MARKETS, json=config), 201)
    # One configuration and seed give one result: the two share a content-addressed file.
    assert first["stored_sha256"] == second["stored_sha256"]
    path = market_sim._path(first["stored_sha256"])
    assert path.is_file()
    with TestClient(app) as other:
        theirs = ok(other.post(MARKETS, json=config), 201)
        assert theirs["stored_sha256"] == first["stored_sha256"]
        # Another owner's simulation is not found, and stays.
        assert other.delete(f"{MARKETS}/{first['id']}").status_code == 404
        assert client.get(f"{MARKETS}/{first['id']}").status_code == 200

        assert client.delete(f"{MARKETS}/{first['id']}").status_code == 204
        assert client.get(f"{MARKETS}/{first['id']}").status_code == 404
        assert client.delete(f"{MARKETS}/{first['id']}").status_code == 404
        assert path.is_file()  # the owner's second simulation still names it
        assert ok(client.get(f"{MARKETS}/{second['id']}/tape", params={"limit": 1}))["rows"]

        assert client.delete(f"{MARKETS}/{second['id']}").status_code == 204
        assert client.get(MARKETS).json() == []
        assert path.is_file()  # another owner's simulation still names it
        assert ok(other.post(f"{MARKETS}/{theirs['id']}/replay"))["identical"] is True

        assert other.delete(f"{MARKETS}/{theirs['id']}").status_code == 204
    assert not path.exists()
    with Session(engine) as db:
        assert db.get(Artifact, first["id"]) is None and db.get(Artifact, theirs["id"]) is None


def test_stored_simulations_count_toward_the_owner_byte_quota(client, monkeypatch):
    empty = usage(client)
    assert empty["bytes"]["simulations"] == 0 and empty["counts"]["simulations"] == 0
    assert empty["counts"]["max_simulations"] == market_sim.limits("guest:x")["simulations"]
    made = ok(client.post(MARKETS, json=api_config(seed=22)), 201)
    again = ok(client.post(MARKETS, json=api_config(seed=22)), 201)
    found = usage(client)
    # Each stored result is counted once per owner, however many simulations name it.
    assert found["bytes"]["simulations"] == made["size"]
    assert found["counts"]["simulations"] == 2
    assert found["bytes"]["used"] == (
        found["bytes"]["datasets"] + found["bytes"]["staging"] + made["size"]
    )
    assert found["bytes"]["free"] == found["bytes"]["cap"] - found["bytes"]["used"]

    # At the quota: a new result is refused before anything is stored...
    monkeypatch.setenv(datasets.GUEST_QUOTA_ENV, str(found["bytes"]["used"]))
    refused = client.post(MARKETS, json=api_config(seed=23))
    assert refused.status_code == 409
    assert "quota" in refused.json()["detail"] and "simulations" in refused.json()["detail"]
    assert len(client.get(MARKETS).json()) == 2
    # ...a result the owner already keeps costs nothing more...
    ok(client.post(MARKETS, json=api_config(seed=22)), 201)
    # ...and data shares the same quota.
    full = client.post(f"{DATA}/datasets/fixtures", json={})
    assert full.status_code == 409 and "quota" in full.json()["detail"]

    for simulation in client.get(MARKETS).json():
        assert client.delete(f"{MARKETS}/{simulation['id']}").status_code == 204
    assert usage(client)["bytes"]["simulations"] == 0
    assert again["id"] not in {s["id"] for s in client.get(MARKETS).json()}


def test_guests_keep_fewer_simulations(client, monkeypatch):
    assert market_sim.limits("guest:x")["simulations"] < market_sim.limits("user:x")["simulations"]
    monkeypatch.setitem(market_sim.GUEST_LIMITS, "simulations", 1)
    ok(client.post(MARKETS, json=api_config(seed=24)), 201)
    refused = client.post(MARKETS, json=api_config(seed=25))
    assert refused.status_code == 409 and "1 simulations" in refused.json()["detail"]
    assert ok(client.get(f"{MARKETS}/defaults"))["limits"]["simulations_per_owner"] == 50


# ---------------------------------------------------------------- risk lab


def risk_rows(client) -> tuple[dict, dict, dict]:
    held = ok(client.post(f"{RISK}/portfolios/fixture"), 201)
    template = next(
        t
        for t in ok(client.get(f"{RISK}/scenario-templates"))["templates"]
        if t["id"] == "correlation_breakdown"
    )
    scenario = ok(client.post(f"{RISK}/scenarios", json=template["scenario"]), 201)
    report = ok(
        client.post(
            f"{RISK}/reports",
            json={
                "portfolio_id": held["id"],
                "scenario_id": scenario["id"],
                "config": {"methods": ["historical", "parametric"]},
            },
        ),
        201,
    )
    return held, scenario, report


def test_risk_rows_are_deleted_and_inputs_a_report_reads_are_refused(client):
    held, scenario, report = risk_rows(client)
    with TestClient(app) as other:
        for path in (
            f"/reports/{report['id']}",
            f"/portfolios/{held['id']}",
            f"/scenarios/{scenario['id']}",
        ):
            assert other.delete(RISK + path).status_code == 404, path

    for path in (f"/portfolios/{held['id']}", f"/scenarios/{scenario['id']}"):
        refused = client.delete(RISK + path)
        assert refused.status_code == 409, path
        assert report["id"] in refused.json()["detail"]
        assert "Delete those reports first" in refused.json()["detail"]
    assert ok(client.get(f"{RISK}/portfolios/{held['id']}"))["id"] == held["id"]

    assert client.delete(f"{RISK}/reports/{report['id']}").status_code == 204
    assert client.get(f"{RISK}/reports/{report['id']}").status_code == 404
    assert client.delete(f"{RISK}/reports/{report['id']}").status_code == 404
    assert client.delete(f"{RISK}/scenarios/{scenario['id']}").status_code == 204
    assert client.get(f"{RISK}/scenarios/{scenario['id']}").status_code == 404
    assert client.delete(f"{RISK}/portfolios/{held['id']}").status_code == 204
    assert client.get(f"{RISK}/portfolios/{held['id']}").status_code == 404
    assert ok(client.get(f"{RISK}/portfolios"))["portfolios"] == []
    # The fixture loads again once its portfolio is gone.
    assert client.post(f"{RISK}/portfolios/fixture").status_code == 201


def test_deleting_a_snapshot_portfolio_frees_the_dataset_it_read(client):
    store = ok(client.post(f"{DATA}/datasets/fixtures", json={}), 201)
    snapshot = ok(
        client.post(
            f"{DATA}/datasets/{store['id']}/universes/SYN-BROAD/snapshots",
            json={"as_of": "2021-12-31"},
        ),
        201,
    )
    held = ok(
        client.post(f"{RISK}/portfolios/from-snapshot", json={"dataset_id": snapshot["id"]}), 201
    )
    refused = client.delete(f"{DATA}/datasets/{snapshot['id']}")
    assert refused.status_code == 409 and held["id"] in refused.json()["detail"]
    assert client.delete(f"{RISK}/portfolios/{held['id']}").status_code == 204
    assert client.delete(f"{DATA}/datasets/{snapshot['id']}").status_code == 204


def test_guests_keep_fewer_risk_rows(client, monkeypatch):
    for noun in ("portfolios", "scenarios", "reports"):
        assert risk.limits("guest:x")[noun] < risk.limits("user:x")[noun]
    monkeypatch.setitem(risk.GUEST_LIMITS, "reports", 1)
    held, _, _ = risk_rows(client)
    refused = client.post(f"{RISK}/reports", json={"portfolio_id": held["id"]})
    assert refused.status_code == 409 and "1 risk reports" in refused.json()["detail"]
    monkeypatch.setitem(risk.GUEST_LIMITS, "portfolios", 1)
    refused = client.post(
        f"{RISK}/portfolios",
        json={
            "name": "Two",
            "positions": [{"id": "X", "asset_class": "equity", "quantity": 1, "price": 10}],
        },
    )
    assert refused.status_code == 409 and "1 portfolios" in refused.json()["detail"]


# ---------------------------------------------------------------- model registry


def test_a_model_is_deleted_unless_a_version_holds_staging_or_production_ready(client):
    detail, run = completed(client)
    created = register(client, run["id"])
    model_id = created["id"]
    version_id = created["versions"][0]["id"]
    # Registered: its experiment cannot be deleted.
    assert client.delete(f"{API}/experiments/{detail['id']}").status_code == 409

    with TestClient(app) as stranger:
        assert stranger.delete(f"{MODELS}/{model_id}").status_code == 404

    walk(client, model_id, 1, "validation", "approved", "staging")
    refused = client.delete(f"{MODELS}/{model_id}")
    assert refused.status_code == 409
    assert "version 1 is in Staging" in refused.json()["detail"]
    move(client, model_id, 1, "production_ready")
    refused = client.delete(f"{MODELS}/{model_id}")
    assert refused.status_code == 409
    assert "version 1 is in Production-ready" in refused.json()["detail"]
    assert model(client, model_id)["id"] == model_id

    move(client, model_id, 1, "approved", reason="Retire before deleting")
    events = len(model(client, model_id)["history"])
    with Session(engine) as db:
        owner = db.get(Model, model_id).owner
    assert client.delete(f"{MODELS}/{model_id}").status_code == 204
    assert client.get(f"{MODELS}/{model_id}").status_code == 404
    assert client.delete(f"{MODELS}/{model_id}").status_code == 404
    assert client.get(MODELS).json()["models"] == []
    with Session(engine) as db:
        assert db.get(Model, model_id) is None
        assert not db.exec(select(ModelVersion).where(ModelVersion.model_id == model_id)).all()
        assert not db.exec(
            select(ModelStageEvent).where(ModelStageEvent.model_id == model_id)
        ).all()
        assert not db.exec(
            select(Artifact).where(
                Artifact.producer_kind == "model_version", Artifact.producer_id == version_id
            )
        ).all()
        # The deletion itself is recorded: a receipt that outlives the model's own trail.
        receipt = db.exec(
            select(Artifact).where(
                Artifact.kind == model_registry.DELETION, Artifact.producer_id == model_id
            )
        ).one()
        assert receipt.storage_ref is None and receipt.owner == owner
        record = receipt.provenance
        assert record["name"] == "Trend follower" and record["actor"] == owner
        assert record["events"] == events
        assert record["versions"] == [
            {
                "version": 1,
                "stage": "approved",
                "experiment_id": detail["id"],
                "run_id": run["id"],
                "evaluation_sha256": created["versions"][0]["evaluation_sha256"],
            }
        ]
    # The run artifacts the version referenced belong to the experiment and remain.
    assert get(client, detail["id"])["id"] == detail["id"]
    # Once the model is gone, its training experiment can be deleted again.
    assert client.delete(f"{API}/experiments/{detail['id']}").status_code == 200
    # The name is free again.
    _, rerun = completed(client, title="Again")
    assert register(client, rerun["id"])["name"] == "Trend follower"


# ---------------------------------------------------------------- studies


def test_guests_run_short_studies_only(client, monkeypatch):
    guest, account = study_service.limits("guest:x"), study_service.limits("user:x")
    assert guest["max_trials"] < account["max_trials"]
    assert guest["max_wall_seconds"] < account["max_wall_seconds"]
    detail = create(client, run=False)
    for field, value in (
        ("max_trials", guest["max_trials"] + 1),
        ("max_wall_seconds", guest["max_wall_seconds"] + 1),
    ):
        response = client.post(
            f"{API}/experiments/{detail['id']}/studies",
            json={"algorithm": "random", field: value},
        )
        assert response.status_code == 422, (field, response.text)
        assert field in response.json()["detail"] and "guest" in response.json()["detail"]
    assert get(client, detail["id"])["runs"] == []


# ---------------------------------------------------------------- consistency


def test_every_lab_gives_guests_smaller_caps_than_accounts():
    guest, account = "guest:00000000-0000-0000-0000-000000000000", "user-1"
    pairs = {
        "data bytes": (datasets.quota(guest), datasets.quota(account)),
        "ingestion upload": (
            ingestion.limits(guest)["upload_bytes"],
            ingestion.limits(account)["upload_bytes"],
        ),
        "models": (
            model_registry._limits(guest)["models"],
            model_registry._limits(account)["models"],
        ),
        "simulations": (
            market_sim.limits(guest)["simulations"],
            market_sim.limits(account)["simulations"],
        ),
        "risk reports": (risk.limits(guest)["reports"], risk.limits(account)["reports"]),
        "study trials": (
            study_service.limits(guest)["max_trials"],
            study_service.limits(account)["max_trials"],
        ),
    }
    for name, (small, large) in pairs.items():
        assert 0 < small < large, name
