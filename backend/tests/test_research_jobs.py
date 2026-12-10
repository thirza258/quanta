"""Research jobs and workers (M3): the job table, cancellation, deadlines, recovery.

Every run gets a ResearchJob row. A worker claims it atomically, holds it under a
lease, and stops it when its owner cancels it or its deadline passes. These tests run
the embedded worker of this process unless they switch to external mode, where only
`python -m quanta.execution.worker` may execute a run.

Tests that need a long run slow every sandbox process down by one second
(`slow_sandbox`): the real runner, control and kill path, with a process that is
reliably alive when the test acts on it.
"""

import os
import signal
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from quanta.core.limits import limiter
from quanta.db import migrations
from quanta.db.models import ResearchJob, ResearchRun
from quanta.db.session import engine, initialize
from quanta.execution import control, worker
from quanta.services import experiments, jobs
from sqlalchemy import create_engine, inspect, update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, select
from test_lineage import BACKEND
from test_research_registry import (
    API,
    HeldJobs,
    body,
    completed,
    create,
    edit_run,
    finish,
    get,
    rerun,
    small_spec,
    wait,
)

SLOW_LOOP = """def strategy(data, params):
    total = 0
    for j in range(8):
        for i in range(10000):
            total = total + 1
    fast = sma(data["close"], params["fast"])
    slow = sma(data["close"], params["slow"])
    return fast > slow
"""


# ---------------------------------------------------------------- fixtures


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture
def held(monkeypatch):
    jobs_ = HeldJobs(experiments.JOBS)
    monkeypatch.setattr(experiments, "JOBS", jobs_)
    yield jobs_
    jobs_.release()


@pytest.fixture
def external(monkeypatch):
    """This process acts as an API with QUANTA_WORKER=external: it runs no job."""
    monkeypatch.setattr(jobs, "MODE", "external")


@pytest.fixture
def fast_control(monkeypatch):
    monkeypatch.setattr(jobs, "CONTROL_SECONDS", 0.05)


@pytest.fixture
def slow_sandbox(monkeypatch):
    """Every sandbox process sleeps a second before it starts; returns them all."""
    started: list[subprocess.Popen] = []
    original = control.spawn

    def spawn(command, **options):
        process = original(["/bin/sh", "-c", 'sleep 1; exec "$0" "$@"', *command], **options)
        started.append(process)
        return process

    monkeypatch.setattr(control, "spawn", spawn)
    return started


# ---------------------------------------------------------------- helpers


def job_of(run_id: str) -> ResearchJob:
    with Session(engine) as db:
        return db.exec(select(ResearchJob).where(ResearchJob.run_id == run_id)).one()


def run_row(run_id: str) -> ResearchRun:
    with Session(engine) as db:
        return db.get(ResearchRun, run_id)


def cancel(client, run_id, status=202) -> dict:
    response = client.post(f"{API}/runs/{run_id}/cancel")
    assert response.status_code == status, response.text
    return response.json()


def until(condition, timeout=60.0, message="condition"):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, f"timed out waiting for {message}"
        time.sleep(0.02)


def all_reaped(processes) -> bool:
    return all(process.poll() is not None for process in processes)


def worker_env(**extra) -> dict:
    env = {**os.environ, "PYTHONPATH": str(BACKEND), **extra}
    for name in ("REDIS_URL", "QUANTA_ENGINE_CORPUS"):
        env.pop(name, None)
    return env


def expire(job_id: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            update(ResearchJob.__table__)
            .where(ResearchJob.__table__.c.id == job_id)
            .values(lease_until=time.time() - 1)
        )


# ---------------------------------------------------------------- the job record


