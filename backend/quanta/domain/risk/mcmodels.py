"""Fitted Monte Carlo models: GARCH, regime switching, jump diffusion, copulas (PRD 7.2 C).

The advanced extensions of the risk lab's Monte Carlo. Each model is estimated from
the portfolio's return history (T periods, n positions), reports what it estimated,
and draws one vector of asset returns per period and path for `montecarlo.simulate`,
which compounds them exactly as for the other models.

- `garch`: per-position GARCH(1,1), sigma2_t = omega + alpha eps2_(t-1) + beta
  sigma2_(t-1), eps_t = r_t - mu (Bollerslev, 1986), with constant-correlation normal
  innovations (Bollerslev, 1990). mu is the sample mean; omega, alpha and beta are
  Gaussian maximum likelihood estimates under omega > 0, alpha, beta >= 0 and
  alpha + beta <= 1 - STATIONARITY_MARGIN, by L-BFGS-B with an analytic gradient from
  three fixed starting points, on the series scaled to unit variance, with sigma2_1
  the sample variance. The optimizer works in (omega, p = alpha + beta, s = alpha / p),
  whose box bounds are exactly those constraints. When alpha is fitted at 0 there is
  no volatility clustering and beta is not identified (it would only bend a
  deterministic path from sigma2_1): that position is reported as the constant-variance
  special case alpha = beta = 0, omega = the mean squared deviation, and flagged. The
  correlation is that of the standardized residuals eps_t / sigma_t. Paths start from
  the one-step-ahead variance sigma2_(T+1).
- `regime_switching`: a two-state Markov-switching Gaussian (Hamilton, 1989), r_t ~
  N(mu_s, Sigma_s), fitted by EM with the Hamilton filter and Kim's smoother. Its
  initialisation is deterministic: periods whose 20-period trailing mean of squared
  standardized returns (averaged over positions) is above its 80th percentile start in
  the turbulent state, the rest in the calm one; P starts at 0.95 on the diagonal.
  The state with the smaller total variance is labelled calm. Paths start from the
  filtered one-step-ahead state probabilities.
- `jump_diffusion`: Merton (1976) jumps on a Gaussian diffusion, per period r = mu +
  A z + sum_(k <= N) Y_k, N ~ Poisson(lambda) and Y ~ N(mu_J, sigma_J^2) per
  position, the jumps independent across positions. The estimator is a threshold
  rule: a return more than k robust standard deviations (1.4826 MAD) from the median
  is a jump; lambda is the share of flagged periods, mu_J and sigma_J the mean and
  standard deviation (ddof = 0) of the flagged returns less the diffusion mean, and mu
  and Sigma the sample moments of the periods where no position jumped.
- `dcc_garch`: per-position GARCH(1,1) as `garch`, joined by a dynamic conditional
  correlation (Engle, 2002): Q_t = (1 - a - b) Qbar + a z_(t-1) z_(t-1)' + b Q_(t-1),
  R_t = diag(Q_t)^(-1/2) Q_t diag(Q_t)^(-1/2), with z the standardized GARCH residuals
  and Qbar their sample correlation. a and b maximize the correlation part of the
  Gaussian quasi-likelihood (the second stage of Engle's two-step estimator) under a,
  b >= 0 and a + b <= 1 - STATIONARITY_MARGIN, by L-BFGS-B in (p = a + b, s = a / p)
  from fixed starting points. Each path carries its own variances and Q from the
  one-step-ahead values at the end of the history, so the correlation of the
  simulated returns changes along the path: the PRD's stochastic correlation.
- `gaussian_copula`, `t_copula`: empirical marginals joined by an elliptical copula
  whose correlation is rho_ij = sin(pi tau_ij / 2) from Kendall's tau (Lindskog,
  McNeil and Schmock, 2001), projected to a correlation matrix when it is not
  positive definite. The t copula's (Demarta and McNeil, 2005) degrees of freedom
  maximize the pseudo-likelihood (ranks / (T + 1)) with that correlation fixed, over a
  grid on [2.5, 100] refined by a bounded scalar search. A position's draw is the inverse of its empirical
  distribution function at the copula's uniform, so every draw is one of its own
  historical returns.

Nothing here falls back: too short a history, a constant position, a fit that does not
converge or a degenerate state raises a ValueError naming the cause, which the
service returns as a 422. Fitting is deterministic; the paths are drawn by the
caller's generator, so the same seed and inputs give the same output.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import linalg, optimize, signal, special, stats

from quanta.domain.risk.montecarlo import equicorrelated, square_root

MIN_OBSERVATIONS = {
    "garch": 250,
    "dcc_garch": 250,
    "regime_switching": 250,
    "jump_diffusion": 250,
    "gaussian_copula": 100,
    "t_copula": 100,
}
LABELS = {
    "garch": "GARCH(1,1) volatility with constant conditional correlation",
    "dcc_garch": "GARCH(1,1) volatility with dynamic conditional correlation (DCC)",
    "regime_switching": "Two-state Markov-switching Gaussian",
    "jump_diffusion": "Merton jump diffusion",
    "gaussian_copula": "Gaussian copula with empirical marginals",
    "t_copula": "Student t copula with empirical marginals",
}
PERIODS_PER_YEAR = 252
STATIONARITY_MARGIN = 1e-4
# A fitted alpha below this is alpha = 0: no ARCH effect, beta not identified.
ALPHA_ZERO = 1e-8
GARCH_MAX_ITERATIONS = 300
GARCH_STARTS = ((0.05, 0.90), (0.10, 0.80), (0.02, 0.97))
DCC_STARTS = ((0.02, 0.95), (0.05, 0.90), (0.01, 0.98), (0.10, 0.80))
DCC_MAX_ITERATIONS = 300
EM_MAX_ITERATIONS = 1000
EM_TOLERANCE = 1e-9
INIT_WINDOW = 20
INIT_QUANTILE = 0.8
INIT_STAY = 0.95
DEFAULT_JUMP_THRESHOLD = 4.0
MAD_SCALE = 1.4826
NU_GRID = (2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 20.0, 30.0, 50.0, 100.0)
NU_BOUNDS = (2.5, 100.0)
MIN_EIGENVALUE = 1e-8

# Checked against the publishers' or RePEc records, except where a reference says not.
LINDSKOG = (
    "Lindskog, F., McNeil, A. and Schmock, U. (2001). Kendall's tau for elliptical "
    "distributions. RiskLab preprint, ETH Zurich; cited as published in 2003 in Credit "
    "Risk: Measurement, Evaluation and Management, Physica-Verlag (book details not checked)."
)
ENGLE_2002 = (
    "Engle, R. (2002). Dynamic conditional correlation: a simple class of multivariate "
    "generalized autoregressive conditional heteroskedasticity models. Journal of "
    "Business & Economic Statistics, 20(3), 339-350."
)
REFERENCES = {
    "dcc_garch": [
        "Bollerslev, T. (1986). Generalized autoregressive conditional heteroskedasticity. "
        "Journal of Econometrics, 31(3), 307-327.",
        ENGLE_2002,
    ],
    "garch": [
        "Bollerslev, T. (1986). Generalized autoregressive conditional heteroskedasticity. "
        "Journal of Econometrics, 31(3), 307-327.",
        "Bollerslev, T. (1990). Modelling the coherence in short-run nominal exchange "
        "rates: a multivariate generalized ARCH model. Review of Economics and "
        "Statistics, 72(3), 498-505.",
    ],
    "regime_switching": [
        "Hamilton, J. D. (1989). A new approach to the economic analysis of "
        "nonstationary time series and the business cycle. Econometrica, 57(2), 357-384.",
        "Hamilton, J. D. (1990). Analysis of time series subject to changes in regime. "
        "Journal of Econometrics, 45(1-2), 39-70.",
        "Kim, C.-J. (1994). Dynamic linear models with Markov-switching. Journal of "
        "Econometrics, 60(1-2), 1-22.",
    ],
    "jump_diffusion": [
        "Merton, R. C. (1976). Option pricing when underlying stock returns are "
        "discontinuous. Journal of Financial Economics, 3(1-2), 125-144.",
    ],
    "gaussian_copula": [
        LINDSKOG,
    ],
    "t_copula": [
        "Demarta, S. and McNeil, A. J. (2005). The t copula and related copulas. "
        "International Statistical Review, 73(1), 111-129.",
        LINDSKOG,
    ],
}


def _names(names, assets: int) -> list[str]:
    return list(names) if names is not None else [f"#{i + 1}" for i in range(assets)]


def _check(model: str, data: np.ndarray, names: list[str]) -> None:
    periods, _ = data.shape
    least = MIN_OBSERVATIONS[model]
    if periods < least:
        raise ValueError(
            f"The {LABELS[model]} model needs at least {least} periods of history; the "
            f"portfolio has {periods}."
        )
    if not np.all(np.isfinite(data)):
        raise ValueError("The return history has a value that is not a finite number.")
    for j, name in enumerate(names):
        if np.ptp(data[:, j]) == 0:
            raise ValueError(
                f"Position {name} has a constant return history: the {LABELS[model]} "
                "model needs variation in every position."
            )


def _override(matrix: np.ndarray, rho: float | None) -> np.ndarray:
    return matrix if rho is None else equicorrelated(matrix, rho)


def _matrix(values: np.ndarray) -> list[list[float]]:
    return [[float(v) for v in row] for row in np.atleast_2d(values)]


def _correlation_of(covariance: np.ndarray) -> np.ndarray:
    sd = np.sqrt(np.clip(np.diag(covariance), 0.0, None))
    scale = np.where(sd > 0, sd, 1.0)
    out = covariance / np.outer(scale, scale)
    np.fill_diagonal(out, 1.0)
    return out


def draw(model, simulations: int, periods: int, seed: int) -> np.ndarray:
    """periods x simulations x assets draws from a model's sampler, for tests and docs."""
    rng = np.random.default_rng(np.random.SeedSequence(seed))
    step = model.sampler(simulations)
    return np.stack([step(rng) for _ in range(periods)])


