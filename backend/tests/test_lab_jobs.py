"""Lab jobs (labs item 9): simulations, risk reports and ingestion as queued work.

Each kind is claimed atomically from `labjob`, held under a lease, stopped at a safe
point when its owner cancels it or its deadline passes, re-queued when its lease runs
out (up to its retry cap), and run in its own slot so it blocks neither a research
run nor another kind. A POST waits for its job and answers as the synchronous path
did; `wait=0` answers 202 with the job at once.

Long jobs are made long with a gate: the work loops on `cancel.checkpoint()` until
the test opens it, so a test acts on a job that is reliably running.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import replace

import pytest
from alembic import command
from fastapi.testclient import TestClient
from quanta.core import cancel
from quanta.core.limits import limiter
from quanta.db import migrations
from quanta.db.models import Artifact, LabJob, RiskReport
from quanta.db.session import engine, initialize
from quanta.domain.marketsim.config import SimulationConfig
from quanta.domain.marketsim.simulation import simulate
from quanta.domain.research import provenance
from quanta.domain.risk import montecarlo
from quanta.execution import lab_worker
from quanta.execution.control import Stopped
from quanta.main import app
from quanta.services import experiments, ingestion, jobs, labjobs, market_sim, risk
from sqlalchemy import inspect, update
from sqlmodel import Session, select
from test_api import signup
from test_data_ingestion import DATA, bar_row, csv_rows, days
from test_lineage import BACKEND
from test_market_sim import MARKETS, api_config
from test_migrations import both, make_database, tables, version  # noqa: F401
from test_research_jobs import worker_env
from test_research_registry import completed

JOBS = "/api/v1/labs/jobs"
RISK = "/api/v1/risk"


@pytest.fixture(autouse=True, scope="module")
def schema():
    initialize()


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert labjobs.idle(60), "a lab job outlived its test"
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture
def external(monkeypatch):
    """This process acts as an API with QUANTA_WORKER=external: it runs no job."""
    monkeypatch.setattr(jobs, "MODE", "external")


@pytest.fixture
def fast_control(monkeypatch):
    monkeypatch.setattr(jobs, "CONTROL_SECONDS", 0.05)


class Gate:
    """Holds a job's work at safe points until opened; counts the safe points."""

    def __init__(self):
        self.opened = threading.Event()
        self.entered = threading.Event()
        self.steps = 0

    def hold(self) -> None:
        self.entered.set()
        while not self.opened.is_set():
            self.steps += 1
            cancel.checkpoint(self.steps, None, "gate steps")
            time.sleep(0.01)

    def wrap(self, original):
        def held(*args, **kwargs):
            self.hold()
            return original(*args, **kwargs)

        return held


@pytest.fixture
def sim_gate(monkeypatch):
    gate = Gate()
    monkeypatch.setattr(market_sim, "simulate", gate.wrap(market_sim.simulate))
    yield gate
    gate.opened.set()


@pytest.fixture
def risk_gate(monkeypatch):
    gate = Gate()
    monkeypatch.setattr(risk.report, "assemble", gate.wrap(risk.report.assemble))
    yield gate
    gate.opened.set()


# ---------------------------------------------------------------- helpers


def ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def start_sim(client, status=202, wait=0, headers=None, **changes) -> dict:
    params = {} if wait is None else {"wait": wait}
    return ok(
        client.post(MARKETS, params=params, json=api_config(**changes), headers=headers or {}),
        status,
    )


def get_job(client, job_id: str) -> dict:
    return ok(client.get(f"{JOBS}/{job_id}"))


def until(condition, timeout=60.0, message="condition"):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, f"timed out waiting for {message}"
        time.sleep(0.02)


def until_state(client, job_id: str, *states: str, timeout=60.0) -> dict:
    found = {}

    def reached():
        found.update(get_job(client, job_id))
        return found["state"] in states

    until(reached, timeout, f"job {job_id} to reach {states}")
    return found


def row(job_id: str) -> LabJob:
    with Session(engine) as db:
        return db.get(LabJob, job_id)


def expire(job_id: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            update(LabJob.__table__)
            .where(LabJob.__table__.c.id == job_id)
            .values(lease_until=time.time() - 1)
        )


def fixture_portfolio(client) -> dict:
    response = client.post(f"{RISK}/portfolios/fixture")
    assert response.status_code in (200, 201), response.text
    return response.json()


def queue_direct(kind: str, owner: str, payload: dict | None = None) -> LabJob:
    with Session(engine) as db:
        job, created = labjobs.submit(db, owner, kind, payload or {"probe": str(uuid.uuid4())})
        assert created
        db.expunge(job)
        return job


