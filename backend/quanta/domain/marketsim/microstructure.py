"""Order-flow imbalance, mark-outs and adverse selection, measured on a stored simulation
(docs/MARKET_SIMULATOR.md, "Order-flow imbalance and adverse selection").

Analytics only: nothing here touches the book, the tape or the result digest. Every
figure is computed when a report is asked for, from what the stored result keeps.

**The L1 path.** With the book's event log (market model 2), the book is replayed one
event at a time and its best bid and ask, with their displayed sizes, are read after
each event: states[n] is the L1 after the log's first n events. Each FILL report of the
replay is one tape row, in order, which places every fill on its event. Without a log
(market model 1, or a log that cannot be read) the L1 of each snapshot is the path,
which samples it once per snapshot interval instead of at every event.

**Continuous trading only.** The log has no clock; the snapshots do. Snapshot k counts
the book events before it (`book_events`), so the events between snapshots k-1 and k
happened in (t_k-1, t_k]. That interval, a *bar*, is measured only when both snapshots
are in continuous trading and no phase began inside it. Calls (where the resting orders
leave the book for the call), auction prints, residual re-entries, halts and the close
are thereby left out. Consecutive measured bars form a *stretch*; no horizon crosses
from one stretch into another.

**Order-flow imbalance** (Cont, Kukanov and Stoikov 2014). For consecutive L1 states,

    e_n = I{Pb_n >= Pb_n-1} qb_n - I{Pb_n <= Pb_n-1} qb_n-1
        - I{Pa_n <= Pa_n-1} qa_n + I{Pa_n >= Pa_n-1} qa_n-1

with an empty bid below every price and an empty ask above every price. OFI of a bar
is the sum of its e_n; the mid change is in ticks; the regression is ordinary least
squares with an intercept. Depth is the mean of (qb + qa) / 2 over the bar's two-sided
states, and the depth-normalised OFI is OFI / depth.

**Mark-outs and the spread decomposition** (Huang and Stoll 1996 style). For a
continuous fill at price p, with m0 the mid before the fill's event and m_h the mid at
horizon h, the trade's sign d (+1 when the buyer was the aggressor), and the
participant's own direction s (+1 bought, -1 sold):

    mark-out           = s q (m_h - p)          price units, positive is a gain
    effective spread   = d (p - m0) / m0        bps, a half-spread
    realized spread    = d (p - m_h) / m0       bps
    price impact       = d (m_h - m0) / m0      bps;  effective = realized + impact

Event horizons count book events after the fill's own event; time horizons take the
mid of the first snapshot at or after the fill's time plus h, so they are exact to
the snapshot interval.
"""

from __future__ import annotations

import bisect
import math

from quanta.engine.orderbook import Book, ReportKind, decode_log

EVENT_HORIZONS = (1, 5, 30)  # book events after the fill's event
TIME_HORIZONS_MS = (1_000, 5_000, 30_000)
IMBALANCE_EDGES = (-1.0, -0.6, -0.2, 0.2, 0.6, 1.0)
# Cont, Kukanov and Stoikov's stylized book, depth D at every level: dP = OFI / (2D).
STYLIZED_SLOPE = 0.5
BAR_COLUMNS = (
    "start_ms",
    "end_ms",
    "ofi",
    "depth",
    "normalized_ofi",
    "mid_change_ticks",
    "events",
)
EMPTY = (0, 0, 0, 0)
BUY, SELL = 1, 2


def _mid(state) -> float | None:
    bid, _, ask, _ = state
    return (bid + ask) / 2 if bid and ask else None


def event_ofi(previous, current) -> int:
    """e_n between two L1 states (bid, bid size, ask, ask size); 0 is an empty side."""
    bid_before, bid_size_before, ask_before, ask_size_before = previous
    bid, bid_size, ask, ask_size = current
    ask_before, ask = ask_before or math.inf, ask or math.inf
    e = 0
    if bid >= bid_before:
        e += bid_size
    if bid <= bid_before:
        e -= bid_size_before
    if ask <= ask_before:
        e -= ask_size
    if ask >= ask_before:
        e += ask_size_before
    return e


def ols(xs: list[float], ys: list[float]) -> dict:
    """y = intercept + slope x by least squares. None where it is undefined: fewer than
    three points or no spread in x (slope), no spread in y (R²)."""
    n = len(xs)
    out = {"n": n, "slope": None, "intercept": None, "r2": None, "slope_se": None}
    if n < 3:
        return out
    mean_x, mean_y = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    if sxx <= 0:
        return out
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    syy = sum((y - mean_y) ** 2 for y in ys)
    slope = sxy / sxx
    sse = max(syy - slope * sxy, 0.0)
    return out | {
        "slope": slope,
        "intercept": mean_y - slope * mean_x,
        "r2": min(max(1 - sse / syy, 0.0), 1.0) if syy > 0 else None,
        "slope_se": math.sqrt(sse / (n - 2) / sxx),
    }


