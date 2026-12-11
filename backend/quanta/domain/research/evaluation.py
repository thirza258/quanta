"""Per-window measures a stored metric dictionary does not hold (labs M18A, PRD §6.2 D).

A run's metric dictionaries come from a 600-point equity curve and the summary of each
window, so they cannot give drawdown durations, costs paid or prediction scores. These
are measured here, on the full daily series of each window, while the run still has its
signals:

- **Drawdown duration and recovery.** `quanta.domain.risk.performance.drawdown`, the risk
  lab's definition, on the window's daily returns: the maximum drawdown's duration counts
  bars from its peak to the first bar whose wealth regains the peak (within
  `RECOVERY_TOLERANCE`), its time to recovery bars from its trough to that bar. Both are
  None when the window ends below the peak; `underwater` then counts the bars since it.
- **Costs paid.** Commission plus slippage on the window's fills. Slippage paid on a fill
  is quantity x |fill price - the bar's open|. `bps_of_notional` divides the costs by the
  traded notional; `bps_per_year` by the average equity (the initial capital and each
  close) and the window's length in years (bars / 252).
- **Directional prediction.** A rule is not a fitted classifier, so its signal is read as
  one: the signal at the close of bar t (long = 1, cash = 0) predicts whether the next
  close-to-close return, close[t + 1] / close[t] - 1, is positive. A zero return is "not
  up". Only pairs whose two closes both lie in the window count, so the last in-sample
  label never reads the first test bar. Accuracy, precision, recall and F1 of "up" come
  from scikit-learn on these pairs.
- **AUC** needs a continuous score and **calibration** (the Brier score and a reliability
  table) a probability. The sandbox accepts long/cash signals only (0 or 1), so neither
  applies to any strategy today: both are None with the reason. `classification` computes
  them when given a score or a probability.

Every value is a JSON-safe float or int, or None when undefined, with the reason in
`notes`. tests/test_research_m18a.py pins each definition against hand-computed values.
"""

from __future__ import annotations

import statistics

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from quanta.domain.research.metrics import PERIODS, evaluate, finite
from quanta.domain.research.validation import folds, segment, stitch
from quanta.domain.risk.performance import drawdown as risk_drawdown

# Bumped when a measure changes. Frozen with a run (`run.spec["evaluation"]`), so a copy
# of a run measures what its original measured, or nothing.
VERSION = 1
RELIABILITY_BINS = 5

NO_SCORE = (
    "Not applicable: the strategy emits long/cash signals (1 or 0), not a continuous "
    "score, so there is no ranking to measure."
)
NO_PROBABILITY = (
    "Not applicable: the strategy outputs long/cash signals, not a probability, so there "
    "is nothing to calibrate."
)
NO_PAIRS = "No prediction: the window has fewer than two bars."


def _number(value) -> float | None:
    """A finite float, or None for NaN and infinities (scikit-learn's zero_division)."""
    return finite(value)


# ---------------------------------------------------------------- drawdown


def drawdown(returns) -> dict:
    """The maximum drawdown with its duration and time to recovery, in bars."""
    found = risk_drawdown(returns)
    periods = len(np.asarray(returns))
    underwater = None
    if not found["recovered"] and found["peak"] is not None:
        underwater = periods - found["peak"]
    return {
        "max_drawdown": _number(found["max_drawdown"]),
        "duration": found["duration_periods"],
        "recovery": found["recovery_periods"],
        "recovered": bool(found["recovered"]),
        "underwater": underwater,
    }


# ---------------------------------------------------------------- costs


