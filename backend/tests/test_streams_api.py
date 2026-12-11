"""Stream pipeline runs through the API (PRD §8.2E; docs/DATA_LAB.md, "Streaming
pipelines"): validation, queued runs, ownership of replayed data, the dataset and
simulator sinks, the late-cancel rule, deletion and the byte quota."""

from __future__ import annotations

import copy
import hashlib
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from quanta.core import cancel
from quanta.core.config import STORAGE
from quanta.core.limits import limiter
from quanta.db.models import Artifact, Dataset
from quanta.db.session import engine
from quanta.domain.data import streaming
from quanta.execution import lab_worker
from quanta.execution.control import Stopped
from quanta.main import app
from quanta.services import datasets, labjobs, streams
from sqlmodel import Session, select
from test_api import signup
from test_lab_jobs import external, queue_direct, row  # noqa: F401

STREAMS = "/api/v1/data/streams"


@pytest.fixture(autouse=True)
def no_wall_bound(monkeypatch):
    """Runs here stop on `max_events`, never on a slow machine's wall clock."""
    monkeypatch.setattr(streams, "MAX_WALL_MS", 10**9)


DATA = "/api/v1/data"


def ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def template(name: str) -> dict:
    return copy.deepcopy(streaming.TEMPLATES[name]["spec"])


def start(client, spec: dict, status=201, **extra) -> dict:
    return ok(
        client.post(f"{STREAMS}/runs", params={"wait": 60}, json={"spec": spec, **extra}), status
    )


def bar(symbol: str, day: str, hour: int, close: float) -> dict:
    return {
        "id": f"{symbol}-{day}-{hour}",
        "kind": "bar",
        "symbol": symbol,
        "time": f"{day}T{hour:02d}:00:00Z",
        "open": close - 1,
        "high": close + 2,
        "low": close - 2,
        "close": close,
        "volume": 100,
    }


def inline_to_dataset(name: str) -> dict:
    events = [
        bar("USR.A", "2024-01-02", 14, 10.0),
        bar("USR.A", "2024-01-02", 15, 11.0),  # the same session: rolled up
        bar("USR.A", "2024-01-03", 14, 12.0),
        bar("USR.B", "2024-01-02", 14, 20.0),
    ]
    nodes = [
        {
            "id": "src",
            "type": "inline",
            "events": [{"arrival_ms": i * 10, "record": e} for i, e in enumerate(events)],
        },
        {"id": "schema", "type": "validate_schema", "kinds": ["bar"]},
        {"id": "time", "type": "normalize_time"},
        {"id": "dataset", "type": "dataset_sink", "dataset_name": name},
    ]
    return {
        "tick_ms": 100,
        "nodes": nodes,
        "edges": [{"source": a["id"], "target": b["id"]} for a, b in zip(nodes, nodes[1:])],
    }


def stored_files() -> set[Path]:
    roots = (streams.STORE, STORAGE / "datasets")
    return {p for root in roots if root.exists() for p in root.rglob("*") if p.is_file()}


def load_fixture(client) -> dict:
    return ok(client.post(f"{DATA}/datasets/fixtures", json={}), 201)


# ---------------------------------------------------------------- specifications


def test_templates_and_validation(client):
    found = ok(client.get(f"{STREAMS}/templates"))
    assert {t["id"] for t in found["templates"]} == set(streaming.TEMPLATES)
    assert found["limits"]["max_events"] == streams.MAX_EVENTS
    assert set(found["reasons"]) == set(streaming.REASONS)

    valid = ok(client.post(f"{STREAMS}/validate", json=template("simulated_faults")))
    assert valid["valid"] and valid["errors"] == [] and valid["order"][0] == "source"

    broken = template("simulated_faults")
    broken["edges"] = broken["edges"][:-1]  # the preview sink is cut off
    found = ok(client.post(f"{STREAMS}/validate", json=broken))
    assert not found["valid"] and found["errors"]
    assert all({"path", "message"} <= set(e) for e in found["errors"])

    refused = ok(client.post(f"{STREAMS}/runs", json={"spec": broken}), 422)
    assert refused["detail"]["errors"] == found["errors"]


