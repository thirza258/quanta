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
| prediction_error | minimize | directional error rate: the share of bars whose signal (long or cash) missed the sign of the next close-to-close return (labs M18A) |
| transaction_costs | minimize | commission and slippage paid, in bps of average equity a year (labs M18A) |

Both labs M18A objectives are computed by `domain/research/evaluation.py`, the functions
the run comparison uses, so a study and a comparison agree on a window. Costs as bps of
traded notional would rank nothing: with fixed per-fill costs every fill pays about
commission + slippage of its notional, whatever the strategy (`evaluation.costs`).

An undefined value (the Sharpe ratio of a curve that never moved) is never best. In
nested mode a window where the Sharpe or Sortino ratio is undefined scores 0, as in M6.

Result constraints (`{"metric": "turnover", "max": 12}`) are checked on the selection
window's metrics. A trial that breaks one is complete but infeasible: it is never best.

Labs M14 adds:

- **Several objectives** (`algorithm: "nsga2"`, `objectives: [...]`, two or three). NSGA-II
  searches them at once; there is no single best trial, but a Pareto front of complete,
  feasible trials (hpo/pareto.py). Each front trial, up to FRONT_TESTED of them, is run
  once on the test window.
- **Retries.** A failed sandbox call is run again, under the same trial number and before
  the optimizer sees the outcome, up to `retries` times (default 1, at most 3). A
  strategy that raises for some parameters raises again: the retry only spends a call.
- **Resume** (`Resume`). A study whose job is re-queued runs the optimizer again from the
  same seed. A trial an earlier attempt stored is served from its row (its packed
  signals, or its error) instead of the sandbox, so the optimizer is told exactly what a
  fresh run would tell it and proposes the same next trials. Only the trials that never
  finished run again.
- **Diagnostics over the study.** The deflated Sharpe ratio of the best trial (of each
  front trial when there are several objectives) and the probability of backtest
  overfitting across the trials, both on the selection window, with every distinct
  configuration that completed or failed counted as a trial.