# ---------------------------------------------------------------- migration


@both
def test_revision_0011_adds_the_lab_job_table_and_round_trips(make_database):  # noqa: F811
    db = make_database()
    with db.begin() as connection:
        command.upgrade(migrations.config(connection), "0010")
    assert "labjob" not in tables(db)
    with db.begin() as connection:
        command.upgrade(migrations.config(connection), "0011")
    assert "labjob" in tables(db)
    indexes = {i["name"] for i in inspect(db).get_indexes("labjob")}
    assert {"ix_labjob_subject_id", "ix_labjob_owner", "ix_labjob_kind_state_created_at"} <= indexes
    uniques = {u["name"] for u in inspect(db).get_unique_constraints("labjob")}
    assert {"uq_labjob_active_slot", "uq_labjob_owner_idempotency_key"} <= uniques
    with db.begin() as connection:
        connection.execute(
            LabJob.__table__.insert().values(
                id="j1",
                kind="simulation",
                subject_id="s1",
                owner="guest:x",
                active_slot="guest:x|simulation|0",
                state="queued",
                attempts=0,
                max_attempts=2,
                deadline_seconds=120.0,
                request_sha256="r",
                payload={},
                progress={},
                usage={},
                created_at="2026-12-11T00:00:00+00:00",
            )
        )
    # Down drops the table and nothing else; up again builds it empty.
    with db.begin() as connection:
        command.downgrade(migrations.config(connection), "0010")
    assert "labjob" not in tables(db) and "researchjob" in tables(db)
    assert version(db) == "0010"
    with db.begin() as connection:
        command.upgrade(migrations.config(connection), "head")
    assert version(db) == migrations.head()
    with db.connect() as connection:
        assert connection.execute(LabJob.__table__.select()).all() == []
        assert migrations.drift(connection) == []


# ---------------------------------------------------------------- the synchronous answer


def test_a_simulation_runs_as_a_job_and_existing_clients_get_the_same_answer(client):
    created = client.post(MARKETS, json=api_config(seed=31))
    assert created.status_code == 201, created.text
    made = created.json()
    # The body the synchronous path returned, with no job fields mixed in.
    assert made["simulated"] is True and made["headline"]["events"] > 0
    assert "state" not in made and "links" not in made
    with Session(engine) as db:
        job = db.exec(select(LabJob).where(LabJob.subject_id == made["id"])).one()
    assert (job.kind, job.state, job.attempts, job.active_slot) == (
        "simulation",
        "completed",
        1,
        None,
    )
    assert job.usage["wall_seconds"] > 0 and job.progress["unit"] == "session seconds"
    listed = ok(client.get(JOBS, params={"kind": "simulation"}))["jobs"]
    assert [j["id"] for j in listed] == [job.id]
    assert listed[0]["links"]["result"] == f"{MARKETS}/{made['id']}"

    # wait=0: 202 with the job at once; then the job ends and the result loads.
    queued = client.post(MARKETS, params={"wait": 0}, json=api_config(seed=32))
    assert queued.status_code == 202, queued.text
    body = queued.json()
    assert queued.headers["location"] == f"{JOBS}/{body['id']}"
    assert body["kind"] == "simulation" and body["state"] in ("queued", "running", "completed")
    assert body["links"]["self"] == f"{JOBS}/{body['id']}"
    ended = until_state(client, body["id"], "completed")
    assert ended["progress"]["fraction"] == pytest.approx(1.0, abs=0.05)
    assert ended["error"] is None and ended["finished_at"]
    result = ok(client.get(ended["links"]["result"]))
    assert result["id"] == ended["subject_id"] and result["seed"] == 32


def test_refusals_stay_synchronous_or_are_replayed_with_the_same_status(client, monkeypatch):
    ok(client.get(JOBS))  # the guest cookie: an error response does not set it
    # Over a hard limit: 422 with its code, before any job is queued.
    with Session(engine) as db:
        before = len(db.exec(select(LabJob)).all())
    response = client.post(MARKETS, json=api_config(max_events=50))
    assert response.status_code == 422 and response.json()["detail"]["reason"] == "EVENT_LIMIT"
    with Session(engine) as db:
        assert len(db.exec(select(LabJob)).all()) == before
    # The byte quota is checked after the simulation runs: the job fails with the
    # refusal, and the waiting POST raises it as the synchronous path did.
    monkeypatch.setattr(market_sim.datasets, "quota", lambda owner: 1)
    refused = client.post(MARKETS, json=api_config(seed=33))
    assert refused.status_code == 409 and "quota" in refused.json()["detail"], refused.text
    [job] = ok(client.get(JOBS, params={"kind": "simulation"}))["jobs"][:1]
    assert job["state"] == "failed" and job["refusal"]["status"] == 409
    assert job["error"] == refused.json()["detail"]
    # Another owner's portfolio is a 404 before anything is queued.
    with TestClient(app) as other:
        theirs = fixture_portfolio(other)
    assert client.post(f"{RISK}/reports", json={"portfolio_id": theirs["id"]}).status_code == 404


