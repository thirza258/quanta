"""Normalising ingested intraday market events and macro series (build-queue item 15).

Pure functions, no I/O, like `ingest.py` for bars and `ingest_reference.py` for actions
and statements, whose value rules they reuse: numbers, symbols, names, time zones and
dead letters. An adapter's records become accepted records or dead letters;
`assemble` then removes duplicates across pages and orders what is kept; `checks`
counts what is representable but suspicious, which never rejects a record.

**Kinds and schemas.** Headers match case-insensitively, with aliases, or through an
explicit `columns` mapping:

- `trades`: `time`, `price`, `size`, plus `symbol` or `security_id`; optional `side`
  (`buy`, `sell`, else `unknown`), `trade_id`, `venue`;
- `quotes`: `time`, `bid`, `ask`, `bid_size`, `ask_size`, plus `symbol` or
  `security_id`; optional `venue`;
- `book`: one row per price level of an order-book snapshot: `time`, `side` (`bid` or
  `ask`), `level` (1 is the best), `price`, `size`, plus `symbol` or `security_id`;
- `indicators`: an economic indicator's releases: `series_id`, `period`, `value`,
  `event_time`, `published_at`; optional `effective_at`, `unit`;
- `rates`: interest-rate curve points: `curve_id`, `tenor` (`ON`, `TN`, `SN`, or a
  number of `D`, `W`, `M` or `Y`), `as_of` (the curve's date), `value`,
  `published_at`. `rate_unit` says what the values are (`percent`, the default,
  `decimal` or `bps`); a rate is stored as a decimal fraction;
- `fx`: exchange rates: `time` (the observation or fixing), `rate` (quote-currency units
  per one unit of the base), and `pair` (`EUR/USD`, `EURUSD`) or `base` and `quote`
  (ISO 4217-style three-letter codes); optional `bid`, `ask`, `fixing` (the benchmark
  or source name) and `published_at`;
- `commodities`: spot or futures prices: `commodity` (a root such as `CL`), `as_of`
  (the price's date), `price`; optional `delivery` (the contract month, `YYYY-MM`;
  none is spot), `unit` (`USD/bbl`), `venue`, `published_at`. A price may be zero or
  negative: futures have settled below zero (WTI, 20 April 2020).

Trades, quotes and book rows are ticks: they need a time of day, so a bare date is a
dead letter. Epoch numbers are read by magnitude: seconds, milliseconds, microseconds
or nanoseconds; times keep microseconds (nanoseconds are truncated and counted).

Indicators, rates, FX and commodities are point in time, like statements: a bare
`published_at` is the end of that day, a revision is another record with a later
`published_at`, and a read as of an instant sees the latest revision published by then
(`as_of`). An FX or commodity record without `published_at` counts as published at its
observation (an FX time, or the end of a commodity price's date).

**Ingestion time.** Every accepted record is stamped `ingested_at`, the instant its page
was read.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal

from quanta.domain.data import ingest, timeline

EVENTS = ("trades", "quotes", "book")
SERIES = ("indicators", "rates", "fx", "commodities")
# The column a series layer is filtered by (`series=` on a read).
SERIES_FIELD = {
    "indicators": "series_id",
    "rates": "curve_id",
    "fx": "pair",
    "commodities": "commodity",
}
KINDS = (*EVENTS, *SERIES)
IDENTITY = {"security_id": ("security_id",), "symbol": ("symbol", "ticker")}
TIME = ("time", "timestamp", "datetime", "ts", "date")
ALIASES = {
    "trades": {
        **IDENTITY,
        "time": TIME,
        "price": ("price", "trade_price", "px"),
        "size": ("size", "quantity", "qty", "volume", "trade_size"),
        "side": ("side", "aggressor", "aggressor_side"),
        "trade_id": ("trade_id", "id", "tid"),
        "venue": ("venue", "exchange", "mic"),
    },
    "quotes": {
        **IDENTITY,
        "time": TIME,
        "bid": ("bid", "bid_price", "bid_px"),
        "ask": ("ask", "ask_price", "ask_px", "offer"),
        "bid_size": ("bid_size", "bid_qty", "bidsize"),
        "ask_size": ("ask_size", "ask_qty", "asksize", "offer_size"),
        "venue": ("venue", "exchange", "mic"),
    },
    "book": {
        **IDENTITY,
        "time": TIME,
        "side": ("side",),
        "level": ("level", "depth", "position"),
        "price": ("price", "px"),
        "size": ("size", "quantity", "qty"),
    },
    "indicators": {
        "series_id": ("series_id", "series", "indicator", "code"),
        "period": ("period", "reference_period"),
        "value": ("value", "observation"),
        "event_time": ("event_time", "period_end", "reference_date"),
        "published_at": ("published_at", "published", "release_date", "released_at"),
        "effective_at": ("effective_at",),
        "unit": ("unit", "units"),
    },
    "rates": {
        "curve_id": ("curve_id", "curve", "series_id"),
        "tenor": ("tenor", "maturity", "term"),
        "as_of": ("as_of", "curve_date", "date"),
        "value": ("value", "rate", "yield"),
        "published_at": ("published_at", "published", "release_date"),
    },
    "fx": {
        "pair": ("pair", "currency_pair", "ccy_pair", "symbol"),
        "base": ("base", "base_currency", "from_currency"),
        "quote": ("quote", "quote_currency", "to_currency", "counter_currency"),
        "time": (*TIME, "fixing_time", "as_of"),
        "rate": ("rate", "mid", "fx_rate", "price", "close"),
        "bid": ("bid",),
        "ask": ("ask", "offer"),
        "fixing": ("fixing", "benchmark", "source"),
        "published_at": ("published_at", "published"),
    },
    "commodities": {
        "commodity": ("commodity", "root", "product", "symbol"),
        "delivery": ("delivery", "contract_month", "delivery_month", "expiry"),
        "as_of": ("as_of", "date", "trade_date", "settlement_date"),
        "price": ("price", "settle", "settlement", "close", "value"),
        "unit": ("unit", "units", "quote_unit"),
        "venue": ("venue", "exchange", "mic"),
        "published_at": ("published_at", "published"),
    },
}
REQUIRED = {
    "trades": ("time", "price", "size"),
    "quotes": ("time", "bid", "ask", "bid_size", "ask_size"),
    "book": ("time", "side", "level", "price", "size"),
    "indicators": ("series_id", "period", "value", "event_time", "published_at"),
    "rates": ("curve_id", "tenor", "as_of", "value", "published_at"),
    "fx": ("time", "rate"),
    "commodities": ("commodity", "as_of", "price"),
}
REASONS = {
    **ingest.REASONS,
    "date_only": "A tick needs a time of day, not only a date.",
    "bad_price": "A price is zero or negative.",
    "bad_size": "A size is negative, or a trade's size is zero.",
    "bad_side": "The side is not one of the values the kind allows.",
    "bad_level": "A book level is not a whole number from 1.",
    "bad_tenor": "The tenor is not ON, TN, SN or a number of D, W, M or Y.",
    "bad_name": "A series, curve, period, id or venue has characters other than letters, "
    "digits, '.', '-', '_' and ':', or more than 40.",
    "duplicate_conflict": "Another record has the same key with different values.",
    "bad_currency": "A currency is not a three-letter code, or a pair's two are the same.",
    "bad_delivery": "The delivery is not a contract month (YYYY-MM, YYYYMM or a date).",
}
RATE_UNITS = {"percent": 0.01, "decimal": 1.0, "bps": 0.0001}
NAME = re.compile(r"[A-Za-z0-9_.:\-]{1,40}")
UNIT = re.compile(r"[A-Za-z0-9_.:%/\- ]{1,20}")
CURRENCY = re.compile(r"[A-Z]{3}")
DELIVERY = re.compile(r"(\d{4})-?(\d{2})(?:-?\d{2})?")
TENOR = re.compile(r"(?i)(ON|O/N|TN|SN|(\d{1,3})\s*([DWMY]))")
FIXED_TENORS = {"ON": 1, "O/N": 1, "TN": 2, "SN": 3}
TRADE_SIDES = {"buy": "buy", "b": "buy", "sell": "sell", "s": "sell"}
BOOK_SIDES = {"bid": "bid", "b": "bid", "buy": "bid", "ask": "ask", "a": "ask", "sell": "ask"}


@dataclass(frozen=True)
class Rules(ingest.Rules):
    """Bar rules plus the unit of rate values."""

    rate_unit: str = "percent"


def fields(kind: str) -> tuple[str, ...]:
    return tuple(ALIASES[kind])


def resolve_columns(
    kind: str, available: Iterable[str], mapping: dict[str, str], rules: ingest.Rules
) -> dict[str, str]:
    """Canonical field -> source column. Raises ingest.SchemaError naming what is missing."""
    columns = [str(c) for c in available]
    folded = {c.strip().lower(): c for c in columns}
    resolved: dict[str, str] = {}
    for field, aliases in ALIASES[kind].items():
        if field in mapping:
            if mapping[field] not in columns:
                raise ingest.SchemaError(
                    f"The column {mapping[field]!r} mapped to {field} is not in the source. "
                    f"Its columns are: {', '.join(columns) or 'none'}."
                )
            resolved[field] = mapping[field]
            continue
        for alias in aliases:
            if alias in folded and folded[alias] not in resolved.values():
                resolved[field] = folded[alias]
                break
    missing = [f for f in REQUIRED[kind] if f not in resolved]
    if kind in EVENTS and not any(f in resolved for f in ingest.IDENTITY) and not rules.symbol:
        missing.append("symbol (or set the symbol setting for a single-symbol file)")
    if kind == "fx" and "pair" not in resolved and not {"base", "quote"} <= set(resolved):
        missing.append("pair (or base and quote)")
    if missing:
        raise ingest.SchemaError(
            f"The {kind} file has no column for {', '.join(missing)}. "
            f"Its columns are: {', '.join(columns) or 'none'}."
        )
    return resolved


# ---------------------------------------------------------------- values


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _get(record: dict, columns: dict[str, str], field: str):
    if field not in columns:
        return None
    value = record.get(columns[field])
    return None if _blank(value) else value


def _need(record: dict, columns: dict[str, str], field: str):
    value = _get(record, columns, field)
    if value is None:
        raise ingest.Reject("missing_field", f"{field} is empty.")
    return value


def _name(value, field: str) -> str:
    text = str(value).strip()
    if not NAME.fullmatch(text):
        raise ingest.Reject("bad_name", f"{field} {text[:50]!r} is not a usable name.")
    return text


def _epoch(number: float) -> tuple[datetime, bool]:
    """An epoch number read by magnitude; True when nanoseconds were truncated."""
    magnitude = abs(number)
    truncated = False
    if magnitude > 1e17:
        truncated = int(number) % 1000 != 0
        seconds = int(number) // 1000 / 1e6  # nanoseconds -> microseconds, exactly
    elif magnitude > 1e14:
        seconds = number / 1e6
    elif magnitude > 1e11:
        seconds = number / 1e3
    else:
        seconds = number
    try:
        return datetime.fromtimestamp(seconds, UTC), truncated
    except OverflowError, OSError, ValueError:
        raise ingest.Reject("bad_timestamp", f"{number} is not a usable epoch time.") from None


def tick_time(value, rules: ingest.Rules) -> tuple[str, bool]:
    """A tick's instant as an ISO UTC string with microseconds; True when truncated."""
    if _blank(value):
        raise ingest.Reject("missing_field", "time is empty.")
    truncated = False
    if isinstance(value, datetime):
        instant = value
    elif isinstance(value, date):
        raise ingest.Reject("date_only", REASONS["date_only"])
    elif isinstance(value, bool):
        raise ingest.Reject("bad_timestamp", "time is a boolean.")
    elif isinstance(value, (int, float, Decimal)):
        instant, truncated = _epoch(float(value) if not isinstance(value, int) else value)
    else:
        text = str(value).strip()
        if ingest.DATE.fullmatch(text):
            raise ingest.Reject("date_only", REASONS["date_only"])
        if ingest.NUMBER.fullmatch(text):
            instant, truncated = _epoch(int(text) if text.lstrip("-").isdigit() else float(text))
        else:
            # Python reads at most microseconds: cut a longer fraction, and count it.
            match = re.fullmatch(r"(.*\.\d{6})(\d+)(.*)", text)
            if match:
                text, truncated = match.group(1) + match.group(3), True
            try:
                instant = datetime.fromisoformat(text)
            except ValueError:
                raise ingest.Reject(
                    "bad_timestamp", f"{text[:40]!r} is not a date or time."
                ) from None
    if instant.tzinfo is None or instant.utcoffset() is None:
        zone = rules.zone()
        if zone is None:
            raise ingest.Reject(
                "naive_timestamp", f"{str(value)[:40]!r} has no time zone; set timezone."
            )
        instant = instant.replace(tzinfo=zone)
    utc = instant.astimezone(UTC)
    if not 1900 <= utc.year <= 2100:
        raise ingest.Reject("out_of_range", f"{utc.date().isoformat()} is outside 1900-2100.")
    return utc.isoformat(timespec="microseconds"), truncated