Labs M15A adds `algorithm: "gp"`: Gaussian-process Bayesian optimization with a selectable
acquisition function (`acquisition`: ei, ucb or pi, with `xi` or `kappa`) after
`startup_trials` random trials (hpo/gp.py). It searches one objective.
"""

from __future__ import annotations

import base64
import hashlib
import math
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, model_validator

from quanta.domain.analytics import strategy_data
from quanta.domain.research import diagnostics as overfitting
from quanta.domain.research import evaluation, provenance
from quanta.domain.research import nested as nested_folds
from quanta.domain.research.hpo import gp, optimizers, pareto
from quanta.domain.research.hpo import space as spaces
from quanta.domain.research.metrics import HEADLINE, evaluate, per_period_sharpe
from quanta.domain.research.pipeline import StrategyFailure
from quanta.domain.research.spec import ExperimentSpec, referenced_parameters
from quanta.domain.research.validation import decay, segment, span, split_point, subset

ALGORITHMS = ("grid", "random", "successive_halving", "tpe", "hyperband", "nsga2", "gp")
# Settings of the gp algorithm only (labs M15A).
GP_SETTINGS = ("acquisition", "xi", "kappa", "startup_trials")
OBJECTIVES = {
    "sharpe": ("maximize", "Sharpe ratio"),
    "sortino": ("maximize", "Sortino ratio"),
    "max_drawdown": ("maximize", "Maximum drawdown (a fraction at most 0; closer to 0 is better)"),
    "turnover": ("minimize", "Turnover (times per year)"),
    "cost_adjusted_return": ("maximize", "CAGR after costs scaled by the cost multiplier"),
    "prediction_error": (
        "minimize",
        "Directional error rate (signal against the next close-to-close return)",
    ),
    "transaction_costs": (
        "minimize",
        "Transaction costs paid (bps of average equity a year)",
    ),
}
# Metrics whose undefined value means "held cash": scored 0 in nested mode, as in M6.
CASH_IS_ZERO = ("sharpe", "sortino")
MAX_TRIALS = 200
MIN_STEP_BARS = 21
STATUSES = ("complete", "failed", "pruned", "cancelled")
STOPPED_TRIAL = "The study stopped before this trial finished."
OUT_OF_TIME = "The study reached its max_wall_seconds before this trial finished."
# Retries of a failed sandbox call (labs M14): the default and the cap.
DEFAULT_RETRIES = 1
MAX_RETRIES = 3
# NSGA-II searches two or three objectives.
MIN_OBJECTIVES, MAX_OBJECTIVES = 2, 3
# Pareto-front trials run on the test window, best first by the first objective.
FRONT_TESTED = 16
# Trials that count toward the deflated Sharpe ratio's N: the search saw their result
# (services.experiments.COUNTED_TRIALS counts the same ones for later runs).
COUNTED = ("complete", "failed")
# The code a study's result depends on beyond the research engine itself.
SOURCES = ("__init__.py", "gp.py", "optimizers.py", "pareto.py", "space.py", "study.py")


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
    # TPE, Hyperband, NSGA-II and GP: trials asked and evaluated at once. Part of the
    # sequence.
    parallelism: int = Field(1, ge=1, le=8)
    halving: Halving = Field(default_factory=Halving)
    # NSGA-II (labs M14): two or three objectives searched at once; `objective` is the
    # first. Directions come from OBJECTIVES, never from the request.
    objectives: list[Literal[tuple(OBJECTIVES)]] | None = None  # type: ignore[valid-type]
    # NSGA-II: trials per generation. Omitted: a fifth of max_trials, from 4 to 50.
    population_size: int | None = Field(None, ge=4, le=100)
    # A failed sandbox call runs again, under the same trial number, up to this many times.
    retries: int = Field(DEFAULT_RETRIES, ge=0, le=MAX_RETRIES)
    # Gaussian-process search (labs M15A, hpo/gp.py): the acquisition function, its
    # parameter (`xi` for ei and pi, in standard deviations of the observed values;
    # `kappa` for ucb) and the random trials before the model is used. Omitted: ei with xi
    # 0.01 (kappa 1.96 for ucb), and a third of max_trials, from 2 to 10.
    acquisition: Literal[tuple(gp.ACQUISITIONS)] | None = None  # type: ignore[valid-type]
    xi: float | None = Field(None, ge=0, le=gp.MAX_XI, allow_inf_nan=False)
    kappa: float | None = Field(None, ge=0, le=gp.MAX_KAPPA, allow_inf_nan=False)
    startup_trials: int | None = Field(None, ge=gp.MIN_STARTUP, le=gp.MAX_STARTUP)

    @model_validator(mode="after")
    def coherent(self):
        if self.algorithm not in ALGORITHMS:
            raise ValueError(f"The algorithm must be one of {', '.join(ALGORITHMS)}.")
        if self.algorithm == "gp":
            if self.objectives is not None:
                raise ValueError(
                    "The gp algorithm searches one objective; several objectives need the "
                    "nsga2 algorithm (NSGA-II)."
                )
            ucb = self.acquisition == "ucb"
            if self.kappa is not None and not ucb:
                raise ValueError("`kappa` applies to the ucb acquisition only.")
            if self.xi is not None and ucb:
                raise ValueError("`xi` applies to the ei and pi acquisitions only.")
        else:
            for key in GP_SETTINGS:
                if getattr(self, key) is not None:
                    raise ValueError(f"`{key}` applies to the gp algorithm only.")
        if self.objectives is not None:
            if self.algorithm != "nsga2":
                raise ValueError("Several objectives need the nsga2 algorithm (NSGA-II).")
            if len(set(self.objectives)) != len(self.objectives):
                raise ValueError("The objectives must be distinct.")
            if not MIN_OBJECTIVES <= len(self.objectives) <= MAX_OBJECTIVES:
                raise ValueError("NSGA-II searches two or three objectives.")
            if "objective" in self.model_fields_set and self.objective != self.objectives[0]:
                raise ValueError("`objective` must be the first of `objectives`, or omitted.")
            self.objective = self.objectives[0]
        elif self.algorithm == "nsga2":
            raise ValueError(
                "NSGA-II searches two or three objectives: give `objectives`, such as "
                '["sharpe", "turnover"].'
            )
        if self.population_size is not None and self.algorithm != "nsga2":
            raise ValueError("`population_size` applies to the nsga2 algorithm only.")
        if self.search_space is not None:
            spaces.check(self.search_space)
            spaces.constraints(self.constraints, self.search_space)
        return self

    def metrics(self) -> list[str]:
        """The objectives searched, the first being `objective`."""
        return list(self.objectives) if self.objectives else [self.objective]

    def population(self) -> int:
        """NSGA-II's generation size. Its first generation is random, so the default keeps
        about five generations inside the trial budget."""
        if self.population_size is not None:
            return self.population_size
        return max(4, min(50, self.max_trials // 5))

    def gp_settings(self) -> dict:
        """The gp algorithm's settings with defaults applied, as frozen: the acquisition,
        its own parameter only, and the startup trials."""
        acquisition = self.acquisition or gp.DEFAULT_ACQUISITION
        out: dict = {"acquisition": acquisition}
        if acquisition == "ucb":
            out["kappa"] = gp.DEFAULT_KAPPA if self.kappa is None else self.kappa
        else:
            out["xi"] = gp.DEFAULT_XI if self.xi is None else self.xi
        out["startup_trials"] = (
            gp.default_startup(self.max_trials)
            if self.startup_trials is None
            else self.startup_trials
        )
        return out

    def space_for(self, spec: ExperimentSpec) -> spaces.Space:
        if self.search_space is not None:
            return self.search_space
        if not spec.strategy.parameters:
            raise ValueError(
                "The experiment's grid has no parameters, so give the study a search_space."
            )
        return spaces.from_grid(spec.strategy.parameters)

    def frozen(self, spec: ExperimentSpec) -> dict:
        """The request with defaults applied and the search space spelled out.

        Settings added in labs M14 and M15A are frozen only when they apply or differ from
        their default, so a study of another algorithm keeps the shape, and the digest, it
        had."""
        data = self.model_dump(mode="json", exclude={"search_space"})
        for key in ("objectives", "population_size", *GP_SETTINGS):
            if data[key] is None:
                del data[key]
        if self.algorithm == "nsga2":
            data["population_size"] = self.population()
        if self.algorithm == "gp":
            data.update(self.gp_settings())
        if data["retries"] == DEFAULT_RETRIES:
            del data["retries"]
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
        found = segment(bars, signals, start, end, self.costs)
        metrics = found["metrics"]
        if self.metric == "prediction_error":
            closes = [bar["close"] for bar in bars[start:end]]
            return evaluation.prediction_error(signals[start:end], closes), metrics
        if self.metric == "transaction_costs":
            paid = evaluation.costs(found["result"], bars[start:end], self.costs.capital)
            return paid["bps_per_year"], metrics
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

    def view(self) -> dict:
        return {"metric": self.metric, "direction": self.direction, "label": self.label}


# ---------------------------------------------------------------- stored signals


def pack_signals(signals) -> dict:
    """A trial's signals as a small JSON record: one bit per bar, base64."""
    bits = np.packbits(np.asarray(signals, dtype=bool))
    return {"bars": len(signals), "bits": base64.b64encode(bits.tobytes()).decode("ascii")}