def replay(log: bytes) -> tuple[list[tuple], list[int]]:
    """The L1 after each of the log's events (states[0] is the empty book), and the
    event of each fill, in tape order."""
    settings, events = decode_log(log)
    book = Book(settings["tick_size"], settings["lot_size"], settings["matching"])
    states, fills = [EMPTY], []
    try:
        for n, event in enumerate(events, 1):
            for report in book.apply(event):
                if report.kind == ReportKind.FILL:
                    fills.append(n)
            top = book.top()
            states.append((top.bid, top.bid_quantity, top.ask, top.ask_quantity))
    finally:
        book.close()
    return states, fills


def ofi_bars(states: list[tuple], brackets: list[tuple], tick: int) -> list[list]:
    """One row of BAR_COLUMNS per bar (start_ms, end_ms, first state, last state)."""
    rows = []
    for start_ms, end_ms, lo, hi in brackets:
        ofi = sum(event_ofi(states[n - 1], states[n]) for n in range(lo + 1, hi + 1))
        after = states[lo + 1 : hi + 1] or [states[lo]]
        sides = [(s[1] + s[3]) / 2 for s in after if s[0] and s[2]]
        depth = sum(sides) / len(sides) if sides else None
        start, end = _mid(states[lo]), _mid(states[hi])
        change = (end - start) / tick if start is not None and end is not None else None
        rows.append([start_ms, end_ms, ofi, depth, ofi / depth if depth else None, change, hi - lo])
    return rows


def imbalance_table(
    states: list[tuple],
    ranges: list[tuple[int, int]],
    tick: int,
    horizons=EVENT_HORIZONS,
    unit: str = "events",
    edges=IMBALANCE_EDGES,
) -> dict:
    """Mid change over the next h steps by L1 imbalance (qb - qa) / (qb + qa), sampled
    at every two-sided state of each range (first, last state) whose step h later is in
    the same range and has a mid. Buckets are [low, high), the last one closed. A hit is
    a move in the imbalance's direction; no move is a miss; zero imbalance has no
    direction and is left out of the hit rate. Samples overlap."""
    out = []
    for h in horizons:
        # Per bucket: count, sum of changes, up, down, unchanged, hits, signed samples.
        tallies = [[0, 0.0, 0, 0, 0, 0, 0] for _ in edges[1:]]
        samples = 0
        for lo, hi in ranges:
            for i in range(lo, hi - h + 1):
                bid, bid_size, ask, ask_size = states[i]
                later = _mid(states[i + h])
                if not (bid and ask) or later is None:
                    continue
                rho = (bid_size - ask_size) / (bid_size + ask_size)
                change = (later - (bid + ask) / 2) / tick
                bucket = min(bisect.bisect_right(edges, rho) - 1, len(edges) - 2)
                tally = tallies[max(bucket, 0)]
                tally[0] += 1
                tally[1] += change
                tally[2 if change > 0 else 3 if change < 0 else 4] += 1
                if rho != 0:
                    tally[6] += 1
                    tally[5] += change * rho > 0
                samples += 1
        out.append(
            {
                "horizon": h,
                "unit": unit,
                "samples": samples,
                "rows": [
                    {
                        "low": low,
                        "high": high,
                        "count": n,
                        "mean_change_ticks": total / n if n else None,
                        "up": up,
                        "down": down,
                        "unchanged": flat,
                        "hit_rate": hits / signed if signed else None,
                    }
                    for (low, high), (n, total, up, down, flat, hits, signed) in zip(
                        zip(edges, edges[1:], strict=False), tallies, strict=True
                    )
                ],
            }
        )
    return {"edges": list(edges), "unit": unit, "horizons": out}


def _rows(result: dict, part: str) -> list[dict]:
    block = result[part]
    return [dict(zip(block["columns"], row, strict=True)) for row in block["rows"]]


def _snapshot_l1(snapshot: dict) -> tuple:
    bid = snapshot["bids"][0] if snapshot["bids"] else (0, 0)
    ask = snapshot["asks"][0] if snapshot["asks"] else (0, 0)
    return (bid[0], bid[1], ask[0], ask[1])


