"""Nested walk-forward validation, with an embargo and label-horizon purging (labs M6).

The outer loop is walk-forward: its test windows are exactly `validation.folds`. Inside
each outer training window an inner walk-forward loop of train/validation splits picks
the configuration, which is then evaluated once on the untouched outer test window.
Nothing at or after the outer fold's last training sample reaches that choice.

Every split is laid out as four consecutive half-open bar ranges (`Fold`):

    train | purged | embargo | evaluate

- `embargo`: the k bars just before the evaluation window. Neither side uses them.
- `purged`: training samples whose label window [t, t + h] reaches the evaluation
  window (t + h >= its first bar) and that are not already embargoed.
- `train`: the samples left. The gap carved from the nominal training window is
  max(k, h) bars, so the evaluation windows never move.

Under the current strategy contract (signals computed once on the full history,
validation.py) nothing is fitted: an inner training window only positions its
validation window, and purging shortens training by max(0, h - k) bars. The layout is
the per-fold contract a fitted strategy (gap analysis M7) will use: fit on `train`,
predict `evaluate`.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass

from quanta.domain.research.metrics import compact_curve, evaluate
from quanta.domain.research.validation import (
    MIN_TEST,
    best_index,
    decay,
    folds,
    segment,
    span,
    subset,
)

MIN_INNER_VALIDATION = 21
MAX_INNER_FOLDS = 12

Range = tuple[int, int]


@dataclass(frozen=True)
class Fold:
    """One train/evaluate split: consecutive half-open bar ranges."""

    train: Range
    purged: Range
    embargo: Range
    evaluate: Range

    def view(self, evaluate_key: str) -> dict:
        return {
            "train": list(self.train),
            "purged": list(self.purged),
            "embargo": list(self.embargo),
            evaluate_key: list(self.evaluate),
        }


def split(train_start: int, start: int, end: int, embargo: int, horizon: int) -> Fold:
    """The split of [train_start, start) before the window [start, end)."""
    embargo_start = max(train_start, start - embargo)
    train_end = max(train_start, start - max(embargo, horizon))
    return Fold(
        train=(train_start, train_end),
        purged=(train_end, embargo_start),
        embargo=(embargo_start, start),
        evaluate=(start, end),
    )


def outer_folds(n: int, settings) -> list[Fold]:
    """The walk-forward folds, with each training window's gap carved from its end."""
    k, h = settings.nested.embargo_bars, settings.nested.label_horizon_bars
    return [
        split(a, c, d, k, h)
        for a, _, c, d in folds(n, settings.train_bars, settings.test_bars, settings.anchored)
    ]


def inner_folds(start: int, end: int, nested) -> list[Fold]:
    """Walk-forward splits of the training samples [start, end).

    Validation windows are consecutive: the first starts `inner_train_bars` after
    `start`, each is `inner_validation_bars` long, and the last may be shorter but not
    shorter than MIN_INNER_VALIDATION. At most MAX_INNER_FOLDS are kept: the latest,
    closest to the outer test window.
    """
    out = []
    v = start + nested.inner_train_bars
    while v + MIN_INNER_VALIDATION <= end:
        w = min(v + nested.inner_validation_bars, end)
        train_start = start if nested.inner_anchored else v - nested.inner_train_bars
        out.append(split(train_start, v, w, nested.embargo_bars, nested.label_horizon_bars))
        v = w
    return out[-MAX_INNER_FOLDS:]


def _score(bars, signals, inner: list[Fold], costs) -> float | None:
    """Mean validation Sharpe over the inner folds.

    By convention a window where the Sharpe is undefined (the equity never moved: the
    configuration held cash, which earns nothing here) scores 0; otherwise one quiet
    window would disqualify every configuration that sat it out. The convention favours
    sitting a window out over trading it at a slightly negative excess Sharpe, since
    cash itself falls short of the 3% risk-free rate. A configuration undefined on
    every window has no score and, as everywhere else, is never selected on it."""
    sharpes = [segment(bars, signals, *f.evaluate, costs)["metrics"]["sharpe"] for f in inner]
    if all(s is None for s in sharpes):
        return None
    return statistics.fmean(0.0 if s is None else s for s in sharpes)


def _spread(values: list[float]) -> dict:
    defined = [v for v in values if v is not None]
    if not defined:
        return {"min": None, "median": None, "max": None, "mean": None, "stdev": None}
    return {
        "min": min(defined),
        "median": statistics.median(defined),
        "max": max(defined),
        "mean": statistics.fmean(defined),
        "stdev": statistics.stdev(defined) if len(defined) > 1 else None,
    }


def _skipped(reason: str) -> dict:
    return {"status": "skipped", "reason": reason}