def test_a_run_gets_a_job_that_records_its_state_and_usage(client):
    detail, run = completed(client)
    job = run["job"]
    assert job["state"] == "completed" and job["attempts"] == 1 and job["error"] is None
    assert job["created_at"] and job["started_at"] and job["finished_at"]
    assert job["deadline_at"] is not None
    usage = job["usage"]
    assert usage["wall_seconds"] > 0 and usage["cpu_seconds"] > 0
    assert usage["sandbox_processes"] > 0
    assert "worker_id" not in job  # the worker's host and process stay internal
    # The detail and its run list carry the same job, additively.
    assert detail["current"]["job"] == job
    assert detail["runs"][0]["job"] == job
    # Ended jobs free the owner's admission slot.
    row = job_of(run["id"])
    assert row.active_owner is None and row.lease_until is None


def test_a_reader_settling_a_dead_run_ends_its_job(client, held):
    detail = create(client)
    run_id = detail["active_run"]["id"]
    assert detail["active_run"]["job"]["state"] == "queued"
    edit_run(run_id, heartbeat_at=time.time() - experiments.STALE_QUEUED - 5)
    run = client.get(f"{API}/runs/{run_id}").json()
    assert run["status"] == "interrupted"
    assert run["job"]["state"] == "failed" and run["job"]["error"] == jobs.INTERRUPTED
    assert job_of(run_id).active_owner is None
    held.release()  # the held job finds nothing to claim
    assert job_of(run_id).state == "failed"


# ---------------------------------------------------------------- cancellation


def test_cancelling_a_running_job_kills_its_sandbox_process(client, fast_control, slow_sandbox):
    detail = create(client)
    run_id = detail["active_run"]["id"]
    until(lambda: any(p.poll() is None for p in slow_sandbox), message="a live sandbox process")
    assert run_row(run_id).status == "running"

    cancelling = cancel(client, run_id)
    assert cancelling["job"]["state"] == "cancelling"
    assert cancelling["status"] == "running"  # until the worker has stopped it

    run = wait(client, run_id)
    assert (run["status"], run["stage"]) == ("failed", "cancelled")
    assert run["error"] == jobs.CANCELLED_RUNNING and run["results"] is None
    assert run["job"]["state"] == "cancelled" and run["job"]["error"] == jobs.CANCELLED_RUNNING
    assert run["job"]["usage"]["sandbox_processes"] >= 1
    # The process it was running was killed, not waited for, and every process it
    # started is gone. No new one starts afterwards.
    until(lambda: all_reaped(slow_sandbox), 10, "the sandbox processes to end")
    assert any(p.returncode == -signal.SIGKILL for p in slow_sandbox)
    started = len(slow_sandbox)
    time.sleep(0.3)
    assert len(slow_sandbox) == started
    # Idempotent: cancelling again changes nothing.
    again = cancel(client, run_id)
    assert again["job"]["state"] == "cancelled" and again["status"] == "failed"
    detail = get(client, detail["id"])
    assert detail["active"] is False and detail["status"] == "FAILED"
    assert job_of(run_id).active_owner is None


def test_cancelling_a_queued_job_ends_it_at_once(client, held):
    detail = create(client)
    run_id = detail["active_run"]["id"]
    run = cancel(client, run_id)
    assert run["job"]["state"] == "cancelled" and run["job"]["error"] == jobs.CANCELLED_QUEUED
    assert (run["status"], run["stage"], run["error"]) == (
        "failed",
        "cancelled",
        jobs.CANCELLED_QUEUED,
    )
    assert run["finished_at"]
    held.release()  # its job was cancelled before a worker claimed it
    assert run_row(run_id).status == "failed"
    assert job_of(run_id).state == "cancelled" and job_of(run_id).attempts == 0
    # The owner may start again at once.
    assert finish(client, client.post(f"{API}/experiments/{detail['id']}/runs").json()["id"])


def test_only_the_owner_may_cancel_a_run(client):
    detail, run = completed(client)
    cancel(client, str(uuid.uuid4()), status=404)
    from fastapi.testclient import TestClient
    from quanta.main import app

    with TestClient(app) as outsider:
        response = outsider.post(f"{API}/runs/{run['id']}/cancel")
        assert response.status_code == 404, response.text
    # Cancelling a completed run changes nothing.
    ended = cancel(client, run["id"])
    assert ended["status"] == "completed" and ended["job"]["state"] == "completed"


