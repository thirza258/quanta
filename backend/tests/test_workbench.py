"""The Research Workbench hub's read endpoints (labs M15B).

`/api/v1/research/workbench` gathers what the hub shows across every experiment of
the owner, so the web app makes one request per tab rather than one per experiment:

- `GET /workbench` counts experiments, runs, studies, walk-forward results, models and
  artifacts, and lists the newest runs.
- `GET /workbench/studies` lists every hyperparameter study, newest first, with its
  algorithm, objectives, status, best trial and the study-wide DSR and PBO.
- `GET /workbench/walk-forward` lists completed runs whose specification asked for a
  single or nested walk-forward, with the out-of-sample aggregate of each.
- `GET /workbench/runs` lists runs (optionally by status) to pick for a comparison.

All four are read-only and owner-scoped: another owner sees zero counts and empty
pages. The lists are paginated by `offset` and `limit` (1 to 100) and report `total`.

Runs execute in a background job, so every test waits until no research job is pending.
"""

import copy
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from quanta.core.limits import limiter
from quanta.db.models import ResearchExperiment, ResearchRun
from quanta.db.session import engine
from quanta.main import app
from quanta.services import experiments
from sqlmodel import Session
from test_research_registry import API, completed, create, finish

HUB = f"{API}/workbench"
LISTS = ("studies", "walk-forward", "runs")


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


def ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def hub(client, path="", **params) -> dict:
    return ok(client.get(f"{HUB}/{path}" if path else HUB, params=params))


class Lab:
    """One owner with a completed run (walk-forward on) and a completed grid study."""

    def __init__(self, client, run_experiment, run, study_experiment, study):
        self.client = client
        self.run_experiment, self.run = run_experiment, run
        self.study_experiment, self.study = study_experiment, study


@pytest.fixture(scope="module")
def lab():
    limiter.records.clear()
    with TestClient(app) as client:
        run_experiment, run = completed(client, title="Hub walk-forward")
        study_experiment = create(client, run=False, title="Hub study")
        started = client.post(
            f"{API}/experiments/{study_experiment['id']}/studies",
            json={"algorithm": "grid", "seed": 5},
        )
        assert started.status_code == 202, started.text
        study = finish(client, started.json()["id"])
        yield Lab(client, run_experiment, run, study_experiment, study)
    assert experiments.idle(60)


def brief(experiment: dict) -> dict:
    return {"id": experiment["id"], "number": experiment["number"], "title": experiment["title"]}