def unpack_signals(packed: dict | None) -> list[bool] | None:
    if not packed:
        return None
    raw = np.frombuffer(base64.b64decode(packed["bits"]), dtype=np.uint8)
    return [bool(v) for v in np.unpackbits(raw, count=packed["bars"])]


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
    # Labs M14: one value per objective (several objectives only), the daily returns on
    # the selection window (for the diagnostics), failed tries and interruptions, and the
    # stored row a resumed study replayed this trial from.
    values: list | None = None
    returns: object = None
    history: list = field(default_factory=list)
    restored: dict | None = None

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
            "objective_values": self.values,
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
    - `begin(rows)` (optional): the trials about to run, as `running` rows, so a host that
      dies leaves a trace of them.
    - `discard(number)` (optional): drop the stored trials from `number` on; a resumed
      study's proposals no longer match them.
    - `attempt`: the job attempt running the study, for the trials' history.
    """

    run_batch: Callable[[list[tuple[dict, dict]]], list[dict]]
    record: Callable[[dict], None]
    progress: Callable[[str, int, int], None]
    stop: Callable[[str], None]
    clock: Callable[[], float] = time.monotonic
    begin: Callable[[list[dict]], None] | None = None
    discard: Callable[[int], None] | None = None
    attempt: int = 1


@dataclass
class Resume:
    """What earlier attempts of a re-queued study stored (labs M14).

    `trials` maps a trial number to its stored row (complete, failed or pruned). A row is
    replayed when the optimizer proposes the same parameters under the same number: the
    sandbox is not called, its stored signals (or its error) stand in for the call, and
    the row is not written again. `interrupted` maps the numbers of trials an earlier
    attempt left running (or cancelled when its worker shut down) to that attempt; they
    run again. The study fills in `replayed` and `diverged_at`, the first number whose
    stored parameters differed from the new proposal: the rows from there on are dropped.
    """

    trials: dict[int, dict] = field(default_factory=dict)
    interrupted: dict[int, int] = field(default_factory=dict)
    replayed: list[int] = field(default_factory=list)
    diverged_at: int | None = None

    def view(self) -> dict:
        return {
            "replayed": len(self.replayed),
            "interrupted": sorted(self.interrupted),
            "diverged_at": self.diverged_at,
        }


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
        resume: Resume | None = None,
    ):
        self.study = study
        self.window = window
        self.objective = objective
        # The first objective drives pruning, ranking and `value`; NSGA-II also gets the
        # others, measured the same way on the same windows.
        self.objectives = [objective] + [
            Objective(metric, objective.costs, objective.multiplier)
            for metric in study.metrics()[1:]
        ]
        self.directions = [o.direction for o in self.objectives]
        self.multi = len(self.objectives) > 1
        self.resume = resume if resume is not None else Resume()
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
        """Run the strategy once per configuration, on the selection bars only.

        A trial a resumed study stored is replayed instead (`_replay`). A failed call is
        retried up to `retries` times before the trial is recorded failed, so the
        optimizer only ever sees the last outcome."""
        trials = [Trial(len(self.trials) + i, params) for i, params in enumerate(batch)]
        self.trials += trials
        pending = [trial for trial in trials if not self._replay(trial)]
        if pending and self.hooks.begin is not None:
            self.hooks.begin([self._row(trial) for trial in pending])
        stopped, tries = None, 0
        while pending:
            outputs = self.hooks.run_batch([(self.data, trial.params) for trial in pending])
            again = []
            for trial, output in zip(pending, outputs):
                usage = output.get("usage") or {}
                trial.wall += usage.get("wall_seconds", 0.0)
                if usage.get("cpu_seconds") is not None:
                    trial.sandbox_cpu = (trial.sandbox_cpu or 0.0) + usage["cpu_seconds"]
                    trial.cpu += usage["cpu_seconds"]
                if "stopped" in output:
                    stopped = output["stopped"]
                elif "error" in output:
                    error = str(output["error"])[:1000]
                    trial.history.append(
                        {"attempt": self.hooks.attempt, "outcome": "failed", "error": error}
                    )
                    if tries < self.study.retries:
                        again.append(trial)
                    else:
                        trial.status, trial.error = "failed", error
                        self._finish(trial)
                else:
                    if self.has_parameters and output.get("arity", 2) < 2:
                        raise StrategyFailure(
                            "strategy(data) ignores the search space. Declare strategy(data, "
                            'params) and read values such as params["fast"].'
                        )
                    trial.signals = [bool(s) for s in output["signals"]]
            if stopped is not None:
                break
            pending, tries = again, tries + 1
        if stopped is not None:
            self.hooks.stop(stopped)
        return trials

    def _replay(self, trial: Trial) -> bool:
        """Serve a trial from the row an earlier attempt stored; False to run it."""
        resume = self.resume
        stored = resume.trials.get(trial.number)
        if stored is not None and stored["params_sha256"] != spaces.params_sha256(trial.params):
            # The optimizer proposed something else (the code or a library changed between
            # attempts): nothing stored from here on describes this search.
            resume.diverged_at = trial.number
            resume.trials = {n: r for n, r in resume.trials.items() if n < trial.number}
            resume.interrupted = {n: a for n, a in resume.interrupted.items() if n < trial.number}
            if self.hooks.discard is not None:
                self.hooks.discard(trial.number)
            stored = None
        if stored is None:
            if trial.number in resume.interrupted:
                trial.history.append(
                    {"attempt": resume.interrupted[trial.number], "outcome": "interrupted"}
                )
            return False
        if stored["status"] == "failed":
            trial.history = list(stored.get("history") or [])
            trial.status, trial.error, trial.restored = "failed", stored["error"], stored
            resume.replayed.append(trial.number)
            self._finish(trial)
            return True
        signals = unpack_signals(stored.get("signals"))
        if signals is None or len(signals) != len(self.data["close"]):
            return False  # stored before revision 0008, or for other data: run it again
        trial.signals, trial.restored = signals, stored
        trial.history = list(stored.get("history") or [])
        resume.replayed.append(trial.number)
        return True

    def advance(self, trial: Trial, step: int) -> float | None:
        """The trial's value over the first `step` steps, computing the ones missing."""
        clock, cpu = self.hooks.clock(), time.thread_time()
        while len(trial.intermediate) < step:
            j = len(trial.intermediate) + 1
            trial.intermediate.append({"step": j, "value": self.step_value(trial, j)})
        trial.wall += self.hooks.clock() - clock
        trial.cpu += time.thread_time() - cpu
        return trial.intermediate[step - 1]["value"]

    def step_value(self, trial: Trial, step: int, index: int = 0) -> float | None:
        """Objective `index` over the windows of `step` (1-based), each window computed
        once."""
        objective = self.objectives[index]
        values = []
        for start, end in self.window.steps[step - 1]:
            key = (index, start, end)
            if key not in trial.windows:
                trial.windows[key] = objective.measure(self.bars, trial.signals, start, end)[0]
            values.append(trial.windows[key])
        return objective.aggregate(values, self.window.mode == "nested")

    def selection_metrics(self, trial: Trial) -> dict:
        """The headline metrics over the whole selection window, for result constraints.
        Keeps the trial's daily returns there for the study's diagnostics."""
        found = segment(self.bars, trial.signals, 0, self.window.data_end, self.objective.costs)
        trial.returns = found["returns"]
        return subset(found["metrics"])

    def complete(self, trial: Trial) -> None:
        trial.value = self.advance(trial, self.steps)
        clock, cpu = self.hooks.clock(), time.thread_time()
        if self.multi:
            trial.values = [trial.value] + [
                self.step_value(trial, self.steps, i) for i in range(1, len(self.objectives))
            ]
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
        """Record the trials still running as cancelled. A replayed trial keeps its row."""
        for trial in self.trials:
            if trial.open:
                trial.status, trial.error = "cancelled", STOPPED_TRIAL
                if trial.restored is None:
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
            "signals": None if trial.signals is None else pack_signals(trial.signals),
            "history": list(trial.history),
        }

    def _finish(self, trial: Trial) -> None:
        row = self._row(trial)
        trial.signals = trial.signals if trial.status == "complete" else None
        # A replayed trial that ended as it was stored is not written again.
        if trial.restored is None or trial.restored["status"] != trial.status:
            self.hooks.record(row)
        self.finished += 1
        self.hooks.progress("search", self.finished, self.max_trials + 1)

    # ------------------------------------------------------------ the outcome

    def best(self) -> Trial | None:
        """The best trial of a single-objective study; several objectives have a front."""
        if self.multi:
            return None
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

    def front(self) -> list[Trial]:
        """The trials on the Pareto front (several objectives), in trial order."""
        numbers = set(pareto.front([t.view() for t in self.trials], self.directions))
        return [t for t in self.trials if t.number in numbers]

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


