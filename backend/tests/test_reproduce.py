"""Pinned reproduction and experiment lineage (M2).

- `POST /runs/{id}/reproduce` runs a completed run again on the dataset version it
  used: the bytes M1 retained, verified by SHA-256, never the current file. The pin
  lives in the run's frozen `spec`, outside `ExperimentSpec`, so no fingerprint moves.
  A rerun still reads the current data and reports what changed.
- `POST /experiments/{id}/fork` copies an experiment's specification into a new
  experiment and links the two; the detail shows the parent and the children.

Runs execute in a background job, so every test waits until no research job is
pending, as the registry tests do. Run starts share a budget of six a minute.
"""

import hashlib
import uuid

import duckdb
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from quanta.core.config import DATA_DIR, STORAGE
from quanta.core.limits import limiter
from quanta.db import migrations
from quanta.db.models import Artifact, ExperimentLink, ResearchRun
from quanta.db.session import engine, initialize
from quanta.domain.analytics import DatasetParams, generate
from quanta.main import app
from quanta.services import experiments
from sqlalchemy import create_engine, inspect
from sqlmodel import Session, SQLModel, or_, select
from test_api import signup
from test_research_registry import (
    API,
    HYPOTHESIS,
    HeldJobs,
    completed,
    create,
    edit_run,
    finish,
    get,
    rerun,
    small_spec,
    steps,
    wait,
)

PIN_FIELDS = {"id", "key", "version", "sha256", "kind"}


# ---------------------------------------------------------------- fixtures


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture
def held(monkeypatch):
    jobs = HeldJobs(experiments.JOBS)
    monkeypatch.setattr(experiments, "JOBS", jobs)
    yield jobs
    jobs.release()


@pytest.fixture
def imported():
    """An imported Parquet dataset under a unique symbol, and a writer that replaces its prices."""
    symbol = "ZR" + uuid.uuid4().hex[:8].upper()
    path = DATA_DIR / f"{symbol}.parquet"
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    def write(seed: int) -> str:
        frame = pd.DataFrame(generate(DatasetParams(years=4, seed=seed))[:800])
        path.unlink(missing_ok=True)
        with duckdb.connect() as db:
            db.register("bars", frame)
            db.execute(
                "COPY (SELECT CAST(time AS DATE) AS time, open, high, low, close, volume "
                "FROM bars ORDER BY time) TO ? (FORMAT PARQUET)",
                [str(path)],
            )
        return hashlib.sha256(path.read_bytes()).hexdigest()

    try:
        yield symbol, path, write
    finally:
        path.unlink(missing_ok=True)


# ---------------------------------------------------------------- helpers


def historical(symbol: str) -> dict:
    spec = small_spec()
    spec["dataset"] = {
        "kind": "historical",
        "params": {**spec["dataset"]["params"], "symbol": symbol},
    }
    return spec


def reproduce(client, run_id, status=202, headers=None) -> dict:
    response = client.post(f"{API}/runs/{run_id}/reproduce", headers=headers)
    assert response.status_code == status, response.text
    return response.json()


def fork(client, experiment_id, status=201, **fields) -> dict:
    response = client.post(f"{API}/experiments/{experiment_id}/fork", json=fields or None)
    assert response.status_code == status, response.text
    return response.json()


def run_of(client, run_id) -> dict:
    response = client.get(f"{API}/runs/{run_id}")
    assert response.status_code == 200, response.text
    return response.json()


def versions(client, symbol) -> list[tuple[int, str]]:
    entries = client.get(f"{API}/options").json()["historical"]
    [entry] = [e for e in entries if e["symbol"] == symbol]
    return [(v["version"], v["sha256"]) for v in entry["versions"]]


def blob(sha: str):
    return STORAGE / "datasets" / sha[:2] / sha


def artifacts_of(run_id: str) -> list[Artifact]:
    with Session(engine) as db:
        return list(db.exec(select(Artifact).where(Artifact.producer_id == run_id)).all())


