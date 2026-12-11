"""Labs M18A: comparison measures, objectives, approval thresholds, the feature schema
and run artifacts (PRD §6.2 C, D and E).

- Drawdown duration and recovery use the risk lab's definition; directional prediction
  scores, AUC and calibration, and costs paid are pinned against hand-computed values.
- A run measures them while it has its signals (`results["evaluation"]`), only when its
  specification froze the measures, so a rerun of a run stored before them still
  reproduces it identically.
- Studies search the prediction-error and transaction-cost objectives with TPE, the
  Gaussian process and NSGA-II.
- A linked market-simulator execution gives realized slippage and a fill ratio.
- The approval gate checks drawdown, the deflated Sharpe ratio and PBO, and records the
  thresholds it applied; the feature schema names the SMA window it was trained with.
"""

from __future__ import annotations

import copy
import json

import numpy as np
import pytest
from quanta.db.models import ModelVersion, ResearchRun
from quanta.db.session import engine
from quanta.domain.analytics import DatasetParams, backtest, generate, strategy_data
from quanta.domain.research import evaluation, provenance
from quanta.domain.research.hpo import study
from quanta.domain.research.metrics import evaluate
from quanta.domain.research.spec import CostSpec
from quanta.domain.research.validation import segment, split_point
from quanta.domain.risk import performance
from quanta.domain.risk.performance import RECOVERY_TOLERANCE
from quanta.services import comparison, executions, experiments, model_registry
from sqlalchemy import text
from sqlmodel import Session
from test_market_sim import MARKETS, api_config
from test_model_registry import MODELS, model, move, register
from test_optimization import experiment, queue_study, run_study
from test_research_registry import API, create, edit_run, finish, rerun, small_spec, start

COSTS = CostSpec()


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture(scope="module")
def bars():
    return generate(DatasetParams())  # three years of seed-42 GBM: 756 bars


def bar(day: int, open_: float, close: float) -> dict:
    return {
        "time": f"2024-01-{day:02d}",
        "open": open_,
        "high": max(open_, close),
        "low": min(open_, close),
        "close": close,
        "volume": 1000,
    }


# ---------------------------------------------------------------- drawdown


def test_drawdown_duration_and_recovery_match_hand_computed_values():
    # Wealth 1, 1.05, 0.945, 0.8505, 0.93555, 1.029105, 1.08056025, 1.1021714...
    # Peak 1.05 at bar 1, trough 0.8505 at bar 3 (19 % below), first back above 1.05 at
    # bar 6: duration 6 - 1 = 5 bars, recovery 6 - 3 = 3 bars.
    found = evaluation.drawdown([0.05, -0.1, -0.1, 0.1, 0.1, 0.05, 0.02])
    assert found["max_drawdown"] == pytest.approx(0.19)
    assert (found["duration"], found["recovery"], found["recovered"]) == (5, 3, True)
    assert found["underwater"] is None


def test_an_unrecovered_drawdown_has_no_duration_and_counts_the_bars_underwater():
    # Peak 1.1 at bar 1, trough 0.88 at bar 2; the last wealth, 1.0164, stays below.
    found = evaluation.drawdown([0.1, -0.2, 0.05, 0.1])
    assert found["max_drawdown"] == pytest.approx(0.2)
    assert (found["duration"], found["recovery"], found["recovered"]) == (None, None, False)
    assert found["underwater"] == 3  # bars 2, 3 and 4 of the wealth curve


def test_a_return_to_the_peak_within_the_risk_labs_tolerance_counts_as_recovered():
    # 0.88 x 1.25 lands a rounding error from 1.1: RECOVERY_TOLERANCE says it is back.
    found = evaluation.drawdown([0.1, -0.2, 0.25, -0.01])
    assert RECOVERY_TOLERANCE == 1e-12
    assert (found["duration"], found["recovery"], found["recovered"]) == (2, 1, True)


def test_a_curve_that_never_falls_has_zero_duration():
    found = evaluation.drawdown([0.01, 0.02, 0.0])
    assert found == {
        "max_drawdown": 0.0,
        "duration": 0,
        "recovery": 0,
        "recovered": True,
        "underwater": None,
    }


# ---------------------------------------------------------------- prediction

CLOSES = [100, 101, 100, 102, 103, 101, 101, 104]
SIGNALS = [1, 1, 0, 1, 0, 1, 1, 0]
# Next-period "up" for t = 0..6: 101 > 100, 100 < 101, 102 > 100, 103 > 102, 101 < 103,
# 101 = 101 (a zero return is not up), 104 > 101.
UP = [1, 0, 1, 1, 0, 0, 1]
# The last signal has no next close in the window, so it is not a prediction.
LONG = [1, 1, 0, 1, 0, 1, 1]


