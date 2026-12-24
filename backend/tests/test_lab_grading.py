"""Automatic grading of challenge exercises (PRD §16 challenge mode; services/lab_grading.py).

The tests build real results through the API, link them to a challenge and assert what
each criterion found: a pass, a fail with the value that failed, a missing link, or a
criterion left to the learner. Results of another owner cannot be linked.
"""

from __future__ import annotations

import copy

import pytest
from fastapi.testclient import TestClient
from quanta.main import app
from quanta.services import experiments, lab_exercises, lab_grading
from test_research_registry import wait

LABS = "/api/v1/labs/exercises"
SIM = "/api/v1/simulator/markets"
RISK = "/api/v1/risk"
RESEARCH = "/api/v1/research"


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


def calm(seed: int = 3) -> dict:
    """A short session with makers and retail flow (the guided auctions exercise's)."""
    body = copy.deepcopy(lab_exercises.get("sim-auctions")["steps"][0]["body"])
    body["seed"] = seed
    return body


def simulate(client, body: dict) -> str:
    made = client.post(SIM, json=body)
    assert made.status_code == 201, made.text
    return made.json()["id"]


def evaluate(client, exercise_id: str, links: list[dict], status: int = 201) -> dict:
    response = client.post(f"{LABS}/{exercise_id}/evaluate", json={"links": links})
    assert response.status_code == status, response.text
    return response.json()


def by_id(evaluation: dict) -> dict:
    return {c["id"]: c for c in evaluation["criteria"]}


def research_run(client) -> dict:
    body = lab_exercises.get("res-reproduce")["steps"][0]["body"]
    created = client.post(f"{RESEARCH}/experiments", json=body)
    assert created.status_code == 201, created.text
    run = wait(client, created.json()["active_run"]["id"])
    assert run["status"] == "completed", run.get("error")
    return run


# ---------------------------------------------------------------- paths


def test_paths_select_keys_items_filters_and_dict_values():
    doc = {"a": {"b": [{"k": "x", "v": 1}, {"k": "y", "v": 2}]}, "m": {"p": 1, "q": None}}
    assert lab_grading.resolve(doc, "a.b[*].v") == [1, 2]
    assert lab_grading.resolve(doc, "a.b[k=y].v") == [2]
    assert lab_grading.resolve(doc, "a.b[1].k") == ["y"]
    assert lab_grading.resolve(doc, "m[*]") == [1, None]
    assert lab_grading.resolve(doc, "a.missing") == []
    rows = {"risk": [{"confidence": 0.95, "v": 1}, {"confidence": 0.99, "v": 2}]}
    assert lab_grading.resolve(rows, "risk[confidence=0.99].v") == [2]
    trimmed = lab_grading._without(doc, "a.b[k=x]")
    assert trimmed["a"]["b"] == [{"k": "y", "v": 2}] and len(doc["a"]["b"]) == 2


def test_a_check_must_name_a_submission_slot_and_only_challenges_have_checks():
    found = lab_exercises.get("sim-liquidity-stress")
    broken = copy.deepcopy(found)
    broken.pop("synthetic", None)
    broken["submission"] = []
    with pytest.raises(ValueError, match="no submission slot"):
        lab_exercises.Exercise.model_validate(broken)
    guided = copy.deepcopy(lab_exercises.get("sim-twap"))
    guided.pop("synthetic", None)
    guided["evaluation_criteria"][0]["check"] = found["evaluation_criteria"][0]["check"]
    with pytest.raises(ValueError, match="only a challenge"):
        lab_exercises.Exercise.model_validate(guided)


def test_every_challenge_grades_at_least_one_criterion():
    for exercise in lab_exercises.load().exercises:
        if exercise.mode == "challenge":
            assert any(c.check for c in exercise.evaluation_criteria), exercise.id
            assert exercise.submission, exercise.id


# ---------------------------------------------------------------- market simulator


def test_a_controlled_liquidity_stress_passes_and_a_moved_seed_fails(client):
    base = calm()
    stressed = copy.deepcopy(base)
    stressed["market"] = {"volatility_band_bps": 100}
    stressed["agents"].append(
        {
            "kind": "pov",
            "name": "stress",
            "side": "sell",
            "quantity": 20_000,
            "rate": 0.4,
            "interval_ms": 2_000,
            "start_s": 60,
            "end_s": 300,
        }
    )
    links = [
        {"source": "simulation", "id": simulate(client, base)},
        {"source": "simulation", "id": simulate(client, stressed)},
    ]
    graded = evaluate(client, "sim-liquidity-stress", links)
    found = by_id(graded)
    assert found["controlled"]["status"] == "pass", found["controlled"]
    assert found["no-stop"]["status"] == "pass", found["no-stop"]
    assert found["interruptions"]["status"] == "self"
    assert graded["status"] == "passed" and graded["counts"]["self"] == 1
    # The stressed run on another seed is no longer a controlled comparison.
    moved = copy.deepcopy(stressed)
    moved["seed"] = base["seed"] + 1
    links[1] = {"source": "simulation", "id": simulate(client, moved)}
    found = by_id(evaluate(client, "sim-liquidity-stress", links))
    assert found["controlled"]["status"] == "fail"
    assert "seed" in found["controlled"]["detail"]


