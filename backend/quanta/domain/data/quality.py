"""A configurable data-quality rule engine over a security store's tables.

`evaluate(tables, config)` runs the configured rules and returns one result per rule:
`pass`, `fail` or `skipped` (disabled), with the number of findings, up to five
examples, and the parameters used. A failing rule of severity `error` fails the whole
check; one of severity `warn` only warns. The configuration and its SHA-256 are part
of the result, so a stored result says exactly what was checked.

`tables` holds the store's rows as dicts, in stored order: `securities`,
`symbol_history`, `bars`, `actions`, `observations`, `membership` and, when the store
has any, `sectors`.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quanta.domain.data import corporate_actions, timeline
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


@dataclass(frozen=True)
class Rule:
    label: str
    description: str
    defaults: dict
    check: Callable[[dict, dict], tuple[list[dict], int]]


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
}


class RuleConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    enabled: bool = True
    severity: Literal["error", "warn"] = "error"
    params: dict[str, bool | float] = Field(default_factory=dict)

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
            if isinstance(default, bool):
                if not isinstance(value, bool):
                    raise ValueError(f"{self.id}.{name} must be true or false.")
            elif isinstance(value, bool) or not math.isfinite(value) or value < 0 or value > 1e9:
                raise ValueError(f"{self.id}.{name} must be a number from 0 to 1e9.")
            else:
                params[name] = float(value)
        self.params = params
        return self


class QualityConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rules: list[RuleConfig] = Field(
        default_factory=lambda: [RuleConfig(id=rule) for rule in RULES],
        min_length=1,
        max_length=len(RULES),
    )

    @model_validator(mode="after")
    def distinct(self):
        ids = [r.id for r in self.rules]
        if len(set(ids)) != len(ids):
            raise ValueError("Each rule may be configured once.")
        return self


def evaluate(tables: dict, config: QualityConfig | None = None) -> dict:
    """Run the configured rules; see the module docstring for the result."""
    config = config or QualityConfig()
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
        if not entry.enabled:
            results.append({**result, "status": "skipped", "count": 0, "examples": []})
            continue
        findings, allowed = rule.check(tables, entry.params)
        status = "fail" if len(findings) > allowed else "pass"
        results.append(
            {**result, "status": status, "count": len(findings), "examples": findings[:EXAMPLES]}
        )
    failed = [r for r in results if r["status"] == "fail"]
    status = (
        "fail" if any(r["severity"] == "error" for r in failed) else "warn" if failed else "pass"
    )
    dumped = config.model_dump(mode="json")
    return {
        "status": status,
        "config": dumped,
        "config_sha256": digest(dumped),
        "rules": results,
        "rows": {table: len(rows) for table, rows in sorted(tables.items())},
    }