def test_signals_predict_the_sign_of_the_next_close_to_close_return():
    y_true, y_pred = evaluation.directional(SIGNALS, CLOSES)
    assert y_true.tolist() == UP
    assert y_pred.tolist() == LONG


def test_accuracy_precision_recall_and_f1_match_a_hand_computed_confusion_matrix():
    # TP: t = 0, 3, 6. FP: t = 1, 5. FN: t = 2. TN: t = 4.
    found = evaluation.classification(UP, LONG)
    assert found["confusion"] == {
        "true_positive": 3,
        "false_positive": 2,
        "true_negative": 1,
        "false_negative": 1,
    }
    assert found["samples"] == 7 and found["up"] == 4 and found["long"] == 5
    assert found["accuracy"] == pytest.approx(4 / 7)
    assert found["error_rate"] == pytest.approx(3 / 7)
    assert found["precision"] == pytest.approx(3 / 5)
    assert found["recall"] == pytest.approx(3 / 4)
    assert found["f1"] == pytest.approx(2 * 0.6 * 0.75 / (0.6 + 0.75))  # 2/3
    assert evaluation.prediction_error(SIGNALS, CLOSES) == pytest.approx(3 / 7)


def test_auc_and_calibration_are_not_applicable_to_long_cash_signals():
    found = evaluation.classification(UP, LONG)
    assert found["auc"] is None and found["brier"] is None and found["reliability"] is None
    assert found["notes"]["auc"] == evaluation.NO_SCORE
    assert found["notes"]["brier"] == evaluation.NO_PROBABILITY
    assert "not a continuous score" in evaluation.NO_SCORE
    assert "not a probability" in evaluation.NO_PROBABILITY


def test_auc_ranks_a_continuous_score():
    # Positives score 0.9, 0.35, 0.8, 0.7; negatives 0.4, 0.1, 0.6. Of the 12 pairs the
    # positive outranks the negative in 3 + 1 + 3 + 3 = 10.
    score = [0.9, 0.4, 0.35, 0.8, 0.1, 0.6, 0.7]
    found = evaluation.classification(UP, LONG, score=score)
    assert found["auc"] == pytest.approx(10 / 12)
    assert found["brier"] is None and found["notes"]["brier"] == evaluation.NO_PROBABILITY


def test_a_probability_gets_a_brier_score_and_a_reliability_table():
    probability = [0.9, 0.3, 0.5, 0.7, 0.1, 0.5, 0.9]
    found = evaluation.classification(UP, LONG, probability=probability)
    # (0.1² + 0.3² + 0.5² + 0.3² + 0.1² + 0.5² + 0.1²) / 7 = 0.71 / 7
    assert found["brier"] == pytest.approx(0.71 / 7)
    # Positives 0.9, 0.5, 0.7, 0.9 against negatives 0.3, 0.1, 0.5: 3 + 2.5 + 3 + 3 of 12.
    assert found["auc"] == pytest.approx(11.5 / 12)
    table = [
        (row["count"], row["mean_probability"], row["observed_frequency"])
        for row in found["reliability"]
    ]
    assert table == [
        (1, pytest.approx(0.1), 0.0),
        (1, pytest.approx(0.3), 0.0),
        (2, pytest.approx(0.5), 0.5),
        (1, pytest.approx(0.7), 1.0),
        (2, pytest.approx(0.9), 1.0),
    ]
    assert [(row["low"], row["high"]) for row in found["reliability"]] == [
        (0.0, 0.2),
        (0.2, 0.4),
        (0.4, 0.6),
        (0.6, 0.8),
        (0.8, 1.0),
    ]
    with pytest.raises(ValueError):
        evaluation.classification(UP, LONG, probability=[1.2] * 7)


def test_undefined_scores_are_none_with_their_reason():
    never_long = evaluation.classification([1, 0, 1], [0, 0, 0])
    assert never_long["precision"] is None and "never long" in never_long["notes"]["precision"]
    assert never_long["recall"] == 0.0 and never_long["f1"] == 0.0
    never_up = evaluation.classification([0, 0, 0], [1, 0, 1], score=[0.5, 0.2, 0.9])
    assert never_up["recall"] is None and never_up["auc"] is None
    assert "one class" in never_up["notes"]["auc"]
    empty = evaluation.classification([], [])
    assert empty["samples"] == 0 and empty["accuracy"] is None
    assert empty["notes"]["accuracy"] == evaluation.NO_PAIRS


# ---------------------------------------------------------------- costs


