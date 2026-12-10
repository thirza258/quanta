"""Return, volatility and drawdown measures of a return series (PRD 7.2 A).

Total return, CAGR, Sharpe, Sortino, Calmar and maximum drawdown come from
`analytics.summarize`, the function every research report and the Strategy lab use, so
the risk lab and the research platform agree on one series. The rest follows the same
conventions (`research.metrics`): 252 periods a year, a 3 % annual risk-free rate
compounded to a daily rate, sample standard deviation (ddof = 1), and downside deviation
as the root mean square of min(r - r_f, 0) over all periods, as `summarize` computes it
for Sortino.

Drawdowns here are positive depths below the running peak (the risk lab's convention),
where `summarize` reports them negative.
"""

from __future__ import annotations

import math

import numpy as np

from quanta.domain.analytics import summarize
from quanta.domain.research.metrics import PERIODS, RISK_FREE, RISK_FREE_DAILY, finite


def drawdown(returns) -> dict:
    """Maximum drawdown with its peak, trough and recovery, in periods.

    The wealth curve starts at 1 before the first return. `recovery_periods` counts
    periods from the trough until wealth first regains the peak; `duration_periods`
    from the peak to that recovery. Both are None when the curve has not recovered by
    the end of the series."""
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
    after = np.flatnonzero(curve[trough:] >= peaks[trough])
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
        "periods_per_year": PERIODS,
    }