def _clean(snapshots: list[dict], phases: list[dict]) -> list[int]:
    """The bars k (between snapshots k-1 and k) wholly in continuous trading."""
    entries = sorted(p["time_ms"] for p in phases)
    clean = []
    for k in range(1, len(snapshots)):
        a, b = snapshots[k - 1], snapshots[k]
        if a["phase"] != "continuous" or b["phase"] != "continuous":
            continue
        i = bisect.bisect_right(entries, a["time_ms"])
        if i < len(entries) and entries[i] <= b["time_ms"]:
            continue
        clean.append(k)
    return clean


def _stretches(clean: list[int]) -> list[tuple[int, int]]:
    """Runs of consecutive measured bars, as (first bar, last bar)."""
    runs: list[list[int]] = []
    for k in clean:
        if runs and runs[-1][1] == k - 1:
            runs[-1][1] = k
        else:
            runs.append([k, k])
    return [(a, b) for a, b in runs]


def _label(unit: str, h: int) -> str:
    if unit == "ms":
        return f"{h // 1000} s" if h % 1000 == 0 else f"{h} ms"
    return f"{h} event" + ("" if h == 1 else "s")


class _Spread:
    """Quantity-weighted sums of the decomposition, in bps."""

    def __init__(self):
        self.quantity, self.effective, self.realized, self.impact = 0, 0.0, 0.0, 0.0

    def add(self, q: int, effective: float, realized: float, impact: float) -> None:
        self.quantity += q
        self.effective += q * effective
        self.realized += q * realized
        self.impact += q * impact

    def report(self) -> dict:
        q = self.quantity
        return {
            "quantity": q,
            "effective_bps": self.effective / q if q else None,
            "realized_bps": self.realized / q if q else None,
            "impact_bps": self.impact / q if q else None,
            "adverse_share": self.impact / self.effective if q and self.effective > 0 else None,
        }


class _Marks:
    """One participant at one horizon."""

    def __init__(self):
        self.fills = self.quantity = self.dropped = 0
        self.markout = self.markout_bps = 0.0
        self.provided, self.took = _Spread(), _Spread()


