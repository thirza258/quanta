"""Normalising ingested corporate-action and financial-statement records.

Pure functions, no I/O, like `ingest.py` for bars, whose value rules they reuse:
numbers, symbols, time zones, ranges and dead letters. An adapter's records become
accepted records or dead letters; `assemble_*` then removes duplicates across pages.
Whether a security exists in the store, and whether a record is already stored, is
checked when the records are registered (services/datasets.py).

**Schemas.** Headers match case-insensitively, with aliases, or through an explicit
`columns` mapping:

- actions: `type`, `ex_date`, `published_at`, plus `symbol` or `security_id`; optional
  `ratio`, `amount`, `price`, `cash`, `proceeds`, `other_security_id`, `reason`, `id`;
- statements: `field`, `period`, `value`, `event_time`, `published_at`, plus `symbol`
  or `security_id`; optional `effective_at`, `id`.

**Times.** Instants are normalised to UTC as for bars. A bare date has a convention
per field, each the conservative reading:

- `published_at`: the end of that day (in the `timezone` setting, else UTC), so a record
  is never visible before it could have been known;
- `event_time`: the end of that day (a period end, like the fixture's);
- `ex_date`: the session date; an action takes effect at 00:00 UTC on it;
- `effective_at`: the start of that day.

**Ingestion time.** Quanta stamps each accepted record with `ingested_at`, the instant
its page was read: the time Quanta received it.

**Types.** Every action type of `corporate_actions.TYPES` except `symbol_change`, whose
ticker intervals come from the bars' symbols. A record lacking the terms its type needs
(a split's ratio, a rights issue's price) is a dead letter: an action that cannot be
applied is not stored.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from datetime import date, datetime, time

from quanta.domain.data import corporate_actions, ingest, timeline

KINDS = ("bars", "actions", "statements")
ACTION_ALIASES = {
    "security_id": ("security_id",),
    "symbol": ("symbol", "ticker"),
    "type": ("type", "action", "action_type", "event"),
    "ex_date": ("ex_date", "exdate", "effective_date", "date"),
    "published_at": ("published_at", "published", "announced", "announced_at", "announcement_date"),
    "ratio": ("ratio", "factor"),
    "amount": ("amount", "dividend"),
    "price": ("price", "subscription_price", "issue_price"),
    "cash": ("cash", "cash_per_share"),
    "proceeds": ("proceeds",),
    "other_security_id": ("other_security_id", "other", "acquirer", "spun_off"),
    "reason": ("reason",),
    "id": ("id", "action_id"),
}
ACTION_REQUIRED = ("type", "ex_date", "published_at")
STATEMENT_ALIASES = {
    "security_id": ("security_id",),
    "symbol": ("symbol", "ticker"),
    "field": ("field", "metric", "item", "line_item"),
    "period": ("period", "fiscal_period"),
    "value": ("value",),
    "event_time": ("event_time", "period_end", "period_end_date"),
    "published_at": ("published_at", "published", "filed_at", "filing_date", "release_date"),
    "effective_at": ("effective_at", "effective"),
    "id": ("id", "observation_id"),
}
STATEMENT_REQUIRED = ("field", "period", "value", "event_time", "published_at")
ALIASES = {"actions": ACTION_ALIASES, "statements": STATEMENT_ALIASES}
REQUIRED = {"actions": ACTION_REQUIRED, "statements": STATEMENT_REQUIRED}
INGESTIBLE = tuple(t for t in corporate_actions.TYPES if t != "symbol_change")
NUMBERS = ("ratio", "amount", "price", "cash", "proceeds")
TERMS = (*NUMBERS, "other_security_id", "reason")
# The terms without which an action cannot be applied, by type.
NEEDS = {
    "split": ("ratio",),
    "reverse_split": ("ratio",),
    "stock_dividend": ("ratio",),
    "cash_dividend": ("amount",),
    "rights_issue": ("ratio", "price"),
    "spin_off": ("ratio", "other_security_id"),
}
NAME = re.compile(r"[A-Za-z0-9_.:\-]{1,40}")
REASONS = {
    **ingest.REASONS,
    "unknown_type": "The action type is not one Quanta knows.",
    "unsupported_type": "Symbol changes are not ingested from an actions file: an ingested "
    "store's tickers come from its bars.",
    "bad_terms": "The action's terms cannot be applied: a ratio, price, cash or amount is "
    "negative or zero where it must be positive.",
    "bad_name": "A field, period or id is empty, longer than 40 characters, or has characters "
    "other than letters, digits, '.', '-', '_' and ':'.",
    "unknown_security": "The symbol or security id is not a security of this dataset.",
}


def fields(kind: str) -> tuple[str, ...]:
    return tuple(ingest.FIELDS) if kind == "bars" else tuple(ALIASES[kind])


def resolve_columns(
    kind: str, available: Iterable[str], mapping: dict[str, str], rules: ingest.Rules
) -> dict[str, str]:
    """Canonical field -> source column for an actions or statements file. Raises
    ingest.SchemaError naming what is missing."""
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
    if not any(f in resolved for f in ingest.IDENTITY) and not rules.symbol:
        missing.append("symbol (or set the symbol setting for a single-symbol file)")
    if missing:
        raise ingest.SchemaError(
            f"The {kind} file has no column for {', '.join(missing)}. "
            f"Its columns are: {', '.join(columns) or 'none'}."
        )
    return resolved


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _instant(value, rules: ingest.Rules, field: str, bare: str) -> str:
    """A UTC instant from a date or time; a bare date is the start or end of that day."""
    if _blank(value):
        raise ingest.Reject("missing_field", f"{field} is empty.")
    day, utc, _ = ingest.session(value, rules)
    if utc is not None:
        return timeline.iso(datetime.fromisoformat(utc))
    moment = time.max if bare == "end" else time.min
    zone = rules.zone() or timeline.UTC
    return timeline.iso(datetime.combine(date.fromisoformat(day), moment, tzinfo=zone))


def _name(value, field: str) -> str:
    if _blank(value):
        raise ingest.Reject("missing_field", f"{field} is empty.")
    text = str(value).strip()
    if not NAME.fullmatch(text):
        raise ingest.Reject("bad_name", f"{field} {text[:50]!r} is not a usable name.")
    return text


def _optional(record: dict, columns: dict[str, str], field: str):
    if field not in columns:
        return None
    value = record.get(columns[field])
    return None if _blank(value) else value


def _security(record: dict, columns: dict[str, str], rules: ingest.Rules) -> str:
    security_id, _ = ingest._identity(record, columns, rules)
    return security_id


def _action(record: dict, columns: dict[str, str], rules: ingest.Rules) -> dict:
    security = _security(record, columns, rules)
    raw = record.get(columns["type"])
    if _blank(raw):
        raise ingest.Reject("missing_field", "type is empty.")
    kind = str(raw).strip().lower().replace("-", "_").replace(" ", "_")
    if kind == "symbol_change":
        raise ingest.Reject("unsupported_type", REASONS["unsupported_type"])
    if kind not in INGESTIBLE:
        raise ingest.Reject("unknown_type", f"{str(raw)[:40]!r} is not an action type.")
    ex_date, _, _ = ingest.session(record.get(columns["ex_date"]), rules)
    published = _instant(record.get(columns["published_at"]), rules, "published_at", "end")
    terms = {f: None for f in TERMS}
    for field in NUMBERS:
        value = _optional(record, columns, field)
        terms[field] = None if value is None else ingest.number(value, field)
    for field in ("other_security_id", "reason"):
        value = _optional(record, columns, field)
        terms[field] = None if value is None else str(value).strip()[:80]
    for field in NEEDS.get(kind, ()):
        if terms[field] is None:
            raise ingest.Reject("missing_field", f"A {kind} needs {field}.")
    for field in ("ratio", "price", "amount"):
        if field in NEEDS.get(kind, ()) and terms[field] <= 0:
            raise ingest.Reject("bad_terms", f"A {kind} needs a positive {field}.")
    if kind in corporate_actions.DEALS:
        cash, ratio = terms["cash"] or 0.0, terms["ratio"] or 0.0
        if cash < 0 or ratio < 0 or cash + ratio <= 0:
            raise ingest.Reject("bad_terms", f"A {kind} needs cash or a share ratio above 0.")
        if ratio > 0 and not terms["other_security_id"]:
            raise ingest.Reject("missing_field", f"A {kind} for shares needs other_security_id.")
    if kind == "delisting" and terms["proceeds"] is not None and terms["proceeds"] < 0:
        raise ingest.Reject("bad_terms", "Delisting proceeds cannot be negative.")
    given = _optional(record, columns, "id")
    return {
        "security": security,
        "type": kind,
        "ex_date": ex_date,
        "published_at": published,
        **terms,
        "id": None if given is None else _name(given, "id"),
    }


def _statement(record: dict, columns: dict[str, str], rules: ingest.Rules) -> dict:
    security = _security(record, columns, rules)
    field = _name(record.get(columns["field"]), "field")
    period = _name(record.get(columns["period"]), "period")
    value = ingest.number(record.get(columns["value"]), "value")
    event = _instant(record.get(columns["event_time"]), rules, "event_time", "end")
    published = _instant(record.get(columns["published_at"]), rules, "published_at", "end")
    effective = _optional(record, columns, "effective_at")
    given = _optional(record, columns, "id")
    return {
        "security": security,
        "field": field,
        "period": period,
        "value": value,
        "event_time": event,
        "published_at": published,
        "effective_at": None
        if effective is None
        else _instant(effective, rules, "effective_at", "start"),
        "id": None if given is None else _name(given, "id"),
    }


def normalize(
    kind: str,
    records: Iterable[tuple[int, dict]],
    columns: dict[str, str],
    rules: ingest.Rules,
    received: str,
) -> tuple[list[dict], list[dict], dict]:
    """One page: (accepted records, dead letters, counts). `received` is stamped on every
    accepted record as its `ingested_at`."""
    read = _action if kind == "actions" else _statement
    accepted, dead = [], []
    for row, record in records:
        try:
            found = read(record, columns, rules)
        except ingest.Reject as error:
            dead.append(ingest._letter(row, record, error.reason, str(error)))
            continue
        accepted.append({**found, "row": row, "ingested_at": received})
    return accepted, dead, {"converted": 0}


def key(kind: str, record: dict) -> tuple:
    """What two records of one fact share: an action's (security, type, ex-date); a
    statement revision's (security, field, period, publication)."""
    if kind == "actions":
        return (record["security"], record["type"], record["ex_date"])
    return (record["security"], record["field"], record["period"], record["published_at"])


