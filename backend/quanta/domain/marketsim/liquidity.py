"""Liquidity-dependent execution cost, measured on the simulated book's displayed depth
(docs/MARKET_SIMULATOR.md, "Liquidity cost").

The explicit model is the book walk: the cost of executing a quantity at once against
one snapshot's displayed levels on the opposite side, in basis points of that
snapshot's mid. With s = +1 for a buy (it walks the asks) and s = -1 for a sell (the
bids):

    walk cost = s * (average walked price - mid) / mid * 1e4

A quantity larger than the displayed depth cannot be walked: the walk fills what is
shown, and `covered` is false. Snapshots hold the top levels the simulation records,
not the whole book, so displayed depth is a lower bound of the real depth, and hidden
or iceberg quantity is not in it.

- `at_arrival`: for a parent order, the depth and the walk cost of its whole quantity
  in the last snapshot at or before its arrival. Compared with the realized slippage,
  it shows what slicing saved, or cost, against an immediate sweep.
- `curve`: the session's liquidity-cost curve. For quantities set as fractions of the
  mean displayed depth, the mean walk cost over the continuous snapshots that can fill
  them, and `coverage`, the share of those snapshots that can.

Everything is measured on the simulated book, never on market data.
"""

from __future__ import annotations

import bisect

FRACTIONS = [0.05, 0.1, 0.25, 0.5, 1.0]


def walk(levels: list, quantity: float) -> tuple[float, float | None]:
    """(filled, average price) when `quantity` is taken from `levels` (best first)."""
    left, notional, filled = quantity, 0.0, 0.0
    for price, size in levels:
        take = min(left, size)
        if take <= 0:
            break
        notional += take * price
        filled += take
        left -= take
    return filled, (notional / filled if filled else None)


def walk_cost_bps(snapshot: dict, side: str, quantity: float) -> dict:
    """The walk of `quantity` for a `side` order against one snapshot."""
    sign = 1 if side == "buy" else -1
    levels = snapshot["asks"] if sign > 0 else snapshot["bids"]
    mid = snapshot["mid"]
    depth = sum(size for _, size in levels)
    filled, average = walk(levels, quantity)
    cost = sign * (average - mid) / mid * 1e4 if average is not None and mid else None
    return {
        "depth": depth,
        "levels": len(levels),
        "walked": filled,
        "covered": filled >= quantity,
        "cost_bps": cost,
        "size_to_depth": quantity / depth if depth else None,
    }


def _usable(snapshot: dict) -> bool:
    return snapshot["phase"] == "continuous" and bool(
        snapshot["mid"] and snapshot["bids"] and snapshot["asks"]
    )


def at_arrival(snapshots: list[dict], times: list[int], at: int, side: str, quantity: float):
    """The walk of a parent order's whole quantity in the last usable snapshot at or
    before `at` (else the first after it); None when there is none."""
    k = bisect.bisect_right(times, at)
    for snapshot in snapshots[:k][::-1] + snapshots[k:]:
        if _usable(snapshot):
            return {"snapshot_ms": snapshot["time_ms"], **walk_cost_bps(snapshot, side, quantity)}
    return None


def curve(snapshots: list[dict], fractions: list[float] = FRACTIONS) -> dict:
    """The session's walk cost by size, for buys and sells, over continuous snapshots."""
    usable = [s for s in snapshots if _usable(s)]
    if not usable:
        return {"mean_depth": None, "points": []}
    depth = {
        side: sum(sum(size for _, size in s[book]) for s in usable) / len(usable)
        for side, book in (("buy", "asks"), ("sell", "bids"))
    }
    mean_depth = (depth["buy"] + depth["sell"]) / 2
    points = []
    for fraction in fractions:
        quantity = max(1, round(fraction * mean_depth))
        point = {"fraction": fraction, "quantity": quantity}
        for side in ("buy", "sell"):
            walks = [walk_cost_bps(s, side, quantity) for s in usable]
            full = [w["cost_bps"] for w in walks if w["covered"] and w["cost_bps"] is not None]
            point[f"{side}_cost_bps"] = sum(full) / len(full) if full else None
            point[f"{side}_coverage"] = len(full) / len(walks)
        points.append(point)
    return {
        "mean_depth": mean_depth,
        "mean_depth_by_side": depth,
        "snapshots": len(usable),
        "points": points,
    }