def execute(
    spec: ExperimentSpec,
    study: StudySpec,
    bars: list[dict],
    hooks: Hooks,
    resume: Resume | None = None,
    prior_trials: int = 0,
) -> dict:
    """Run a study; the results document is deterministic for a seed and specification
    (unless the wall-time budget stopped it), and the same when `resume` replays stored
    trials. `prior_trials` is the frozen count of this strategy's earlier trials, for the
    deflated Sharpe ratio's N."""
    space, constraints = prepare(spec, study)
    window = selection(spec, study, bars)
    objective = Objective(study.objective, spec.costs, study.cost_multiplier)
    data = strategy_data(bars[: window.data_end], spec.dataset.params.window, spec.features)
    ctx = Context(
        study,
        window,
        objective,
        data,
        bars[: window.data_end],
        study.result_constraints,
        hooks,
        bool(space),
        resume,
    )
    optimizer = optimizers.make(study.algorithm, space, constraints, study.seed, study)
    hooks.progress("search", 0, study.max_trials + 1)
    ctx.run(optimizer)
    best = ctx.best()
    hooks.progress("evaluation", ctx.finished, study.max_trials + 1)
    trials = [t.view() for t in sorted(ctx.trials, key=lambda t: t.number)]
    counted, sharpes = _counted(ctx)
    total = prior_trials + len(counted)
    results = {
        "kind": "study",
        "algorithm": study.algorithm,
        "optimizer": {"engine": optimizer.engine, "version": optimizer.version()},
        "objective": {**objective.view(), "cost_multiplier": study.cost_multiplier},
    }
    if ctx.multi:
        results["objectives"] = [o.view() for o in ctx.objectives]
    results.update(
        {
            "search_space": spaces.normalized(space),
            "constraints": list(study.constraints),
            "result_constraints": [c.model_dump(mode="json") for c in study.result_constraints],
            "seed": study.seed,
            "limits": {
                "max_trials": study.max_trials,
                "max_wall_seconds": study.max_wall_seconds,
                "parallelism": study.parallelism,
                "steps": ctx.steps,
                "retries": study.retries,
                **(
                    {"halving": study.halving.model_dump()}
                    if study.algorithm in ("successive_halving", "hyperband")
                    else {}
                ),
                **({"population_size": study.population()} if study.algorithm == "nsga2" else {}),
                **({"gp": study.gp_settings()} if study.algorithm == "gp" else {}),
            },
            "selection": window.view,
            "dataset": {"bars": len(bars), "start": bars[0]["time"], "end": bars[-1]["time"]},
            "trials": ctx.counts(),
            "stopped": ctx.stopped,
            "failed_trials": [
                {
                    "number": t.number,
                    "params": t.params,
                    "error": t.error,
                    "tries": sum(1 for h in t.history if h["outcome"] == "failed"),
                }
                for t in sorted(ctx.trials, key=lambda t: t.number)
                if t.status == "failed"
            ],
            "best": _evaluate_best(ctx, best, spec, bars, hooks),
        }
    )
    if ctx.multi:
        results["pareto_front"] = _evaluate_front(ctx, spec, bars, hooks, sharpes, total)
    results.update(
        {
            "best_so_far": ctx.best_so_far(),
            "importance": optimizers.importance(space, trials, objective.direction),
            "diagnostics": _diagnostics(ctx, best, counted, sharpes, prior_trials),
            "trial_sequence_sha256": provenance.digest(
                [
                    [t["number"], t["params_sha256"], t["status"], t["value"]]
                    + ([t["objective_values"]] if ctx.multi else [])
                    for t in trials
                ]
            ),
        }
    )
    return results


