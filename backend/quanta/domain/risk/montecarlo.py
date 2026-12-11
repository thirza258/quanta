"""Seeded Monte Carlo simulation of portfolio returns (PRD 7.2 C).

Each path runs h periods. In each period one vector of asset returns R is drawn, the
portfolio returns w . R (constant weights, rebalanced each period, cash earning
nothing), and wealth compounds from 1: V_t = V_(t-1) (1 + w . R_t), floored at 0 (ruin
is absorbing). The horizon return is V_h - 1 and the loss its negative.

Models, all estimated from the portfolio's return history (T periods, n assets):

- `normal`: R ~ N(mu, Sigma), mu the sample mean, Sigma the sample covariance
  (ddof = 1). Drawn as mu + A z with A A' = Sigma from the eigendecomposition, which
  also accepts singular covariances.
- `student_t`: multivariate t with nu > 2 degrees of freedom and the same covariance:
  R = mu + A z sqrt((nu - 2) / W), W ~ chi-square(nu) once per period and path. The
  scale matrix is Sigma (nu - 2) / nu, so Cov(R) = Sigma nu / (nu - 2) (nu - 2) / nu =
  Sigma.
- `bootstrap`: each period's R is a whole historical row drawn uniformly with
  replacement, which keeps the cross-section's dependence and fat tails but not serial
  dependence.
- `block_bootstrap`: moving blocks of b consecutive historical rows, each starting
  uniformly in [0, T - b], concatenated and cut at h. Default b = max(1,
  round(T^(1/3))), the usual order for the block length (Hall, Horowitz and Jing,
  1995), capped at T. Keeps serial dependence up to b periods; with h = 1 it is the
  ordinary bootstrap.
- `garch`, `regime_switching`, `jump_diffusion`, `gaussian_copula`, `t_copula`: fitted
  models (GARCH(1,1) with constant correlation, a two-state Markov-switching Gaussian,
  Merton jumps on a Gaussian diffusion, and Gaussian or t copulas with empirical
  marginals), estimated in `mcmodels.py`, which documents each estimator. They need a
  minimum history, refuse degenerate inputs and fits that do not converge, and their
  results carry `fit`: the estimator, fitted parameters, assumptions, limitations and
  references. `jump_threshold` (k, default 4) belongs to the jump model only.

**Correlation.** `correlation` null (the default) uses the sample correlation of the
history, through its sample covariance; the bootstrap models resample whole historical
rows, so they keep it too. A number rho (every model but the bootstraps) is a stressed
override that replaces every pairwise correlation by rho, keeping the volatilities; in
the fitted models it replaces the correlation each matrix the model draws from (the
GARCH and copula correlations, both regimes' covariances, the jump model's diffusion).
It needs rho >= -1 / (n - 1). The configuration refuses an override for a bootstrap model, and a
report refuses an impossible rho for its number of assets even when it does not
simulate. No shrinkage estimator is offered.

**Reproducibility.** One `numpy.random.Generator` (PCG64) seeded with
`SeedSequence(seed)` draws the paths in a fixed order; the bootstrap intervals use a
second generator seeded with `SeedSequence([seed, 1])`, so changing the number of
resamples never changes the paths. The same seed, configuration, inputs and NumPy
version give identical output.

**Limits.** At most 20,000 paths, 252 periods, 20 million drawn asset returns
(paths x periods x assets) and 500 bootstrap resamples per report.
"""

from __future__ import annotations

from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from quanta.core import cancel
from quanta.domain.risk import tail

# The fitted models (mcmodels.py): PRD 7.2 C's advanced extensions.
FITTED_MODELS = (
    "garch",
    "dcc_garch",
    "regime_switching",
    "jump_diffusion",
    "gaussian_copula",
    "t_copula",
)
MODELS = ("normal", "bootstrap", "block_bootstrap", "student_t", *FITTED_MODELS)
# The models that draw from a covariance matrix, so a correlation override can apply.
CORRELATED_MODELS = ("normal", "student_t", *FITTED_MODELS)
MAX_SIMULATIONS = 20_000
MAX_HORIZON = 252
MAX_CELLS = 20_000_000
MAX_RESAMPLES = 500
RESAMPLE_BATCH = 25  # bootstrap resamples between safe points of a queued job
HISTOGRAM_BINS = 40
QUANTILES = (0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99)


class MonteCarloConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: Literal[
        "normal",
        "bootstrap",
        "block_bootstrap",
        "student_t",
        "garch",
        "dcc_garch",
        "regime_switching",
        "jump_diffusion",
        "gaussian_copula",
        "t_copula",
    ] = "normal"
    simulations: int = Field(5000, ge=100, le=MAX_SIMULATIONS)
    block_length: int | None = Field(None, ge=1, le=MAX_HORIZON)
    correlation: float | None = Field(None, ge=-1, le=1, allow_inf_nan=False)
    ci_resamples: int = Field(200, ge=0, le=MAX_RESAMPLES)
    ci_level: float = Field(0.9, ge=0.5, le=0.99, allow_inf_nan=False)
    # The jump model's threshold k, in robust standard deviations (mcmodels.py). Left
    # out of the stored configuration when unset, so older configurations keep their
    # digest.
    jump_threshold: float | None = Field(None, ge=2.5, le=8, allow_inf_nan=False)

    @model_validator(mode="after")
    def correlation_needs_a_parametric_model(self):
        if self.correlation is not None and self.model not in CORRELATED_MODELS:
            raise ValueError(
                "A correlation override applies to the normal and Student t models and the "
                "fitted models only: the bootstrap models resample whole historical rows, "
                "which keep the sample correlation."
            )
        if self.jump_threshold is not None and self.model != "jump_diffusion":
            raise ValueError("A jump threshold applies to the jump-diffusion model only.")
        return self


def correlation_assumption(config: MonteCarloConfig) -> dict:
    """Which correlation the simulation uses, for the report's methodology."""
    if config.correlation is None:
        return {
            "assumption": "sample",
            "rho": None,
            "description": (
                "The sample correlation of the return history (in its sample covariance, "
                "ddof = 1; the bootstrap models resample whole rows, which keep it). No "
                "shrinkage estimator is offered."
            ),
        }
    return {
        "assumption": "override",
        "rho": config.correlation,
        "description": (
            f"Stressed override: every pairwise correlation set to rho = "
            f"{config.correlation:g}, the volatilities kept (every model but the "
            "bootstraps). No shrinkage estimator is offered."
        ),
    }


def check_correlation(rho: float, assets: int) -> None:
    """Refuse one correlation for every pair that no covariance matrix can have."""
    if assets > 1 and rho < -1.0 / (assets - 1) - 1e-12:
        raise ValueError(
            f"A correlation of {rho} for every pair of {assets} assets is impossible: it "
            f"needs rho >= {-1.0 / (assets - 1):.4f} (= -1 / (n - 1))."
        )


def default_block_length(periods: int) -> int:
    return max(1, min(periods, round(periods ** (1 / 3))))


def equicorrelated(covariance, rho: float) -> np.ndarray:
    """Sigma with every pairwise correlation set to rho, volatilities kept."""
    cov = np.asarray(covariance, dtype=float)
    n = cov.shape[0]
    check_correlation(rho, n)
    deviations = np.sqrt(np.clip(np.diag(cov), 0.0, None))
    matrix = np.full((n, n), rho)
    np.fill_diagonal(matrix, 1.0)
    return np.outer(deviations, deviations) * matrix


def square_root(covariance) -> np.ndarray:
    """A with A A' = Sigma, from the symmetric eigendecomposition."""
    cov = np.asarray(covariance, dtype=float)
    cov = (cov + cov.T) / 2
    values, vectors = np.linalg.eigh(cov)
    if values.size and values.min() < -1e-10 * max(1.0, float(values.max())):
        raise ValueError("The covariance matrix is not positive semidefinite.")
    return vectors * np.sqrt(np.clip(values, 0.0, None))


def check_size(simulations: int, horizon: int, assets: int) -> None:
    cells = simulations * horizon * assets
    if cells > MAX_CELLS:
        raise ValueError(
            f"This simulation would draw {cells:,} asset returns (paths x periods x assets); "
            f"the limit is {MAX_CELLS:,}. Use fewer paths or a shorter horizon."
        )
    if horizon > MAX_HORIZON:
        raise ValueError(f"The horizon is at most {MAX_HORIZON} periods.")


def simulate(
    history,
    weights,
    config: MonteCarloConfig,
    horizon: int,
    seed: int,
    dof: float = 5.0,
    names=None,
) -> dict:
    """Simulated horizon returns, maximum drawdowns and ruin flags, one per path; for a
    fitted model, the fitted model too."""
    data = np.asarray(history, dtype=float)
    w = np.asarray(weights, dtype=float)
    periods, assets = data.shape
    n = config.simulations
    check_size(n, horizon, assets)
    rng = np.random.default_rng(np.random.SeedSequence(seed))
    block = fitted = sampler = None
    if config.model in FITTED_MODELS:
        from quanta.domain.risk import mcmodels  # it imports this module's helpers

        fitted = mcmodels.fit(config.model, data, names, config.correlation, config.jump_threshold)
        sampler = fitted.sampler(n)
    elif config.model in ("normal", "student_t"):
        mu = data.mean(axis=0)
        cov = np.atleast_2d(np.cov(data, rowvar=False, ddof=1))
        if config.correlation is not None:
            cov = equicorrelated(cov, config.correlation)
        root = square_root(cov)
        if config.model == "student_t" and not dof > 2:
            raise ValueError("The Student t model needs more than 2 degrees of freedom.")
    elif config.correlation is not None:
        raise ValueError("A correlation override applies to the normal and Student t models.")
    if config.model == "block_bootstrap":
        block = config.block_length or default_block_length(periods)
        if block > periods:
            raise ValueError(f"The block length {block} exceeds the {periods}-period history.")

    value = np.ones(n)
    peak = np.ones(n)
    deepest = np.zeros(n)
    starts = None
    for step in range(horizon):
        # A safe point for a queued job (core/cancel.py); it never changes the draws.
        cancel.checkpoint(step, horizon, "Monte Carlo steps")
        if config.model == "normal":
            draws = mu + rng.standard_normal((n, assets)) @ root.T
        elif config.model == "student_t":
            shocks = rng.standard_normal((n, assets)) @ root.T
            mixing = np.sqrt((dof - 2.0) / rng.chisquare(dof, n))
            draws = mu + shocks * mixing[:, None]
        elif sampler is not None:
            draws = sampler(rng)
        elif config.model == "bootstrap":
            draws = data[rng.integers(0, periods, n)]
        else:
            if step % block == 0:
                starts = rng.integers(0, periods - block + 1, n)
            draws = data[starts + step % block]
        value = np.maximum(value * (1.0 + draws @ w), 0.0)
        peak = np.maximum(peak, value)
        deepest = np.maximum(deepest, 1.0 - value / peak)
    return {
        "returns": value - 1.0,
        "max_drawdown": deepest,
        "ruined": value <= 0.0,
        "block_length": block,
        "fitted": fitted,
    }


