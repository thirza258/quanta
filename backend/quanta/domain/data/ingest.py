"""Normalising ingested daily OHLCV records: schema, numbers, timestamps, duplicates, order.

Pure functions, no I/O. An adapter turns its source into records (dicts of source
fields, each with its row number); `normalize` validates and converts one page of them;
`assemble` deduplicates and orders everything accepted, across pages, when the version
is built. A record that cannot be represented becomes a dead letter with a reason and
is never repaired. A record that can be represented but looks wrong (a high below its
low, a zero volume) is kept: that is the quality rules' job, as for any store.

**Timestamps.** Every value is first read as an instant and normalised to UTC:

- `YYYY-MM-DD` names a session directly; no conversion is needed;
- an ISO-8601 time with an offset (`Z`, `+00:00`, `-05:00`) is converted to UTC;
- a naive time is read in the `timezone` setting, and is a dead letter without one;
- a number is seconds since 1970-01-01 UTC (milliseconds when above 1e11).

The store holds daily bars, so each instant is then given its session: its calendar
date in the `timezone` setting (the exchange's zone), or in UTC when none is set. A bar
stamped `2024-01-04T20:00:00-05:00` is 01:00 UTC on the 5th: with `timezone` set to
`America/New_York` its session is 2024-01-04, and without it 2024-01-05.

**Duplicates.** Two records of one security on one session are duplicates. When every
value is equal the later one is dropped and counted; otherwise the first (by row) is
kept and each later one is a dead letter that names it.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

UTC = timezone.utc
PRICES = ("open", "high", "low", "close")
REQUIRED = ("time", *PRICES, "volume")
IDENTITY = ("security_id", "symbol")
FIELDS = (*REQUIRED, *IDENTITY)
ALIASES = {
    "time": ("time", "date", "timestamp", "datetime", "day"),
    "open": ("open",),
    "high": ("high",),
    "low": ("low",),
    "close": ("close",),
    "volume": ("volume", "vol"),
    "symbol": ("symbol", "ticker"),
    "security_id": ("security_id",),
}
REASONS = {
    "missing_field": "A required value is empty or absent.",
    "bad_number": "A price or volume is not a number.",
    "non_finite": "A price or volume is NaN or infinite.",
    "bad_timestamp": "The time cannot be read as a date, an ISO-8601 time or epoch seconds.",
    "naive_timestamp": "The time has no zone and no timezone setting says which zone it is in.",
    "out_of_range": "The time is before 1900 or after 2100.",
    "bad_symbol": "The symbol or security id is too long or has characters other than "
    "letters, digits, '.', '-', '_' and ':'.",
    "duplicate_conflict": "Another record of the same security and session has different values.",
}
SYMBOL = re.compile(r"[A-Za-z0-9._:\-]{1,40}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
NUMBER = re.compile(r"-?\d+(\.\d+)?")
VALUES = (*PRICES, "volume", "ticker")


class SchemaError(ValueError):
    """The source lacks a required column: nothing can be ingested from it."""


class Reject(ValueError):
    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


@dataclass(frozen=True)
class Rules:
    """How to read records: the exchange's zone and the symbol of a single-symbol file."""

    timezone: str | None = None
    symbol: str | None = None

    def zone(self) -> ZoneInfo | None:
        return ZoneInfo(self.timezone) if self.timezone else None


def check_timezone(name: str | None) -> str | None:
    """`name` when it is an IANA zone (or None); raises ValueError otherwise."""
    if name is None or name == "":
        return None
    try:
        ZoneInfo(name)
    except ZoneInfoNotFoundError, ValueError:
        raise ValueError(f"Unknown time zone {name!r}; use an IANA name such as UTC.") from None
    return name


# ---------------------------------------------------------------- schema