def costs(result: dict, bars: list[dict], capital: float) -> dict:
    """Costs paid on one window's fills (`result` is `analytics.backtest` on `bars`)."""
    opens = {bar["time"]: bar["open"] for bar in bars}
    commission = slippage = traded = 0.0
    for trade in result["trades"]:
        commission += trade["commission"]
        slippage += trade["quantity"] * abs(trade["price"] - opens[trade["time"]])
        traded += trade["price"] * trade["quantity"]
    paid = commission + slippage
    equity = [capital] + [point["equity"] for point in result["equity_curve"]]
    average = statistics.fmean(equity)
    years = len(bars) / PERIODS
    return {
        "commission": _number(commission),
        "slippage": _number(slippage),
        "paid": _number(paid),
        "traded": _number(traded),
        "bps_of_notional": _number(paid / traded * 1e4) if traded > 0 else None,
        "bps_per_year": _number(paid / average / years * 1e4)
        if average > 0 and years > 0
        else None,
    }


# ---------------------------------------------------------------- prediction


def directional(signals, closes) -> tuple[np.ndarray, np.ndarray]:
    """(outcomes, predictions) of one window: signal t predicts close[t + 1] > close[t].

    Pairs t = 0 .. m - 2 of an m-bar window, so every outcome lies inside the window."""
    signals = np.asarray(signals, dtype=bool)
    closes = np.asarray(closes, dtype=float)
    if signals.shape != closes.shape:
        raise ValueError("One signal per close is needed.")
    return (closes[1:] > closes[:-1]).astype(int), signals[:-1].astype(int)


def prediction_error(signals, closes) -> float | None:
    """The directional error rate, 1 - accuracy; None with fewer than two bars.

    The prediction-error objective of a study (hpo/study.py) is this value."""
    y_true, y_pred = directional(signals, closes)
    if not len(y_true):
        return None
    return _number(1.0 - accuracy_score(y_true, y_pred))


def reliability(y_true, probability, bins: int = RELIABILITY_BINS) -> list[dict]:
    """The reliability table: equal-width bins of the predicted probability.

    Bin k holds k / bins <= p < (k + 1) / bins; the last bin also holds p = 1. Empty bins
    are listed with no mean or frequency."""
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(probability, dtype=float)
    index = np.minimum((p * bins).astype(int), bins - 1)
    table = []
    for k in range(bins):
        member = index == k
        count = int(member.sum())
        table.append(
            {
                "low": k / bins,
                "high": (k + 1) / bins,
                "count": count,
                "mean_probability": _number(p[member].mean()) if count else None,
                "observed_frequency": _number(y[member].mean()) if count else None,
            }
        )
    return table


def classification(y_true, y_pred, score=None, probability=None) -> dict:
    """Accuracy, precision, recall and F1 of "up", with AUC and calibration when they apply.

    `score` is a continuous ranking (AUC only); `probability` a predicted probability of
    "up" in [0, 1] (AUC, the Brier score and the reliability table)."""
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=int)
    notes: dict[str, str] = {}
    samples = len(y_true)
    out = {
        "samples": samples,
        "up": int(y_true.sum()),
        "long": int(y_pred.sum()),
        "confusion": None,
        "accuracy": None,
        "error_rate": None,
        "precision": None,
        "recall": None,
        "f1": None,
        "auc": None,
        "brier": None,
        "reliability": None,
        "notes": notes,
    }
    if not samples:
        for key in ("accuracy", "error_rate", "precision", "recall", "f1", "auc", "brier"):
            notes[key] = NO_PAIRS
        return out
    tn, fp, fn, tp = (int(v) for v in confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel())
    accuracy = float(accuracy_score(y_true, y_pred))
    out.update(
        confusion={
            "true_positive": tp,
            "false_positive": fp,
            "true_negative": tn,
            "false_negative": fn,
        },
        accuracy=_number(accuracy),
        error_rate=_number(1.0 - accuracy),
        precision=_number(precision_score(y_true, y_pred, zero_division=np.nan)),
        recall=_number(recall_score(y_true, y_pred, zero_division=np.nan)),
        f1=_number(f1_score(y_true, y_pred, zero_division=np.nan)),
    )
    if out["precision"] is None:
        notes["precision"] = "Undefined: the strategy was never long in this window."
    if out["recall"] is None:
        notes["recall"] = "Undefined: no next-period return in this window was up."
    if out["f1"] is None:
        notes["f1"] = "Undefined: no true positive, false positive or false negative."
    ranking = probability if probability is not None else score
    one_class = len(set(y_true.tolist())) < 2
    if ranking is None:
        notes["auc"] = NO_SCORE
    elif one_class:
        notes["auc"] = "Undefined: every next-period return in this window fell in one class."
    else:
        out["auc"] = _number(roc_auc_score(y_true, np.asarray(ranking, dtype=float)))
    if probability is None:
        notes["brier"] = NO_PROBABILITY
    else:
        p = np.asarray(probability, dtype=float)
        if p.shape != y_true.shape or np.any((p < 0) | (p > 1)) or not np.all(np.isfinite(p)):
            raise ValueError("A probability must be one finite value in [0, 1] per prediction.")
        out["brier"] = _number(brier_score_loss(y_true, p, labels=[0, 1]))
        out["reliability"] = reliability(y_true, p)
    return out


