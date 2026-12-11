"""Gaussian-process Bayesian optimization with selectable acquisition functions (labs M15A).

`GaussianProcessSampler` is an Optuna sampler: the Optuna adapter (`optimizers.OptunaSearch`)
asks it for each trial and tells it each result, as for TPE, so parallel asks, parameter
constraints, result constraints and failed trials go through the same path.

The method:

1. **Startup.** Until `startup_trials` trials have completed with a value (and at least one
   is feasible), proposals are random: Optuna's `RandomSampler(seed)`, parameter by
   parameter, as TPE starts.
2. **Inputs.** Each configuration becomes a point of [0, 1]^d. An integer or float takes
   one coordinate, (x - low) / (high - low), or the same on log x for a log-scale
   parameter. A categorical parameter takes one coordinate per choice (one-hot). A
   parameter with a single value takes none. An inactive conditional parameter sits in the
   middle of its range (numbers) or has every one-hot coordinate at 0 (choices).
3. **Targets.** The objective is multiplied by -1 when it is minimized, so the model always
   maximizes, then standardized (mean 0, standard deviation 1). A complete trial that breaks
   a result constraint, and a failed trial (its strategy raised, or its objective is
   undefined), are told the worst value observed, so the search moves away from them. A
   sample that broke a parameter constraint was never a trial, and is left out.
4. **Model.** scikit-learn's `GaussianProcessRegressor` with the kernel
   `ConstantKernel * Matern(nu=2.5, one length scale per coordinate) + WhiteKernel`. Its
   hyperparameters maximise the log marginal likelihood by L-BFGS-B from the default start
   and FIT_RESTARTS seeded random starts. Predictions use the latent function (the white
   noise is left out of the predictive standard deviation).
5. **Pending trials.** Trials asked but not yet told (`parallelism` above 1) are added to the
   model at its own predicted mean, with the fitted hyperparameters (the "kriging believer"
   of Ginsbourger, Le Riche and Carraro 2010). This shrinks the uncertainty there, so the
   next ask of the batch looks elsewhere.
6. **Proposal.** CANDIDATES configurations are drawn from the search space with a numpy
   Generator seeded by (seed, trial number). Those that break a parameter constraint or
   repeat a configuration already tried are dropped. The acquisition is computed for each.
   The REFINED best are then improved by L-BFGS-B over their numeric coordinates (at most
   REFINE_ITERATIONS iterations, finite-difference gradients), rounded back onto each
   parameter's own values, and kept when the result is untried, meets the constraints and
   scores higher. The highest score wins; ties go to the earlier candidate. When no
   candidate is left, the trial is random.

Acquisition functions, in maximization form, on standardized targets (so `xi` is in
standard deviations of the observed values), with mean m(x), latent standard deviation
s(x), the best feasible observed value f* and z = (m - f* - xi) / s:

- Expected Improvement (Jones, Schonlau and Welch 1998): (m - f* - xi) Phi(z) + s phi(z),
  and max(m - f* - xi, 0) where s = 0.
- Probability of Improvement (Kushner 1964): Phi(z), and 1 or 0 where s = 0.
- Upper Confidence Bound (Srinivas, Krause, Kakade and Seeger 2010): m + kappa s, with a
  constant kappa.

Reproducibility. Every random draw comes from the seed and the trial number (candidates)
or the number of observations (the hyperparameter restarts), never from a shared stream,
and BLAS runs on one thread while a proposal is computed. The same seed and the same
history therefore give the same proposal, so a resumed study (labs M14) replays the same
trials. A different scikit-learn, SciPy, NumPy or BLAS build may round differently; a
resumed study then diverges at the first different proposal and runs the rest afresh.
"""

from __future__ import annotations

import math
import threading
import warnings

import numpy as np

from quanta.domain.research.hpo import space as spaces

ACQUISITIONS = ("ei", "ucb", "pi")
DEFAULT_ACQUISITION = "ei"
# xi is in standard deviations of the observed values (targets are standardized).
DEFAULT_XI = 0.01
MAX_XI = 1.0
DEFAULT_KAPPA = 1.96
MAX_KAPPA = 10.0
# Random trials before the model is used: requested, or a third of max_trials from 2 to 10.
MIN_STARTUP, MAX_STARTUP = 2, 100
# Configurations scored per proposal, and how many of the best are refined by L-BFGS-B.
CANDIDATES = 1000
REFINED = 3
REFINE_ITERATIONS = 30
# Seeded random starts of the kernel hyperparameter fit, beyond the default start.
FIT_RESTARTS = 2
# Where an inactive numeric parameter sits on its [0, 1] coordinate.
INACTIVE = 0.5
# Bounds of the kernel hyperparameters, for inputs in [0, 1] and standardized targets.
AMPLITUDE_BOUNDS = (1e-2, 1e2)
LENGTH_SCALE_BOUNDS = (1e-2, 1e2)
NOISE_BOUNDS = (1e-6, 1.0)
TINY = 1e-12
# One proposal at a time per process: BLAS is limited to one thread while it runs, and that
# limit is process-wide.
_LOCK = threading.Lock()


