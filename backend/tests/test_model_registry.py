"""Model registry (labs M8): models, versions, lifecycle stages, audit, rollback,
side-by-side evaluation, lineage, and the study trials counted as earlier trials.

A model version is a registered configuration of the experiment's own strategy, with
the completed run that trained it (an experiment run, or a study and its trial), the
dataset version it read, its environment and a validation report frozen at
registration. API tests drive real runs and studies through the worker.
"""

from __future__ import annotations

import copy

import pytest
import test_research_registry as registry_tests
from alembic import command
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from quanta.db import migrations
from quanta.db.models import ModelStageEvent, ModelVersion, ResearchTrial
from quanta.db.session import engine, initialize
from quanta.main import app
from quanta.services import experiments, model_registry
from sqlalchemy import create_engine, inspect
from sqlmodel import Session, select
from test_optimization import queue_study, trial_table
from test_research_registry import API, completed, create, finish, get, small_spec, start

held = registry_tests.held

MODELS = f"{API}/models"
FAILING_SLOW_100 = (
    "def strategy(data, params):\n"
    '    scale = 1 / (params["slow"] - 100)\n'
    '    fast = sma(data["close"], params["fast"])\n'
    '    slow = sma(data["close"], params["slow"])\n'
    "    return fast > slow\n"
)


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture(autouse=True)
def loose_gate(monkeypatch):
    """These tests cover the M8 gate (out-of-sample bars, look-ahead): the labs M18A risk
    thresholds are switched off here and tested in test_research_m18a.py."""
    monkeypatch.setenv("QUANTA_MODEL_MAX_DRAWDOWN", "1")
    monkeypatch.setenv("QUANTA_MODEL_MIN_DSR", "0")
    monkeypatch.setenv("QUANTA_MODEL_MAX_PBO", "1")


# ---------------------------------------------------------------- helpers


def register(client, run_id, status=201, name="Trend follower", **source) -> dict:
    response = client.post(
        MODELS,
        json={"name": name, "description": "Crossover", "version": {"run_id": run_id, **source}},
    )
    assert response.status_code == status, response.text
    return response.json()


def add_version(client, model_id, run_id, status=201, **source) -> dict:
    response = client.post(f"{MODELS}/{model_id}/versions", json={"run_id": run_id, **source})
    assert response.status_code == status, response.text
    return response.json()


def move(client, model_id, version, to, status=200, reason="", **extra) -> dict:
    response = client.post(
        f"{MODELS}/{model_id}/versions/{version}/transitions",
        json={"to": to, "reason": reason, **extra},
    )
    assert response.status_code == status, response.text
    return response.json()


def walk(client, model_id, version, *stages) -> dict:
    detail = {}
    for stage in stages:
        detail = move(client, model_id, version, stage)
    return detail


def rollback(client, model_id, stage, status=200, reason="Back to the earlier version") -> dict:
    response = client.post(f"{MODELS}/{model_id}/rollback", json={"stage": stage, "reason": reason})
    assert response.status_code == status, response.text
    return response.json()


def model(client, model_id) -> dict:
    response = client.get(f"{MODELS}/{model_id}")
    assert response.status_code == 200, response.text
    return response.json()


def version_of(detail, number) -> dict:
    return next(v for v in detail["versions"] if v["version"] == number)


def stages(detail) -> dict:
    return {v["version"]: v["stage"] for v in detail["versions"]}


def events(detail) -> list[tuple]:
    """The audit trail, oldest first: (version, kind, from, to)."""
    return [(e["version"], e["kind"], e["from"], e["to"]) for e in reversed(detail["history"])]


def failing_study_spec() -> dict:
    spec = small_spec()
    spec["strategy"]["code"] = FAILING_SLOW_100
    return spec


# ---------------------------------------------------------------- registration


