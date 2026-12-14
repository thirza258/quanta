"""Execution and impact analytics from a simulation's own tape and snapshots
(docs/MARKET_SIMULATOR.md, "Analytics").

Everything here is measured on the simulated book, never on market data, and every
report says so. Signs: a cost is positive when it hurt the agent. For a buy,
s = +1; for a sell, s = -1.

- slippage = s (average price - arrival mid) / arrival mid
- spread cost = sum q s (price - mid before the fill's event) / (filled * arrival mid)
- permanent impact = s (mid `REVERSION_MS` after the last fill - arrival mid) / arrival mid
- temporary impact = slippage - permanent impact (the part that reverted)
- immediate impact = sum q s (mid after - mid before) / (q * arrival mid), aggressive fills
- fill rate = filled / parent quantity; participation = filled / market volume
  between the agent's arrival and its last fill
- fee cost = fees paid on the fills / (filled * arrival mid); total cost = slippage
  + fee cost.
- book walk cost: the parent quantity swept at once through the arrival snapshot's
  displayed levels (`liquidity`); saved vs sweep = book walk cost - slippage. A result stored before fees (market model 1) has no fee columns: its
  fees are zero.

Order-flow imbalance, mark-outs and the spread decomposition are in `microstructure`;
`report` adds them when it is given the stored book log, and measures them from the
snapshots otherwise. `ANALYTICS_VERSION` names the report's shape. It is not stored
with results: every report is computed when it is asked for.
"""

from __future__ import annotations

import bisect
import math

from quanta.domain.marketsim import liquidity, microstructure, models

LABEL = (
    "Simulated market: synthetic agents trading on a simulated order book. Not market "
    "data, not a forecast and not actual performance."
)
REVERSION_MS = 60_000
# 2: order-flow imbalance, mark-outs and adverse selection (microstructure).
# 3: the liquidity-dependent cost (`liquidity`): a parent order's book walk at arrival
#    and the session's walk-cost curve by size.
ANALYTICS_VERSION = 3
SQRT_Y = 1.0
PARTICIPATIONS = [0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.2]
PARENT_KINDS = ("twap", "vwap", "pov", "implementation_shortfall")


def _bps(value: float, base: float) -> float:
    return value / base * 1e4 if base else 0.0


def _rows(result: dict, part: str) -> list[dict]:
    block = result[part]
    columns = block["columns"]
    return [dict(zip(columns, row, strict=True)) for row in block["rows"]]


def _session_volatility(snapshots: list[dict]) -> float:
    """sigma over the continuous session: the standard deviation of log changes in the
    snapshot mid, scaled by the square root of their number."""
    mids = [s["mid"] for s in snapshots if s["phase"] == "continuous" and s["mid"]]
    changes = [math.log(b / a) for a, b in zip(mids, mids[1:], strict=False)]
    if len(changes) < 2:
        return 0.0
    mean = sum(changes) / len(changes)
    variance = sum((c - mean) ** 2 for c in changes) / (len(changes) - 1)
    return math.sqrt(variance) * math.sqrt(len(changes))


def _mid_at(snapshots: list[dict], times: list[int], at: int):
    """The first snapshot mid at or after `at`, else the last one."""
    k = bisect.bisect_left(times, at)
    for s in snapshots[k:] + snapshots[:k][::-1]:
        if s["mid"]:
            return s["mid"]
    return None


