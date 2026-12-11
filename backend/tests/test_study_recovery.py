"""Study recovery, retries, diagnostics and multi-objective search (labs M14).

A study whose job is re-queued resumes from its stored trials: the optimizer is replayed
from the same seed, a stored trial is served from its row instead of the sandbox, and only
the trials that never finished run again. Failed trials are retried up to a cap. The
deflated Sharpe ratio and the probability of backtest overfitting are computed over the
study's own trials. NSGA-II searches two or three objectives and stores a Pareto front.

Domain tests drive `study.execute` with an in-process host (`Recording`) that keeps the
rows it is given, as the trial table would; a `Crashing` host dies mid-study the way a
worker that lost its lease does: nothing it does after that point is written.
"""

from __future__ import annotations

import math
import threading
from concurrent.futures import ThreadPoolExecutor
from statistics import NormalDist

import numpy as np
import pytest
import test_optimization as m7
import test_research_jobs as job_tests
from alembic import command
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from pydantic import ValidationError
from quanta.db import migrations
from quanta.db.models import ResearchRun, ResearchTrial
from quanta.db.session import engine, initialize
from quanta.domain.analytics import strategy_data
from quanta.domain.research import diagnostics
from quanta.domain.research.hpo import optimizers, pareto, study
from quanta.domain.research.metrics import per_period_sharpe
from quanta.domain.research.validation import segment
from quanta.execution import control as job_control
from quanta.execution import worker
from quanta.main import app
from quanta.services import experiments, jobs
from quanta.services import studies as study_service
from sqlalchemy import create_engine, inspect
from sqlalchemy import update as sa_update
from sqlmodel import Session, select
from test_model_registry import register
from test_optimization import (
    UNIT,
    HandBuilt,
    Host,
    crossover,
    experiment,
    queue_study,
    trial_table,
)
from test_research_jobs import expire, job_of, until
from test_research_registry import API, create, finish

# Fixtures of the M7 and M3 tests: three years of bars, and an API that only enqueues.
bars = m7.bars
external = job_tests.external

RANGES = {
    "fast": {"type": "integer", "low": 5, "high": 60},
    "slow": {"type": "integer", "low": 80, "high": 250, "step": 10},
}
STORED = ("complete", "failed", "pruned")


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


class Lost(Exception):
    """The worker lost its lease: nothing it does from now on is written."""


class Recording(Host):
    """A host that also sees the trials begin and the rows a resume discards."""

    def __init__(self, strategy=crossover, attempt=1):
        super().__init__(strategy)
        self.begun: list[int] = []
        self.discarded: list[int] = []
        self.attempt = attempt

    def begin(self, rows):
        self.begun += [row["number"] for row in rows]

    def record(self, row):
        self.rows.append(row)

    def hooks(self) -> study.Hooks:
        return study.Hooks(
            run_batch=self.run_batch,
            record=self.record,
            progress=lambda *_: None,
            stop=self.stop,
            begin=self.begin,
            discard=self.discarded.append,
            attempt=self.attempt,
        )


class Crashing(Recording):
    """Dies at its `crash_on`-th sandbox batch, like a worker killed mid-study."""

    def __init__(self, crash_on: int, **options):
        super().__init__(**options)
        self.crash_on, self.dead = crash_on, False

    def run_batch(self, calls):
        if self.batches + 1 >= self.crash_on:
            self.dead = True
            raise Lost("the worker died")
        return super().run_batch(calls)

    def begin(self, rows):
        if not self.dead:
            super().begin(rows)

    def record(self, row):
        if not self.dead:
            super().record(row)


def settings_for(algorithm: str, **extra) -> dict:
    base = {"algorithm": algorithm, "search_space": RANGES, "max_trials": 12, "seed": 3}
    if algorithm in ("tpe", "hyperband", "nsga2", "gp"):
        base["parallelism"] = 1
    if algorithm == "gp":
        base["startup_trials"] = 3  # most stored trials are the model's own proposals
    if algorithm == "nsga2":
        base.update(objectives=["sharpe", "turnover"], population_size=4)
    if algorithm == "grid":
        base["search_space"] = {
            "fast": {"type": "categorical", "choices": [10, 20, 50]},
            "slow": {"type": "categorical", "choices": [100, 150, 200]},
        }
    return {**base, **extra}


def execute(bars, spec, settings: dict, host, **options) -> dict:
    return study.execute(spec, study.StudySpec(**settings), bars, host.hooks(), **options)


def stored(rows) -> dict[int, dict]:
    return {row["number"]: row for row in rows if row["status"] in STORED}


# ---------------------------------------------------------------- resume


