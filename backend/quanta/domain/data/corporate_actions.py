"""Corporate actions and the adjusted views computed from them on read.

Raw records are never changed: `adjust` returns new bars and names the actions it
applied, and the formulas below are the only ones used (docs/DATA_LAB.md states them
with examples).

- **Share actions** carry `ratio`, the new shares per old share: a 2:1 split is 2, a
  1:5 reverse split is 0.2, a 5% stock dividend is 1.05.
- **Cash dividends** carry `amount`, the cash per share on the ex-date's share basis.
- **Delistings** carry `reason` and `proceeds` (cash per share; 0 for a bankruptcy). They
  end the security's history; no view adds a bar for them.
- **Symbol changes** carry `new_ticker`. They change no price.

Point in time: an action applies at instant `at` only when it is public
(`published_at <= at`) and in effect (its ex-date has begun, `ex_date 00:00 UTC <= at`),
the M1 `pit.visible` rule. Only bars whose session has closed by `at` are returned.
Mergers, acquisitions, spin-offs and rights issues are deferred: they are not accepted.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from quanta.domain.data import pit, timeline

SHARE_TYPES = ("split", "reverse_split", "stock_dividend")
TYPES = (*SHARE_TYPES, "cash_dividend", "delisting", "symbol_change")
DEFERRED = ("merger", "acquisition", "spin_off", "rights_issue")
VIEWS = ("raw", "split_adjusted", "dividend_adjusted", "total_return")
BAR_FIELDS = ("time", "open", "high", "low", "close", "volume")
PRICES = ("open", "high", "low", "close")

METHODOLOGY = {
    "raw": "Raw prices and volumes as stored. No corporate action is applied.",
    "split_adjusted": (
        "Backward split adjustment. Each split, reverse split or stock dividend has a ratio r "
        "of new shares per old share (2:1 split r = 2, 1:5 reverse split r = 0.2, 5% stock "
        "dividend r = 1.05). Every open, high, low and close before its ex-date is multiplied "
        "by 1/r and every volume before it by r. Bars on or after the ex-date are unchanged."
    ),
    "dividend_adjusted": (
        "Split adjustment, then the backward cash-dividend factor. For a dividend D per share "
        "with ex-date x, every price before x is multiplied by 1 - r_x * D / C, where C is the "
        "raw close of the last session before x and r_x the product of share ratios with "
        "ex-date x (1 when there is none). Volumes are split-adjusted only."
    ),
    "total_return": (
        "Total-return index with dividends reinvested at the ex-date close, in the latest share "
        "basis. TR_0 is the split-adjusted first close. TR_t = TR_(t-1) * r_t * (P_t + D_t) / "
        "P_(t-1), where P is the raw close, r_t the product of share ratios and D_t the cash "
        "dividends per share with ex-date t. Open, high and low are scaled by TR_t / P_t. "
        "Volumes are split-adjusted. A delisting adds no bar; its proceeds are reported."
    ),
}


def _revision(action: dict) -> pit.Revision:
    effective = timeline.start_of_day(action["ex_date"])
    ingested = action.get("ingested_at")
    return pit.Revision(
        key=action["id"],
        value=action["id"],
        event_time=effective,
        published_at=timeline.parse(action["published_at"]),
        ingested_at=timeline.parse(ingested) if ingested else None,
        effective_at=effective,
    )


def visible_actions(actions: Iterable[dict], at: datetime) -> list[dict]:
    """The actions public and in effect at `at`, by ex-date then id."""
    known = [a for a in actions if pit.visible(_revision(a), at)]
    return sorted(known, key=lambda a: (a["ex_date"], a["id"]))


def _number(bar: dict, field: str) -> float:
    value = bar.get(field)
    if value is None or value != value:
        raise ValueError(
            f"The bar of {bar['time']} has no {field}, so it cannot be adjusted. "
            "Run the quality rules on this dataset."
        )
    return value


def _positive_close(bar: dict) -> float:
    close = _number(bar, "close")
    if close <= 0:
        raise ValueError(
            f"The bar of {bar['time']} has a non-positive close, so it cannot be adjusted. "
            "Run the quality rules on this dataset."
        )
    return close


def _scaled(bar: dict, price: float, volume: float) -> dict:
    """A copy of a raw bar with prices times `price` and volume times `volume`."""
    out = {field: bar[field] for field in BAR_FIELDS}
    if price != 1.0:
        for field in PRICES:
            out[field] = _number(bar, field) * price
    if volume != 1.0 and bar.get("volume") is not None:
        out["volume"] = bar["volume"] * volume
    return out


def _delisting(known: list[dict], rows: list[dict]) -> dict | None:
    action = next((a for a in known if a["type"] == "delisting"), None)
    if action is None:
        return None
    proceeds = action.get("proceeds")
    last = rows[-1]["close"] if rows else None
    return {
        "action_id": action["id"],
        "ex_date": action["ex_date"],
        "reason": action.get("reason"),
        "proceeds": proceeds,
        # Reported, not applied: no bar is added after the last session.
        "delisting_return": proceeds / last - 1 if proceeds is not None and last else None,
    }


def adjust(bars: Iterable[dict], actions: Iterable[dict], view: str, at: datetime) -> dict:
    """One security's bars under `view`, as they could be computed at instant `at`.

    `bars` are raw bars of one security in any order; `actions` its corporate actions.
    Returns `{view, methodology, applied_actions, bars, delisting}`; `applied_actions`
    lists the ids, by ex-date, of the actions that changed at least one returned bar.
    Raises ValueError for an unknown view or a bar that cannot be adjusted.
    """
    if view not in VIEWS:
        raise ValueError(f"Unknown view {view!r}: choose one of {', '.join(VIEWS)}.")
    cutoff = timeline.last_session(at)
    rows = sorted((b for b in bars if b["time"] <= cutoff), key=lambda b: b["time"])
    known = visible_actions(actions, at)
    result = {
        "view": view,
        "methodology": METHODOLOGY[view],
        "applied_actions": [],
        "bars": [{field: b[field] for field in BAR_FIELDS} for b in rows],
        "delisting": _delisting(known, rows),
    }
    if view == "raw" or not rows:
        return result

    first = rows[0]["time"]
    # An action whose ex-date is on or before the first bar changes nothing.
    effective = [a for a in known if a["ex_date"] > first]
    shares = [a for a in effective if a["type"] in SHARE_TYPES]
    dividends = [a for a in effective if a["type"] == "cash_dividend"]

    def ratio_on(day: str) -> float:
        ratio = 1.0
        for action in shares:
            if action["ex_date"] == day:
                ratio *= action["ratio"]
        return ratio

    # Split factor of each bar: the product of 1/r over share actions after it.
    split = [1.0] * len(rows)
    pending = sorted(shares, key=lambda a: a["ex_date"])
    factor = 1.0
    for i in range(len(rows) - 1, -1, -1):
        while pending and pending[-1]["ex_date"] > rows[i]["time"]:
            factor /= pending.pop()["ratio"]
        split[i] = factor

    applied = list(shares)
    if view == "split_adjusted":
        out = [_scaled(b, f, 1 / f) for b, f in zip(rows, split)]
    elif view == "dividend_adjusted":
        dividend = [1.0] * len(rows)
        for action in dividends:
            before = [i for i, b in enumerate(rows) if b["time"] < action["ex_date"]]
            previous = _positive_close(rows[before[-1]])
            step = 1 - ratio_on(action["ex_date"]) * action["amount"] / previous
            for i in before:
                dividend[i] *= step
        applied += dividends
        out = [_scaled(b, f * d, 1 / f) for b, f, d in zip(rows, split, dividend)]
    else:
        # Each action belongs to the first bar on or after its ex-date; one after the
        # last bar (its session has not closed yet) only moves the share basis.
        ratio = [1.0] * len(rows)
        cash = [0.0] * len(rows)
        for action in shares + dividends:
            i = next((i for i, b in enumerate(rows) if b["time"] >= action["ex_date"]), None)
            if i is None:
                continue
            if action["type"] == "cash_dividend":
                cash[i] += action["amount"]
                applied.append(action)
            else:
                ratio[i] *= action["ratio"]
        total = _positive_close(rows[0]) * split[0]
        out = [_scaled(rows[0], total / rows[0]["close"], 1 / split[0])]
        for i in range(1, len(rows)):
            previous, close = _positive_close(rows[i - 1]), _positive_close(rows[i])
            total *= ratio[i] * (close + cash[i]) / previous
            out.append(_scaled(rows[i], total / close, 1 / split[i]))
    result["bars"] = out
    result["applied_actions"] = [
        a["id"] for a in sorted(applied, key=lambda a: (a["ex_date"], a["id"]))
    ]
    return result