def later(minutes: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()


def insert_copy(run_id: str, owner: str, experiment_id: str, minutes: int, **changes) -> str:
    """A copy of a stored run under another owner and experiment, `minutes` in the future."""
    with Session(engine) as db:
        source = db.get(ResearchRun, run_id)
        row = ResearchRun(
            id=str(uuid.uuid4()),
            experiment_id=experiment_id,
            owner=owner,
            number=changes.pop("number", minutes),
            kind=changes.pop("kind", source.kind),
            status=changes.pop("status", source.status),
            spec=copy.deepcopy(changes.pop("spec", source.spec)),
            provenance=copy.deepcopy(changes.pop("provenance", source.provenance)),
            results=copy.deepcopy(changes.pop("results", source.results)),
            summary=copy.deepcopy(changes.pop("summary", source.summary)),
            created_at=later(minutes),
            started_at=later(minutes),
            finished_at=changes.pop("finished_at", later(minutes)),
            heartbeat_at=time.time(),
            **changes,
        )
        db.add(row)
        db.commit()
        return row.id


def owner_of(run_id: str) -> str:
    with Session(engine) as db:
        return db.get(ResearchRun, run_id).owner


def owner_of_cookie(client, experiment_id: str) -> str:
    """The owner a client's guest cookie stands for, read from an experiment it made."""
    with Session(engine) as db:
        return db.get(ResearchExperiment, experiment_id).owner


def delete_run(run_id: str) -> None:
    with Session(engine) as db:
        db.delete(db.get(ResearchRun, run_id))
        db.commit()


# ---------------------------------------------------------------- overview


def test_the_overview_counts_every_experiment_and_lists_the_newest_runs(lab):
    body = hub(lab.client)
    artifacts = ok(lab.client.get(f"{API}/artifacts"))["total"]
    assert body["counts"] == {
        "experiments": 2,
        "runs": 1,
        "studies": 1,
        "walk_forward": 1,
        "nested": 0,
        "active": 0,
        "models": 0,
        "artifacts": artifacts,
    }
    assert artifacts >= 2  # the run's results and the study's results
    recent = body["recent"]
    assert [r["id"] for r in recent] == [lab.study["id"], lab.run["id"]]
    study, run = recent
    assert study["kind"] == "study" and run["kind"] == "run"
    assert study["experiment"] == brief(lab.study_experiment)
    assert run["experiment"] == brief(lab.run_experiment)
    assert run["status"] == "completed" and run["finished_at"]
    # The default dataset is generated, so the hub can mark it as simulated.
    assert run["dataset"]["synthetic"] is True and run["dataset"]["kind"] == "synthetic"
    assert run["dataset"]["label"]
    assert run["metrics"] == lab.run["summary"]["metrics"]
    # A list row is lean: no specification, provenance or results.
    assert not {"spec", "provenance", "results"} & set(run)


# ---------------------------------------------------------------- studies


def test_studies_lists_every_study_with_its_settings_best_trial_and_diagnostics(lab):
    body = hub(lab.client, "studies")
    assert (body["total"], body["offset"], body["limit"]) == (1, 0, 20)
    [row] = body["studies"]
    results = lab.study["results"]
    assert row["id"] == lab.study["id"] and row["number"] == lab.study["number"]
    assert row["kind"] == "study" and row["status"] == "completed"
    assert row["experiment"] == brief(lab.study_experiment)
    assert row["dataset"]["synthetic"] is True
    study = row["study"]
    assert study["algorithm"] == "grid" and study["objective"] == "sharpe"
    assert study["objectives"] is None and study["direction"] == "maximize"
    assert study["seed"] == 5 and study["max_trials"] == lab.study["spec"]["study"]["max_trials"]
    # Only a gp study has acquisition settings.
    assert {study[k] for k in ("acquisition", "xi", "kappa", "startup_trials")} == {None}
    assert study["trials"] == results["trials"] and study["trials"]["total"] == 4
    best = results["best"]
    assert study["best"] == {
        "number": best["number"],
        "value": best["value"],
        "params": best["params"],
        "selection_sharpe": best["selection"]["sharpe"],
        "out_of_sample_sharpe": best["out_of_sample"]["sharpe"],
        "out_of_sample_return": best["out_of_sample"]["total_return"],
        "decay": best["decay"],
    }
    diagnostics = results["diagnostics"]
    assert study["deflated_sharpe"] == diagnostics["deflated_sharpe"].get("dsr")
    assert study["pbo"] == diagnostics["pbo"].get("pbo")
    assert study["diagnostics"] == {
        "deflated_sharpe": diagnostics["deflated_sharpe"].get("reason"),
        "pbo": diagnostics["pbo"].get("reason"),
    }
    assert study["pareto_size"] is None
    assert not {"spec", "provenance", "results"} & set(row)


def test_a_queued_study_reads_its_settings_from_the_frozen_specification(lab):
    with TestClient(app) as other:
        experiment = create(other, run=False, title="Queued")
        owner = owner_of_cookie(other, experiment["id"])
        queued = insert_copy(
            lab.study["id"],
            owner,
            experiment["id"],
            1,
            status="queued",
            results=None,
            summary={},
            finished_at=None,
            progress={"done": 0, "total": 4},
        )
        [row] = hub(other, "studies")["studies"]
        assert row["id"] == queued and row["status"] == "queued"
        assert row["study"]["algorithm"] == "grid" and row["study"]["objective"] == "sharpe"
        assert row["study"]["best"] is None and row["study"]["trials"] is None
        assert row["study"]["deflated_sharpe"] is None and row["study"]["pbo"] is None
        assert row["progress"] == {"done": 0, "total": 4}
        assert hub(other)["counts"]["active"] == 1


def test_a_gaussian_process_study_shows_its_acquisition_settings(lab):
    with TestClient(app) as other:
        experiment = create(other, run=False, title="GP")
        owner = owner_of_cookie(other, experiment["id"])

        def settings(**gp) -> dict:
            frozen = {**lab.study["spec"]["study"], "algorithm": "gp", **gp}
            return {**lab.study["spec"], "study": frozen}

        insert_copy(
            lab.study["id"],
            owner,
            experiment["id"],
            1,
            spec=settings(acquisition="ei", xi=0.01, startup_trials=5),
        )
        insert_copy(
            lab.study["id"],
            owner,
            experiment["id"],
            2,
            spec=settings(acquisition="ucb", kappa=1.96, startup_trials=3),
        )
        ucb, ei = (row["study"] for row in hub(other, "studies")["studies"])
        assert ei["algorithm"] == "gp"
        assert (ei["acquisition"], ei["xi"], ei["kappa"], ei["startup_trials"]) == (
            "ei",
            0.01,
            None,
            5,
        )
        assert (ucb["acquisition"], ucb["xi"], ucb["kappa"], ucb["startup_trials"]) == (
            "ucb",
            None,
            1.96,
            3,
        )


# ---------------------------------------------------------------- walk-forward


def test_walk_forward_lists_completed_runs_with_their_out_of_sample_aggregate(lab):
    body = hub(lab.client, "walk-forward")
    assert body["total"] == 1
    [row] = body["runs"]
    assert row["id"] == lab.run["id"] and row["kind"] == "run" and row["current"] is True
    assert row["experiment"] == brief(lab.run_experiment)
    walk = lab.run["results"]["validation"]["walk_forward"]
    aggregate = walk["aggregate"]
    assert row["walk_forward"] == {
        "status": "completed",
        "reason": None,
        "mode": walk["mode"],
        "folds": len(walk["folds"]),
        "train_bars": walk["train_bars"],
        "test_bars": walk["test_bars"],
        "out_of_sample": {
            key: aggregate["out_of_sample"][key]
            for key in ("sharpe", "total_return", "cagr", "max_drawdown")
        },
        "base_out_of_sample_sharpe": aggregate["base_out_of_sample"]["sharpe"],
        "mean_in_sample_sharpe": aggregate["mean_in_sample_sharpe"],
        "decay": aggregate["decay"],
        "positive_folds": aggregate["positive_folds"],
        "distinct_choices": aggregate["distinct_choices"],
        "span": walk["out_of_sample"],
    }
    assert row["nested"] is None
    assert row["dataset"]["synthetic"] is True
    # A study is not a walk-forward result, whatever its specification says.
    assert lab.study["id"] not in {r["id"] for r in body["runs"]}
    assert hub(lab.client, "walk-forward", mode="nested")["total"] == 0
    assert hub(lab.client, "walk-forward", mode="single")["total"] == 1


def test_nested_and_skipped_walk_forwards_are_listed_with_their_mode_or_reason(lab):
    with TestClient(app) as other:
        experiment = create(other, run=False, title="Shapes")
        owner = owner_of_cookie(other, experiment["id"])
        spec = copy.deepcopy(lab.run["spec"])
        spec["experiment"]["validation"]["nested"] = {
            "inner_train_bars": 120,
            "inner_validation_bars": 60,
            "inner_anchored": False,
            "embargo_bars": 5,
            "label_horizon_bars": 1,
        }
        results = copy.deepcopy(lab.run["results"])
        outer = results["validation"]["walk_forward"]
        results["validation"]["nested"] = {
            **copy.deepcopy(outer),
            "aggregate": {
                **outer["aggregate"],
                "mean_inner_validation_sharpe": 0.4,
                "inner_validation_decay": 0.25,
            },
            "stability": {"modal_share": 0.75},
        }
        nested = insert_copy(lab.run["id"], owner, experiment["id"], 2, spec=spec, results=results)
        skipped_results = copy.deepcopy(lab.run["results"])
        skipped_results["validation"]["walk_forward"] = {
            "status": "skipped",
            "reason": "Too few bars for one fold.",
        }
        skipped = insert_copy(
            lab.run["id"], owner, experiment["id"], 1, kind="rerun", results=skipped_results
        )
        off = copy.deepcopy(lab.run["spec"])
        off["experiment"]["validation"]["walk_forward"] = False
        insert_copy(lab.run["id"], owner, experiment["id"], 3, spec=off)  # not listed

        body = hub(other, "walk-forward")
        assert body["total"] == 2
        first, second = body["runs"]
        assert first["id"] == nested and second["id"] == skipped
        assert first["nested"]["status"] == "completed"
        assert first["nested"]["mean_inner_validation_sharpe"] == 0.4
        assert first["nested"]["inner_validation_decay"] == 0.25
        assert first["nested"]["modal_share"] == 0.75
        assert first["walk_forward"]["status"] == "completed"
        # The run numbered 3 is the experiment's latest completed run of kind `run`.
        assert first["current"] is False
        assert second["walk_forward"] == {
            "status": "skipped",
            "reason": "Too few bars for one fold.",
        }
        assert second["kind"] == "rerun" and second["current"] is False
        assert [r["id"] for r in hub(other, "walk-forward", mode="nested")["runs"]] == [nested]
        assert hub(other, "walk-forward", mode="single")["total"] == 2
        counts = hub(other)["counts"]
        assert (counts["walk_forward"], counts["nested"], counts["runs"]) == (2, 1, 3)


# ---------------------------------------------------------------- runs


def test_runs_lists_every_kind_and_filters_by_status(lab):
    body = hub(lab.client, "runs")
    assert body["total"] == 2
    assert [r["id"] for r in body["runs"]] == [lab.study["id"], lab.run["id"]]
    completed_only = hub(lab.client, "runs", status="completed")
    assert completed_only["total"] == 2
    assert hub(lab.client, "runs", status="failed") == {
        "runs": [],
        "total": 0,
        "offset": 0,
        "limit": 20,
    }


def test_runs_offered_for_comparison_can_be_compared_across_experiments(lab):
    """The Comparisons tab picks completed runs of any kind from any experiment."""
    picked = [r["id"] for r in hub(lab.client, "runs", status="completed")["runs"]]
    body = ok(lab.client.get(f"{API}/compare", params={"runs": ",".join(picked)}))
    assert [item["run_id"] for item in body["items"]] == picked
    assert [item["kind"] for item in body["items"]] == ["study", "run"]
    assert {item["experiment"]["id"] for item in body["items"]} == {
        lab.study_experiment["id"],
        lab.run_experiment["id"],
    }


# ---------------------------------------------------------------- pagination


@pytest.mark.parametrize("path", LISTS)
def test_every_list_pages_newest_first(lab, path):
    with TestClient(app) as other:
        experiment = create(other, run=False, title="Pages")
        owner = owner_of_cookie(other, experiment["id"])
        source = lab.study["id"] if path == "studies" else lab.run["id"]
        ids = [insert_copy(source, owner, experiment["id"], minutes) for minutes in (1, 2, 3)]
        newest_first = ids[::-1]
        key = "studies" if path == "studies" else "runs"
        pages = [hub(other, path, limit=1, offset=offset) for offset in range(3)]
        assert [page[key][0]["id"] for page in pages] == newest_first
        assert all(page["total"] == 3 and page["limit"] == 1 for page in pages)
        assert [page["offset"] for page in pages] == [0, 1, 2]
        two = hub(other, path, limit=2, offset=1)
        assert [r["id"] for r in two[key]] == newest_first[1:]
        beyond = hub(other, path, offset=10)
        assert beyond[key] == [] and beyond["total"] == 3


@pytest.mark.parametrize("path", LISTS)
@pytest.mark.parametrize(
    "params", [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"limit": "many"}]
)
def test_a_bad_page_is_refused(client, path, params):
    assert client.get(f"{HUB}/{path}", params=params).status_code == 422