# ---------------------------------------------------------------- runs


def test_a_simulated_run_is_stored_labelled_and_reproducible(client):
    spec = template("simulated_faults")
    first = start(client, spec, max_events=400)
    assert first["simulated"] is True and "ynthetic" in first["label"]
    assert first["status"] == "stopped" and first["stop_reason"] == "max_events"
    assert first["headline"]["read"] == 400
    assert first["headline"]["dead_letters"] > 0

    # Bounded by events, not the wall clock: the same specification gives the same run.
    second = start(client, spec, max_events=400)
    assert second["id"] != first["id"]
    assert second["digests"] == first["digests"]

    detail = ok(client.get(f"{STREAMS}/runs/{first['id']}"))
    document = detail["document"]
    assert document["spec"]["nodes"][0]["type"] == "simulated"
    assert [s["id"] for s in document["stages"]][0] == "source"
    assert document["dead_letters"]["total"] == first["headline"]["dead_letters"]
    assert document["sinks"]["preview"]["events"]

    listed = ok(client.get(f"{STREAMS}/runs"))["runs"]
    assert {r["id"] for r in listed} >= {first["id"], second["id"]}


def test_a_run_is_a_lab_job_and_answers_202_without_waiting(client):
    job = ok(
        client.post(
            f"{STREAMS}/runs",
            params={"wait": 0},
            json={"spec": template("simulated_faults"), "max_events": 100},
        ),
        202,
    )
    assert job["kind"] == "stream" and job["state"] in ("queued", "running", "completed")
    assert labjobs.idle(60)
    ended = ok(client.get(f"/api/v1/labs/jobs/{job['id']}"))
    assert ended["state"] == "completed"
    assert ended["links"]["result"] == f"{STREAMS}/runs/{job['subject_id']}"
    ok(client.get(f"{STREAMS}/runs/{job['subject_id']}"))


def test_the_runner_reaches_safe_points_and_a_stop_there_ends_the_run():
    seen = []

    def watch(done, total, unit):
        seen.append((done, total, unit))
        if len(seen) == 3:
            raise Stopped("cancelled")

    spec = streaming.parse(template("simulated_faults"))
    with cancel.watching(watch), pytest.raises(Stopped):
        streaming.run(spec, limits=streaming.Limits(max_events=5_000, max_wall_ms=10**9))
    assert len(seen) == 3 and seen[0][2] == "events" and seen[0][1] > 0


# ---------------------------------------------------------------- ownership


def test_a_replay_reads_only_the_owners_own_datasets(client):
    fixture = load_fixture(client)
    spec = template("replay_to_dataset")
    spec["nodes"][0]["dataset_id"] = fixture["id"]
    spec["nodes"][-1]["dataset_name"] = f"replayed-{uuid.uuid4().hex[:6]}"
    with TestClient(app) as other:
        signup(other)
        refused = ok(other.post(f"{STREAMS}/runs", json={"spec": spec}), 404)
        assert refused["detail"] == "Dataset not found."
        theirs = start(client, spec)
        ok(other.get(f"{STREAMS}/runs/{theirs['id']}"), 404)
        ok(other.delete(f"{STREAMS}/runs/{theirs['id']}"), 404)


# ---------------------------------------------------------------- the dataset sink


