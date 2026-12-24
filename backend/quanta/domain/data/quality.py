"""A configurable data-quality rule engine over a security store's tables.

`evaluate(tables, config, context)` runs the configured rules and returns one result
per rule: `pass`, `warn`, `fail` or `skipped` (disabled, or nothing to check), with the
number of findings, up to five examples, and the parameters used. A failing rule of
severity `error` fails the whole check; one of severity `warn`, or a rule that only
warns, makes it warn. The configuration and its SHA-256 are part of the result, so a
stored result says exactly what was checked.

The six original rules (`DEFAULT_RULES`) are the default configuration, and their
results keep their original shape, so a default run returns exactly what it always
did. The advanced checks (labs M19B: outliers, distribution drift, historical
revisions, cross-asset consistency, market calendar, trading session and schema) are
opt-in; their results also carry the rule's `version`, `counts` by level and, where
they have them, `metrics` and a `note`. docs/DATA_LAB.md defines each rule.

`tables` holds the store's rows as dicts, in stored order: `securities`,
`symbol_history`, `bars`, `actions`, `observations`, `membership` and, when the store
has any, `sectors`.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from datetime import date, datetime, timedelta
from itertools import combinations
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

from quanta.domain.data import calendars, corporate_actions, drift, timeline
from quanta.domain.research.provenance import digest

EXAMPLES = 5
PRICES = ("open", "high", "low", "close")
# The terms each action type cannot do without. A merger or acquisition needs cash or a
# share ratio; adjustment_consistency checks that.
REQUIRED = {
    "split": ("ratio",),
    "reverse_split": ("ratio",),
    "stock_dividend": ("ratio",),
    "cash_dividend": ("amount",),
    "symbol_change": ("new_ticker",),
    "rights_issue": ("ratio", "price"),
    "spin_off": ("ratio", "other_security_id"),
}


def _missing(value) -> bool:
    return value is None or (isinstance(value, float) and not math.isfinite(value))


def _bars_by_security(tables: dict) -> dict[str, list[dict]]:
    groups = defaultdict(list)
    for bar in tables.get("bars", []):
        groups[bar["security_id"]].append(bar)
    return groups


def _stamp(value):
    try:
        return timeline.parse(value) if value else None
    except TypeError, ValueError:
        return None


# ---------------------------------------------------------------- rules


def missing_values(tables: dict, params: dict) -> tuple[list[dict], int]:
    findings, checked = [], 0
    for bar in tables.get("bars", []):
        for field in (*PRICES, "volume"):
            checked += 1
            if _missing(bar.get(field)):
                findings.append(
                    {
                        "table": "bars",
                        "security_id": bar["security_id"],
                        "time": bar["time"],
                        "field": field,
                    }
                )
    for action in tables.get("actions", []):
        for field in REQUIRED.get(action["type"], ()):
            checked += 1
            if _missing(action.get(field)):
                findings.append(
                    {
                        "table": "actions",
                        "id": action["id"],
                        "security_id": action["security_id"],
                        "field": field,
                    }
                )
    for row in tables.get("observations", []):
        checked += 1
        if _missing(row.get("value")):
            findings.append(
                {
                    "table": "observations",
                    "id": row["id"],
                    "security_id": row["security_id"],
                    "field": "value",
                }
            )
    # Tolerated up to a fraction of the values checked (0 by default).
    allowed = math.floor(params["max_fraction"] * checked)
    return findings, allowed


def duplicates(tables: dict, params: dict) -> tuple[list[dict], int]:
    keys = {
        "bars": ("security_id", "time"),
        "actions": ("security_id", "type", "ex_date"),
        "observations": ("security_id", "field", "period", "published_at", "ingested_at"),
        "membership": ("universe", "security_id", "effective_at", "published_at"),
        "symbol_history": ("security_id", "valid_from"),
        "sectors": ("security_id", "scheme", "effective_from", "published_at", "ingested_at"),
    }
    findings = []
    for table, fields in keys.items():
        seen = set()
        for row in tables.get(table, []):
            key = tuple(row.get(f) for f in fields)
            if key in seen:
                findings.append(
                    {
                        "table": table,
                        "security_id": row.get("security_id"),
                        "key": dict(zip(fields, key)),
                    }
                )
            seen.add(key)
    return findings, 0


def timestamp_order(tables: dict, params: dict) -> tuple[list[dict], int]:
    findings = []
    for security_id, bars in _bars_by_security(tables).items():
        for previous, bar in zip(bars, bars[1:]):
            if not bar["time"] > previous["time"]:
                findings.append(
                    {
                        "table": "bars",
                        "security_id": security_id,
                        "time": bar["time"],
                        "detail": f"follows {previous['time']} in stored order",
                    }
                )
    lag = timedelta(days=params["max_lag_days"])
    for row in tables.get("observations", []):
        event, published = _stamp(row.get("event_time")), _stamp(row.get("published_at"))
        ingested = _stamp(row.get("ingested_at"))
        where = {"table": "observations", "id": row["id"], "security_id": row["security_id"]}
        if event is None or published is None:
            findings.append({**where, "detail": "an unreadable or missing time"})
        elif published < event:
            findings.append({**where, "detail": "published before the event it describes"})
        elif published - event > lag:
            findings.append(
                {**where, "detail": f"published over {params['max_lag_days']:g} days late"}
            )
        if ingested is not None and published is not None and ingested < published:
            findings.append({**where, "detail": "ingested before it was published"})
    for table in ("actions", "membership", "sectors"):
        for row in tables.get(table, []):
            published, ingested = _stamp(row.get("published_at")), _stamp(row.get("ingested_at"))
            where = {"table": table, "id": row["id"], "security_id": row["security_id"]}
            if published is None:
                findings.append({**where, "detail": "an unreadable or missing publication time"})
            elif ingested is not None and ingested < published:
                findings.append({**where, "detail": "ingested before it was published"})
    return findings, 0


def price_sanity(tables: dict, params: dict) -> tuple[list[dict], int]:
    findings = []
    for bar in tables.get("bars", []):
        values = {f: bar.get(f) for f in PRICES}
        where = {"table": "bars", "security_id": bar["security_id"], "time": bar["time"]}
        known = {f: v for f, v in values.items() if not _missing(v)}
        low = [f for f, v in known.items() if v <= params["min_price"]]
        if low:
            findings.append(
                {**where, "detail": f"{', '.join(low)} at or below {params['min_price']:g}"}
            )
        if len(known) < 4:
            continue  # missing values are the missing-values rule's finding
        o, h, lo, c = (values[f] for f in PRICES)
        if h < lo:
            findings.append({**where, "detail": "high below low"})
        elif h < max(o, c) or lo > min(o, c):
            findings.append({**where, "detail": "high and low do not bracket open and close"})
    return findings, 0


def volume_sanity(tables: dict, params: dict) -> tuple[list[dict], int]:
    findings = []
    for security_id, bars in _bars_by_security(tables).items():
        volumes = sorted(b["volume"] for b in bars if not _missing(b.get("volume")))
        median = volumes[len(volumes) // 2] if volumes else 0
        for bar in bars:
            volume = bar.get("volume")
            if _missing(volume):
                continue
            where = {
                "table": "bars",
                "security_id": security_id,
                "time": bar["time"],
                "volume": volume,
            }
            if volume < 0:
                findings.append({**where, "detail": "negative volume"})
            elif volume == 0 and not params["allow_zero"]:
                findings.append({**where, "detail": "zero volume"})
            elif median > 0 and volume > params["spike_multiple"] * median:
                findings.append(
                    {
                        **where,
                        "detail": f"over {params['spike_multiple']:g} times the median {median:g}",
                    }
                )
    return findings, 0


def adjustment_consistency(tables: dict, params: dict) -> tuple[list[dict], int]:
    """Actions that disagree with the prices they should explain, and jumps no action explains."""
    findings = []
    bars = {
        security_id: sorted(
            (b for b in rows if not _missing(b.get("close")) and b["close"] > 0),
            key=lambda b: b["time"],
        )
        for security_id, rows in _bars_by_security(tables).items()
    }
    actions = defaultdict(list)
    for action in tables.get("actions", []):
        actions[action["security_id"]].append(action)
    tickers = {
        (h["security_id"], h["ticker"], h["valid_from"]) for h in tables.get("symbol_history", [])
    }
    sessions = {sid: {b["time"] for b in rows} for sid, rows in bars.items()}
    tolerance, unexplained = params["tolerance"], params["max_unexplained_move"]
    for security_id, own in actions.items():
        series = bars.get(security_id, [])
        for action in own:
            where = {
                "table": "actions",
                "id": action["id"],
                "security_id": security_id,
                "ex_date": action["ex_date"],
            }
            kind, ratio, amount = action["type"], action.get("ratio"), action.get("amount")
            if kind in corporate_actions.SHARE_TYPES:
                if _missing(ratio) or ratio <= 0:
                    findings.append({**where, "detail": "the share ratio is not a positive number"})
                    continue
                if (
                    (kind == "split" and ratio <= 1)
                    or (kind == "reverse_split" and ratio >= 1)
                    or (kind == "stock_dividend" and not 1 < ratio < 2)
                ):
                    findings.append({**where, "detail": f"a {kind} with ratio {ratio:g}"})
                    continue
            if kind == "cash_dividend" and (_missing(amount) or amount <= 0):
                findings.append({**where, "detail": "the dividend is not a positive amount"})
                continue
            problem = _terms_problem(action, sessions)
            if problem:
                findings.append({**where, "detail": problem})
                continue
            if (
                kind == "symbol_change"
                and (security_id, action.get("new_ticker"), action["ex_date"]) not in tickers
            ):
                findings.append({**where, "detail": "no ticker interval starts at the change"})
            if kind in corporate_actions.EXITS and any(
                b["time"] >= action["ex_date"] for b in series
            ):
                findings.append({**where, "detail": f"bars continue after the {kind}"})
            before = [b for b in series if b["time"] < action["ex_date"]]
            on = next((b for b in series if b["time"] >= action["ex_date"]), None)
            if not before or on is None:
                continue
            previous = before[-1]["close"]
            if kind in corporate_actions.SHARE_TYPES:
                move = math.log(on["close"] * ratio / previous)
                if abs(move) > tolerance:
                    findings.append(
                        {
                            **where,
                            "detail": f"the price moved by {on['close'] / previous:.4g}, "
                            f"not about 1/{ratio:g}",
                        }
                    )
            elif kind == "cash_dividend" and amount >= previous:
                findings.append({**where, "detail": "the dividend is not below the previous close"})
    for security_id, series in bars.items():
        explained = {
            a["ex_date"]
            for a in actions.get(security_id, [])
            if a["type"] in (*corporate_actions.SHARE_TYPES, *corporate_actions.DISTRIBUTIONS)
        }
        for previous, bar in zip(series, series[1:]):
            move = math.log(bar["close"] / previous["close"])
            covered = any(previous["time"] < day <= bar["time"] for day in explained)
            if abs(move) > unexplained and not covered:
                findings.append(
                    {
                        "table": "bars",
                        "security_id": security_id,
                        "time": bar["time"],
                        "detail": f"a close-to-close move of {math.exp(move):.4g} with no share action",
                    }
                )
    return findings, 0


def _terms_problem(action: dict, sessions: dict[str, set[str]]) -> str | None:
    """What is wrong with a rights issue's, spin-off's, merger's or acquisition's terms."""
    kind = action["type"]

    def number(field):
        value = action.get(field)
        return None if _missing(value) else value

    ratio, other = number("ratio"), action.get("other_security_id")
    if kind == "rights_issue":
        price = number("price")
        if ratio is None or ratio <= 0 or price is None or price <= 0:
            return "a rights issue needs a positive ratio and subscription price"
    elif kind == "spin_off":
        if ratio is None or ratio <= 0:
            return "a spin-off needs a positive ratio of spun-off shares"
        if action["ex_date"] not in sessions.get(other, set()):
            return "the spun-off security has no bar on the ex-date"
    elif kind in corporate_actions.DEALS:
        cash = number("cash")
        if (ratio or 0) < 0 or (cash or 0) < 0 or (ratio or 0) + (cash or 0) <= 0:
            return f"a {kind} needs a non-negative cash amount or share ratio, not both zero"
        if (ratio or 0) > 0 and other not in sessions:
            return f"the acquirer of a {kind} for shares has no bars in this store"
    return None


# ---------------------------------------------------------------- advanced rules (labs M19B)
#
# Each returns an Outcome: findings with a `level` (`fail` or `warn`), and optionally
# metrics and a note. A rule that has nothing to check (no earlier version, no intraday
# times) is not applicable and reports `skipped` with its note.

MAD_SCALE = 0.6745  # 1 / 1.4826: a MAD in standard deviations of a normal distribution


@dataclass(frozen=True)
class Context:
    """What a rule may need besides the tables: the calendar, the number of the version
    checked, an earlier version's bars (`reference`: {number, bars}), the store's schema
    version and the write-time schema check of an ingestion."""

    calendar: calendars.Calendar = dataclass_field(default_factory=lambda: calendars.SYNTHETIC)
    number: int | None = None
    reference: dict | None = None
    reference_error: str | None = None
    schema_version: int | None = None
    write_check: dict | None = None


@dataclass
class Outcome:
    findings: list[dict] = dataclass_field(default_factory=list)
    metrics: dict | None = None
    note: str | None = None
    applicable: bool = True


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def _day(value) -> str:
    return str(value)[:10]


def _closes(tables: dict) -> dict[str, list[tuple[str, float]]]:
    """Each security's (time, close) with a positive close, in time order."""
    out = {}
    for security_id, bars in _bars_by_security(tables).items():
        rows = [(str(b["time"]), _number(b.get("close"))) for b in bars]
        out[security_id] = sorted((t, c) for t, c in rows if c is not None and c > 0)
    return out