def _instant(value, rules: ingest.Rules, field: str, bare: str) -> str:
    """A UTC instant; a bare date is the start or end of that day (as for statements)."""
    if _blank(value):
        raise ingest.Reject("missing_field", f"{field} is empty.")
    day, utc, _ = ingest.session(value, rules)
    if utc is not None:
        return timeline.iso(datetime.fromisoformat(utc))
    moment = time.max if bare == "end" else time.min
    zone = rules.zone() or timeline.UTC
    return timeline.iso(datetime.combine(date.fromisoformat(day), moment, tzinfo=zone))


def _price(value, field: str) -> float:
    number = ingest.number(value, field)
    if number <= 0:
        raise ingest.Reject("bad_price", f"{field} {number} is not above zero.")
    return number


def _size(value, field: str, positive: bool = False) -> float:
    number = ingest.number(value, field)
    if number < 0 or (positive and number == 0):
        raise ingest.Reject("bad_size", f"{field} {number} is not a usable size.")
    return number


def tenor_years(text: str) -> float:
    """A tenor in years: a day is 1/365, a week 7/365, a month 1/12."""
    label = text.strip().upper().replace(" ", "")
    if label in FIXED_TENORS:
        return FIXED_TENORS[label] / 365
    match = TENOR.fullmatch(label)
    if not match or match.group(2) is None:
        raise ingest.Reject("bad_tenor", f"{text[:20]!r} is not a tenor.")
    count, unit = int(match.group(2)), match.group(3).upper()
    if count == 0:
        raise ingest.Reject("bad_tenor", f"{text[:20]!r} is a zero tenor.")
    return {"D": count / 365, "W": count * 7 / 365, "M": count / 12, "Y": float(count)}[unit]