def test_costs_paid_match_hand_computed_commission_and_slippage():
    # Long from bar 1's open to bar 3's open. Commission 10 bps, slippage 20 bps.
    window = [bar(1, 100, 100), bar(2, 100, 110), bar(3, 110, 121), bar(4, 121, 121)]
    costs = CostSpec(capital=10_000, commission_bps=10, slippage_bps=20)
    result = backtest(window, [1, 1, 0, 0], costs.capital, 10, 20)
    found = evaluation.costs(result, window, costs.capital)

    buy = 100 * 1.002
    shares = 10_000 / (buy * 1.001)
    sell = 121 * 0.998
    commission = shares * buy * 0.001 + shares * sell * 0.001
    slippage = shares * (buy - 100) + shares * (121 - sell)
    traded = shares * buy + shares * sell
    equity = [10_000, 10_000, shares * 110, shares * 121, shares * sell * 0.999]
    assert found["commission"] == pytest.approx(commission)
    assert found["slippage"] == pytest.approx(slippage)
    assert found["paid"] == pytest.approx(commission + slippage)
    assert found["traded"] == pytest.approx(traded)
    assert found["bps_of_notional"] == pytest.approx((commission + slippage) / traded * 1e4)
    years = 4 / 252
    assert found["bps_per_year"] == pytest.approx(
        (commission + slippage) / (sum(equity) / len(equity)) / years * 1e4
    )


def test_costs_per_traded_notional_cannot_rank_trials_but_costs_per_year_can(bars):
    """Why the transaction-cost objective is bps of equity a year (docs/RESEARCH_PLATFORM.md).

    With fixed per-fill costs every fill pays commission + slippage / (1 ± slippage) of
    its notional, so costs per traded notional are the same for a strategy that trades
    every few days and one that trades a few times a year."""
    closes = [b["close"] for b in bars]
    fast = [closes[i] > closes[i - 1] if i else False for i in range(len(bars))]
    data = strategy_data(bars, 200)
    slow = [c > s for c, s in zip(data["close"], data["sma_50"])]
    found = []
    for signals in (fast, slow):
        result = evaluate(bars, signals, COSTS)["result"]
        found.append(evaluation.costs(result, bars, COSTS.capital))
    per_fill = COSTS.commission_bps + COSTS.slippage_bps
    for costs in found:
        assert costs["bps_of_notional"] == pytest.approx(per_fill, abs=0.01)
    assert found[0]["bps_per_year"] > 5 * found[1]["bps_per_year"]


# ---------------------------------------------------------------- objectives


def test_the_new_objectives_measure_a_window_as_the_comparison_does(bars):
    data = strategy_data(bars, 50)
    signals = [c > s for c, s in zip(data["close"], data["sma_50"])]
    closes = [b["close"] for b in bars]
    error = study.Objective("prediction_error", COSTS, 1)
    costs = study.Objective("transaction_costs", COSTS, 1)
    assert (error.direction, costs.direction) == ("minimize", "minimize")
    value, _ = error.measure(bars, signals, 100, 400)
    assert value == pytest.approx(evaluation.prediction_error(signals[100:400], closes[100:400]))
    measured = evaluation.window(bars, signals, 100, 400, COSTS)
    assert value == pytest.approx(measured["prediction"]["error_rate"])
    value, _ = costs.measure(bars, signals, 100, 400)
    found = segment(bars, signals, 100, 400, COSTS)
    assert value == pytest.approx(
        evaluation.costs(found["result"], bars[100:400], COSTS.capital)["bps_per_year"]
    )
    assert value == measured["costs"]["bps_per_year"]


@pytest.mark.parametrize(
    "settings",
    [
        {"algorithm": "tpe", "objective": "prediction_error"},
        {"algorithm": "tpe", "objective": "transaction_costs"},
        {"algorithm": "gp", "objective": "prediction_error", "startup_trials": 3},
        {"algorithm": "gp", "objective": "transaction_costs", "acquisition": "ucb"},
        {"algorithm": "nsga2", "objectives": ["prediction_error", "transaction_costs"]},
        {"algorithm": "nsga2", "objectives": ["sharpe", "transaction_costs", "prediction_error"]},
    ],
)
def test_tpe_gp_and_nsga2_studies_search_the_new_objectives(bars, settings):
    spec = experiment()
    results, _ = run_study(bars, spec, seed=4, max_trials=8, **settings)
    assert results["trials"]["complete"] == 8
    first = settings.get("objective") or settings["objectives"][0]
    assert results["objective"]["metric"] == first
    assert results["objective"]["direction"] == study.OBJECTIVES[first][0]
    if "objectives" in settings:
        front = results["pareto_front"]["members"]
        assert front and all(len(m["values"]) == len(settings["objectives"]) for m in front)
        return
    best = results["best"]
    assert best is not None and best["value"] is not None
    values = [r for r in results["best_so_far"] if r["value"] is not None]
    assert best["value"] == min(r["value"] for r in values)


