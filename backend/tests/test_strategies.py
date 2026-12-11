"""Strategies and their versions, and the stable ids of a run (PRD §9.2, build-queue
item 4).

- A run registers its strategy (one per owner and name) and the content-addressed
  version of its source, with a signature read from the source's syntax, never run.
- Versions are immutable. An experiment references the version of its specification's
  code once that code is registered; editing code without running it still registers
  nothing. An experiment can be created from a registered version.
- Every list and read is owner-scoped: another owner's strategy or version is a 404.
- A run's `execution_config_id` is the digest of its canonical execution configuration
  (equal to `config_sha256` for a run that is not a study) and its `environment_id` the
  digest of the environment it recorded; identical inputs give identical ids.
"""

import copy

import pytest
from fastapi.testclient import TestClient
from quanta.contracts import ids
from quanta.db.models import ImmutableRow, ResearchRun, Strategy, StrategyVersion
from quanta.db.session import engine
from quanta.domain.research import provenance
from quanta.main import app
from quanta.services import experiments, strategies
from sqlmodel import Session, select
from test_research_registry import (
    API,
    HeldJobs,
    completed,
    create,
    edit_run,
    finish,
    get,
    patch,
    small_spec,
    start,
    wait,
)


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


def named(name: str) -> dict:
    spec = small_spec()
    spec["strategy"]["name"] = name
    return spec


def strategy_of(client, name: str) -> dict:
    listed = client.get(f"{API}/strategies").json()["strategies"]
    (found,) = [s for s in listed if s["name"] == name]
    response = client.get(f"{API}/strategies/{found['id']}")
    assert response.status_code == 200, response.text
    return response.json()


# ---------------------------------------------------------------- the signature


def test_the_signature_is_read_from_the_source_and_never_run():
    # The source is only parsed: were it executed, os.system would run.
    code = (
        "def strategy(data, p):\n"
        "    import os\n"
        "    os.system('touch /tmp/never')\n"
        "    return data['close'] > p['level'] + p.get('margin', 0) + p['level']\n"
    )
    assert strategies.signature(code) == {
        "entry": "strategy",
        "arguments": ["data", "p"],
        "parameters": ["level", "margin"],
        "output": "signal",
        "parsed": True,
    }
    assert strategies.signature("def strategy(:\n")["parsed"] is False
    assert strategies.signature("x = 1\n")["entry"] is None


# ---------------------------------------------------------------- registration


def test_a_run_registers_its_strategy_and_version(client):
    detail, run = completed(client, spec=named("Registered trend"))
    version_id = run["spec"]["strategy"]["id"]
    assert run["strategy_version_id"] == version_id
    assert detail["strategy_version_id"] == version_id
    strategy = strategy_of(client, "Registered trend")
    assert detail["strategy_id"] == strategy["id"]
    (version,) = strategy["versions"]
    assert version["id"] == version_id and version["version"] == 1
    assert version["sha256"] == run["strategy"]["sha256"]
    assert version["signature"]["parameters"] == ["fast", "slow"]
    assert version["strategy_id"] == strategy["id"] and version["created_at"]
    assert "code" not in version
    one = client.get(f"{API}/strategy-versions/{version_id}")
    assert one.status_code == 200, one.text
    body = one.json()
    assert body["code"] == detail["spec"]["strategy"]["code"]
    assert body["strategy"] == {"id": strategy["id"], "name": "Registered trend"}
    assert body["experiments"] == [
        {"id": detail["id"], "number": detail["number"], "title": detail["title"]}
    ]
    assert body["runs"] == 1
    # The experiment's detail lists the version with its id.
    assert [v["id"] for v in detail["strategy_versions"]] == [version_id]


def test_editing_code_registers_nothing_until_a_run_and_a_restore_finds_it_again(client):
    detail, first = completed(client, spec=named("Edited trend"))
    experiment_id = detail["id"]
    spec = copy.deepcopy(detail["spec"])
    original = spec["strategy"]["code"]
    spec["strategy"]["code"] = original.replace("slow = sma(", "slow = ema(")
    edited = patch(client, experiment_id, {"spec": spec})
    assert edited["strategy_version_id"] is None
    assert [v["version"] for v in edited["strategy_versions"]] == [1]
    second = finish(client, start(client, experiment_id)["id"])
    assert get(client, experiment_id)["strategy_version_id"] == second["strategy_version_id"]
    assert second["strategy_version_id"] != first["strategy_version_id"]
    spec["strategy"]["code"] = original
    restored = patch(client, experiment_id, {"spec": spec})
    assert restored["strategy_version_id"] == first["strategy_version_id"]
    assert [v["version"] for v in strategy_of(client, "Edited trend")["versions"]] == [1, 2]


def test_an_experiment_can_be_created_from_a_strategy_version(client):
    detail, run = completed(client, spec=named("Reused trend"))
    version_id = run["strategy_version_id"]
    other = named("Something else")
    other["strategy"]["code"] = "def strategy(data, params):\n    return data['close'] > 0\n"
    response = client.post(
        f"{API}/experiments",
        json={
            "title": "From a version",
            "hypothesis": "The registered trend rule still beats cash after costs.",
            "spec": other,
            "run": False,
            "strategy_version_id": version_id,
        },
    )
    assert response.status_code == 201, response.text
    made = response.json()
    assert made["strategy_version_id"] == version_id
    assert made["spec"]["strategy"]["name"] == "Reused trend"
    assert made["spec"]["strategy"]["code"] == detail["spec"]["strategy"]["code"]
    # The rest of the specification is the request's own.
    assert made["spec"]["strategy"]["parameters"] == other["strategy"]["parameters"]
    # A PATCH can point an experiment at a version too.
    plain = create(client, run=False, spec=named("Plain"))
    pointed = patch(client, plain["id"], {"strategy_version_id": version_id})
    assert pointed["strategy_version_id"] == version_id
    assert pointed["spec"]["strategy"]["name"] == "Reused trend"