# ---------------------------------------------------------------- GARCH(1,1)


def _garch_variance(e2: np.ndarray, omega: float, alpha: float, beta: float, first: float):
    """sigma2_1 = first; sigma2_t = omega + alpha e2_(t-1) + beta sigma2_(t-1)."""
    drive = omega + alpha * e2[:-1]
    rest, _ = signal.lfilter([1.0], [1.0, -beta], drive, zi=[beta * first])
    return np.concatenate(([first], rest))


def _garch_nll(params, e2: np.ndarray):
    """Half the Gaussian negative log-likelihood (constants dropped) of the scaled series,
    and its gradient, in (omega, persistence p = alpha + beta, share s = alpha / p).

    The box p in [0, 1 - margin], s in [0, 1] is exactly alpha, beta >= 0 and
    alpha + beta <= 1 - margin, so a bounded optimizer enforces stationarity. The
    derivatives of sigma2_t follow the same recursion as sigma2_t (initial value fixed).
    """
    omega, persistence, share = (float(v) for v in params)
    alpha, beta = persistence * share, persistence * (1.0 - share)
    variance = _garch_variance(e2, omega, alpha, beta, 1.0)
    if not np.all(variance > 0) or not np.all(np.isfinite(variance)):
        return 1e300, np.zeros(3)
    value = 0.5 * float(np.sum(np.log(variance) + e2 / variance))
    weight = 0.5 * (1.0 / variance - e2 / (variance * variance))

    def derivative(drive):
        out = signal.lfilter([1.0], [1.0, -beta], drive)
        return np.concatenate(([0.0], out))

    d_omega = derivative(np.ones(len(e2) - 1))
    d_alpha = derivative(e2[:-1])
    d_beta = derivative(variance[:-1])
    g_omega, g_alpha, g_beta = (float(weight @ d) for d in (d_omega, d_alpha, d_beta))
    gradient = np.array(
        [
            g_omega,
            share * g_alpha + (1.0 - share) * g_beta,
            persistence * (g_alpha - g_beta),
        ]
    )
    return value, gradient


def fit_garch_series(x, name: str = "the series") -> dict:
    """Gaussian ML estimates of one series' GARCH(1,1) (module docstring)."""
    x = np.asarray(x, dtype=float)
    mu = float(x.mean())
    e = x - mu
    scale = float(np.mean(e * e))
    if not scale > 0:
        raise ValueError(f"GARCH(1,1) needs variation in {name}.")
    e2 = e * e / scale
    bound = 1.0 - STATIONARITY_MARGIN
    best, failures = None, []
    for alpha0, beta0 in GARCH_STARTS:
        result = optimize.minimize(
            _garch_nll,
            np.array([1.0 - alpha0 - beta0, alpha0 + beta0, alpha0 / (alpha0 + beta0)]),
            args=(e2,),
            jac=True,
            method="L-BFGS-B",
            bounds=[(1e-10, 10.0), (0.0, bound), (0.0, 1.0)],
            options={"maxiter": GARCH_MAX_ITERATIONS, "ftol": 1e-13, "gtol": 1e-8},
        )
        if not result.success or not np.isfinite(result.fun):
            failures.append(str(result.message))
            continue
        if best is None or result.fun < best.fun:
            best = result
    if best is None:
        raise ValueError(
            f"GARCH(1,1) estimation did not converge for {name} from any of its "
            f"{len(GARCH_STARTS)} starting points ({failures[0]})."
        )
    omega_s, persistence, share = (float(v) for v in best.x)
    alpha, beta = persistence * share, persistence * (1.0 - share)
    omega = omega_s * scale
    constant = alpha < ALPHA_ZERO
    if constant:  # the special case without clustering, where beta means nothing
        alpha = beta = persistence = 0.0
        omega = scale
    variance = _garch_variance(e * e, omega, alpha, beta, scale)
    loglik = -0.5 * float(np.sum(np.log(2 * math.pi) + np.log(variance) + e * e / variance))
    return {
        "mu": mu,
        "omega": omega,
        "alpha": alpha,
        "beta": beta,
        "persistence": persistence,
        "unconditional_variance": omega / (1.0 - persistence),
        "sigma2_next": omega + alpha * e[-1] ** 2 + beta * variance[-1],
        "half_life": math.log(0.5) / math.log(persistence) if persistence > 0 else None,
        "at_stationarity_bound": persistence >= bound - 1e-6,
        "constant_variance": constant,
        "loglik": loglik,
        "iterations": int(best.nit),
        "standardized": e / np.sqrt(variance),
    }