def test_a_job_that_outlasts_the_wait_answers_202(client, sim_gate):
    response = client.post(MARKETS, params={"wait": 0.3}, json=api_config(seed=34))
    assert response.status_code == 202, response.text
    job = response.json()
    assert job["state"] in ("queued", "running")
    sim_gate.opened.set()
    assert until_state(client, job["id"], "completed")["subject_id"] == job["subject_id"]


# ---------------------------------------------------------------- byte-identical results


def test_job_results_are_byte_identical_to_the_synchronous_path():
    owner = f"user:{uuid.uuid4()}"
    config = SimulationConfig.model_validate(api_config(seed=35))
    with Session(engine) as db:
        direct = market_sim.create(db, owner, config)
        job = market_sim.submit(db, owner, config)
        job_id = job.id
    ended = labjobs.wait(engine, job_id, 60)
    assert ended.state == "completed", ended.error
    with Session(engine) as db:
        queued = market_sim.summary(db, owner, ended.subject_id)
        stored = [db.get(Artifact, i) for i in (direct["id"], queued["id"])]
    assert queued["id"] != direct["id"]
    for name in ("result_sha256", "stored_sha256", "config_sha256", "size", "headline"):
        assert queued[name] == direct[name], name
    data = market_sim._path(direct["stored_sha256"]).read_bytes()
    assert hashlib.sha256(data).hexdigest() == stored[0].sha256 == stored[1].sha256
    assert stored[0].provenance == stored[1].provenance

    # A risk report: the same results, methodology, configuration and artifact digest.
    with Session(engine) as db:
        portfolio, _ = risk.load_fixture(db, owner)
        request = risk.ReportCreate.model_validate(
            {"portfolio_id": portfolio["id"], "config": {"seed": 7}}
        )
        sync = risk.create_report(db, owner, request)
        job_id = risk.submit_report(db, owner, request).id
    ended = labjobs.wait(engine, job_id, 60)
    assert ended.state == "completed", ended.error
    with Session(engine) as db:
        async_ = risk.get_report(db, owner, ended.subject_id)
    for name in ("results", "methodology", "config", "config_sha256", "seed"):
        assert provenance.canonical(async_[name]) == provenance.canonical(sync[name]), name
    assert async_["artifact"]["sha256"] == sync["artifact"]["sha256"]
    assert sync["provenance"]["execution"] == risk.SYNCHRONOUS
    assert async_["provenance"]["execution"] == risk.QUEUED

    # An ingestion: the same version content and statistics.
    rows = [bar_row(d, 40 + i) for i, d in enumerate(days(7))]
    data = csv_rows(*rows)
    versions = []
    for queued_path in (False, True):
        settings = ingestion.IngestSettings(
            name=f"identical-{queued_path}-{uuid.uuid4().hex[:6]}", format="csv", page_rows=3
        )
        adapter = ingestion.adapters.build(settings, data, None, "same.csv")
        with Session(engine) as db:
            if queued_path:
                job_id = ingestion.submit(db, owner, adapter, settings).id
                ended = labjobs.wait(engine, job_id, 60)
                assert ended.state == "completed", ended.error
                record = ingestion.job(db, owner, ended.subject_id)
            else:
                record = ingestion.start(db, owner, adapter, settings)
        assert record["state"] == "completed"
        versions.append(record)
    assert versions[0]["stats"] == versions[1]["stats"]
    assert versions[0]["checkpoint"] == versions[1]["checkpoint"]
    assert versions[0]["quality"] == versions[1]["quality"]
    assert versions[0]["version"]["sha256"] == versions[1]["version"]["sha256"]


# ---------------------------------------------------------------- slots


def test_a_long_simulation_blocks_neither_a_research_run_nor_a_risk_report(
    client, sim_gate, fast_control
):
    job = start_sim(client, seed=36)
    assert sim_gate.entered.wait(30)
    until_state(client, job["id"], "running")
    # Progress is written by the worker's control loop, a moment after the job starts.
    until(
        lambda: get_job(client, job["id"])["progress"].get("unit") == "gate steps",
        message="progress in gate steps",
    )
    # A research run, in its own queue, completes while the simulation runs.
    _, run = completed(client)
    assert run["status"] == "completed"
    # A risk report, in its own slot, too.
    held = fixture_portfolio(client)
    report = ok(client.post(f"{RISK}/reports", json={"portfolio_id": held["id"]}), 201)
    assert report["id"]
    assert get_job(client, job["id"])["state"] == "running"
    sim_gate.opened.set()
    assert until_state(client, job["id"], "completed")["error"] is None


