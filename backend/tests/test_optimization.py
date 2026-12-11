"""Hyperparameter optimization (labs M7): search spaces, optimizers, studies, the trial
table, and experiment comparison.

Domain tests drive the optimizers with hand-built objectives (`HandBuilt`, a study
context whose step values come from a function of the parameters) or run real studies
with an in-process causal strategy (`crossover`). API tests run small studies through
the worker, the sandbox and the trial table.
"""

from __future__ import annotations

import math
import sys
import time

import numpy as np
import pandas as pd
import pytest
import test_research_jobs as job_tests
from alembic import command
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from pydantic import ValidationError
from quanta.db import migrations
from quanta.db.models import ResearchTrial
from quanta.db.session import engine, initialize
from quanta.domain.analytics import DatasetParams, generate
from quanta.domain.research import validation
from quanta.domain.research.hpo import optimizers, study
from quanta.domain.research.hpo import space as spaces
from quanta.domain.research.spec import (
    CostSpec,
    ExperimentSpec,
    GridParameter,
    NestedSpec,
    StrategySpec,
    ValidationSpec,
    expand_grid,
)
from quanta.main import app
from quanta.services import experiments
from sqlalchemy import create_engine, inspect
from sqlmodel import Session, select
from test_research_jobs import cancel, until
from test_research_registry import API, completed, create, finish, get, rerun, small_spec, wait

# The job tests' fixtures: a fast control loop and a sandbox that starts slowly.
fast_control = job_tests.fast_control
slow_sandbox = job_tests.slow_sandbox

COSTS = CostSpec()
PRD_EXAMPLE = {
    "lookback": {"type": "integer", "low": 5, "high": 120},
    "learning_rate": {"type": "float", "low": 0.00001, "high": 0.1, "log": True},
    "model": {"type": "categorical", "choices": ["xgboost", "lightgbm", "random_forest"]},
}