# ---------------------------------------------------------------- deadline


def test_a_run_past_its_deadline_fails_with_a_clear_error(
    client, monkeypatch, fast_control, slow_sandbox
):
    monkeypatch.setattr(jobs, "RUN_DEADLINE", 1.5)
    detail = create(client)
    run = wait(client, detail["active_run"]["id"])
    message = "The run exceeded its 1.5-second deadline and was stopped."
    assert (run["status"], run["stage"], run["error"]) == ("failed", "failed", message)
    assert run["job"]["state"] == "failed" and run["job"]["error"] == message
    assert 1.0 <= run["job"]["usage"]["wall_seconds"] < 30
    until(lambda: all_reaped(slow_sandbox), 10, "the sandbox processes to end")
    assert get(client, detail["id"])["active"] is False


# ---------------------------------------------------------------- idempotency


def test_the_same_idempotency_key_returns_the_same_run_and_job(client, held):
    detail = create(client, run=False)
    start = f"{API}/experiments/{detail['id']}/runs"
    key = {"Idempotency-Key": f"start-{uuid.uuid4()}"}
    first = client.post(start, headers=key)
    assert first.status_code == 202, first.text
    first = first.json()
    again = client.post(start, headers=key)
    assert again.status_code == 202, again.text
    assert again.json()["id"] == first["id"] and again.json()["job"]["id"] == first["job"]["id"]
    assert len(get(client, detail["id"])["runs"]) == 1
    # Without the key, the owner's second run is refused while the first is active.
    assert client.post(start).status_code == 409
    # The same key on a different request is refused, not answered with this run.
    other = create(client, run=False, title="Another question")
    response = client.post(f"{API}/experiments/{other['id']}/runs", headers=key)
    assert response.status_code == 409 and "already used" in response.json()["detail"]
    held.release()
    run = finish(client, first["id"])
    limiter.records.clear()
    # After the run ended the key still names it.
    replay = client.post(start, headers=key).json()
    assert replay["id"] == run["id"] and replay["status"] == "completed"

    # A rerun and a create-and-run with a key are not repeated either.
    rerun_key = {"Idempotency-Key": f"rerun-{uuid.uuid4()}"}
    copy = client.post(f"{API}/runs/{run['id']}/rerun", headers=rerun_key).json()
    assert (
        client.post(f"{API}/runs/{run['id']}/rerun", headers=rerun_key).json()["id"] == copy["id"]
    )
    held.release()
    finish(client, copy["id"])
    create_key = {"Idempotency-Key": f"create-{uuid.uuid4()}"}
    payload = body(title="Registered once")
    made = client.post(f"{API}/experiments", json=payload, headers=create_key)
    assert made.status_code == 201, made.text
    remade = client.post(f"{API}/experiments", json=payload, headers=create_key)
    assert remade.status_code == 201 and remade.json()["id"] == made.json()["id"]
    titles = [e["title"] for e in client.get(f"{API}/experiments").json()["experiments"]]
    assert titles.count("Registered once") == 1
    held.release()
    finish(client, made.json()["active_run"]["id"])
    limiter.records.clear()
    for bad in ("has space", "x" * (jobs.KEY_MAX + 1)):
        response = client.post(start, headers={"Idempotency-Key": bad})
        assert response.status_code == 422, (bad, response.text)


# ---------------------------------------------------------------- admission


def test_admission_lives_in_the_job_table(client, monkeypatch, external):
    # Another process's active job counts towards the queue cap.
    foreign = jobs.new("guest:another-process", str(uuid.uuid4()), None)
    foreign_id = foreign.id
    with Session(engine) as db:
        db.add(foreign)
        db.commit()
    try:
        monkeypatch.setattr(experiments, "MAX_PENDING", 1)
        detail = create(client, run=False)
        response = client.post(f"{API}/experiments/{detail['id']}/runs")
        assert response.status_code == 503 and "queue is full" in response.json()["detail"]
        # A second active job for one owner is refused by the database itself, which
        # holds across API processes.
        with Session(engine) as db:
            db.add(jobs.new("guest:another-process", str(uuid.uuid4()), None))
            with pytest.raises(IntegrityError):
                db.commit()
    finally:
        with Session(engine) as db:
            db.delete(db.get(ResearchJob, foreign_id))
            db.commit()