def test_a_model_needs_a_completed_owned_training_run(client, held):
    assert client.post(MODELS, json={"name": "No run"}).status_code == 422
    register(client, "no-such-run", status=404)

    queued = create(client)
    pending = register(client, queued["active_run"]["id"], status=409)
    assert "not completed" in pending["detail"]
    held.release()
    finish(client, queued["active_run"]["id"])

    spec = small_spec()
    spec["strategy"]["code"] = "def strategy(data, params):\n    raise ValueError('no signal')\n"
    broken = create(client, spec=spec, title="Broken")
    failed = registry_tests.wait(client, broken["active_run"]["id"])
    assert failed["status"] == "failed"
    assert "not completed" in register(client, failed["id"], status=409)["detail"]

    # Another owner's completed run is not found, and registers nothing.
    with TestClient(app) as stranger:
        _, theirs = completed(stranger, title="Theirs")
    register(client, theirs["id"], status=404)
    assert client.get(MODELS).json()["models"] == []


def test_registration_records_lineage_and_a_frozen_validation_report(client):
    detail, run = completed(client)
    created = register(client, run["id"], note="First cut")
    assert created["name"] == "Trend follower" and created["description"] == "Crossover"
    assert "no live deployment" in created["notice"]
    [version] = created["versions"]
    results, prov = run["results"], run["provenance"]
    split = results["validation"]["train_test"]
    assert version["version"] == 1 and version["stage"] == "development"
    assert version["note"] == "First cut"
    assert version["selection"] == "selected"
    assert version["parameters"] == split["selected"]["params"]
    # Lineage: the training experiment and run, the dataset version, the strategy version.
    assert version["experiment"] == {
        "id": detail["id"],
        "number": detail["number"],
        "title": detail["title"],
    }
    assert version["run"] == {"id": run["id"], "number": run["number"], "kind": "run"}
    assert version["trial"] is None
    assert version["dataset"]["id"] == prov["dataset"]["version_id"]
    assert version["dataset"]["key"] == prov["dataset"]["key"]
    assert version["strategy"] == run["spec"]["strategy"]
    # Labelled synthetic data says so.
    assert version["synthetic"] is True
    # Schema, signature, environment and code revision come from the run.
    assert version["schema"]["parameters"] == run["spec"]["experiment"]["strategy"]["parameters"]
    assert version["schema"]["base"] == run["spec"]["experiment"]["strategy"]["base"]
    assert set(version["signature"]["input"]["columns"]) >= {"open", "high", "low", "close"}
    assert set(version["signature"]["parameters"]) == set(version["parameters"])
    assert version["signature"]["output"]["type"] == "signal"
    assert version["environment"]["lockfile_sha256"] == prov["environment"].get("lockfile_sha256")
    assert version["environment"]["engine_abi"] == prov["environment"].get("engine_abi")
    assert version["environment"]["engine"] == prov["engine"]
    assert version["code_revision"] == {
        "commit": prov["git_commit"],
        "source": prov["code_revision_source"],
    }
    # Artifacts: the run's results document and the validation report itself.
    kinds = {a["kind"]: a for a in version["artifacts"]}
    assert kinds["run_results"]["sha256"] == prov["result_sha256"]
    assert kinds["validation_report"]["sha256"] == version["evaluation_sha256"]

    # The report prefers walk-forward over the holdout, and counts its observations.
    report = version["evaluation"]
    walk = results["validation"]["walk_forward"]
    assert report["out_of_sample"]["source"] == "walk_forward"
    assert report["out_of_sample"]["bars"] == walk["out_of_sample"]["bars"]
    assert report["out_of_sample"]["metrics"] == walk["aggregate"]["out_of_sample"]
    sources = {s["source"]: s for s in report["sources"]}
    assert sources["train_test"]["bars"] == split["out_of_sample"]["bars"]
    assert sources["train_test"]["metrics"] == split["selected"]["out_of_sample"]
    assert report["in_sample"] == split["selected"]["in_sample"]
    assert report["look_ahead"]["passed"] is True
    assert report["trials"]["run"] == 4 and report["trials"]["deflation_n"] == 4
    assert report["trials"]["at_registration"] == {"runs": 4, "study_trials": 0, "total": 4}
    assert report["trials"]["undercounted"] is False
    assert version["approval"]["ready"] is True and version["approval"]["reasons"] == []

    # Registration is the first audit row; the experiment's base configuration is a
    # second version of the same model, with the base arms in its report.
    assert events(created) == [(1, "register", None, "development")]
    base = add_version(client, created["id"], run["id"], configuration="base")
    second = version_of(base, 2)
    assert second["selection"] == "base"
    assert second["parameters"] == run["spec"]["experiment"]["strategy"]["base"]
    assert (
        second["evaluation"]["out_of_sample"]["metrics"] == walk["aggregate"]["base_out_of_sample"]
    )
    assert [v["version"] for v in base["versions"]] == [2, 1]

    # The detail endpoint of one version carries its own history.
    response = client.get(f"{MODELS}/{created['id']}/versions/1")
    assert response.status_code == 200
    assert response.json()["history"][0]["kind"] == "register"

    # A model name is unique per owner; its description is an annotation that may change.
    assert "exists" in register(client, run["id"], status=409)["detail"]
    patched = client.patch(f"{MODELS}/{created['id']}", json={"description": "Annotated"})
    assert patched.status_code == 200 and patched.json()["description"] == "Annotated"
    listed = client.get(MODELS).json()
    assert [(m["name"], m["versions"]) for m in listed["models"]] == [("Trend follower", 2)]
    assert listed["models"][0]["latest"]["version"] == 2