# ---------------------------------------------------------------- windows


def window(bars, signals, start: int, end: int, costs_spec) -> dict:
    """Every measure of one configuration on bars [start, end), acting on the close of
    bar start - 1 at its first open, as `validation.segment` does."""
    found = segment(bars, signals, start, end, costs_spec)
    return _measures(bars[start:end], signals[start:end], found, costs_spec.capital)


def _measures(bars, signals, found: dict, capital: float) -> dict:
    y_true, y_pred = directional(signals, [bar["close"] for bar in bars])
    return {
        "bars": len(bars),
        "drawdown": drawdown(found["returns"]),
        "costs": costs(found["result"], bars, capital),
        "prediction": classification(y_true, y_pred),
    }


def run(bars, signal_sets, base_index: int, split: dict, walk: dict, spec) -> dict:
    """The measures of a run's comparison scopes, for its selected and base configurations.

    `full` is the base configuration on the whole history; `selected` and `base` hold
    `in_sample` and `out_of_sample` (the train/test split's windows) and `walk_forward`
    (the stitched test windows, or the base configuration on the same span). A scope the
    run skipped is None."""
    costs_spec = spec.costs
    n = len(bars)
    out = {
        "version": VERSION,
        "full": window(bars, signal_sets[base_index], 0, n, costs_spec),
        "selected": {"in_sample": None, "out_of_sample": None, "walk_forward": None},
        "base": {"in_sample": None, "out_of_sample": None, "walk_forward": None},
    }
    if split.get("status") == "completed":
        cut = split["in_sample"]["bars"]
        chosen = split["selected"]["index"]
        for arm, index in (("selected", chosen), ("base", base_index)):
            out[arm]["in_sample"] = window(bars, signal_sets[index], 0, cut, costs_spec)
            out[arm]["out_of_sample"] = window(bars, signal_sets[index], cut, n, costs_spec)
    if walk.get("status") == "completed":
        validation = spec.validation
        spans = folds(n, validation.train_bars, validation.test_bars, validation.anchored)
        choices = [row["chosen"] for row in walk["folds"]]
        first, end = spans[0][2], spans[-1][3]
        signals, prior = stitch(signal_sets, spans, choices)
        found = evaluate(bars[first:end], signals, costs_spec, prior_signal=prior)
        out["selected"]["walk_forward"] = _measures(
            bars[first:end], signals, found, costs_spec.capital
        )
        out["base"]["walk_forward"] = window(bars, signal_sets[base_index], first, end, costs_spec)
    return out


def tested(bars, selection_signals, data_end: int, signals, cut: int, costs_spec) -> dict:
    """A study trial's measures: its selection window [0, data_end) with the signals it
    gave there, and the test window [cut, n) of its run on the full history."""
    return {
        "version": VERSION,
        "in_sample": window(bars[:data_end], selection_signals, 0, data_end, costs_spec),
        "out_of_sample": window(bars, signals, cut, len(bars), costs_spec),
    }