# ---------------------------------------------------------------- records


def _security(record: dict, columns: dict[str, str], rules: ingest.Rules) -> tuple[str, str]:
    return ingest._identity(record, columns, rules)


def _trade(record, columns, rules) -> dict:
    security_id, ticker = _security(record, columns, rules)
    at, truncated = tick_time(_need(record, columns, "time"), rules)
    side = _get(record, columns, "side")
    side = TRADE_SIDES.get(str(side).strip().lower(), "unknown") if side is not None else "unknown"
    trade_id = _get(record, columns, "trade_id")
    venue = _get(record, columns, "venue")
    return {
        "security_id": security_id,
        "ticker": ticker,
        "time": at,
        "price": _price(_need(record, columns, "price"), "price"),
        "size": _size(_need(record, columns, "size"), "size", positive=True),
        "side": side,
        "trade_id": None if trade_id is None else _name(trade_id, "trade_id"),
        "venue": None if venue is None else _name(venue, "venue"),
        "_truncated": truncated,
    }


def _quote(record, columns, rules) -> dict:
    security_id, ticker = _security(record, columns, rules)
    at, truncated = tick_time(_need(record, columns, "time"), rules)
    venue = _get(record, columns, "venue")
    return {
        "security_id": security_id,
        "ticker": ticker,
        "time": at,
        "bid": _price(_need(record, columns, "bid"), "bid"),
        "ask": _price(_need(record, columns, "ask"), "ask"),
        "bid_size": _size(_need(record, columns, "bid_size"), "bid_size"),
        "ask_size": _size(_need(record, columns, "ask_size"), "ask_size"),
        "venue": None if venue is None else _name(venue, "venue"),
        "_truncated": truncated,
    }