def test_a_nested_run_is_validated_on_its_nested_out_of_sample_result(client):
    spec = small_spec()
    spec["validation"]["nested"] = {}
    _, run = completed(client, spec=spec)
    nested = run["results"]["validation"]["nested"]
    assert nested["status"] == "completed"
    report = register(client, run["id"])["versions"][0]["evaluation"]
    assert report["out_of_sample"]["source"] == "nested_walk_forward"
    assert report["out_of_sample"]["bars"] == nested["out_of_sample"]["bars"]
    assert report["out_of_sample"]["metrics"] == nested["aggregate"]["out_of_sample"]


def test_registration_from_a_study_trial_copies_its_parameters_and_links_the_trial(client):
    detail = create(client, run=False, spec=failing_study_spec())
    study = finish(client, queue_study(client, detail["id"], algorithm="grid", seed=4)["id"])
    best = study["results"]["best"]
    rows = trial_table(client, study["id"])["trials"]
    by_number = {r["number"]: r for r in rows}

    # By default the study's best trial, evaluated once on the untouched test window.
    created = register(client, study["id"])
    [version] = created["versions"]
    assert version["selection"] == "trial"
    assert version["trial"]["number"] == best["number"]
    assert version["parameters"] == best["params"] == by_number[best["number"]]["params"]
    assert version["run"]["kind"] == "study"
    assert version["schema"]["search_space"] == study["spec"]["study"]["search_space"]
    report = version["evaluation"]
    assert report["out_of_sample"]["source"] == "study_test_window"
    assert report["out_of_sample"]["bars"] == study["results"]["selection"]["test"]["bars"]
    assert report["out_of_sample"]["metrics"] == best["out_of_sample"]
    assert report["in_sample"] == by_number[best["number"]]["metrics"]
    assert report["trials"]["at_registration"]["study_trials"] == 4

    # A chosen complete trial that was not the best: its parameters, no test-window result.
    other = next(r for r in rows if r["status"] == "complete" and r["number"] != best["number"])
    chosen = version_of(
        add_version(client, created["id"], study["id"], trial_number=other["number"]), 2
    )
    assert chosen["parameters"] == other["params"]
    assert chosen["trial"]["number"] == other["number"]
    assert chosen["evaluation"]["out_of_sample"] is None
    assert "best trial" in chosen["evaluation"]["missing"]
    assert chosen["approval"]["ready"] is False

    # Promotion to Approved is refused without an out-of-sample validation report.
    move(client, created["id"], 2, "validation")
    refused = move(client, created["id"], 2, "approved", status=409)
    assert "out-of-sample" in refused["detail"]
    assert stages(model(client, created["id"]))[2] == "validation"

    # Failed and pruned trials are refused; so are a missing trial and wrong fields.
    failed = next(r for r in rows if r["status"] == "failed")
    assert (
        "failed"
        in add_version(
            client, created["id"], study["id"], status=409, trial_number=failed["number"]
        )["detail"]
    )
    with Session(engine) as db:
        row = db.exec(
            select(ResearchTrial).where(
                ResearchTrial.run_id == study["id"], ResearchTrial.number == other["number"]
            )
        ).one()
        row.status = "pruned"
        db.add(row)
        db.commit()
    assert (
        "pruned"
        in add_version(
            client, created["id"], study["id"], status=409, trial_number=other["number"]
        )["detail"]
    )
    add_version(client, created["id"], study["id"], status=404, trial_number=99)
    add_version(client, created["id"], study["id"], status=422, configuration="base")
    _, plain = completed(client, title="Plain run")
    add_version(client, created["id"], plain["id"], status=422, trial_number=0)