# The batch each algorithm dies at: some trials are stored, some were running.
CRASH = {
    "grid": 2,  # 8 trials stored; trial 8 was running
    "random": 2,  # 8 stored; trials 8-11 were running
    "successive_halving": 3,  # every trial stored; the best was being tested
    "tpe": 6,  # trials 0-4 stored; trial 5 was running
    "hyperband": 6,
    "nsga2": 7,
    "gp": 9,  # trials 0-7 stored, 3-7 proposed by the GP; trial 8 was running
}


@pytest.mark.parametrize("algorithm", list(CRASH))
def test_a_resumed_study_replays_its_stored_trials_and_matches_a_fresh_run(bars, algorithm):
    spec = experiment()
    settings = settings_for(algorithm)
    fresh = execute(bars, spec, settings, Recording())

    crashed = Crashing(CRASH[algorithm])
    with pytest.raises(Lost):
        execute(bars, spec, settings, crashed)
    restored = stored(crashed.rows)
    assert restored, "the first attempt stored no trial"
    if algorithm == "gp":  # the replay covers the model's proposals, not only random ones
        assert len(restored) > settings["startup_trials"]
    running = [n for n in crashed.begun if n not in restored]

    resume = study.Resume(trials=restored, interrupted={n: 1 for n in running})
    host = Recording(attempt=2)
    resumed = execute(bars, spec, settings, host, resume=resume)

    # The same results, byte for byte: recovery facts live in provenance, not here.
    assert resumed == fresh
    # No stored trial ran again, and every trial that had not finished did.
    total = fresh["trials"]["total"]
    assert set(host.begun) == set(range(total)) - set(restored)
    assert not set(host.begun) & set(restored)
    data_end = fresh["selection"]["validation"]["range"][1]
    searched = [length for length, _ in host.calls if length == data_end]
    assert len(searched) == len(host.begun)
    # Only the trials that ran in this attempt are written; replayed rows are left alone.
    assert sorted(row["number"] for row in host.rows) == sorted(host.begun)
    view = resume.view()
    assert view["replayed"] == len(restored)
    assert view["interrupted"] == sorted(running)
    assert view["diverged_at"] is None
    for row in host.rows:
        expected = [{"attempt": 1, "outcome": "interrupted"}] if row["number"] in running else []
        assert row["history"] == expected


def test_a_resume_whose_proposals_diverge_discards_the_rest_and_still_matches(bars):
    spec = experiment()
    settings = settings_for("tpe", max_trials=8)
    fresh = execute(bars, spec, settings, Recording())
    first = Recording()
    execute(bars, spec, settings, first)
    restored = stored(first.rows)
    # As if the code changed between attempts: trial 3's stored proposal is not the one
    # the replay makes now.
    restored[3] = {**restored[3], "params": {"fast": 7, "slow": 90}, "params_sha256": "x"}
    resume = study.Resume(trials=restored)
    host = Recording(attempt=2)
    assert execute(bars, spec, settings, host, resume=resume) == fresh
    assert host.discarded == [3]
    assert host.begun == list(range(3, 8))
    assert resume.view()["diverged_at"] == 3 and resume.view()["replayed"] == 3


def test_a_stored_row_without_signals_runs_again(bars):
    """Rows written before revision 0008 have no signals: they cannot be replayed."""
    spec = experiment()
    settings = settings_for("random", max_trials=6)
    first = Recording()
    fresh = execute(bars, spec, settings, first)
    restored = {n: {**row, "signals": None} for n, row in stored(first.rows).items()}
    restored[0] = stored(first.rows)[0]
    host = Recording(attempt=2)
    assert execute(bars, spec, settings, host, resume=study.Resume(trials=restored)) == fresh
    assert host.begun == [1, 2, 3, 4, 5]


def test_signals_pack_into_a_small_record_and_back():
    rng = np.random.default_rng(0)
    for n in (0, 1, 7, 8, 9, 504):
        signals = [bool(v) for v in rng.integers(0, 2, n)]
        packed = study.pack_signals(signals)
        assert packed["bars"] == n and isinstance(packed["bits"], str)
        assert study.unpack_signals(packed) == signals
    assert len(study.pack_signals([True] * 756)["bits"]) <= 128


# ---------------------------------------------------------------- retries


def flaky(failures: dict):
    """A strategy whose call fails `failures[x]` times for parameter x, then succeeds."""

    def strategy(data, params):
        left = failures.get(params["x"], 0)
        if left:
            failures[params["x"]] = left - 1
            raise RuntimeError("the sandbox process was killed")
        return []

    return strategy


