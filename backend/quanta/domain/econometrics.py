"""Inspectable statistical models with explicit synthetic-data provenance."""

import math
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field
from scipy.optimize import minimize
from scipy.stats import t as student_t


class FactorRequest(BaseModel):
    model: Literal["capm", "ff3", "carhart4", "ff5"] = "ff3"
    observations: int = Field(756, ge=60, le=5000)
    seed: int = Field(42, ge=0, le=2**32 - 1)
    noise: float = Field(0.01, gt=0, le=0.1, allow_inf_nan=False)
    # Optional real excess-return observations: first column dependent return;
    # subsequent columns correspond exactly to the selected factor model.
    rows: list[list[float]] | None = Field(None, max_length=5000)
    # Opt-in risk decomposition (milestone M12); off by default, so the response is
    # unchanged unless it is asked for.
    decomposition: bool = False


def _regress(design: np.ndarray, y: np.ndarray) -> dict:
    """OLS coefficients with Newey-West HAC standard errors (factor_model's estimator)."""
    if np.linalg.matrix_rank(design) < design.shape[1]:
        raise ValueError("Factors are perfectly collinear. Remove duplicate or constant columns.")
    # QR/lstsq for stable coefficients; Newey-West HAC sandwich covariance.
    beta = np.linalg.lstsq(design, y, rcond=None)[0]
    residual = y - design @ beta
    n, k = design.shape
    lags = max(1, int(4 * (n / 100) ** (2 / 9)))
    score = design * residual[:, None]
    meat = score.T @ score
    for lag in range(1, lags + 1):
        gamma = score[lag:].T @ score[:-lag]
        meat += (1 - lag / (lags + 1)) * (gamma + gamma.T)
    bread = np.linalg.pinv(design.T @ design)
    covariance = bread @ meat @ bread * n / (n - k)
    se = np.sqrt(np.maximum(np.diag(covariance), 0))
    tstats = np.divide(beta, se, out=np.zeros_like(beta), where=se > 1e-15)
    pvalues = 2 * student_t.sf(np.abs(tstats), df=n - k)
    return {
        "beta": beta,
        "residual": residual,
        "se": se,
        "tstats": tstats,
        "pvalues": pvalues,
        "lags": lags,
        "n": n,
        "k": k,
    }


def _coefficients(names: list[str], fit: dict) -> list[dict]:
    return [
        {
            "factor": name,
            "coefficient": float(b),
            "standard_error": float(s),
            "t_stat": float(t),
            "p_value": float(pv),
            "lower": float(b - 1.96 * s),
            "upper": float(b + 1.96 * s),
        }
        for name, b, s, t, pv in zip(names, fit["beta"], fit["se"], fit["tstats"], fit["pvalues"])
    ]


