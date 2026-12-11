"""Where a stream's events come from: a seeded simulation, a stored dataset version
replayed in event-time order, or events written inline (docs/DATA_LAB.md).

Each source returns its events sorted by the virtual time they arrive at, with their
sequence numbers in that order. Nothing here sleeps or reads the clock.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from quanta.domain.data.streaming import events as ev
from quanta.domain.data.streaming.spec import InlineSource, ReplaySource, SimulatedSource

UTC = timezone.utc
# What a simulated source generates at most, fault copies included; a run reads fewer.
MAX_GENERATED = 50_000
SESSION_CLOSE = time(21, 0)  # a daily bar is known at its session close (DATA_LAB.md)
NAIVE_ZONE = ZoneInfo("America/New_York")
SIMULATED_LABEL = "Simulated stream: synthetic events generated in code, not market data."
INLINE_LABEL = "Inline events written into the pipeline by hand: not market data."


@dataclass
class ReplayInput:
    """A stored version's bars, read by the service, and what the version is."""

    rows: list[dict]
    dataset: dict  # dataset_id, number, version_id, sha256, synthetic, label


def _ordered(raw: list[tuple[int, int, dict]]) -> list[ev.Event]:
    """(arrival, generation order, record) -> events in arrival order, numbered."""
    raw.sort(key=lambda item: (item[0], item[1]))
    return [ev.Event(seq, arrival, record) for seq, (arrival, _, record) in enumerate(raw)]


# ---------------------------------------------------------------- inline


def inline(node: InlineSource) -> list[ev.Event]:
    return _ordered([(e.arrival_ms, i, dict(e.record)) for i, e in enumerate(node.events)])


# ---------------------------------------------------------------- replay


def replay(node: ReplaySource, data: ReplayInput) -> tuple[list[ev.Event], dict]:
    """Bars as events at their session close, ordered by (event time, security).

    `speed` maps event time to virtual time: an event arrives `(t - t0) / speed` ms
    after the first. Without a speed every event arrives at once."""
    wanted = set(node.securities) if node.securities else None
    dataset = data.dataset
    items = []
    for row in data.rows:
        if wanted is not None and row["security_id"] not in wanted:
            continue
        day = date.fromisoformat(str(row["time"])[:10])
        at = datetime.combine(day, SESSION_CLOSE, tzinfo=UTC)
        record = {
            "id": f"{dataset['dataset_id']}:v{dataset['number']}:{row['security_id']}:{day}",
            "kind": "bar",
            "symbol": row["security_id"],
            "time": at.isoformat(),
            **{f: row[f] for f in ("open", "high", "low", "close")},
            "volume": float(row["volume"]),
        }
        items.append((ev.epoch_ms(at), row["security_id"], record))
    items.sort(key=lambda item: (item[0], item[1]))
    first = items[0][0] if items else 0
    raw = []
    for i, (event_ms, _, record) in enumerate(items):
        arrival = 0 if node.speed is None else math.floor((event_ms - first) / node.speed)
        raw.append((arrival, i, record))
    return _ordered(raw), {
        "type": "replay",
        "dataset": {
            k: dataset.get(k) for k in ("dataset_id", "number", "version_id", "sha256", "name")
        },
        "speed": node.speed,
        "rows": len(items),
    }


# ---------------------------------------------------------------- simulated


def _format_time(ms: int, rng: random.Random, mixed: bool, naive: bool) -> object:
    instant = datetime.fromtimestamp(ms / 1000, UTC)
    if naive:  # a local exchange time with its zone lost
        return (
            instant.astimezone(NAIVE_ZONE).replace(tzinfo=None).isoformat(timespec="milliseconds")
        )
    if not mixed:
        return ev.iso_ms(ms)
    draw = rng.random()
    if draw < 0.08:
        return instant.astimezone(NAIVE_ZONE).isoformat(timespec="milliseconds")  # -05:00
    if draw < 0.14:
        return ms  # epoch milliseconds
    return instant.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _malform(record: dict, rng: random.Random) -> dict:
    """One schema fault: a missing field, text for a number, a negative size, a crossed
    quote or an inverted bar."""
    bad = dict(record)
    kind = record["kind"]
    number = {"trade": "price", "quote": "bid", "bar": "close"}[kind]
    size = {"trade": "size", "quote": "bid_size", "bar": "volume"}[kind]
    choice = rng.randrange(4)
    if choice == 0:
        bad.pop(number)
    elif choice == 1:
        bad[number] = "n/a"
    elif choice == 2:
        bad[size] = -abs(bad[size]) - 1
    elif kind == "quote":
        bad["bid"], bad["ask"] = bad["ask"], bad["bid"]
    elif kind == "bar":
        bad["high"] = round(bad["low"] - 0.01, 2)
    else:
        bad["side"] = "hold"
    return bad