def resolve_columns(
    available: Iterable[str], mapping: dict[str, str], rules: Rules
) -> dict[str, str]:
    """Canonical field -> source column. Raises SchemaError naming what is missing.

    `mapping` names source columns explicitly; otherwise a column matches a field or one
    of its aliases, ignoring case and surrounding spaces."""
    columns = [str(c) for c in available]
    folded = {c.strip().lower(): c for c in columns}
    resolved: dict[str, str] = {}
    for field in FIELDS:
        if field in mapping:
            wanted = mapping[field]
            if wanted not in columns:
                raise SchemaError(
                    f"The column {wanted!r} mapped to {field} is not in the source. "
                    f"Its columns are: {', '.join(columns) or 'none'}."
                )
            resolved[field] = wanted
            continue
        for alias in ALIASES[field]:
            if alias in folded:
                resolved[field] = folded[alias]
                break
    missing = [f for f in REQUIRED if f not in resolved]
    if not any(f in resolved for f in IDENTITY) and not rules.symbol:
        missing.append("symbol (or set the symbol setting for a single-symbol file)")
    if missing:
        raise SchemaError(
            f"The source has no column for {', '.join(missing)}. "
            f"Its columns are: {', '.join(columns) or 'none'}."
        )
    return resolved


# ---------------------------------------------------------------- values


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def number(value, field: str) -> float:
    if _blank(value):
        raise Reject("missing_field", f"{field} is empty.")
    if isinstance(value, bool):
        raise Reject("bad_number", f"{field} is a boolean, not a number.")
    if isinstance(value, (int, float, Decimal)):
        result = float(value)
    else:
        try:
            result = float(str(value).strip())
        except ValueError:
            raise Reject("bad_number", f"{field} {str(value)[:40]!r} is not a number.") from None
    if not math.isfinite(result):
        raise Reject("non_finite", f"{field} is {result}.")
    return result


def _epoch(seconds: float) -> datetime:
    if abs(seconds) > 1e11:
        seconds /= 1000.0  # milliseconds
    try:
        return datetime.fromtimestamp(seconds, UTC)
    except OverflowError, OSError, ValueError:
        raise Reject("bad_timestamp", f"{seconds} is not a usable epoch time.") from None


def session(value, rules: Rules) -> tuple[str, str | None, bool]:
    """(session date, UTC instant or None for a date, whether a zone was converted)."""
    if _blank(value):
        raise Reject("missing_field", "time is empty.")
    instant: datetime
    if isinstance(value, datetime):
        instant = value
    elif isinstance(value, date):
        return _in_range(value).isoformat(), None, False
    elif isinstance(value, bool):
        raise Reject("bad_timestamp", "time is a boolean.")
    elif isinstance(value, (int, float, Decimal)):
        instant = _epoch(float(value))
    else:
        text = str(value).strip()
        if DATE.fullmatch(text):
            try:
                day = date.fromisoformat(text)
            except ValueError:
                raise Reject("bad_timestamp", f"{text!r} is not a calendar date.") from None
            return _in_range(day).isoformat(), None, False
        if NUMBER.fullmatch(text):
            instant = _epoch(float(text))
        else:
            try:
                instant = datetime.fromisoformat(text)
            except ValueError:
                raise Reject("bad_timestamp", f"{text[:40]!r} is not a date or time.") from None
    converted = False
    if instant.tzinfo is None or instant.utcoffset() is None:
        zone = rules.zone()
        if zone is None:
            raise Reject(
                "naive_timestamp",
                f"{str(value)[:40]!r} has no time zone; set timezone to read it.",
            )
        instant = instant.replace(tzinfo=zone)
        converted = True
    elif instant.utcoffset().total_seconds() != 0:
        converted = True
    utc = instant.astimezone(UTC)
    zone = rules.zone()
    day = (utc.astimezone(zone) if zone else utc).date()
    return _in_range(day).isoformat(), utc.isoformat(), converted


def _in_range(day: date) -> date:
    if not 1900 <= day.year <= 2100:
        raise Reject("out_of_range", f"{day.isoformat()} is outside 1900-2100.")
    return day