def _quantiles(values: np.ndarray) -> dict:
    return {str(q): float(np.quantile(values, q)) for q in QUANTILES}


def _interval(samples: list[float], level: float) -> list[float]:
    low, high = (1 - level) / 2, (1 + level) / 2
    return [float(np.quantile(samples, low)), float(np.quantile(samples, high))]


def run(
    history,
    weights,
    nav: float,
    config: MonteCarloConfig,
    alphas,
    horizon: int,
    seed: int,
    dof: float = 5.0,
    limits: dict | None = None,
    names=None,
) -> dict:
    """Simulate, then summarize: distributions, VaR and ES with bootstrap intervals,
    loss probability, drawdowns, ruin and limit breaches; and a fitted model's fit."""
    paths = simulate(history, weights, config, horizon, seed, dof, names)
    returns, drawdowns = paths["returns"], paths["max_drawdown"]
    n = len(returns)
    tails = tail.historical_many(returns, alphas)
    intervals = {alpha: {"var": [], "es": []} for alpha in alphas}
    if config.ci_resamples:
        resampler = np.random.default_rng(np.random.SeedSequence([seed, 1]))
        losses = -returns
        for done in range(config.ci_resamples):
            if not done % RESAMPLE_BATCH:
                cancel.checkpoint(done, config.ci_resamples, "bootstrap resamples")
            ordered = np.sort(losses[resampler.integers(0, n, n)])[::-1]
            for alpha in alphas:
                k = tail.tail_count(n, alpha)
                intervals[alpha]["var"].append(float(ordered[k - 1]))
                intervals[alpha]["es"].append(float(np.mean(ordered[:k])))
    risk = []
    for alpha in alphas:
        entry = tails[alpha]
        row = {
            "confidence": alpha,
            "var": entry["var"],
            "es": entry["es"],
            "var_amount": entry["var"] * nav,
            "es_amount": entry["es"] * nav,
            "tail_count": entry["tail_count"],
        }
        if config.ci_resamples:
            row["var_interval"] = _interval(intervals[alpha]["var"], config.ci_level)
            row["es_interval"] = _interval(intervals[alpha]["es"], config.ci_level)
        risk.append(row)
    counts, edges = np.histogram(returns, bins=HISTOGRAM_BINS)
    limits = limits or {}
    breaches = {}
    if limits.get("loss") is not None:
        breaches["loss"] = {
            "limit": limits["loss"],
            "probability": float(np.mean(-returns > limits["loss"])),
        }
    if limits.get("drawdown") is not None:
        breaches["drawdown"] = {
            "limit": limits["drawdown"],
            "probability": float(np.mean(drawdowns > limits["drawdown"])),
        }
    out = {
        "model": config.model,
        "simulations": n,
        "horizon": horizon,
        "seed": seed,
        "dof": dof if config.model == "student_t" else None,
        "block_length": paths["block_length"],
        "correlation": config.correlation,
        "risk": risk,
        "interval": {
            "method": "percentile bootstrap of the simulated losses",
            "level": config.ci_level,
            "resamples": config.ci_resamples,
        },
        "loss_probability": float(np.mean(returns < 0)),
        "ruin_probability": float(np.mean(paths["ruined"])),
        "returns": {
            "mean": float(np.mean(returns)),
            "std": float(np.std(returns, ddof=1)),
            "quantiles": _quantiles(returns),
            "histogram": {"edges": edges.tolist(), "counts": counts.tolist()},
        },
        "losses": {"quantiles_amount": {q: v * nav for q, v in _quantiles(-returns).items()}},
        "drawdown": {
            "mean": float(np.mean(drawdowns)),
            "quantiles": _quantiles(drawdowns),
        },
        "limit_breaches": breaches,
    }
    if paths["fitted"] is not None:
        from quanta.domain.risk import mcmodels

        out["fit"] = mcmodels.summary(paths["fitted"], names, int(np.shape(history)[0]))
    return out