def test_unknown_filters_are_refused(client):
    assert client.get(f"{HUB}/walk-forward", params={"mode": "both"}).status_code == 422
    assert client.get(f"{HUB}/runs", params={"status": "done"}).status_code == 422


# ---------------------------------------------------------------- ownership


def test_another_owner_sees_zero_counts_and_empty_pages(lab):
    with TestClient(app) as stranger:
        body = hub(stranger)
        assert body["recent"] == []
        assert set(body["counts"].values()) == {0}
        for path in LISTS:
            page = hub(stranger, path)
            key = "studies" if path == "studies" else "runs"
            assert page[key] == [] and page["total"] == 0
    # The owner still sees their own.
    assert hub(lab.client, "studies")["total"] == 1
    assert owner_of(lab.run["id"]) == owner_of(lab.study["id"])


def test_a_row_whose_experiment_belongs_to_someone_else_is_not_listed(lab):
    """A run row naming the owner but another owner's experiment is never shown."""
    with TestClient(app) as other:
        mine = create(other, run=False, title="Mine")
        owner = owner_of_cookie(other, mine["id"])
        forged = insert_copy(lab.run["id"], owner, lab.run_experiment["id"], 1)
        try:
            for path in LISTS:
                page = hub(other, path)
                key = "studies" if path == "studies" else "runs"
                assert page[key] == [] and page["total"] == 0
            body = hub(other)
            assert body["recent"] == [] and body["counts"]["runs"] == 0
        finally:
            delete_run(forged)
