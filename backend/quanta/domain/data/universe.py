"""Point-in-time identity and membership: tickers, universes and observations.

- **Security ids** never change. A ticker is a label valid over an interval
  (`valid_from` inclusive, `valid_to` exclusive or open), so a ticker change keeps
  one id and one history.
- **Universe membership** is a list of events: a security joins (`member` true) or
  leaves (`member` false) a universe from `effective_at`, as announced at
  `published_at`. The state at an instant is the M1 `as_of` of those events for the
  (universe, security) key: the latest event both public and in effect. An announced
  removal therefore keeps the security a member until its effective date, and a
  delisted security is a member before its delisting and not after.
- **Observations** (fundamentals) are revisions of a fact keyed by (security, field,
  period). A restatement replaces the original only from its own publication.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime

from quanta.domain.data import pit, timeline


def _stamp(value: str | None) -> datetime | None:
    return timeline.parse(value) if value else None


# ---------------------------------------------------------------- tickers


def _known(history: Iterable[dict], at: datetime) -> list[dict]:
    return [h for h in history if timeline.parse(h["published_at"]) <= at]


def tickers(history: Iterable[dict], security_id: str, at: datetime) -> list[dict]:
    """A security's ticker intervals known at `at`, oldest first."""
    rows = [h for h in _known(history, at) if h["security_id"] == security_id]
    return [
        {"ticker": h["ticker"], "valid_from": h["valid_from"], "valid_to": h["valid_to"]}
        for h in sorted(rows, key=lambda h: h["valid_from"])
    ]


def _valid(row: dict, day: str) -> bool:
    return row["valid_from"] <= day and (row["valid_to"] is None or day < row["valid_to"])


def ticker_on(history: Iterable[dict], security_id: str, at: datetime) -> str | None:
    """The ticker a security traded under on the day of `at`, as known at `at`."""
    day = at.astimezone(timeline.UTC).date().isoformat()
    for row in _known(history, at):
        if row["security_id"] == security_id and _valid(row, day):
            return row["ticker"]
    return None


def resolve(history: Iterable[dict], ticker: str, at: datetime) -> list[str]:
    """The security ids a ticker named on the day of `at` (normally one)."""
    day = at.astimezone(timeline.UTC).date().isoformat()
    return sorted(
        {r["security_id"] for r in _known(history, at) if r["ticker"] == ticker and _valid(r, day)}
    )


# ---------------------------------------------------------------- universes


def _membership(event: dict) -> pit.Revision:
    effective = timeline.parse(event["effective_at"])
    return pit.Revision(
        key=(event["universe"], event["security_id"]),
        value=bool(event["member"]),
        event_time=effective,
        published_at=timeline.parse(event["published_at"]),
        ingested_at=_stamp(event.get("ingested_at")),
        effective_at=effective,
    )


def universes(events: Iterable[dict]) -> list[str]:
    return sorted({e["universe"] for e in events})


def default_membership(
    universe: str,
    spans: dict[str, tuple[str, str]],
    sessions: list[str],
    exits: Iterable[dict],
) -> list[dict]:
    """Membership events of a store's default universe, derived from its bars.

    `spans` gives each security's first and last session, `sessions` every session of
    the store (sorted), `exits` its delistings, mergers and acquisitions. A security
    joins at 00:00 UTC on its first session (published then, like its ticker). It
    leaves from 00:00 UTC on an exit's ex-date, published when the exit was; and, when
    its bars stop before the store's last session, from the first session it misses,
    published at that session's close: only then do the data show it."""
    events = []
    end = sessions[-1] if sessions else None
    for sid, (first, last) in sorted(spans.items()):
        joined = timeline.iso(timeline.start_of_day(first))
        events.append(_event(f"default-{sid}-join", universe, sid, True, joined, joined))
        if last < end:
            gone = next(day for day in sessions if day > last)
            events.append(
                _event(
                    f"default-{sid}-stop",
                    universe,
                    sid,
                    False,
                    timeline.iso(timeline.start_of_day(gone)),
                    timeline.iso(timeline.bar_published(gone)),
                )
            )
    for action in exits:
        if action["security_id"] in spans:
            events.append(
                _event(
                    f"default-{action['security_id']}-{action['id']}",
                    universe,
                    action["security_id"],
                    False,
                    timeline.iso(timeline.start_of_day(action["ex_date"])),
                    action["published_at"],
                    action.get("ingested_at"),
                )
            )
    return events


def _event(event_id, universe, sid, member, effective, published, ingested=None) -> dict:
    return {
        "id": event_id,
        "universe": universe,
        "security_id": sid,
        "member": member,
        "effective_at": effective,
        "published_at": published,
        "ingested_at": ingested,
    }


def members(events: Iterable[dict], universe: str, at: datetime) -> list[str]:
    """The security ids in `universe` at `at`, sorted."""
    groups: dict[tuple, list[pit.Revision]] = defaultdict(list)
    for event in events:
        if event["universe"] == universe:
            revision = _membership(event)
            groups[revision.key].append(revision)
    found = []
    for key, revisions in groups.items():
        latest = pit.as_of(revisions, key, at)
        if latest is not None and latest.value:
            found.append(key[1])
    return sorted(found)


# ---------------------------------------------------------------- observations


def _observation(row: dict) -> pit.Revision:
    return pit.Revision(
        key=(row["security_id"], row["field"], row["period"]),
        value=row["id"],
        event_time=timeline.parse(row["event_time"]),
        published_at=timeline.parse(row["published_at"]),
        ingested_at=_stamp(row.get("ingested_at")),
        effective_at=_stamp(row.get("effective_at")),
    )


def observations(rows: Iterable[dict], at: datetime) -> list[dict]:
    """The latest revision of each (security, field, period) visible at `at`.

    Raises pit.AmbiguousRevision when two different revisions of one fact share every
    time; the duplicates quality rule reports those."""
    by_id = {}
    groups: dict[tuple, list[pit.Revision]] = defaultdict(list)
    for row in rows:
        by_id[row["id"]] = row
        revision = _observation(row)
        groups[revision.key].append(revision)
    found = []
    for key in sorted(groups):
        latest = pit.as_of(groups[key], key, at)
        if latest is not None:
            found.append(by_id[latest.value])
    return found