def execution(result: dict, config: dict, tape: list[dict], snapshots: list[dict]) -> list[dict]:
    times = [s["time_ms"] for s in snapshots]
    continuous_end = (config["session"]["pre_open_s"] + config["session"]["continuous_s"]) * 1000
    out = []
    for index, spec in enumerate(config["agents"]):
        if spec["kind"] not in PARENT_KINDS:
            continue
        sign = 1 if spec["side"] == "buy" else -1
        mine = [t for t in tape if (t["buyer"] if sign > 0 else t["seller"]) == index]
        arrival = result["arrivals"].get(str(index))
        filled = sum(t["quantity"] for t in mine)
        walked = (
            liquidity.at_arrival(
                snapshots, times, arrival["time_ms"], spec["side"], spec["quantity"]
            )
            if arrival
            else None
        )
        row = {
            "agent": index,
            "name": spec["name"],
            "kind": spec["kind"],
            "side": spec["side"],
            "quantity": spec["quantity"],
            "filled": filled,
            "fill_rate": filled / spec["quantity"],
            "arrival_time_ms": arrival["time_ms"] if arrival else None,
            "arrival_mid": arrival["mid"] if arrival else None,
            "arrival_book": walked,
            "book_walk_cost_bps": walked["cost_bps"] if walked and walked["covered"] else None,
        }
        if not mine or not arrival:
            out.append(row | {"note": "No fills: nothing to measure."})
            continue
        base = arrival["mid"]
        fees = sum(t.get("buyer_fee" if sign > 0 else "seller_fee", 0) for t in mine)
        average = sum(t["price"] * t["quantity"] for t in mine) / filled
        last = max(t["time_ms"] for t in mine)
        window = sum(t["quantity"] for t in tape if arrival["time_ms"] <= t["time_ms"] <= last)
        spread = sum(
            t["quantity"] * sign * (t["price"] - t["mid_before"]) for t in mine if t["mid_before"]
        )
        aggressive = [
            t
            for t in mine
            if t["aggressor"] == (1 if sign > 0 else 2) and t["mid_before"] and t["mid_after"]
        ]
        moved = sum(t["quantity"] * sign * (t["mid_after"] - t["mid_before"]) for t in aggressive)
        moved_quantity = sum(t["quantity"] for t in aggressive)
        post = _mid_at(snapshots, times, min(last + REVERSION_MS, continuous_end)) or average
        slippage = _bps(sign * (average - base), base)
        permanent = _bps(sign * (post - base), base)
        fee_bps = _bps(fees / filled, base)
        row |= {
            "average_price": average,
            "slippage_bps": slippage,
            "fees": fees,
            "fee_bps": fee_bps,
            "total_cost_bps": slippage + fee_bps,
            "spread_cost_bps": _bps(spread / filled, base),
            "participation": filled / window if window else None,
            "permanent_impact_bps": permanent,
            "temporary_impact_bps": slippage - permanent,
            "immediate_impact_bps": _bps(moved / moved_quantity, base) if moved_quantity else None,
            "post_trade_mid": post,
            "last_fill_ms": last,
            "fills": len(mine),
            # What slicing saved against sweeping the arrival book at once (positive saved).
            "saved_vs_sweep_bps": row["book_walk_cost_bps"] - slippage
            if row["book_walk_cost_bps"] is not None
            else None,
        }
        out.append(row)
    return out


def market(result: dict, tape: list[dict], snapshots: list[dict]) -> dict:
    continuous = [t for t in tape if t["venue"] == "continuous"]
    spreads = [
        (s["asks"][0][0] - s["bids"][0][0], s["mid"])
        for s in snapshots
        if s["phase"] == "continuous" and s["bids"] and s["asks"]
    ]
    volume = sum(t["quantity"] for t in tape)
    prices = [t["price"] for t in tape]
    by_venue: dict[str, int] = {}
    for t in tape:
        by_venue[t["venue"]] = by_venue.get(t["venue"], 0) + t["quantity"]
    return {
        "trades": len(tape),
        "volume": volume,
        "fees": sum(t.get("buyer_fee", 0) + t.get("seller_fee", 0) for t in tape),
        "volume_by_venue": dict(sorted(by_venue.items())),
        "vwap": sum(t["price"] * t["quantity"] for t in tape) / volume if volume else None,
        "high": max(prices) if prices else None,
        "low": min(prices) if prices else None,
        "continuous_trades": len(continuous),
        "average_quoted_spread": sum(s for s, _ in spreads) / len(spreads) if spreads else None,
        "average_quoted_spread_bps": (
            sum(_bps(s, m) for s, m in spreads) / len(spreads) if spreads else None
        ),
        "session_volatility": _session_volatility(snapshots),
        "auctions": result["auctions"],
        "interruptions": [p for p in result["phases"] if p["cause"] not in ("session", "opening")],
        "liquidity_cost": liquidity.curve(snapshots),
    }


def participants(result: dict, tape: list[dict]) -> list[dict]:
    out = []
    for account, orders in zip(result["accounts"], result["orders"], strict=True):
        index, position, peak = account["agent"], 0, 0
        for t in tape:
            if t["buyer"] == index:
                position += t["quantity"]
            if t["seller"] == index:
                position -= t["quantity"]
            peak = max(peak, abs(position))
        out.append(
            {"fees": 0, "pnl_before_fees": account["pnl"]}  # market model 1: no fees
            | account
            | {
                "max_abs_inventory": peak,
                "orders": orders["orders"],
                "submitted": orders["submitted"],
                "fill_rate": orders["filled"] / orders["submitted"]
                if orders["submitted"]
                else None,
                "outcomes": orders["outcomes"],
            }
        )
    return out


def market_summary(result: dict) -> dict:
    """The market figures alone, for a simulation's headline."""
    return market(result, _rows(result, "tape"), _rows(result, "snapshots"))