def _level(record, columns, rules) -> dict:
    security_id, ticker = _security(record, columns, rules)
    at, truncated = tick_time(_need(record, columns, "time"), rules)
    raw_side = str(_need(record, columns, "side")).strip().lower()
    if raw_side not in BOOK_SIDES:
        raise ingest.Reject("bad_side", f"side {raw_side[:20]!r} is not bid or ask.")
    level = ingest.number(_need(record, columns, "level"), "level")
    if level < 1 or level != int(level):
        raise ingest.Reject("bad_level", f"level {level} is not a whole number from 1.")
    return {
        "security_id": security_id,
        "ticker": ticker,
        "time": at,
        "side": BOOK_SIDES[raw_side],
        "level": int(level),
        "price": _price(_need(record, columns, "price"), "price"),
        "size": _size(_need(record, columns, "size"), "size"),
        "_truncated": truncated,
    }


def _indicator(record, columns, rules) -> dict:
    effective = _get(record, columns, "effective_at")
    unit = _get(record, columns, "unit")
    return {
        "series_id": _name(_need(record, columns, "series_id"), "series_id"),
        "period": _name(_need(record, columns, "period"), "period"),
        "value": ingest.number(_need(record, columns, "value"), "value"),
        "event_time": _instant(_need(record, columns, "event_time"), rules, "event_time", "end"),
        "published_at": _instant(
            _need(record, columns, "published_at"), rules, "published_at", "end"
        ),
        "effective_at": None
        if effective is None
        else _instant(effective, rules, "effective_at", "start"),
        "unit": None if unit is None else _name(unit, "unit"),
    }