def test_a_replay_writes_a_synthetic_version_with_lineage_to_its_source(client):
    fixture = load_fixture(client)
    name = f"replayed-{uuid.uuid4().hex[:6]}"
    spec = template("replay_to_dataset")
    spec["nodes"][0]["dataset_id"] = fixture["id"]
    spec["nodes"][0]["securities"] = ["syn-sec-0001", "syn-sec-0002"]
    spec["nodes"][-1]["dataset_name"] = name
    run = start(client, spec)
    written = run["outputs"]["dataset"]
    assert written["number"] == 1 and written["unchanged"] is False
    assert written["rollup"]["securities"] == 2

    detail = ok(client.get(f"{DATA}/datasets/{written['dataset_id']}"))
    # The fixture is synthetic, so its replay is too: never labelled as market data.
    assert detail["synthetic"] is True and "not historical" in detail["label"]
    lineage = detail["versions"][0]["lineage"]
    assert lineage["parents"] == [
        {
            "dataset_id": fixture["id"],
            "number": run["source"]["dataset"]["number"],
            "version_id": run["source"]["dataset"]["version_id"],
        }
    ]
    assert lineage["steps"][0]["step"] == "stream_pipeline"
    assert lineage["steps"][0]["run_id"] == run["id"]

    quality = ok(client.get(f"{DATA}/datasets/{written['dataset_id']}/quality"))["results"][0]
    schema = next(r for r in quality["rules"] if r["id"] == "schema")
    assert schema["metrics"]["write_check"]["step"] == "validate_schema"
    assert schema["metrics"]["write_check"]["stage"] == "schema"

    # The same stream again: the content is that version, so nothing new is written.
    again = start(client, spec)
    assert again["outputs"]["dataset"]["unchanged"] is True
    assert again["outputs"]["dataset"]["number"] == 1


def test_a_simulated_stream_writes_a_synthetic_store(client):
    name = f"simulated-{uuid.uuid4().hex[:6]}"
    spec = template("simulated_faults")
    spec["nodes"][0]["kinds"] = ["bar"]
    spec["nodes"][-1] = {"id": "preview", "type": "dataset_sink", "dataset_name": name}
    run = start(client, spec, max_events=600)
    written = run["outputs"]["dataset"]
    assert written is not None
    detail = ok(client.get(f"{DATA}/datasets/{written['dataset_id']}"))
    assert detail["synthetic"] is True and "Synthetic" in detail["label"]


def test_hand_written_events_are_user_supplied_and_roll_up_to_daily_bars(client):
    name = f"inline-{uuid.uuid4().hex[:6]}"
    run = start(client, inline_to_dataset(name))
    assert run["simulated"] is False
    written = run["outputs"]["dataset"]
    assert written["rollup"] == {
        "bars_read": 4,
        "daily_bars": 3,
        "securities": 2,
        "not_bars": 0,
        "no_event_time": 0,
    }
    detail = ok(client.get(f"{DATA}/datasets/{written['dataset_id']}"))
    assert detail["synthetic"] is False
    assert detail["label"] == (
        "User-supplied data from a stream pipeline: provenance not verified by Quanta."
    )
    series = ok(client.get(f"{DATA}/datasets/{written['dataset_id']}/securities/USR.A/series"))
    first = series["bars"][0]
    # 2024-01-02 rolled up: the first open, the highest high, the last close, summed volume.
    assert (first["open"], first["high"], first["close"], first["volume"]) == (9.0, 13.0, 11.0, 200)


def test_a_dataset_sink_cannot_write_into_a_fixture(client):
    fixture = load_fixture(client)
    refused = ok(
        client.post(f"{STREAMS}/runs", json={"spec": inline_to_dataset(fixture["name"])}), 409
    )
    assert "ingested" in refused["detail"]


# ---------------------------------------------------------------- the simulator sink


def test_a_simulator_sink_makes_a_simulation_that_names_its_run(client):
    run = start(client, template("simulated_to_simulator"))
    ready = run["outputs"]["simulations"]["market"]
    assert ready["ready"] is True and ready["mapped"] > 50
    config = ok(client.get(f"{STREAMS}/runs/{run['id']}"))["document"]["simulations"]["market"]
    assert config["config"]["external"]["events"]

    made = ok(client.post(f"{STREAMS}/runs/{run['id']}/simulations", params={"wait": 120}), 201)
    assert made["origin"]["stream_run_id"] == run["id"]
    assert made["origin"]["run_sha256"] == run["digests"]["run_sha256"]
    ok(client.post(f"{STREAMS}/runs/{run['id']}/simulations", params={"sink": "nope"}), 404)
    ok(client.delete(f"/api/v1/simulator/markets/{made['id']}"), 204)