def report(
    result: dict, config: dict, log: bytes | None = None, log_note: str | None = None
) -> dict:
    """The analytics report of a stored simulation result. `log` is its book's event
    log, unpacked; without it (market model 1, or a log that cannot be read, said in
    `log_note`) the microstructure is sampled from the snapshots."""
    tape, snapshots = _rows(result, "tape"), _rows(result, "snapshots")
    summary = market(result, tape, snapshots)
    sigma, volume = summary["session_volatility"], summary["volume"]
    executions = execution(result, config, tape, snapshots)
    micro = microstructure.analyse(result, config, log, log_note)
    blocks = micro["participants"]
    for row in executions:
        if row.get("filled") and volume and sigma:
            row["square_root_reference_bps"] = models.square_root_cost_bps(
                row["filled"], volume, sigma, SQRT_Y
            )
        row["adverse_selection"] = blocks.get(row["agent"])
    people = participants(result, tape)
    for row in people:
        row["adverse_selection"] = blocks.get(row["agent"])
    return {
        "simulated": True,
        "label": LABEL,
        "analytics_version": ANALYTICS_VERSION,
        "market_model_version": result["market_model_version"],
        "market": summary,
        "participants": people,
        "execution": executions,
        "microstructure": micro["market"],
        "square_root_reference": {
            "formula": "cost_bps = Y * sigma * sqrt(Q / V) * 1e4",
            "assumptions": {
                "Y": SQRT_Y,
                "sigma": sigma,
                "sigma_source": "standard deviation of log changes in the continuous-session "
                "snapshot mid, times the square root of their number",
                "V": volume,
                "V_source": "the simulated session's total traded volume",
                "note": "A reference curve with assumed parameters, not fitted to this "
                "simulation and not a forecast.",
            },
            "curve": models.square_root_curve(sigma, PARTICIPATIONS, SQRT_Y) if sigma else [],
        },
        "definitions": {
            "slippage_bps": "s * (average price - arrival mid) / arrival mid; cost is positive",
            "spread_cost_bps": "sum q * s * (price - mid before the fill) / (filled * arrival mid)",
            "permanent_impact_bps": f"s * (mid {REVERSION_MS // 1000} s after the last fill "
            "- arrival mid) / arrival mid",
            "temporary_impact_bps": "slippage - permanent impact",
            "fee_bps": "fees paid on the fills / (filled * arrival mid)",
            "total_cost_bps": "slippage + fee cost",
            "immediate_impact_bps": "q-weighted s * (mid after - mid before) of aggressive fills",
            "participation": "filled / market volume from arrival to the last fill",
            "book_walk_cost_bps": "s * (average price walking the whole parent quantity "
            "through the arrival snapshot's opposite levels - its mid) / mid; none when the "
            "displayed depth is smaller than the quantity",
            "saved_vs_sweep_bps": "book walk cost - slippage: what slicing saved against "
            "an immediate sweep of the arrival book (negative: it cost more)",
            "liquidity_cost": "mean walk cost by size over continuous snapshots, sizes as "
            "fractions of the mean displayed depth; coverage is the share of snapshots "
            "whose displayed depth fills the size. Displayed depth is the recorded top "
            "levels only, without hidden quantity",
            "fill_rate": "filled / parent quantity (execution); filled / submitted (participants)",
            "ofi": "sum over a bar's book events of e_n = I{Pb_n >= Pb_n-1} qb_n - I{Pb_n <= "
            "Pb_n-1} qb_n-1 - I{Pa_n <= Pa_n-1} qa_n + I{Pa_n >= Pa_n-1} qa_n-1 (Cont, "
            "Kukanov and Stoikov 2014); positive is buying pressure",
            "ofi_regression": "least squares of the bar's mid change, in ticks, on its OFI, "
            "with an intercept; continuous bars only",
            "normalized_ofi": "OFI / mean L1 depth (qb + qa) / 2 over the bar",
            "markout": "s * q * (mid at the horizon - price), s = +1 bought, -1 sold; "
            "positive is a gain",
            "effective_spread_bps": "d * (price - mid before) / mid before, d = +1 when the "
            "buyer was the aggressor",
            "realized_spread_bps": "d * (price - mid at the horizon) / mid before",
            "price_impact_bps": "d * (mid at the horizon - mid before) / mid before; "
            "effective = realized + impact",
            "adverse_selection_share": "price impact / effective spread, quantity-weighted",
            "imbalance": "(qb - qa) / (qb + qa) at the best quotes",
        },
    }