def content(kind: str, record: dict) -> tuple:
    """What must agree for two records of one key to be the same record."""
    if kind == "actions":
        return (*key(kind, record), *(record[f] for f in TERMS))
    return (*key(kind, record), record["value"], record["event_time"], record["effective_at"])


def assemble(kind: str, accepted: Iterable[dict]) -> tuple[list[dict], list[dict], dict]:
    """Every accepted record, across pages, in row order: (records, dead letters, counts).

    An exact repeat of a record is dropped and counted; a record that shares its key
    with an earlier one but differs is a dead letter naming the row kept."""
    kept: dict[tuple, dict] = {}
    dead = []
    counts = {"duplicates_dropped": 0, "conflicts": 0, "out_of_order": 0}
    for record in sorted(accepted, key=lambda r: r["row"]):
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
                    {k: v for k, v in record.items() if k not in ("row",)},
                    "duplicate_conflict",
                    f"Row {found['row']} has the same key {list(key(kind, record))} with "
                    "different values; the first was kept.",
                )
            )
    return list(kept.values()), dead, counts


def record_id(kind: str, security_id: str, record: dict) -> str:
    """The stored id: the one given, else derived from the record's key (an action) or
    its content (a statement revision), so a repeat upload finds the same id."""
    if record.get("id"):
        return record["id"]
    if kind == "actions":
        basis = [security_id, record["type"], record["ex_date"]]
        prefix = "ing-ca-"
    else:
        basis = [security_id, record["field"], record["period"], record["published_at"]]
        basis.append(record["value"])
        prefix = "ing-obs-"
    return prefix + hashlib.sha256(json.dumps(basis).encode()).hexdigest()[:24]


def row(kind: str, security_id: str, record: dict, other: str | None = None) -> dict:
    """The stored row of an accepted record (without dataset_id and version)."""
    if kind == "actions":
        return {
            "id": record_id(kind, security_id, record),
            "security_id": security_id,
            "type": record["type"],
            "ex_date": record["ex_date"],
            "published_at": record["published_at"],
            "ingested_at": record["ingested_at"],
            "ratio": record["ratio"],
            "amount": record["amount"],
            "new_ticker": None,
            "proceeds": record["proceeds"],
            "reason": record["reason"],
            "price": record["price"],
            "cash": record["cash"],
            "other_security_id": other,
        }
    return {
        "id": record_id(kind, security_id, record),
        "security_id": security_id,
        "field": record["field"],
        "period": record["period"],
        "value": record["value"],
        "event_time": record["event_time"],
        "published_at": record["published_at"],
        "ingested_at": record["ingested_at"],
        "effective_at": record["effective_at"],
    }


def same_row(kind: str, stored: dict, new: dict) -> bool:
    """Whether a stored row already holds this record (ingestion times aside)."""
    ignore = {"ingested_at", "id"}
    return {k: v for k, v in stored.items() if k not in ignore} == {
        k: v for k, v in new.items() if k not in ignore
    }
