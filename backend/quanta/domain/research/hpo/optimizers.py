"""Optimizers behind one interface: in-house grid, random and successive halving, and an
Optuna adapter for TPE, Hyperband, NSGA-II (several objectives, labs M14) and Gaussian-
process Bayesian optimization (`gp`, a scikit-learn GP inside an Optuna sampler, labs M15A).

An optimizer proposes configurations and decides which to stop early. It never
evaluates anything itself: the study context (`study.Context`) starts trials (one
sandbox call each), computes their intermediate values step by step, and records how
each ended. So every algorithm sees the same objective, the same validation windows
and the same failure handling, and records trials the same way.

    class Optimizer:
        def run(self, ctx) -> None

The context offers `start(params_list)`, `advance(trial, step)`, `complete(trial)`,
`prune(trial)`, `reject()`, `budget_left()`, `out_of_time()`, `should_stop()` and
`interrupt(trials)`; `ctx.steps` is the number of steps a trial is evaluated over.

Reproducibility. The in-house algorithms draw every proposal from one seeded numpy
Generator before or independently of any result, so their trial sequence never depends
on timing or on how many trials run at once. Optuna's samplers are deterministic for a
fixed seed when trials are told in order; the adapter asks `parallelism` trials at a
time and tells them in trial-number order, so the sequence depends on that frozen
setting, never on the machine. Optuna's storage is in memory: the study's own tables
hold the record.

Resume (labs M14). An optimizer never needs to know that a study resumed: it runs again
from its seed, and the context serves the trials an earlier attempt stored instead of
running them. Every proposal and every result it is told is then what a fresh run would
propose and be told, so the samplers' random state, Hyperband's brackets and successive
halving's rungs all follow the same path. No trial is injected into Optuna.
"""

from __future__ import annotations

import math
import warnings
from abc import ABC, abstractmethod

import numpy as np

from quanta.domain.research.hpo import space as spaces

# Trials started together by the in-house algorithms. Proposals do not depend on results,
# so this only bounds how much work a cancellation or a wall-time stop can cut short.
CHUNK = 8
# Consecutive proposals the constraints may reject before the search stops.
MAX_REJECTIONS = 1000
# Optuna's study name. HyperbandPruner assigns brackets from a hash of the study name and
# trial number, so the name must be fixed for a seed to give the same sequence.
OPTUNA_STUDY = "quanta-study"


class Optimizer(ABC):
    algorithm = ""
    engine = "quanta"

    def __init__(self, space, constraints, seed: int, settings):
        self.space = space
        self.constraints = constraints
        self.seed = seed
        self.settings = settings

    def version(self) -> str | None:
        return None

    @abstractmethod
    def run(self, ctx) -> None: ...

    def _propose(self, rng, ctx) -> dict | None:
        """A random configuration that meets the constraints, or None after
        MAX_REJECTIONS rejections in a row (the search then stops)."""
        for _ in range(MAX_REJECTIONS):
            params = spaces.sample(self.space, rng)
            if all(c.satisfied(params) for c in self.constraints):
                return params
            ctx.reject()
        ctx.stopped = "constraints"
        return None


class GridSearch(Optimizer):
    """Every point of the grid in row-major order. Trial k is grid point k, so ties go to
    the earlier point exactly as the registry's own selection rule does."""

    algorithm = "grid"

    def run(self, ctx) -> None:
        points, skipped = spaces.grid(self.space, self.constraints, ctx.max_trials)
        for _ in range(skipped):
            ctx.reject()
        for start in range(0, len(points), CHUNK):
            if ctx.should_stop():
                return
            for trial in ctx.start(points[start : start + CHUNK]):
                if trial.open:
                    ctx.complete(trial)


class RandomSearch(Optimizer):
    algorithm = "random"

    def run(self, ctx) -> None:
        rng = np.random.default_rng(self.seed)
        while not ctx.should_stop():
            batch = []
            while len(batch) < min(CHUNK, ctx.budget_left()):
                params = self._propose(rng, ctx)
                if params is None:
                    break
                batch.append(params)
            if not batch:
                return
            for trial in ctx.start(batch):
                if trial.open:
                    ctx.complete(trial)
            if ctx.stopped == "constraints":
                return