def _action_days(tables: dict) -> dict[str, list[str]]:
    days = defaultdict(list)
    for action in tables.get("actions", []):
        if action.get("type") != "symbol_change" and action.get("ex_date"):
            days[action["security_id"]].append(_day(action["ex_date"]))
    return days


def _returns(tables: dict) -> dict[str, list[tuple[str, float]]]:
    """Log close-to-close returns per security as (time, r). An interval that holds an
    ex-date of one of the security's own actions (other than a ticker change) is left
    out: a split or a distribution explains that move."""
    actions = _action_days(tables)
    out = {}
    for security_id, closes in _closes(tables).items():
        days = actions.get(security_id, [])
        rows = []
        for (t0, c0), (t1, c1) in zip(closes, closes[1:]):
            a, b = _day(t0), _day(t1)
            if any(a < d <= b for d in days):
                continue
            rows.append((t1, math.log(c1 / c0)))
        out[security_id] = rows
    return out


def _volumes(tables: dict) -> dict[str, list[tuple[str, float]]]:
    out = defaultdict(list)
    for security_id, bars in _bars_by_security(tables).items():
        for bar in bars:
            volume = _number(bar.get("volume"))
            if volume is not None and volume > 0:
                out[security_id].append((str(bar["time"]), volume))
    return out