class Garch:
    name = "garch"

    def __init__(self, mu, omega, alpha, beta, correlation, sigma2_start, fits=None, rho=None):
        self.mu = np.asarray(mu, dtype=float)
        self.omega = np.asarray(omega, dtype=float)
        self.alpha = np.asarray(alpha, dtype=float)
        self.beta = np.asarray(beta, dtype=float)
        self.correlation = np.atleast_2d(np.asarray(correlation, dtype=float))
        self.sigma2_start = np.asarray(sigma2_start, dtype=float)
        self.fits = fits or []
        self.rho = rho

    @classmethod
    def fit(cls, data: np.ndarray, names: list[str], rho=None) -> Garch:
        fits = [fit_garch_series(data[:, j], f"position {n}") for j, n in enumerate(names)]
        residuals = np.column_stack([f.pop("standardized") for f in fits])
        correlation = (
            np.atleast_2d(np.corrcoef(residuals, rowvar=False)) if len(names) > 1 else np.eye(1)
        )
        return cls(
            [f["mu"] for f in fits],
            [f["omega"] for f in fits],
            [f["alpha"] for f in fits],
            [f["beta"] for f in fits],
            correlation,
            [f["sigma2_next"] for f in fits],
            fits,
            rho,
        )

    def sampler(self, n: int):
        root = square_root(_override(self.correlation, self.rho))
        variance = np.tile(self.sigma2_start, (n, 1))
        mu, omega, alpha, beta = self.mu, self.omega, self.alpha, self.beta

        def step(rng: np.random.Generator) -> np.ndarray:
            nonlocal variance
            shock = np.sqrt(variance) * (rng.standard_normal((n, len(mu))) @ root.T)
            variance = omega + alpha * shock * shock + beta * variance
            return mu + shock

        return step

    def describe(self, names) -> dict:
        names = _names(names, len(self.mu))
        rows = []
        for j, name in enumerate(names):
            fit = self.fits[j] if j < len(self.fits) else {}
            persistence = float(self.alpha[j] + self.beta[j])
            unconditional = float(self.omega[j] / (1.0 - persistence))
            rows.append(
                {
                    "position": name,
                    "mu": float(self.mu[j]),
                    "omega": float(self.omega[j]),
                    "alpha": float(self.alpha[j]),
                    "beta": float(self.beta[j]),
                    "persistence": persistence,
                    "unconditional_variance": unconditional,
                    "unconditional_volatility_annual": math.sqrt(unconditional * PERIODS_PER_YEAR),
                    "start_volatility_annual": math.sqrt(
                        float(self.sigma2_start[j]) * PERIODS_PER_YEAR
                    ),
                    "half_life": fit.get("half_life"),
                    "at_stationarity_bound": fit.get("at_stationarity_bound"),
                    "constant_variance": fit.get("constant_variance"),
                    "loglik": fit.get("loglik"),
                    "iterations": fit.get("iterations"),
                }
            )
        return {
            "positions": rows,
            "correlation": {
                "kind": "constant conditional correlation of the standardized residuals",
                "matrix": _matrix(self.correlation),
            },
            "stationarity_margin": STATIONARITY_MARGIN,
            "starting_points": [list(p) for p in GARCH_STARTS],
        }


# ---------------------------------------------------------------- DCC-GARCH


def _dcc_path(z: np.ndarray, qbar: np.ndarray, a: float, b: float):
    """Q_(T+1) and half the correlation part of the negative quasi-likelihood.

    Each element of Q follows the linear recursion Q_t = (1 - a - b) Qbar
    + a z_(t-1) z_(t-1)' + b Q_(t-1) with Q_1 = Qbar, so all of them are filtered at
    once; R_t, its log-determinant and z_t' R_t^-1 z_t are then batched."""
    periods, assets = z.shape
    zz = z[:, :, None] * z[:, None, :]
    constant = (1.0 - a - b) * qbar
    drive = (constant + a * zz[:-1]).reshape(periods - 1, assets * assets)
    rest, _ = signal.lfilter(
        [1.0], [1.0, -b], drive, axis=0, zi=(b * qbar).reshape(1, assets * assets)
    )
    q = np.concatenate((qbar[None], rest.reshape(periods - 1, assets, assets)))
    d = np.sqrt(np.einsum("tii->ti", q))
    if not np.all(d > 0):
        return None, math.inf
    r = q / (d[:, :, None] * d[:, None, :])
    sign, logdet = np.linalg.slogdet(r)
    if not np.all(sign > 0):
        return None, math.inf
    quad = np.einsum("ti,ti->t", z, np.linalg.solve(r, z[:, :, None])[:, :, 0])
    loss = 0.5 * float(np.sum(logdet + quad - np.einsum("ti,ti->t", z, z)))
    q_next = constant + a * zz[-1] + b * q[-1]
    return q_next, loss


def _dcc_nll(params, z: np.ndarray, qbar: np.ndarray) -> float:
    persistence, share = (float(v) for v in params)
    a, b = persistence * share, persistence * (1.0 - share)
    _, loss = _dcc_path(z, qbar, a, b)
    return loss if np.isfinite(loss) else 1e300


def fit_dcc(z: np.ndarray) -> dict:
    """Second-stage DCC(1,1) estimates of a and b from standardized residuals z (T x n)."""
    qbar = np.atleast_2d(np.corrcoef(z, rowvar=False))
    bound = 1.0 - STATIONARITY_MARGIN
    best, failures = None, []
    for a0, b0 in DCC_STARTS:
        result = optimize.minimize(
            _dcc_nll,
            np.array([a0 + b0, a0 / (a0 + b0)]),
            args=(z, qbar),
            method="L-BFGS-B",
            bounds=[(0.0, bound), (0.0, 1.0)],
            options={"maxiter": DCC_MAX_ITERATIONS, "ftol": 1e-12},
        )
        if not np.isfinite(result.fun) or result.fun >= 1e299:
            failures.append(str(result.message))
            continue
        if best is None or result.fun < best.fun:
            best = result
    if best is None:
        raise ValueError(
            "DCC estimation did not converge from any of its "
            f"{len(DCC_STARTS)} starting points ({failures[0] if failures else 'no fit'})."
        )
    persistence, share = (float(v) for v in best.x)
    a, b = persistence * share, persistence * (1.0 - share)
    q_next, loss = _dcc_path(z, qbar, a, b)
    return {
        "a": a,
        "b": b,
        "persistence": a + b,
        "qbar": qbar,
        "q_next": q_next,
        "loglik": -loss,
        "iterations": int(best.nit),
        "at_stationarity_bound": a + b >= bound - 1e-6,
        "no_dynamics": a < ALPHA_ZERO,
    }


