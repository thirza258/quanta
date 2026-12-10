"""Point-in-time selection: what was knowable at an instant, and nothing published later.

Every observation carries up to four times:

- `event_time`: when the thing happened, for example the quarter a report describes;
- `published_at`: when it became public;
- `ingested_at`: when Quanta received it (optional);
- `effective_at`: when it starts to apply, for example an index change announced
  today that takes effect next month (optional).

A key names one fact, such as one company's earnings for one quarter. Several records
with the same key are revisions of that fact: a restated figure replaces the original
only from its own publication time, never earlier, even when it describes an earlier
event. `as_of` is pure: no storage, no clock, no I/O.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any


class AmbiguousRevision(ValueError):
    """Two different revisions of a key share every time, so neither is the latest."""


def _aware(value: datetime | None, name: str) -> None:
    if value is None:
        return
    if not isinstance(value, datetime):
        raise TypeError(f"{name} must be a datetime, not {type(value).__name__}.")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must carry a time zone: a naive time is ambiguous.")


@dataclass(frozen=True)
class Revision:
    """One time-stamped record of a fact. Times must be timezone-aware datetimes."""

    key: Hashable
    value: Any
    event_time: datetime
    published_at: datetime
    ingested_at: datetime | None = None
    effective_at: datetime | None = None

    def __post_init__(self) -> None:
        _aware(self.event_time, "event_time")
        _aware(self.published_at, "published_at")
        _aware(self.ingested_at, "ingested_at")
        _aware(self.effective_at, "effective_at")


def visible(record: Revision, at: datetime) -> bool:
    """Public at `at`, and in effect at `at` when the record has an effective time."""
    return record.published_at <= at and (record.effective_at is None or record.effective_at <= at)


def _order(record: Revision) -> tuple:
    # Latest publication wins. At the same publication instant the later ingestion wins,
    # and an unknown ingestion time loses to a known one.
    known = record.ingested_at is not None
    return (record.published_at, known, record.ingested_at if known else record.published_at)


def as_of(records: Iterable[Revision], key: Hashable, at: datetime) -> Revision | None:
    """The latest revision of `key` visible at `at`, or None when nothing was.

    Visible means `published_at <= at`, and also `effective_at <= at` when the record has
    an effective time. Among visible revisions the latest publication wins, and ties are
    broken by `ingested_at`. The result does not depend on the order of `records`. Two
    different revisions that tie on every time raise AmbiguousRevision; an exact
    duplicate is the same record.
    """
    _aware(at, "at")
    candidates = [r for r in records if r.key == key and visible(r, at)]
    if not candidates:
        return None
    best = max(candidates, key=_order)
    rank = _order(best)
    if any(r != best for r in candidates if _order(r) == rank):
        raise AmbiguousRevision(
            f"Revisions of {key!r} published at {best.published_at.isoformat()} share every "
            "time but differ: set ingested_at to order them."
        )
    return best