def test_claims_are_per_kind_atomic_and_fenced(external):
    owner = f"user:{uuid.uuid4()}"
    sim = queue_direct("simulation", owner)
    report = queue_direct("risk_report", owner)
    # A worker claims jobs of one kind only.
    held = labjobs.claim(engine, "w-risk", "risk_report")
    assert held.job_id == report.id and held.kind == "risk_report"
    assert labjobs.claim(engine, "w-risk", "risk_report") is None
    # Many workers race for one job: exactly one wins.
    with ThreadPool(8) as pool:
        wins = [
            w
            for w in pool.map(lambda i: labjobs.claim(engine, f"w{i}", "simulation"), range(8))
            if w
        ]
    assert len(wins) == 1 and wins[0].job_id == sim.id
    # A write by a worker that no longer holds its job changes nothing.
    expire(sim.id)
    assert labjobs.recover(engine)["requeued"] >= 1
    assert labjobs.finish(engine, wins[0], "completed") is False
    assert labjobs.renew(engine, wins[0], extend=True) is None
    assert row(sim.id).state == "queued"
    for job_id in (sim.id, report.id):
        with Session(engine) as db:
            labjobs.cancel(db, owner, job_id)


class ThreadPool:
    def __init__(self, size: int):
        from concurrent.futures import ThreadPoolExecutor

        self.pool = ThreadPoolExecutor(size)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.pool.shutdown(wait=True)

    def map(self, fn, items):
        return list(self.pool.map(fn, items))


# ---------------------------------------------------------------- leases and retries


def test_an_expired_lease_requeues_the_job_until_its_retry_cap(external, monkeypatch):
    monkeypatch.setitem(
        labjobs.POLICIES, "simulation", replace(labjobs.POLICIES["simulation"], attempts=2)
    )
    owner = f"user:{uuid.uuid4()}"
    job = queue_direct("simulation", owner, {"config": api_config(seed=37)})
    assert row(job.id).max_attempts == 2
    first = labjobs.claim(engine, "dead-1", "simulation", job.id)
    assert first.attempts == 1
    expire(job.id)
    assert labjobs.recover(engine) == {"requeued": 1, "failed": 0, "cancelled": 0}
    assert (row(job.id).state, row(job.id).attempts) == ("queued", 1)
    second = labjobs.claim(engine, "dead-2", "simulation", job.id)
    assert second.attempts == 2
    expire(job.id)
    assert labjobs.recover(engine)["failed"] == 1
    ended = row(job.id)
    assert (ended.state, ended.error, ended.active_slot) == ("failed", labjobs.INTERRUPTED, None)

    # A requeued job runs to completion on another worker and is stored once.
    again = queue_direct("simulation", owner, {"config": api_config(seed=38)})
    labjobs.claim(engine, "dead-3", "simulation", again.id)
    expire(again.id)
    labjobs.recover(engine)
    worker = lab_worker.LabWorker(name="alive")
    assert worker.run_job("simulation", again.id)
    done = row(again.id)
    assert (done.state, done.attempts, done.worker_id) == ("completed", 2, "alive")
    with Session(engine) as db:
        assert db.get(Artifact, done.subject_id).owner == owner
    # Run again (a worker that lost its lease after storing): nothing is stored twice.
    with Session(engine) as db:
        db.exec(
            update(LabJob.__table__).where(LabJob.__table__.c.id == again.id).values(state="queued")
        )
        db.commit()
    assert worker.run_job("simulation", again.id)
    with Session(engine) as db:
        assert len(db.exec(select(Artifact).where(Artifact.id == done.subject_id)).all()) == 1
    worker.close()


