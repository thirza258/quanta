"""A hyperparameter study: search on validation data, then test the best configuration once.

Windows. The experiment's train/test split (`validation.split`) cuts the bars at
`cut`. Everything from `cut` on is the test window, and the search never reads it:

- **holdout** (the default): the strategy runs on `bars[:cut]` only, and each trial is
  scored on that validation window. For pruning, the window is evaluated in `steps`
  expanding prefixes; the last is the whole window.
- **nested** (when the experiment sets `validation.nested`, labs M6): the gap
  `g = max(embargo, label horizon)` is carved from the end of the validation window,
  and the strategy runs on `bars[:cut - g]` only. M6's inner walk-forward folds split
  those samples, and a trial scores the mean of its metric over the inner validation
  windows, as M6 scores a configuration. Step j covers the first j inner folds.

The sandbox never receives a bar of the test window during the search, so selection
cannot depend on it even for a strategy that is not causal. After the search, the best
trial runs once on the full history, and its metrics on the test window are reported as
out of sample, beside its metrics on the selection window.

Objectives (computed on a window by `metrics.evaluate`, net of the experiment's costs):

| metric | direction | value |
| --- | --- | --- |
| sharpe | maximize | Sharpe ratio |
| sortino | maximize | Sortino ratio |
| max_drawdown | maximize | maximum drawdown, a fraction <= 0: closer to 0 is better |
| turnover | minimize | turnover, times per year |
| cost_adjusted_return | maximize | CAGR with commission and slippage scaled by cost_multiplier |

An undefined value (the Sharpe ratio of a curve that never moved) is never best. In
nested mode a window where the Sharpe or Sortino ratio is undefined scores 0, as in M6.

Result constraints (`{"metric": "turnover", "max": 12}`) are checked on the selection
window's metrics. A trial that breaks one is complete but infeasible: it is never best.
"""

from __future__ import annotations

import hashlib
import math
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, model_validator

from quanta.domain.analytics import strategy_data
from quanta.domain.research import nested as nested_folds
from quanta.domain.research import provenance
from quanta.domain.research.hpo import optimizers
from quanta.domain.research.hpo import space as spaces
from quanta.domain.research.metrics import HEADLINE, evaluate
from quanta.domain.research.pipeline import StrategyFailure
from quanta.domain.research.spec import ExperimentSpec, referenced_parameters
from quanta.domain.research.validation import decay, segment, span, split_point, subset

ALGORITHMS = ("grid", "random", "successive_halving", "tpe", "hyperband")
UNAVAILABLE = {
    "gp": "Gaussian-process Bayesian optimization uses Optuna's GPSampler, which needs "
    "PyTorch. PyTorch is not a Quanta dependency, so it is not offered; use tpe.",
}
OBJECTIVES = {
    "sharpe": ("maximize", "Sharpe ratio"),
    "sortino": ("maximize", "Sortino ratio"),
    "max_drawdown": ("maximize", "Maximum drawdown (a fraction at most 0; closer to 0 is better)"),
    "turnover": ("minimize", "Turnover (times per year)"),
    "cost_adjusted_return": ("maximize", "CAGR after costs scaled by the cost multiplier"),
}
# Metrics whose undefined value means "held cash": scored 0 in nested mode, as in M6.
CASH_IS_ZERO = ("sharpe", "sortino")
MAX_TRIALS = 200
MIN_STEP_BARS = 21
STATUSES = ("complete", "failed", "pruned", "cancelled")
STOPPED_TRIAL = "The study stopped before this trial finished."
OUT_OF_TIME = "The study reached its max_wall_seconds before this trial finished."
# The code a study's result depends on beyond the research engine itself.
SOURCES = ("__init__.py", "optimizers.py", "space.py", "study.py")


def _engine_sha256() -> str:
    hasher = hashlib.sha256(provenance.ENGINE["sha256"].encode() + b"\0")
    for name in SOURCES:
        hasher.update(f"domain/research/hpo/{name}".encode() + b"\0")
        hasher.update((Path(__file__).with_name(name)).read_bytes() + b"\0")
    return hasher.hexdigest()


ENGINE_SHA256 = _engine_sha256()


# ---------------------------------------------------------------- the request