class DccGarch:
    name = "dcc_garch"

    def __init__(self, garch: Garch, a, b, qbar, q_start, dcc=None, rho=None):
        self.garch = garch
        self.a, self.b = float(a), float(b)
        self.qbar = np.atleast_2d(np.asarray(qbar, dtype=float))
        self.q_start = np.atleast_2d(np.asarray(q_start, dtype=float))
        self.dcc = dcc or {}
        self.rho = rho

    @classmethod
    def fit(cls, data: np.ndarray, names: list[str], rho=None) -> DccGarch:
        if data.shape[1] < 2:
            raise ValueError(
                "The DCC model needs at least two positions: a correlation needs a pair."
            )
        fits = [fit_garch_series(data[:, j], f"position {n}") for j, n in enumerate(names)]
        z = np.column_stack([f.pop("standardized") for f in fits])
        dcc = fit_dcc(z)
        garch = Garch(
            [f["mu"] for f in fits],
            [f["omega"] for f in fits],
            [f["alpha"] for f in fits],
            [f["beta"] for f in fits],
            dcc["qbar"],
            [f["sigma2_next"] for f in fits],
            fits,
        )
        return cls(garch, dcc["a"], dcc["b"], dcc["qbar"], dcc["q_next"], dcc, rho)

    def target(self) -> np.ndarray:
        """Qbar, the long-run correlation the dynamics revert to; with an override,
        every pair's long-run correlation is rho."""
        return _override(self.qbar, self.rho)

    def sampler(self, n: int):
        g = self.garch
        assets = len(g.mu)
        qbar = self.target()
        constant = (1.0 - self.a - self.b) * qbar
        start = self.q_start if self.rho is None else qbar
        q = np.tile(start, (n, 1, 1))
        variance = np.tile(g.sigma2_start, (n, 1))
        a, b = self.a, self.b
        eye = np.eye(assets) * 1e-12

        def step(rng: np.random.Generator) -> np.ndarray:
            nonlocal q, variance
            d = np.sqrt(np.einsum("nii->ni", q))
            r = q / (d[:, :, None] * d[:, None, :])
            root = np.linalg.cholesky(r + eye)
            z = np.einsum("nij,nj->ni", root, rng.standard_normal((n, assets)))
            shock = np.sqrt(variance) * z
            variance = g.omega + g.alpha * shock * shock + g.beta * variance
            q = constant + a * (z[:, :, None] * z[:, None, :]) + b * q
            return g.mu + shock

        return step

    def describe(self, names) -> dict:
        positions = self.garch.describe(names)["positions"]
        d = np.sqrt(np.diag(self.q_start))
        return {
            "positions": positions,
            "correlation": {
                "kind": "dynamic conditional correlation (DCC(1,1)) of the standardized residuals",
                "a": self.a,
                "b": self.b,
                "persistence": self.a + self.b,
                "half_life": (
                    math.log(0.5) / math.log(self.a + self.b) if self.a + self.b > 0 else None
                ),
                # `matrix` is the long-run target, so a reader of the GARCH shape shows it.
                "matrix": _matrix(self.target()),
                "long_run": _matrix(self.target()),
                "start": _matrix(self.q_start / np.outer(d, d)),
                "at_stationarity_bound": self.dcc.get("at_stationarity_bound"),
                "no_dynamics": self.dcc.get("no_dynamics"),
                "loglik": self.dcc.get("loglik"),
                "iterations": self.dcc.get("iterations"),
            },
            "stationarity_margin": STATIONARITY_MARGIN,
            "starting_points": [list(p) for p in DCC_STARTS],
        }


# ---------------------------------------------------------------- regime switching


def _log_densities(data: np.ndarray, means, covariances) -> np.ndarray:
    periods, assets = data.shape
    out = np.empty((periods, 2))
    for k in range(2):
        try:
            lower = np.linalg.cholesky(covariances[k])
        except np.linalg.LinAlgError:
            raise ValueError(
                "The regime-switching fit is degenerate: the covariance of one state is "
                "singular (too few periods in that state for the number of positions)."
            ) from None
        solved = linalg.solve_triangular(lower, (data - means[k]).T, lower=True)
        out[:, k] = -0.5 * (
            assets * math.log(2 * math.pi)
            + 2 * float(np.sum(np.log(np.diag(lower))))
            + np.sum(solved * solved, axis=0)
        )
    return out


def _hamilton(logf: np.ndarray, transition: np.ndarray, start):
    """The Hamilton filter and Kim smoother for two states, in scalar arithmetic."""
    p00, p01 = float(transition[0, 0]), float(transition[0, 1])
    p10, p11 = float(transition[1, 0]), float(transition[1, 1])
    a0, a1 = float(start[0]), float(start[1])
    lf0, lf1 = logf[:, 0].tolist(), logf[:, 1].tolist()
    periods = len(lf0)
    pred0, pred1, filt0, filt1 = [0.0] * periods, [0.0] * periods, [0.0] * periods, [0.0] * periods
    loglik = 0.0
    exp, log = math.exp, math.log
    for t in range(periods):
        c = lf0[t] if lf0[t] > lf1[t] else lf1[t]
        j0, j1 = a0 * exp(lf0[t] - c), a1 * exp(lf1[t] - c)
        total = j0 + j1
        if not total > 0:
            raise ValueError(
                "The regime-switching filter is degenerate: a period has zero likelihood."
            )
        loglik += log(total) + c
        pred0[t], pred1[t] = a0, a1
        f0, f1 = j0 / total, j1 / total
        filt0[t], filt1[t] = f0, f1
        a0, a1 = f0 * p00 + f1 * p10, f0 * p01 + f1 * p11
    smooth0, smooth1 = [0.0] * periods, [0.0] * periods
    smooth0[-1], smooth1[-1] = filt0[-1], filt1[-1]
    n00 = n01 = n10 = n11 = 0.0
    for t in range(periods - 2, -1, -1):
        r0 = smooth0[t + 1] / max(pred0[t + 1], 1e-300)
        r1 = smooth1[t + 1] / max(pred1[t + 1], 1e-300)
        s00, s01 = filt0[t] * p00 * r0, filt0[t] * p01 * r1
        s10, s11 = filt1[t] * p10 * r0, filt1[t] * p11 * r1
        smooth0[t], smooth1[t] = s00 + s01, s10 + s11
        n00, n01, n10, n11 = n00 + s00, n01 + s01, n10 + s10, n11 + s11
    return {
        "loglik": loglik,
        "smoothed": np.column_stack([smooth0, smooth1]),
        "transitions": np.array([[n00, n01], [n10, n11]]),
        "next": np.array([a0, a1]),
    }