def _robust(values) -> tuple[float, float] | None:
    """(median, median absolute deviation), or None when the deviation is 0."""
    array = np.asarray(values, dtype=float)
    median = float(np.median(array))
    mad = float(np.median(np.abs(array - median)))
    return (median, mad) if mad > 0 else None


def outliers(tables: dict, params: dict, context: Context) -> Outcome:
    """Robust z-scores z = 0.6745 (x - median) / MAD of each security's log returns and
    log volumes: a warning above z_warn, a failure above z_fail."""
    findings, thin, flat = [], [], []
    minimum = int(params["min_observations"])

    def scan(security_id: str, field: str, points: list[tuple[str, float, float]]):
        if len(points) < minimum:
            thin.append(f"{security_id}:{field}")
            return
        robust = _robust([p[1] for p in points])
        if robust is None:
            flat.append(f"{security_id}:{field}")
            return
        median, mad = robust
        for time, x, shown in points:
            z = MAD_SCALE * (x - median) / mad
            if abs(z) > params["z_fail"]:
                level = "fail"
            elif abs(z) > params["z_warn"]:
                level = "warn"
            else:
                continue
            findings.append(
                {
                    "table": "bars",
                    "security_id": security_id,
                    "time": time,
                    "field": field,
                    "value": shown,
                    "z": round(z, 2),
                    "level": level,
                    "detail": f"a robust z-score of {z:.1f} on the {field}",
                }
            )

    for security_id, rows in sorted(_returns(tables).items()):
        scan(security_id, "return", [(t, r, round(r, 6)) for t, r in rows])
    if params["check_volume"]:
        for security_id, rows in sorted(_volumes(tables).items()):
            scan(security_id, "volume", [(t, math.log(v), v) for t, v in rows])
    return Outcome(findings, {"too_few": thin, "no_spread": flat})


def _window(rows: list[tuple[str, float]], days: set[str]) -> list[float]:
    return [value for time, value in rows if time in days]


def _drift_row(security_id, recent_r, reference_r, recent_v, reference_v, params) -> dict | None:
    """One security's KS on returns and PSI on volumes, with levels; None when either
    window holds fewer than min_returns returns."""
    minimum = int(params["min_returns"])
    n, m = len(recent_r), len(reference_r)
    if min(n, m) < minimum:
        return None
    d = drift.ks_statistic(reference_r, recent_r)
    warn = drift.ks_critical(params["ks_alpha_warn"], n, m)
    fail = drift.ks_critical(params["ks_alpha_fail"], n, m)
    ks_level = "fail" if d > fail else "warn" if d > warn else None
    psi = None
    psi_level = None
    psi_warn = psi_fail = None
    if min(len(recent_v), len(reference_v)) >= minimum:
        table = drift.psi_table(reference_v, recent_v, int(params["psi_buckets"]))
        psi, k = table["psi"], table["k"]
        nv, mv = len(recent_v), len(reference_v)
        # Above the conventional threshold and the index's no-drift bound at the KS alpha.
        psi_warn = max(params["psi_warn"], drift.psi_critical(params["ks_alpha_warn"], k, nv, mv))
        psi_fail = max(params["psi_fail"], drift.psi_critical(params["ks_alpha_fail"], k, nv, mv))
        psi_level = "fail" if psi >= psi_fail else "warn" if psi >= psi_warn else None
    levels = {ks_level, psi_level}
    return {
        "security_id": security_id,
        "n_recent": n,
        "n_reference": m,
        "ks": d,
        "ks_critical_warn": warn,
        "ks_critical_fail": fail,
        "ks_level": ks_level,
        "psi": psi,
        "psi_critical_warn": psi_warn,
        "psi_critical_fail": psi_fail,
        "psi_level": psi_level,
        "status": "fail" if "fail" in levels else "warn" if "warn" in levels else "pass",
    }