def _rate(record, columns, rules) -> dict:
    tenor = str(_need(record, columns, "tenor")).strip().upper().replace(" ", "")
    years = tenor_years(tenor)
    as_of = _need(record, columns, "as_of")
    day, _, _ = ingest.session(as_of, rules)
    raw = ingest.number(_need(record, columns, "value"), "value")
    scale = RATE_UNITS[getattr(rules, "rate_unit", "percent")]  # bars' Rules: percent
    return {
        "curve_id": _name(_need(record, columns, "curve_id"), "curve_id"),
        "tenor": "ON" if tenor == "O/N" else tenor,
        "years": years,
        "as_of": day,
        # Stored as a decimal fraction, rounded so 5.25 percent is exactly 0.0525.
        "value": round(raw * scale, 12),
        "published_at": _instant(
            _need(record, columns, "published_at"), rules, "published_at", "end"
        ),
    }


def _currency(value, field: str) -> str:
    code = str(value).strip().upper()
    if not CURRENCY.fullmatch(code):
        raise ingest.Reject("bad_currency", f"{field} {code[:20]!r} is not a three-letter code.")
    return code


def _pair(record, columns) -> tuple[str, str]:
    base, quote = _get(record, columns, "base"), _get(record, columns, "quote")
    if base is not None and quote is not None:
        found = _currency(base, "base"), _currency(quote, "quote")
    else:
        text = re.sub(r"[\s/_\-.]", "", str(_need(record, columns, "pair"))).upper()
        if len(text) != 6:
            raise ingest.Reject("bad_currency", f"pair {text[:20]!r} is not two currencies.")
        found = _currency(text[:3], "base"), _currency(text[3:], "quote")
    if found[0] == found[1]:
        raise ingest.Reject("bad_currency", f"The pair's currencies are both {found[0]}.")
    return found