def grid_of_three(retries: int | None, failures: dict) -> tuple[HandBuilt, Recording]:
    host = Recording(flaky(failures))
    settings = {
        "algorithm": "grid",
        "search_space": {"x": {"type": "categorical", "choices": [1, 2, 3]}},
        **({} if retries is None else {"retries": retries}),
    }
    spec = study.StudySpec(**settings)
    ctx = HandBuilt(spec, lambda params, step: float(params["x"]), host=host)
    ctx.run(optimizers.make("grid", spec.search_space, [], 0, spec))
    return ctx, host


def tries_of(host: Recording, x) -> int:
    return sum(1 for _, params in host.calls if params == {"x": x})


def test_a_failed_trial_is_retried_once_by_default_and_recovers():
    ctx, host = grid_of_three(None, {3: 1})
    row = next(r for r in host.rows if r["params"] == {"x": 3})
    assert row["status"] == "complete" and row["value"] == 3.0
    assert row["history"] == [
        {"attempt": 1, "outcome": "failed", "error": "RuntimeError: the sandbox process was killed"}
    ]
    assert tries_of(host, 3) == 2 and tries_of(host, 1) == 1
    assert ctx.best().params == {"x": 3}


@pytest.mark.parametrize("retries", [0, 1, 3])
def test_retries_stop_at_their_cap(retries):
    ctx, host = grid_of_three(retries, {3: 99})
    row = next(r for r in host.rows if r["params"] == {"x": 3})
    assert row["status"] == "failed" and "killed" in row["error"]
    assert tries_of(host, 3) == retries + 1
    assert len(row["history"]) == retries + 1
    assert all(entry["outcome"] == "failed" for entry in row["history"])
    assert ctx.best().params == {"x": 2}


def test_the_retry_cap_is_three():
    with pytest.raises(ValidationError):
        study.StudySpec(retries=4)
    assert study.StudySpec().retries == study.DEFAULT_RETRIES == 1


def test_a_retry_that_recovers_leaves_the_trial_sequence_unchanged(bars):
    def sometimes(failures):
        def strategy(data, params):
            key = (params["fast"], params["slow"])
            if failures.get(key):
                failures[key] -= 1
                raise RuntimeError("timeout")
            return crossover(data, params)

        return strategy

    spec = experiment()
    settings = settings_for("tpe", max_trials=6)
    clean = execute(bars, spec, settings, Recording())
    first = Recording()
    execute(bars, spec, settings, first)
    failing = {(first.rows[2]["params"]["fast"], first.rows[2]["params"]["slow"]): 1}
    retried = execute(bars, spec, settings, Recording(sometimes(failing)))
    assert retried == clean


def test_failed_trials_list_how_many_tries_they_had(bars):
    def strategy(data, params):
        if params["slow"] == 100:
            raise ZeroDivisionError("division by zero")
        return crossover(data, params)

    spec = experiment()
    results = execute(bars, spec, settings_for("grid", retries=2), Recording(strategy))
    assert [f["tries"] for f in results["failed_trials"]] == [3, 3, 3]
    assert results["limits"]["retries"] == 2


# ---------------------------------------------------------------- diagnostics over the study


def selection_returns(bars, spec, settings, params) -> np.ndarray:
    window = study.selection(spec, study.StudySpec(**settings), bars)
    data = strategy_data(bars[: window.data_end], spec.dataset.params.window)
    signals = crossover(data, params)
    return segment(bars[: window.data_end], signals, 0, window.data_end, spec.costs)["returns"]


def test_the_deflated_sharpe_and_pbo_are_computed_over_the_study_trials(bars):
    spec = experiment()
    settings = settings_for("grid")
    host = Recording()
    results = execute(bars, spec, settings, host, prior_trials=5)
    rows = sorted(host.rows, key=lambda r: r["number"])
    assert all(r["status"] == "complete" for r in rows) and len(rows) == 9
    columns = [selection_returns(bars, spec, settings, r["params"]) for r in rows]
    best = results["best"]["number"]
    found = results["diagnostics"]
    assert found["trials"] == {"study": 9, "prior": 5, "total": 14}
    # The reference implementations, fed the selection window, N and the trial columns.
    assert found["deflated_sharpe"] == diagnostics.deflated_sharpe(
        columns[best], [per_period_sharpe(c) for c in columns], 14
    )
    assert found["pbo"] == diagnostics.probability_of_overfitting(np.column_stack(columns))
    assert found["pbo"]["status"] == "completed" and found["pbo"]["configurations"] == 9

    # By hand: Bailey and López de Prado (2014), eq. for SR0 and the PSR z statistic.
    r = np.asarray(columns[best], dtype=float)
    rf = (1 + 0.03) ** (1 / 252) - 1
    sr = (r.mean() - rf) / r.std(ddof=1)
    sharpes = [(c.mean() - rf) / c.std(ddof=1) for c in columns]
    v = np.var(sharpes, ddof=1)
    gamma, normal, n = 0.5772156649015329, NormalDist(), 14
    sr0 = math.sqrt(v) * (
        (1 - gamma) * normal.inv_cdf(1 - 1 / n) + gamma * normal.inv_cdf(1 - 1 / (n * math.e))
    )
    c = r - r.mean()
    g3 = np.mean(c**3) / np.mean(c**2) ** 1.5
    g4 = np.mean(c**4) / np.mean(c**2) ** 2
    z = (sr - sr0) * math.sqrt(len(r) - 1) / math.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr**2)
    assert found["deflated_sharpe"]["dsr"] == pytest.approx(normal.cdf(z), rel=1e-9)
    assert found["deflated_sharpe"]["trials"] == 14