def default_startup(max_trials: int) -> int:
    return max(MIN_STARTUP, min(10, max_trials // 3))


# ---------------------------------------------------------------- acquisition functions


def _normal(z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    from scipy.special import ndtr

    return ndtr(z), np.exp(-0.5 * z * z) / math.sqrt(2 * math.pi)


def expected_improvement(mean, std, best: float, xi: float) -> np.ndarray:
    mean, std = np.asarray(mean, dtype=float), np.asarray(std, dtype=float)
    gain = mean - best - xi
    out = np.maximum(gain, 0.0)
    live = std > TINY
    cdf, pdf = _normal(gain[live] / std[live])
    out[live] = np.maximum(gain[live] * cdf + std[live] * pdf, 0.0)
    return out


def probability_of_improvement(mean, std, best: float, xi: float) -> np.ndarray:
    mean, std = np.asarray(mean, dtype=float), np.asarray(std, dtype=float)
    gain = mean - best - xi
    out = (gain > 0).astype(float)
    live = std > TINY
    out[live] = _normal(gain[live] / std[live])[0]
    return out


def upper_confidence_bound(mean, std, kappa: float) -> np.ndarray:
    return np.asarray(mean, dtype=float) + kappa * np.asarray(std, dtype=float)


def acquire(name: str, mean, std, best: float, xi: float, kappa: float) -> np.ndarray:
    if name == "ei":
        return expected_improvement(mean, std, best, xi)
    if name == "pi":
        return probability_of_improvement(mean, std, best, xi)
    if name == "ucb":
        return upper_confidence_bound(mean, std, kappa)
    raise ValueError(f"Unknown acquisition {name!r}.")


# ---------------------------------------------------------------- inputs


class Encoder:
    """Configurations as points of [0, 1]^d, and coordinates back as parameter values."""

    def __init__(self, space: spaces.Space):
        self.space = space
        self.columns: dict[str, int | list[int]] = {}
        self._index: dict[str, dict] = {}
        dims = 0
        for name, parameter in space.items():
            if parameter.type == "categorical":
                if len(parameter.choices) < 2:
                    continue
                self.columns[name] = list(range(dims, dims + len(parameter.choices)))
                self._index[name] = {spaces._key(c): i for i, c in enumerate(parameter.choices)}
                dims += len(parameter.choices)
            else:
                self.columns[name] = dims
                dims += 1
        self.dims = dims
        parents = {p.condition.parameter for p in space.values() if p.condition is not None}
        # Coordinates L-BFGS-B may move: numbers that no condition depends on, so moving one
        # never switches another parameter on or off.
        self.continuous = [
            name
            for name, column in self.columns.items()
            if isinstance(column, int) and name not in parents
        ]

    def unit(self, name: str, value) -> float:
        parameter = self.space[name]
        low, high = parameter.low, parameter.high
        if parameter.log:
            return (math.log(value) - math.log(low)) / (math.log(high) - math.log(low))
        return (value - low) / (high - low)

    def encode(self, params: dict) -> np.ndarray:
        x = np.zeros(self.dims)
        for name, column in self.columns.items():
            if isinstance(column, list):
                if name in params:
                    x[column[self._index[name][spaces._key(params[name])]]] = 1.0
            else:
                x[column] = self.unit(name, params[name]) if name in params else INACTIVE
        return x

    def snap(self, name: str, u: float):
        """The parameter's own value nearest coordinate `u`: on its step grid, whole for an
        integer, and on the log scale for a log-scale parameter."""
        parameter = self.space[name]
        u = min(1.0, max(0.0, float(u)))
        low, high = parameter.low, parameter.high
        if parameter.log:
            value = math.exp(math.log(low) + u * (math.log(high) - math.log(low)))
            if parameter.type == "integer":
                return int(min(high, max(low, round(value))))
            return float(min(high, max(low, value)))
        if parameter.type == "integer":
            step = parameter.step or 1
            k = min((high - low) // step, max(0, round(u * (high - low) / step)))
            return int(low + step * k)
        if parameter.step is not None:
            count = int(math.floor((high - low) / parameter.step + 1e-9))
            k = min(count, max(0, round(u * (high - low) / parameter.step)))
            return float(round(low + parameter.step * k, 12))
        return float(min(high, max(low, low + u * (high - low))))


# ---------------------------------------------------------------- the model


class Surrogate:
    """A fitted GP over standardized targets, predicting the latent function."""

    def __init__(self, regressor):
        self.regressor = regressor

    @classmethod
    def fit(cls, x: np.ndarray, y: np.ndarray, random_state: int) -> Surrogate:
        from sklearn.gaussian_process import GaussianProcessRegressor
        from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel

        kernel = ConstantKernel(1.0, AMPLITUDE_BOUNDS) * Matern(
            length_scale=np.full(x.shape[1], 0.5),
            length_scale_bounds=LENGTH_SCALE_BOUNDS,
            nu=2.5,
        ) + WhiteKernel(1e-2, NOISE_BOUNDS)
        regressor = GaussianProcessRegressor(
            kernel=kernel,
            normalize_y=False,  # the targets are standardized already
            n_restarts_optimizer=FIT_RESTARTS,
            random_state=random_state,
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # hyperparameters at a bound, slow convergence
            regressor.fit(x, y)
        return cls(regressor)

    def believe(self, pending: np.ndarray) -> Surrogate:
        """The model with pending points added at its own mean, hyperparameters kept."""
        if not len(pending):
            return self
        from sklearn.gaussian_process import GaussianProcessRegressor

        mean, _ = self.predict(pending)
        regressor = GaussianProcessRegressor(
            kernel=self.regressor.kernel_, optimizer=None, normalize_y=False
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            regressor.fit(
                np.vstack([self.regressor.X_train_, pending]),
                np.concatenate([self.regressor.y_train_, mean]),
            )
        return Surrogate(regressor)

    def predict(self, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        from scipy.linalg import solve_triangular

        regressor = self.regressor
        signal = regressor.kernel_.k1  # ConstantKernel * Matern, without the white noise
        cross = signal(x, regressor.X_train_)
        mean = cross @ regressor.alpha_
        v = solve_triangular(regressor.L_, cross.T, lower=True, check_finite=False)
        variance = signal.diag(x) - np.einsum("ij,ij->j", v, v)
        return mean, np.sqrt(np.maximum(variance, 0.0))


class _Model:
    def __init__(self, surrogate: Surrogate, best: float):
        self.surrogate, self.best = surrogate, best


# ---------------------------------------------------------------- the sampler


def _sampler_class():
    from quanta.domain.research.hpo import optimizers

    optuna = optimizers._optuna()
    state = optuna.trial.TrialState

    class GaussianProcessSampler(optuna.samplers.BaseSampler):
        """Proposes each trial from a GP fitted to the trials told so far (module docstring)."""

        def __init__(
            self,
            space: spaces.Space,
            constraints,
            seed: int,
            acquisition: str = DEFAULT_ACQUISITION,
            xi: float = DEFAULT_XI,
            kappa: float = DEFAULT_KAPPA,
            startup_trials: int = 10,
        ):
            if acquisition not in ACQUISITIONS:
                raise ValueError(f"Unknown acquisition {acquisition!r}.")
            self.space, self.constraints, self.seed = space, list(constraints), seed
            self.acquisition, self.xi, self.kappa = acquisition, xi, kappa
            self.startup_trials = startup_trials
            self.encoder = Encoder(space)
            self.independent = optuna.samplers.RandomSampler(seed=seed)
            self._cache: tuple[tuple, _Model | None] | None = None

        def reseed_rng(self) -> None:
            self.independent.reseed_rng()

        def infer_relative_search_space(self, study, trial) -> dict:
            # The distributions `optimizers.suggest` builds, conditional parameters included,
            # so every value proposed here is the one the trial takes.
            found = {
                name: optimizers._distribution(optuna, parameter)
                for name, parameter in self.space.items()
            }
            return {name: d for name, d in found.items() if not d.single()}

        def sample_independent(self, study, trial, param_name, param_distribution):
            return self.independent.sample_independent(study, trial, param_name, param_distribution)

        def sample_relative(self, study, trial, search_space) -> dict:
            if not search_space:
                return {}
            trials = [t for t in study.get_trials(deepcopy=False) if t.number != trial.number]
            finished = [t for t in trials if t.state in (state.COMPLETE, state.FAIL)]
            if sum(t.state == state.COMPLETE for t in finished) < self.startup_trials:
                return {}
            from threadpoolctl import threadpool_limits

            with _LOCK, threadpool_limits(limits=1, user_api="blas"):
                model = self._model(study, finished)
                if model is None:
                    return {}
                pending = [
                    self.encoder.encode(t.params)
                    for t in trials
                    if t.state == state.RUNNING and t.params
                ]
                surrogate = model.surrogate.believe(np.array(pending))
                chosen = self._propose(trial.number, trials, surrogate, model.best)
            if chosen is None:
                return {}
            return {name: value for name, value in chosen.items() if name in search_space}

        # ------------------------------------------------------------ the model

        def _model(self, study, finished) -> _Model | None:
            """The GP fitted to the finished trials it learns from; cached while those are
            unchanged, so a rejected sample (told FAIL, left out) costs no refit."""
            sign = 1.0 if study.direction == optuna.study.StudyDirection.MAXIMIZE else -1.0
            numbers, rows, values, feasible = [], [], [], []
            for t in sorted(finished, key=lambda t: t.number):
                if t.state == state.COMPLETE:
                    value, ok = sign * t.value, all(v <= 0 for v in t.constraints.values())
                elif t.params and all(c.satisfied(t.params) for c in self.constraints):
                    # A failed trial; a sample a parameter constraint rejected is not one.
                    value, ok = None, False
                else:
                    continue
                numbers.append(t.number)
                rows.append(t.params)
                values.append(value)
                feasible.append(ok)
            key = tuple(numbers)
            if self._cache is not None and self._cache[0] == key:
                return self._cache[1]
            observed = [v for v in values if v is not None]
            good = [v for v, ok in zip(values, feasible) if ok]
            model = None
            if good and len(rows) >= 2:
                worst = min(observed)
                y = np.array([v if ok else worst for v, ok in zip(values, feasible)])
                center, spread = float(y.mean()), float(y.std())
                spread = spread if spread > TINY else 1.0
                y = (y - center) / spread
                x = np.array([self.encoder.encode(p) for p in rows])
                restarts = np.random.SeedSequence([self.seed, len(rows)]).generate_state(1)[0]
                model = _Model(Surrogate.fit(x, y, int(restarts)), (max(good) - center) / spread)
            self._cache = (key, model)
            return model

        # ------------------------------------------------------------ the proposal

        def _score(self, surrogate: Surrogate, x: np.ndarray, best: float) -> np.ndarray:
            mean, std = surrogate.predict(x)
            return acquire(self.acquisition, mean, std, best, self.xi, self.kappa)

        def _allowed(self, params: dict) -> bool:
            return all(c.satisfied(params) for c in self.constraints)

        def _propose(self, number: int, trials, surrogate: Surrogate, best: float):
            tried = {spaces.params_sha256(t.params) for t in trials if t.params}
            rng = np.random.default_rng([self.seed, number])
            candidates, seen = [], set(tried)
            for _ in range(CANDIDATES):
                params = spaces.sample(self.space, rng)
                key = spaces.params_sha256(params)
                if key in seen or not self._allowed(params):
                    continue
                seen.add(key)
                candidates.append(params)
            if not candidates:
                return None
            scores = self._score(
                surrogate, np.array([self.encoder.encode(p) for p in candidates]), best
            )
            order = np.argsort(-scores, kind="stable")
            chosen, top = candidates[order[0]], scores[order[0]]
            for i in order[:REFINED]:
                refined = self._refine(surrogate, candidates[i], best, tried)
                if refined is not None and refined[1] > top:
                    chosen, top = refined
            return chosen

        def _refine(self, surrogate: Surrogate, params: dict, best: float, tried: set):
            """L-BFGS-B over the candidate's numeric coordinates, rounded back onto values."""
            from scipy.optimize import minimize

            names = [n for n in self.encoder.continuous if n in params]
            if not names:
                return None
            start = self.encoder.encode(params)
            columns = [self.encoder.columns[n] for n in names]

            def loss(u):
                x = start.copy()
                x[columns] = u
                return -float(self._score(surrogate, x[None, :], best)[0])

            found = minimize(
                loss,
                start[columns],
                method="L-BFGS-B",
                bounds=[(0.0, 1.0)] * len(columns),
                options={"maxiter": REFINE_ITERATIONS},
            )
            moved = dict(params)
            for name, u in zip(names, found.x):
                moved[name] = self.encoder.snap(name, u)
            if spaces.params_sha256(moved) in tried or not self._allowed(moved):
                return None
            return moved, float(
                self._score(surrogate, self.encoder.encode(moved)[None, :], best)[0]
            )

    return GaussianProcessSampler


_CLASS = None


def __getattr__(name: str):
    """`GaussianProcessSampler` is built on first use, so importing this module (for its
    settings) does not import Optuna."""
    global _CLASS
    if name == "GaussianProcessSampler":
        if _CLASS is None:
            _CLASS = _sampler_class()
        return _CLASS
    raise AttributeError(name)