def _optional_price(record, columns, field: str) -> float | None:
    value = _get(record, columns, field)
    return None if value is None else _price(value, field)


def _fx(record, columns, rules) -> dict:
    base, quote = _pair(record, columns)
    observed = _instant(_need(record, columns, "time"), rules, "time", "end")
    published = _get(record, columns, "published_at")
    fixing = _get(record, columns, "fixing")
    return {
        "pair": f"{base}/{quote}",
        "base": base,
        "quote": quote,
        "time": observed,
        "rate": _price(_need(record, columns, "rate"), "rate"),
        "bid": _optional_price(record, columns, "bid"),
        "ask": _optional_price(record, columns, "ask"),
        "fixing": None if fixing is None else _name(fixing, "fixing"),
        "published_at": observed
        if published is None
        else _instant(published, rules, "published_at", "end"),
    }


def delivery_month(value) -> str:
    """A contract month as `YYYY-MM` from `YYYY-MM`, `YYYYMM` or a date."""
    text = str(value).strip()
    found = DELIVERY.fullmatch(text)
    if not found or not 1 <= int(found.group(2)) <= 12:
        raise ingest.Reject("bad_delivery", f"delivery {text[:20]!r} is not a contract month.")
    return f"{found.group(1)}-{found.group(2)}"


def _commodity(record, columns, rules) -> dict:
    raw_day = _need(record, columns, "as_of")
    day, _, _ = ingest.session(raw_day, rules)
    delivery = _get(record, columns, "delivery")
    unit = _get(record, columns, "unit")
    if unit is not None and not UNIT.fullmatch(str(unit).strip()):
        raise ingest.Reject("bad_name", f"unit {str(unit)[:30]!r} is not a usable unit.")
    venue = _get(record, columns, "venue")
    published = _get(record, columns, "published_at")
    return {
        "commodity": _name(_need(record, columns, "commodity"), "commodity").upper(),
        "delivery": None if delivery is None else delivery_month(delivery),
        "as_of": day,
        # Zero and negative prices are kept: futures have settled below zero.
        "price": ingest.number(_need(record, columns, "price"), "price"),
        "unit": None if unit is None else str(unit).strip(),
        "venue": None if venue is None else _name(venue, "venue"),
        "published_at": _instant(
            day if published is None else published, rules, "published_at", "end"
        ),
    }


READERS = {
    "trades": _trade,
    "quotes": _quote,
    "book": _level,
    "indicators": _indicator,
    "rates": _rate,
    "fx": _fx,
    "commodities": _commodity,
}


def normalize(
    kind: str,
    records: Iterable[tuple[int, dict]],
    columns: dict[str, str],
    rules: ingest.Rules,
    received: str,
) -> tuple[list[dict], list[dict], dict]:
    """One page: (accepted records, dead letters, counts). `received` is stamped on every
    accepted record as its `ingested_at`; `converted` counts truncated tick times."""
    read = READERS[kind]
    accepted, dead, truncated = [], [], 0
    for row, record in records:
        try:
            found = read(record, columns, rules)
        except ingest.Reject as error:
            dead.append(ingest._letter(row, record, error.reason, str(error)))
            continue
        truncated += bool(found.pop("_truncated", False))
        accepted.append({**found, "row": row, "ingested_at": received})
    return accepted, dead, {"converted": truncated}


# ---------------------------------------------------------------- assembly