def test_failed_trials_count_toward_n_and_repeated_configurations_once(bars):
    def strategy(data, params):
        if params["slow"] == 200:
            raise ValueError("no")
        return crossover(data, params)

    spec = experiment()
    grid = settings_for("grid")["search_space"]
    settings = settings_for("random", max_trials=16, retries=0, search_space=grid)
    host = Recording(strategy)
    results = execute(bars, spec, settings, host, prior_trials=2)
    distinct = {r["params_sha256"] for r in host.rows if r["status"] in ("complete", "failed")}
    complete = {r["params_sha256"] for r in host.rows if r["status"] == "complete"}
    assert len(distinct) < 16  # nine grid points: random search repeats some
    found = results["diagnostics"]
    assert found["trials"] == {"study": len(distinct), "prior": 2, "total": len(distinct) + 2}
    assert found["deflated_sharpe"]["trials"] == len(distinct) + 2
    assert found["pbo"]["configurations"] == len(complete)


def test_diagnostics_are_skipped_with_a_reason_when_trials_are_too_few(bars):
    spec = experiment()
    results = execute(bars, spec, settings_for("random", max_trials=3), Recording())
    assert results["diagnostics"]["pbo"]["status"] == "skipped"
    assert "four" in results["diagnostics"]["pbo"]["reason"]
    assert results["diagnostics"]["deflated_sharpe"]["status"] == "completed"


# ---------------------------------------------------------------- the Pareto front


def row(number, values, feasible=True, status="complete", sha=None) -> dict:
    return {
        "number": number,
        "status": status,
        "feasible": feasible if status == "complete" else None,
        "objective_values": values,
        "params_sha256": sha or f"p{number}",
    }


def test_non_dominated_sorting_on_a_known_example():
    # Maximize the first objective, minimize the second.
    rows = [
        row(0, [1.0, 5.0]),  # dominated by 1
        row(1, [2.0, 3.0]),  # front
        row(2, [2.0, 3.0]),  # equal to 1, another configuration: front too
        row(3, [2.0, 3.0], sha="p1"),  # trial 1's configuration again: counted once
        row(4, [3.0, 1.0], feasible=False),  # would dominate all, but infeasible
        row(5, [1.5, 4.0]),  # dominated by 1
        row(6, [3.0, 6.0]),  # the best first objective among feasible trials
        row(7, [0.5, 2.0]),  # the best second objective
        row(8, None, status="failed"),
        row(9, [2.5, None]),  # one objective undefined: never on the front
        row(10, [2.9, 6.0]),  # dominated by 6 (worse on one, equal on the other)
    ]
    directions = ["maximize", "minimize"]
    assert pareto.front(rows, directions) == [1, 2, 6, 7]
    assert pareto.dominates([2.0, 3.0], [1.0, 5.0], directions)
    assert not pareto.dominates([2.0, 3.0], [2.0, 3.0], directions)
    assert not pareto.dominates([3.0, 6.0], [0.5, 2.0], directions)
    assert pareto.front([], directions) == []
    # Three objectives: a point better on one and worse on another is never dominated.
    three = [row(0, [1, 1, 1]), row(1, [1, 1, 2]), row(2, [2, 0, 3])]
    assert pareto.front(three, ["maximize", "maximize", "minimize"]) == [0, 2]


def nsga2(**extra) -> dict:
    return {
        "algorithm": "nsga2",
        "objectives": ["sharpe", "turnover"],
        "search_space": UNIT,
        "max_trials": 40,
        "seed": 6,
        **extra,
    }


def two_goals(params, step, index=0):
    # Sharpe rises with x; turnover (minimized) rises with x and with distance of y from 0.5.
    return [params["x"], params["x"] + (params["y"] - 0.5) ** 2][index]