# ---------------------------------------------------------------- lifecycle


def test_invalid_transitions_are_refused_and_every_transition_is_audited(client):
    _, run = completed(client)
    created = register(client, run["id"])
    model_id = created["id"]
    assert created["versions"][0]["allowed"] == ["validation", "archived"]

    for target in ("approved", "staging", "production_ready", "development"):
        refused = move(client, model_id, 1, target, status=409)
        assert "Development" in refused["detail"]
    move(client, model_id, 1, "deployed", status=422)
    move(client, model_id, 1, "validation", status=409, expected_stage="approved")
    assert len(model(client, model_id)["history"]) == 1

    walked = walk(client, model_id, 1, "validation", "approved", "staging", "production_ready")
    move(client, model_id, 1, "staging", status=409)  # back down goes to Approved only
    archived = move(client, model_id, 1, "archived", reason="Superseded")
    assert archived["versions"][0]["stage"] == "archived"
    assert archived["holders"] == {"staging": None, "production_ready": None}
    # Archived is terminal, except for an audited restore to Development.
    for target in ("validation", "approved", "staging", "production_ready"):
        move(client, model_id, 1, target, status=409)
    restored = move(client, model_id, 1, "development", reason="Needed again")

    assert events(restored) == [
        (1, "register", None, "development"),
        (1, "transition", "development", "validation"),
        (1, "transition", "validation", "approved"),
        (1, "transition", "approved", "staging"),
        (1, "transition", "staging", "production_ready"),
        (1, "transition", "production_ready", "archived"),
        (1, "restore", "archived", "development"),
    ]
    newest = restored["history"][0]
    assert newest["reason"] == "Needed again" and newest["actor"] and newest["created_at"]
    assert [e["number"] for e in restored["history"]] == list(range(7, 0, -1))
    history = client.get(f"{MODELS}/{model_id}/history").json()["events"]
    assert history == restored["history"]
    assert walked["holders"] == {"staging": None, "production_ready": 1}
    with Session(engine) as db:
        rows = db.exec(select(ModelStageEvent).where(ModelStageEvent.model_id == model_id)).all()
    assert len(rows) == 7


def test_single_holder_stages_demote_the_previous_holder(client):
    _, run = completed(client)
    model_id = register(client, run["id"])["id"]
    add_version(client, model_id, run["id"], configuration="base")
    add_version(client, model_id, run["id"])
    for number in (1, 2, 3):
        walk(client, model_id, number, "validation", "approved")

    walk(client, model_id, 1, "staging")
    detail = move(client, model_id, 2, "staging", reason="Better costs")
    assert stages(detail) == {1: "approved", 2: "staging", 3: "approved"}
    assert detail["holders"] == {"staging": 2, "production_ready": None}
    demotion = detail["history"][1]
    assert (demotion["version"], demotion["kind"], demotion["from"], demotion["to"]) == (
        1,
        "demotion",
        "staging",
        "approved",
    )
    assert "version 2" in demotion["reason"]

    move(client, model_id, 2, "production_ready")
    walk(client, model_id, 3, "staging", "production_ready")
    detail = model(client, model_id)
    assert stages(detail) == {1: "approved", 2: "approved", 3: "production_ready"}
    assert detail["holders"] == {"staging": None, "production_ready": 3}
    assert events(detail)[-2:] == [
        (2, "demotion", "production_ready", "approved"),
        (3, "transition", "staging", "production_ready"),
    ]
    with Session(engine) as db:
        rows = db.exec(select(ModelVersion).where(ModelVersion.model_id == model_id)).all()
    assert sorted(r.holds for r in rows if r.holds) == ["production_ready"]