def test_a_run_without_a_simulator_sink_has_nothing_to_simulate(client):
    run = start(client, template("simulated_faults"), max_events=50)
    ok(client.post(f"{STREAMS}/runs/{run['id']}/simulations"), 409)


# ---------------------------------------------------------------- jobs, deletion, quota


def test_a_late_cancel_leaves_neither_the_run_nor_the_dataset_version(external):  # noqa: F811
    owner = f"user:{uuid.uuid4()}"
    name = f"late-{uuid.uuid4().hex[:6]}"
    request = {"spec": inline_to_dataset(name), "max_events": streams.MAX_EVENTS}
    job = queue_direct("stream", owner, {"request": request})
    held = labjobs.claim(engine, "w-stream-late", "stream", job.id)
    assert held is not None
    with Session(engine) as db:
        labjobs.cancel(db, owner, job.id)
    before = stored_files()
    with pytest.raises(Stopped):
        streams.run_job(engine, held)
    with Session(engine) as db:
        assert db.get(Artifact, held.subject_id) is None
        assert db.exec(select(Dataset).where(Dataset.owner == owner)).all() == []
    # Neither the run document nor the version's bars are left on disk.
    assert stored_files() == before
    lab_worker._stopped(engine, held, "cancelled")
    assert row(job.id).state == "cancelled"


def test_a_run_is_listed_and_downloadable_in_the_artifact_explorer(client):
    run = start(client, template("simulated_faults"), max_events=80)
    listed = ok(client.get("/api/v1/research/artifacts", params={"kind": "stream_run"}))
    found = next(a for a in listed["artifacts"] if a["id"] == run["id"])
    assert found["label"] == "Stream pipeline run" and found["downloadable"] is True
    download = client.get(f"/api/v1/research/artifacts/{run['id']}/download")
    assert download.status_code == 200, download.text
    assert hashlib.sha256(download.content).hexdigest() == run["stored_sha256"]


def test_delete_removes_the_run_and_its_document(client):
    run = start(client, template("simulated_faults"), max_events=120)
    path = streams._path(run["stored_sha256"])
    assert path.exists()
    ok(client.delete(f"{STREAMS}/runs/{run['id']}"), 204)
    ok(client.get(f"{STREAMS}/runs/{run['id']}"), 404)
    assert not path.exists()
    with Session(engine) as db:
        assert (
            db.exec(
                select(Artifact).where(
                    Artifact.kind == datasets.STREAM_RUN, Artifact.id == run["id"]
                )
            ).first()
            is None
        )


def test_runs_count_toward_the_byte_quota_and_the_run_cap(client, monkeypatch):
    run = start(client, template("simulated_faults"), max_events=200)
    usage = ok(client.get(f"{DATA}/usage"))
    assert usage["bytes"]["streams"] >= run["size"]
    assert usage["counts"]["stream_runs"] >= 1

    monkeypatch.setenv(datasets.GUEST_QUOTA_ENV, "1000")
    limiter.records.clear()
    refused = ok(
        client.post(
            f"{STREAMS}/runs",
            params={"wait": 60},
            json={"spec": template("simulated_faults"), "max_events": 300},
        ),
        409,
    )
    assert "quota" in refused["detail"]
    monkeypatch.delenv(datasets.GUEST_QUOTA_ENV)

    monkeypatch.setattr(streams, "MAX_GUEST_RUNS", 1)
    refused = ok(client.post(f"{STREAMS}/runs", json={"spec": template("simulated_faults")}), 409)
    assert "stream runs" in refused["detail"]