def _paths(node: SimulatedSource, rng: random.Random, start_ms: int) -> list[tuple[int, dict]]:
    """Every symbol's trades, quotes and bars in event time, before delivery."""
    end_ms = start_ms + node.duration_s * 1000
    out: list[tuple[int, dict]] = []
    sigma = node.volatility_bps / 10_000
    half = node.spread_bps / 20_000
    for symbol in node.symbols:
        times = []
        for kind, rate in (("trade", node.trade_rate_per_s), ("quote", node.quote_rate_per_s)):
            t = start_ms
            while rate > 0:
                t += max(1, round(rng.expovariate(rate) * 1000))
                if t >= end_ms or len(times) >= MAX_GENERATED:
                    break
                times.append((t, kind))
        times.sort()
        mid, last_t, counter = node.price, start_ms, 0
        interval = node.bar_interval_s * 1000 if node.bar_interval_s else None
        bar_start, bar, bars = start_ms, None, 0

        def close_bar(at: int) -> None:
            nonlocal bar, bars
            bars += 1
            price = round(mid, 2)
            o, h, low, c, v = bar or (price, price, price, price, 0)
            record = {
                "id": f"sim-{node.seed}-{symbol}-bar-{bars}",
                "kind": "bar",
                "symbol": symbol,
                "open": o,
                "high": h,
                "low": low,
                "close": c,
                "volume": v,
            }
            out.append((at, record))
            bar = None

        for t, kind in times:
            while interval and t >= bar_start + interval:
                close_bar(bar_start + interval)
                bar_start += interval
            mid *= math.exp(sigma * math.sqrt((t - last_t) / 1000) * rng.gauss(0, 1))
            last_t = t
            counter += 1
            event_id = f"sim-{node.seed}-{symbol}-{counter}"
            if kind == "trade":
                side = "buy" if rng.random() < 0.5 else "sell"
                price = round(mid * (1 + half if side == "buy" else 1 - half), 2)
                size = 100 * rng.randint(1, 10)
                bar = (
                    (price, price, price, price, size)
                    if bar is None
                    else (bar[0], max(bar[1], price), min(bar[2], price), price, bar[4] + size)
                )
                record = {"id": event_id, "kind": "trade", "symbol": symbol, "price": price}
                record |= {"size": size, "side": side}
            else:
                bid = round(mid * (1 - half), 2)
                ask = max(round(mid * (1 + half), 2), round(bid + 0.01, 2))
                record = {"id": event_id, "kind": "quote", "symbol": symbol, "bid": bid}
                record |= {
                    "bid_size": 100 * rng.randint(1, 20),
                    "ask": ask,
                    "ask_size": 100 * rng.randint(1, 20),
                }
            out.append((t, record))
        while interval and bar_start + interval <= end_ms:
            close_bar(bar_start + interval)
            bar_start += interval
    out.sort(key=lambda item: item[0])
    return out


def simulated(node: SimulatedSource) -> tuple[list[ev.Event], dict]:
    """Seeded events delivered with latency, jitter and the configured faults."""
    rng = random.Random(f"quanta-stream-v1:{node.seed}")
    start_ms = ev.epoch_ms(ev.parse_aware(node.start))
    faults = node.faults
    raw: list[tuple[int, int, dict]] = []
    counts = {
        "generated": 0,
        "duplicates": 0,
        "conflicts": 0,
        "malformed": 0,
        "naive": 0,
        "late": 0,
    }
    kinds = set(node.kinds)
    for event_ms, record in _paths(node, rng, start_ms):
        if len(raw) >= MAX_GENERATED:
            break
        if record["kind"] not in kinds:
            continue
        counts["generated"] += 1
        naive = rng.random() < faults.naive_time_rate
        record = {**record, "time": _format_time(event_ms, rng, node.mixed_time_formats, naive)}
        record = dict(sorted(record.items()))
        counts["naive"] += naive
        if rng.random() < faults.malformed_rate:
            record = _malform(record, rng)
            counts["malformed"] += 1
        arrival = (event_ms - start_ms) + node.latency_ms + rng.randint(0, node.jitter_ms)
        if rng.random() < faults.late_rate:
            arrival += faults.late_delay_ms
            counts["late"] += 1
        raw.append((arrival, len(raw), record))
        if rng.random() < faults.duplicate_rate:
            again = arrival + rng.randint(1, 2 * node.jitter_ms + 1)
            raw.append((again, len(raw), dict(record)))
            counts["duplicates"] += 1
        if rng.random() < faults.conflict_rate and record["kind"] == "trade":
            changed = dict(record)
            if isinstance(changed.get("price"), float):
                changed["price"] = round(changed["price"] * 1.01, 2)
                raw.append((arrival + rng.randint(1, 2 * node.jitter_ms + 1), len(raw), changed))
                counts["conflicts"] += 1
    return _ordered(raw), {
        "type": "simulated",
        "seed": node.seed,
        "start": ev.iso_ms(start_ms),
        "faults": counts,
    }


def label_of(node, dataset: dict | None) -> tuple[bool, str]:
    """(simulated, label) of what a run reads (PRD §12.3)."""
    if node.type == "simulated":
        return True, SIMULATED_LABEL
    if node.type == "inline":
        return False, INLINE_LABEL
    synthetic = bool((dataset or {}).get("synthetic"))
    label = (dataset or {}).get("label") or "a stored dataset version"
    return synthetic, f"Replay of {label}"