def test_rollback_restores_the_previous_holder_and_is_audited(client):
    _, run = completed(client)
    model_id = register(client, run["id"])["id"]
    add_version(client, model_id, run["id"], configuration="base")
    rollback(client, model_id, "production_ready", status=409)  # nobody held it yet

    walk(client, model_id, 1, "validation", "approved", "staging", "production_ready")
    rollback(client, model_id, "production_ready", status=409)  # no earlier holder
    walk(client, model_id, 2, "validation", "approved", "staging", "production_ready")
    # Staging's previous holder (version 2) now holds Production-ready: no staging rollback.
    assert model(client, model_id)["rollback"] == {"staging": None, "production_ready": 1}

    detail = rollback(client, model_id, "production_ready", reason="Version 2 drifted")
    assert stages(detail) == {1: "production_ready", 2: "approved"}
    assert detail["holders"]["production_ready"] == 1
    assert events(detail)[-2:] == [
        (2, "demotion", "production_ready", "approved"),
        (1, "rollback", "approved", "production_ready"),
    ]
    assert detail["history"][0]["reason"] == "Version 2 drifted"

    # Rolling back again swaps them back: the previous holder is now version 2.
    assert stages(rollback(client, model_id, "production_ready")) == {
        1: "approved",
        2: "production_ready",
    }
    # An archived previous holder must be restored and approved again first.
    move(client, model_id, 1, "archived")
    refused = rollback(client, model_id, "production_ready", status=409)
    assert "archived" in refused["detail"]
    rollback(client, model_id, "development", status=422)


def test_approval_needs_enough_out_of_sample_observations(client, monkeypatch):
    _, run = completed(client)
    model_id = register(client, run["id"])["id"]
    bars = model(client, model_id)["versions"][0]["evaluation"]["out_of_sample"]["bars"]
    move(client, model_id, 1, "validation")

    monkeypatch.setenv("QUANTA_MODEL_MIN_OOS_BARS", str(bars + 1))
    detail = model(client, model_id)
    assert detail["gate"]["min_oos_bars"] == bars + 1
    assert detail["versions"][0]["approval"]["ready"] is False
    refused = move(client, model_id, 1, "approved", status=409)
    assert f"{bars} out-of-sample bars" in refused["detail"]
    assert len(model(client, model_id)["history"]) == 2

    monkeypatch.setenv("QUANTA_MODEL_MIN_OOS_BARS", str(bars))
    assert stages(move(client, model_id, 1, "approved")) == {1: "approved"}


def test_versions_are_immutable_except_for_their_stage(client):
    _, run = completed(client)
    model_id = register(client, run["id"])["id"]
    with Session(engine) as db:
        row = db.exec(select(ModelVersion).where(ModelVersion.model_id == model_id)).one()
        row.parameters = {"fast": 1, "slow": 2}
        db.add(row)
        with pytest.raises(model_registry.ImmutableRow):
            db.commit()
        db.rollback()
        event = db.exec(select(ModelStageEvent).where(ModelStageEvent.model_id == model_id)).one()
        event.reason = "rewritten"
        db.add(event)
        with pytest.raises(model_registry.ImmutableRow):
            db.commit()


# ---------------------------------------------------------------- lineage guard and ownership


def test_deleting_an_experiment_that_backs_a_model_version_is_refused(client):
    detail, run = completed(client)
    model_id = register(client, run["id"])["id"]
    move(client, model_id, 1, "archived")
    refused = client.delete(f"{API}/experiments/{detail['id']}")
    assert refused.status_code == 409
    assert "Trend follower v1" in refused.json()["detail"]
    assert get(client, detail["id"])["id"] == detail["id"]
    # An experiment that backs no model is deleted as before.
    unbacked, _ = completed(client, title="Unbacked")
    assert client.delete(f"{API}/experiments/{unbacked['id']}").status_code == 200


