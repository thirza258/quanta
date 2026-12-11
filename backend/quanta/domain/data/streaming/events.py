"""Stream events: the declared schema, UTC normalisation, content hashes and the reasons
an event is dead-lettered (docs/DATA_LAB.md, "Streaming pipelines").

An event is a flat record: `id`, `kind` (`trade`, `quote` or `bar`), `symbol`, `time`
and the kind's fields. In flight it is an `Event`: the record, the source's sequence
number (arrival order), the virtual time it arrived at and, once a `normalize_time`
stage has read it, its event time in UTC milliseconds.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

UTC = timezone.utc
SYMBOL = re.compile(r"[A-Za-z0-9._:\-]{1,40}")
ID = re.compile(r".{1,120}", re.S)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
NUMBER = re.compile(r"-?\d+(\.\d+)?")
MAX_FIELDS = 40

# The declared schema `market_events_v1`: the fields every event has, then each kind's.
# `positive` is a finite number above 0, `count` a finite number at or above 0.
COMMON = ("id", "kind", "symbol", "time")
SCHEMA = {
    "trade": {"price": "positive", "size": "positive", "side": "side"},
    "quote": {"bid": "positive", "bid_size": "count", "ask": "positive", "ask_size": "count"},
    "bar": {
        "open": "positive",
        "high": "positive",
        "low": "positive",
        "close": "positive",
        "volume": "count",
    },
}
SIDES = ("buy", "sell")

REASONS = {
    "missing_field": "A field the declared schema requires is absent or empty.",
    "bad_type": "A field has the wrong type: a number given as text, or text as a number.",
    "non_finite": "A number is NaN or infinite.",
    "bad_value": "A value is out of its domain: a price at or below zero, a negative size, "
    "a side other than buy or sell.",
    "bad_symbol": "The symbol has characters other than letters, digits, '.', '-', '_' and ':'.",
    "unknown_kind": "The kind is not one the schema stage accepts.",
    "too_many_fields": f"The event has more than {MAX_FIELDS} fields.",
    "crossed_quote": "The quote's bid is at or above its ask.",
    "inconsistent_bar": "The bar's high is below its low, or its open or close is outside them.",
    "bad_timestamp": "The time cannot be read as an ISO-8601 time or epoch seconds; a "
    "date alone is not an event time.",
    "naive_timestamp": "The time has no zone and the stage has no timezone to read it in.",
    "out_of_range": "The time is before 1900 or after 2100.",
    "duplicate_conflict": "Another event with the same id and different content was "
    "seen within the deduplication window; the first was kept.",
    "permanent_failure": "The stage failed on this event in a way a retry cannot fix.",
    "retries_exhausted": "A transient failure lasted through every attempt the retry "
    "policy allows (one attempt when the stage has none).",
}


class Reject(ValueError):
    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


@dataclass
class Event:
    seq: int
    arrival_ms: int
    record: dict
    event_ms: int | None = None
    late: bool = False
    hops: list = field(default_factory=list)

    def copy(self) -> Event:
        return Event(self.seq, self.arrival_ms, dict(self.record), self.event_ms, self.late)

    def view(self) -> dict:
        return {
            "seq": self.seq,
            "arrival_ms": self.arrival_ms,
            "event_ms": self.event_ms,
            "late": self.late,
            "record": self.record,
        }


def check_zone(name: str | None) -> str | None:
    if name is None or name == "":
        return None
    try:
        ZoneInfo(name)
    except ZoneInfoNotFoundError, ValueError:
        raise ValueError(f"Unknown time zone {name!r}; use an IANA name such as UTC.") from None
    return name


def parse_aware(text: str) -> datetime:
    value = datetime.fromisoformat(text)
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{text!r} has no time zone.")
    return value


def iso_ms(ms: int) -> str:
    """The canonical event time: ISO-8601 in UTC with `+00:00`, milliseconds when any."""
    value = datetime.fromtimestamp(ms / 1000, UTC)
    return value.isoformat(timespec="milliseconds" if ms % 1000 else "seconds")


def epoch_ms(value: datetime) -> int:
    delta = value.astimezone(UTC) - datetime(1970, 1, 1, tzinfo=UTC)
    return delta.days * 86_400_000 + delta.seconds * 1000 + delta.microseconds // 1000


def plain(value):
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    return str(value)[:200]


def sanitized(record) -> dict:
    """A bounded copy of a record for a dead letter or a side output."""
    if not isinstance(record, dict):
        return {"value": plain(record)}
    return {str(k)[:80]: plain(v) for k, v in list(record.items())[:MAX_FIELDS]}


def content_sha256(record: dict) -> str:
    """The digest of an event's content: every field but its id, canonical JSON."""
    body = {k: v for k, v in record.items() if k != "id"}
    data = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(data.encode()).hexdigest()


