"""Lineage and artifact foundations (M1).

- Historical dataset versions keep their bytes in a content-addressed store and verify
  them on every read; versions registered before M1 are backfilled when their file is
  unchanged.
- Every completed run, and every exported research note, is registered as an artifact.
- Run provenance carries lineage keys that are neither fingerprinted nor compared, so a
  run stored before they existed still reproduces as identical.
- A database created before M1 starts and serves the registry, and the digests a stored
  specification produces are the ones captured before M1.

Runs execute in a background job, so every test waits until no research job is pending,
as the registry tests do.
"""

import copy
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from quanta import engine as native
from quanta.core.config import DATA_DIR, STORAGE
from quanta.db.models import Artifact, DatasetVersion, ResearchRun
from quanta.db.session import engine
from quanta.domain.analytics import DatasetParams, generate
from quanta.domain.research import provenance
from quanta.domain.research.spec import ExperimentSpec
from quanta.services import artifacts, experiments
from sqlmodel import Session, SQLModel, select
from test_research_registry import API, create, edit_run, finish, rerun, small_spec, start, wait

BACKEND = Path(__file__).resolve().parents[1]
ORIGINAL_ENVIRONMENT = ("python", "implementation", "numpy", "platform")
LINEAGE_ENVIRONMENT = {"lockfile_sha256", "engine_abi", "engine_lib_sha256", "image", "cpu_count"}
REPRODUCTION_INPUTS = [
    "dataset",
    "strategy",
    "config",
    "engine",
    "environment",
    "runtime",
    "trials",
]


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture
def imported():
    """An imported Parquet dataset under a unique symbol, and a writer that replaces its prices."""
    symbol = "ZL" + uuid.uuid4().hex[:8].upper()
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


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def historical(symbol: str) -> dict:
    spec = small_spec()
    spec["dataset"] = {
        "kind": "historical",
        "params": {**spec["dataset"]["params"], "symbol": symbol},
    }
    return spec


def ran(client, **fields) -> tuple[dict, dict]:
    """Create an experiment, run it to completion and return (detail, run)."""
    detail = create(client, **fields)
    return detail, finish(client, detail["active_run"]["id"])


def dataset_version(key: str, number: int) -> DatasetVersion:
    with Session(engine) as db:
        query = select(DatasetVersion).where(
            DatasetVersion.key == key, DatasetVersion.version == number
        )
        return db.exec(query).one()


def produced_by(producer_id: str) -> list[Artifact]:
    with Session(engine) as db:
        query = select(Artifact).where(Artifact.producer_id == producer_id)
        return list(db.exec(query.order_by(Artifact.created_at, Artifact.kind)).all())


def blob(sha: str) -> Path:
    """Where the specification says a retained version's bytes live."""
    return STORAGE / "datasets" / sha[:2] / sha


# ---------------------------------------------------------------- retained dataset bytes


def test_a_retained_version_round_trips_byte_for_byte(client, imported):
    symbol, path, write = imported
    first_sha = write(seed=7)
    original = path.read_bytes()
    _, run = ran(client, spec=historical(symbol))
    version = dataset_version(f"historical:{symbol}", 1)
    assert version.sha256 == first_sha == run["provenance"]["dataset"]["version_sha256"]
    assert blob(first_sha).read_bytes() == original

    # The file is replaced: version 1 still returns the bytes it was registered with.
    assert write(seed=8) != first_sha
    assert experiments.load_version(version) == original

    # Generated data keeps no bytes. They are regenerated from the version's settings,
    # as the canonical JSON its SHA-256 was taken over, and verified the same way.
    _, run = ran(client)
    dataset = run["provenance"]["dataset"]
    synthetic = dataset_version(dataset["key"], dataset["version"])
    data = experiments.load_version(synthetic)
    assert sha256(data) == synthetic.sha256 == dataset["sha256"]
    assert json.loads(data) == generate(DatasetParams(**synthetic.meta["settings"]))
    assert not blob(synthetic.sha256).exists()