COLUMNS = {
    "trades": ("security_id", "ticker", "time", "price", "size", "side", "trade_id", "venue"),
    "quotes": (
        "security_id",
        "ticker",
        "time",
        "bid",
        "ask",
        "bid_size",
        "ask_size",
        "venue",
    ),
    "book": ("security_id", "ticker", "time", "side", "level", "price", "size"),
    "indicators": (
        "series_id",
        "period",
        "value",
        "event_time",
        "published_at",
        "effective_at",
        "unit",
    ),
    "rates": ("curve_id", "tenor", "years", "as_of", "value", "published_at"),
    "fx": ("pair", "base", "quote", "time", "rate", "bid", "ask", "fixing", "published_at"),
    "commodities": ("commodity", "delivery", "as_of", "price", "unit", "venue", "published_at"),
}
# What two records of one fact share. A trade without an id is keyed by all it says, so
# only an exact repeat is a duplicate.
KEYS = {
    "quotes": ("security_id", "time", "venue"),
    "book": ("security_id", "time", "side", "level"),
    "indicators": ("series_id", "period", "published_at"),
    "rates": ("curve_id", "tenor", "as_of", "published_at"),
    "fx": ("pair", "time", "fixing", "published_at"),
    "commodities": ("commodity", "delivery", "as_of", "venue", "published_at"),
}
ORDER = {
    "trades": ("security_id", "time", "row"),
    "quotes": ("security_id", "time", "row"),
    "book": ("security_id", "time", "side", "level"),
    "indicators": ("series_id", "period", "published_at"),
    "rates": ("curve_id", "as_of", "years", "published_at"),
    "fx": ("pair", "time", "fixing", "published_at"),
    "commodities": ("commodity", "as_of", "delivery", "venue", "published_at"),
}
# What one fact of a series is; its revisions differ only in when they were published.
FACT = {
    "indicators": ("series_id", "period"),
    "rates": ("curve_id", "tenor", "as_of"),
    "fx": ("pair", "time", "fixing"),
    "commodities": ("commodity", "delivery", "as_of", "venue"),
}


def key(kind: str, record: dict) -> tuple:
    if kind == "trades":
        if record.get("trade_id"):
            return (record["security_id"], record.get("venue"), record["trade_id"])
        return tuple(record.get(c) for c in COLUMNS["trades"])
    return tuple(record.get(c) for c in KEYS[kind])


def content(kind: str, record: dict) -> tuple:
    return tuple(record.get(c) for c in COLUMNS[kind])


def assemble(kind: str, accepted: Iterable[dict]) -> tuple[list[dict], list[dict], dict]:
    """Every accepted record across pages: (records in stored order, dead letters,
    counts). An exact repeat is dropped and counted; a record sharing a key with an
    earlier one but differing is a dead letter naming the row kept."""
    kept: dict[tuple, dict] = {}
    dead = []
    counts = {"duplicates_dropped": 0, "conflicts": 0, "out_of_order": 0}
    previous = None
    for record in sorted(accepted, key=lambda r: r["row"]):
        place = (record.get("security_id") or "", record.get("time") or "")
        if kind in EVENTS and previous is not None and place < previous:
            counts["out_of_order"] += 1
        previous = place if kind in EVENTS else previous
        found = kept.get(key(kind, record))
        if found is None:
            kept[key(kind, record)] = record
        elif content(kind, found) == content(kind, record):
            counts["duplicates_dropped"] += 1
        else:
            counts["conflicts"] += 1
            dead.append(
                ingest._letter(
                    record["row"],
                    {k: v for k, v in record.items() if k != "row"},
                    "duplicate_conflict",
                    f"Row {found['row']} has the same key {list(key(kind, record))} with "
                    "different values; the first was kept.",
                )
            )
    ordered = sorted(kept.values(), key=lambda r: tuple(_sortable(r.get(f)) for f in ORDER[kind]))
    return ordered, dead, counts


def _sortable(value):
    return (value is None, value if value is not None else 0)


