"""What a dataset sink writes: a stream's bar events rolled up to daily bars
(docs/DATA_LAB.md, "Streaming pipelines").

A bar's session is the UTC date of its event time (set by `normalize_time`). Bars of one
symbol and session, in event-time order, become one daily bar: the first open, the
highest high, the lowest low, the last close and the summed volume. Trades and quotes
are counted and left out: a store keeps bars. The rows have the fields an ingested
version's bars have (services/datasets.py, `INGESTED_TYPES`, plus `ticker`).
"""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime


def daily_bars(events: list[dict]) -> tuple[list[dict], dict]:
    """(Daily bars ordered by security and session, counts). `events` are sink views:
    `seq`, `event_ms` and `record`."""
    counts = Counter()
    groups: dict[tuple[str, str], list[dict]] = {}
    for event in sorted(events, key=lambda e: (e.get("event_ms") or 0, e.get("seq") or 0)):
        record = event.get("record") or {}
        if record.get("kind") != "bar":
            counts["not_bars"] += 1
            continue
        if event.get("event_ms") is None:
            counts["no_event_time"] += 1
            continue
        day = datetime.fromtimestamp(event["event_ms"] / 1000, UTC).date().isoformat()
        groups.setdefault((record["symbol"], day), []).append(record)
        counts["bars_read"] += 1
    bars = []
    for (symbol, day), records in sorted(groups.items()):
        bars.append(
            {
                "security_id": symbol,
                "ticker": symbol,
                "time": day,
                "open": float(records[0]["open"]),
                "high": max(float(r["high"]) for r in records),
                "low": min(float(r["low"]) for r in records),
                "close": float(records[-1]["close"]),
                "volume": float(sum(float(r["volume"]) for r in records)),
            }
        )
    counts["daily_bars"] = len(bars)
    counts["securities"] = len({b["security_id"] for b in bars})
    return bars, {
        k: counts[k] for k in ("bars_read", "daily_bars", "securities", "not_bars", "no_event_time")
    }
