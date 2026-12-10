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
- **Rights issues** carry `ratio` (N, new shares offered per share held) and `price`
  (S, the subscription price per new share).
- **Spin-offs** carry `ratio` (n, shares of the spun-off security per share held) and
  `other_security_id`, the spun-off security, which must have its own bars.
- **Mergers and acquisitions** are recorded on the target: `cash` per target share,
  `ratio` acquirer shares per target share (cash, stock or mixed consideration) and
  `other_security_id`, the acquirer. Like a delisting they end the target's history.

The price adjustment factors (PAF) of rights issues and spin-offs, and the exit value
of a merger target, are those of the MSCI Corporate Events Methodology (May 2020,
Appendix I and §2.1.2). Which view applies which factor is this module's choice and is
stated in METHODOLOGY. docs/DATA_LAB.md gives the formulas with worked examples.

Point in time: an action applies at instant `at` only when it is public
(`published_at <= at`) and in effect (its ex-date has begun, `ex_date 00:00 UTC <= at`),
the M1 `pit.visible` rule. Only bars whose session has closed by `at` are returned. A
factor that needs an ex-date close (the security's own, a spun-off security's or an
acquirer's) applies only once that session has closed by `at`.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from quanta.domain.data import pit, timeline

SHARE_TYPES = ("split", "reverse_split", "stock_dividend")
# Value paid out in kind on the ex-date, priced at the ex-date close.
DISTRIBUTIONS = ("rights_issue", "spin_off")
# Actions that end a security's history: it trades no more from the ex-date.
DEALS = ("merger", "acquisition")
EXITS = ("delisting", *DEALS)
TYPES = (*SHARE_TYPES, "cash_dividend", *DISTRIBUTIONS, *DEALS, "delisting", "symbol_change")
SOURCE = (
    "MSCI Corporate Events Methodology, May 2020, Appendix I (PAF formulas, pp. 83-85; "
    "definitions of P(t) and Spun Off P(t), pp. 86-87) and section 2.1.2 (deletion price, "
    "p. 11)"
)
VIEWS = ("raw", "split_adjusted", "dividend_adjusted", "total_return")
BAR_FIELDS = ("time", "open", "high", "low", "close", "volume")
PRICES = ("open", "high", "low", "close")

METHODOLOGY = {
    "raw": "Raw prices and volumes as stored. No corporate action is applied.",
    "split_adjusted": (
        "Backward split adjustment. Each split, reverse split or stock dividend has a ratio r "
        "of new shares per old share (2:1 split r = 2, 1:5 reverse split r = 0.2, 5% stock "
        "dividend r = 1.05). Every open, high, low and close before its ex-date is multiplied "
        "by 1/r and every volume before it by r. Bars on or after the ex-date are unchanged. "
        "Rights issues, spin-offs, mergers and acquisitions change no share basis and are "
        "not applied in this view."
    ),
    "dividend_adjusted": (
        "Split adjustment, then the backward cash-dividend factor. For a dividend D per share "
        "with ex-date x, every price before x is multiplied by 1 - r_x * D / C, where C is the "
        "raw close of the last session before x and r_x the product of share ratios with "
        "ex-date x (1 when there is none). A rights issue or spin-off multiplies every price "
        "before its ex-date by 1/PAF, the price adjustment factor of the MSCI Corporate Events "
        "Methodology (May 2020, Appendix I): rights PAF = (P * (1 + N) - N * S) / P when S < P, "
        "else 1; spin-off PAF = (P + n * Q) / P. P is the raw ex-date close, N new shares per "
        "share at subscription price S, n spun-off shares per share and Q the spun-off "
        "security's ex-date close. A factor applies once its ex-date session has closed. "
        "Volumes are split-adjusted only."
    ),
    "total_return": (
        "Total-return index with dividends reinvested at the ex-date close, in the latest share "
        "basis. TR_0 is the split-adjusted first close. TR_t = TR_(t-1) * r_t * (P_t + D_t) / "
        "P_(t-1), where P is the raw close, r_t the product of share ratios and D_t the cash "
        "dividends per share with ex-date t. Open, high and low are scaled by TR_t / P_t. "
        "D_t also counts value paid in kind on t: N * (P_t - S) for a rights issue with S < P_t "
        "and n * Q_t for a spin-off (MSCI Corporate Events Methodology, May 2020, Appendix I). "
        "Volumes are split-adjusted. A delisting, merger or acquisition adds no bar; its "
        "proceeds are reported: for a merger or acquisition, cash + ratio * the acquirer's "
        "close on the completion date (MSCI section 2.1.2)."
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


def related_securities(actions: Iterable[dict]) -> set[str]:
    """The other securities whose bars these actions need: spun-off ones and acquirers."""
    return {
        a["other_security_id"]
        for a in actions
        if a["type"] in ("spin_off", *DEALS) and a.get("other_security_id")
    }


def _terms(action: dict, field: str) -> float:
    value = action.get(field)
    return 0.0 if value is None or value != value else float(value)


def entitlement(action: dict) -> dict:
    """What one share held before the action is after it, by security id, plus "cash".

    A rights issue counts the new shares of a holder who takes them up (paying N * S);
    a spin-off adds n shares of the spun-off security; a merger or acquisition replaces
    the target share by `ratio` acquirer shares and `cash`; a share action multiplies it
    by its ratio. Other actions leave one share as one share."""
    sid, kind = action["security_id"], action["type"]
    if kind in SHARE_TYPES:
        return {sid: float(action["ratio"])}
    if kind == "rights_issue":
        ratio = _terms(action, "ratio")
        return {sid: 1.0 + ratio, "cash": -ratio * _terms(action, "price")}
    if kind == "spin_off":
        return {sid: 1.0, action["other_security_id"]: _terms(action, "ratio")}
    if kind in DEALS:
        held = {sid: 0.0}
        if _terms(action, "ratio") > 0:
            held[action["other_security_id"]] = _terms(action, "ratio")
        held["cash"] = _terms(action, "cash")
        return held
    if kind == "delisting":
        return {sid: 0.0, "cash": _terms(action, "proceeds")}
    return {sid: 1.0}


def _session_close(rows: list[dict], day: str) -> dict | None:
    """The first bar on or after `day` among sorted rows, or None."""
    return next((b for b in rows if b["time"] >= day), None)


def _exit(known: list[dict], rows: list[dict], others: dict[str, list[dict]]) -> dict | None:
    """The delisting, merger or acquisition that ended the security, if one is known."""
    action = next((a for a in known if a["type"] in EXITS), None)
    if action is None:
        return None
    last = rows[-1]["close"] if rows else None
    out = {
        "action_id": action["id"],
        "type": action["type"],
        "ex_date": action["ex_date"],
        "reason": action.get("reason"),
    }
    if action["type"] == "delisting":
        proceeds = action.get("proceeds")
    else:
        # MSCI §2.1.2: a target that stopped trading leaves at a price reflecting the deal
        # terms and the acquirer's market price: cash + ratio * the acquirer's close on the
        # completion date. Unknown until that session has closed.
        cash, ratio = _terms(action, "cash"), _terms(action, "ratio")
        acquirer = action.get("other_security_id")
        session = _session_close(others.get(acquirer, []), action["ex_date"]) if ratio > 0 else None
        proceeds = cash if ratio <= 0 else (cash + ratio * session["close"] if session else None)
        out["consideration"] = {
            "cash": cash,
            "ratio": ratio,
            "acquirer": acquirer,
            "acquirer_close": session["close"] if session else None,
            "acquirer_session": session["time"] if session else None,
            "source": SOURCE,
        }
    out["proceeds"] = proceeds
    # Reported, not applied: no bar is added after the last session.
    out["delisting_return"] = proceeds / last - 1 if proceeds is not None and last else None
    return out


def _distribution(action: dict, ex_bar: dict, others: dict[str, list[dict]]) -> dict:
    """The PAF of a rights issue or spin-off at its ex-date close, or why there is none."""
    price = _positive_close(ex_bar)
    ratio = _terms(action, "ratio")
    factor = {
        "type": action["type"],
        "session": ex_bar["time"],
        "source": SOURCE,
        "paf": 1.0,
        "value_per_share": 0.0,
        "applied": False,
    }
    if action["type"] == "rights_issue":
        subscription = _terms(action, "price")
        factor["inputs"] = {"close": price, "ratio": ratio, "subscription_price": subscription}
        if ratio <= 0 or subscription >= price:
            # MSCI Appendix I: "If Issue P is < P(t) then ... else PAF=1".
            factor["reason"] = "The subscription price is not below the ex-date close."
            return factor
        # PAF = [(P(t) * (SB + SI) - SI * Issue P) / SB] / P(t), with SI / SB = N.
        value = ratio * (price - subscription)
    else:
        child = action.get("other_security_id")
        session = next((b for b in others.get(child, []) if b["time"] == ex_bar["time"]), None)
        factor["inputs"] = {"close": price, "ratio": ratio, "other": child}
        if session is None or ratio <= 0:
            factor["reason"] = "The spun-off security has no close on the ex-date session."
            return factor
        # PAF = [P(t) + Spun Off P(t) * Spun Off Shares Issued / Shares Before] / P(t).
        factor["inputs"]["other_close"] = _positive_close(session)
        value = ratio * factor["inputs"]["other_close"]
    factor.update(paf=(price + value) / price, value_per_share=value, applied=True)
    return factor


def adjust(
    bars: Iterable[dict],
    actions: Iterable[dict],
    view: str,
    at: datetime,
    related: dict[str, Iterable[dict]] | None = None,
) -> dict:
    """One security's bars under `view`, as they could be computed at instant `at`.

    `bars` are raw bars of one security in any order; `actions` its corporate actions;
    `related` the raw bars of the other securities they name (a spun-off security, an
    acquirer), by security id. Returns `{view, methodology, applied_actions, bars,
    delisting, factors}`: `applied_actions` lists the ids, by ex-date, of the actions
    that changed at least one returned bar; `factors` holds, by action id, the PAF of
    each rights issue and spin-off whose ex-date session has closed (dividend-adjusted
    and total-return views only). Raises ValueError for an unknown view or a bar that
    cannot be adjusted.
    """
    if view not in VIEWS:
        raise ValueError(f"Unknown view {view!r}: choose one of {', '.join(VIEWS)}.")
    cutoff = timeline.last_session(at)
    rows = sorted((b for b in bars if b["time"] <= cutoff), key=lambda b: b["time"])
    others = {
        sid: sorted((b for b in found if b["time"] <= cutoff), key=lambda b: b["time"])
        for sid, found in (related or {}).items()
    }
    known = visible_actions(actions, at)
    result = {
        "view": view,
        "methodology": METHODOLOGY[view],
        "applied_actions": [],
        "bars": [{field: b[field] for field in BAR_FIELDS} for b in rows],
        "delisting": _exit(known, rows, others),
        "factors": {},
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
    # Rights issues and spin-offs, valued at their ex-date close: (action, bar, value).
    # One whose ex-date session has not closed by `at` is not applied yet.
    distributions = []
    if view != "split_adjusted":
        for action in effective:
            if action["type"] not in DISTRIBUTIONS:
                continue
            i = next((i for i, b in enumerate(rows) if b["time"] >= action["ex_date"]), None)
            if i is None:
                continue
            found = _distribution(action, rows[i], others)
            result["factors"][action["id"]] = found
            if found["applied"]:
                distributions.append((action, i, found["value_per_share"]))
                applied.append(action)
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
        for action, index, value in distributions:
            close = rows[index]["close"]
            # Every price before the ex-date times 1 / PAF = P / (P + value).
            for i in range(index):
                dividend[i] *= close / (close + value)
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
        for action, index, value in distributions:
            cash[index] += value  # paid in kind, valued at the ex-date close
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