# ---------------------------------------------------------------- checks


def checks(kind: str, records: list[dict]) -> dict[str, int]:
    """Counts of representable but suspicious records; none is rejected for them.

    - quotes: `crossed` (bid above ask) and `locked` (bid equal to ask);
    - book: snapshots whose levels are not 1..n per side (`level_gaps`), whose bids do
      not fall or asks do not rise with the level (`unordered_levels`), or whose best
      bid is not below the best ask (`crossed_snapshots`);
    - trades: `zero_price` cannot happen (a dead letter), so no count;
    - fx: `crossed` (bid above ask), `outside_spread` (a rate outside its own bid and
      ask) and `inverse_pairs` (both EUR/USD and USD/EUR in one file);
    - commodities: `negative_prices`, `zero_prices` and `after_delivery` (a price dated
      after its contract month)."""
    found: dict[str, int] = {}
    if kind == "quotes":
        found["crossed"] = sum(1 for r in records if r["bid"] > r["ask"])
        found["locked"] = sum(1 for r in records if r["bid"] == r["ask"])
    elif kind == "book":
        snapshots: dict[tuple, dict[str, list[dict]]] = {}
        for r in records:
            sides = snapshots.setdefault((r["security_id"], r["time"]), {"bid": [], "ask": []})
            sides[r["side"]].append(r)
        gaps = unordered = crossed = 0
        for sides in snapshots.values():
            for side, levels in sides.items():
                levels.sort(key=lambda r: r["level"])
                if [r["level"] for r in levels] != list(range(1, len(levels) + 1)):
                    gaps += 1
                prices = [r["price"] for r in levels]
                pairs = list(zip(prices, prices[1:]))
                if side == "bid" and any(a <= b for a, b in pairs):
                    unordered += 1
                if side == "ask" and any(a >= b for a, b in pairs):
                    unordered += 1
            if (
                sides["bid"]
                and sides["ask"]
                and sides["bid"][0]["price"] >= sides["ask"][0]["price"]
            ):
                crossed += 1
        found.update(
            {"snapshots": len(snapshots), "level_gaps": gaps, "unordered_levels": unordered,
             "crossed_snapshots": crossed}
        )  # fmt: skip
    elif kind == "fx":
        quoted = [r for r in records if r["bid"] is not None and r["ask"] is not None]
        found["crossed"] = sum(1 for r in quoted if r["bid"] > r["ask"])
        found["outside_spread"] = sum(
            1 for r in quoted if r["bid"] <= r["ask"] and not r["bid"] <= r["rate"] <= r["ask"]
        )
        pairs = {r["pair"] for r in records}
        found["inverse_pairs"] = (
            sum(1 for p in pairs if p.split("/")[1] + "/" + p.split("/")[0] in pairs) // 2
        )
    elif kind == "commodities":
        found["negative_prices"] = sum(1 for r in records if r["price"] < 0)
        found["zero_prices"] = sum(1 for r in records if r["price"] == 0)
        found["after_delivery"] = sum(
            1 for r in records if r["delivery"] is not None and r["as_of"][:7] > r["delivery"]
        )
    return found


# ---------------------------------------------------------------- point in time


def as_of(kind: str, records: list[dict], at: str) -> list[dict]:
    """The latest revision of each fact of a series (FACT) published by `at`."""
    if kind not in SERIES:
        raise ValueError(f"{kind} is not point in time.")
    cut = timeline.instant(at)
    latest: dict[tuple, tuple[datetime, dict]] = {}
    fact = FACT[kind]
    for record in records:
        published = timeline.parse(record["published_at"]).astimezone(UTC)
        if published > cut:
            continue
        name = tuple(record[f] for f in fact)
        known = latest.get(name)
        if known is None or published > known[0]:
            latest[name] = (published, record)
    chosen = [record for _, record in latest.values()]
    return sorted(chosen, key=lambda r: tuple(_sortable(r.get(f)) for f in ORDER[kind]))