def test_the_new_objectives_are_validated_by_the_study_request():
    for objective in ("prediction_error", "transaction_costs"):
        assert study.StudySpec(algorithm="tpe", objective=objective).objective == objective
        assert study.OBJECTIVES[objective][0] == "minimize"
    with pytest.raises(ValueError):
        study.StudySpec(algorithm="tpe", objective="prediction_mse")
    with pytest.raises(ValueError):
        study.StudySpec(algorithm="gp", objectives=["prediction_error", "transaction_costs"])


# ---------------------------------------------------------------- runs (API)

SMA_RULE = (
    "def strategy(data, params):\n"
    "    # Hold while the close is above its trailing average.\n"
    '    return data["close"] > data["sma_50"]\n'
)


def quick_spec(seed=42, window=50, code=None) -> dict:
    """small_spec without the slow stress tests: no random timing, no extra paths."""
    spec = small_spec()
    spec["validation"].update(permutations=0, seed_paths=0)
    spec["dataset"]["params"].update(seed=seed, window=window)
    if code is not None:
        spec["strategy"]["code"] = code
    return spec


def ran(client, spec, title="Trend beats cash") -> tuple[dict, dict]:
    detail = create(client, spec=spec, title=title)
    return detail, finish(client, detail["active_run"]["id"])


def jsonable(document):
    return json.loads(json.dumps(document))


def sma_signals(spec) -> tuple[list[dict], list[bool]]:
    params = spec["dataset"]["params"]
    bars = generate(DatasetParams(**params))
    data = strategy_data(bars, params["window"])
    return bars, [c > s for c, s in zip(data["close"], data["sma_50"])]


def compare(client, *run_ids) -> dict:
    response = client.get(f"{API}/compare", params={"runs": ",".join(run_ids)})
    assert response.status_code == 200, response.text
    return response.json()


def metric(table, category, metric_id) -> dict:
    found = next(c for c in table["categories"] if c["id"] == category)
    return next(m for m in found["metrics"] if m["id"] == metric_id)


def test_a_run_measures_each_comparison_scope_on_its_own_window(client):
    spec = quick_spec(window=30, code=SMA_RULE)
    _, run = ran(client, spec)
    assert run["spec"]["evaluation"] == evaluation.VERSION
    found = run["results"]["evaluation"]
    assert found["version"] == evaluation.VERSION
    bars, signals = sma_signals(spec)
    costs = CostSpec(**spec["costs"])
    n = len(bars)
    cut = split_point(n, spec["validation"]["split"])
    # The full scope is the base configuration on the whole history.
    assert found["full"] == jsonable(evaluation.window(bars, signals, 0, n, costs))
    returns = evaluate(bars, signals, costs)["returns"]
    expected = performance.drawdown(returns)
    assert found["full"]["drawdown"]["duration"] == expected["duration_periods"]
    assert found["full"]["drawdown"]["recovery"] == expected["recovery_periods"]
    # Every grid configuration gives these signals, so both arms measure the same.
    for arm in ("selected", "base"):
        inside, outside = found[arm]["in_sample"], found[arm]["out_of_sample"]
        assert inside == jsonable(evaluation.window(bars, signals, 0, cut, costs))
        assert outside == jsonable(evaluation.window(bars, signals, cut, n, costs))
        # Pairs never cross the cut: cut - 1 in sample, n - cut - 1 out of sample.
        assert inside["prediction"]["samples"] == cut - 1
        assert outside["prediction"]["samples"] == n - cut - 1
    closes = np.array([b["close"] for b in bars])
    up = closes[1:cut] > closes[: cut - 1]
    hits = np.array(signals[: cut - 1]) == up
    assert found["selected"]["in_sample"]["prediction"]["accuracy"] == pytest.approx(hits.mean())
    walk = found["selected"]["walk_forward"]
    tested = run["results"]["validation"]["walk_forward"]
    assert walk["bars"] == tested["out_of_sample"]["bars"]
    assert walk["drawdown"]["max_drawdown"] == pytest.approx(
        -tested["aggregate"]["out_of_sample"]["max_drawdown"]
    )