def test_strategies_and_versions_are_immutable(client):
    _, run = completed(client, spec=named("Frozen trend"))
    with Session(engine) as db:
        version = db.get(StrategyVersion, run["strategy_version_id"])
        version.code = "def strategy(data, params):\n    return data['close'] > 0\n"
        db.add(version)
        with pytest.raises(ImmutableRow):
            db.commit()
        db.rollback()
        strategy = db.get(Strategy, version.strategy_id)
        strategy.name = "Renamed"
        db.add(strategy)
        with pytest.raises(ImmutableRow):
            db.commit()


def test_another_owner_gets_404(client):
    detail, run = completed(client, spec=named("Private trend"))
    strategy = strategy_of(client, "Private trend")
    with TestClient(app) as other:
        assert other.get(f"{API}/strategies").json()["strategies"] == []
        assert other.get(f"{API}/strategies/{strategy['id']}").status_code == 404
        version = run["strategy_version_id"]
        assert other.get(f"{API}/strategy-versions/{version}").status_code == 404
        refused = other.post(
            f"{API}/experiments",
            json={
                "title": "Borrowed",
                "hypothesis": "Another owner's strategy version beats cash.",
                "run": False,
                "strategy_version_id": version,
            },
        )
        assert refused.status_code == 404, refused.text
    assert client.get(f"{API}/strategies/{strategy['id']}").status_code == 200


def test_runs_without_the_new_fields_still_read(client):
    """A run stored before revision 0010 and not backfilled reads with nulls."""
    _, run = completed(client, spec=named("Old trend"))
    edit_run(run["id"], strategy_version_id=None, execution_config_id=None, environment_id=None)
    again = client.get(f"{API}/runs/{run['id']}").json()
    assert again["strategy_version_id"] is None and again["execution_config_id"] is None
    assert again["environment_id"] is None and again["status"] == "completed"


# ---------------------------------------------------------------- stable ids


def test_the_execution_config_id_is_the_configuration_digest(client, held):
    spec = named("Configured trend")
    detail = create(client, spec=spec)
    queued = detail["active_run"]
    # Known when the run is queued: it depends on the frozen specification only.
    assert queued["execution_config_id"] is not None and queued["environment_id"] is None
    held.release()
    run = finish(client, queued["id"])
    assert run["execution_config_id"] == run["provenance"]["config_sha256"]
    assert run["execution_config_id"] == ids.execution_config_id(run["spec"])
    # The same configuration in another experiment has the same id.
    twin = create(client, spec=named("Configured trend"), title="Twin")
    twin_run = finish(client, twin["active_run"]["id"])
    assert twin_run["execution_config_id"] == run["execution_config_id"]
    # A change of costs is a new execution configuration.
    costly = named("Configured trend")
    costly["costs"]["commission_bps"] = 9
    third = create(client, spec=costly, title="Costly")
    third_run = finish(client, third["active_run"]["id"])
    assert third_run["execution_config_id"] != run["execution_config_id"]


def test_a_study_adds_its_settings_to_the_execution_config(client):
    detail, run = completed(client, spec=named("Studied trend"))
    response = client.post(
        f"{API}/experiments/{detail['id']}/studies",
        json={"algorithm": "random", "max_trials": 3, "seed": 7},
    )
    assert response.status_code == 202, response.text
    study = wait(client, response.json()["id"])
    assert study["status"] == "completed", study["error"]
    assert study["execution_config_id"] == ids.execution_config_id(study["spec"])
    assert study["execution_config_id"] != run["execution_config_id"]
    assert ids.execution_config(study["spec"])["study"] == study["spec"]["study"]


def test_the_environment_id_is_the_digest_of_the_recorded_environment(client):
    _, first = completed(client, spec=named("Environment trend"))
    second = finish(client, start(client, first["experiment_id"])["id"])
    assert first["environment_id"] == ids.environment_id(first["provenance"])
    snapshot = {key: first["provenance"].get(key) for key in ids.ENVIRONMENT_KEYS}
    assert first["environment_id"] == provenance.digest(snapshot)
    # The same process, the same environment, the same id; and /environment agrees.
    assert second["environment_id"] == first["environment_id"]
    current = client.get(f"{API}/environment").json()
    assert current["environment_id"] == first["environment_id"]
    assert ids.environment_id(current) == first["environment_id"]
    # Another environment is another id.
    moved = copy.deepcopy(first["provenance"])
    moved["environment"]["numpy"] = "0.0.1"
    assert ids.environment_id(moved) != first["environment_id"]


def test_a_failed_run_has_an_execution_config_but_no_environment(client):
    spec = named("Broken trend")
    spec["strategy"]["code"] = 'def strategy(data, params):\n    return data["close"] > 1 / 0\n'
    detail = create(client, spec=spec)
    run = wait(client, detail["active_run"]["id"])
    assert run["status"] == "failed"
    assert run["execution_config_id"] == ids.execution_config_id(run["spec"])
    assert run["environment_id"] is None
    with Session(engine) as db:
        row = db.exec(select(ResearchRun).where(ResearchRun.id == run["id"])).one()
        assert row.provenance == {} and row.environment_id is None