class Stop(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture(scope="module")
def bars():
    return generate(DatasetParams())  # three years of seed-42 GBM: 756 bars


def crossover(data, params):
    """Causal trend signals: bar t reads closes up to t only."""
    close = pd.Series(data["close"], dtype=float)
    fast = close.rolling(int(params["fast"]), min_periods=1).mean()
    slow = close.rolling(int(params["slow"]), min_periods=1).mean()
    return [bool(v) for v in fast > slow]


class Host:
    """The study's host, in process: runs a Python strategy, keeps recorded rows."""

    def __init__(self, strategy=crossover, stop_on_batch=None):
        self.strategy = strategy
        self.rows: list[dict] = []
        self.calls: list[tuple[int, dict]] = []
        self.batches = 0
        self.stop_on_batch = stop_on_batch

    def run_batch(self, calls):
        self.batches += 1
        if self.stop_on_batch is not None and self.batches >= self.stop_on_batch:
            return [{"stopped": "cancelled"} for _ in calls]
        out = []
        for data, params in calls:
            self.calls.append((len(data["close"]), dict(params)))
            try:
                out.append({"signals": self.strategy(data, params), "arity": 2})
            except Exception as error:
                out.append({"error": f"{type(error).__name__}: {error}"})
        return out

    def stop(self, reason):
        raise Stop(reason)

    def hooks(self) -> study.Hooks:
        return study.Hooks(
            run_batch=self.run_batch,
            record=self.rows.append,
            progress=lambda *_: None,
            stop=self.stop,
        )


class HandBuilt(study.Context):
    """A study context whose objective is a function of the parameters and the step."""

    def __init__(self, settings: study.StudySpec, value, metrics=None, steps=4, host=None):
        window = study.Selection(
            "holdout", 100, 150, 100, [[(0, 25 * j)] for j in range(1, steps + 1)], {}
        )
        self.host = host or Host(lambda data, params: [])
        super().__init__(
            settings,
            window,
            study.Objective(settings.objective, COSTS, 1),
            {"close": []},
            [],
            settings.result_constraints,
            self.host.hooks(),
            True,
        )
        self.value = value
        self.metrics = metrics or (lambda params: {})

    def step_value(self, trial, step):
        return self.value(trial.params, step)

    def selection_metrics(self, trial):
        return self.metrics(trial.params)


def search(settings: dict, value, metrics=None, steps=4, host=None) -> HandBuilt:
    spec = study.StudySpec(**settings)
    space = spec.search_space
    ctx = HandBuilt(spec, value, metrics, steps, host)
    constraints = spaces.constraints(spec.constraints, space)
    ctx.run(optimizers.make(spec.algorithm, space, constraints, spec.seed, spec))
    return ctx


def sequence(ctx) -> list:
    return [(t.number, t.params, t.status, t.value) for t in ctx.trials]


UNIT = {"x": {"type": "float", "low": 0, "high": 1}, "y": {"type": "float", "low": 0, "high": 1}}


def bowl(params, step):
    return -((params["x"] - 0.3) ** 2) - (params["y"] - 0.7) ** 2


def experiment(**validation_settings) -> ExperimentSpec:
    return ExperimentSpec(
        strategy=StrategySpec(
            code="def strategy(data, params):\n    return data['close']\n",
            parameters=[
                GridParameter(name="fast", values=[10, 20, 50]),
                GridParameter(name="slow", values=[100, 150, 200]),
            ],
        ),
        validation=ValidationSpec(**validation_settings),
    )


def run_study(bars, spec: ExperimentSpec, host=None, **settings) -> tuple[dict, Host]:
    host = host or Host()
    results = study.execute(spec, study.StudySpec(**settings), bars, host.hooks())
    return results, host


def perturbed(bars, start, end, seed):
    """Bars with a seeded random walk multiplied into the prices of [start, end)."""
    rng = np.random.default_rng(seed)
    shock = np.exp(np.cumsum(rng.normal(0, 0.03, end - start)))
    out = [dict(b) for b in bars]
    for i, factor in zip(range(start, end), shock):
        for key in ("open", "high", "low", "close"):
            out[i][key] = bars[i][key] * float(factor)
    return out


# ---------------------------------------------------------------- the search space


def test_the_prd_example_search_space_parses():
    settings = study.StudySpec(algorithm="tpe", search_space=PRD_EXAMPLE)
    assert spaces.normalized(settings.search_space) == {
        "lookback": {"type": "integer", "low": 5, "high": 120},
        "learning_rate": {"type": "float", "low": 0.00001, "high": 0.1, "log": True},
        "model": {"type": "categorical", "choices": ["xgboost", "lightgbm", "random_forest"]},
    }
    # "int" is accepted for "integer", and a conditional parameter names an earlier one.
    conditional = {
        "model": {"type": "categorical", "choices": ["tree", "linear"]},
        "depth": {
            "type": "int",
            "low": 2,
            "high": 8,
            "condition": {"parameter": "model", "equals": "tree"},
        },
    }
    parsed = study.StudySpec(search_space=conditional).search_space
    assert parsed["depth"].normalized() == {
        "type": "integer",
        "low": 2,
        "high": 8,
        "condition": {"parameter": "model", "equals": "tree"},
    }


INVALID_SPACES = {
    "low above high": ({"x": {"type": "float", "low": 2, "high": 1}}, "`low` must be below `high`"),
    "log needs a positive low": (
        {"x": {"type": "float", "low": 0, "high": 1, "log": True}},
        "log-scale float parameter needs `low` above 0",
    ),
    "log has no step": (
        {"x": {"type": "float", "low": 1, "high": 2, "log": True, "step": 0.1}},
        "cannot have a `step`",
    ),
    "integer bounds": ({"x": {"type": "integer", "low": 1.5, "high": 4}}, "whole-number bounds"),
    "categorical range": (
        {"x": {"type": "categorical", "choices": [1, 2], "low": 0}},
        "takes `choices`, not a range",
    ),
    "duplicate choices": ({"x": {"type": "categorical", "choices": [1, 1.0]}}, "distinct"),
    "unknown type": ({"x": {"type": "complex", "low": 0, "high": 1}}, "Input should be"),
    "unknown field": ({"x": {"type": "float", "low": 0, "high": 1, "scale": 2}}, "Extra inputs"),
    "bad name": ({"Fast": {"type": "integer", "low": 1, "high": 4}}, "must start with a lowercase"),
    "condition on a later parameter": (
        {
            "depth": {
                "type": "integer",
                "low": 1,
                "high": 4,
                "condition": {"parameter": "model", "equals": 1},
            },
            "model": {"type": "categorical", "choices": [1, 2]},
        },
        "must be declared before it",
    ),
    "condition on a float": (
        {
            "rate": {"type": "float", "low": 0, "high": 1},
            "depth": {
                "type": "integer",
                "low": 1,
                "high": 4,
                "condition": {"parameter": "rate", "equals": 1},
            },
        },
        "a float",
    ),
    "impossible condition": (
        {
            "model": {"type": "categorical", "choices": ["a", "b"]},
            "depth": {
                "type": "integer",
                "low": 1,
                "high": 4,
                "condition": {"parameter": "model", "equals": "c"},
            },
        },
        "which it can never take",
    ),
    "both condition tests": (
        {
            "model": {"type": "categorical", "choices": ["a", "b"]},
            "depth": {
                "type": "integer",
                "low": 1,
                "high": 4,
                "condition": {"parameter": "model", "equals": "a", "in": ["b"]},
            },
        },
        "exactly one of `equals` or `in`",
    ),
    "too many parameters": (
        {f"p{i}": {"type": "integer", "low": 0, "high": 1} for i in range(9)},
        "more than 8 parameters",
    ),
}


@pytest.mark.parametrize("space, message", INVALID_SPACES.values(), ids=INVALID_SPACES)
def test_an_invalid_search_space_is_refused_with_a_reason(space, message):
    with pytest.raises(ValidationError) as caught:
        study.StudySpec(search_space=space)
    assert message in str(caught.value)


INVALID_CONSTRAINTS = {
    "unknown name": ("fast < middle", "middle, which is not a parameter"),
    "not a comparison": ("fast + slow", "must compare parameters and numbers"),
    "a call": ("__import__('os').system('true') == 0", "must compare parameters and numbers"),
    "an attribute": ("fast.real < slow", "must compare parameters and numbers"),
    "syntax": ("fast <", "must compare parameters and numbers"),
    "a string parameter": ("model < 2", "whose choices are not all numbers"),
}


@pytest.mark.parametrize("text, message", INVALID_CONSTRAINTS.values(), ids=INVALID_CONSTRAINTS)
def test_an_invalid_constraint_is_refused_and_never_evaluated(text, message):
    space = {
        "fast": {"type": "integer", "low": 5, "high": 50},
        "slow": {"type": "integer", "low": 20, "high": 200},
        "model": {"type": "categorical", "choices": ["a", "b"]},
    }
    with pytest.raises(ValidationError) as caught:
        study.StudySpec(search_space=space, constraints=[text])
    assert message in str(caught.value)


def test_unknown_algorithms_are_refused_with_a_reason():
    with pytest.raises(ValidationError, match="must be one of grid, random"):
        study.StudySpec(algorithm="annealing")
    assert study.StudySpec(algorithm="gp").algorithm == "gp"  # labs M15A


def test_the_grid_space_expands_in_the_registry_order():
    parameters = [
        GridParameter(name="fast", values=[10, 20, 50]),
        GridParameter(name="slow", values=[100, 200]),
    ]
    points, skipped = spaces.grid(spaces.from_grid(parameters), [], 60)
    assert points == expand_grid(parameters) and skipped == 0


# ---------------------------------------------------------------- reproducibility


@pytest.mark.parametrize("algorithm", ["random", "tpe", "successive_halving", "hyperband", "gp"])
def test_the_same_seed_gives_the_same_trial_sequence(algorithm):
    settings = {"algorithm": algorithm, "search_space": UNIT, "max_trials": 24}
    first = sequence(search({**settings, "seed": 7}, bowl))
    again = sequence(search({**settings, "seed": 7}, bowl))
    other = sequence(search({**settings, "seed": 8}, bowl))
    assert len(first) == 24
    assert first == again
    assert [t[1] for t in first] != [t[1] for t in other]


def test_tpe_with_parallel_asks_is_reproducible_and_a_different_sequence():
    settings = {"algorithm": "tpe", "search_space": UNIT, "max_trials": 20, "seed": 3}
    batched = sequence(search({**settings, "parallelism": 4}, bowl))
    assert batched == sequence(search({**settings, "parallelism": 4}, bowl))
    assert batched != sequence(search(settings, bowl))


def test_tpe_learns_beyond_random_search_on_a_smooth_objective():
    settings = {"search_space": UNIT, "max_trials": 60, "seed": 11}
    tpe = search({**settings, "algorithm": "tpe"}, bowl).best().value
    random = search({**settings, "algorithm": "random"}, bowl).best().value
    assert tpe > random


# ---------------------------------------------------------------- failures, pruning, conditions, constraints


def test_a_failed_trial_is_recorded_and_never_best():
    def strategy(data, params):
        if params["x"] == 3:
            raise ZeroDivisionError("division by zero")
        return []

    host = Host(strategy)
    ctx = search(
        {"algorithm": "grid", "search_space": {"x": {"type": "categorical", "choices": [1, 2, 3]}}},
        lambda params, step: float(params["x"]),
        host=host,
    )
    failed = [row for row in host.rows if row["status"] == "failed"]
    assert [row["params"] for row in failed] == [{"x": 3}]
    assert "ZeroDivisionError" in failed[0]["error"] and failed[0]["value"] is None
    assert ctx.best().params == {"x": 2}  # the highest value that did not fail
    assert ctx.counts()["failed"] == 1 and ctx.counts()["complete"] == 2


def test_successive_halving_prunes_all_but_the_top_third_at_each_rung():
    ctx = search(
        {"algorithm": "successive_halving", "search_space": UNIT, "max_trials": 9, "seed": 1},
        lambda params, step: params["x"],
        steps=4,
    )
    by_x = sorted(ctx.trials, key=lambda t: -t.params["x"])
    # Rung 1 (1 step) keeps 3 of 9; rung 3 (3 steps) keeps 1 of 3; it runs all 4 steps.
    assert [t.status for t in by_x] == ["complete"] + ["pruned"] * 8
    assert [len(t.intermediate) for t in by_x] == [4, 3, 3, 1, 1, 1, 1, 1, 1]
    assert ctx.best() is by_x[0]


def test_hyperband_prunes_trials_that_trail_their_bracket():
    settings = {"algorithm": "hyperband", "search_space": UNIT, "max_trials": 40, "seed": 5}
    ctx = search(settings, lambda params, step: params["x"], steps=9)
    pruned = [t for t in ctx.trials if t.status == "pruned"]
    complete = [t for t in ctx.trials if t.status == "complete"]
    assert pruned and complete
    assert all(len(t.intermediate) < 9 for t in pruned)
    assert all(len(t.intermediate) == 9 for t in complete)
    # A trial is pruned only behind a better one of its bracket, and the best of a
    # bracket is never pruned, so nothing pruned beats the best completed trial.
    assert max(t.params["x"] for t in pruned) < ctx.best().params["x"]
    assert sequence(ctx) == sequence(search(settings, lambda params, step: params["x"], steps=9))


CONDITIONAL = {
    "model": {"type": "categorical", "choices": ["tree", "linear"]},
    "depth": {
        "type": "integer",
        "low": 2,
        "high": 6,
        "condition": {"parameter": "model", "equals": "tree"},
    },
    "alpha": {
        "type": "float",
        "low": 0.001,
        "high": 1,
        "step": 0.001,
        "condition": {"parameter": "model", "in": ["linear"]},
    },
}


@pytest.mark.parametrize(
    "algorithm", ["grid", "random", "tpe", "successive_halving", "hyperband", "gp"]
)
def test_conditional_parameters_are_sampled_only_when_active(algorithm):
    space = CONDITIONAL
    if algorithm == "grid":
        space = {**CONDITIONAL, "alpha": {**CONDITIONAL["alpha"], "step": 0.25, "low": 0.25}}
    ctx = search(
        {"algorithm": algorithm, "search_space": space, "max_trials": 30, "seed": 2},
        lambda params, step: params.get("depth", 0) + params.get("alpha", 0),
    )
    assert ctx.trials
    for trial in ctx.trials:
        assert ("depth" in trial.params) == (trial.params["model"] == "tree")
        assert ("alpha" in trial.params) == (trial.params["model"] == "linear")
    assert {t.params["model"] for t in ctx.trials} == {"tree", "linear"}
    if algorithm == "grid":  # 5 depths, then 4 alphas, in declaration order
        assert [t.params for t in ctx.trials][:2] == [
            {"model": "tree", "depth": 2},
            {"model": "tree", "depth": 3},
        ]
        assert len(ctx.trials) == 9


@pytest.mark.parametrize(
    "algorithm", ["grid", "random", "tpe", "successive_halving", "hyperband", "gp"]
)
def test_parameter_constraints_are_enforced(algorithm):
    space = {
        "fast": {"type": "integer", "low": 5, "high": 60, "step": 5},
        "slow": {"type": "integer", "low": 20, "high": 200, "step": 20},
    }
    ctx = search(
        {
            "algorithm": algorithm,
            "search_space": space,
            "constraints": ["fast * 2 < slow", "slow - fast >= 40"],
            "max_trials": 200 if algorithm == "grid" else 30,
            "seed": 4,
        },
        lambda params, step: params["fast"] / params["slow"],
    )
    assert ctx.trials
    assert all(t.params["fast"] * 2 < t.params["slow"] for t in ctx.trials)
    assert all(t.params["slow"] - t.params["fast"] >= 40 for t in ctx.trials)
    if algorithm == "grid":
        every = [{"fast": f, "slow": s} for f in range(5, 61, 5) for s in range(20, 201, 20)]
        kept = [p for p in every if p["fast"] * 2 < p["slow"] and p["slow"] - p["fast"] >= 40]
        assert [t.params for t in ctx.trials] == kept
        assert ctx.counts()["rejected_samples"] == len(every) - len(kept)


def test_result_constraints_make_unrealistic_trials_infeasible_and_never_best():
    ctx = search(
        {
            "algorithm": "random",
            "search_space": UNIT,
            "max_trials": 30,
            "seed": 9,
            "result_constraints": [{"metric": "turnover", "max": 5}],
        },
        lambda params, step: params["x"],
        metrics=lambda params: {"turnover": params["x"] * 10},
    )
    infeasible = [t for t in ctx.trials if t.feasible is False]
    assert infeasible and all(t.params["x"] > 0.5 for t in infeasible)
    assert infeasible[0].violations == [
        {"metric": "turnover", "min": None, "max": 5, "value": infeasible[0].params["x"] * 10}
    ]
    best = ctx.best()
    assert best.params["x"] <= 0.5
    assert best.value == max(t.value for t in ctx.trials if t.feasible)


def test_cancelling_mid_search_records_the_stopped_trials_and_starts_no_more():
    host = Host(lambda data, params: [], stop_on_batch=2)
    with pytest.raises(Stop):
        search(
            {"algorithm": "random", "search_space": UNIT, "max_trials": 30, "seed": 1},
            bowl,
            host=host,
        )
    statuses = [row["status"] for row in host.rows]
    # The first batch of 8 completed; the second was stopped and is recorded cancelled.
    assert statuses == ["complete"] * optimizers.CHUNK + ["cancelled"] * optimizers.CHUNK
    assert host.batches == 2
    assert all(row["error"] == study.STOPPED_TRIAL for row in host.rows[optimizers.CHUNK :])


def test_the_wall_time_budget_stops_the_search():
    clock = iter(range(0, 10_000, 4))
    host = Host(lambda data, params: [])
    spec = study.StudySpec(
        algorithm="random", search_space=UNIT, max_trials=200, max_wall_seconds=60
    )
    hooks = host.hooks()
    hooks.clock = lambda: next(clock)
    window = study.Selection("holdout", 100, 150, 100, [[(0, 100)]], {})
    ctx = study.Context(
        spec, window, study.Objective("sharpe", COSTS, 1), {"close": []}, [], [], hooks, True
    )
    ctx.step_value = lambda trial, step: 0.0
    ctx.selection_metrics = lambda trial: {}
    optimizers.make("random", spec.search_space, [], 0, spec).run(ctx)
    assert ctx.stopped == "max_wall_seconds"
    assert 0 < len(ctx.trials) < 200


def test_parameter_importance_needs_no_scikit_learn(monkeypatch):
    monkeypatch.setitem(sys.modules, "sklearn", None)
    ctx = search(
        {"algorithm": "random", "search_space": UNIT, "max_trials": 30, "seed": 3},
        lambda params, step: params["x"] * 10 + params["y"] * 0.1,
    )
    found = optimizers.importance(UNIT_SPACE(), [t.view() for t in ctx.trials], "maximize")
    assert found["status"] == "completed" and found["method"] == "PED-ANOVA (Optuna)"
    ranked = [v["parameter"] for v in found["values"]]
    assert ranked[0] == "x"


def UNIT_SPACE():
    return study.StudySpec(search_space=UNIT).search_space


# ---------------------------------------------------------------- studies on real bars


def test_a_grid_study_reproduces_the_registry_grid_selection(bars):
    spec = experiment()
    results, _ = run_study(bars, spec, algorithm="grid")
    configs = expand_grid(spec.strategy.parameters)
    data = {"close": [b["close"] for b in bars]}
    signal_sets = [crossover(data, c) for c in configs]
    cut = validation.split_point(len(bars), spec.validation.split)
    in_sample = validation._in_sample(bars, signal_sets, 0, cut, COSTS)
    split = validation.train_test(bars, signal_sets, configs, 0, COSTS, spec.validation.split)
    sequence_ = results["best_so_far"]
    assert [t["number"] for t in sequence_] == list(range(len(configs)))
    assert [t["value"] for t in sequence_] == [m["sharpe"] for m in in_sample]
    best = results["best"]
    assert best["number"] == split["selected"]["index"]
    assert best["params"] == split["selected"]["params"]
    assert best["selection"] == split["selected"]["in_sample"]
    assert best["out_of_sample"] == split["selected"]["out_of_sample"]
    assert best["causal"] is True
    assert results["selection"]["mode"] == "holdout"
    assert results["selection"]["test"]["range"] == [cut, len(bars)]


def test_a_grid_study_in_nested_mode_scores_like_m6(bars):
    from quanta.domain.research import nested

    spec = experiment(nested=NestedSpec(embargo_bars=5, label_horizon_bars=10))
    results, host = run_study(bars, spec, algorithm="grid")
    configs = expand_grid(spec.strategy.parameters)
    cut = validation.split_point(len(bars), spec.validation.split)
    end = cut - 10
    inner = nested.inner_folds(0, end, spec.validation.nested)
    data = {"close": [b["close"] for b in bars]}
    expected = [nested._score(bars, crossover(data, c), inner, COSTS) for c in configs]
    assert [t["value"] for t in results["best_so_far"]] == expected
    assert results["selection"]["mode"] == "nested"
    assert results["selection"]["validation"]["range"] == [0, end]
    assert all(length == end for length, _ in host.calls[: len(configs)])


@pytest.mark.parametrize("nested_mode", [False, True], ids=["holdout", "nested"])
@pytest.mark.parametrize("algorithm", ["random", "tpe", "gp"])
def test_selection_never_reads_the_test_window(bars, nested_mode, algorithm):
    settings = {"nested": NestedSpec(embargo_bars=5, label_horizon_bars=10)} if nested_mode else {}
    spec = experiment(**settings)
    space = {
        "fast": {"type": "integer", "low": 5, "high": 60},
        "slow": {"type": "integer", "low": 80, "high": 220},
    }
    options = {"algorithm": algorithm, "search_space": space, "max_trials": 14, "seed": 21}
    cut = validation.split_point(len(bars), spec.validation.split)
    original, host = run_study(bars, spec, **options)
    data_end = original["selection"]["validation"]["range"][1]
    # The sandbox saw only the selection bars until the best configuration was tested.
    assert all(length == data_end for length, _ in host.calls[:-1])
    assert host.calls[-1][0] == len(bars)
    shaken, _ = run_study(perturbed(bars, cut, len(bars), seed=99), spec, **options)
    assert shaken["trial_sequence_sha256"] == original["trial_sequence_sha256"]
    assert shaken["best"]["params"] == original["best"]["params"]
    assert shaken["best"]["selection"] == original["best"]["selection"]
    assert shaken["best"]["out_of_sample"] != original["best"]["out_of_sample"]
    # Control: perturbing the selection window does change the search.
    moved, _ = run_study(perturbed(bars, 0, data_end, seed=99), spec, **options)
    assert moved["trial_sequence_sha256"] != original["trial_sequence_sha256"]


def test_objectives_follow_their_direction(bars):
    spec = experiment()
    for metric, pick in (("turnover", min), ("max_drawdown", max), ("sortino", max)):
        results, host = run_study(bars, spec, algorithm="grid", objective=metric)
        values = [row["metrics"][metric] for row in host.rows]
        assert results["best"]["value"] == pick(v for v in values if v is not None)
        assert results["objective"]["direction"] == (
            "minimize" if metric == "turnover" else "maximize"
        )
    plain, host = run_study(bars, spec, algorithm="grid", objective="cost_adjusted_return")
    assert [row["value"] for row in host.rows] == [row["metrics"]["cagr"] for row in host.rows]
    stressed, host = run_study(
        bars, spec, algorithm="grid", objective="cost_adjusted_return", cost_multiplier=4
    )
    assert all(
        row["value"] < row["metrics"]["cagr"] for row in host.rows if row["metrics"]["trades"]
    )


def test_a_study_result_is_deterministic_and_records_its_inputs(bars):
    spec = experiment()
    options = {
        "algorithm": "tpe",
        "max_trials": 12,
        "seed": 5,
        "result_constraints": [{"metric": "turnover", "max": 30}],
    }
    first, host = run_study(bars, spec, **options)
    again, _ = run_study(bars, spec, **options)
    assert first == again
    assert first["algorithm"] == "tpe" and first["seed"] == 5
    assert first["optimizer"]["engine"] == "optuna" and first["optimizer"]["version"]
    assert first["objective"]["metric"] == "sharpe"
    assert first["search_space"] == spaces.normalized(spaces.from_grid(spec.strategy.parameters))
    assert first["trials"]["total"] == 12 == len(host.rows)
    assert all(
        row["seed"] == 5 and row["wall_seconds"] >= 0 and row["cpu_seconds"] >= 0
        for row in host.rows
    )
    assert {"number", "params", "params_sha256", "status", "value", "intermediate"} <= set(
        host.rows[0]
    )
    assert all(len(row["intermediate"]) == 4 for row in host.rows if row["status"] == "complete")
    assert math.isclose(
        sum(v["importance"] for v in first["importance"]["values"]), 1, rel_tol=1e-4
    )


# ---------------------------------------------------------------- studies through the API


def queue_study(client, experiment_id, status=202, headers=None, **settings) -> dict:
    response = client.post(
        f"{API}/experiments/{experiment_id}/studies", json=settings, headers=headers or {}
    )
    assert response.status_code == status, response.text
    return response.json()


def trial_table(client, run_id) -> dict:
    response = client.get(f"{API}/runs/{run_id}/trials")
    assert response.status_code == 200, response.text
    return response.json()


def test_a_grid_study_through_the_worker_reproduces_the_run_and_records_every_trial(client):
    detail, run = completed(client)
    started = queue_study(client, detail["id"], algorithm="grid", seed=3)
    assert started["kind"] == "study" and started["job"]["state"] in (
        "queued",
        "running",
        "completed",
    )
    done = finish(client, started["id"])
    results = done["results"]
    split = run["results"]["validation"]["train_test"]
    best = results["best"]
    assert best["params"] == split["selected"]["params"]
    assert best["selection"] == split["selected"]["in_sample"]
    assert best["out_of_sample"] == split["selected"]["out_of_sample"]

    table = trial_table(client, done["id"])
    rows = table["trials"]
    assert [r["params"] for r in rows] == run["results"]["configurations"]
    assert [r["number"] for r in rows] == list(range(len(rows)))
    assert all(r["status"] == "complete" and r["attempt"] == 1 and r["seed"] == 3 for r in rows)
    assert all(r["wall_seconds"] > 0 and r["sandbox_cpu_seconds"] > 0 for r in rows)
    assert all(r["cpu_seconds"] >= r["sandbox_cpu_seconds"] for r in rows)
    assert all(len(r["intermediate"]) == 4 and r["params_sha256"] for r in rows)

    # The run records the algorithm, the space, the metric, the dataset version and the seed.
    frozen = done["spec"]["study"]
    assert frozen["algorithm"] == "grid" and frozen["objective"] == "sharpe" and frozen["seed"] == 3
    assert frozen["search_space"] == {
        "fast": {"type": "categorical", "choices": [10, 20]},
        "slow": {"type": "categorical", "choices": [100, 150]},
    }
    prov = done["provenance"]
    assert prov["dataset"]["version_id"] == run["provenance"]["dataset"]["version_id"]
    assert prov["config_sha256"] == run["provenance"]["config_sha256"]
    assert prov["engine"] == run["provenance"]["engine"]
    assert prov["study"]["engine_sha256"] and prov["study"]["study_sha256"]
    assert done["summary"]["study"]["best_params"] == best["params"]
    assert done["job"]["state"] == "completed" and done["job"]["usage"]["sandbox_processes"] == 5

    # A study is not the experiment's current run, is not rerun, and moves no fingerprint:
    # rerunning the original afterwards is still identical.
    after = get(client, detail["id"])
    assert after["current"]["id"] == run["id"] and after["run_count"] == 1
    assert {r["kind"] for r in after["runs"]} == {"run", "study"}
    refused = client.post(f"{API}/runs/{done['id']}/rerun")
    assert refused.status_code == 409 and "not rerun" in refused.json()["detail"]
    assert client.post(f"{API}/runs/{done['id']}/reproduce").status_code == 409
    copy = finish(client, rerun(client, run["id"])["id"])
    assert copy["reproduction"]["verdict"] == "identical"


def test_the_same_study_twice_gives_the_same_trial_sequence_through_the_worker(client):
    detail = create(client, run=False)
    settings = {
        "algorithm": "tpe",
        "search_space": {
            "fast": {"type": "integer", "low": 5, "high": 40},
            "slow": {"type": "integer", "low": 60, "high": 200, "step": 10},
        },
        "constraints": ["fast * 3 < slow"],
        "max_trials": 6,
        "seed": 17,
        "objective": "sortino",
    }
    first = finish(client, queue_study(client, detail["id"], **settings)["id"])
    second = finish(client, queue_study(client, detail["id"], **settings)["id"])
    # The second study counts the first one's trials as earlier trials (labs M14), so only
    # its deflated Sharpe ratio's N differs.
    searched = first["results"]["diagnostics"]["trials"]["study"]
    assert second["results"]["diagnostics"]["trials"]["prior"] == searched
    assert {k: v for k, v in first["results"].items() if k != "diagnostics"} == {
        k: v for k, v in second["results"].items() if k != "diagnostics"
    }
    one, two = (
        trial_table(client, first["id"])["trials"],
        trial_table(client, second["id"])["trials"],
    )
    assert [(r["params"], r["value"]) for r in one] == [(r["params"], r["value"]) for r in two]
    assert all(r["params"]["fast"] * 3 < r["params"]["slow"] for r in one)


def test_a_failed_trial_is_recorded_and_excluded_from_the_best(client):
    spec = small_spec()
    spec["strategy"]["code"] = (
        "def strategy(data, params):\n"
        '    scale = 1 / (params["slow"] - 100)\n'
        '    fast = sma(data["close"], params["fast"])\n'
        '    slow = sma(data["close"], params["slow"])\n'
        "    return fast > slow\n"
    )
    detail = create(client, run=False, spec=spec)
    done = finish(client, queue_study(client, detail["id"], algorithm="grid")["id"])
    results = done["results"]
    assert [f["params"] for f in results["failed_trials"]] == [
        {"fast": 10, "slow": 100},
        {"fast": 20, "slow": 100},
    ]
    assert results["trials"]["failed"] == 2 and results["trials"]["complete"] == 2
    assert results["best"]["params"]["slow"] == 150
    rows = trial_table(client, done["id"])["trials"]
    failed = [r for r in rows if r["status"] == "failed"]
    assert len(failed) == 2 and all("ZeroDivisionError" in r["error"] for r in failed)
    assert all(r["value"] is None and r["metrics"] is None for r in failed)


def test_cancelling_a_study_mid_search_records_its_running_trials_as_cancelled(
    client, fast_control, slow_sandbox
):
    detail = create(client, run=False)
    started = queue_study(
        client,
        detail["id"],
        algorithm="random",
        max_trials=40,
        search_space={
            "fast": {"type": "integer", "low": 5, "high": 40},
            "slow": {"type": "integer", "low": 60, "high": 200},
        },
    )
    run_id = started["id"]
    # Trials are written `running` as they start (labs M14): wait for one to finish.
    until(
        lambda: any(r["status"] == "complete" for r in trial_table(client, run_id)["trials"]),
        60,
        "the first trials",
    )
    until(lambda: any(p.poll() is None for p in slow_sandbox), 30, "a live sandbox process")
    assert cancel(client, run_id)["job"]["state"] == "cancelling"
    run = wait(client, run_id)
    assert (run["status"], run["stage"]) == ("failed", "cancelled")
    assert run["job"]["state"] == "cancelled"
    rows = trial_table(client, run_id)["trials"]
    statuses = [r["status"] for r in rows]
    assert "cancelled" in statuses and "complete" in statuses
    first_cancelled = statuses.index("cancelled")
    assert set(statuses[first_cancelled:]) == {"cancelled"}
    assert len(rows) < 40
    assert all(r["error"] == study.STOPPED_TRIAL for r in rows[first_cancelled:])
    # No sandbox process starts after the cancellation.
    until(lambda: all(p.poll() is not None for p in slow_sandbox), 10, "the sandbox to stop")
    count = len(slow_sandbox)
    time.sleep(0.3)
    assert len(slow_sandbox) == count
    assert len(trial_table(client, run_id)["trials"]) == len(rows)
    # A cancelled study fails no experiment: it was never the experiment's run.
    assert get(client, detail["id"])["status"] == "CONFIGURED"


REFUSED = {
    "a word for the guided sandbox": (
        {
            "search_space": {
                "fast": {"type": "integer", "low": 5, "high": 40},
                "slow": {"type": "integer", "low": 60, "high": 200},
                "model": {"type": "categorical", "choices": ["a", "b"]},
            }
        },
        "passes numbers only",
    ),
    "a parameter the code reads is missing": (
        {"search_space": {"fast": {"type": "integer", "low": 5, "high": 40}}},
        "params['slow'], which is not in the search space",
    ),
    "nested without nested settings": ({"selection": "nested"}, "validation.nested"),
    "a grid larger than the budget": (
        {"algorithm": "grid", "max_trials": 3},
        "more than 3 points",
    ),
    "a continuous grid": (
        {
            "algorithm": "grid",
            "search_space": {
                "fast": {"type": "float", "low": 5, "high": 40},
                "slow": {"type": "integer", "low": 60, "high": 200},
            },
        },
        "give fast a `step`",
    ),
    "a Gaussian process with several objectives": (
        {"algorithm": "gp", "objectives": ["sharpe", "turnover"]},
        "one objective",
    ),
    "an inverted range": (
        {"search_space": {"fast": {"type": "integer", "low": 40, "high": 5}}},
        "below `high`",
    ),
}


@pytest.mark.parametrize("settings, message", REFUSED.values(), ids=REFUSED)
def test_an_invalid_study_is_refused_with_422_and_registers_nothing(client, settings, message):
    detail = create(client, run=False)
    response = client.post(f"{API}/experiments/{detail['id']}/studies", json=settings)
    assert response.status_code == 422, response.text
    assert message in str(response.json()["detail"])
    assert get(client, detail["id"])["runs"] == []


def test_a_study_repeated_with_its_idempotency_key_is_the_same_run(client):
    detail = create(client, run=False)
    headers = {"Idempotency-Key": "study-once"}
    first = queue_study(client, detail["id"], headers=headers, max_trials=2)
    again = queue_study(client, detail["id"], headers=headers, max_trials=2)
    assert again["id"] == first["id"]
    finish(client, first["id"])
    assert client.get(f"{API}/runs/{first['id']}/trials").status_code == 200


def test_trials_are_owned_and_deleted_with_their_experiment(client):
    detail = create(client, run=False)
    done = finish(client, queue_study(client, detail["id"], max_trials=3)["id"])
    with TestClient(app) as stranger:
        assert stranger.get(f"{API}/runs/{done['id']}/trials").status_code == 404
    response = client.get(f"{API}/runs/{done['id']}/trials")
    assert len(response.json()["trials"]) == 3
    assert client.delete(f"{API}/experiments/{detail['id']}").status_code == 200
    with Session(engine) as db:
        assert db.exec(select(ResearchTrial).where(ResearchTrial.run_id == done["id"])).all() == []


# ---------------------------------------------------------------- comparison


def values(comparison: dict, category: str, metric: str) -> list:
    found = next(c for c in comparison["categories"] if c["id"] == category)
    return next(m for m in found["metrics"] if m["id"] == metric)["values"]


def test_comparison_numbers_equal_the_stored_run_results(client):
    first, run_a = completed(client, title="Cheap costs")
    costly = small_spec()
    costly["costs"]["commission_bps"] = 25
    second, run_b = completed(client, title="Costly", spec=costly)
    done = finish(client, queue_study(client, first["id"], algorithm="grid")["id"])
    response = client.get(
        f"{API}/compare",
        params={"experiments": f"{first['id']},{second['id']}", "runs": done["id"]},
    )
    assert response.status_code == 200, response.text
    comparison = response.json()
    items = comparison["items"]
    assert [i["run_id"] for i in items] == [run_a["id"], run_b["id"], done["id"]]
    assert [i["kind"] for i in items] == ["run", "run", "study"]
    assert items[1]["costs"]["commission_bps"] == 25
    assert items[0]["strategy"] == run_a["spec"]["strategy"]
    assert items[0]["dataset"]["version_id"] == run_a["provenance"]["dataset"]["version_id"]
    assert items[2]["study"]["algorithm"] == "grid"
    assert [s["id"] for s in comparison["scopes"]] == [
        "full",
        "in_sample",
        "out_of_sample",
        "walk_forward",
    ]
    assert {c["id"] for c in comparison["categories"]} == {
        "return",
        "risk",
        "drawdown",
        "trading",
        "costs",
        "ml",
        "execution",
        "robustness",
    }
    for category, metric in (
        ("return", "cagr"),
        ("risk", "sharpe"),
        ("drawdown", "max_drawdown"),
        ("trading", "turnover"),
    ):
        shown = values(comparison, category, metric)
        for item, run in zip(shown, (run_a, run_b)):
            r = run["results"]
            split = r["validation"]["train_test"]["selected"]
            assert item["full"] == r["headline"]["metrics"][metric]
            assert item["in_sample"] == split["in_sample"][metric]
            assert item["out_of_sample"] == split["out_of_sample"][metric]
            assert (
                item["walk_forward"]
                == r["validation"]["walk_forward"]["aggregate"]["out_of_sample"][metric]
            )
        best = done["results"]["best"]
        assert shown[2] == {
            "full": None,
            "in_sample": best["selection"][metric],
            "out_of_sample": best["out_of_sample"][metric],
            "walk_forward": None,
        }
    assert [v["run"] for v in values(comparison, "execution", "commission_bps")] == [5, 25, 5]
    for item, run in zip(values(comparison, "robustness", "pbo"), (run_a, run_b)):
        pbo = run["results"]["diagnostics"]["pbo"]
        assert item["run"] == (pbo["pbo"] if pbo["status"] == "completed" else None)
    walk = run_a["results"]["validation"]["walk_forward"]
    assert values(comparison, "robustness", "fold_consistency")[0]["run"] == (
        walk["aggregate"]["positive_folds"] / len(walk["folds"])
    )
    # Labs M18A measures drawdown durations and prediction; AUC and calibration need a
    # score or a probability, and slippage a linked simulation (test_research_m18a.py).
    assert {u["category"] for u in comparison["unavailable"]} == {"execution", "ml"}


def test_comparison_refuses_too_few_unknown_or_unfinished_runs(client):
    detail, run = completed(client)
    assert client.get(f"{API}/compare", params={"runs": run["id"]}).status_code == 422
    same = client.get(f"{API}/compare", params={"runs": f"{run['id']},{run['id']}"})
    assert same.status_code == 422
    missing = client.get(f"{API}/compare", params={"runs": f"{run['id']},nope"})
    assert missing.status_code == 404
    empty = create(client, run=False, title="Not run yet")
    unrun = client.get(f"{API}/compare", params={"experiments": f"{detail['id']},{empty['id']}"})
    assert unrun.status_code == 409


# ---------------------------------------------------------------- migration


def test_revision_0006_adds_the_trial_table_to_earlier_databases(tmp_path):
    script = ScriptDirectory.from_config(migrations.config())
    assert script.get_revision("0006").down_revision == "0005"
    earlier = create_engine(f"sqlite:///{tmp_path / 'earlier.db'}")
    with earlier.begin() as connection:
        command.upgrade(migrations.config(connection), "0005")
    assert "researchtrial" not in inspect(earlier).get_table_names()
    assert initialize(earlier) == "upgraded"
    assert "researchtrial" in inspect(earlier).get_table_names()
    with earlier.begin() as connection:
        command.downgrade(migrations.config(connection), "0005")
    assert "researchtrial" not in inspect(earlier).get_table_names()