def test_a_recovered_ingestion_resumes_from_its_last_saved_page(client, external, monkeypatch):
    rows = [bar_row(d, 50 + i) for i, d in enumerate(days(6))]
    queued = ok(
        client.post(
            f"{DATA}/ingest",
            params={"format": "csv", "name": f"recover-{uuid.uuid4().hex[:6]}", "page_rows": 2},
            content=csv_rows(*rows),
            headers={"Content-Type": "application/octet-stream"},
        ),
        202,
    )
    record = ok(client.get(f"{DATA}/jobs/{queued['subject_id']}"))
    assert record["state"] == "queued" and record["job"]["id"] == queued["id"]
    held = labjobs.claim(engine, "dead", "ingestion", queued["id"])
    expire(held.job_id)
    labjobs.recover(engine)
    assert ok(client.get(f"{DATA}/jobs/{queued['subject_id']}"))["state"] == "queued"
    monkeypatch.setattr(jobs, "MODE", "embedded")
    worker = lab_worker.LabWorker(name="resumer")
    assert worker.run_job("ingestion", queued["id"])
    worker.close()
    record = ok(client.get(f"{DATA}/jobs/{queued['subject_id']}"))
    assert record["state"] == "completed" and record["stats"]["accepted"] == 6
    assert record["job"]["state"] == "completed" and record["job"]["attempts"] == 2


# ---------------------------------------------------------------- cancellation


def test_cancelling_a_queued_job_ends_it_at_once(client, external):
    job = start_sim(client, seed=39)
    assert job["state"] == "queued"
    cancelled = ok(client.post(f"{JOBS}/{job['id']}/cancel"), 202)
    assert cancelled["state"] == "cancelled" and cancelled["error"] == labjobs.CANCELLED_QUEUED
    assert row(job["id"]).active_slot is None and row(job["id"]).attempts == 0
    # Idempotent, and no worker claims it afterwards.
    assert ok(client.post(f"{JOBS}/{job['id']}/cancel"), 202)["state"] == "cancelled"
    assert labjobs.claim(engine, "late", "simulation", job["id"]) is None
    assert client.get(f"{MARKETS}/{job['subject_id']}").status_code == 404
    # The owner's slot is free again.
    start_sim(client, seed=40)
    # Another owner can neither see nor cancel it.
    with TestClient(app) as other:
        assert other.get(f"{JOBS}/{job['id']}").status_code == 404
        assert other.post(f"{JOBS}/{job['id']}/cancel").status_code == 404
    for one in ok(client.get(JOBS, params={"active": True}))["jobs"]:
        client.post(f"{JOBS}/{one['id']}/cancel")


def test_cancelling_a_running_simulation_stops_it_at_a_safe_point(client, sim_gate, fast_control):
    job = start_sim(client, seed=41)
    assert sim_gate.entered.wait(30)
    until_state(client, job["id"], "running")
    cancelling = ok(client.post(f"{JOBS}/{job['id']}/cancel"), 202)
    assert cancelling["state"] in ("cancelling", "cancelled")
    ended = until_state(client, job["id"], "cancelled")
    assert ended["error"] == labjobs.CANCELLED_RUNNING and ended["usage"]["wall_seconds"] > 0
    assert row(job["id"]).active_slot is None
    assert client.get(f"{MARKETS}/{job['subject_id']}").status_code == 404
    assert client.get(MARKETS).json() == []


def test_cancelling_a_running_risk_report_stores_nothing(client, risk_gate, fast_control):
    held = fixture_portfolio(client)
    job = ok(
        client.post(f"{RISK}/reports", params={"wait": 0}, json={"portfolio_id": held["id"]}), 202
    )
    assert risk_gate.entered.wait(30)
    until_state(client, job["id"], "running")
    ok(client.post(f"{JOBS}/{job['id']}/cancel"), 202)
    assert until_state(client, job["id"], "cancelled")["error"] == labjobs.CANCELLED_RUNNING
    with Session(engine) as db:
        assert db.get(RiskReport, job["subject_id"]) is None


def test_an_ingestion_is_cancelled_between_pages_and_resumes(client, fast_control, monkeypatch):
    original = ingestion.adapters.CsvAdapter.page
    gate = threading.Event()

    def slow_page(self, cursor, first_row):
        if cursor:  # after the first page
            gate.wait(5)
        return original(self, cursor, first_row)

    monkeypatch.setattr(ingestion.adapters.CsvAdapter, "page", slow_page)
    rows = [bar_row(d, 60 + i) for i, d in enumerate(days(6))]
    params = {"format": "csv", "name": f"cancel-{uuid.uuid4().hex[:6]}", "page_rows": 2, "wait": 0}
    job = ok(
        client.post(
            f"{DATA}/ingest",
            params=params,
            content=csv_rows(*rows),
            headers={"Content-Type": "application/octet-stream"},
        ),
        202,
    )
    until(lambda: get_job(client, job["id"])["progress"].get("done") == 1, message="page 1")
    record = ok(client.post(f"{DATA}/jobs/{job['subject_id']}/cancel"), 202)
    assert record["job"]["state"] in ("cancelling", "cancelled")
    # The worker's control loop sees the cancel within CONTROL_SECONDS (0.05 s here);
    # let it trip the job before page 2 is released, or the last page could finish first.
    time.sleep(0.5)
    gate.set()
    assert until_state(client, job["id"], "cancelled")["error"] == labjobs.CANCELLED_RUNNING
    record = ok(client.get(f"{DATA}/jobs/{job['subject_id']}"))
    assert record["state"] == "failed" and record["resumable"] is True
    assert "Cancelled by its owner after page" in record["error"]
    # Nothing to cancel now; a resume continues from the saved page.
    assert client.post(f"{DATA}/jobs/{job['subject_id']}/cancel").status_code == 409
    resumed = ok(client.post(f"{DATA}/jobs/{job['subject_id']}/resume"))
    assert resumed["state"] == "completed" and resumed["stats"]["accepted"] == 6
    assert resumed["stats"]["duplicates_dropped"] == 0