class TwoGoals(HandBuilt):
    def step_value(self, trial, step, index=0):
        return two_goals(trial.params, step, index)


def search_two(**extra) -> TwoGoals:
    spec = study.StudySpec(**nsga2(**extra))
    ctx = TwoGoals(spec, None, metrics=lambda params: {"turnover": params["x"] * 10})
    ctx.run(optimizers.make("nsga2", spec.search_space, [], spec.seed, spec))
    return ctx


def test_nsga2_searches_two_objectives_reproducibly_and_its_front_is_non_dominated():
    ctx = search_two()
    assert len(ctx.trials) == 40 and all(t.status == "complete" for t in ctx.trials)
    assert all(len(t.values) == 2 and t.value == t.values[0] for t in ctx.trials)
    again = search_two()
    assert [(t.params, t.values) for t in ctx.trials] == [
        (t.params, t.values) for t in again.trials
    ]
    other = search_two(seed=7)
    assert [t.params for t in ctx.trials] != [t.params for t in other.trials]
    front = [t.number for t in ctx.front()]
    views = [t.view() for t in ctx.trials]
    assert front == pareto.front(views, ["maximize", "minimize"])
    # Brute force: no trial is better on both objectives than a front trial.
    for number in front:
        x = ctx.trials[number].values
        assert not any(
            t.values[0] >= x[0] and t.values[1] <= x[1] and t.values != x for t in ctx.trials
        )


def test_nsga2_keeps_infeasible_trials_off_the_front_and_learns_to_avoid_them():
    ctx = search_two(result_constraints=[{"metric": "turnover", "max": 5}])
    infeasible = [t for t in ctx.trials if t.feasible is False]
    assert infeasible and all(t.params["x"] > 0.5 for t in infeasible)
    assert all(t.feasible for t in ctx.front())
    late = ctx.trials[20:]
    assert sum(t.feasible is False for t in late) < sum(
        t.feasible is False for t in ctx.trials[:20]
    )


def test_nsga2_population_comes_from_the_trial_budget_and_is_frozen():
    spec = experiment()
    assert study.StudySpec(**nsga2(max_trials=30)).population() == 6
    assert study.StudySpec(**nsga2(max_trials=10)).population() == 4
    assert study.StudySpec(**nsga2(max_trials=200)).population() == 40
    assert study.StudySpec(**nsga2(population_size=12)).population() == 12
    frozen = study.StudySpec(**nsga2(max_trials=30)).frozen(spec)
    assert frozen["population_size"] == 6 and frozen["objectives"] == ["sharpe", "turnover"]
    assert frozen["objective"] == "sharpe"


MULTI_REFUSED = {
    "several objectives without nsga2": (
        {"algorithm": "tpe", "objectives": ["sharpe", "turnover"]},
        "nsga2",
    ),
    "nsga2 with one objective": ({"algorithm": "nsga2"}, "two or three"),
    "a repeated objective": (
        {"algorithm": "nsga2", "objectives": ["sharpe", "sharpe"]},
        "distinct",
    ),
    "four objectives": (
        {"algorithm": "nsga2", "objectives": ["sharpe", "sortino", "turnover", "max_drawdown"]},
        "two or three",
    ),
    "an objective that disagrees with objectives": (
        {"algorithm": "nsga2", "objective": "turnover", "objectives": ["sharpe", "turnover"]},
        "first of `objectives`",
    ),
    "a population without nsga2": ({"population_size": 8}, "nsga2"),
}


@pytest.mark.parametrize("settings, message", MULTI_REFUSED.values(), ids=MULTI_REFUSED)
def test_an_invalid_multi_objective_request_is_refused(settings, message):
    with pytest.raises(ValidationError) as error:
        study.StudySpec(**settings)
    assert message in str(error.value)


def test_a_single_objective_study_freezes_the_same_settings_as_before():
    frozen = study.StudySpec(search_space=UNIT).frozen(experiment())
    assert set(frozen) == {
        "algorithm",
        "constraints",
        "objective",
        "cost_multiplier",
        "result_constraints",
        "selection",
        "seed",
        "max_trials",
        "max_wall_seconds",
        "steps",
        "parallelism",
        "halving",
        "search_space",
    }
    assert "retries" in study.StudySpec(search_space=UNIT, retries=2).frozen(experiment())