def drift_samples(tables: dict, params: dict, context: Context) -> tuple[dict, dict]:
    """The windows compared and, per security, its (recent returns, reference returns,
    recent volumes, reference volumes). The drift rule and the drift view both use it."""
    if params["compare_versions"]:
        reference = {"bars": context.reference["bars"], "actions": tables.get("actions", [])}
        recent_r, reference_r = _returns(tables), _returns(reference)
        recent_v, reference_v = _volumes(tables), _volumes(reference)

        def span(rows):
            times = sorted(str(b["time"]) for b in rows)
            return [times[0], times[-1]] if times else None

        windows = {
            "mode": "version",
            "reference_version": context.reference["number"],
            "checked_version": context.number,
            "recent": span(tables.get("bars", [])),
            "reference": span(context.reference["bars"]),
        }
        pick = lambda rows: [v for _, v in rows]  # noqa: E731
        samples = {
            sid: (
                pick(recent_r.get(sid, [])),
                pick(reference_r.get(sid, [])),
                pick(recent_v.get(sid, [])),
                pick(reference_v.get(sid, [])),
            )
            for sid in sorted(set(recent_r) | set(reference_r))
        }
    else:
        sessions = sorted({str(b["time"]) for b in tables.get("bars", [])})
        size, before = int(params["recent_sessions"]), int(params["reference_sessions"])
        recent_days = sessions[-size:]
        reference_days = sessions[
            max(0, len(sessions) - size - before) : max(0, len(sessions) - size)
        ]
        windows = {
            "mode": "window",
            "recent": [recent_days[0], recent_days[-1]] if recent_days else None,
            "reference": [reference_days[0], reference_days[-1]] if reference_days else None,
        }
        recent_set, reference_set = set(recent_days), set(reference_days)
        returns, volumes = _returns(tables), _volumes(tables)
        samples = {
            sid: (
                _window(returns.get(sid, []), recent_set),
                _window(returns.get(sid, []), reference_set),
                _window(volumes.get(sid, []), recent_set),
                _window(volumes.get(sid, []), reference_set),
            )
            for sid in sorted(set(returns) | set(volumes))
        }
    return windows, samples


def drift_rows(tables: dict, params: dict, context: Context) -> tuple[dict, list[dict], list[str]]:
    """The drift comparison of every security: (windows, rows, skipped). Also used by
    the drift view, so the view and the stored rule agree."""
    windows, samples = drift_samples(tables, params, context)
    rows, skipped = [], []
    for sid, (recent_r, reference_r, recent_v, reference_v) in samples.items():
        row = _drift_row(sid, recent_r, reference_r, recent_v, reference_v, params)
        if row is None:
            skipped.append(sid)
        else:
            rows.append(row)
    return windows, rows, skipped


def distribution_drift(tables: dict, params: dict, context: Context) -> Outcome:
    """A recent window against a reference window (or this version against an earlier
    one), per security: KS on log returns, PSI on volume buckets."""
    if params["compare_versions"] and context.reference is None:
        return Outcome(note=context.reference_error or NO_EARLIER, applicable=False)
    windows, rows, skipped = drift_rows(tables, params, context)
    findings = []
    for row in rows:
        common = {
            "table": "bars",
            "security_id": row["security_id"],
            "n_recent": row["n_recent"],
            "n_reference": row["n_reference"],
        }
        if row["ks_level"]:
            alpha = params[f"ks_alpha_{row['ks_level']}"]
            bound = row[f"ks_critical_{row['ks_level']}"]
            findings.append(
                {
                    **common,
                    "metric": "ks_returns",
                    "statistic": row["ks"],
                    "threshold": bound,
                    "level": row["ks_level"],
                    "detail": f"returns: KS D = {row['ks']:.3f} above {bound:.3f} "
                    f"(alpha {alpha:g})",
                }
            )
        if row["psi_level"]:
            bound = row[f"psi_critical_{row['psi_level']}"]
            findings.append(
                {
                    **common,
                    "metric": "psi_volume",
                    "statistic": row["psi"],
                    "threshold": bound,
                    "level": row["psi_level"],
                    "detail": f"volume: PSI = {row['psi']:.3f}, at or above {bound:g}",
                }
            )
    metrics = {**windows, "securities": rows[:MAX_METRIC_ROWS], "skipped": skipped}
    if not rows:
        return Outcome(
            metrics=metrics,
            note=f"Too few returns: no security has {int(params['min_returns'])} in both windows.",
            applicable=False,
        )
    return Outcome(findings, metrics)


def _distinct(a, b) -> bool:
    """IS DISTINCT FROM, as in the version diff: a missing value differs from any number."""
    x, y = _number(a), _number(b)
    if x is None or y is None:
        return (x is None) != (y is None)
    return x != y


def revisions(tables: dict, params: dict, context: Context) -> Outcome:
    """Bars an earlier version had that this one changed or removed, and (optionally)
    bars added inside the earlier version's history. The comparison is the version
    diff's: one record per (security, session), compared field by field."""
    if context.reference is None:
        return Outcome(note=context.reference_error or NO_EARLIER, applicable=False)
    old = {(b["security_id"], str(b["time"])): b for b in context.reference["bars"]}
    new = {(b["security_id"], str(b["time"])): b for b in tables.get("bars", [])}
    last: dict[str, str] = {}
    for security_id, time in old:
        last[security_id] = max(last.get(security_id, time), time)
    revised, backfilled, fields = [], [], defaultdict(int)
    for key in sorted(old):
        security_id, time = key
        where = {"table": "bars", "security_id": security_id, "time": time}
        before = {f: old[key].get(f) for f in (*PRICES, "volume")}
        if key not in new:
            revised.append(
                {
                    **where,
                    "change": "removed",
                    "fields": [],
                    "before": before,
                    "after": None,
                    "detail": "a record of the earlier version is gone",
                }
            )
            continue
        after = {f: new[key].get(f) for f in (*PRICES, "volume")}
        changed = [f for f in (*PRICES, "volume") if _distinct(before[f], after[f])]
        if changed:
            for f in changed:
                fields[f] += 1
            revised.append(
                {
                    **where,
                    "change": "changed",
                    "fields": changed,
                    "before": before,
                    "after": after,
                    "detail": f"{', '.join(changed)} changed",
                }
            )
    if params["flag_backfill"]:
        for key in sorted(set(new) - set(old)):
            security_id, time = key
            if time <= last.get(security_id, ""):
                backfilled.append(
                    {
                        "table": "bars",
                        "security_id": security_id,
                        "time": time,
                        "change": "backfilled",
                        "fields": [],
                        "before": None,
                        "after": {f: new[key].get(f) for f in (*PRICES, "volume")},
                        "level": "warn",
                        "detail": "added inside the earlier version's history",
                    }
                )
    allowed = math.floor(params["max_fraction"] * len(old))
    level = "fail" if len(revised) > allowed else "warn"
    for finding in revised:
        finding["level"] = level
    metrics = {
        "reference_version": context.reference["number"],
        "checked_version": context.number,
        "compared": len(old),
        "changed": sum(1 for f in revised if f["change"] == "changed"),
        "removed": sum(1 for f in revised if f["change"] == "removed"),
        "backfilled": len(backfilled),
        "fields": dict(fields),
    }
    return Outcome(revised + backfilled, metrics)