def links_of(experiment_id: str) -> list[ExperimentLink]:
    with Session(engine) as db:
        query = select(ExperimentLink).where(
            or_(ExperimentLink.child_id == experiment_id, ExperimentLink.parent_id == experiment_id)
        )
        return list(db.exec(query).all())


def identical(reproduction: dict) -> bool:
    return (
        reproduction["verdict"] == "identical"
        and reproduction["output_identical"] is True
        and reproduction["changed_inputs"] == []
        and all(i["same"] for i in reproduction["inputs"])
    )


# ---------------------------------------------------------------- reproduce


def test_reproduce_reads_the_original_version_after_the_file_changes(client, imported):
    symbol, path, write = imported
    first_sha = write(seed=7)
    detail, first = completed(client, spec=historical(symbol))
    dataset = first["provenance"]["dataset"]
    assert (dataset["version"], dataset["version_sha256"]) == (1, first_sha)

    # The file is replaced after the run.
    second_sha = write(seed=8)
    assert second_sha != first_sha

    queued = reproduce(client, first["id"])
    assert (queued["kind"], queued["rerun_of"], queued["status"], queued["number"]) == (
        "reproduce",
        first["id"],
        "queued",
        2,
    )
    assert queued["job"] is not None
    copied = finish(client, queued["id"])
    # The pin is frozen beside the specification, outside ExperimentSpec, which is
    # copied unchanged; so are the earlier trials the original counted.
    pin = copied["spec"]["dataset_version"]
    assert set(pin) == PIN_FIELDS
    assert pin == {
        "id": dataset["version_id"],
        "key": f"historical:{symbol}",
        "version": 1,
        "sha256": first_sha,
        "kind": "historical",
    }
    assert copied["spec"]["experiment"] == first["spec"]["experiment"]
    assert copied["spec"]["prior_trials"] == first["spec"]["prior_trials"]
    # Same bytes, same bars, same result: identical, and the provenance names version 1.
    assert identical(copied["reproduction"])
    reproduced = copied["provenance"]["dataset"]
    assert reproduced["pinned"] is True
    assert (reproduced["version"], reproduced["version_sha256"], reproduced["version_id"]) == (
        1,
        first_sha,
        dataset["version_id"],
    )
    assert reproduced["sha256"] == dataset["sha256"]
    assert copied["provenance"]["result_sha256"] == first["provenance"]["result_sha256"]
    assert copied["results"] == first["results"]
    # Reading version 1 registered nothing: the changed file is not version 2 yet.
    assert versions(client, symbol) == [(1, first_sha)]
    [artifact] = artifacts_of(copied["id"])
    assert artifact.provenance["run_kind"] == "reproduce"
    assert artifact.provenance["rerun_of"] == first["id"]

    # A rerun, by contrast, reads the current file and reports that the data changed.
    moved = finish(client, rerun(client, first["id"])["id"])
    assert moved["kind"] == "rerun" and "dataset_version" not in moved["spec"]
    assert moved["reproduction"]["verdict"] == "different"
    assert moved["reproduction"]["changed_inputs"] == ["Dataset"]
    assert moved["provenance"]["dataset"]["version"] == 2
    assert "pinned" not in moved["provenance"]["dataset"]
    assert versions(client, symbol) == [(1, first_sha), (2, second_sha)]
    # The latest verdict on the current run is the experiment's: the rerun's.
    assert get(client, detail["id"])["reproduction"]["verdict"] == "different"

    # Without the file at all, a reproduction still runs, from the kept bytes. One of
    # the rerun resolves to the original, as a rerun of a rerun does.
    path.unlink()
    again = finish(client, reproduce(client, moved["id"])["id"])
    assert (again["kind"], again["rerun_of"]) == ("reproduce", first["id"])
    assert identical(again["reproduction"])
    assert again["provenance"]["dataset"]["version"] == 1

    detail = get(client, detail["id"])
    assert detail["reproduction"] == again["reproduction"]
    assert steps(detail)["reproducible"] is True
    assert detail["current"]["id"] == first["id"] and detail["run_count"] == 1
    assert [(r["kind"], r["number"]) for r in detail["runs"]] == [
        ("reproduce", 4),
        ("rerun", 3),
        ("reproduce", 2),
        ("run", 1),
    ]