def test_models_are_private_to_their_owner(client):
    _, run = completed(client)
    created = register(client, run["id"])
    model_id = created["id"]
    walk(client, model_id, 1, "validation", "approved", "staging", "production_ready")
    add_version(client, model_id, run["id"], configuration="base")
    with TestClient(app) as stranger:
        assert stranger.get(MODELS).json()["models"] == []
        for method, path, payload in (
            ("GET", f"/models/{model_id}", None),
            ("PATCH", f"/models/{model_id}", {"description": "Taken over"}),
            ("GET", f"/models/{model_id}/versions/1", None),
            ("GET", f"/models/{model_id}/history", None),
            ("GET", f"/models/{model_id}/compare?versions=1,2", None),
            ("POST", f"/models/{model_id}/versions", {"run_id": run["id"]}),
            ("POST", f"/models/{model_id}/versions/1/transitions", {"to": "archived"}),
            ("POST", f"/models/{model_id}/rollback", {"stage": "production_ready"}),
        ):
            response = stranger.request(method, API + path, json=payload)
            assert response.status_code == 404, (method, path, response.text)
    after = model(client, model_id)
    assert stages(after) == {1: "production_ready", 2: "development"}
    assert after["description"] == "Crossover"


def test_guests_get_small_quotas(client):
    _, run = completed(client)
    limits = client.get(MODELS).json()["limits"]
    assert limits["models"] == model_registry.LIMITS["guest"]["models"]
    for index in range(limits["models"]):
        register(client, run["id"], name=f"Model {index}")
    refused = register(client, run["id"], name="One too many", status=409)
    assert str(limits["models"]) in refused["detail"]


# ---------------------------------------------------------------- comparison


def test_versions_compare_side_by_side_with_their_own_configuration(client):
    detail, run = completed(client)
    model_id = register(client, run["id"])["id"]
    add_version(client, model_id, run["id"], configuration="base")
    study = finish(client, queue_study(client, detail["id"], algorithm="grid", seed=2)["id"])
    add_version(client, model_id, study["id"])
    best = study["results"]["best"]
    rows = trial_table(client, study["id"])["trials"]
    other = next(r for r in rows if r["number"] != best["number"])
    add_version(client, model_id, study["id"], trial_number=other["number"])

    response = client.get(f"{MODELS}/{model_id}/compare", params={"versions": "1,2,3,4"})
    assert response.status_code == 200, response.text
    comparison = response.json()
    assert [v["version"] for v in comparison["versions"]] == [1, 2, 3, 4]
    assert [i["run_id"] for i in comparison["items"]] == [
        run["id"],
        run["id"],
        study["id"],
        study["id"],
    ]
    sharpe = next(
        m
        for c in comparison["categories"]
        if c["id"] == "risk"
        for m in c["metrics"]
        if m["id"] == "sharpe"
    )["values"]
    results = run["results"]
    split = results["validation"]["train_test"]
    walk = results["validation"]["walk_forward"]["aggregate"]
    assert sharpe[0] == {
        "full": results["headline"]["metrics"]["sharpe"],
        "in_sample": split["selected"]["in_sample"]["sharpe"],
        "out_of_sample": split["selected"]["out_of_sample"]["sharpe"],
        "walk_forward": walk["out_of_sample"]["sharpe"],
    }
    assert sharpe[1] == {
        "full": results["headline"]["metrics"]["sharpe"],
        "in_sample": split["base"]["in_sample"]["sharpe"],
        "out_of_sample": split["base"]["out_of_sample"]["sharpe"],
        "walk_forward": walk["base_out_of_sample"]["sharpe"],
    }
    assert sharpe[2] == {
        "full": None,
        "in_sample": best["selection"]["sharpe"],
        "out_of_sample": best["out_of_sample"]["sharpe"],
        "walk_forward": None,
    }
    assert sharpe[3] == {
        "full": None,
        "in_sample": other["metrics"]["sharpe"],
        "out_of_sample": None,
        "walk_forward": None,
    }
    for params in ({"versions": "1"}, {"versions": "1,1"}):
        assert client.get(f"{MODELS}/{model_id}/compare", params=params).status_code == 422
    assert client.get(f"{MODELS}/{model_id}/compare", params={"versions": "1,9"}).status_code == 404


