"""Return, volatility and drawdown measures of a return series (PRD 7.2 A).

Total return, CAGR, Sharpe, Sortino, Calmar and maximum drawdown come from
`analytics.summarize`, the function every research report and the Strategy lab use, so
the risk lab and the research platform agree on one series. The conventions, the same
as `research.metrics`:

- **Annualisation.** 252 periods a year. Expected return is the arithmetic mean x 252;
  volatility and downside deviation scale by sqrt(252); CAGR is
  (final wealth)^(252 / n) - 1 over n periods.
- **Risk-free rate.** 3 % a year compounded to a rate per period,
  r_f = 1.03^(1/252) - 1, subtracted from the arithmetic mean in Sharpe and Sortino.
  Calmar uses CAGR, not the arithmetic mean, and no risk-free rate.
- **Dispersion.** Volatility is the sample standard deviation (ddof = 1). Downside
  deviation is sqrt(mean(min(r - r_f, 0)^2)): its target is r_f, and it is a root mean
  square over all n periods, not over the periods below the target.
- **Drawdown sign.** Drawdowns here are positive depths below the running peak (the
  risk lab's convention; `summarize` reports them negative). The wealth curve starts at
  1 before the first return. The peak of the deepest drawdown is the last period at
  that level before the trough.
- **Undefined ratios** are None: Sharpe with no dispersion, Sortino with no return below
  r_f, Calmar with no drawdown.

tests/test_risk_lab_m14.py checks every measure against values computed outside the
code.
"""

from __future__ import annotations

import math

import numpy as np

from quanta.domain.analytics import summarize
from quanta.domain.research.metrics import PERIODS, RISK_FREE, RISK_FREE_DAILY, finite

# Wealth within this relative distance of the peak has regained it. The product of the
# returns is computed in floating point, so a series that returns exactly to its peak
# can land a rounding error below it; without the tolerance its recovery went unreported.
RECOVERY_TOLERANCE = 1e-12


def drawdown(returns) -> dict:
    """Maximum drawdown with its peak, trough and recovery, in periods.

    The wealth curve starts at 1 before the first return. `recovery_periods` counts
    periods from the trough until wealth first regains the peak; `duration_periods`
    from the peak to that recovery. Both are None when the curve has not recovered by
    the end of the series. Wealth within RECOVERY_TOLERANCE (relative) of the peak
    counts as having regained it."""
    r = np.asarray(returns, dtype=float)
    curve = np.r_[1.0, np.cumprod(1.0 + r)]
    peaks = np.maximum.accumulate(curve)
    with np.errstate(divide="ignore", invalid="ignore"):
        depth = np.where(peaks > 0, 1.0 - curve / peaks, 0.0)
    trough = int(np.argmax(depth))
    deepest = float(depth[trough])
    if deepest <= 0:
        return {
            "max_drawdown": 0.0,
            "peak": None,
            "trough": None,
            "recovered_at": None,
            "recovery_periods": 0,
            "duration_periods": 0,
            "recovered": True,
        }
    peak = int(np.flatnonzero(curve[: trough + 1] == peaks[trough])[-1])
    after = np.flatnonzero(curve[trough:] >= peaks[trough] * (1.0 - RECOVERY_TOLERANCE))
    recovered = int(trough + after[0]) if len(after) else None
    return {
        "max_drawdown": deepest,
        "peak": peak,
        "trough": trough,
        "recovered_at": recovered,
        "recovery_periods": None if recovered is None else recovered - trough,
        "duration_periods": None if recovered is None else recovered - peak,
        "recovered": recovered is not None,
    }


def summary(returns) -> dict:
    """Every PRD 7.2 A return and risk-adjusted measure of one return series.

    Indexes in `drawdown` count periods on the wealth curve, where 0 is the start."""
    r = np.asarray(returns, dtype=float)
    curve = np.cumprod(1.0 + r).tolist()
    with np.errstate(all="ignore"):
        reference = summarize(curve, curve, [], 1.0)
    mean = float(np.mean(r))
    deviation = float(np.std(r, ddof=1)) if len(r) > 1 else 0.0
    downside = float(np.sqrt(np.mean(np.minimum(r - RISK_FREE_DAILY, 0.0) ** 2)))
    drawdowns = drawdown(r)
    return {
        "periods": int(len(r)),
        "expected_return": finite(mean * PERIODS),
        "expected_return_per_period": finite(mean),
        "total_return": finite(reference["total_return"]),
        "cagr": finite(reference["cagr"]),
        "volatility": finite(deviation * math.sqrt(PERIODS)),
        "downside_deviation": finite(downside * math.sqrt(PERIODS)),
        "sharpe": finite(reference["sharpe"]),
        "sortino": finite(reference["sortino"]),
        "calmar": finite(reference["calmar"]),
        "max_drawdown": finite(drawdowns["max_drawdown"]),
        "drawdown": drawdowns,
        "risk_free": RISK_FREE,
        "risk_free_per_period": RISK_FREE_DAILY,
        "downside_target": "risk_free_per_period",
        "periods_per_year": PERIODS,
    }