class SuccessiveHalving(Optimizer):
    """Synchronous successive halving (Jamieson and Talwalkar 2016).

    Draws `max_trials` random configurations, evaluates them all over `min_steps` steps,
    keeps the best ceil(n / reduction_factor), multiplies the steps by the reduction
    factor, and repeats until the survivors are evaluated over every step. Trials dropped
    on the way are pruned. Ranking: a defined value beats an undefined one, then the
    objective's direction, then the earlier trial."""

    algorithm = "successive_halving"

    def run(self, ctx) -> None:
        rng = np.random.default_rng(self.seed)
        proposals = []
        while len(proposals) < ctx.max_trials:
            params = self._propose(rng, ctx)
            if params is None:
                break
            proposals.append(params)
        trials = []
        for start in range(0, len(proposals), CHUNK):
            if ctx.out_of_time():
                break
            trials += ctx.start(proposals[start : start + CHUNK])
        live = [t for t in trials if t.open]
        eta = self.settings.halving.reduction_factor
        rung = min(self.settings.halving.min_steps, ctx.steps)
        while live:
            if ctx.out_of_time():
                ctx.interrupt(live)
                return
            values = {t.number: ctx.advance(t, rung) for t in live}
            if rung >= ctx.steps:
                for trial in live:
                    ctx.complete(trial)
                return
            ranked = sorted(live, key=lambda t: ctx.rank(values[t.number], t.number))
            keep = max(1, math.ceil(len(live) / eta))
            for trial in sorted(ranked[keep:], key=lambda t: t.number):
                ctx.prune(trial)
            live = sorted(ranked[:keep], key=lambda t: t.number)
            rung = min(rung * eta, ctx.steps)


# ---------------------------------------------------------------- Optuna adapter


def _optuna():
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    warnings.filterwarnings("ignore", category=optuna.exceptions.ExperimentalWarning)
    return optuna


def suggest(trial, space) -> dict:
    """Define-by-run: a parameter is suggested only while its condition holds."""
    out: dict = {}
    for name, parameter in space.items():
        if not spaces.active(parameter, out):
            continue
        if parameter.type == "categorical":
            value = trial.suggest_categorical(name, parameter.choices)
        elif parameter.type == "integer":
            value = int(
                trial.suggest_int(
                    name, parameter.low, parameter.high, step=parameter.step or 1, log=parameter.log
                )
            )
        else:
            value = float(
                trial.suggest_float(
                    name, parameter.low, parameter.high, step=parameter.step, log=parameter.log
                )
            )
        out[name] = value
    return out


class OptunaSearch(Optimizer):
    """TPE (`tpe`), random sampling with Hyperband pruning (`hyperband`), NSGA-II over
    several objectives (`nsga2`) or a Gaussian process (`gp`, hpo/gp.py), through Optuna
    with in-memory storage."""

    engine = "optuna"

    def __init__(self, algorithm: str, *args):
        super().__init__(*args)
        self.algorithm = algorithm

    def version(self) -> str:
        return _optuna().__version__

    def _study(self, ctx):
        optuna = _optuna()
        if self.algorithm == "tpe":
            # Result constraints reach TPE through Trial.set_constraint (run below), so it
            # learns to avoid infeasible regions.
            sampler = optuna.samplers.TPESampler(seed=self.seed)
            pruner = optuna.pruners.NopPruner()
        elif self.algorithm == "nsga2":
            # Deb et al. (2002). The first generation is random; later ones breed from the
            # non-dominated, least crowded trials. Result constraints reach it through
            # Trial.set_constraint, as constrained domination: a feasible trial beats an
            # infeasible one, and of two infeasible trials the smaller violation wins.
            # Optuna does not prune multi-objective trials.
            sampler = optuna.samplers.NSGAIISampler(
                seed=self.seed, population_size=self.settings.population()
            )
            pruner = optuna.pruners.NopPruner()
        elif self.algorithm == "gp":
            # Random startup trials, then each trial from a GP fitted to the trials told so
            # far (hpo/gp.py). Parameter constraints filter its candidates; result
            # constraints reach it through Trial.set_constraint, as for TPE. No pruning.
            from quanta.domain.research.hpo import gp

            sampler = gp.GaussianProcessSampler(
                self.space, self.constraints, self.seed, **self.settings.gp_settings()
            )
            pruner = optuna.pruners.NopPruner()
        else:
            # Hyperband as Li et al. define it: random configurations, successive-halving
            # brackets. Pruning decisions use the intermediate values reported so far.
            sampler = optuna.samplers.RandomSampler(seed=self.seed)
            pruner = optuna.pruners.HyperbandPruner(
                min_resource=min(self.settings.halving.min_steps, ctx.steps),
                max_resource=ctx.steps,
                reduction_factor=self.settings.halving.reduction_factor,
            )
        goal = {"directions": ctx.directions} if ctx.multi else {"direction": ctx.direction}
        return optuna, optuna.create_study(
            study_name=OPTUNA_STUDY,
            storage=optuna.storages.InMemoryStorage(),
            sampler=sampler,
            pruner=pruner,
            **goal,
        )

    def run(self, ctx) -> None:
        optuna, study = self._study(ctx)
        state = optuna.trial.TrialState
        rejected = 0
        while not ctx.should_stop():
            asked = []
            while len(asked) < min(self.settings.parallelism, ctx.budget_left()):
                trial = study.ask()
                params = suggest(trial, self.space)
                if not all(c.satisfied(params) for c in self.constraints):
                    study.tell(trial, state=state.FAIL)
                    ctx.reject()
                    rejected += 1
                    if rejected >= MAX_REJECTIONS:
                        ctx.stopped = "constraints"
                        break
                    continue
                rejected = 0
                asked.append((trial, params))
            if not asked:
                return
            for trial, started in zip((t for t, _ in asked), ctx.start([p for _, p in asked])):
                if not started.open:
                    study.tell(trial, state=state.FAIL)
                    continue
                if self._pruned(trial, started, ctx):
                    ctx.prune(started)
                    study.tell(trial, state=state.PRUNED)
                    continue
                ctx.complete(started)
                values = started.values if ctx.multi else [started.value]
                if any(value is None for value in values):
                    # An undefined objective (a Sharpe ratio of a flat curve) teaches the
                    # sampler nothing; the trial is recorded complete with no value.
                    study.tell(trial, state=state.FAIL)
                else:
                    if self.settings.result_constraints:
                        for i, amount in enumerate(started.violation_amounts):
                            trial.set_constraint(f"result_{i}", amount)
                    study.tell(trial, values if ctx.multi else values[0])
            if ctx.stopped == "constraints":
                return

    def _pruned(self, trial, started, ctx) -> bool:
        if self.algorithm != "hyperband":
            return False
        for step in range(1, ctx.steps):
            value = ctx.advance(started, step)
            if value is None:
                continue
            trial.report(value, step)
            if trial.should_prune():
                return True
        return False