# ---------------------------------------------------------------- the test window


def _full_history(spec, bars, params_list, hooks: Hooks) -> list[dict]:
    if not params_list:
        return []
    data = strategy_data(bars, spec.dataset.params.window, spec.features)
    outputs = hooks.run_batch([(data, params) for params in params_list])
    for output in outputs:
        if "stopped" in output:
            hooks.stop(output["stopped"])
    return outputs


def _tested(ctx: Context, trial: Trial, output: dict, spec, bars) -> dict:
    """A trial's metrics on the test window, from its run on the full history."""
    if "error" in output:
        return {"out_of_sample": None, "decay": None, "error": str(output["error"])[:1000]}
    window = ctx.window
    signals = [bool(s) for s in output["signals"]]
    oos = subset(segment(bars, signals, window.cut, window.n, spec.costs)["metrics"])
    return {
        "out_of_sample": oos,
        "decay": decay((trial.metrics or {}).get("sharpe"), oos.get("sharpe")),
        # The strategy gave the same signals on the selection bars with the test window
        # visible: it did not read ahead (false flags a look-ahead).
        "causal": signals[: window.data_end] == trial.signals,
        # Labs M18A: drawdown duration, costs paid and directional prediction on the
        # selection window (the signals the search saw) and on the test window.
        "evaluation": evaluation.tested(
            bars, trial.signals, window.data_end, signals, window.cut, spec.costs
        ),
    }


