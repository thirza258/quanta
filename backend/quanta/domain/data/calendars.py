"""Exchange calendars for the quality rules: trading days and session hours.

A calendar is a configuration, not a lookup of a real exchange. It says which weekdays
are the weekend, which dates are holidays, which IANA time zone the session hours are
in, and when the session opens and closes. Quanta ships one calendar, `synthetic`: the
calendar of the synthetic fixtures (`fixtures.calendar`), every weekday with no
holidays, and a session that closes at 21:00 UTC, the close the store has always used
(`timeline.BAR_CLOSE`). The open, 14:30 UTC, is a synthetic convention, not an
exchange's hours. Any other calendar is supplied by the owner: weekend days, a holiday
list and hours. Quanta does not ship real exchange holiday lists.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator, model_validator

from quanta.domain.data import ingest

MAX_HOLIDAYS = 2000
DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _clock(text: str) -> time:
    hours, minutes = text.split(":")
    return time(int(hours), int(minutes))


class Calendar(BaseModel):
    """Trading days and session hours. `weekend` holds `date.weekday()` numbers
    (Monday 0 to Sunday 6); `open` and `close` are `HH:MM` in `timezone`."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field("synthetic", min_length=1, max_length=60)
    weekend: list[int] = Field(default_factory=lambda: [5, 6], max_length=7)
    holidays: list[str] = Field(default_factory=list, max_length=MAX_HOLIDAYS)
    timezone: str = Field("UTC", min_length=1, max_length=64)
    open: str = Field("14:30", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    close: str = Field("21:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    _holiday_set: frozenset[str] = PrivateAttr(default=frozenset())

    @field_validator("weekend")
    @classmethod
    def _weekend(cls, days: list[int]) -> list[int]:
        if any(not 0 <= d <= 6 for d in days):
            raise ValueError("weekend days are numbers from 0 (Monday) to 6 (Sunday).")
        return sorted(set(days))

    @field_validator("holidays")
    @classmethod
    def _holidays(cls, days: list[str]) -> list[str]:
        for day in days:
            try:
                parsed = date.fromisoformat(day)
            except TypeError, ValueError:
                parsed = None
            if parsed is None or len(day) != 10:
                raise ValueError(f"holiday {day!r} is not a date (YYYY-MM-DD).")
        return sorted(set(days))

    @field_validator("timezone")
    @classmethod
    def _zone(cls, name: str) -> str:
        return ingest.check_timezone(name) or "UTC"

    @model_validator(mode="after")
    def _hours(self):
        if self.open >= self.close:
            raise ValueError("the session must open before it closes, on the same day.")
        if len(self.weekend) > 6:
            raise ValueError("a calendar needs at least one trading weekday.")
        self._holiday_set = frozenset(self.holidays)
        return self

    # ---------------------------------------------------------------- days

    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    def closed_because(self, day: date) -> str | None:
        """Why `day` is not a trading day (`Saturday`, `holiday`), or None."""
        if day.weekday() in self.weekend:
            return DAY_NAMES[day.weekday()]
        if day.isoformat() in self._holiday_set:
            return "holiday"
        return None

    def is_trading_day(self, day: date) -> bool:
        return self.closed_because(day) is None

    def trading_days(self, start: date, end: date) -> list[date]:
        """Trading days from `start` to `end`, both included."""
        days, day = [], start
        while day <= end:
            if self.is_trading_day(day):
                days.append(day)
            day += timedelta(days=1)
        return days

    # ---------------------------------------------------------------- hours

    def open_time(self) -> time:
        return _clock(self.open)

    def close_time(self) -> time:
        return _clock(self.close)

    def close_instant(self, day: date) -> datetime:
        """The session close of `day` as a UTC instant."""
        local = datetime.combine(day, self.close_time(), tzinfo=self.zone())
        return local.astimezone(timezone.utc)

    def in_session(self, instant: datetime) -> bool:
        """Whether an aware instant falls in [open, close] local time."""
        local = instant.astimezone(self.zone()).time().replace(tzinfo=None)
        return self.open_time() <= local <= self.close_time()

    def hours(self) -> str:
        return f"{self.open}–{self.close} {self.timezone}"


SYNTHETIC = Calendar()
PRESETS = {"synthetic": SYNTHETIC}