# ---------------------------------------------------------------- schema


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _number(record: dict, name: str, domain: str) -> float:
    value = record.get(name)
    if _blank(value):
        raise Reject("missing_field", f"{name} is missing.")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise Reject("bad_type", f"{name} {str(value)[:40]!r} is not a number.")
    if not math.isfinite(value):
        raise Reject("non_finite", f"{name} is {value}.")
    if domain == "positive" and value <= 0:
        raise Reject("bad_value", f"{name} {value} must be above zero.")
    if domain == "count" and value < 0:
        raise Reject("bad_value", f"{name} {value} must not be negative.")
    return float(value)


def check_schema(record, kinds: tuple[str, ...]) -> None:
    """Raise Reject when `record` breaks the declared schema `market_events_v1`."""
    if not isinstance(record, dict):
        raise Reject("bad_type", "An event is a JSON object.")
    if len(record) > MAX_FIELDS:
        raise Reject("too_many_fields", f"The event has {len(record)} fields.")
    for name in COMMON:
        if _blank(record.get(name)):
            raise Reject("missing_field", f"{name} is missing.")
    if not isinstance(record["id"], str) or not ID.fullmatch(record["id"]):
        raise Reject("bad_type", "id is a string of 1 to 120 characters.")
    kind = record["kind"]
    if kind not in SCHEMA or kind not in kinds:
        raise Reject("unknown_kind", f"Kind {str(kind)[:40]!r} is not one of {', '.join(kinds)}.")
    if not isinstance(record["symbol"], str) or not SYMBOL.fullmatch(record["symbol"]):
        raise Reject("bad_symbol", f"{str(record['symbol'])[:50]!r} is not a usable symbol.")
    values = {}
    for name, domain in SCHEMA[kind].items():
        if domain == "side":
            side = record.get(name)
            if _blank(side):
                raise Reject("missing_field", f"{name} is missing.")
            if side not in SIDES:
                raise Reject("bad_value", f"side {str(side)[:20]!r} is not buy or sell.")
            continue
        values[name] = _number(record, name, domain)
    if kind == "quote" and values["bid"] >= values["ask"]:
        raise Reject("crossed_quote", f"bid {values['bid']} is at or above ask {values['ask']}.")
    if kind == "bar":
        low, high = values["low"], values["high"]
        if high < low or not (low <= values["open"] <= high and low <= values["close"] <= high):
            raise Reject(
                "inconsistent_bar", "The bar's open and close must lie between its low and high."
            )


# ---------------------------------------------------------------- time


def _from_epoch(seconds: float) -> datetime:
    if abs(seconds) > 1e11:
        seconds /= 1000.0
    try:
        return datetime.fromtimestamp(seconds, UTC)
    except OverflowError, OSError, ValueError:
        raise Reject("bad_timestamp", f"{seconds} is not a usable epoch time.") from None


def normalize_time(value, zone: ZoneInfo | None) -> tuple[int, bool]:
    """(UTC milliseconds, whether a conversion was needed). Raises Reject.

    An ISO time with an offset is converted to UTC; a naive one is read in `zone` and is
    refused without it; a number is epoch seconds (milliseconds above 1e11). A date
    alone is refused: it names a day, not the instant an event happened."""
    if _blank(value):
        raise Reject("missing_field", "time is missing.")
    if isinstance(value, bool):
        raise Reject("bad_timestamp", "time is a boolean.")
    converted = False
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise Reject("bad_timestamp", f"time is {value}.")
        instant, converted = _from_epoch(float(value)), True
    else:
        text = str(value).strip()
        if DATE.fullmatch(text):
            raise Reject("bad_timestamp", f"{text!r} is a date, not an event time.")
        if NUMBER.fullmatch(text):
            instant, converted = _from_epoch(float(text)), True
        else:
            try:
                instant = datetime.fromisoformat(text)
            except ValueError:
                raise Reject("bad_timestamp", f"{text[:40]!r} is not an ISO-8601 time.") from None
            if instant.tzinfo is None or instant.utcoffset() is None:
                if zone is None:
                    raise Reject(
                        "naive_timestamp",
                        f"{text[:40]!r} has no time zone; set the stage's timezone.",
                    )
                instant, converted = instant.replace(tzinfo=zone), True
            elif instant.utcoffset().total_seconds() != 0:
                converted = True
    if not 1900 <= instant.astimezone(UTC).year <= 2100:
        raise Reject("out_of_range", f"{instant.isoformat()} is outside 1900-2100.")
    return epoch_ms(instant), converted
