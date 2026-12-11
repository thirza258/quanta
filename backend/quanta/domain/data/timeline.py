"""Instants and sessions for the data lab: one convention, used everywhere.

- Every stored time is an ISO-8601 string in UTC with an explicit `+00:00` offset; a
  date-only field (a bar's session, an ex-date, a ticker's validity) is `YYYY-MM-DD`.
- An `as_of` given as a date means the end of that day in UTC, so a query "as of
  2021-06-30" sees everything published that day. A datetime must carry a time zone.
- A daily bar becomes known at its session close, taken as 21:00 UTC. The close is a
  calendar setting (`calendars.Calendar.close` in its time zone); the default calendar
  keeps 21:00 UTC, and point-in-time reads use the default.
- An action, ticker or membership with an effective date takes effect at the start of
  that day (00:00 UTC).
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from quanta.domain.data.calendars import Calendar

UTC = timezone.utc
BAR_CLOSE = time(21, 0)


def parse(text: str) -> datetime:
    """A stored timestamp as an aware datetime."""
    value = datetime.fromisoformat(text)
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{text!r} has no time zone: a naive time is ambiguous.")
    return value


def iso(value: datetime) -> str:
    """The stored form: UTC, explicit offset."""
    return value.astimezone(UTC).isoformat()


def start_of_day(day: date | str) -> datetime:
    day = date.fromisoformat(day) if isinstance(day, str) else day
    return datetime.combine(day, time.min, tzinfo=UTC)


def end_of_day(day: date | str) -> datetime:
    day = date.fromisoformat(day) if isinstance(day, str) else day
    return datetime.combine(day, time.max, tzinfo=UTC)


def bar_published(day: date | str, calendar: Calendar | None = None) -> datetime:
    """When a daily bar becomes known: its session close (21:00 UTC by default)."""
    day = date.fromisoformat(day) if isinstance(day, str) else day
    if calendar is not None:
        return calendar.close_instant(day)
    return datetime.combine(day, BAR_CLOSE, tzinfo=UTC)


def instant(value: str | None, now: datetime | None = None) -> datetime:
    """An `as_of` argument as an aware UTC instant: a date is the end of that day, a
    datetime must carry a time zone, and nothing means now. Raises ValueError."""
    if value is None or value == "":
        return (now or datetime.now(UTC)).astimezone(UTC)
    text = value.strip()
    if len(text) == 10:
        return end_of_day(date.fromisoformat(text))
    return parse(text).astimezone(UTC)


def last_session(at: datetime, calendar: Calendar | None = None) -> str:
    """The latest session whose bar is known at `at` (on or before it)."""
    if calendar is not None:
        local = at.astimezone(calendar.zone())
        close = calendar.close_time()
    else:
        local, close = at.astimezone(UTC), BAR_CLOSE
    day = local.date() if local.time() >= close else local.date() - timedelta(1)
    return day.isoformat()