def test_a_cancel_after_the_last_safe_point_stores_nothing(external):
    """The owner cancels while the job stores its result: the store's transaction sees
    `cancelling`, rolls back, and the job ends cancelled with no simulation stored."""
    owner = f"user:{uuid.uuid4()}"
    job = queue_direct("simulation", owner, {"config": api_config(seed=39)})
    held = labjobs.claim(engine, "w-late-cancel", "simulation", job.id)
    assert held is not None
    with Session(engine) as db:
        labjobs.cancel(db, owner, job.id)
    assert row(job.id).state == "cancelling"
    with pytest.raises(Stopped) as stopped:
        market_sim.run_job(engine, held)
    assert stopped.value.reason == "cancelled"
    with Session(engine) as db:
        assert db.get(Artifact, held.subject_id) is None
    lab_worker._stopped(engine, held, stopped.value.reason)
    ended = row(job.id)
    assert (ended.state, ended.error, ended.active_slot) == (
        "cancelled",
        labjobs.CANCELLED_RUNNING,
        None,
    )


# ---------------------------------------------------------------- deadlines


def test_a_job_past_its_deadline_fails_and_guests_get_the_shorter_one(
    client, sim_gate, fast_control, monkeypatch
):
    policy = replace(labjobs.POLICIES["simulation"], deadline=300.0, guest_deadline=1.0)
    monkeypatch.setitem(labjobs.POLICIES, "simulation", policy)
    assert policy.deadline_for("guest:abc") == 1.0 and policy.deadline_for("user:1") == 300.0
    # A guest deadline longer than the kind's deadline never extends it.
    assert replace(policy, guest_deadline=5000.0).deadline_for("guest:abc") == 300.0
    job = start_sim(client, seed=42)  # the test client is a guest
    assert job["deadline_seconds"] == 1.0
    ended = until_state(client, job["id"], "failed", timeout=30)
    assert ended["error"] == "The simulation exceeded its 1-second deadline and was stopped."
    assert 0.9 <= ended["usage"]["wall_seconds"] < 30
    assert row(job["id"]).active_slot is None
    # An account gets the longer deadline.
    signup(client)
    sim_gate.opened.set()
    account_job = start_sim(client, seed=43)
    assert account_job["deadline_seconds"] == 300.0
    until_state(client, account_job["id"], "completed")


def test_an_ingestion_past_its_deadline_is_paused(client, fast_control, monkeypatch):
    policy = replace(labjobs.POLICIES["ingestion"], deadline=0.5, guest_deadline=0.5)
    monkeypatch.setitem(labjobs.POLICIES, "ingestion", policy)
    original = ingestion.adapters.CsvAdapter.page

    def slow_page(self, cursor, first_row):
        time.sleep(0.3)
        return original(self, cursor, first_row)

    monkeypatch.setattr(ingestion.adapters.CsvAdapter, "page", slow_page)
    rows = [bar_row(d, 70 + i) for i, d in enumerate(days(8))]
    params = {"format": "csv", "name": f"late-{uuid.uuid4().hex[:6]}", "page_rows": 1, "wait": 0}
    job = ok(
        client.post(
            f"{DATA}/ingest",
            params=params,
            content=csv_rows(*rows),
            headers={"Content-Type": "application/octet-stream"},
        ),
        202,
    )
    ended = until_state(client, job["id"], "failed", timeout=30)
    assert "deadline" in ended["error"]
    record = ok(client.get(f"{DATA}/jobs/{job['subject_id']}"))
    assert record["state"] == "paused" and record["resumable"] is True
    assert 0 < record["checkpoint"]["pages_done"] < 8


# ---------------------------------------------------------------- admission