class GaussianProcessSearch(OptunaSearch):
    """`gp`: the Optuna adapter with the scikit-learn Gaussian-process sampler."""

    engine = "scikit-learn"

    def __init__(self, *args):
        super().__init__("gp", *args)

    def version(self) -> str:
        """Both libraries: a change in either can change the proposals."""
        import sklearn

        return f"{sklearn.__version__} (optuna {_optuna().__version__})"


def make(algorithm: str, space, constraints, seed: int, settings) -> Optimizer:
    if algorithm == "grid":
        return GridSearch(space, constraints, seed, settings)
    if algorithm == "random":
        return RandomSearch(space, constraints, seed, settings)
    if algorithm == "successive_halving":
        return SuccessiveHalving(space, constraints, seed, settings)
    if algorithm in ("tpe", "hyperband", "nsga2"):
        return OptunaSearch(algorithm, space, constraints, seed, settings)
    if algorithm == "gp":
        return GaussianProcessSearch(space, constraints, seed, settings)
    raise ValueError(f"Unknown algorithm {algorithm!r}.")


# ---------------------------------------------------------------- parameter importance


def importance(space, trials, direction: str) -> dict:
    """Parameter importance by PED-ANOVA (Optuna's PedAnovaImportanceEvaluator).

    It needs numpy only. Optuna's default (fANOVA) and mean-decrease-impurity evaluators
    use scikit-learn; Quanta depends on it since labs M15A (for `gp`), but importance keeps
    PED-ANOVA so the stored results of earlier studies stay the same. Trials of any
    algorithm are replayed into an in-memory Optuna study. Only completed, feasible
    trials with a value count, and only the parameters every one of them has: a
    conditional parameter inactive in some trials is left out."""
    done = [
        t for t in trials if t["status"] == "complete" and t["feasible"] and t["value"] is not None
    ]
    if len(done) < 4:
        return {
            "status": "skipped",
            "reason": "Parameter importance needs at least four completed, feasible trials.",
        }
    names = [n for n in space if all(n in t["params"] for t in done)]
    excluded = [n for n in space if n not in names]
    if not names:
        return {"status": "skipped", "reason": "No parameter is active in every completed trial."}
    try:
        optuna = _optuna()
        distributions = {n: _distribution(optuna, space[n]) for n in names}
        study = optuna.create_study(
            storage=optuna.storages.InMemoryStorage(),
            sampler=optuna.samplers.RandomSampler(seed=0),
            direction=direction,
        )
        study.add_trials(
            [
                optuna.trial.create_trial(
                    params={n: t["params"][n] for n in names},
                    distributions=distributions,
                    value=t["value"],
                )
                for t in done
            ]
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            values = optuna.importance.get_param_importances(
                study, evaluator=optuna.importance.PedAnovaImportanceEvaluator(), params=names
            )
    except Exception as error:  # an evaluator refusal must never fail a study
        return {"status": "skipped", "reason": f"Parameter importance failed: {error}"[:300]}
    return {
        "status": "completed",
        "method": "PED-ANOVA (Optuna)",
        "trials": len(done),
        "values": [{"parameter": n, "importance": round(float(v), 6)} for n, v in values.items()],
        "excluded": excluded,
    }


def _distribution(optuna, parameter):
    d = optuna.distributions
    if parameter.type == "categorical":
        return d.CategoricalDistribution(parameter.choices)
    if parameter.type == "integer":
        return d.IntDistribution(
            parameter.low, parameter.high, log=parameter.log, step=parameter.step or 1
        )
    return d.FloatDistribution(
        parameter.low, parameter.high, log=parameter.log, step=parameter.step
    )