def test_the_comparison_shows_drawdown_duration_costs_and_ml_with_their_reasons(client):
    first_spec = quick_spec(seed=42, code=SMA_RULE)
    _, first = ran(client, first_spec, title="Close above its average")
    _, second = ran(client, quick_spec(seed=7), title="Crossover on another path")
    table = compare(client, first["id"], second["id"])
    items = table["items"]
    # Different dataset versions and strategy versions, side by side.
    assert items[0]["dataset"]["version_id"] != items[1]["dataset"]["version_id"]
    assert items[0]["strategy"]["sha256"] != items[1]["strategy"]["sha256"]
    ids = {c["id"] for c in table["categories"]}
    assert ids == {
        "return",
        "risk",
        "drawdown",
        "trading",
        "costs",
        "ml",
        "execution",
        "robustness",
    }
    for column, run in enumerate((first, second)):
        found = run["results"]["evaluation"]
        sources = {
            "full": found["full"],
            "in_sample": found["selected"]["in_sample"],
            "out_of_sample": found["selected"]["out_of_sample"],
            "walk_forward": found["selected"]["walk_forward"],
        }
        duration = metric(table, "drawdown", "max_drawdown_duration")["values"][column]
        recovery = metric(table, "drawdown", "time_to_recovery")["values"][column]
        accuracy = metric(table, "ml", "accuracy")["values"][column]
        yearly = metric(table, "costs", "costs_bps_per_year")["values"][column]
        for scope, source in sources.items():
            assert duration[scope] == source["drawdown"]["duration"]
            assert recovery[scope] == source["drawdown"]["recovery"]
            assert accuracy[scope] == source["prediction"]["accuracy"]
            assert yearly[scope] == source["costs"]["bps_per_year"]
        auc = metric(table, "ml", "auc")
        assert auc["values"][column] == dict.fromkeys(sources)
        assert auc["notes"][column] == dict.fromkeys(sources, evaluation.NO_SCORE)
        brier = metric(table, "ml", "brier")["notes"][column]
        assert brier == dict.fromkeys(sources, evaluation.NO_PROBABILITY)
        # An unrecovered drawdown says so instead of showing nothing.
        notes = metric(table, "drawdown", "max_drawdown_duration")["notes"][column]
        for scope, source in sources.items():
            if source["drawdown"]["recovered"]:
                assert scope not in notes
            else:
                assert notes[scope].startswith("Not recovered")
    # The scopes keep their in-sample and out-of-sample labels.
    assert [(s["id"], s["sample"]) for s in table["scopes"]] == [
        ("full", "full"),
        ("in_sample", "in"),
        ("out_of_sample", "out"),
        ("walk_forward", "out"),
    ]
    assert {u["category"] for u in table["unavailable"]} == {"ml", "execution"}


def test_a_rerun_of_a_run_stored_before_the_measures_still_reproduces_it(client):
    detail, run = ran(client, quick_spec())
    # Make it a run stored before labs M18A: no frozen measures and no evaluation block.
    with Session(engine) as db:
        row = db.get(ResearchRun, run["id"])
        spec, results, prov = (copy.deepcopy(row.spec), copy.deepcopy(row.results), row.provenance)
    del spec["evaluation"], results["evaluation"]
    edit_run(
        run["id"],
        spec=spec,
        results=results,
        provenance={**prov, "result_sha256": provenance.digest(results)},
    )
    old = finish(client, rerun(client, run["id"])["id"])
    assert old["reproduction"]["verdict"] == "identical"
    assert "evaluation" not in old["spec"] and "evaluation" not in old["results"]
    # A new run measures; its rerun measures again and reproduces it identically.
    new = finish(client, start(client, detail["id"])["id"])
    again = finish(client, rerun(client, new["id"])["id"])
    assert again["reproduction"]["verdict"] == "identical"
    assert again["results"]["evaluation"] == new["results"]["evaluation"]
    # The comparison says why the stored run has no measures.
    table = compare(client, run["id"], new["id"])
    accuracy = metric(table, "ml", "accuracy")
    assert accuracy["values"][0] == dict.fromkeys(
        ["full", "in_sample", "out_of_sample", "walk_forward"]
    )
    assert set(accuracy["notes"][0].values()) == {comparison.NOT_RECORDED_RUN}
    assert accuracy["values"][1]["in_sample"] is not None and accuracy["notes"][1] == {}
    # Its own metrics are still shown.
    assert metric(table, "risk", "sharpe")["values"][0]["full"] is not None