def test_two_workers_never_claim_the_same_job(tmp_path):
    url = f"sqlite:///{tmp_path / 'claims.db'}"
    setup = create_engine(url)
    initialize(setup)
    ids = []
    with Session(setup) as db:
        for i in range(40):
            job = jobs.new(f"owner-{i}", str(uuid.uuid4()), None)
            ids.append(job.id)
            db.add(job)
        db.commit()
    # Separate engines, as separate worker processes would have.
    engines = [create_engine(url, connect_args={"check_same_thread": False}) for _ in range(2)]
    barrier = threading.Barrier(2)
    claimed: dict[int, list[str]] = {0: [], 1: []}

    def drain(i):
        barrier.wait()
        while (held := jobs.claim(engines[i], f"worker-{i}")) is not None:
            claimed[i].append(held.job_id)

    threads = [threading.Thread(target=drain, args=(i,)) for i in (0, 1)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(60)
    assert not set(claimed[0]) & set(claimed[1])
    assert sorted(claimed[0] + claimed[1]) == sorted(ids)

    # One queued job, two workers asking for it at the same instant: one wins.
    for _ in range(10):
        with Session(setup) as db:
            job = jobs.new(f"contested-{uuid.uuid4()}", str(uuid.uuid4()), None)
            db.add(job)
            db.commit()
            job_id = job.id
        barrier = threading.Barrier(2)
        won: list = []

        def contend(i, job_id=job_id, barrier=barrier, won=won):
            barrier.wait()
            won.append(jobs.claim(engines[i], f"worker-{i}", job_id))

        threads = [threading.Thread(target=contend, args=(i,)) for i in (0, 1)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        assert sum(held is not None for held in won) == 1
        with Session(setup) as db:
            row = db.get(ResearchJob, job_id)
            assert (row.state, row.attempts) == ("running", 1)
    for each in (setup, *engines):
        each.dispose()


# ---------------------------------------------------------------- recovery


def test_an_expired_lease_is_recovered(client, external):
    detail = create(client)
    run_id = detail["active_run"]["id"]
    job_id = job_of(run_id).id
    # A worker claims the job and dies mid-run, leaving the run running.
    gone = jobs.claim(engine, "gone-worker", job_id)
    assert gone is not None and gone.attempts == 1
    edit_run(run_id, status="running", stage="strategies")
    expire(job_id)
    assert jobs.recover(engine)["requeued"] == 1
    run = client.get(f"{API}/runs/{run_id}").json()
    assert (run["status"], run["job"]["state"], run["job"]["attempts"]) == ("queued", "queued", 1)
    assert job_of(run_id).worker_id is None
    # If the old worker comes back, it no longer holds the job and stops.
    assert jobs.renew(engine, gone, extend=True) is None
    # A live worker takes the re-queued job and completes it.
    live = worker.Worker(capacity=1, executor=ThreadPoolExecutor(1))
    try:
        assert live.run_job(job_id) is True
    finally:
        live.close()
    run = finish(client, run_id)
    assert run["job"]["state"] == "completed" and run["job"]["attempts"] == 2

    # A job out of attempts fails, and its run is reported interrupted.
    run_id = client.post(f"{API}/experiments/{detail['id']}/runs").json()["id"]
    job_id = job_of(run_id).id
    for attempt in range(1, jobs.MAX_ATTEMPTS + 1):
        assert jobs.claim(engine, f"gone-{attempt}", job_id).attempts == attempt
        edit_run(run_id, status="running")
        expire(job_id)
        jobs.recover(engine)
    run = client.get(f"{API}/runs/{run_id}").json()
    assert run["status"] == "interrupted" and run["error"] == jobs.INTERRUPTED
    assert run["job"]["state"] == "failed" and run["job"]["attempts"] == jobs.MAX_ATTEMPTS
    assert job_of(run_id).active_owner is None  # the owner may start again


def test_shutdown_lets_a_running_job_finish(client, external):
    detail = create(client)
    run_id = detail["active_run"]["id"]
    pool = ThreadPoolExecutor(1)
    serving = worker.Worker(capacity=1, executor=pool)
    assert serving.poll_once() == 1
    assert serving.shutdown(grace=120) == {"finished": True, "released": 0}
    pool.shutdown()
    run = client.get(f"{API}/runs/{run_id}").json()
    assert run["status"] == "completed" and run["job"]["state"] == "completed"
    assert serving.poll_once() == 0  # a stopped worker claims nothing


def test_sigterm_releases_the_running_job(client, external):
    spec = small_spec()
    spec["strategy"].update(
        code=SLOW_LOOP,
        parameters=[
            {"name": "fast", "values": [5, 10, 15, 20, 25, 30]},
            {"name": "slow", "values": [100, 110, 120, 130, 140, 150, 160, 170, 180, 190]},
        ],
        base={"fast": 20, "slow": 150},
    )
    detail = create(client, spec=spec)
    run_id = detail["active_run"]["id"]
    process = subprocess.Popen(
        [sys.executable, "-m", "quanta.execution.worker"],
        cwd=BACKEND,
        env=worker_env(QUANTA_WORKER_GRACE="0"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    def gone(pid):
        try:
            os.kill(int(pid), 0)
        except ProcessLookupError:
            return True
        return False

    try:
        until(lambda: (run_row(run_id).progress or {}).get("done", 0) > 0, 120, "the worker")
        children = subprocess.run(
            ["pgrep", "-P", str(process.pid)], capture_output=True, text=True
        ).stdout.split()
        process.send_signal(signal.SIGTERM)
        _, errors = process.communicate(timeout=60)
        assert process.returncode == 0, errors[-3000:]
        assert '"released": 1' in errors, errors[-3000:]
        run = client.get(f"{API}/runs/{run_id}").json()
        assert run["status"] == "queued" and run["progress"] == {"done": 0, "total": None}
        assert run["job"]["state"] == "queued" and run["job"]["attempts"] == 0
        assert job_of(run_id).worker_id is None
        until(lambda: all(gone(pid) for pid in children), 10, "the sandbox processes to end")
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate()
        # Released, not lost: cancelling the queued job ends it. Done here so a failure
        # above never leaves a long job for the embedded worker of later tests.
        if job_of(run_id).state in jobs.ACTIVE:
            client.post(f"{API}/runs/{run_id}/cancel")
    assert job_of(run_id).state == "cancelled"


# ---------------------------------------------------------------- external mode


def test_in_external_mode_the_api_never_executes_a_run(client, external, monkeypatch):
    calls = []

    def spy(*args, **kwargs):
        calls.append(args)
        raise AssertionError("the API process executed a research run")

    monkeypatch.setattr(experiments, "_execute", spy)
    detail = create(client)
    run_id = detail["active_run"]["id"]
    try:
        time.sleep(jobs.POLL_SECONDS + jobs.CONTROL_SECONDS + 0.5)  # longer than any local poll
        run = client.get(f"{API}/runs/{run_id}").json()
        assert run["status"] == "queued" and run["job"]["state"] == "queued"
        result = subprocess.run(
            [sys.executable, "-m", "quanta.execution.worker", "--once"],
            cwd=BACKEND,
            env=worker_env(),
            capture_output=True,
            text=True,
            timeout=300,
        )
    finally:
        if job_of(run_id).state in jobs.ACTIVE:  # never leave a job for later tests
            client.post(f"{API}/runs/{run_id}/cancel")
    assert result.returncode == 0, result.stderr[-3000:]
    run = client.get(f"{API}/runs/{run_id}").json()
    assert run["status"] == "completed", run["error"]
    assert run["job"]["state"] == "completed" and run["job"]["attempts"] == 1
    assert run["job"]["usage"]["wall_seconds"] > 0
    assert calls == []


# ---------------------------------------------------------------- failed configurations


def test_a_failing_configuration_is_a_failed_trial_and_the_run_completes(client):
    spec = small_spec()
    spec["strategy"]["code"] = (
        "def strategy(data, params):\n"
        '    scale = 1 / (params["slow"] - 100)\n'
        '    fast = sma(data["close"], params["fast"])\n'
        '    slow = sma(data["close"], params["slow"])\n'
        "    return fast > slow\n"
    )
    detail, run = completed(client, spec=spec)
    results = run["results"]
    failed = results["failed_configurations"]
    assert [f["params"] for f in failed] == [{"fast": 10, "slow": 100}, {"fast": 20, "slow": 100}]
    assert [f["index"] for f in failed] == [0, 2]
    assert all("ZeroDivisionError" in f["error"] for f in failed)
    # Every configuration counts as a trial; the failed ones have no metrics and are
    # never selected.
    assert len(results["configurations"]) == 4
    assert results["diagnostics"]["trials"]["run"] == 4
    points = results["robustness"]["surface"]["points"]
    assert [points[i]["sharpe"] for i in (0, 2)] == [None, None]
    split = results["validation"]["train_test"]
    if split["status"] == "completed":
        assert split["selected"]["index"] not in (0, 2)
    walk = results["validation"]["walk_forward"]
    if walk["status"] == "completed":
        assert all(fold["chosen"] not in (0, 2) for fold in walk["folds"])
    # Deterministic, so a rerun reproduces it exactly.
    copy = finish(client, rerun(client, run["id"])["id"])
    assert copy["reproduction"]["verdict"] == "identical"


def test_a_run_without_failed_configurations_records_none(client):
    _, run = completed(client)
    assert "failed_configurations" not in run["results"]


# ---------------------------------------------------------------- migration


def test_revision_0002_adds_the_job_table_to_earlier_and_legacy_databases(tmp_path):
    from alembic import command

    earlier = create_engine(f"sqlite:///{tmp_path / 'earlier.db'}")
    with earlier.begin() as connection:
        command.upgrade(migrations.config(connection), migrations.BASELINE)
    assert initialize(earlier) == "upgraded"
    legacy = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    baseline = [SQLModel.metadata.tables[name] for name in migrations.BASELINE_TABLES]
    SQLModel.metadata.create_all(legacy, tables=baseline)
    assert initialize(legacy) == "adopted"
    for each in (earlier, legacy):
        assert "researchjob" in inspect(each).get_table_names()
        with each.connect() as connection:
            # Upgraded past 0002 to head (0003 adds experimentlink, M2).
            assert migrations.current(connection) == migrations.head()
            assert migrations.drift(connection) == []
        each.dispose()


# ---------------------------------------------------------------- guest deadline


def test_a_guests_job_gets_the_shorter_guest_deadline(client, external, monkeypatch):
    """Guests get no long jobs: their attempt is limited by QUANTA_GUEST_RUN_DEADLINE."""
    monkeypatch.setattr(jobs, "RUN_DEADLINE", 900.0)
    monkeypatch.setattr(jobs, "GUEST_RUN_DEADLINE", 600.0)
    assert jobs.deadline_for("guest:abc") == 600.0
    assert jobs.deadline_for("user:1") == 900.0
    # A guest deadline longer than the run deadline never extends it.
    monkeypatch.setattr(jobs, "GUEST_RUN_DEADLINE", 5000.0)
    assert jobs.deadline_for("guest:abc") == 900.0
    monkeypatch.setattr(jobs, "GUEST_RUN_DEADLINE", 600.0)
    detail = create(client)
    job_id = job_of(detail["active_run"]["id"]).id
    held = jobs.claim(engine, "guest-worker", job_id)
    assert held is not None
    assert job_of(detail["active_run"]["id"]).owner.startswith("guest:")
    assert held.deadline_seconds == 600.0