def test_a_multi_objective_study_stores_its_front_tested_once_each(bars):
    spec = experiment()
    settings = settings_for(
        "nsga2", max_trials=14, result_constraints=[{"metric": "turnover", "max": 40}]
    )
    host = Recording()
    results = execute(bars, spec, settings, host)
    assert results["best"] is None
    assert [o["metric"] for o in results["objectives"]] == ["sharpe", "turnover"]
    assert [o["direction"] for o in results["objectives"]] == ["maximize", "minimize"]
    assert results["objective"]["metric"] == "sharpe"
    front = results["pareto_front"]
    numbers = [m["number"] for m in front["members"]]
    views = [{**r, "feasible": r["feasible"]} for r in sorted(host.rows, key=lambda r: r["number"])]
    assert numbers == pareto.front(views, ["maximize", "minimize"])
    assert front["size"] == len(numbers) == front["evaluated"]
    for member in front["members"]:
        trial = next(r for r in host.rows if r["number"] == member["number"])
        assert member["values"] == trial["objective_values"]
        assert member["selection"] == trial["metrics"]
        assert member["out_of_sample"]["sharpe"] is not None
        assert member["causal"] is True
        assert member["deflated_sharpe"]["status"] == "completed"
    assert results["diagnostics"]["deflated_sharpe"]["status"] == "skipped"
    # One sandbox call per front trial on the full history, after the search.
    assert sum(1 for length, _ in host.calls if length == len(bars)) == len(numbers)
    assert execute(bars, spec, settings, Recording()) == results


def test_a_large_front_is_tested_on_its_first_trials_by_the_first_objective(bars, monkeypatch):
    monkeypatch.setattr(study, "FRONT_TESTED", 2)
    spec = experiment()
    results = execute(bars, spec, settings_for("nsga2", max_trials=16), Recording())
    front = results["pareto_front"]
    assert front["size"] > 2 and front["evaluated"] == 2
    tested = [m for m in front["members"] if m["out_of_sample"] is not None]
    untested = [m for m in front["members"] if m["out_of_sample"] is None]
    assert len(tested) == 2 and untested
    assert min(m["values"][0] for m in tested) >= max(m["values"][0] for m in untested)


# ---------------------------------------------------------------- through the worker


class Sandbox:
    """Counts sandbox calls. While `stop_after` is set, the call after that many waits
    for `release`, then finds its worker has lost the job, as a dead worker would."""

    def __init__(self, monkeypatch):
        self.calls: list[tuple[int, dict]] = []
        self.stop_after: int | None = None
        self.release = threading.Event()
        self.original = study_service.runner.run
        monkeypatch.setattr(study_service.runner, "run", self.run)

    def run(self, code, data, params, control=None):
        self.calls.append((len(data["close"]), dict(params)))
        if self.stop_after is not None and len(self.calls) > self.stop_after:
            self.release.wait(30)
            raise job_control.Stopped("lost")
        return self.original(code, data, params, control=control)


@pytest.mark.parametrize("algorithm", ["tpe", "nsga2", "gp"])
def test_a_study_whose_lease_expires_resumes_from_its_stored_trials(
    client, external, monkeypatch, algorithm
):
    detail = create(client, run=False)
    settings = {
        "algorithm": algorithm,
        "search_space": {
            "fast": {"type": "integer", "low": 5, "high": 40},
            "slow": {"type": "integer", "low": 60, "high": 200, "step": 10},
        },
        "max_trials": 8,
        "seed": 21,
        "parallelism": 1,
        **({"objectives": ["sharpe", "turnover"]} if algorithm == "nsga2" else {}),
        # Trials 3 and 4, stored before the lease expires, are the GP's own proposals.
        **({"startup_trials": 3} if algorithm == "gp" else {}),
    }
    run_id = queue_study(client, detail["id"], **settings)["id"]
    job_id = job_of(run_id).id
    sandbox = Sandbox(monkeypatch)

    # Attempt 1: a worker claims the study, stores trials 0-4, and dies in trial 5.
    sandbox.stop_after = 5
    gone = jobs.claim(engine, "gone-worker", job_id)
    first = threading.Thread(target=experiments._execute, args=(run_id, gone))
    first.start()
    try:
        until(lambda: len(trial_table(client, run_id)["trials"]) == 6, 60, "five trials")
        rows = trial_table(client, run_id)["trials"]
        assert [r["status"] for r in rows] == ["complete"] * 5 + ["running"]
        expire(job_id)
        # Other tests in the suite may leave expired jobs behind: check this one.
        assert jobs.recover(engine)["requeued"] >= 1
        assert job_of(run_id).state == "queued"
    finally:
        sandbox.release.set()
        first.join(30)
    assert not first.is_alive()
    # The lost worker wrote nothing after it lost the job.
    assert [r["status"] for r in trial_table(client, run_id)["trials"]][5] == "running"

    # Attempt 2: another worker resumes. Trials 0-4 are replayed, not run again.
    sandbox.stop_after, sandbox.calls = None, []
    live = worker.Worker(capacity=1, executor=ThreadPoolExecutor(1))
    try:
        assert live.run_job(job_id) is True
    finally:
        live.close()
    resumed = finish(client, run_id)
    assert resumed["job"]["attempts"] == 2
    rows = trial_table(client, run_id)["trials"]
    assert [r["number"] for r in rows] == list(range(8))
    assert [r["attempt"] for r in rows] == [1] * 5 + [2] * 3
    assert rows[5]["history"] == [{"attempt": 1, "outcome": "interrupted"}]
    assert all(r["status"] == "complete" for r in rows)
    assert resumed["provenance"]["study"]["recovery"] == {
        "attempt": 2,
        "replayed": 5,
        "interrupted": [5],
        "diverged_at": None,
    }
    selection_bars = min(length for length, _ in sandbox.calls)
    searched = [params for length, params in sandbox.calls if length == selection_bars]
    assert searched == [r["params"] for r in rows[5:]]

    # The same study, uninterrupted, gives the same results. Another owner runs it: this
    # owner's later study would count the resumed one's trials as earlier trials.
    monkeypatch.setattr(jobs, "MODE", "embedded")
    with TestClient(app) as other:
        twin = create(other, run=False)
        fresh = finish(other, queue_study(other, twin["id"], **settings)["id"])
    assert fresh["results"] == resumed["results"]
    assert fresh["provenance"]["result_sha256"] == resumed["provenance"]["result_sha256"]
    assert "recovery" not in fresh["provenance"]["study"]