def test_a_study_measures_its_best_trial_on_both_windows(client):
    detail = create(client, spec=quick_spec(), run=False)
    done = finish(
        client,
        queue_study(
            client,
            detail["id"],
            algorithm="tpe",
            objective="prediction_error",
            seed=2,
            max_trials=4,
        )["id"],
    )
    best = done["results"]["best"]
    assert best["evaluation"]["in_sample"]["prediction"]["error_rate"] == pytest.approx(
        best["value"]
    )
    assert (
        best["evaluation"]["out_of_sample"]["bars"] == done["results"]["selection"]["test"]["bars"]
    )
    _, run = ran(client, quick_spec(seed=7), title="Another")
    table = compare(client, done["id"], run["id"])
    error = metric(table, "ml", "accuracy")["values"][0]
    assert error["full"] is None and error["walk_forward"] is None
    assert error["in_sample"] == pytest.approx(1 - best["value"])
    assert error["out_of_sample"] == best["evaluation"]["out_of_sample"]["prediction"]["accuracy"]


# ---------------------------------------------------------------- simulated execution


def simulate(client, **changes) -> dict:
    created = client.post(MARKETS, json=api_config(**changes))
    assert created.status_code == 201, created.text
    return created.json()


def link(client, run_id, simulation_id, status=201) -> dict:
    response = client.post(f"{API}/runs/{run_id}/executions", json={"simulation_id": simulation_id})
    assert response.status_code == status, response.text
    return response.json()


def test_a_linked_simulation_gives_realized_slippage_and_fill_ratio(client):
    _, linked_run = ran(client, quick_spec(), title="Executed")
    _, plain = ran(client, quick_spec(seed=7), title="Not executed")
    made = simulate(client, seed=11)
    report = client.get(f"{MARKETS}/{made['id']}/analytics").json()["execution"]
    assert report, "the API config has a TWAP parent order"
    found = link(client, linked_run["id"], made["id"])
    quantity = sum(r["quantity"] for r in report)
    filled = sum(r["filled"] for r in report)
    priced = [r for r in report if r["filled"]]
    slippage = sum(r["slippage_bps"] * r["filled"] for r in priced) / sum(
        r["filled"] for r in priced
    )
    assert found["simulated"] is True and found["measured"] is True
    assert found["fill_ratio"] == pytest.approx(filled / quantity)
    assert found["slippage_bps"] == pytest.approx(slippage)
    # Linking it again returns the same link.
    assert link(client, linked_run["id"], made["id"])["id"] == found["id"]
    # It is part of the run's lineage.
    detail = client.get(f"{API}/runs/{linked_run['id']}").json()
    assert found["id"] in {a["id"] for a in detail["artifacts"]}
    assert {a["kind"] for a in detail["artifacts"]} == {"run_results", "simulated_execution"}

    table = compare(client, linked_run["id"], plain["id"])
    shown = metric(table, "execution", "realized_slippage_bps")
    assert shown["values"] == [{"run": pytest.approx(slippage)}, {"run": None}]
    assert shown["notes"] == [{}, {"run": executions.NOT_SIMULATED}]
    ratio = metric(table, "execution", "fill_ratio")
    assert ratio["values"] == [{"run": pytest.approx(filled / quantity)}, {"run": None}]
    assert "execution" not in {u["category"] for u in table["unavailable"]}


def test_a_simulation_without_parent_orders_is_linked_but_not_measured(client):
    _, run = ran(client, quick_spec())
    agents = [
        a
        for a in api_config()["agents"]
        if a["kind"] not in ("twap", "vwap", "pov", "implementation_shortfall")
    ]
    made = simulate(client, agents=agents)
    found = link(client, run["id"], made["id"])
    assert found["measured"] is False and found["fill_ratio"] is None
    table = compare(client, run["id"], ran(client, quick_spec(seed=7), title="Other")[1]["id"])
    assert metric(table, "execution", "fill_ratio")["notes"][0] == {"run": executions.NOT_MEASURED}


def test_an_execution_link_needs_a_completed_run_and_the_owners_simulation(client):
    _, run = ran(client, quick_spec())
    link(client, run["id"], "not-a-simulation", status=404)
    link(client, "not-a-run", simulate(client)["id"], status=404)
    edit_run(run["id"], status="failed")
    link(client, run["id"], simulate(client)["id"], status=409)


# ---------------------------------------------------------------- run artifacts


def test_the_run_detail_returns_its_output_artifact_references(client):
    _, run = ran(client, quick_spec())
    found = run["artifacts"]
    assert [a["kind"] for a in found] == ["run_results"]
    [results] = found
    assert results["sha256"] == run["provenance"]["result_sha256"]
    assert results["run_id"] == run["id"] and results["downloadable"] is True
    listed = client.get(f"{API}/artifacts", params={"run_id": run["id"]}).json()
    assert [a["id"] for a in listed["artifacts"]] == [results["id"]]