def analyse(result: dict, config: dict, log: bytes | None = None, note: str | None = None) -> dict:
    """{"market": the report's microstructure section, "participants": {agent: block}}."""
    tape, snapshots = _rows(result, "tape"), _rows(result, "snapshots")
    tick = config["market"]["tick_size"]
    bar_ms = config["output"]["snapshot_interval_ms"]
    states = fills = None
    if log is not None and snapshots and "book_events" in snapshots[0]:
        try:
            states, fills = replay(log)
        except ValueError:
            states, note = None, "the stored book log could not be replayed"
        if states is not None and (
            len(fills) != len(tape) or any(s["book_events"] >= len(states) for s in snapshots)
        ):
            states, note = None, "the stored book log does not match the tape"
    if states is not None:
        source, unit = "book_log", "events"
        position = [s["book_events"] for s in snapshots]
        note = "Measured per book event from the stored book log, over continuous trading only."
    else:
        source, unit = "snapshots", "snapshots"
        states = [_snapshot_l1(s) for s in snapshots]
        position = list(range(len(snapshots)))
        if note is None:
            note = (
                f"this result ran under market model {result['market_model_version']}, "
                "which kept no book log"
                if result["market_model_version"] < 2
                else "no book log was given"
            )
        note = (
            f"Sampled from the L1 snapshots every {bar_ms} ms, not per event: {note}. "
            "Event horizons are unavailable."
        )
    clean = _clean(snapshots, result["phases"])
    stretches = _stretches(clean)
    times = [s["time_ms"] for s in snapshots]
    brackets = [(times[k - 1], times[k], position[k - 1], position[k]) for k in clean]
    bars = ofi_bars(states, brackets, tick)
    changed = [row for row in bars if row[5] is not None]
    normalized = [row for row in changed if row[4] is not None]
    ranges = [(position[a - 1], position[b]) for a, b in stretches]

    horizons = [("events", h) for h in EVENT_HORIZONS] if source == "book_log" else []
    horizons += [("ms", h) for h in TIME_HORIZONS_MS]
    stretch_of = [-1] * len(snapshots)
    for index, (a, b) in enumerate(stretches):
        for k in range(a, b + 1):
            stretch_of[k] = index
    agents = [a["agent"] for a in result["accounts"]]
    marks = {agent: {key: _Marks() for key in horizons} for agent in agents}
    counts = ("fills", "quantity", "provided", "took", "no_mid", "auction_fills")
    totals = {agent: dict.fromkeys((*counts, "auction_quantity"), 0) for agent in agents}
    market = {key: _Spread() for key in horizons}
    trades = dict.fromkeys(horizons, 0)
    excluded = {"auction_fills": 0, "no_mid_fills": 0, "outside_continuous_fills": 0}

    for index, t in enumerate(tape):
        sides = ((t["buyer"], 1, BUY), (t["seller"], -1, SELL))
        q, p, m0 = t["quantity"], t["price"], t["mid_before"]
        if t["aggressor"] == 0:  # an auction print: no aggressor, no prevailing mid
            excluded["auction_fills"] += 1
            for agent, _, _ in sides:
                totals[agent]["auction_fills"] += 1
                totals[agent]["auction_quantity"] += q
            continue
        if not m0:
            excluded["no_mid_fills"] += 1
            for agent, _, _ in sides:
                totals[agent]["no_mid"] += 1
            continue
        d = 1 if t["aggressor"] == BUY else -1
        k = bisect.bisect_left(times, t["time_ms"])
        stretch = stretch_of[k] if k < len(times) else -1
        if stretch < 0:
            excluded["outside_continuous_fills"] += 1
        later = {}
        for key in horizons:
            unit_h, h = key
            m_h = None
            if stretch >= 0 and unit_h == "ms":
                j = bisect.bisect_left(times, t["time_ms"] + h)
                if j <= stretches[stretch][1]:
                    m_h = snapshots[j]["mid"]
            elif stretch >= 0:
                n = fills[index] + h
                if n <= position[stretches[stretch][1]]:
                    m_h = _mid(states[n])
            later[key] = m_h
            if m_h is not None:
                effective = d * (p - m0) / m0 * 1e4
                realized = d * (p - m_h) / m0 * 1e4
                market[key].add(q, effective, realized, d * (m_h - m0) / m0 * 1e4)
                trades[key] += 1
        for agent, s, side in sides:
            role = "took" if t["aggressor"] == side else "provided"
            totals[agent]["fills"] += 1
            totals[agent]["quantity"] += q
            totals[agent][role] += q
            for key, m_h in later.items():
                mark = marks[agent][key]
                if m_h is None:
                    mark.dropped += 1
                    continue
                mark.fills += 1
                mark.quantity += q
                mark.markout += s * q * (m_h - p)
                mark.markout_bps += q * s * (m_h - p) / m0 * 1e4
                getattr(mark, role).add(
                    q,
                    d * (p - m0) / m0 * 1e4,
                    d * (p - m_h) / m0 * 1e4,
                    d * (m_h - m0) / m0 * 1e4,
                )

    def horizon_rows(agent):
        return [
            {
                "unit": u,
                "horizon": h,
                "label": _label(u, h),
                "fills": m.fills,
                "quantity": m.quantity,
                "dropped": m.dropped,
                "markout": m.markout if m.fills else None,
                "markout_bps": m.markout_bps / m.quantity if m.quantity else None,
                "provided": m.provided.report(),
                "took": m.took.report(),
            }
            for (u, h), m in marks[agent].items()
        ]

    participants = {
        agent: {
            "available": True,
            "source": source,
            "fills": totals[agent]["fills"],
            "quantity": totals[agent]["quantity"],
            "provided_quantity": totals[agent]["provided"],
            "took_quantity": totals[agent]["took"],
            "no_mid_fills": totals[agent]["no_mid"],
            "auction_fills": totals[agent]["auction_fills"],
            "auction_quantity": totals[agent]["auction_quantity"],
            "horizons": horizon_rows(agent),
        }
        for agent in agents
    }
    section = {
        "simulated": True,
        "available": bool(clean),
        "source": source,
        "unit": unit,
        "note": note
        if clean
        else "No snapshot interval lies wholly in continuous trading: nothing to measure.",
        "tick_size": tick,
        "bar_ms": bar_ms,
        "horizons": [{"unit": u, "horizon": h, "label": _label(u, h)} for u, h in horizons],
        "ofi": {
            "columns": list(BAR_COLUMNS),
            "rows": bars,
            "excluded_bars": max(len(snapshots) - 1, 0) - len(clean),
            "regression": ols([row[2] for row in changed], [row[5] for row in changed]),
            "normalized_regression": ols(
                [row[4] for row in normalized], [row[5] for row in normalized]
            ),
            "stylized_slope": STYLIZED_SLOPE,
        },
        "imbalance": imbalance_table(
            states,
            ranges,
            tick,
            EVENT_HORIZONS,
            unit,
        ),
        "spreads": [
            {"unit": u, "horizon": h, "label": _label(u, h), "trades": trades[(u, h)]}
            | market[(u, h)].report()
            for u, h in horizons
        ],
        "excluded": excluded,
    }
    return {"market": section, "participants": participants}