def _evaluate_best(ctx: Context, best: Trial | None, spec, bars, hooks: Hooks) -> dict | None:
    """Run the best configuration once on the full history; report the test window."""
    if best is None:
        return None
    [output] = _full_history(spec, bars, [best.params], hooks)
    view = {
        "number": best.number,
        "params": best.params,
        "params_sha256": spaces.params_sha256(best.params),
        "value": best.value,
        "selection": best.metrics,
        "out_of_sample": None,
        "decay": None,
    }
    tested = _tested(ctx, best, output, spec, bars)
    if "error" in tested:
        return {**view, "error": tested["error"]}
    return {**view, **tested}


def _evaluate_front(ctx: Context, spec, bars, hooks: Hooks, sharpes, total: int) -> dict:
    """The Pareto front, each trial run once on the full history (labs M14).

    At most FRONT_TESTED trials are tested, the best by the first objective first. Every
    front trial is shown its test-window result, so choosing among them by it would be
    selection on the test window: the front is chosen on validation values alone."""
    members = ctx.front()
    ranked = sorted(members, key=lambda t: ctx.rank(t.value, t.number))[:FRONT_TESTED]
    outputs = dict(
        zip(
            [t.number for t in ranked],
            _full_history(spec, bars, [t.params for t in ranked], hooks),
        )
    )
    views = []
    for trial in members:
        view = {
            "number": trial.number,
            "params": trial.params,
            "params_sha256": spaces.params_sha256(trial.params),
            "values": trial.values,
            "selection": trial.metrics,
            "out_of_sample": None,
            "decay": None,
            "causal": None,
            "deflated_sharpe": _deflated(trial, sharpes, total),
        }
        if trial.number in outputs:
            view.update(_tested(ctx, trial, outputs[trial.number], spec, bars))
        views.append(view)
    return {"size": len(members), "evaluated": len(ranked), "members": views}