def test_a_market_maker_challenge_checks_inventory_and_fresh_seeds(client):
    tuning = simulate(client, calm(seed=1))
    baseline = simulate(client, calm(seed=10))
    reported = [simulate(client, calm(seed=s)) for s in range(10, 15)]
    links = [
        {"source": "simulation", "id": tuning, "role": "tuning"},
        {"source": "simulation", "id": baseline, "role": "baseline"},
        *({"source": "simulation", "id": sid, "role": "reported"} for sid in reported),
    ]
    found = by_id(evaluate(client, "sim-inventory-market-maker", links))
    assert found["inventory-bound"]["status"] == "pass", found["inventory-bound"]
    assert found["fresh-seeds"]["status"] == "pass", found["fresh-seeds"]
    assert found["pnl-vs-baseline"]["status"] == "self"
    # Reporting on a tuning seed fails; four reported runs are not enough.
    links[0] = {"source": "simulation", "id": reported[0], "role": "tuning"}
    found = by_id(evaluate(client, "sim-inventory-market-maker", links))
    assert found["fresh-seeds"]["status"] == "fail"
    graded = evaluate(client, "sim-inventory-market-maker", links[:-1])
    assert by_id(graded)["inventory-bound"]["status"] == "missing"


# ---------------------------------------------------------------- research and data


def test_research_challenges_grade_runs_and_their_reproduction(client):
    run = research_run(client)
    # Overfitting: four configurations on drifting data fail both checks.
    found = by_id(evaluate(client, "res-overfitting", [{"source": "run", "id": run["id"]}]))
    assert found["grid-size"]["status"] == "fail" and "4" in found["grid-size"]["detail"]
    assert found["zero-drift"]["status"] == "fail"
    assert found["thresholds-first"]["status"] == found["trial-count"]["status"] == "self"
    # Reproduction: pinned and identical, but the run read generated data, not a snapshot.
    queued = client.post(f"{RESEARCH}/runs/{run['id']}/reproduce")
    assert queued.status_code == 202, queued.text
    copied = wait(client, queued.json()["id"])
    graded = evaluate(
        client,
        "data-reproduce-old-version",
        [
            {"source": "run", "id": run["id"], "role": "original"},
            {"source": "run", "id": copied["id"], "role": "reproduction"},
        ],
    )
    found = by_id(graded)
    assert found["pinned"]["status"] == "pass" and found["identical"]["status"] == "pass"
    assert found["snapshot"]["status"] == "fail" and graded["status"] == "failed"


def test_cost_levels_must_differ_only_in_costs(client):
    run = research_run(client)
    forks = []
    for commission in (15.0, 40.0):
        made = client.post(f"{RESEARCH}/experiments/{run['experiment_id']}/fork")
        assert made.status_code == 201, made.text
        child = made.json()["id"]
        spec = copy.deepcopy(run["spec"]["experiment"])
        spec["costs"]["commission_bps"] = commission
        patched = client.patch(f"{RESEARCH}/experiments/{child}", json={"spec": spec})
        assert patched.status_code == 200, patched.text
        queued = client.post(f"{RESEARCH}/experiments/{child}/runs")
        assert queued.status_code == 202, queued.text
        forks.append(wait(client, queued.json()["id"]))
    links = [{"source": "run", "id": r["id"]} for r in (run, *forks)]
    found = by_id(evaluate(client, "res-transaction-costs", links))
    assert found["fixed-inputs"]["status"] == "pass", found["fixed-inputs"]
    assert found["levels"]["status"] == "pass" and found["turnover"]["status"] == "pass"


# ---------------------------------------------------------------- risk lab


def test_a_multi_factor_scenario_report_is_graded(client):
    held = client.post(f"{RISK}/portfolios/fixture").json()
    templates = client.get(f"{RISK}/scenario-templates").json()["templates"]
    severe = next(t for t in templates if t["id"] == "severe_liquidity_shock")
    scenario = client.post(f"{RISK}/scenarios", json=severe["scenario"]).json()
    report = client.post(
        f"{RISK}/reports",
        json={
            "portfolio_id": held["id"],
            "scenario_id": scenario["id"],
            "config": {"confidence": [0.95, 0.99], "seed": 7},
        },
    )
    assert report.status_code == 201, report.text
    graded = evaluate(
        client, "risk-multi-factor-scenario", [{"source": "risk_report", "id": report.json()["id"]}]
    )
    found = by_id(graded)
    assert found["attribution"]["status"] == "pass", found["attribution"]
    assert found["four-shocks"]["status"] == "pass", found["four-shocks"]
    assert found["beyond-var"]["status"] in ("pass", "fail")
    assert "var_amount" in found["beyond-var"]["detail"] or "=" in found["beyond-var"]["detail"]
    assert found["units"]["status"] == "self"


# ---------------------------------------------------------------- ownership and records


def test_another_owners_result_cannot_be_linked_and_evaluations_are_kept(client):
    sid = simulate(client, calm())
    with TestClient(app) as other:
        response = other.post(
            f"{LABS}/sim-liquidity-stress/evaluate",
            json={"links": [{"source": "simulation", "id": sid}]},
        )
        assert response.status_code == 404, response.text
        assert other.get(f"{LABS}/sim-liquidity-stress/evaluations").json()["evaluations"] == []
    graded = evaluate(client, "sim-liquidity-stress", [{"source": "simulation", "id": sid}])
    assert graded["status"] == "incomplete"
    assert by_id(graded)["controlled"]["status"] == "missing"
    kept = client.get(f"{LABS}/sim-liquidity-stress/evaluations").json()["evaluations"]
    assert kept[0]["id"] == graded["id"] and kept[0]["links"] == graded["links"]
    # Only challenges are graded, and a result cannot be linked twice in one role.
    evaluate(client, "sim-twap", [{"source": "simulation", "id": sid}], status=422)
    evaluate(
        client,
        "sim-liquidity-stress",
        [{"source": "simulation", "id": sid}, {"source": "simulation", "id": sid}],
        status=422,
    )
    assert client.get(f"{LABS}/no-such-exercise/evaluations").status_code == 404