def test_reproducing_generated_data_regenerates_it_from_its_settings(client):
    _, first = completed(client)
    dataset = first["provenance"]["dataset"]
    copied = finish(client, reproduce(client, first["id"])["id"])
    assert copied["spec"]["dataset_version"] == {
        "id": dataset["version_id"],
        "key": dataset["key"],
        "version": dataset["version"],
        "sha256": dataset["version_sha256"],
        "kind": "synthetic",
    }
    assert identical(copied["reproduction"])
    assert copied["provenance"]["dataset"]["sha256"] == dataset["sha256"]
    assert copied["provenance"]["result_sha256"] == first["provenance"]["result_sha256"]


def test_a_version_without_retained_bytes_cannot_be_reproduced(client, imported):
    symbol, path, write = imported
    sha = write(seed=7)
    detail, first = completed(client, spec=historical(symbol))

    # A run stored before M1: no version id in its provenance, and no bytes kept.
    legacy = dict(first["provenance"])
    legacy["dataset"] = {k: v for k, v in legacy["dataset"].items() if k != "version_id"}
    edit_run(first["id"], provenance=legacy)
    blob(sha).unlink()

    # While the file still hashes to the version, the request keeps its bytes first
    # (the M1 backfill), and the reproduction runs.
    copied = finish(client, reproduce(client, first["id"])["id"])
    assert identical(copied["reproduction"])
    assert copied["spec"]["dataset_version"]["id"] == copied["provenance"]["dataset"]["version_id"]
    assert blob(sha).is_file()

    # Once the file has changed, nothing can bring version 1 back: 409, and no run.
    blob(sha).unlink()
    write(seed=8)
    response = client.post(f"{API}/runs/{first['id']}/reproduce")
    assert response.status_code == 409, response.text
    message = response.json()["detail"]
    assert "content not retained" in message
    assert f"historical:{symbol} v1" in message and "Rerun" in message
    assert len(get(client, detail["id"])["runs"]) == 2
    # A rerun on the current data is still possible.
    assert finish(client, rerun(client, first["id"])["id"])["provenance"]["dataset"]["version"] == 2