# ---------------------------------------------------------------- diagnostics


def _counted(ctx: Context) -> tuple[dict, list]:
    """The distinct configurations that count as trials (complete or failed), the earliest
    trial of each, and the per-period Sharpe ratios of the complete ones."""
    counted: dict[str, Trial] = {}
    for trial in sorted(ctx.trials, key=lambda t: t.number):
        if trial.status in COUNTED:
            counted.setdefault(spaces.params_sha256(trial.params), trial)
    sharpes = [
        per_period_sharpe(t.returns)
        for t in counted.values()
        if t.status == "complete" and t.returns is not None
    ]
    return counted, sharpes


def _deflated(trial: Trial, sharpes: list, total: int) -> dict:
    if trial.returns is None:
        return {"status": "skipped", "reason": "The trial's returns were not kept."}
    return overfitting.deflated_sharpe(trial.returns, sharpes, total)


def _diagnostics(ctx: Context, best: Trial | None, counted: dict, sharpes, prior: int) -> dict:
    """Multiple-testing diagnostics over the study's own trials, on the selection window.

    - The deflated Sharpe ratio (Bailey and López de Prado 2014) of the best trial, with
      N the distinct configurations that completed or failed plus the strategy's earlier
      trials frozen with the run, and the spread of Sharpe ratios from the complete ones.
    - The probability of backtest overfitting by CSCV (Bailey et al. 2017) over the
      complete configurations' daily returns.
    Pruned and cancelled trials do not count: the search never saw their full result."""
    total = prior + len(counted)
    complete = [t for t in counted.values() if t.status == "complete"]
    if ctx.multi:
        deflated = {
            "status": "skipped",
            "reason": "A multi-objective study has no single best trial; each Pareto-front "
            "trial carries its own deflated Sharpe ratio.",
        }
    elif best is None:
        deflated = {"status": "skipped", "reason": "The study has no best trial."}
    else:
        deflated = _deflated(best, sharpes, total)
    if any(t.returns is None for t in complete):
        pbo = {"status": "skipped", "reason": "The trials' returns were not kept."}
    elif not complete:
        pbo = {"status": "skipped", "reason": "No trial completed."}
    else:
        pbo = overfitting.probability_of_overfitting(np.column_stack([t.returns for t in complete]))
    return {
        "trials": {"study": len(counted), "prior": prior, "total": total},
        "deflated_sharpe": deflated,
        "pbo": pbo,
    }