class ResultConstraint(BaseModel):
    """Reject operationally unrealistic results: a bound on a selection-window metric."""

    model_config = ConfigDict(extra="forbid")
    metric: Literal[HEADLINE]  # type: ignore[valid-type]
    min: StrictInt | StrictFloat | None = None
    max: StrictInt | StrictFloat | None = None

    @model_validator(mode="after")
    def bounded(self):
        if self.min is None and self.max is None:
            raise ValueError(f"The constraint on {self.metric} needs `min` or `max`.")
        for value in (self.min, self.max):
            if value is not None and not math.isfinite(value):
                raise ValueError("Constraint bounds must be finite.")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"The constraint on {self.metric} has `min` above `max`.")
        return self

    def violations(self, metrics: dict) -> list[float]:
        """How far each bound is broken; 0 or less when it holds (Optuna's convention)."""
        value = metrics.get(self.metric)
        out = []
        for bound, sign in ((self.min, -1), (self.max, 1)):
            if bound is not None:
                out.append(1.0 if value is None else sign * (value - bound))
        return out


class Halving(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reduction_factor: int = Field(3, ge=2, le=6)
    min_steps: int = Field(1, ge=1, le=12)


class StudySpec(BaseModel):
    """What a study searches, how, and within which limits. Frozen with the study run as
    `run.spec["study"]`, beside the experiment specification and never inside it."""

    model_config = ConfigDict(extra="forbid")
    algorithm: str = "random"
    # Parameter definitions (hpo/space.py). Omitted: the experiment's grid, as categorical
    # parameters in the grid's order.
    search_space: dict[str, spaces.Parameter] | None = None
    constraints: list[str] = Field(default_factory=list, max_length=spaces.MAX_CONSTRAINTS)
    objective: Literal[tuple(OBJECTIVES)] = "sharpe"  # type: ignore[valid-type]
    cost_multiplier: float = Field(1, ge=1, le=10, allow_inf_nan=False)
    result_constraints: list[ResultConstraint] = Field(default_factory=list, max_length=8)
    # auto: nested when the experiment sets validation.nested, otherwise holdout.
    selection: Literal["auto", "holdout", "nested"] = "auto"
    seed: int = Field(0, ge=0, le=2**32 - 1)
    max_trials: int = Field(30, ge=1, le=MAX_TRIALS)
    max_wall_seconds: int = Field(600, ge=5, le=3600)
    # Holdout mode: the validation window is scored in this many expanding steps.
    steps: int = Field(4, ge=1, le=12)
    # TPE and Hyperband: trials asked and evaluated at once. Part of the sequence.
    parallelism: int = Field(1, ge=1, le=8)
    halving: Halving = Field(default_factory=Halving)

    @model_validator(mode="after")
    def coherent(self):
        if self.algorithm in UNAVAILABLE:
            raise ValueError(UNAVAILABLE[self.algorithm])
        if self.algorithm not in ALGORITHMS:
            raise ValueError(f"The algorithm must be one of {', '.join(ALGORITHMS)}.")
        if self.search_space is not None:
            spaces.check(self.search_space)
            spaces.constraints(self.constraints, self.search_space)
        return self

    def space_for(self, spec: ExperimentSpec) -> spaces.Space:
        if self.search_space is not None:
            return self.search_space
        if not spec.strategy.parameters:
            raise ValueError(
                "The experiment's grid has no parameters, so give the study a search_space."
            )
        return spaces.from_grid(spec.strategy.parameters)

    def frozen(self, spec: ExperimentSpec) -> dict:
        """The request with defaults applied and the search space spelled out."""
        data = self.model_dump(mode="json", exclude={"search_space"})
        return {**data, "search_space": spaces.normalized(self.space_for(spec))}

    def mode(self, spec: ExperimentSpec) -> str:
        if self.selection == "auto":
            return "nested" if spec.validation.nested is not None else "holdout"
        return self.selection


def prepare(spec: ExperimentSpec, study: StudySpec) -> tuple[spaces.Space, list]:
    """The search space and parsed constraints; ValueError explains a refusal."""
    space = study.space_for(spec)
    constraints = spaces.constraints(study.constraints, space)
    referenced = referenced_parameters(spec.strategy.code)
    missing = [name for name in referenced if name not in space]
    if missing:
        raise ValueError(
            f"The strategy code reads params['{missing[0]}'], which is not in the search space."
        )
    if study.mode(spec) == "nested" and spec.validation.nested is None:
        raise ValueError(
            "Nested selection needs the experiment's validation.nested settings; set them "
            "or use the holdout selection."
        )
    if study.algorithm == "grid":
        spaces.grid(space, constraints, study.max_trials)
    return space, constraints


# ---------------------------------------------------------------- windows


@dataclass
class Selection:
    """Where a study may look. `data_end` is the bars the sandbox receives; `steps[j]` the
    windows step j + 1 aggregates; `[cut, n)` the test window."""

    mode: str
    cut: int
    n: int
    data_end: int
    steps: list[list[tuple[int, int]]]
    view: dict


def selection(spec: ExperimentSpec, study: StudySpec, bars: list[dict]) -> Selection:
    n = len(bars)
    cut = split_point(n, spec.validation.split)
    if cut is None:
        raise ValueError(
            f"A {spec.validation.split:.0%} split of {n} bars leaves too few validation or "
            "test bars for a study."
        )
    test = {"range": [cut, n], **span(bars, cut, n)}
    if study.mode(spec) == "holdout":
        k = study.steps
        if cut // k < MIN_STEP_BARS:
            raise ValueError(
                f"The validation window of {cut} bars cannot be cut into {k} steps of at "
                f"least {MIN_STEP_BARS} bars; lower steps."
            )
        ends = [round(cut * j / k) for j in range(1, k + 1)]
        return Selection(
            "holdout",
            cut,
            n,
            cut,
            [[(0, end)] for end in ends],
            {
                "mode": "holdout",
                "validation": {"range": [0, cut], **span(bars, 0, cut)},
                "test": test,
                "steps": [[0, end] for end in ends],
            },
        )
    settings = spec.validation.nested
    gap = max(settings.embargo_bars, settings.label_horizon_bars)
    fold = nested_folds.split(0, cut, n, settings.embargo_bars, settings.label_horizon_bars)
    end = fold.train[1]
    inner = nested_folds.inner_folds(0, end, settings)
    if not inner:
        needed = settings.inner_train_bars + nested_folds.MIN_INNER_VALIDATION + gap
        raise ValueError(
            f"Nested selection needs {needed} bars before the test window for one inner "
            f"fold; the validation window has {cut}."
        )
    windows = [f.evaluate for f in inner]
    return Selection(
        "nested",
        cut,
        n,
        end,
        [windows[: j + 1] for j in range(len(windows))],
        {
            "mode": "nested",
            "validation": {"range": [0, end], **span(bars, 0, end)},
            "bars": fold.view("test"),
            "inner": [f.view("validation") for f in inner],
            "embargo_bars": settings.embargo_bars,
            "label_horizon_bars": settings.label_horizon_bars,
            "test": test,
        },
    )


# ---------------------------------------------------------------- objective


class Objective:
    def __init__(self, metric: str, costs, cost_multiplier: float):
        self.metric = metric
        self.direction, self.label = OBJECTIVES[metric]
        self.costs = costs
        self.multiplier = cost_multiplier

    def measure(self, bars, signals, start: int, end: int) -> tuple[float | None, dict]:
        metrics = segment(bars, signals, start, end, self.costs)["metrics"]
        if self.metric != "cost_adjusted_return":
            return metrics.get(self.metric), metrics
        if self.multiplier == 1:
            return metrics.get("cagr"), metrics
        stressed = evaluate(
            bars[start:end],
            signals[start:end],
            self.costs,
            prior_signal=bool(signals[start - 1]) if start > 0 else False,
            commission_bps=self.costs.commission_bps * self.multiplier,
            slippage_bps=self.costs.slippage_bps * self.multiplier,
        )
        return stressed["metrics"].get("cagr"), metrics

    def aggregate(self, values: list[float | None], nested: bool) -> float | None:
        if not nested:
            return values[0]
        if self.metric in CASH_IS_ZERO:
            if all(v is None for v in values):
                return None
            return statistics.fmean(0.0 if v is None else v for v in values)
        defined = [v for v in values if v is not None]
        return statistics.fmean(defined) if defined else None

    def rank(self, value: float | None, number: int) -> tuple:
        """Sort key, best first: defined before undefined, then direction, then number."""
        if value is None:
            return (1, 0.0, number)
        return (0, -value if self.direction == "maximize" else value, number)


# ---------------------------------------------------------------- trials


@dataclass
class Trial:
    number: int
    params: dict
    status: str = "running"
    signals: list | None = None
    error: str | None = None
    value: float | None = None
    intermediate: list = field(default_factory=list)
    metrics: dict | None = None
    feasible: bool | None = None
    violations: list = field(default_factory=list)
    violation_amounts: list = field(default_factory=list)
    wall: float = 0.0
    cpu: float = 0.0
    sandbox_cpu: float | None = None
    windows: dict = field(default_factory=dict)

    @property
    def open(self) -> bool:
        return self.status == "running"

    def view(self) -> dict:
        """The deterministic record of a trial (no timings)."""
        return {
            "number": self.number,
            "params": self.params,
            "params_sha256": spaces.params_sha256(self.params),
            "status": self.status,
            "value": self.value,
            "intermediate": self.intermediate,
            "metrics": self.metrics,
            "feasible": self.feasible,
            "violations": self.violations,
            "error": self.error,
        }


@dataclass
class Hooks:
    """What a study needs from its host.

    - `run_batch(calls)`: run strategy calls `(data, params)` in the sandbox, results in
      order. Each is `{"signals", "arity"}`, `{"error"}` or `{"stopped": reason}`, and may
      carry `usage` (`wall_seconds`, `cpu_seconds`).
    - `record(row)`: persist a finished trial (`Trial.view()` plus timings and seed).
    - `progress(stage, done, total)`: report progress; raises to stop the study.
    - `stop(reason)`: raise the host's stop exception for a stopped sandbox call.
    """

    run_batch: Callable[[list[tuple[dict, dict]]], list[dict]]
    record: Callable[[dict], None]
    progress: Callable[[str, int, int], None]
    stop: Callable[[str], None]
    clock: Callable[[], float] = time.monotonic


class Context:
    """The trials of one study and the operations an optimizer drives them with."""

    def __init__(
        self,
        study: StudySpec,
        window: Selection,
        objective: Objective,
        data,
        bars,
        result_constraints,
        hooks: Hooks,
        has_parameters: bool,
    ):
        self.study = study
        self.window = window
        self.objective = objective
        self.data = data
        self.bars = bars
        self.result_constraints = result_constraints
        self.hooks = hooks
        self.has_parameters = has_parameters
        self.trials: list[Trial] = []
        self.rejected = 0
        self.stopped: str | None = None
        self.started = hooks.clock()
        self.finished = 0
        self.max_trials = study.max_trials
        self.steps = len(window.steps)
        self.direction = objective.direction

    def run(self, optimizer) -> None:
        """Let `optimizer` drive the trials. Whatever stops it (a cancellation, the
        deadline, an error) records the trials it left running as cancelled."""
        try:
            optimizer.run(self)
        except BaseException:
            try:
                self.cancel_open()
            except Exception:
                pass  # the job is no longer ours to write to
            raise

    # ------------------------------------------------------------ budgets

    def budget_left(self) -> int:
        return self.max_trials - len(self.trials)

    def out_of_time(self) -> bool:
        if self.hooks.clock() - self.started >= self.study.max_wall_seconds:
            self.stopped = self.stopped or "max_wall_seconds"
            return True
        return False

    def should_stop(self) -> bool:
        return self.budget_left() <= 0 or self.stopped is not None or self.out_of_time()

    def reject(self) -> None:
        self.rejected += 1

    def rank(self, value, number):
        return self.objective.rank(value, number)

    # ------------------------------------------------------------ trial operations

    def start(self, batch: list[dict]) -> list[Trial]:
        """Run the strategy once per configuration, on the selection bars only."""
        trials = [Trial(len(self.trials) + i, params) for i, params in enumerate(batch)]
        self.trials += trials
        outputs = self.hooks.run_batch([(self.data, params) for params in batch])
        stopped = None
        for trial, output in zip(trials, outputs):
            usage = output.get("usage") or {}
            trial.wall += usage.get("wall_seconds", 0.0)
            if usage.get("cpu_seconds") is not None:
                trial.sandbox_cpu = usage["cpu_seconds"]
                trial.cpu += usage["cpu_seconds"]
            if "stopped" in output:
                stopped = output["stopped"]
            elif "error" in output:
                trial.status, trial.error = "failed", str(output["error"])[:1000]
                self._finish(trial)
            else:
                if self.has_parameters and output.get("arity", 2) < 2:
                    raise StrategyFailure(
                        "strategy(data) ignores the search space. Declare strategy(data, params) "
                        'and read values such as params["fast"].'
                    )
                trial.signals = [bool(s) for s in output["signals"]]
        if stopped is not None:
            self.hooks.stop(stopped)
        return trials

    def advance(self, trial: Trial, step: int) -> float | None:
        """The trial's value over the first `step` steps, computing the ones missing."""
        clock, cpu = self.hooks.clock(), time.thread_time()
        while len(trial.intermediate) < step:
            j = len(trial.intermediate) + 1
            trial.intermediate.append({"step": j, "value": self.step_value(trial, j)})
        trial.wall += self.hooks.clock() - clock
        trial.cpu += time.thread_time() - cpu
        return trial.intermediate[step - 1]["value"]

    def step_value(self, trial: Trial, step: int) -> float | None:
        """The objective over the windows of `step` (1-based), each window computed once."""
        values = []
        for start, end in self.window.steps[step - 1]:
            if (start, end) not in trial.windows:
                trial.windows[(start, end)] = self.objective.measure(
                    self.bars, trial.signals, start, end
                )[0]
            values.append(trial.windows[(start, end)])
        return self.objective.aggregate(values, self.window.mode == "nested")

    def selection_metrics(self, trial: Trial) -> dict:
        """The headline metrics over the whole selection window, for result constraints."""
        metrics = segment(self.bars, trial.signals, 0, self.window.data_end, self.objective.costs)
        return subset(metrics["metrics"])

    def complete(self, trial: Trial) -> None:
        trial.value = self.advance(trial, self.steps)
        clock, cpu = self.hooks.clock(), time.thread_time()
        trial.metrics = self.selection_metrics(trial)
        amounts, broken = [], []
        for constraint in self.result_constraints:
            found = constraint.violations(trial.metrics)
            amounts += found
            if any(a > 0 for a in found):
                broken.append(
                    {
                        "metric": constraint.metric,
                        "min": constraint.min,
                        "max": constraint.max,
                        "value": trial.metrics.get(constraint.metric),
                    }
                )
        trial.violation_amounts = amounts or [0.0]
        trial.violations = broken
        trial.feasible = not broken
        trial.status = "complete"
        trial.wall += self.hooks.clock() - clock
        trial.cpu += time.thread_time() - cpu
        self._finish(trial)

    def prune(self, trial: Trial) -> None:
        trial.status = "pruned"
        self._finish(trial)

    def interrupt(self, trials: list[Trial]) -> None:
        """Trials the wall-time budget stopped before they finished."""
        for trial in trials:
            if trial.open:
                trial.status, trial.error = "cancelled", OUT_OF_TIME
                self._finish(trial)

    def cancel_open(self) -> None:
        for trial in self.trials:
            if trial.open:
                trial.status, trial.error = "cancelled", STOPPED_TRIAL
                self.hooks.record(self._row(trial))

    def _row(self, trial: Trial) -> dict:
        return {
            **trial.view(),
            "seed": self.study.seed,
            "wall_seconds": round(trial.wall, 6),
            "cpu_seconds": round(trial.cpu, 6),
            "sandbox_cpu_seconds": None
            if trial.sandbox_cpu is None
            else round(trial.sandbox_cpu, 6),
        }

    def _finish(self, trial: Trial) -> None:
        trial.signals = trial.signals if trial.status == "complete" else None
        self.hooks.record(self._row(trial))
        self.finished += 1
        self.hooks.progress("search", self.finished, self.max_trials + 1)

    # ------------------------------------------------------------ the outcome

    def best(self) -> Trial | None:
        candidates = [
            t for t in self.trials if t.status == "complete" and t.feasible and t.value is not None
        ]
        if not candidates:
            return None
        return min(candidates, key=lambda t: self.rank(t.value, t.number))

    def counts(self) -> dict:
        counts = {status: sum(1 for t in self.trials if t.status == status) for status in STATUSES}
        return {
            "total": len(self.trials),
            **counts,
            "infeasible": sum(1 for t in self.trials if t.feasible is False),
            "rejected_samples": self.rejected,
        }

    def best_so_far(self) -> list[dict]:
        out, best = [], None
        for trial in sorted(self.trials, key=lambda t: t.number):
            counted = trial.status == "complete" and trial.feasible and trial.value is not None
            if counted and (best is None or self.rank(trial.value, 0) < self.rank(best, 0)):
                best = trial.value
            out.append(
                {
                    "number": trial.number,
                    "status": trial.status,
                    "value": trial.value,
                    "feasible": trial.feasible,
                    "best": best,
                }
            )
        return out


# ---------------------------------------------------------------- the study


def execute(spec: ExperimentSpec, study: StudySpec, bars: list[dict], hooks: Hooks) -> dict:
    """Run a study; the results document is deterministic for a seed and specification
    (unless the wall-time budget stopped it)."""
    space, constraints = prepare(spec, study)
    window = selection(spec, study, bars)
    objective = Objective(study.objective, spec.costs, study.cost_multiplier)
    data = strategy_data(bars[: window.data_end], spec.dataset.params.window)
    ctx = Context(
        study,
        window,
        objective,
        data,
        bars[: window.data_end],
        study.result_constraints,
        hooks,
        bool(space),
    )
    optimizer = optimizers.make(study.algorithm, space, constraints, study.seed, study)
    hooks.progress("search", 0, study.max_trials + 1)
    ctx.run(optimizer)
    best = ctx.best()
    hooks.progress("evaluation", ctx.finished, study.max_trials + 1)
    trials = [t.view() for t in sorted(ctx.trials, key=lambda t: t.number)]
    return {
        "kind": "study",
        "algorithm": study.algorithm,
        "optimizer": {"engine": optimizer.engine, "version": optimizer.version()},
        "objective": {
            "metric": objective.metric,
            "direction": objective.direction,
            "label": objective.label,
            "cost_multiplier": study.cost_multiplier,
        },
        "search_space": spaces.normalized(space),
        "constraints": list(study.constraints),
        "result_constraints": [c.model_dump(mode="json") for c in study.result_constraints],
        "seed": study.seed,
        "limits": {
            "max_trials": study.max_trials,
            "max_wall_seconds": study.max_wall_seconds,
            "parallelism": study.parallelism,
            "steps": ctx.steps,
            **(
                {"halving": study.halving.model_dump()}
                if study.algorithm in ("successive_halving", "hyperband")
                else {}
            ),
        },
        "selection": window.view,
        "dataset": {"bars": len(bars), "start": bars[0]["time"], "end": bars[-1]["time"]},
        "trials": ctx.counts(),
        "stopped": ctx.stopped,
        "failed_trials": [
            {"number": t["number"], "params": t["params"], "error": t["error"]}
            for t in trials
            if t["status"] == "failed"
        ],
        "best": _evaluate_best(ctx, best, spec, bars, hooks),
        "best_so_far": ctx.best_so_far(),
        "importance": optimizers.importance(space, trials, objective.direction),
        "trial_sequence_sha256": provenance.digest(
            [[t["number"], t["params_sha256"], t["status"], t["value"]] for t in trials]
        ),
    }


def _evaluate_best(ctx: Context, best: Trial | None, spec, bars, hooks: Hooks) -> dict | None:
    """Run the best configuration once on the full history; report the test window."""
    if best is None:
        return None
    window = ctx.window
    output = hooks.run_batch([(strategy_data(bars, spec.dataset.params.window), best.params)])[0]
    if "stopped" in output:
        hooks.stop(output["stopped"])
    view = {
        "number": best.number,
        "params": best.params,
        "params_sha256": spaces.params_sha256(best.params),
        "value": best.value,
        "selection": best.metrics,
        "out_of_sample": None,
        "decay": None,
    }
    if "error" in output:
        return {**view, "error": str(output["error"])[:1000]}
    signals = [bool(s) for s in output["signals"]]
    oos = subset(segment(bars, signals, window.cut, window.n, spec.costs)["metrics"])
    return {
        **view,
        "out_of_sample": oos,
        "decay": decay((best.metrics or {}).get("sharpe"), oos.get("sharpe")),
        # The strategy gave the same signals on the selection bars with the test window
        # visible: it did not read ahead (false flags a look-ahead).
        "causal": signals[: window.data_end] == best.signals,
    }