def cross_asset(tables: dict, params: dict, context: Context) -> Outcome:
    """Across the universe: sessions most securities trade but one misses (or the
    reverse), moves of more than robust_k robust deviations against the day's market,
    and two securities with the same closes on every common session."""
    findings = []
    bars = _bars_by_security(tables)
    times = {sid: {str(b["time"]) for b in rows} for sid, rows in bars.items()}
    spans = {sid: (min(t), max(t)) for sid, t in times.items() if t}
    present = defaultdict(set)
    for sid, days in times.items():
        for day in days:
            present[day].add(sid)
    sessions = sorted(present)
    quorum = params["presence_quorum"]
    for day in sessions:
        active = [sid for sid, (a, b) in spans.items() if a <= day <= b]
        if len(active) < 2:
            continue
        here = present[day]
        share = len(here) / len(active)
        if share >= quorum and len(here) < len(active):
            for sid in sorted(set(active) - here):
                findings.append(
                    {
                        "table": "bars",
                        "check": "presence",
                        "security_id": sid,
                        "time": day,
                        "level": "fail",
                        "detail": f"no bar on a session {len(here)} of {len(active)} securities traded",
                    }
                )
        elif share < quorum:
            for sid in sorted(here):
                findings.append(
                    {
                        "table": "bars",
                        "check": "presence",
                        "security_id": sid,
                        "time": day,
                        "level": "fail",
                        "detail": f"a bar on a session only {len(here)} of {len(active)} "
                        "securities traded",
                    }
                )
    # Each day's market is the median return of the securities that traded it. A
    # security's residual (its return less the market) is scaled by the robust spread of
    # its own residuals over time: one day's spread across a handful of names is too
    # unstable to judge a move by (a clean 8-name fixture tripped it 45 times).
    by_day = defaultdict(list)
    for sid, rows in _returns(tables).items():
        for day, r in rows:
            by_day[day].append((sid, r))
    market = {}
    for day, rows in by_day.items():
        if len(rows) >= int(params["min_cross_section"]):
            market[day] = float(np.median([r for _, r in rows]))
    residuals = defaultdict(list)
    for day in sorted(market):
        for sid, r in by_day[day]:
            residuals[sid].append((day, r, r - market[day]))
    checked = 0
    for sid in sorted(residuals):
        rows = residuals[sid]
        if len(rows) < int(params["min_history"]):
            continue
        robust = _robust([e for _, _, e in rows])
        if robust is None:
            continue
        checked += 1
        center, mad = robust
        for day, r, e in rows:
            z = MAD_SCALE * (e - center) / mad
            if abs(z) > params["robust_k"] and r * market[day] < 0:
                findings.append(
                    {
                        "table": "bars",
                        "check": "contrary_move",
                        "security_id": sid,
                        "time": day,
                        "value": round(r, 6),
                        "market": round(market[day], 6),
                        "z": round(z, 2),
                        "level": "warn",
                        "detail": f"a {r:+.2%} move against the day's median {market[day]:+.2%}, "
                        f"{abs(z):.1f} robust deviations of its own residuals from usual",
                    }
                )
    index = defaultdict(set)
    for sid, rows in bars.items():
        for bar in rows:
            close = _number(bar.get("close"))
            if close is not None:
                index[(str(bar["time"]), close)].add(sid)
    shared = defaultdict(int)
    for sids in index.values():
        if len(sids) > 1:
            for pair in combinations(sorted(sids), 2):
                shared[pair] += 1
    for (a, b), count in sorted(shared.items()):
        if count >= int(params["min_overlap"]) and count == len(times[a] & times[b]):
            findings.append(
                {
                    "table": "bars",
                    "check": "identical_series",
                    "security_id": a,
                    "other_security_id": b,
                    "sessions": count,
                    "level": "fail",
                    "detail": f"the same closes as {b} on all {count} common sessions",
                }
            )
    return Outcome(
        findings,
        {"sessions": len(sessions), "cross_sections": len(market), "securities_scaled": checked},
    )


def _local_day(value, calendar: calendars.Calendar) -> date | None:
    text = str(value)
    try:
        if len(text) == 10:
            return date.fromisoformat(text)
        instant = datetime.fromisoformat(text)
    except ValueError:
        return None
    if instant.tzinfo is None or instant.utcoffset() is None:
        return instant.date()  # wall time: the session rule flags the missing zone
    return instant.astimezone(calendar.zone()).date()


def market_calendar(tables: dict, params: dict, context: Context) -> Outcome:
    """Bars on non-trading days of the calendar, and trading days missing from each
    security's span (its first to its last bar)."""
    calendar = context.calendar
    closed, missing, expected_total = [], [], 0
    for sid, rows in sorted(_bars_by_security(tables).items()):
        days = set()
        for bar in sorted(rows, key=lambda b: str(b["time"])):
            day = _local_day(bar["time"], calendar)
            if day is None:
                continue
            reason = calendar.closed_because(day)
            if reason:
                closed.append(
                    {
                        "table": "bars",
                        "security_id": sid,
                        "time": str(bar["time"]),
                        "level": "fail",
                        "detail": f"a bar on a non-trading day ({reason})",
                    }
                )
            else:
                days.add(day)
        if params["check_missing"] and days:
            expected = calendar.trading_days(min(days), max(days))
            expected_total += len(expected)
            for day in expected:
                if day not in days:
                    missing.append(
                        {
                            "table": "bars",
                            "security_id": sid,
                            "time": day.isoformat(),
                            "detail": "no bar on a trading day of the calendar",
                        }
                    )
    allowed = math.floor(params["max_missing_fraction"] * expected_total)
    for finding in missing:
        finding["level"] = "fail" if len(missing) > allowed else "warn"
    metrics = {
        "calendar": calendar.name,
        "expected_sessions": expected_total,
        "non_trading_rows": len(closed),
        "missing_sessions": len(missing),
    }
    return Outcome(closed + missing, metrics)