def test_the_workbench_names_each_runs_dataset_version(client):
    _, run = ran(client, quick_spec())
    page = client.get(f"{API}/workbench/runs", params={"status": "completed"}).json()
    row = next(r for r in page["runs"] if r["id"] == run["id"])
    dataset = run["provenance"]["dataset"]
    assert row["dataset"]["version"] == dataset["version"]
    assert row["dataset"]["key"] == dataset["key"]


# ---------------------------------------------------------------- approval thresholds


REPORT = {
    "out_of_sample": {
        "bars": 200,
        "label": "Train/test split: the held-out test window",
        "metrics": {"max_drawdown": -0.18},
    },
    "look_ahead": {"passed": True},
    "deflated_sharpe": {"dsr": 0.97},
    "pbo": 0.1,
}


def version_with(**changes) -> ModelVersion:
    report = copy.deepcopy(REPORT)
    for key, value in changes.items():
        report[key] = value
    return ModelVersion(evaluation=report)


GATE = {"min_oos_bars": 126, "max_drawdown": 0.25, "min_dsr": 0.95, "max_pbo": 0.2}


def test_the_default_gate_is_conservative_and_documented(monkeypatch):
    for variable, _ in model_registry.THRESHOLDS.values():
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.delenv("QUANTA_MODEL_MIN_OOS_BARS", raising=False)
    assert model_registry.gate() == GATE
    monkeypatch.setenv("QUANTA_MODEL_MAX_DRAWDOWN", "0.4")
    monkeypatch.setenv("QUANTA_MODEL_MIN_DSR", "nonsense")
    assert model_registry.gate()["max_drawdown"] == 0.4
    assert model_registry.gate()["min_dsr"] == 0.95


def test_the_gate_passes_a_version_within_every_threshold():
    found = model_registry.checks(version_with(), GATE)
    assert [(c["id"], c["status"]) for c in found] == [
        ("out_of_sample_bars", "pass"),
        ("look_ahead", "pass"),
        ("max_drawdown", "pass"),
        ("deflated_sharpe", "pass"),
        ("pbo", "pass"),
    ]
    assert model_registry.approval(version_with(), GATE) == []


@pytest.mark.parametrize(
    "changes, check, words",
    [
        (
            {"out_of_sample": {"bars": 200, "label": "x", "metrics": {"max_drawdown": -0.31}}},
            "max_drawdown",
            "The out-of-sample maximum drawdown is 31.0%; approval allows at most 25.0%.",
        ),
        (
            {"deflated_sharpe": {"dsr": 0.6}},
            "deflated_sharpe",
            "The deflated Sharpe ratio is 60.0%; approval needs at least 95.0%",
        ),
        ({"deflated_sharpe": None}, "deflated_sharpe", "the validation report has none"),
        (
            {"pbo": 0.35},
            "pbo",
            "The probability of backtest overfitting is 35.0%; approval allows at most 20.0%.",
        ),
        ({"pbo": None}, "pbo", "the validation report has none"),
    ],
)
def test_each_threshold_refuses_with_its_own_reason(changes, check, words):
    found = {c["id"]: c for c in model_registry.checks(version_with(**changes), GATE)}
    assert found[check]["status"] == "fail" and words in found[check]["reason"]
    assert [c["id"] for c in found.values() if c["status"] == "fail"] == [check]
    assert model_registry.approval(version_with(**changes), GATE) == [found[check]["reason"]]


def test_a_threshold_at_its_loosest_value_is_off():
    loose = {**GATE, "max_drawdown": 1.0, "min_dsr": 0.0, "max_pbo": 1.0}
    version = version_with(deflated_sharpe=None, pbo=None)
    found = {c["id"]: c["status"] for c in model_registry.checks(version, loose)}
    assert found == {
        "out_of_sample_bars": "pass",
        "look_ahead": "pass",
        "max_drawdown": "off",
        "deflated_sharpe": "off",
        "pbo": "off",
    }