def _initial_regimes(data: np.ndarray):
    periods, assets = data.shape
    z = (data - data.mean(axis=0)) / data.std(axis=0)
    level = np.mean(z * z, axis=1)
    sums = np.cumsum(np.concatenate(([0.0], level)))
    t = np.arange(1, periods + 1)
    lag = np.maximum(t - INIT_WINDOW, 0)
    trailing = (sums[t] - sums[lag]) / (t - lag)
    turbulent = trailing > np.quantile(trailing, INIT_QUANTILE)
    groups = [data[~turbulent], data[turbulent]]
    if min(len(g) for g in groups) <= assets:
        raise ValueError(
            "The regime-switching initialisation leaves a state with no more periods "
            f"than the {assets} positions: use a longer history or fewer positions."
        )
    means = [g.mean(axis=0) for g in groups]
    covariances = [np.atleast_2d(np.cov(g, rowvar=False, ddof=0)) for g in groups]
    return means, covariances


class RegimeSwitching:
    name = "regime_switching"
    INITIALISATION = (
        f"Deterministic: a period starts in the turbulent state when the {INIT_WINDOW}-period "
        "trailing mean of its squared standardized returns (averaged over positions) is "
        f"above its {INIT_QUANTILE:.0%} quantile, in the calm state otherwise; the "
        "states' means and covariances start at those groups' sample moments, P at "
        f"{INIT_STAY} on the diagonal and the first period's state probabilities at 1/2."
    )

    def __init__(
        self,
        transition,
        means,
        covariances,
        start,
        loglik=None,
        iterations=None,
        converged=True,
        weights=None,
        rho=None,
    ):
        self.transition = np.asarray(transition, dtype=float)
        self.means = [np.asarray(m, dtype=float) for m in means]
        self.covariances = [np.atleast_2d(np.asarray(c, dtype=float)) for c in covariances]
        self.start = np.asarray(start, dtype=float)
        self.loglik = loglik
        self.iterations = iterations
        self.converged = converged
        self.weights = weights
        self.rho = rho

    @classmethod
    def fit(cls, data: np.ndarray, names: list[str], rho=None) -> RegimeSwitching:
        periods, assets = data.shape
        means, covariances = _initial_regimes(data)
        transition = np.array([[INIT_STAY, 1 - INIT_STAY], [1 - INIT_STAY, INIT_STAY]])
        start = np.array([0.5, 0.5])
        previous, converged, iteration, state = -math.inf, False, 0, None
        for iteration in range(1, EM_MAX_ITERATIONS + 1):
            state = _hamilton(_log_densities(data, means, covariances), transition, start)
            loglik = state["loglik"]
            if abs(loglik - previous) <= EM_TOLERANCE * (1.0 + abs(loglik)):
                converged = True
                break
            previous = loglik
            smoothed = state["smoothed"]
            weight = smoothed.sum(axis=0)
            means = [smoothed[:, k] @ data / weight[k] for k in range(2)]
            covariances = []
            for k in range(2):
                centred = data - means[k]
                covariances.append((centred * smoothed[:, k, None]).T @ centred / weight[k])
            counts = state["transitions"]
            transition = counts / counts.sum(axis=1, keepdims=True)
            start = smoothed[0]
        if not converged:
            raise ValueError(
                f"The regime-switching EM did not converge in {EM_MAX_ITERATIONS} "
                "iterations; the model is not used."
            )
        weight = state["smoothed"].sum(axis=0)
        least = max(2 * (assets + 1), 20)
        if weight.min() < least:
            raise ValueError(
                "The regime-switching fit is degenerate: one state holds "
                f"{weight.min():.1f} periods' weight, fewer than the {least} it needs for "
                f"{assets} position(s). The history shows no second regime that EM can "
                "separate; choose another model."
            )
        order = [0, 1]
        if np.trace(covariances[0]) > np.trace(covariances[1]):
            order = [1, 0]
        return cls(
            transition[np.ix_(order, order)],
            [means[k] for k in order],
            [covariances[k] for k in order],
            state["next"][order],
            loglik=state["loglik"],
            iterations=iteration,
            converged=True,
            weights=weight[order],
            rho=rho,
        )

    def stationary(self) -> np.ndarray:
        p01, p10 = self.transition[0, 1], self.transition[1, 0]
        if p01 + p10 <= 0:
            return np.array([0.5, 0.5])
        return np.array([p10, p01]) / (p01 + p10)

    def sampler(self, n: int):
        roots = [square_root(_override(c, self.rho)) for c in self.covariances]
        means, transition, start = self.means, self.transition, self.start
        assets = len(means[0])

        class Step:
            state = None

            def __call__(self, rng: np.random.Generator) -> np.ndarray:
                u = rng.random(n)
                if self.state is None:
                    self.state = u < start[1]
                else:
                    self.state = np.where(self.state, u < transition[1, 1], u < transition[0, 1])
                z = rng.standard_normal((n, assets))
                calm = means[0] + z @ roots[0].T
                turbulent = means[1] + z @ roots[1].T
                return np.where(self.state[:, None], turbulent, calm)

        return Step()

    def describe(self, names) -> dict:
        names = _names(names, len(self.means[0]))
        stationary = self.stationary()
        regimes = []
        for k, label in enumerate(("calm", "turbulent")):
            cov = self.covariances[k]
            sd = np.sqrt(np.clip(np.diag(cov), 0.0, None))
            stay = float(self.transition[k, k])
            regimes.append(
                {
                    "label": label,
                    "mean": {n: float(v) for n, v in zip(names, self.means[k])},
                    "volatility_annual": {
                        n: float(v * math.sqrt(PERIODS_PER_YEAR)) for n, v in zip(names, sd)
                    },
                    "covariance": _matrix(cov),
                    "correlation": _matrix(_correlation_of(cov)),
                    "stationary_probability": float(stationary[k]),
                    "expected_duration": 1.0 / (1.0 - stay) if stay < 1 else None,
                    "weight": None if self.weights is None else float(self.weights[k]),
                    "start_probability": float(self.start[k]),
                }
            )
        return {
            "positions": names,
            "regimes": regimes,
            "transition_matrix": _matrix(self.transition),
            "stationary": [float(v) for v in stationary],
            "start": [float(v) for v in self.start],
            "loglik": self.loglik,
            "iterations": self.iterations,
            "converged": self.converged,
            "tolerance": EM_TOLERANCE,
            "initialisation": self.INITIALISATION,
        }