def trading_session(tables: dict, params: dict, context: Context) -> Outcome:
    """Intraday times outside the calendar's session hours, in its time zone, and times
    with no zone. Daily bars (a date, no time of day) are not checked."""
    calendar = context.calendar
    findings, intraday = [], 0
    for bar in tables.get("bars", []):
        text = str(bar.get("time"))
        if len(text) <= 10:
            continue
        intraday += 1
        where = {
            "table": "bars",
            "security_id": bar.get("security_id"),
            "time": text,
            "level": "fail",
        }
        try:
            instant = datetime.fromisoformat(text)
        except ValueError:
            findings.append({**where, "detail": "an unreadable time"})
            continue
        if instant.tzinfo is None or instant.utcoffset() is None:
            findings.append(
                {**where, "detail": "a time with no time zone: its session cannot be placed"}
            )
            continue
        if not calendar.in_session(instant):
            local = instant.astimezone(calendar.zone())
            findings.append(
                {
                    **where,
                    "local_time": f"{local:%H:%M}",
                    "detail": f"{local:%H:%M} local time, outside the session {calendar.hours()}",
                }
            )
    if not intraday:
        return Outcome(
            note="Only daily bars: a daily bar carries no time of day, so there is no "
            "session time to check.",
            applicable=False,
        )
    return Outcome(findings, {"intraday_rows": intraday, "session": calendar.hours()})


# The store's schema, per table: field -> kind. `?` allows a missing value. A missing
# price or volume is the missing-values rule's finding, not a schema fault.
SCHEMA = {
    "securities": {
        "security_id": "str",
        "name": "str",
        "asset_class": "str",
        "currency": "str",
        "listed_on": "date",
    },
    "symbol_history": {
        "security_id": "str",
        "ticker": "str",
        "valid_from": "date",
        "valid_to": "date?",
        "published_at": "str",
    },
    "bars": {
        "security_id": "str",
        "time": "time",
        "open": "number?",
        "high": "number?",
        "low": "number?",
        "close": "number?",
        "volume": "number?",
        "ingested_at": "time?",
    },
    "actions": {
        "id": "str",
        "security_id": "str",
        "type": "action",
        "ex_date": "date",
        "published_at": "str",
        "ratio": "number?",
        "amount": "number?",
        "price": "number?",
        "proceeds": "number?",
        "new_ticker": "str?",
    },
    "observations": {
        "id": "str",
        "security_id": "str",
        "field": "str",
        "period": "str",
        "value": "number?",
        "event_time": "str",
        "published_at": "str",
    },
    "membership": {
        "id": "str",
        "universe": "str",
        "security_id": "str",
        "member": "bool",
        "effective_at": "str",
        "published_at": "str",
    },
    "sectors": {
        "id": "str",
        "security_id": "str",
        "scheme": "str",
        "sector": "str",
        "effective_from": "date",
        "effective_to": "date?",
        "published_at": "str",
    },
}
REQUIRED_TABLES = ("securities", "symbol_history", "bars", "actions", "observations", "membership")


def _date_text(value) -> bool:
    if not isinstance(value, str) or len(value) != 10:
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _fits(kind: str, value) -> bool:
    optional = kind.endswith("?")
    kind = kind.rstrip("?")
    if value is None:
        return optional
    if kind == "str":
        return isinstance(value, str) and value != ""
    if kind == "date":
        return _date_text(value)
    if kind == "number":
        return not isinstance(value, bool) and isinstance(value, (int, float))
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "action":
        return value in corporate_actions.TYPES
    if kind == "time":  # a session date, or an ISO-8601 time for intraday bars
        if _date_text(value):
            return True
        try:
            datetime.fromisoformat(value)
        except TypeError, ValueError:
            return False
        return isinstance(value, str)
    raise ValueError(kind)


def schema(tables: dict, params: dict, context: Context) -> Outcome:
    """The tables a store needs are there, and each row has its fields with the right
    types (a known action type, dates as YYYY-MM-DD, numbers as numbers)."""
    findings = []
    for table in REQUIRED_TABLES:
        if table not in tables:
            findings.append(
                {"table": table, "level": "fail", "detail": f"the {table} table is missing"}
            )
    for table, fields in SCHEMA.items():
        for row in tables.get(table, []):
            for name, kind in fields.items():
                value = row.get(name)
                if _fits(kind, value):
                    continue
                expected = {
                    "str": "text",
                    "date": "a date (YYYY-MM-DD)",
                    "number": "a number",
                    "bool": "true or false",
                    "action": "a known action type",
                    "time": "a date or an ISO-8601 time",
                }[kind.rstrip("?")]
                findings.append(
                    {
                        "table": table,
                        "id": row.get("id"),
                        "security_id": row.get("security_id"),
                        "time": row.get("time"),
                        "field": name,
                        "level": "fail",
                        "detail": f"{table}.{name} is {value!r}, not {expected}",
                    }
                )
    metrics = {
        "schema_version": context.schema_version,
        "tables": {name: len(rows) for name, rows in sorted(tables.items())},
    }
    if context.write_check is not None:
        metrics["write_check"] = context.write_check
    return Outcome(findings, metrics)


NO_EARLIER = (
    "No earlier version to compare with: this is the dataset's first version, or the "
    "version named is not an earlier one."
)
MAX_METRIC_ROWS = 200


# ---------------------------------------------------------------- registry


@dataclass(frozen=True)
class Rule:
    """A rule and its parameters. `version` is None for the six original rules, whose
    stored result keeps its original shape (and is version 1 in the catalog); a newer
    rule's result also carries `version`, `counts` and, when it has them, `metrics` and
    `note`. `bounds` gives (min, max, integer) per parameter (default 0 to 1e9);
    `ordered` pairs must satisfy first <= second."""

    label: str
    description: str
    defaults: dict
    check: Callable
    version: int | None = None
    bounds: dict = dataclass_field(default_factory=dict)
    ordered: tuple = ()
    uses_calendar: bool = False
    compares_versions: Callable[[dict], int | None] | None = None


def _integer(low, high):
    return (low, high, True)