def _identity(record: dict, columns: dict[str, str], rules: Rules) -> tuple[str, str]:
    def read(field: str) -> str | None:
        if field not in columns:
            return None
        raw = record.get(columns[field])
        return None if _blank(raw) else str(raw).strip()

    security_id, ticker = read("security_id"), read("symbol")
    if security_id is None and ticker is None:
        if any(f in columns for f in IDENTITY):
            raise Reject("missing_field", "The symbol is empty.")
        security_id = ticker = rules.symbol
    security_id = security_id or ticker
    ticker = ticker or security_id
    for value in (security_id, ticker):
        if not SYMBOL.fullmatch(value or ""):
            raise Reject("bad_symbol", f"{str(value)[:50]!r} is not a usable symbol.")
    return security_id, ticker


# ---------------------------------------------------------------- pages


def _letter(row: int, record: dict, reason: str, message: str) -> dict:
    return {
        "row": row,
        "reason": reason,
        "message": message,
        "record": {str(k)[:80]: _plain(v) for k, v in list(record.items())[:40]},
    }


def _plain(value):
    if value is None or isinstance(value, (bool, int, float)):
        return value if not isinstance(value, float) or math.isfinite(value) else str(value)
    return str(value)[:200]


def normalize(
    records: Iterable[tuple[int, dict]],
    columns: dict[str, str],
    rules: Rules,
    ingested_at: str | None = None,
) -> tuple[list[dict], list[dict], dict]:
    """One page: (accepted records, dead letters, counts).

    An accepted record has `security_id`, `ticker`, `time` (the session), the four
    prices, `volume`, `row` and `instant` (its UTC time, or None for a date). With
    `ingested_at` (the instant Quanta read the page), each record also carries it."""
    accepted, dead = [], []
    counts = {"converted": 0}
    for row, record in records:
        try:
            security_id, ticker = _identity(record, columns, rules)
            day, instant, converted = session(record.get(columns["time"]), rules)
            values = {f: number(record.get(columns[f]), f) for f in (*PRICES, "volume")}
        except Reject as error:
            dead.append(_letter(row, record, error.reason, str(error)))
            continue
        counts["converted"] += int(converted)
        accepted.append(
            {
                "security_id": security_id,
                "ticker": ticker,
                "time": day,
                **values,
                "row": row,
                "instant": instant,
                **({"ingested_at": ingested_at} if ingested_at is not None else {}),
            }
        )
    return accepted, dead, counts


def assemble(accepted: Iterable[dict]) -> tuple[list[dict], list[dict], dict]:
    """Every accepted record, across pages: (bars by security and session, dead letters
    for conflicting duplicates, counts).

    Records are taken in row order. Exact duplicates are dropped and counted; a
    conflicting one is a dead letter naming the row kept. `out_of_order` counts the kept
    records that came before an earlier-read session of the same security."""
    kept: dict[tuple[str, str], dict] = {}
    dead = []
    latest: dict[str, str] = {}
    counts = {"duplicates_dropped": 0, "conflicts": 0, "out_of_order": 0}
    for record in sorted(accepted, key=lambda r: r["row"]):
        key = (record["security_id"], record["time"])
        first = kept.get(key)
        if first is not None:
            if all(first[f] == record[f] for f in VALUES):
                counts["duplicates_dropped"] += 1
            else:
                counts["conflicts"] += 1
                different = [f for f in VALUES if first[f] != record[f]]
                dead.append(
                    _letter(
                        record["row"],
                        {k: record[k] for k in ("security_id", "ticker", "time", *VALUES[:-1])},
                        "duplicate_conflict",
                        f"Another record for {key[0]} on {key[1]} (row {first['row']}) has "
                        f"different {', '.join(different)}; the first was kept.",
                    )
                )
            continue
        if record["security_id"] in latest and record["time"] < latest[record["security_id"]]:
            counts["out_of_order"] += 1
        latest[record["security_id"]] = max(latest.get(record["security_id"], ""), record["time"])
        kept[key] = record
    bars = sorted(kept.values(), key=lambda r: (r["security_id"], r["time"]))
    return bars, dead, counts