# ---------------------------------------------------------------- jump diffusion


class JumpDiffusion:
    name = "jump_diffusion"

    def __init__(
        self,
        mu,
        covariance,
        intensity,
        jump_mean,
        jump_std,
        detected=None,
        threshold=None,
        sample=None,
        clean_periods=None,
        rho=None,
    ):
        self.mu = np.asarray(mu, dtype=float)
        self.covariance = np.atleast_2d(np.asarray(covariance, dtype=float))
        self.intensity = np.asarray(intensity, dtype=float)
        self.jump_mean = np.asarray(jump_mean, dtype=float)
        self.jump_std = np.asarray(jump_std, dtype=float)
        self.detected = detected
        self.threshold = threshold
        self.sample = sample
        self.clean_periods = clean_periods
        self.rho = rho

    @classmethod
    def fit(cls, data: np.ndarray, names: list[str], threshold: float, rho=None):
        periods, assets = data.shape
        median = np.median(data, axis=0)
        spread = MAD_SCALE * np.median(np.abs(data - median), axis=0)
        for j, name in enumerate(names):
            if not spread[j] > 0:
                raise ValueError(
                    f"Position {name} has a zero median absolute deviation (at least half "
                    "its returns are equal): the jump threshold is undefined."
                )
        flags = np.abs(data - median) > threshold * spread
        clean = ~flags.any(axis=1)
        least = max(2 * (assets + 1), 30)
        if clean.sum() < least:
            raise ValueError(
                f"Only {int(clean.sum())} periods have no jump in any position; the "
                f"diffusion needs at least {least}. Raise the jump threshold."
            )
        mu = data[clean].mean(axis=0)
        covariance = np.atleast_2d(np.cov(data[clean], rowvar=False, ddof=1))
        detected = flags.sum(axis=0)
        jump_mean, jump_std = np.zeros(assets), np.zeros(assets)
        for j in range(assets):
            if detected[j]:
                sizes = data[flags[:, j], j] - mu[j]
                jump_mean[j], jump_std[j] = sizes.mean(), sizes.std()
        return cls(
            mu,
            covariance,
            detected / periods,
            jump_mean,
            jump_std,
            detected=[int(d) for d in detected],
            threshold=threshold,
            sample=(data.mean(axis=0), data.var(axis=0, ddof=1)),
            clean_periods=int(clean.sum()),
            rho=rho,
        )

    def sampler(self, n: int):
        root = square_root(_override(self.covariance, self.rho))
        mu, lam, jump_mean, jump_std = self.mu, self.intensity, self.jump_mean, self.jump_std
        assets = len(mu)

        def step(rng: np.random.Generator) -> np.ndarray:
            diffusion = rng.standard_normal((n, assets)) @ root.T
            counts = rng.poisson(lam, (n, assets))
            sizes = rng.standard_normal((n, assets))
            return mu + diffusion + counts * jump_mean + np.sqrt(counts) * jump_std * sizes

        return step

    def describe(self, names) -> dict:
        names = _names(names, len(self.mu))
        rows = []
        for j, name in enumerate(names):
            lam, mj, sj = (
                float(self.intensity[j]),
                float(self.jump_mean[j]),
                float(self.jump_std[j]),
            )
            variance = float(self.covariance[j, j])
            jumps = self.detected[j] if self.detected is not None else None
            none = jumps == 0
            rows.append(
                {
                    "position": name,
                    "diffusion_mean": float(self.mu[j]),
                    "diffusion_volatility_annual": math.sqrt(variance * PERIODS_PER_YEAR),
                    "intensity": lam,
                    "intensity_per_year": lam * PERIODS_PER_YEAR,
                    "jumps_detected": jumps,
                    "jump_mean": None if none else mj,
                    "jump_std": None if none else sj,
                    "implied_mean": float(self.mu[j]) + lam * mj,
                    "implied_variance": variance + lam * (sj * sj + mj * mj),
                    "sample_mean": None if self.sample is None else float(self.sample[0][j]),
                    "sample_variance": None if self.sample is None else float(self.sample[1][j]),
                }
            )
        return {
            "positions": rows,
            "threshold": self.threshold,
            "mad_scale": MAD_SCALE,
            "clean_periods": self.clean_periods,
            "diffusion_correlation": _matrix(_correlation_of(self.covariance)),
        }


# ---------------------------------------------------------------- copulas


def _kendall_correlation(data: np.ndarray):
    """rho_ij = sin(pi tau_ij / 2), made positive definite when it is not."""
    assets = data.shape[1]
    tau = np.eye(assets)
    for i in range(assets):
        for j in range(i + 1, assets):
            value = float(stats.kendalltau(data[:, i], data[:, j]).statistic)
            if not math.isfinite(value):
                raise ValueError("Kendall's tau is undefined for a pair of positions.")
            tau[i, j] = tau[j, i] = value
    rho = np.sin(math.pi * tau / 2)
    np.fill_diagonal(rho, 1.0)
    values, vectors = np.linalg.eigh(rho)
    smallest = float(values.min())
    adjusted = smallest < MIN_EIGENVALUE
    if adjusted:
        rho = (vectors * np.maximum(values, MIN_EIGENVALUE)) @ vectors.T
        scale = np.sqrt(np.diag(rho))
        rho = rho / np.outer(scale, scale)
        np.fill_diagonal(rho, 1.0)
    return tau, rho, adjusted, smallest


def _pseudo_observations(data: np.ndarray) -> np.ndarray:
    return stats.rankdata(data, axis=0) / (data.shape[0] + 1)


def t_copula_loglik(nu: float, u: np.ndarray, rho: np.ndarray) -> float:
    """sum_t log c(u_t; nu, R): the multivariate t density over its marginals."""
    x = special.stdtrit(nu, u)
    d = x.shape[1]
    inverse = np.linalg.inv(rho)
    _, logdet = np.linalg.slogdet(rho)
    q = np.einsum("ij,jk,ik->i", x, inverse, x)
    joint = (
        special.gammaln((nu + d) / 2)
        - special.gammaln(nu / 2)
        - d / 2 * math.log(nu * math.pi)
        - 0.5 * logdet
        - (nu + d) / 2 * np.log1p(q / nu)
    )
    margins = (
        special.gammaln((nu + 1) / 2)
        - special.gammaln(nu / 2)
        - 0.5 * math.log(nu * math.pi)
        - (nu + 1) / 2 * np.log1p(x * x / nu)
    )
    return float(np.sum(joint) - np.sum(margins))


def gaussian_copula_loglik(u: np.ndarray, rho: np.ndarray) -> float:
    x = special.ndtri(u)
    _, logdet = np.linalg.slogdet(rho)
    inner = np.linalg.inv(rho) - np.eye(rho.shape[0])
    return float(-0.5 * len(x) * logdet - 0.5 * np.einsum("ij,jk,ik->", x, inner, x))


