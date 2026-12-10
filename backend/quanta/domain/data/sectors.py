"""Point-in-time sector classifications.

A row says that a security belongs to `sector` of `scheme` from `effective_from`
(inclusive) to `effective_to` (exclusive, or open), as published at `published_at`.
Rows are never rewritten: a reclassification is a new row, and the interval it ends is
closed by a revision of that interval, a row with the same (security, scheme,
effective_from) published later.

`in_force(rows, at)` answers "which sector was each security in at `at`, as known at
`at`". It uses M1's `pit.as_of`:

1. Each (security, scheme, effective_from) is one fact. Its revisions are visible when
   published by `at` and in effect (`effective_from` 00:00 UTC <= `at`). The latest
   visible revision wins, ties broken by `ingested_at`.
2. Of those, the ones whose interval contains the day of `at` are in force.
3. When several are in force, the one with the latest `effective_from` wins: a later
   classification supersedes an open interval that no revision has closed yet.

A reclassification published after the date it applies from is therefore invisible
until its publication, and a query before then sees the old sector.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime

from quanta.domain.data import pit, timeline


def _revision(row: dict) -> pit.Revision:
    effective = timeline.start_of_day(row["effective_from"])
    ingested = row.get("ingested_at")
    return pit.Revision(
        key=(row["security_id"], row["scheme"], row["effective_from"]),
        value=row["id"],
        event_time=effective,
        published_at=timeline.parse(row["published_at"]),
        ingested_at=timeline.parse(ingested) if ingested else None,
        effective_at=effective,
    )


def in_force(rows: Iterable[dict], at: datetime) -> list[dict]:
    """The classification of each (security, scheme) in force and published at `at`,
    sorted by security and scheme. Raises pit.AmbiguousRevision when two different
    revisions of one interval share every time."""
    day = at.astimezone(timeline.UTC).date().isoformat()
    by_id: dict[str, dict] = {}
    groups: dict[tuple, list[pit.Revision]] = defaultdict(list)
    for row in rows:
        revision = _revision(row)
        by_id[row["id"]] = row
        groups[revision.key].append(revision)
    best: dict[tuple, dict] = {}
    for key, revisions in groups.items():
        latest = pit.as_of(revisions, key, at)
        if latest is None:
            continue
        row = by_id[latest.value]
        if row["effective_to"] is not None and day >= row["effective_to"]:
            continue
        group = (row["security_id"], row["scheme"])
        if group not in best or row["effective_from"] > best[group]["effective_from"]:
            best[group] = row
    return [best[group] for group in sorted(best)]


def schemes(rows: Iterable[dict]) -> list[str]:
    return sorted({row["scheme"] for row in rows})