def test_a_tampered_blob_is_refused(client, imported, held):
    held.release()  # run at once until the test holds a job
    symbol, _, write = imported
    sha = write(seed=7)
    detail, first = completed(client, spec=historical(symbol))
    stored = blob(sha)
    original = stored.read_bytes()
    tampered = bytearray(original)
    tampered[len(tampered) // 2] ^= 0xFF

    # Refused when the request is made, even though the file still holds the version:
    # corrupt bytes are never silently replaced. Nothing is registered.
    stored.write_bytes(bytes(tampered))
    response = client.post(f"{API}/runs/{first['id']}/reproduce")
    assert response.status_code == 409, response.text
    assert "do not match" in response.json()["detail"]
    assert len(get(client, detail["id"])["runs"]) == 1
    assert stored.read_bytes() == bytes(tampered)

    # A run that reads the unchanged file keeps the bytes again (M1); then it reproduces.
    finish(client, client.post(f"{API}/experiments/{detail['id']}/runs").json()["id"])
    assert stored.read_bytes() == original
    assert identical(finish(client, reproduce(client, first["id"])["id"])["reproduction"])
    limiter.records.clear()

    # And when the run executes: the worker verifies the bytes again.
    stored.write_bytes(original)
    held.hold()
    queued = reproduce(client, first["id"])
    stored.write_bytes(bytes(tampered))
    held.release()
    failed = wait(client, queued["id"])
    assert failed["status"] == "failed" and "do not match" in failed["error"]
    assert failed["job"]["state"] == "failed"
    assert artifacts_of(failed["id"]) == []

    # Bytes that are gone by then fail the run with a readable message too.
    stored.write_bytes(original)
    held.hold()
    queued = reproduce(client, first["id"])
    stored.unlink()
    held.release()
    failed = wait(client, queued["id"])
    assert failed["status"] == "failed" and "content not retained" in failed["error"]


def test_only_a_completed_run_is_reproduced(client, held):
    detail = create(client)
    run_id = detail["active_run"]["id"]
    response = client.post(f"{API}/runs/{run_id}/reproduce")
    assert response.status_code == 409 and "completed run" in response.json()["detail"]
    held.release()
    finish(client, run_id)
    reproduce(client, str(uuid.uuid4()), status=404)


def test_reproduce_is_private_idempotent_and_rate_limited(client, held):
    held.release()
    mine, my_run = completed(client)
    with TestClient(app) as stranger:
        reproduce(stranger, my_run["id"], status=404)
        assert stranger.post(f"{API}/experiments/{mine['id']}/fork").status_code == 404

    key = {"Idempotency-Key": f"reproduce-{uuid.uuid4()}"}
    held.hold()
    first = reproduce(client, my_run["id"], headers=key)
    again = reproduce(client, my_run["id"], headers=key)
    assert again["id"] == first["id"] and again["job"]["id"] == first["job"]["id"]
    # The same key on a rerun of the same run is another request.
    response = client.post(f"{API}/runs/{my_run['id']}/rerun", headers=key)
    assert response.status_code == 409 and "already used" in response.json()["detail"]
    held.release()
    assert identical(finish(client, first["id"])["reproduction"])
    assert len(get(client, mine["id"])["runs"]) == 2

    # Reproductions share the research budget with runs and reruns; refused ones count.
    limiter.records.clear()
    for _ in range(6):
        reproduce(client, str(uuid.uuid4()), status=404)
    for response in (
        client.post(f"{API}/runs/{my_run['id']}/reproduce"),
        client.post(f"{API}/runs/{my_run['id']}/rerun"),
    ):
        assert response.status_code == 429, response.text
        assert response.headers["retry-after"] == "60"
    # Forking starts no run, so it is not limited.
    fork(client, mine["id"])
    # The other owner's run is hidden from a signed-in account too.
    with TestClient(app) as member:
        signup(member)
        reproduce(member, my_run["id"], status=404)


# ---------------------------------------------------------------- fork


def test_a_fork_keeps_its_parent_and_outlives_it(client):
    spec = small_spec()
    spec["costs"]["commission_bps"] = 3
    parent = create(client, run=False, spec=spec, title="Trend beats cash")
    assert (parent["parent"], parent["children"]) == (None, [])

    child = fork(client, parent["id"])
    assert child["id"] != parent["id"] and child["number"] == parent["number"] + 1
    assert child["spec"] == parent["spec"]
    assert (child["title"], child["hypothesis"]) == ("Trend beats cash (fork)", HYPOTHESIS)
    assert child["notebook"] == {} and child["runs"] == []
    assert child["parent"] == {
        "id": parent["id"],
        "number": parent["number"],
        "title": parent["title"],
        "relation": "fork",
    }
    assert child["children"] == []

    named = fork(
        client,
        child["id"],
        title="Trend beats cash, slower",
        hypothesis="A slower crossover still beats cash after costs.",
    )
    assert named["title"] == "Trend beats cash, slower"
    assert named["hypothesis"] == "A slower crossover still beats cash after costs."
    assert named["parent"]["id"] == child["id"]

    parent = get(client, parent["id"])
    assert parent["children"] == [
        {"id": child["id"], "number": child["number"], "title": child["title"], "relation": "fork"}
    ]
    assert [c["id"] for c in get(client, child["id"])["children"]] == [named["id"]]
    # A long title still fits; an invalid one is refused.
    long = create(client, run=False, title="T" * experiments.TITLE_MAX)
    assert len(fork(client, long["id"])["title"]) == experiments.TITLE_MAX
    fork(client, parent["id"], status=422, title="")
    fork(client, parent["id"], status=422, hypothesis="short")
    fork(client, str(uuid.uuid4()), status=404)

    # Another owner can neither fork the experiment nor see its lineage.
    with TestClient(app) as member:
        signup(member)
        fork(member, parent["id"], status=404)
        theirs = create(member, run=False, title="Theirs")
        fork(client, theirs["id"], status=404)
        assert get(member, theirs["id"])["children"] == []

    # Deleting the parent removes its links. The child stays, now without a parent.
    response = client.delete(f"{API}/experiments/{parent['id']}")
    assert response.status_code == 200, response.text
    assert links_of(parent["id"]) == []
    child = get(client, child["id"])
    assert child["parent"] is None
    assert [c["id"] for c in child["children"]] == [named["id"]]
    assert get(client, named["id"])["parent"]["id"] == child["id"]
    # Deleting a child removes its link to its own parent too.
    assert client.delete(f"{API}/experiments/{named['id']}").status_code == 200
    assert get(client, child["id"])["children"] == [] and links_of(named["id"]) == []


def test_a_fork_runs_like_any_experiment_and_respects_the_registry_limit(client, monkeypatch):
    parent, run = completed(client)
    child = fork(client, parent["id"])
    # The fork has no run of its own; its first run repeats the parent's configuration.
    assert child["current"] is None and child["hypothesis_locked"] is False
    response = client.post(f"{API}/experiments/{child['id']}/runs")
    assert response.status_code == 202, response.text
    copied = finish(client, response.json()["id"])
    assert copied["provenance"]["result_sha256"] == run["provenance"]["result_sha256"]
    with Session(engine) as db:
        assert db.get(ResearchRun, copied["id"]).experiment_id == child["id"]

    count = len(client.get(f"{API}/experiments").json()["experiments"])
    monkeypatch.setattr(experiments, "MAX_EXPERIMENTS", count)
    response = client.post(f"{API}/experiments/{parent['id']}/fork")
    assert response.status_code == 409 and "Delete an experiment" in response.json()["detail"]
    assert len(client.get(f"{API}/experiments").json()["experiments"]) == count


def test_revision_0003_adds_the_link_table_to_earlier_and_legacy_databases(tmp_path):
    from alembic import command

    earlier = create_engine(f"sqlite:///{tmp_path / 'earlier.db'}")
    with earlier.begin() as connection:
        command.upgrade(migrations.config(connection), "0002")
    assert "experimentlink" not in inspect(earlier).get_table_names()
    assert initialize(earlier) == "upgraded"
    legacy = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    baseline = [SQLModel.metadata.tables[name] for name in migrations.BASELINE_TABLES]
    SQLModel.metadata.create_all(legacy, tables=baseline)
    assert initialize(legacy) == "adopted"
    for each in (earlier, legacy):
        assert "experimentlink" in inspect(each).get_table_names()
        with each.connect() as connection:
            # Upgraded past 0003 to head (0004 adds the data lab tables, M4).
            assert migrations.current(connection) == migrations.head()
            assert migrations.drift(connection) == []
        each.dispose()
    assert "experimentlink" not in migrations.BASELINE_TABLES


def test_the_link_table_is_self_contained():
    # Like artifact and researchjob: no foreign key, so the service deletes links with
    # their experiments, and one parent per child and relation.
    table = SQLModel.metadata.tables["experimentlink"]
    assert not table.foreign_keys
    assert [c.name for c in table.primary_key.columns] == ["child_id", "relation"]
    assert {tuple(c.name for c in i.columns) for i in table.indexes} == {("parent_id",)}