def _fit_nu(u: np.ndarray, rho: np.ndarray):
    grid = [t_copula_loglik(nu, u, rho) for nu in NU_GRID]
    best = int(np.argmax(grid))
    low = NU_GRID[max(best - 1, 0)]
    high = NU_GRID[min(best + 1, len(NU_GRID) - 1)]
    result = optimize.minimize_scalar(
        lambda nu: -t_copula_loglik(nu, u, rho),
        bounds=(low, high),
        method="bounded",
        options={"xatol": 1e-4, "maxiter": 200},
    )
    if not result.success:
        raise ValueError(f"The t copula's degrees of freedom did not converge ({result.message}).")
    nu, loglik = float(result.x), -float(result.fun)
    if grid[best] > loglik:  # the grid point itself is better than the interior search
        nu, loglik = NU_GRID[best], grid[best]
    return nu, loglik, [[g, float(v)] for g, v in zip(NU_GRID, grid)], int(result.nfev)


class Copula:
    def __init__(
        self,
        family,
        correlation,
        nu,
        history,
        tau=None,
        adjusted=False,
        smallest=None,
        loglik=None,
        gaussian_loglik=None,
        profile=None,
        evaluations=None,
        rho=None,
    ):
        self.family = family
        self.name = "t_copula" if family == "t" else "gaussian_copula"
        self.correlation = np.atleast_2d(np.asarray(correlation, dtype=float))
        self.nu = None if family == "gaussian" else float(nu)
        self.sorted = np.sort(np.asarray(history, dtype=float), axis=0)
        self.tau = tau
        self.adjusted = adjusted
        self.smallest = smallest
        self.loglik = loglik
        self.gaussian_loglik = gaussian_loglik
        self.profile = profile
        self.evaluations = evaluations
        self.rho = rho

    @classmethod
    def fit(cls, data: np.ndarray, names: list[str], family: str, rho=None) -> Copula:
        if data.shape[1] < 2:
            raise ValueError(
                "A copula joins two or more marginals: it needs at least two positions."
            )
        tau, correlation, adjusted, smallest = _kendall_correlation(data)
        u = _pseudo_observations(data)
        gaussian = gaussian_copula_loglik(u, correlation)
        nu = loglik = profile = evaluations = None
        if family == "t":
            nu, loglik, profile, evaluations = _fit_nu(u, correlation)
        return cls(
            family,
            correlation,
            nu,
            data,
            tau=tau,
            adjusted=adjusted,
            smallest=smallest,
            loglik=gaussian if family == "gaussian" else loglik,
            gaussian_loglik=gaussian,
            profile=profile,
            evaluations=evaluations,
            rho=rho,
        )

    def uniforms(self, rng: np.random.Generator, n: int, root=None) -> np.ndarray:
        if root is None:
            root = square_root(_override(self.correlation, self.rho))
        z = rng.standard_normal((n, self.correlation.shape[0])) @ root.T
        if self.family == "t":
            z = z * np.sqrt(self.nu / rng.chisquare(self.nu, n))[:, None]
            return special.stdtr(self.nu, z)
        return special.ndtr(z)

    def sampler(self, n: int):
        root = square_root(_override(self.correlation, self.rho))
        periods, assets = self.sorted.shape
        columns = np.arange(assets)

        def step(rng: np.random.Generator) -> np.ndarray:
            u = self.uniforms(rng, n, root)
            index = np.clip(np.ceil(u * periods).astype(np.int64) - 1, 0, periods - 1)
            return self.sorted[index, columns]

        return step

    def describe(self, names) -> dict:
        names = _names(names, self.correlation.shape[0])
        out = {
            "family": self.family,
            "positions": names,
            "correlation": _matrix(self.correlation),
            "kendall_tau": None if self.tau is None else _matrix(self.tau),
            "correlation_adjusted": self.adjusted,
            "smallest_eigenvalue": self.smallest,
            "pseudo_loglik": self.loglik,
            "marginals": "empirical: the inverse of each position's empirical distribution",
        }
        if self.family == "t":
            out |= {
                "nu": self.nu,
                "nu_bounds": list(NU_BOUNDS),
                "nu_at_bound": self.nu is not None
                and (self.nu <= NU_BOUNDS[0] + 1e-3 or self.nu >= NU_BOUNDS[1] - 1e-3),
                "gaussian_pseudo_loglik": self.gaussian_loglik,
                "profile": self.profile,
                "evaluations": self.evaluations,
            }
        return out


# ---------------------------------------------------------------- dispatch and report


def fit(model: str, data, names=None, correlation: float | None = None, jump_threshold=None):
    """Estimate `model` on the T x n history; `correlation` is the stressed override."""
    data = np.atleast_2d(np.asarray(data, dtype=float))
    if data.shape[0] == 1 and data.shape[1] > 1 and names is None:
        data = data.T
    names = _names(names, data.shape[1])
    _check(model, data, names)
    if model == "garch":
        return Garch.fit(data, names, correlation)
    if model == "dcc_garch":
        return DccGarch.fit(data, names, correlation)
    if model == "regime_switching":
        return RegimeSwitching.fit(data, names, correlation)
    if model == "jump_diffusion":
        threshold = DEFAULT_JUMP_THRESHOLD if jump_threshold is None else jump_threshold
        return JumpDiffusion.fit(data, names, threshold, correlation)
    if model in ("gaussian_copula", "t_copula"):
        family = "t" if model == "t_copula" else "gaussian"
        return Copula.fit(data, names, family, correlation)
    raise ValueError(f"Unknown fitted model {model}.")


