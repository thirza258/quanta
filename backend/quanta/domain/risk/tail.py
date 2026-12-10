"""Value at Risk and Expected Shortfall (PRD 7.2 A, 7.4 exercise 1).

**Sign convention.** r is a simple return on NAV; the loss is L = -r. VaR_alpha is the
alpha-quantile of L over the horizon and ES_alpha the mean loss at or beyond it. Both
are positive when they are losses and are never clipped at zero. Amounts are the
fractions times NAV.

**Historical (empirical) rule.** Sort the n losses from largest to smallest,
L(1) >= L(2) >= ... >= L(n), and let k = ceil(n (1 - alpha)). Then VaR = L(k) and
ES = (L(1) + ... + L(k)) / k, so ES >= VaR by construction. For n = 250 and alpha = 0.99,
k = 3: VaR is the third-largest loss. (`analytics.summarize` interpolates its 95 %
display figure instead; the risk lab uses this counting rule throughout, including on
Monte Carlo samples.) Over h > 1 periods the sample is the overlapping h-period
compounded returns, prod(1 + r_s) - 1 over each window: no square-root scaling. A
leveraged portfolio can lose more than its NAV in one period; such a return is floored
at -1 (ruin, absorbing, as in Monte Carlo), so a wiped-out window never compounds into a
gain.

**Parametric normal.** With mean mu and standard deviation sigma of one period's
portfolio return and z = Phi^-1(alpha):
    VaR = -h mu + sqrt(h) sigma z
    ES  = -h mu + sqrt(h) sigma phi(z) / (1 - alpha)
The sqrt(h) rule assumes independent, identically distributed returns, constant
weights and positions linear in returns. It does not hold under autocorrelation,
volatility clustering, positions that change within the horizon, or option-like
payoffs; the historical and Monte Carlo methods do not use it.

**Cornish-Fisher.** The expansion adjusts the quantile of the loss L = -r, so it uses
the skewness of the loss, S_L = -S_r, where S_r is the skewness of returns (a fat left
tail of returns, S_r < 0, is a fat right tail of losses and raises VaR). The excess
kurtosis K is the same for both. `cornish_fisher` takes the return skewness S_r, as
`moments` reports it, and negates it itself. With S = S_L / sqrt(h) and K / h for h
periods (i.i.d.), z is replaced by
    z_cf = z + (z^2 - 1) S / 6 + (z^3 - 3z) K / 24 - (2z^3 - 5z) S^2 / 36,
and its ES integrates the expansion's quantile over the tail, which has the closed form
    ES = -h mu + sqrt(h) sigma phi(z) / (1 - alpha) [1 + S z / 6 + K (z^2 - 1) / 24
                                                    - S^2 (2 z^2 - 1) / 36].
The expansion is valid only where z_cf increases with z (checked with the same S); a
report says when it does not.

**Student t.** A t distribution with nu > 2 degrees of freedom rescaled to standard
deviation sigma: scale s = sqrt(h) sigma sqrt((nu - 2) / nu) and t = t_nu^-1(alpha):
    VaR = -h mu + s t
    ES  = -h mu + s f_nu(t) (nu + t^2) / ((nu - 1)(1 - alpha))
A sum of t variables is not t, so the sqrt(h) scaling is an approximation for h > 1.

**Component VaR (normal).** The Euler allocation
    VaR_i = w_i (-h mu_i + sqrt(h) z (Sigma w)_i / sigma_p)
sums exactly to the portfolio's parametric VaR, and likewise for ES with
phi(z) / (1 - alpha) in place of z.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

# n (1 - alpha) is often an integer in exact arithmetic (n = 20, alpha = 0.95) but lands
# just above it in floating point; without this, ceil would count one loss too many.
_ROUNDING = 1e-9


def tail_count(n: int, alpha: float) -> int:
    """k = ceil(n (1 - alpha)), at least 1 and at most n."""
    return min(n, max(1, math.ceil(n * (1.0 - alpha) - _ROUNDING)))


def historical(returns, alpha: float) -> dict:
    """Empirical VaR and ES of a sample of returns (see the module docstring)."""
    losses = -np.asarray(returns, dtype=float)
    n = len(losses)
    if n == 0:
        raise ValueError("Historical VaR needs at least one return.")
    k = tail_count(n, alpha)
    worst = np.sort(losses)[::-1][:k]
    return {"var": float(worst[-1]), "es": float(np.mean(worst)), "tail_count": k, "sample": n}


def historical_many(returns, alphas) -> dict:
    """`historical` for several confidence levels from one sort."""
    losses = np.sort(-np.asarray(returns, dtype=float))[::-1]
    n = len(losses)
    out = {}
    for alpha in alphas:
        k = tail_count(n, alpha)
        out[alpha] = {
            "var": float(losses[k - 1]),
            "es": float(np.mean(losses[:k])),
            "tail_count": k,
            "sample": n,
        }
    return out


def horizon_returns(returns, horizon: int) -> np.ndarray:
    """Overlapping h-period compounded returns: prod(1 + r_s) - 1 over each window.

    Returns below -1 are floored at -1: wealth that reaches zero stays there."""
    r = np.maximum(np.asarray(returns, dtype=float), -1.0)
    if horizon == 1:
        return r
    if len(r) < horizon:
        raise ValueError(f"The history has fewer than {horizon} periods.")
    windows = np.lib.stride_tricks.sliding_window_view(1.0 + r, horizon)
    return np.prod(windows, axis=1) - 1.0


def normal(mu: float, sigma: float, alpha: float, horizon: int = 1) -> dict:
    mean, scale = horizon * mu, math.sqrt(horizon) * sigma
    z = float(stats.norm.ppf(alpha))
    return {
        "var": -mean + scale * z,
        "es": -mean + scale * float(stats.norm.pdf(z)) / (1.0 - alpha),
        "z": z,
    }


def cornish_fisher(
    mu: float,
    sigma: float,
    return_skew: float,
    excess_kurtosis: float,
    alpha: float,
    horizon: int = 1,
) -> dict:
    """Cornish-Fisher VaR and ES. `return_skew` is the skewness of returns; the expansion
    uses the loss skewness -return_skew (module docstring)."""
    mean, scale = horizon * mu, math.sqrt(horizon) * sigma
    # The loss L = -r: its skewness is minus the returns'; kurtosis is even.
    s, k = -return_skew / math.sqrt(horizon), excess_kurtosis / horizon
    z = float(stats.norm.ppf(alpha))
    z_cf = z + (z**2 - 1) * s / 6 + (z**3 - 3 * z) * k / 24 - (2 * z**3 - 5 * z) * s**2 / 36
    bracket = 1 + s * z / 6 + k * (z**2 - 1) / 24 - s**2 * (2 * z**2 - 1) / 36
    es = -mean + scale * float(stats.norm.pdf(z)) / (1.0 - alpha) * bracket
    # The expansion is a quantile function only where it increases in z. Check its
    # derivative over the tail beyond z (to z = 8, past any confidence level offered).
    grid = np.linspace(z, 8.0, 400)
    slope = 1 + s * grid / 3 + k * (3 * grid**2 - 3) / 24 - s**2 * (6 * grid**2 - 5) / 36
    monotone = bool(np.all(slope > 0))
    return {
        "var": -mean + scale * z_cf,
        "es": es,
        "z": z_cf,
        "return_skew": return_skew,
        "loss_skew": s,
        "excess_kurtosis": k,
        "valid": monotone,
        "note": None
        if monotone
        else (
            "The Cornish-Fisher expansion is not monotone in the tail for this skewness "
            "and kurtosis, so its VaR and ES are unreliable here."
        ),
    }


def student_t(mu: float, sigma: float, nu: float, alpha: float, horizon: int = 1) -> dict:
    if not nu > 2:
        raise ValueError("A Student t with finite variance needs more than 2 degrees of freedom.")
    mean = horizon * mu
    scale = math.sqrt(horizon) * sigma * math.sqrt((nu - 2) / nu)
    t = float(stats.t.ppf(alpha, nu))
    density = float(stats.t.pdf(t, nu))
    return {
        "var": -mean + scale * t,
        "es": -mean + scale * density * (nu + t * t) / ((nu - 1) * (1.0 - alpha)),
        "t": t,
        "dof": nu,
    }


def moments(returns) -> dict:
    """Mean, sample standard deviation (ddof = 1), skewness and excess kurtosis
    (moment estimators, scipy's bias=True) of one period's returns."""
    r = np.asarray(returns, dtype=float)
    deviation = float(np.std(r, ddof=1)) if len(r) > 1 else 0.0
    flat = deviation <= 1e-15
    return {
        "mean": float(np.mean(r)),
        "std": deviation,
        "skew": 0.0 if flat else float(stats.skew(r)),
        "excess_kurtosis": 0.0 if flat else float(stats.kurtosis(r)),
    }


def components(weights, means, covariance, alpha: float, horizon: int = 1) -> dict:
    """Euler (component) VaR and ES under the normal model, per position.

    Returns arrays aligned with `weights`: marginal VaR dVaR/dw_i, component VaR
    w_i dVaR/dw_i and component ES, which sum to the portfolio's normal VaR and ES."""
    w = np.asarray(weights, dtype=float)
    mu = np.asarray(means, dtype=float)
    cov = np.asarray(covariance, dtype=float)
    gradient = cov @ w
    sigma_p = math.sqrt(max(float(w @ gradient), 0.0))
    z = float(stats.norm.ppf(alpha))
    tail = float(stats.norm.pdf(z)) / (1.0 - alpha)
    root = math.sqrt(horizon)
    spread = gradient / sigma_p if sigma_p > 0 else np.zeros_like(w)
    marginal_var = -horizon * mu + root * z * spread
    marginal_es = -horizon * mu + root * tail * spread
    return {
        "sigma": sigma_p,
        "marginal_var": marginal_var,
        "component_var": w * marginal_var,
        "component_es": w * marginal_es,
    }