RULES: dict[str, Rule] = {
    "missing_values": Rule(
        "Missing values",
        "Prices, volumes, action amounts and observation values are present and finite.",
        {"max_fraction": 0.0},
        missing_values,
    ),
    "duplicates": Rule(
        "Duplicate records",
        "No two bars share a session, no two actions a type and ex-date, no two revisions "
        "of a fact every time, no two membership events every time.",
        {},
        duplicates,
    ),
    "timestamp_order": Rule(
        "Timestamp order",
        "Bars strictly increase in stored order; an observation is published after its event "
        "and within max_lag_days; nothing is ingested before it was published.",
        {"max_lag_days": 400.0},
        timestamp_order,
    ),
    "price_sanity": Rule(
        "Price sanity",
        "Prices are above min_price, and high and low bracket open and close.",
        {"min_price": 0.0},
        price_sanity,
    ),
    "volume_sanity": Rule(
        "Volume sanity",
        "No negative volume, no zero volume unless allowed, and no volume above "
        "spike_multiple times the security's median.",
        {"spike_multiple": 25.0, "allow_zero": False},
        volume_sanity,
    ),
    "adjustment_consistency": Rule(
        "Adjustment-factor consistency",
        "Share ratios are positive and fit their type; on an ex-date the raw close moves by "
        "about 1/ratio (within tolerance, in log terms); dividends are below the previous "
        "close; rights issues, spin-offs, mergers and acquisitions have usable terms and the "
        "securities they name; a symbol change has its ticker interval; no bars follow a "
        "delisting, merger or acquisition; and no close-to-close move beyond "
        "max_unexplained_move (log) lacks a share action, rights issue or spin-off.",
        {"tolerance": 0.25, "max_unexplained_move": 0.5},
        adjustment_consistency,
    ),
    "outliers": Rule(
        "Outliers (robust z-score)",
        "Each security's log returns and log volumes, scored z = 0.6745 (x - median) / MAD: "
        "a warning above z_warn, a failure above z_fail. Returns across an action's ex-date "
        "are left out; a series with fewer than min_observations points or no spread is "
        "not scored.",
        {"z_warn": 5.0, "z_fail": 10.0, "min_observations": 20, "check_volume": True},
        outliers,
        version=1,
        bounds={
            "z_warn": (0.5, 1e6, False),
            "z_fail": (0.5, 1e6, False),
            "min_observations": _integer(3, 1e6),
        },
        ordered=(("z_warn", "z_fail"),),
    ),
    "distribution_drift": Rule(
        "Distribution drift",
        "Per security, the last recent_sessions sessions against the reference_sessions "
        "before them (or, with compare_versions, this version against reference_version, "
        "0 meaning the previous one): two-sample Kolmogorov-Smirnov on log returns, "
        "rejected at ks_alpha_warn / ks_alpha_fail with the large-sample bound; PSI on "
        "volume in psi_buckets reference quantile buckets, warning at psi_warn and failing "
        "at psi_fail, and only above the index's no-drift bound at the same alphas.",
        {
            "compare_versions": False,
            "reference_version": 0,
            "recent_sessions": 60,
            "reference_sessions": 250,
            "min_returns": 20,
            "ks_alpha_warn": 0.01,
            "ks_alpha_fail": 0.001,
            "psi_buckets": 10,
            "psi_warn": 0.1,
            "psi_fail": 0.25,
        },
        distribution_drift,
        version=1,
        bounds={
            "reference_version": _integer(0, 1e9),
            "recent_sessions": _integer(2, 100_000),
            "reference_sessions": _integer(2, 100_000),
            "min_returns": _integer(5, 100_000),
            "ks_alpha_warn": (1e-9, 0.5, False),
            "ks_alpha_fail": (1e-9, 0.5, False),
            "psi_buckets": _integer(2, 100),
            "psi_warn": (0.0, 100.0, False),
            "psi_fail": (0.0, 100.0, False),
        },
        ordered=(("ks_alpha_fail", "ks_alpha_warn"), ("psi_warn", "psi_fail")),
        compares_versions=lambda p: int(p["reference_version"]) if p["compare_versions"] else None,
    ),
    "revisions": Rule(
        "Historical revisions",
        "Against reference_version (0: the previous version), bars whose open, high, low, "
        "close or volume changed, and bars that were removed, fail beyond max_fraction of "
        "the earlier version's bars (a warning within it). With flag_backfill, a bar added "
        "inside a security's earlier history is a warning.",
        {"reference_version": 0, "max_fraction": 0.0, "flag_backfill": True},
        revisions,
        version=1,
        bounds={"reference_version": _integer(0, 1e9), "max_fraction": (0.0, 1.0, False)},
        compares_versions=lambda p: int(p["reference_version"]),
    ),
    "cross_asset": Rule(
        "Cross-asset consistency",
        "A security misses a session at least presence_quorum of the securities trading "
        "then had (or trades on one fewer had); a return against the day's market (the "
        "median of at least min_cross_section returns) whose residual is more than "
        "robust_k robust deviations of the security's own residuals, given min_history of "
        "them (a warning); two securities with the same closes on all of at least "
        "min_overlap common sessions.",
        {
            "presence_quorum": 0.5,
            "robust_k": 5.0,
            "min_cross_section": 5,
            "min_history": 20,
            "min_overlap": 20,
        },
        cross_asset,
        version=1,
        bounds={
            "presence_quorum": (0.01, 1.0, False),
            "robust_k": (0.5, 1e6, False),
            "min_cross_section": _integer(3, 100_000),
            "min_history": _integer(5, 1e6),
            "min_overlap": _integer(2, 1e6),
        },
    ),
    "market_calendar": Rule(
        "Market calendar",
        "No bar on a weekend day or holiday of the calendar; with check_missing, no trading "
        "day missing from a security's first to its last bar (a warning while the missing "
        "days are within max_missing_fraction of those expected).",
        {"check_missing": True, "max_missing_fraction": 0.0},
        market_calendar,
        version=1,
        bounds={"max_missing_fraction": (0.0, 1.0, False)},
        uses_calendar=True,
    ),
    "trading_session": Rule(
        "Trading session",
        "Intraday or tick times fall within the calendar's session hours in its time zone "
        "and carry a time zone. Daily bars have no time of day and are not checked.",
        {},
        trading_session,
        version=1,
        uses_calendar=True,
    ),
    "schema": Rule(
        "Schema",
        "The store's tables are present and each row has its fields with the right types. "
        "Run at every write and recorded with the result, with the store's schema version.",
        {},
        schema,
        version=1,
    ),
}
DEFAULT_RULES = (
    "missing_values",
    "duplicates",
    "timestamp_order",
    "price_sanity",
    "volume_sanity",
    "adjustment_consistency",
)


def _bound(rule: Rule, name: str) -> tuple[float, float, bool]:
    return rule.bounds.get(name, (0.0, 1e9, False))


class RuleConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    enabled: bool = True
    severity: Literal["error", "warn"] = "error"
    params: dict[str, bool | int | float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def known_rule(self):
        rule = RULES.get(self.id)
        if rule is None:
            raise ValueError(f"Unknown quality rule {self.id!r}: choose from {', '.join(RULES)}.")
        unknown = set(self.params) - set(rule.defaults)
        if unknown:
            raise ValueError(f"Rule {self.id} has no parameter {', '.join(sorted(unknown))}.")
        params = {**rule.defaults, **self.params}
        for name, value in params.items():
            default = rule.defaults[name]
            low, high, integer = _bound(rule, name)
            if isinstance(default, bool):
                if not isinstance(value, bool):
                    raise ValueError(f"{self.id}.{name} must be true or false.")
            elif name not in rule.bounds:
                if isinstance(value, bool) or not math.isfinite(value) or value < 0 or value > 1e9:
                    raise ValueError(f"{self.id}.{name} must be a number from 0 to 1e9.")
                params[name] = float(value)
            else:
                if (
                    isinstance(value, bool)
                    or not math.isfinite(value)
                    or not low <= value <= high
                    or (integer and value != int(value))
                ):
                    noun = "a whole number" if integer else "a number"
                    raise ValueError(f"{self.id}.{name} must be {noun} from {low:g} to {high:g}.")
                # A whole-number parameter is stored as one, so a saved configuration
                # and its digest say 60, not 60.0.
                params[name] = int(value) if integer else float(value)
        for lower, upper in rule.ordered:
            if params[lower] > params[upper]:
                raise ValueError(f"{self.id}.{lower} must not be above {self.id}.{upper}.")
        self.params = params
        return self


class QualityConfig(BaseModel):
    """The rules to run and their settings, plus the calendar the calendar and session
    rules use (the synthetic calendar when none is given). An unset calendar is left
    out of the stored configuration, so the default configuration and its digest are
    what they always were."""

    model_config = ConfigDict(extra="forbid")

    rules: list[RuleConfig] = Field(
        default_factory=lambda: [RuleConfig(id=rule) for rule in DEFAULT_RULES],
        min_length=1,
        max_length=len(RULES),
    )
    calendar: calendars.Calendar | None = None

    @model_validator(mode="after")
    def distinct(self):
        ids = [r.id for r in self.rules]
        if len(set(ids)) != len(ids):
            raise ValueError("Each rule may be configured once.")
        return self

    @model_serializer(mode="wrap")
    def _without_unset_calendar(self, handler):
        data = handler(self)
        if isinstance(data, dict) and data.get("calendar") is None:
            data.pop("calendar", None)
        return data


def saved_config(lineage: dict | None) -> tuple[QualityConfig, int]:
    """A dataset's saved configuration and its version, or the default and 0."""
    entry = (lineage or {}).get("quality_config")
    if not entry:
        return QualityConfig(), 0
    return QualityConfig.model_validate(entry["config"]), int(entry["version"])


def write_config(config: QualityConfig) -> QualityConfig:
    """The configuration run when a version is written: the schema check is added, so
    every write records it as a quality result."""
    if any(r.id == "schema" for r in config.rules):
        return config
    return config.model_copy(update={"rules": [*config.rules, RuleConfig(id="schema")]})


def reference_version(config: QualityConfig) -> int | None:
    """The earlier version an enabled rule compares with (0: the previous one), or None.
    When two rules name different versions, the first enabled one is loaded."""
    for entry in config.rules:
        compare = RULES[entry.id].compares_versions
        if entry.enabled and compare is not None:
            wanted = compare(entry.params)
            if wanted is not None:
                return wanted
    return None


def catalog() -> dict:
    """Every rule with its defaults and bounds, the calendars, and the default config."""
    rules = []
    for rule_id, rule in RULES.items():
        bounds = {}
        for name, default in rule.defaults.items():
            if isinstance(default, bool):
                continue
            low, high, integer = _bound(rule, name)
            bounds[name] = {"min": low, "max": high, "integer": integer}
        rules.append(
            {
                "id": rule_id,
                "label": rule.label,
                "description": rule.description,
                "version": rule.version or 1,
                "default": rule_id in DEFAULT_RULES,
                "defaults": RuleConfig(id=rule_id).params,
                "bounds": bounds,
                "ordered": [list(pair) for pair in rule.ordered],
                "uses_calendar": rule.uses_calendar,
                "compares_versions": rule.compares_versions is not None,
            }
        )
    return {
        "rules": rules,
        "calendars": {name: c.model_dump(mode="json") for name, c in calendars.PRESETS.items()},
        "default_config": QualityConfig().model_dump(mode="json"),
    }


def context_for(config: QualityConfig, context: dict | None) -> Context:
    values = {k: v for k, v in (context or {}).items() if k in Context.__dataclass_fields__}
    return Context(calendar=config.calendar or calendars.SYNTHETIC, **values)


def evaluate(
    tables: dict, config: QualityConfig | None = None, context: dict | None = None
) -> dict:
    """Run the configured rules; see the module docstring for the result.

    `context` may give `number` (the version checked), `reference` ({number, bars} of an
    earlier version, for rules that compare versions), `reference_error`,
    `schema_version` and `write_check`."""
    config = config or QualityConfig()
    ctx = context_for(config, context)
    results = []
    for entry in config.rules:
        rule = RULES[entry.id]
        result = {
            "id": entry.id,
            "label": rule.label,
            "description": rule.description,
            "severity": entry.severity,
            "params": entry.params,
        }
        if rule.version is not None:
            result["version"] = rule.version
        if not entry.enabled:
            extra = {"counts": {"fail": 0, "warn": 0}} if rule.version is not None else {}
            results.append({**result, "status": "skipped", "count": 0, "examples": [], **extra})
            continue
        if rule.version is None:
            findings, allowed = rule.check(tables, entry.params)
            status = "fail" if len(findings) > allowed else "pass"
            results.append(
                {
                    **result,
                    "status": status,
                    "count": len(findings),
                    "examples": findings[:EXAMPLES],
                }
            )
            continue
        outcome = rule.check(tables, entry.params, ctx)
        fails = [f for f in outcome.findings if f.get("level", "fail") == "fail"]
        warns = [f for f in outcome.findings if f.get("level", "fail") != "fail"]
        if not outcome.applicable:
            status = "skipped"
        else:
            status = "fail" if fails else "warn" if warns else "pass"
        results.append(
            {
                **result,
                "status": status,
                "count": len(outcome.findings),
                "counts": {"fail": len(fails), "warn": len(warns)},
                "examples": (fails + warns)[:EXAMPLES],
                **({"metrics": outcome.metrics} if outcome.metrics is not None else {}),
                **({"note": outcome.note} if outcome.note else {}),
            }
        )
    failed = [r for r in results if r["status"] == "fail"]
    warned = [r for r in results if r["status"] == "warn"]
    status = (
        "fail"
        if any(r["severity"] == "error" for r in failed)
        else "warn"
        if failed or warned
        else "pass"
    )
    dumped = config.model_dump(mode="json")
    return {
        "status": status,
        "config": dumped,
        "config_sha256": digest(dumped),
        "rules": results,
        "rows": {table: len(rows) for table, rows in sorted(tables.items())},
    }