ESTIMATORS = {
    "dcc_garch": (
        "Engle's two-step estimator. Step 1, per position: GARCH(1,1) by Gaussian maximum "
        "likelihood, as for the GARCH model. Step 2: Qbar = the sample correlation of the "
        "standardized residuals z; a and b maximize -1/2 sum_t (log|R_t| + z_t' R_t^-1 z_t "
        "- z_t' z_t) by L-BFGS-B in p = a + b and s = a / p from fixed starting points, "
        f"subject to a, b >= 0 and a + b <= 1 - {STATIONARITY_MARGIN:g}."
    ),
    "garch": (
        "Per position: mu = sample mean; omega, alpha, beta by Gaussian maximum likelihood "
        "(L-BFGS-B with an analytic gradient from three fixed starting points, on the "
        "series scaled to unit variance, sigma2_1 = sample variance, in p = alpha + beta "
        "and s = alpha / p), subject to omega > 0, alpha >= 0, beta >= 0 and "
        f"alpha + beta <= 1 - {STATIONARITY_MARGIN:g}. A position fitted at alpha = 0 is "
        "the constant-variance case alpha = beta = 0 (beta is not identified there), "
        "flagged. Constant correlation: the sample correlation of eps_t / sigma_t."
    ),
    "regime_switching": (
        "EM with the Hamilton filter and Kim smoother for a two-state Gaussian with full "
        "covariances, until the log-likelihood changes by at most "
        f"{EM_TOLERANCE:g} (1 + |log L|), at most {EM_MAX_ITERATIONS} iterations. "
        f"{RegimeSwitching.INITIALISATION}"
    ),
    "jump_diffusion": (
        "Threshold rule per position: a return is a jump when |r - median| > k x 1.4826 "
        "MAD; lambda = flagged periods / T; mu_J, sigma_J = mean and standard deviation "
        "(ddof = 0) of the flagged returns less the diffusion mean; mu, Sigma = sample "
        "mean and covariance (ddof = 1) of the periods where no position jumped."
    ),
    "gaussian_copula": (
        "Pseudo-observations u = rank / (T + 1); correlation rho_ij = sin(pi tau_ij / 2) "
        "from Kendall's tau-b, projected to the nearest positive definite correlation "
        f"(eigenvalues floored at {MIN_EIGENVALUE:g}, unit diagonal) when needed."
    ),
    "t_copula": (
        "As the Gaussian copula for the correlation; nu maximizes the copula "
        f"pseudo-log-likelihood with that correlation fixed, over the grid {list(NU_GRID)} "
        "then a bounded scalar search between the best point's neighbours, within "
        f"[{NU_BOUNDS[0]:g}, {NU_BOUNDS[1]:g}]."
    ),
}
SIMULATION = {
    "dcc_garch": (
        "Each path starts at each position's one-step-ahead variance and at Q_(T+1); per "
        "period R = diag(Q)^-1/2 Q diag(Q)^-1/2, z = L e with L L' = R and e ~ N(0, I), "
        "eps = sigma z; then the variances follow their GARCH recursions and Q = "
        "(1 - a - b) Qbar + a z z' + b Q. With a correlation override, Qbar has every "
        "pair at rho and each path starts from it."
    ),
    "garch": (
        "Each path starts at the one-step-ahead variance sigma2_(T+1) of each position; "
        "eps = sigma z with z ~ N(0, C); the variance then follows the fitted recursion."
    ),
    "regime_switching": (
        "Each path's first state is drawn from the filtered one-step-ahead probabilities, "
        "then follows the fitted transition matrix; returns are N(mu_s, Sigma_s)."
    ),
    "jump_diffusion": (
        "Per period and position: mu + (A z)_i + N_i mu_J + sqrt(N_i) sigma_J e_i, N_i ~ "
        "Poisson(lambda_i), A A' = Sigma; jumps independent across positions and periods."
    ),
    "gaussian_copula": (
        "u = Phi(A z), A A' = R; each position's return is its empirical quantile at u: "
        "the k-th smallest historical return, k = ceil(T u)."
    ),
    "t_copula": (
        "u = t_nu(A z sqrt(nu / W)), W ~ chi-square(nu) once per path and period; each "
        "position's return is its empirical quantile at u (k = ceil(T u))."
    ),
}
ASSUMPTIONS = {
    "dcc_garch": [
        "Each position's conditional variance follows its own GARCH(1,1).",
        "Conditional correlations follow one DCC(1,1) recursion shared by every pair, "
        "reverting to the sample correlation of the standardized residuals.",
        "Innovations are jointly normal given the correlation; the mean return is constant.",
    ],
    "garch": [
        "Each position's conditional variance follows its own GARCH(1,1); innovations are "
        "jointly normal with a constant correlation.",
        "The mean return is constant (the sample mean); there is no leverage effect.",
    ],
    "regime_switching": [
        "Two unobserved states follow a first-order Markov chain with constant transition "
        "probabilities; returns are independent given the state.",
        "Within a state, returns are multivariate normal with that state's mean and covariance.",
    ],
    "jump_diffusion": [
        "Returns are a Gaussian diffusion plus compound Poisson jumps with normal sizes.",
        "Jumps are independent across positions (no common jumps) and of the diffusion.",
    ],
    "gaussian_copula": [
        "Each position's return distribution is its empirical distribution; dependence is "
        "a Gaussian copula.",
        "Periods are independent and identically distributed.",
    ],
    "t_copula": [
        "Each position's return distribution is its empirical distribution; dependence is "
        "a Student t copula, which has symmetric tail dependence.",
        "Periods are independent and identically distributed.",
    ],
}
LIMITATIONS = {
    "dcc_garch": [
        "Two-step estimation: the correlation stage treats the GARCH estimates as known, "
        "so its standard errors understate the uncertainty.",
        "One pair of (a, b) drives every correlation; pairs that move at different speeds "
        "are not modelled, and correlations do not respond asymmetrically to falls.",
        "A fit with a near 0 has no correlation dynamics and is flagged; one at the "
        "stationarity bound is flagged too.",
        "Gaussian quasi-likelihood: fat-tailed innovations are not modelled.",
    ],
    "garch": [
        "Gaussian quasi-likelihood: fat-tailed innovations are not modelled, so the tails "
        "come from volatility clustering alone.",
        "A fit at the stationarity bound (alpha + beta near 1) is flagged; its "
        "unconditional variance is then large and imprecise.",
        "Without volatility clustering alpha is fitted at 0 and beta is not identified: "
        "such a position is flagged and simulated with a constant variance.",
        "Correlations do not change with volatility (constant conditional correlation).",
    ],
    "regime_switching": [
        "EM finds a local maximum from its deterministic initialisation; another start may "
        "find another one.",
        "Covariances are full: with many positions and few turbulent periods the "
        "turbulent state is poorly estimated, and a degenerate state is refused.",
    ],
    "jump_diffusion": [
        "The threshold rule misses jumps smaller than k robust standard deviations and "
        "counts the diffusion's own tail beyond it as jumps; at most one jump per period "
        "is identified.",
        "sigma_J includes the diffusion noise of the jump periods, and the diffusion is "
        "estimated without the jump periods; with few jumps the sizes are imprecise.",
        "Joint jumps across positions are not modelled, which understates joint crashes.",
    ],
    "gaussian_copula": [
        "No draw lies outside a position's historical range: the marginals are empirical.",
        "The Gaussian copula has no tail dependence.",
    ],
    "t_copula": [
        "No draw lies outside a position's historical range: the marginals are empirical.",
        "One nu governs every pair's tail dependence; at a bound of its range the data "
        "favour a heavier or a Gaussian dependence than the range allows.",
    ],
}


def summary(fitted, names, observations: int) -> dict:
    """The fit as a report records it: estimator, parameters, simulation, assumptions."""
    name = fitted.name
    return {
        "model": name,
        "label": LABELS[name],
        "observations": observations,
        "estimator": ESTIMATORS[name],
        "parameters": fitted.describe(names),
        "simulation": SIMULATION[name],
        "correlation_override": fitted.rho,
        "assumptions": ASSUMPTIONS[name],
        "limitations": LIMITATIONS[name],
        "references": REFERENCES[name],
    }