def test_per_owner_caps_and_the_queue_cap(client, external, monkeypatch):
    first = start_sim(client, seed=44)
    refused = client.post(MARKETS, params={"wait": 0}, json=api_config(seed=45))
    assert refused.status_code == 429, refused.text
    assert "1 simulation queued or running" in refused.json()["detail"]
    assert refused.headers["retry-after"] == "5"
    # Another kind has its own slot.
    held = fixture_portfolio(client)
    report = ok(
        client.post(f"{RISK}/reports", params={"wait": 0}, json={"portfolio_id": held["id"]}), 202
    )
    # An account may have more at once.
    with TestClient(app) as account:
        signup(account)
        cap = labjobs.POLICIES["simulation"].active
        made = [start_sim(account, seed=50 + i) for i in range(cap)]
        assert (
            account.post(MARKETS, params={"wait": 0}, json=api_config(seed=60)).status_code == 429
        )
        for one in made:
            ok(account.post(f"{JOBS}/{one['id']}/cancel"), 202)
    # The kind's queue across all owners: 503.
    monkeypatch.setitem(
        labjobs.POLICIES, "simulation", replace(labjobs.POLICIES["simulation"], queue=1)
    )
    with TestClient(app) as other:
        full = other.post(MARKETS, params={"wait": 0}, json=api_config(seed=61))
        assert full.status_code == 503 and "queue of simulations is full" in full.json()["detail"]
    for job in (first, report):
        ok(client.post(f"{JOBS}/{job['id']}/cancel"), 202)
    start_sim(client, seed=62)  # the slot is free again
    for one in ok(client.get(JOBS, params={"active": True}))["jobs"]:
        client.post(f"{JOBS}/{one['id']}/cancel")


def test_the_cap_holds_when_two_requests_race(external):
    owner = f"guest:{uuid.uuid4()}"

    def attempt(i):
        try:
            with Session(engine) as db:
                return labjobs.submit(db, owner, "simulation", {"n": i})[0].id
        except Exception as error:  # noqa: BLE001
            return getattr(error, "status_code", repr(error))

    with ThreadPool(6) as pool:
        outcomes = pool.map(attempt, range(6))
    made = [o for o in outcomes if isinstance(o, str)]
    assert len(made) == 1, outcomes
    assert sorted(o for o in outcomes if not isinstance(o, str)) == [429] * 5
    with Session(engine) as db:
        labjobs.cancel(db, owner, made[0])


def test_the_same_idempotency_key_returns_the_same_job(client, external):
    key = {"Idempotency-Key": f"sim-{uuid.uuid4()}"}
    first = start_sim(client, seed=63, headers=key)
    again = start_sim(client, seed=63, headers=key)
    assert again["id"] == first["id"] and again["subject_id"] == first["subject_id"]
    with Session(engine) as db:
        assert (
            len(
                db.exec(
                    select(LabJob).where(LabJob.idempotency_key == key["Idempotency-Key"])
                ).all()
            )
            == 1
        )
    # The same key for a different request, or another kind, is refused.
    other = client.post(MARKETS, params={"wait": 0}, json=api_config(seed=64), headers=key)
    assert other.status_code == 409 and "already used" in other.json()["detail"]
    held = fixture_portfolio(client)
    report = client.post(
        f"{RISK}/reports", params={"wait": 0}, json={"portfolio_id": held["id"]}, headers=key
    )
    assert report.status_code == 409
    # Once the job ended, the key still names it, and a waiting POST gets the result.
    worker = lab_worker.LabWorker(name="keyed")
    assert worker.run_job("simulation", first["id"])
    worker.close()
    replayed = client.post(MARKETS, json=api_config(seed=63), headers=key)
    assert replayed.status_code == 201 and replayed.json()["id"] == first["subject_id"]
    for bad in ("has space", "x" * (jobs.KEY_MAX + 1)):
        assert (
            client.post(MARKETS, json=api_config(), headers={"Idempotency-Key": bad}).status_code
            == 422
        )


# ---------------------------------------------------------------- the external worker