def factor_model(p: FactorRequest):
    names = {
        "capm": ["Market"],
        "ff3": ["Market", "SMB", "HML"],
        "carhart4": ["Market", "SMB", "HML", "MOM"],
        "ff5": ["Market", "SMB", "HML", "RMW", "CMA"],
    }[p.model]
    rng = np.random.default_rng(p.seed)
    if p.rows is not None:
        raw = np.asarray(p.rows, dtype=float)
        if (
            raw.ndim != 2
            or raw.shape[0] < 60
            or raw.shape[1] != len(names) + 1
            or not np.isfinite(raw).all()
            or np.max(np.abs(raw)) > 10
        ):
            raise ValueError(
                "Supply 60–5,000 finite rows: asset excess return followed by the selected factors, in decimal units."
            )
        y, X = raw[:, 0], raw[:, 1:]
    else:
        X = rng.normal(0.0002, 0.01, (p.observations, len(names)))
        true_beta = np.array([1.1, 0.25, 0.4, 0.15, -0.1])[: len(names)]
        y = 0.0001 + X @ true_beta + rng.normal(0, p.noise, len(X))
    design = np.column_stack([np.ones(len(X)), X])
    fit = _regress(design, y)
    residual, n, k, lags = fit["residual"], fit["n"], fit["k"], fit["lags"]
    total = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1 - float(residual @ residual) / total if total > 1e-15 else 0
    coefficients = _coefficients(["Alpha (daily)"] + names, fit)
    # Chronological ridge comparison. Standardization fits the training fold only.
    split = int(n * 0.75)
    mean, std = X[:split].mean(axis=0), X[:split].std(axis=0)
    std = np.where(std > 1e-12, std, 1)
    train = (X[:split] - mean) / std
    target = y[:split] - y[:split].mean()
    ridge = np.linalg.solve(train.T @ train + 10 * np.eye(len(names)), train.T @ target)
    prediction = (X[split:] - mean) / std @ ridge + y[:split].mean()
    mse = float(np.mean((prediction - y[split:]) ** 2))
    baseline = float(np.mean((y[:split].mean() - y[split:]) ** 2))
    out = {
        "coefficients": coefficients,
        "r_squared": r2,
        "adjusted_r_squared": 1 - (1 - r2) * (n - 1) / (n - k),
        "observations": n,
        "condition_number": float(np.linalg.cond(design)),
        "hac_lags": lags,
        "ridge_oos_r_squared": 1 - mse / baseline if baseline > 1e-15 else None,
        "train_observations": split,
        "test_observations": n - split,
        "residuals": [
            {"index": i, "residual": float(v)} for i, v in enumerate(residual[:: max(1, n // 150)])
        ],
        "provenance": "Uploaded excess-return observations"
        if p.rows
        else "Synthetic factor observations with planted exposures; not historical Fama–French data",
    }
    if p.decomposition:
        out["decomposition"] = decompose(y, X, names, fit)
    return out


# ---------------------------------------------------------------- factor risk (M12)
#
# Extensions of factor_model for the risk lab (docs/RISK_LAB.md, "Factor risk"). They
# reuse its estimator (_regress: OLS with Newey-West standard errors). Estimated
# exposures and ex-ante risk are kept apart from realized attribution:
#
# - decompose: sigma_p^2 = b' Sigma_f b + sigma_e^2 with Euler contributions;
# - attribution: r_t = alpha + sum_k b_k f_k,t + e_t, period by period (realized);
# - rolling_exposures: OLS point estimates over moving windows.

PERIODS_PER_YEAR = 252


def decompose(y, X, names: list[str], fit: dict) -> dict:
    """Ex-ante risk of y from its estimated exposures b and the factor covariance.

    With Sigma_f the sample covariance of the factors and sigma_e^2 the residual
    variance, both with ddof = 1, the in-sample identity sigma_p^2 = b' Sigma_f b +
    sigma_e^2 = var(y) holds exactly, because OLS residuals have mean zero and are
    orthogonal to the factors. Factor k contributes b_k (Sigma_f b)_k to the variance
    and b_k (Sigma_f b)_k / sigma_p to the volatility (Euler); the residual contributes
    sigma_e^2 and sigma_e^2 / sigma_p. Contributions sum to the totals and can be
    negative (a hedge). Concentration is the Herfindahl index of the factors' absolute
    variance-contribution shares."""
    y = np.asarray(y, dtype=float)
    X = np.atleast_2d(np.asarray(X, dtype=float))
    n = len(y)
    b = np.asarray(fit["beta"][1:], dtype=float)
    residual = np.asarray(fit["residual"], dtype=float)
    cov = np.atleast_2d(np.cov(X, rowvar=False, ddof=1))
    sigma_b = cov @ b
    systematic = float(b @ sigma_b)
    residual_var = float(residual @ residual) / (n - 1)
    total = systematic + residual_var
    sigma = math.sqrt(max(total, 0.0))
    var_parts = b * sigma_b
    vol = np.sqrt(np.clip(np.diag(cov), 0, None))
    correlation = cov / np.where(np.outer(vol, vol) > 0, np.outer(vol, vol), 1)
    annual = math.sqrt(PERIODS_PER_YEAR)
    contributions = [
        {
            "factor": name,
            "exposure": float(b[i]),
            "standard_error": float(fit["se"][i + 1]),
            "factor_volatility": float(vol[i]) * annual,
            "marginal_volatility": float(sigma_b[i]) / sigma if sigma > 0 else None,
            "variance_contribution": float(var_parts[i]),
            "share_of_variance": float(var_parts[i]) / total if total > 0 else None,
            "volatility_contribution": float(var_parts[i]) / sigma if sigma > 0 else None,
            "annualized_volatility_contribution": float(var_parts[i]) / sigma * annual
            if sigma > 0
            else None,
        }
        for i, name in enumerate(names)
    ]
    absolute = np.abs(var_parts)
    spread = float(absolute.sum())
    shares = absolute / spread if spread > 0 else np.zeros_like(absolute)
    hhi = float(np.sum(shares**2)) if spread > 0 else None
    order = np.argsort(-absolute, kind="stable")
    return {
        "factor_covariance": {
            "factors": list(names),
            "daily": cov.tolist(),
            "annualized": (cov * PERIODS_PER_YEAR).tolist(),
            "correlation": correlation.tolist(),
            "volatility": (vol * annual).tolist(),
            "estimator": "sample covariance, ddof = 1",
        },
        "total_variance": total,
        "systematic_variance": systematic,
        "residual_variance": residual_var,
        "residual_variance_unbiased": float(residual @ residual) / (n - fit["k"]),
        "volatility": sigma,
        "annualized_volatility": sigma * annual,
        "systematic_volatility": math.sqrt(max(systematic, 0.0)) * annual,
        "residual_volatility": math.sqrt(residual_var) * annual,
        "systematic_share": systematic / total if total > 0 else None,
        "residual_share": residual_var / total if total > 0 else None,
        "contributions": contributions,
        "residual": {
            "variance_contribution": residual_var,
            "share_of_variance": residual_var / total if total > 0 else None,
            "volatility_contribution": residual_var / sigma if sigma > 0 else None,
            "annualized_volatility_contribution": residual_var / sigma * annual
            if sigma > 0
            else None,
        },
        "concentration": {
            "basis": "absolute variance contributions of the factors (residual excluded)",
            "shares": {names[i]: float(shares[i]) for i in range(len(names))},
            "hhi": hhi,
            "effective_number": 1 / hhi if hhi else None,
            "largest": names[int(order[0])] if len(names) and spread > 0 else None,
            "largest_share": float(shares[int(order[0])]) if len(names) and spread > 0 else None,
        },
        "periods_per_year": PERIODS_PER_YEAR,
    }


def fit_factors(y, X, names: list[str]) -> dict:
    """factor_model's estimator on any factors: OLS of y on [1, X], Newey-West errors."""
    y = np.asarray(y, dtype=float)
    X = np.atleast_2d(np.asarray(X, dtype=float))
    if X.shape[0] != len(y) or X.shape[1] != len(names):
        raise ValueError("Each factor needs one return per period of the dependent series.")
    if len(y) < len(names) + 10:
        raise ValueError(f"{len(names)} factors need at least {len(names) + 10} periods.")
    return _regress(np.column_stack([np.ones(len(X)), X]), y)


def factor_risk(y, X, names: list[str], fit: dict | None = None) -> dict:
    """Estimated exposures (with Newey-West errors) and the ex-ante risk decomposition."""
    y = np.asarray(y, dtype=float)
    X = np.atleast_2d(np.asarray(X, dtype=float))
    fit = fit_factors(y, X, names) if fit is None else fit
    design = np.column_stack([np.ones(len(X)), X])
    residual = fit["residual"]
    total = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1 - float(residual @ residual) / total if total > 1e-15 else 0.0
    n, k = fit["n"], fit["k"]
    coefficients = _coefficients(["Alpha (daily)"] + list(names), fit)
    return {
        "alpha": coefficients[0],
        "exposures": coefficients[1:],
        "r_squared": r2,
        "adjusted_r_squared": 1 - (1 - r2) * (n - 1) / (n - k),
        "observations": n,
        "hac_lags": fit["lags"],
        "condition_number": float(np.linalg.cond(design)),
        "risk": decompose(y, X, list(names), fit),
    }


def attribution(y, X, names: list[str], fit: dict, points: int = 150) -> dict:
    """Realized, in-sample return attribution with the full-sample estimates.

    Each period, y_t = alpha + sum_k b_k f_k,t + e_t exactly. Sums are arithmetic (not
    compounded). The exposures are estimated on the same periods, so this explains
    the past; it is not the ex-ante risk of decompose."""
    y = np.asarray(y, dtype=float)
    X = np.atleast_2d(np.asarray(X, dtype=float))
    alpha, b = float(fit["beta"][0]), np.asarray(fit["beta"][1:], dtype=float)
    parts = X * b
    residual = y - alpha - parts.sum(axis=1)
    cumulative = np.cumsum(parts, axis=0)
    stride = max(1, len(y) // points)
    index = list(range(stride - 1, len(y), stride))
    if index[-1] != len(y) - 1:
        index.append(len(y) - 1)
    return {
        "total": float(np.sum(y)),
        "alpha": alpha * len(y),
        "factors": {name: float(cumulative[-1, i]) for i, name in enumerate(names)},
        "residual": float(np.sum(residual)),
        "path": [
            {
                "index": i,
                "total": float(np.sum(y[: i + 1])),
                "alpha": alpha * (i + 1),
                "residual": float(np.sum(residual[: i + 1])),
                **{name: float(cumulative[i, j]) for j, name in enumerate(names)},
            }
            for i in index
        ],
    }


def rolling_exposures(y, X, names: list[str], window: int, step: int) -> list[dict]:
    """OLS exposures over windows of `window` periods ending every `step` periods.

    Point estimates only (no standard errors); the last window ends at the last period."""
    y = np.asarray(y, dtype=float)
    X = np.atleast_2d(np.asarray(X, dtype=float))
    n = len(y)
    ends = list(range(n, window - 1, -step))[::-1]
    out = []
    for end in ends:
        ys, xs = y[end - window : end], X[end - window : end]
        design = np.column_stack([np.ones(window), xs])
        beta = np.linalg.lstsq(design, ys, rcond=None)[0]
        residual = ys - design @ beta
        total = float(np.sum((ys - ys.mean()) ** 2))
        out.append(
            {
                "start": end - window,
                "end": end - 1,
                "alpha": float(beta[0]),
                "exposures": {name: float(beta[i + 1]) for i, name in enumerate(names)},
                "r_squared": 1 - float(residual @ residual) / total if total > 1e-15 else 0.0,
            }
        )
    return out


class PortfolioRequest(BaseModel):
    returns: list[list[float]] = Field(min_length=30, max_length=5000)
    max_weight: float = Field(1, gt=0, le=1, allow_inf_nan=False)


def portfolio(p: PortfolioRequest):
    data = np.asarray(p.returns, dtype=float)
    if (
        data.ndim != 2
        or not 2 <= data.shape[1] <= 20
        or not np.isfinite(data).all()
        or np.max(np.abs(data)) > 10
    ):
        raise ValueError("Use 2–20 assets with finite decimal returns.")
    n = data.shape[1]
    if n * p.max_weight < 1:
        raise ValueError("Weight cap cannot accommodate a fully invested portfolio.")
    covariance = np.cov(data, rowvar=False) * 252
    covariance = 0.9 * covariance + 0.1 * np.diag(np.diag(covariance))
    means = data.mean(axis=0) * 252
    result = minimize(
        lambda w: float(w @ covariance @ w),
        np.ones(n) / n,
        bounds=[(0, p.max_weight)] * n,
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
        method="SLSQP",
    )
    if not result.success:
        raise ValueError("Optimization did not converge.")
    return {
        "weights": result.x.tolist(),
        "expected_return": float(result.x @ means),
        "volatility": math.sqrt(float(result.fun)),
        "covariance_shrinkage": 0.1,
        "note": "Long-only minimum variance; estimates are annualized and in-sample.",
    }