def test_a_released_study_reruns_its_cancelled_trials_on_resume(client):
    """A worker that shuts down records its running trials as cancelled and gives the job
    back with its attempt; the next attempt runs those trials again."""
    detail = create(client, run=False)
    done = finish(
        client,
        queue_study(client, detail["id"], algorithm="random", max_trials=4, seed=2)["id"],
    )
    query = (
        select(ResearchTrial)
        .where(ResearchTrial.run_id == done["id"])
        .order_by(ResearchTrial.number)
    )
    with Session(engine) as db:
        rows = db.exec(query).all()
        complete = {r.number: study_service.row_dict(r) for r in rows}
        rows[3].status, rows[3].signals = "cancelled", None
        db.add(rows[3])
        db.commit()
        trials = db.exec(query).all()
    restored, interrupted = study_service.resumable(trials)
    assert sorted(restored) == [0, 1, 2] and interrupted == {3: 1}
    assert restored[0] == complete[0]
    assert set(complete[0]) >= {"params_sha256", "signals", "status", "history", "attempt"}


# ---------------------------------------------------------------- API shape


def test_a_multi_objective_study_through_the_api_and_its_registration(client):
    detail = create(client, run=False)
    done = finish(
        client,
        queue_study(
            client,
            detail["id"],
            algorithm="nsga2",
            objectives=["sharpe", "max_drawdown"],
            search_space={
                "fast": {"type": "integer", "low": 5, "high": 40},
                "slow": {"type": "integer", "low": 60, "high": 200, "step": 10},
            },
            max_trials=8,
            seed=4,
        )["id"],
    )
    results = done["results"]
    assert done["spec"]["study"]["objectives"] == ["sharpe", "max_drawdown"]
    assert results["best"] is None and results["pareto_front"]["members"]
    assert done["summary"]["study"]["objectives"] == ["sharpe", "max_drawdown"]
    assert done["summary"]["study"]["pareto_size"] == results["pareto_front"]["size"]
    rows = trial_table(client, done["id"])["trials"]
    assert all(len(r["objective_values"]) == 2 for r in rows if r["status"] == "complete")
    assert all("signals" not in r for r in rows)
    front = [m["number"] for m in results["pareto_front"]["members"]]

    # A model from a multi-objective study names its trial, from the front.
    refused = register(client, done["id"], status=422, name="MO pick")
    assert "Pareto front" in refused["detail"]
    off = [r["number"] for r in rows if r["status"] == "complete" and r["number"] not in front]
    if off:
        refused = register(client, done["id"], status=409, name="MO off", trial_number=off[0])
        assert "Pareto front" in refused["detail"]
    created = register(client, done["id"], name="MO front", trial_number=front[0])
    report = created["versions"][0]["evaluation"]
    assert report["out_of_sample"]["source"] == "study_test_window"
    member = results["pareto_front"]["members"][0]
    assert report["out_of_sample"]["metrics"] == member["out_of_sample"]
    assert report["look_ahead"]["passed"] is True
    assert report["pareto_front"] == {"size": len(front), "evaluated": len(front)}