# ---------------------------------------------------------------- multiple testing


def test_earlier_trials_include_study_trials(client):
    detail = create(client, run=False)
    space = {
        "fast": {"type": "integer", "low": 5, "high": 40},
        "slow": {"type": "integer", "low": 60, "high": 200, "step": 10},
    }
    study = finish(
        client,
        queue_study(
            client, detail["id"], algorithm="random", search_space=space, max_trials=6, seed=11
        )["id"],
    )
    rows = trial_table(client, study["id"])["trials"]
    counted = {
        tuple(sorted(r["params"].items())) for r in rows if r["status"] in ("complete", "failed")
    }
    grid = {(("fast", f), ("slow", s)) for f in (10, 20) for s in (100, 150)}
    expected = len(counted - grid)
    assert expected > 0

    run = finish(client, start(client, detail["id"])["id"])
    assert run["spec"]["prior_trials"] == expected
    assert run["results"]["diagnostics"]["trials"] == {
        "run": 4,
        "strategy_configurations": 4 + expected,
    }
    deflated = run["results"]["diagnostics"]["deflated_sharpe"]
    if deflated["status"] == "completed":
        assert deflated["trials"] == 4 + expected

    # The validation report shows the count, study trials included.
    report = register(client, run["id"])["versions"][0]["evaluation"]
    assert report["trials"]["prior_trials"] == expected
    assert report["trials"]["deflation_n"] == 4 + expected
    assert report["trials"]["at_registration"] == {
        "runs": 4,
        "study_trials": len(counted),
        "total": len(counted | grid),
    }

    # A rerun still copies the frozen count instead of recounting.
    copy_ = finish(client, client.post(f"{API}/runs/{run['id']}/rerun").json()["id"])
    assert copy_["spec"]["prior_trials"] == expected
    assert copy_["reproduction"]["verdict"] == "identical"


def test_a_later_study_raises_the_count_shown_at_registration(client):
    detail, run = completed(client)
    spec = copy.deepcopy(detail["spec"])
    assert run["spec"]["prior_trials"] == 0
    space = {
        "fast": {"type": "categorical", "choices": [11, 12, 13]},
        "slow": {"type": "categorical", "choices": [100]},
    }
    study = finish(
        client,
        queue_study(client, detail["id"], algorithm="grid", search_space=space)["id"],
    )
    assert spec == get(client, detail["id"])["spec"]
    trials = trial_table(client, study["id"])["trials"]
    report = register(client, run["id"])["versions"][0]["evaluation"]
    # The run's deflated Sharpe used 4 trials; the search has tried more since.
    assert report["trials"]["deflation_n"] == 4
    assert report["trials"]["at_registration"]["total"] == 4 + len(trials)
    assert report["trials"]["undercounted"] is True


# ---------------------------------------------------------------- migration


def test_revision_0007_adds_the_registry_tables_to_earlier_databases(tmp_path):
    script = ScriptDirectory.from_config(migrations.config())
    assert script.get_revision("0007").down_revision == "0006"
    tables = {"model", "modelversion", "modelstageevent"}
    earlier = create_engine(f"sqlite:///{tmp_path / 'earlier.db'}")
    with earlier.begin() as connection:
        command.upgrade(migrations.config(connection), "0006")
    assert not tables & set(inspect(earlier).get_table_names())
    assert initialize(earlier) == "upgraded"
    assert tables <= set(inspect(earlier).get_table_names())
    with earlier.begin() as connection:
        command.downgrade(migrations.config(connection), "0006")
    assert not tables & set(inspect(earlier).get_table_names())