def walk_forward(bars, signal_sets, configs, base_index, costs, settings) -> dict:
    nested = settings.nested
    n = len(bars)
    k, h = nested.embargo_bars, nested.label_horizon_bars
    if not settings.walk_forward:
        return _skipped(
            "Nested walk-forward uses the walk-forward windows, and walk-forward validation "
            "was switched off."
        )
    outer = outer_folds(n, settings)
    if len(outer) < 2:
        needed = settings.train_bars + settings.test_bars + MIN_TEST
        return _skipped(
            f"Nested walk-forward needs at least {needed} bars for two outer test windows "
            f"after {settings.train_bars} training bars; the dataset has {n}."
        )
    layouts = [inner_folds(*fold.train, nested) for fold in outer]
    if not all(layouts):
        needed = nested.inner_train_bars + MIN_INNER_VALIDATION + max(k, h)
        shortest = min(fold.evaluate[0] - fold.train[0] for fold in outer)
        return _skipped(
            f"Each outer training window must hold an inner fold: {nested.inner_train_bars} "
            f"inner training bars, at least {MIN_INNER_VALIDATION} validation bars and the "
            f"{max(k, h)}-bar gap before the outer test window, {needed} bars in all. "
            f"The shortest outer training window has {shortest}."
        )

    rows, choices = [], []
    for number, (fold, inner) in enumerate(zip(outer, layouts), start=1):
        # Selection reads the inner validation windows only, all inside fold.train.
        scores = [
            None if signals is None else _score(bars, signals, inner, costs)
            for signals in signal_sets
        ]
        chosen = best_index(
            [None if s is None else {"sharpe": score} for s, score in zip(signal_sets, scores)]
        )
        choices.append(chosen)
        (a, e), (c, d) = fold.train, fold.evaluate
        in_sample = segment(bars, signal_sets[chosen], a, e, costs)["metrics"]
        oos = segment(bars, signal_sets[chosen], c, d, costs)["metrics"]
        base_oos = (
            oos
            if chosen == base_index
            else segment(bars, signal_sets[base_index], c, d, costs)["metrics"]
        )
        rows.append(
            {
                "fold": number,
                "train": span(bars, a, e),
                "test": span(bars, c, d),
                "bars": fold.view("test"),
                "inner": [f.view("validation") for f in inner],
                # In sample with respect to the outer fold: these chose the configuration.
                "inner_validation_sharpes": scores,
                "inner_validation_sharpe": scores[chosen],
                "chosen": chosen,
                "params": configs[chosen],
                "in_sample_sharpe": in_sample["sharpe"],
                "out_of_sample_sharpe": oos["sharpe"],
                "out_of_sample_return": oos["total_return"],
                "base_out_of_sample_sharpe": base_oos["sharpe"],
                "base_out_of_sample_return": base_oos["total_return"],
            }
        )
    # One continuous account across the outer test windows, as in validation.walk_forward:
    # each bar's position is the previous close's signal of the configuration chosen for
    # that bar's fold.
    first, end = outer[0].evaluate[0], outer[-1].evaluate[1]
    owner = [chosen for fold, chosen in zip(outer, choices) for _ in range(*fold.evaluate)]
    stitched = [
        signal_sets[owner[j + 1] if j + 1 < len(owner) else owner[j]][first + j]
        for j in range(end - first)
    ]
    prior = bool(signal_sets[owner[0]][first - 1])
    account = evaluate(bars[first:end], stitched, costs, prior_signal=prior)
    base = segment(bars, signal_sets[base_index], first, end, costs)
    in_sample = [r["in_sample_sharpe"] for r in rows if r["in_sample_sharpe"] is not None]
    mean_in_sample = statistics.fmean(in_sample) if in_sample else None
    inner_scores = [
        r["inner_validation_sharpe"] for r in rows if r["inner_validation_sharpe"] is not None
    ]
    mean_inner = statistics.fmean(inner_scores) if inner_scores else None
    oos_sharpes = [r["out_of_sample_sharpe"] for r in rows]
    counts = {i: choices.count(i) for i in dict.fromkeys(choices)}
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return {
        "status": "completed",
        "mode": "anchored" if settings.anchored else "rolling",
        "train_bars": settings.train_bars,
        "test_bars": settings.test_bars,
        "inner": {
            "mode": "anchored" if nested.inner_anchored else "rolling",
            "train_bars": nested.inner_train_bars,
            "validation_bars": nested.inner_validation_bars,
            "embargo_bars": k,
            "label_horizon_bars": h,
        },
        "folds": rows,
        "out_of_sample": span(bars, first, end),
        "untested_tail_bars": n - end,
        "aggregate": {
            "mean_in_sample_sharpe": mean_in_sample,
            "out_of_sample": subset(account["metrics"]),
            "base_out_of_sample": subset(base["metrics"]),
            "decay": decay(mean_in_sample, account["metrics"]["sharpe"]),
            "positive_folds": sum(1 for s in oos_sharpes if s is not None and s > 0),
            "distinct_choices": len(counts),
            "mean_inner_validation_sharpe": mean_inner,
            "inner_validation_decay": decay(mean_inner, account["metrics"]["sharpe"]),
        },
        "stability": {
            "choices": [
                {"index": index, "params": configs[index], "folds": count}
                for index, count in ranked
            ],
            "modal_share": ranked[0][1] / len(choices),
            "out_of_sample_sharpe": _spread(oos_sharpes),
        },
        "equity_curve": compact_curve(account["result"]),
    }