def test_a_tampered_blob_is_refused(client, imported):
    symbol, path, write = imported
    sha = write(seed=7)
    ran(client, spec=historical(symbol))
    version = dataset_version(f"historical:{symbol}", 1)
    stored = blob(sha)
    data = bytearray(stored.read_bytes())
    data[len(data) // 2] ^= 0xFF
    stored.write_bytes(bytes(data))
    with pytest.raises(artifacts.ContentMismatch, match="do not match"):
        experiments.load_version(version)

    # Bytes that no longer hash to the version are never kept.
    stored.unlink()
    write(seed=8)
    assert artifacts.retain_dataset(path, sha) is False
    assert not stored.exists()
    with pytest.raises(artifacts.ContentNotRetained, match="content not retained"):
        experiments.load_version(version)

    # A generated version whose settings no longer give its bars is refused too.
    settings = DatasetParams().model_dump(exclude={"symbol", "window"})
    moved = DatasetVersion(
        id=str(uuid.uuid4()),
        key="synthetic:moved",
        version=1,
        sha256="0" * 64,
        kind="synthetic",
        meta={"settings": settings},
        quality={},
    )
    with pytest.raises(artifacts.ContentMismatch):
        experiments.load_version(moved)
    # A store path is only ever a full lowercase SHA-256.
    for bad in ("../../etc/passwd", "AB" * 32, "0" * 63):
        with pytest.raises(ValueError):
            artifacts.dataset_path(bad)


# ---------------------------------------------------------------- artifacts


def test_a_completed_run_has_an_artifact_for_its_results(client):
    detail, run = ran(client)
    with Session(engine) as db:
        owner = db.get(ResearchRun, run["id"]).owner
    [artifact] = produced_by(run["id"])
    document = provenance.canonical(run["results"])
    assert artifact.sha256 == run["provenance"]["result_sha256"] == sha256(document)
    assert (artifact.kind, artifact.media_type, artifact.size) == (
        "run_results",
        "application/json",
        len(document),
    )
    assert (artifact.owner, artifact.producer_kind) == (owner, "research_run")
    assert artifact.storage_ref == f"researchrun:{run['id']}#results"
    lineage = artifact.provenance
    assert (lineage["experiment_id"], lineage["run_number"], lineage["run_kind"]) == (
        detail["id"],
        1,
        "run",
    )
    assert lineage["dataset"]["version_id"] == run["provenance"]["dataset"]["version_id"]
    assert lineage["config_sha256"] == run["provenance"]["config_sha256"]
    assert lineage["strategy"] == run["provenance"]["strategy"]

    # A rerun is a completed run too.
    copied = finish(client, rerun(client, run["id"])["id"])
    [again] = produced_by(copied["id"])
    assert again.sha256 == copied["provenance"]["result_sha256"]
    assert again.provenance["rerun_of"] == run["id"]

    # Each distinct exported note is registered once, however often it is downloaded.
    notes = {}
    for fmt in ("markdown", "markdown", "html"):
        response = client.get(f"{API}/experiments/{detail['id']}/report?format={fmt}")
        assert response.status_code == 200, response.text
        notes[fmt] = response
    registered = produced_by(detail["id"])
    assert sorted((a.kind, a.media_type, a.sha256, a.size) for a in registered) == sorted(
        (
            "research_note",
            notes[fmt].headers["content-type"],
            sha256(notes[fmt].content),
            len(notes[fmt].content),
        )
        for fmt in ("markdown", "html")
    )
    for note in registered:
        assert (note.owner, note.producer_kind, note.storage_ref) == (
            owner,
            "research_experiment",
            None,
        )
        assert note.provenance["run_id"] == run["id"]
        assert note.provenance["result_sha256"] == run["provenance"]["result_sha256"]

    # A run that fails produces nothing.
    spec = small_spec()
    spec["strategy"]["code"] = 'def strategy(data, params):\n    return data["close"] > 1 / 0\n'
    failed = wait(client, create(client, spec=spec)["active_run"]["id"])
    assert failed["status"] == "failed"
    assert produced_by(failed["id"]) == []


# ---------------------------------------------------------------- lineage keys


def test_the_new_provenance_keys_are_present(client, monkeypatch, tmp_path):
    _, run = ran(client)
    prov = run["provenance"]
    dataset = prov["dataset"]
    assert dataset["version_id"] == dataset_version(dataset["key"], dataset["version"]).id

    environment = prov["environment"]
    assert set(environment) == {*ORIGINAL_ENVIRONMENT, "sha256", *LINEAGE_ENVIRONMENT}
    assert environment["lockfile_sha256"] == sha256((BACKEND / "requirements.lock").read_bytes())
    assert environment["engine_abi"] == native.ABI_VERSION
    library = Path(os.environ.get("QUANTA_ENGINE_LIB") or native.LIBRARY)
    assert environment["engine_lib_sha256"] == sha256(library.read_bytes())
    assert environment["image"] == (os.getenv("QUANTA_IMAGE", "").strip() or None)
    assert environment["cpu_count"] == os.cpu_count()
    # The environment fingerprint still covers only the four original facts.
    original = {key: environment[key] for key in ORIGINAL_ENVIRONMENT}
    assert environment["sha256"] == provenance.digest(original)
    assert environment["sha256"] == provenance.ENVIRONMENT["sha256"]
    assert set(provenance.ENVIRONMENT) == {*ORIGINAL_ENVIRONMENT, "sha256"}

    source = prov["code_revision_source"]
    assert source in ("env", "git", "unknown")
    assert (prov["git_commit"] is None) == (source == "unknown")
    if os.getenv("QUANTA_GIT_COMMIT", "").strip():
        assert source == "env"

    # Where each fact comes from, read afresh rather than from the per-process cache.
    monkeypatch.setenv("QUANTA_GIT_COMMIT", " 0123abcd ")
    assert provenance.code_revision.__wrapped__() == ("0123abcd", "env")
    monkeypatch.setenv("QUANTA_IMAGE", "registry.example/quanta-api:1.2.3")
    assert provenance.lineage_environment.__wrapped__()["image"] == (
        "registry.example/quanta-api:1.2.3"
    )

    # A missing engine library is recorded as unknown; it never fails a run.
    def unavailable():
        raise RuntimeError("The simulator engine is not built.")

    monkeypatch.setenv("QUANTA_ENGINE_LIB", str(tmp_path / "missing.so"))
    monkeypatch.setattr(native, "library", unavailable)
    facts = provenance.lineage_environment.__wrapped__()
    assert (facts["engine_abi"], facts["engine_lib_sha256"]) == (None, None)


def test_a_rerun_of_a_run_stored_without_the_new_keys_is_identical(client):
    detail, original = ran(client)
    legacy = copy.deepcopy(original["provenance"])
    del legacy["code_revision_source"]
    del legacy["dataset"]["version_id"]
    for key in LINEAGE_ENVIRONMENT:
        del legacy["environment"][key]
    edit_run(original["id"], provenance=legacy)

    copied = finish(client, rerun(client, original["id"])["id"])
    reproduction = copied["reproduction"]
    assert reproduction["verdict"] == "identical" and reproduction["output_identical"] is True
    assert reproduction["changed_inputs"] == []
    assert [i["id"] for i in reproduction["inputs"]] == REPRODUCTION_INPUTS
    assert all(i["same"] for i in reproduction["inputs"])
    assert set(copied["provenance"]["environment"]) >= LINEAGE_ENVIRONMENT
    # The stored run still opens and exports.
    response = client.get(f"{API}/experiments/{detail['id']}/report")
    assert response.status_code == 200, response.text


# ---------------------------------------------------------------- backfill and deletion


def test_a_pre_m1_version_is_backfilled_on_next_use(client, imported):
    symbol, path, write = imported
    sha = write(seed=7)
    original = path.read_bytes()
    key = f"historical:{symbol}"
    detail, _ = ran(client, spec=historical(symbol))
    version = dataset_version(key, 1)

    # A version registered before M1 has its row and no bytes.
    blob(sha).unlink()
    with pytest.raises(artifacts.ContentNotRetained, match="content not retained"):
        experiments.load_version(version)

    # Its file is unchanged, so the next run that reads it keeps the bytes.
    again = finish(client, start(client, detail["id"])["id"])
    assert again["provenance"]["dataset"]["version_id"] == version.id
    assert experiments.load_version(version) == original

    # Once the file has changed, an unretained version cannot be backfilled. The new
    # content becomes version 2 and is retained; version 1 stays unretained.
    blob(sha).unlink()
    write(seed=8)
    newer = finish(client, start(client, detail["id"])["id"])
    assert newer["provenance"]["dataset"]["version"] == 2
    assert experiments.load_version(dataset_version(key, 2)) == path.read_bytes()
    with pytest.raises(artifacts.ContentNotRetained):
        experiments.load_version(version)


def test_deleting_an_experiment_removes_its_artifacts(client):
    detail, run = ran(client)
    copied = finish(client, rerun(client, run["id"])["id"])
    assert client.get(f"{API}/experiments/{detail['id']}/report").status_code == 200
    _, kept = ran(client, title="Kept")
    producers = (run["id"], copied["id"], detail["id"])
    assert [len(produced_by(p)) for p in producers] == [1, 1, 1]

    response = client.delete(f"{API}/experiments/{detail['id']}")
    assert response.status_code == 200 and response.json() == {"ok": True}
    assert [produced_by(p) for p in producers] == [[], [], []]
    # Another experiment's artifacts stay.
    assert [a.sha256 for a in produced_by(kept["id"])] == [kept["provenance"]["result_sha256"]]


# ---------------------------------------------------------------- digest golden values

# Captured from the code at 741daa9, before M1. A stored specification must keep
# producing these, or every rerun of a stored run would report a changed configuration
# or a different random-timing output (gap analysis §7, risk 2).
DEFAULT_SPEC_SHA256 = "ffae19f4a2a725404e0ab6211f1d436fbc534b0ca0e1fb7fccdbde6340a71588"
DEFAULT_CONFIG_SHA256 = "0c1f15bc614a4b06c9e560eb550446fb9910bf39473537605ebb0db1f4fdad5b"
DEFAULT_CODE_SEED = 4289599988
SMALL_CONFIG_SHA256 = "0b8f6708b6491779d206789e4de536d00185cf540b0b4fd32339b1bc116a67ef"
SMALL_CODE_SEED = 776092252


def test_specification_digests_equal_the_values_captured_before_m1(client):
    default = ExperimentSpec().model_dump(mode="json")
    assert provenance.digest(default) == DEFAULT_SPEC_SHA256
    # The random-timing seed is the first 32 bits of that digest (pipeline.execute).
    assert int(DEFAULT_SPEC_SHA256[:8], 16) == DEFAULT_CODE_SEED
    assert provenance.digest(experiments._configuration(default)) == DEFAULT_CONFIG_SHA256

    # End to end, through the run's own provenance and results.
    _, run = ran(client)
    assert run["provenance"]["config_sha256"] == SMALL_CONFIG_SHA256
    assert run["results"]["seeds"]["random_timing"] == SMALL_CODE_SEED


# ---------------------------------------------------------------- upgrade from a pre-M1 database

# The research tables exactly as SQLModel.metadata.create_all made them on SQLite at
# 741daa9, before M1 and before migrations. Frozen here on purpose: building them from
# the current models would hide a column added to an existing table. initialize()
# adopts such a database: it creates the baseline tables it lacks (artifact and the
# non-research tables), stamps it at the baseline revision, then upgrades it to head
# (docs/DATABASE_MIGRATIONS.md).
PRE_M1_SCHEMA = """
CREATE TABLE datasetversion (
	id VARCHAR NOT NULL,
	"key" VARCHAR NOT NULL,
	version INTEGER NOT NULL,
	sha256 VARCHAR NOT NULL,
	kind VARCHAR NOT NULL,
	meta JSON NOT NULL,
	quality JSON NOT NULL,
	created_at VARCHAR NOT NULL,
	PRIMARY KEY (id),
	UNIQUE ("key", sha256),
	UNIQUE ("key", version)
);
CREATE TABLE researchexperiment (
	id VARCHAR NOT NULL,
	owner VARCHAR NOT NULL,
	number INTEGER NOT NULL,
	title VARCHAR NOT NULL,
	hypothesis VARCHAR NOT NULL,
	hypothesis_registered_at VARCHAR NOT NULL,
	spec JSON NOT NULL,
	notebook JSON NOT NULL,
	created_at VARCHAR NOT NULL,
	updated_at VARCHAR NOT NULL,
	PRIMARY KEY (id)
);
CREATE TABLE researchrun (
	id VARCHAR NOT NULL,
	experiment_id VARCHAR NOT NULL,
	owner VARCHAR NOT NULL,
	number INTEGER NOT NULL,
	kind VARCHAR NOT NULL,
	rerun_of VARCHAR,
	status VARCHAR NOT NULL,
	stage VARCHAR,
	progress JSON NOT NULL,
	spec JSON NOT NULL,
	provenance JSON NOT NULL,
	results JSON,
	summary JSON NOT NULL,
	reproduction JSON,
	error VARCHAR,
	created_at VARCHAR NOT NULL,
	started_at VARCHAR,
	finished_at VARCHAR,
	heartbeat_at FLOAT NOT NULL,
	duration_ms INTEGER,
	PRIMARY KEY (id),
	FOREIGN KEY(experiment_id) REFERENCES researchexperiment (id)
);
CREATE TABLE strategyversion (
	id VARCHAR NOT NULL,
	owner VARCHAR NOT NULL,
	name VARCHAR NOT NULL,
	version INTEGER NOT NULL,
	sha256 VARCHAR NOT NULL,
	code VARCHAR NOT NULL,
	created_at VARCHAR NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (owner, name, sha256),
	UNIQUE (owner, name, version)
);
CREATE INDEX ix_datasetversion_key ON datasetversion ("key");
CREATE INDEX ix_researchexperiment_owner ON researchexperiment (owner);
CREATE INDEX ix_researchrun_experiment_id ON researchrun (experiment_id);
CREATE INDEX ix_researchrun_owner ON researchrun (owner);
CREATE INDEX ix_strategyversion_owner ON strategyversion (owner);
"""
RESEARCH_TABLES = ("datasetversion", "researchexperiment", "researchrun", "strategyversion")

# Runs in a fresh interpreter, as a deployment would start: the database already holds
# the pre-M1 research tables and one experiment, then the app starts (initialize()).
UPGRADE = r"""
import json, sqlite3, sys, time
from datetime import datetime, timedelta, timezone

import jwt

database, schema, owner, experiment_id, spec = sys.argv[1:6]
now = datetime.now(timezone.utc).isoformat()
with sqlite3.connect(database) as db:
    db.executescript(schema)
    db.execute(
        "INSERT INTO researchexperiment (id, owner, number, title, hypothesis, "
        "hypothesis_registered_at, spec, notebook, created_at, updated_at) "
        "VALUES (?, ?, 1, 'Registered before M1', ?, ?, ?, '{}', ?, ?)",
        (experiment_id, f"guest:{owner}", "A crossover beats cash after costs.", now, spec, now, now),
    )

from fastapi.testclient import TestClient
from quanta.core import auth
from quanta.main import app
from quanta.services import experiments

token = jwt.encode(
    {"sub": owner, "iss": "quanta", "aud": "quanta-trading-guest",
     "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
    auth.SECRET, algorithm="HS256",
)
api = "/api/v1/research"
out = {}
with TestClient(app, cookies={"quanta_trading_guest": token}) as client:
    out["listed"] = [e["id"] for e in client.get(f"{api}/experiments").json()["experiments"]]
    out["detail"] = client.get(f"{api}/experiments/{experiment_id}").status_code
    run = client.post(f"{api}/experiments/{experiment_id}/runs").json()
    deadline = time.monotonic() + 120
    while run["status"] in ("queued", "running") and time.monotonic() < deadline:
        time.sleep(0.05)
        run = client.get(f"{api}/runs/{run['id']}").json()
    out["run"] = {
        "id": run["id"],
        "status": run["status"],
        "error": run["error"],
        "result_sha256": (run.get("provenance") or {}).get("result_sha256"),
    }
    out["idle"] = experiments.idle(60)
with sqlite3.connect(database) as db:
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    out["tables"] = sorted(tables)
    out["columns"] = {
        t: [r[1] for r in db.execute(f"PRAGMA table_info({t})")]
        for t in ("datasetversion", "researchexperiment", "researchrun", "strategyversion")
    }
    out["artifacts"] = [list(r) for r in db.execute("SELECT kind, sha256, producer_id FROM artifact")]
    out["version"] = [r[0] for r in db.execute("SELECT version_num FROM alembic_version")]

from quanta.db import migrations
from quanta.db.session import engine

out["head"] = migrations.head()
with engine.connect() as connection:
    out["drift"] = [repr(d) for d in migrations.drift(connection)]
print(json.dumps(out))
"""


def frozen_columns() -> dict[str, list[str]]:
    with sqlite3.connect(":memory:") as db:
        db.executescript(PRE_M1_SCHEMA)
        return {t: [r[1] for r in db.execute(f"PRAGMA table_info({t})")] for t in RESEARCH_TABLES}


def test_the_artifact_table_stays_self_contained():
    # A model change without a migration is caught by the drift guard in
    # test_migrations.py, which compares the migrated schema with the models. This keeps
    # the M1 design choice: the artifact table points at its producer by kind and id.
    artifact = SQLModel.metadata.tables["artifact"]
    assert not artifact.foreign_keys, "the artifact table stays self-contained"


def test_a_database_created_before_m1_starts_and_serves_the_registry(tmp_path):
    database = tmp_path / "pre-m1.db"
    owner, experiment_id = str(uuid.uuid4()), str(uuid.uuid4())
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{database}",
        "QUANTA_STORAGE": str(tmp_path / "storage"),
        "QUANTA_DATA_DIR": str(tmp_path / "data"),
        "QUANTA_SANDBOX": "guided",
        "PYTHONPATH": str(BACKEND),
    }
    for name in ("REDIS_URL", "QUANTA_ENGINE_CORPUS", "JWT_SECRET"):
        env.pop(name, None)
    arguments = [str(database), PRE_M1_SCHEMA, owner, experiment_id, json.dumps(small_spec())]
    result = subprocess.run(
        [sys.executable, "-c", UPGRADE, *arguments],
        env=env,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stderr[-4000:]
    out = json.loads(result.stdout.strip().splitlines()[-1])
    assert out["listed"] == [experiment_id] and out["detail"] == 200
    assert out["run"]["status"] == "completed", out["run"]["error"]
    assert out["idle"] is True
    assert "artifact" in out["tables"]
    # Stamped and upgraded: at head, with no difference from the models, and every
    # column the database had before is still there.
    assert out["version"] == [out["head"]]
    assert out["drift"] == []
    for table, columns in frozen_columns().items():
        assert set(columns) <= set(out["columns"][table]), table
    assert out["artifacts"] == [["run_results", out["run"]["result_sha256"], out["run"]["id"]]]