def test_approval_records_its_thresholds_and_an_earlier_approval_stands(client, monkeypatch):
    _, run = ran(client, quick_spec())
    created = register(client, run["id"], name="Gated trend")
    model_id = created["id"]
    move(client, model_id, 1, "validation")
    version = model(client, model_id)["versions"][0]
    report = version["evaluation"]
    dsr = (report["deflated_sharpe"] or {}).get("dsr")
    depth = abs(report["out_of_sample"]["metrics"]["max_drawdown"])
    # A gate just tighter than the version on drawdown refuses it, with that reason.
    monkeypatch.setenv("QUANTA_MODEL_MAX_DRAWDOWN", str(depth / 2))
    monkeypatch.setenv("QUANTA_MODEL_MIN_DSR", "0")
    monkeypatch.setenv("QUANTA_MODEL_MAX_PBO", "1")
    refused = client.post(f"{MODELS}/{model_id}/versions/1/transitions", json={"to": "approved"})
    assert refused.status_code == 409
    assert "The out-of-sample maximum drawdown is" in refused.json()["detail"]
    shown = model(client, model_id)["versions"][0]["approval"]
    assert shown["ready"] is False and len(shown["reasons"]) == 1
    assert shown["checks"][2]["status"] == "fail"
    # Loose enough, it approves and records the thresholds it applied.
    monkeypatch.setenv("QUANTA_MODEL_MAX_DRAWDOWN", str(min(1.0, depth + 0.05)))
    detail = move(client, model_id, 1, "approved")
    approved = detail["versions"][0]
    assert approved["stage"] == "approved"
    [record] = approved["approval"]["records"]
    assert record["gate"]["max_drawdown"] == pytest.approx(min(1.0, depth + 0.05))
    assert record["gate"]["min_dsr"] == 0.0 and record["gate"]["max_pbo"] == 1.0
    assert record["event"] == detail["history"][0]["number"]
    measured = {c["id"]: c["value"] for c in record["checks"]}
    assert measured["max_drawdown"] == pytest.approx(depth)
    assert measured["deflated_sharpe"] == dsr
    listed = client.get(f"{API}/artifacts", params={"kind": "model_approval"}).json()
    assert record["id"] in {a["id"] for a in listed["artifacts"]}
    # A stricter gate later does not unapprove it, and promotion past Approved is not gated.
    monkeypatch.setenv("QUANTA_MODEL_MAX_DRAWDOWN", "0.0001")
    after = model(client, model_id)["versions"][0]
    assert after["stage"] == "approved" and after["approval"]["ready"] is False
    assert move(client, model_id, 1, "staging")["versions"][0]["stage"] == "staging"
    assert model(client, model_id)["gate"]["max_drawdown"] == 0.0001


# ---------------------------------------------------------------- feature schema


def test_a_version_names_the_sma_window_it_was_trained_with(client):
    _, run = ran(client, quick_spec(window=20, code=SMA_RULE))
    created = register(client, run["id"], name="Window twenty")
    found = model(client, created["id"])["versions"][0]["signature"]["input"]
    assert found["derived"] == ["sma_20", "sma_200", "returns"]
    sma = found["features"][0]
    assert (sma["name"], sma["column"], sma["window"]) == ("sma_20", "sma_50", 20)
    assert "features_inferred" not in found


def test_a_version_registered_before_the_schema_named_the_window_still_reads(client):
    _, run = ran(client, quick_spec(window=20))
    created = register(client, run["id"], name="Stored before")
    version_id = model(client, created["id"])["versions"][0]["id"]
    old = {
        "type": "bars",
        "frequency": "daily",
        "columns": ["open", "high", "low", "close", "volume"],
        "derived": ["sma_50", "sma_200", "returns"],
    }
    with engine.begin() as connection:  # the row is immutable through the ORM
        row = connection.execute(
            text("SELECT signature FROM modelversion WHERE id = :id"), {"id": version_id}
        ).one()
        signature = json.loads(row[0]) if isinstance(row[0], str) else row[0]
        signature["input"] = old
        connection.execute(
            text("UPDATE modelversion SET signature = :s WHERE id = :id"),
            {"s": json.dumps(signature), "id": version_id},
        )
    found = model(client, created["id"])["versions"][0]["signature"]["input"]
    assert found["derived"] == ["sma_50", "sma_200", "returns"]  # as stored
    assert found["features_inferred"] is True
    assert found["features"][0]["name"] == "sma_20"
    assert "SMA(20)" in found["features_note"]
    response = client.get(f"{MODELS}/{created['id']}/versions/1")
    assert response.status_code == 200
    assert response.json()["signature"]["input"]["features"][0]["column"] == "sma_50"


def test_the_signature_view_infers_the_default_window_for_old_rows():
    signature = {"input": {"derived": ["sma_50", "sma_200", "returns"]}, "output": {}}
    found = model_registry.signature_view(signature, {"dataset": {"params": {}}})
    assert found["input"]["features"][0]["name"] == "sma_50"
    assert signature["input"] == {"derived": ["sma_50", "sma_200", "returns"]}
    current = model_registry.signature_view(
        {"input": model_registry.signature_input(80)}, {"dataset": {"params": {"window": 50}}}
    )
    assert current["input"]["features"][0]["name"] == "sma_80"
