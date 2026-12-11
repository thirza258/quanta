"""A stream's events as a market simulation's external event stream (PRD §8.2E: streaming
pipelines integrate with the Institutional Market Simulator; docs/MARKET_SIMULATOR.md).

One symbol is replayed. Its first event sets the reference price; each event's time
from the first, divided by `compression`, is its time after the open. Prices go to
integer price units on the tick grid and quantities to whole lots. A trade becomes an
IOC order of the external participant at its price; a quote its resting bid and ask; a
bar one print at its close, in its direction (a buy when it closed at or above its
open), of its volume capped at MAX_PRINT. Events of other symbols, after the close or
past MAX_EXTERNAL_EVENTS are counted and left out.
"""

from __future__ import annotations

from collections import Counter

from quanta.domain.marketsim.config import MAX_EXTERNAL_EVENTS, MAX_QUANTITY, Market

MAX_PRINT = 1_000  # the largest order one event makes, in units


def external_flow(
    events: list[dict],
    *,
    market: Market,
    open_ms: int,
    close_ms: int,
    symbol: str | None,
    compression: int,
) -> tuple[dict | None, dict]:
    """(The `external` input of a simulation configuration, or None when nothing maps;
    what was mapped and left out). `events` are sink views: `event_ms` and `record`."""
    usable = [e for e in events if e.get("event_ms") is not None]
    chosen = symbol or next((e["record"].get("symbol") for e in usable), None)
    counts = Counter()
    mine = []
    for event in usable:
        if event["record"].get("symbol") == chosen:
            mine.append(event)
        else:
            counts["other_symbols"] += 1
    mine.sort(key=lambda e: (e["event_ms"], e["seq"]))
    tick, lot, scale = market.tick_size, market.lot_size, market.price_scale

    def units(price: float) -> int:
        return max(tick, round(price * scale / tick) * tick)

    def lots(quantity: float, cap: int = MAX_QUANTITY) -> int:
        return min(max(lot, round(quantity / lot) * lot), cap // lot * lot)

    out: list[dict] = []
    reference = None
    t0 = mine[0]["event_ms"] if mine else 0
    for event in mine:
        at = open_ms + (event["event_ms"] - t0) // compression
        if at >= close_ms:
            counts["outside_session"] += 1
            continue
        if len(out) >= MAX_EXTERNAL_EVENTS:
            counts["truncated"] += 1
            continue
        record, kind = event["record"], event["record"].get("kind")
        if kind == "trade":
            item = {
                "at_ms": at,
                "kind": "trade",
                "side": record["side"],
                "price": units(record["price"]),
                "quantity": lots(record["size"]),
            }
            mid = item["price"]
        elif kind == "quote":
            bid, ask = units(record["bid"]), units(record["ask"])
            if bid >= ask:
                counts["crossed_on_grid"] += 1
                continue
            item = {
                "at_ms": at,
                "kind": "quote",
                "bid": bid,
                "bid_quantity": lots(record["bid_size"]) if record["bid_size"] > 0 else 0,
                "ask": ask,
                "ask_quantity": lots(record["ask_size"]) if record["ask_size"] > 0 else 0,
            }
            mid = (bid + ask) // 2 // tick * tick
        elif kind == "bar":
            if record["volume"] <= 0:
                counts["empty_bars"] += 1
                continue
            item = {
                "at_ms": at,
                "kind": "trade",
                "side": "buy" if record["close"] >= record["open"] else "sell",
                "price": units(record["close"]),
                "quantity": lots(min(record["volume"], MAX_PRINT), MAX_PRINT),
            }
            mid = item["price"]
        else:
            counts["unknown_kind"] += 1
            continue
        counts[kind] += 1
        if reference is None:
            reference = max(tick, mid)
        out.append(item)
    summary = {
        "symbol": chosen,
        "reference_price": reference,
        "mapped": len(out),
        "compression": compression,
        **{k: counts[k] for k in ("trade", "quote", "bar")},
        **{
            k: counts[k]
            for k in (
                "other_symbols",
                "outside_session",
                "crossed_on_grid",
                "empty_bars",
                "unknown_kind",
                "truncated",
            )
        },
    }
    if not out:
        return None, summary
    return {"name": "External stream", "events": out}, summary