def test_the_worker_process_runs_lab_jobs(client, external):
    job = start_sim(client, seed=65)
    report_portfolio = fixture_portfolio(client)
    report = ok(
        client.post(
            f"{RISK}/reports", params={"wait": 0}, json={"portfolio_id": report_portfolio["id"]}
        ),
        202,
    )
    finished = subprocess.run(
        [sys.executable, "-m", "quanta.execution.worker", "--once"],
        cwd=BACKEND,
        env=worker_env(QUANTA_WORKER="external"),
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert finished.returncode == 0, finished.stderr[-2000:]
    assert get_job(client, job["id"])["state"] == "completed"
    assert get_job(client, report["id"])["state"] == "completed"
    assert ok(client.get(f"{MARKETS}/{job['subject_id']}"))["seed"] == 65
    assert ok(client.get(f"{RISK}/reports/{report['subject_id']}"))["id"] == report["subject_id"]


# ---------------------------------------------------------------- safe points


def test_the_simulation_loop_and_monte_carlo_stop_at_their_safe_points():
    seen = []

    def stop_on_third(done, total, unit):
        seen.append((done, total, unit))
        if len(seen) == 3:
            raise Stopped("cancelled")

    config = SimulationConfig.model_validate(api_config(seed=66))
    with cancel.watching(stop_on_third), pytest.raises(Stopped):
        simulate(config)
    assert [unit for *_, unit in seen] == ["session seconds"] * 3
    assert seen[0][1] == config.session.end_s and seen[0][0] <= seen[2][0]
    # Outside a job, the safe points do nothing and change nothing.
    assert simulate(config)[0]["result_sha256"] == simulate(config)[0]["result_sha256"]

    seen.clear()
    history = [[0.01 * ((i * 7) % 5 - 2), 0.005 * ((i * 3) % 7 - 3)] for i in range(80)]
    mc = montecarlo.MonteCarloConfig(simulations=200, ci_resamples=100)
    with cancel.watching(stop_on_third), pytest.raises(Stopped):
        montecarlo.run(history, [0.5, 0.5], 1e6, mc, [0.95], 10, 1)
    assert seen[0] == (0, 10, "Monte Carlo steps")
    plain = montecarlo.run(history, [0.5, 0.5], 1e6, mc, [0.95], 10, 1)
    counted = []
    with cancel.watching(lambda *p: counted.append(p)):
        watched = montecarlo.run(history, [0.5, 0.5], 1e6, mc, [0.95], 10, 1)
    assert provenance.canonical(watched) == provenance.canonical(plain)
    assert ("bootstrap resamples" in {p[2] for p in counted}) and len(counted) == 10 + 4


# ---------------------------------------------------------------- listing, policies, legacy


def test_policies_list_every_kind_and_guests_get_less(client):
    found = ok(client.get(f"{JOBS}/policies"))
    assert set(found["kinds"]) == {"research_run", "simulation", "risk_report", "ingestion", "stream"}
    assert found["wait_seconds"] == labjobs.WAIT_SECONDS
    for kind in labjobs.KINDS:
        rule = labjobs.policy(kind)
        assert 0 < rule.guest_active < rule.active, kind
        assert 0 < rule.deadline_for("guest:x") < rule.deadline_for("user:x"), kind
        assert rule.attempts >= 1 and rule.concurrency >= 1
    assert found["kinds"]["research_run"]["deadline_seconds"] == jobs.RUN_DEADLINE
    assert ok(client.get(f"{MARKETS}/defaults"))["run"] == "queued"


def test_research_jobs_are_listed_with_the_lab_jobs(client):
    _, run = completed(client)
    limiter.records.clear()
    listed = ok(client.get(JOBS, params={"kind": "research_run"}))["jobs"]
    assert [(j["kind"], j["subject_id"], j["state"]) for j in listed] == [
        ("research_run", run["id"], "completed")
    ]
    assert listed[0]["links"]["cancel"] == f"/api/v1/research/runs/{run['id']}/cancel"
    every = ok(client.get(JOBS))["jobs"]
    assert {j["kind"] for j in every} == {"research_run"}


def test_results_stored_before_jobs_load_unchanged(client):
    """A simulation, report or ingestion made by the synchronous path has no job."""
    owner_client = client
    made = ok(owner_client.post(MARKETS, json=api_config(seed=67)), 201)
    with Session(engine) as db:
        for job in db.exec(select(LabJob).where(LabJob.subject_id == made["id"])).all():
            db.delete(job)
        db.commit()
    assert ok(client.get(f"{MARKETS}/{made['id']}"))["id"] == made["id"]
    assert ok(client.get(f"{MARKETS}/{made['id']}/analytics"))["id"] == made["id"]
    assert ok(client.post(f"{MARKETS}/{made['id']}/replay"))["identical"] is True
    assert ok(client.get(JOBS, params={"kind": "simulation"}))["jobs"] == []
    # Deleting a simulation deletes its ended jobs.
    again = ok(client.post(MARKETS, json=api_config(seed=68)), 201)
    assert client.delete(f"{MARKETS}/{again['id']}").status_code == 204
    with Session(engine) as db:
        assert db.exec(select(LabJob).where(LabJob.subject_id == again["id"])).all() == []