def test_a_study_from_before_this_change_still_loads(client):
    """Studies stored before revision 0008 lack the new columns and result keys."""
    detail = create(client, run=False)
    done = finish(client, queue_study(client, detail["id"], algorithm="grid", seed=1)["id"])
    with Session(engine) as db:
        run = db.get(ResearchRun, done["id"])
        old = {k: v for k, v in run.results.items() if k not in ("diagnostics",)}
        old["limits"] = {k: v for k, v in old["limits"].items() if k != "retries"}
        old["failed_trials"] = [
            {k: v for k, v in f.items() if k != "tries"} for f in old["failed_trials"]
        ]
        older = {
            **run.provenance,
            "study": {k: v for k, v in run.provenance["study"].items() if k != "recovery"},
        }
        # An outside write, as revision 0008 left the row: the ORM refuses a finished run.
        db.exec(
            sa_update(ResearchRun)
            .where(ResearchRun.id == run.id)
            .values(results=old, provenance=older)
        )
        for trial in db.exec(select(ResearchTrial).where(ResearchTrial.run_id == run.id)).all():
            trial.objective_values = trial.signals = trial.history = None
            db.add(trial)
        db.commit()
    table = trial_table(client, done["id"])
    assert table["run"]["results"]["best"]["number"] is not None
    assert all(r["history"] == [] and r["objective_values"] is None for r in table["trials"])
    assert client.get(f"{API}/runs/{done['id']}").status_code == 200
    assert client.get(f"{API}/experiments/{detail['id']}").status_code == 200
    created = register(client, done["id"], name="Old study")
    assert created["versions"][0]["evaluation"]["deflated_sharpe"] is None


def test_a_single_objective_study_reports_its_diagnostics_and_registers_them(client):
    detail = create(client, run=False)
    done = finish(
        client, queue_study(client, detail["id"], algorithm="random", seed=5, max_trials=6)["id"]
    )
    found = done["results"]["diagnostics"]
    assert found["deflated_sharpe"]["status"] == "completed"
    assert found["trials"]["prior"] == done["spec"]["prior_trials"]
    report = register(client, done["id"], name="Deflated")["versions"][0]["evaluation"]
    assert report["deflated_sharpe"]["dsr"] == found["deflated_sharpe"]["dsr"]
    assert report["trials"]["deflation_n"] == found["trials"]["total"]


def test_a_finished_studys_running_rows_read_as_interrupted(client):
    detail = create(client, run=False)
    done = finish(client, queue_study(client, detail["id"], max_trials=3)["id"])
    with Session(engine) as db:
        row = db.exec(
            select(ResearchTrial).where(
                ResearchTrial.run_id == done["id"], ResearchTrial.number == 2
            )
        ).one()
        row.status = "running"
        db.add(row)
        db.commit()
    rows = trial_table(client, done["id"])["trials"]
    assert rows[2]["status"] == "interrupted"


STUDY_REFUSED = {
    "too many retries": ({"retries": 4}, "retries"),
    "objectives without nsga2": ({"objectives": ["sharpe", "turnover"]}, "nsga2"),
    "too much parallelism": ({"parallelism": 9}, "parallelism"),
}


@pytest.mark.parametrize("settings, message", STUDY_REFUSED.values(), ids=STUDY_REFUSED)
def test_an_invalid_recovery_or_search_setting_is_refused_with_422(client, settings, message):
    detail = create(client, run=False)
    response = client.post(f"{API}/experiments/{detail['id']}/studies", json=settings)
    assert response.status_code == 422, response.text
    assert message in str(response.json()["detail"])


# ---------------------------------------------------------------- migration


def test_revision_0008_adds_the_recovery_columns_to_earlier_databases(tmp_path):
    script = ScriptDirectory.from_config(migrations.config())
    assert script.get_revision("0008").down_revision == "0007"
    earlier = create_engine(f"sqlite:///{tmp_path / 'earlier.db'}")
    with earlier.begin() as connection:
        command.upgrade(migrations.config(connection), "0007")
    columns = {c["name"] for c in inspect(earlier).get_columns("researchtrial")}
    assert not {"objective_values", "signals", "history"} & columns
    assert initialize(earlier) == "upgraded"
    columns = {c["name"] for c in inspect(earlier).get_columns("researchtrial")}
    assert {"objective_values", "signals", "history"} <= columns
    with earlier.begin() as connection:
        command.downgrade(migrations.config(connection), "0007")
    columns = {c["name"] for c in inspect(earlier).get_columns("researchtrial")}
    assert not {"objective_values", "signals", "history"} & columns
