"""Call-auction uncrossing (docs/MARKET_SIMULATOR.md, "Call auctions").

The clearing price is chosen over every tick from the lowest to the highest limit
price in the call book, by four rules in order:

1. **volume**: maximise V(p) = min(D(p), S(p)), where D(p) is market buys plus buy
   limits at or above p and S(p) is market sells plus sell limits at or below p;
2. **imbalance**: minimise |D(p) - S(p)|;
3. **pressure**: if every remaining price has D > S, the highest; if every one
   has D < S, the lowest;
4. **reference**: otherwise the remaining price nearest the reference price, and
   the lower of two equally near.

A book of market orders only crosses at the reference price. If V is 0 at every
price there is no uncross. D and S change only at limit prices, so the ticks
between two consecutive limits share one (V, D - S); the search evaluates each
limit and each gap once instead of every tick.

Allocation at the clearing price is by price-time priority on both sides, whatever
the continuous book's matching rule: market orders first, then better limits,
then earlier orders. Prints pair buyers and sellers in that order.

`uncross` runs in the C++ engine (backend/engine/src/auction.cpp, PRD §5.2B: the
matching runs natively, Python orchestrates). `reference_uncross` is the original
Python implementation, kept as the reference the differential tests compare the
engine with on every kind of book.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from quanta.engine import auction as native

BUY, SELL = 1, 2


@dataclass(frozen=True)
class CallOrder:
    key: int  # unique; also time priority: lower is earlier
    side: int
    quantity: int
    price: int | None = None  # None for a market order
    owner: int = 0


@dataclass
class Uncross:
    price: int | None
    volume: int
    imbalance: int  # D(p) - S(p) at the clearing price
    rule: str  # the rule that decided: volume, imbalance, pressure or reference
    allocations: dict[int, int] = field(default_factory=dict)  # key -> quantity executed
    pairs: list[tuple[int, int, int]] = field(default_factory=list)  # (buy key, sell key, qty)
    residual: list[tuple[int, int]] = field(default_factory=list)  # (key, open quantity)


def _priority(order: CallOrder):
    if order.side == BUY:
        return (order.price is not None, -(order.price or 0), order.key)
    return (order.price is not None, order.price or 0, order.key)


def _demand(orders, price):
    return sum(
        o.quantity for o in orders if o.side == BUY and (o.price is None or o.price >= price)
    )


def _supply(orders, price):
    return sum(
        o.quantity for o in orders if o.side == SELL and (o.price is None or o.price <= price)
    )


def nearest(ranges: list[tuple[int, int]], reference: int) -> int:
    """The price in the (low, high) ranges nearest the reference; the lower on a tie."""
    best = None
    for low, high in ranges:
        candidate = min(max(reference, low), high)
        key = (abs(candidate - reference), candidate)
        best = key if best is None or key < best else best
    return best[1]


def candidates(orders: list[CallOrder], tick: int):
    """(low, high, V, D - S) for each limit price and each gap between two limits.

    D at a limit l is market buys plus buy limits at or above l (a suffix sum), S is
    market sells plus sell limits at or below l (a prefix sum). Inside the gap
    after l, D is D at the next limit and S is S at l.
    """
    buys, sells = {}, {}
    market_buys = market_sells = 0
    for o in orders:
        if o.price is None:
            if o.side == BUY:
                market_buys += o.quantity
            else:
                market_sells += o.quantity
        else:
            at = buys if o.side == BUY else sells
            at[o.price] = at.get(o.price, 0) + o.quantity
    limits = sorted(set(buys) | set(sells))
    demand, running = [0] * len(limits), market_buys
    for i in range(len(limits) - 1, -1, -1):
        running += buys.get(limits[i], 0)
        demand[i] = running
    out, supply = [], market_sells
    for i, price in enumerate(limits):
        supply += sells.get(price, 0)
        out.append((price, price, min(demand[i], supply), demand[i] - supply))
        if i + 1 < len(limits) and limits[i + 1] - price > tick:
            d = demand[i + 1]
            out.append((price + tick, limits[i + 1] - tick, min(d, supply), d - supply))
    return out


def _allocate(orders: list[CallOrder], price: int, volume: int) -> Uncross:
    eligible = {
        BUY: sorted(
            (o for o in orders if o.side == BUY and (o.price is None or o.price >= price)),
            key=_priority,
        ),
        SELL: sorted(
            (o for o in orders if o.side == SELL and (o.price is None or o.price <= price)),
            key=_priority,
        ),
    }
    allocations: dict[int, int] = {}
    queues = {}
    for side, queue in eligible.items():
        left, shares = volume, []
        for o in queue:
            take = min(left, o.quantity)
            if take == 0:
                break
            allocations[o.key] = take
            shares.append([o.key, take])
            left -= take
        queues[side] = shares
    pairs, b, s = [], 0, 0
    buys, sells = queues[BUY], queues[SELL]
    while b < len(buys) and s < len(sells):
        quantity = min(buys[b][1], sells[s][1])
        pairs.append((buys[b][0], sells[s][0], quantity))
        buys[b][1] -= quantity
        sells[s][1] -= quantity
        b += buys[b][1] == 0
        s += sells[s][1] == 0
    result = Uncross(price, volume, _demand(orders, price) - _supply(orders, price), "")
    result.allocations, result.pairs = allocations, pairs
    return result


def _residual(orders: list[CallOrder], allocations: dict[int, int]) -> list[tuple[int, int]]:
    """Open remainders in priority order: buys, then sells."""
    out = []
    for side in (BUY, SELL):
        for o in sorted((o for o in orders if o.side == side), key=_priority):
            left = o.quantity - allocations.get(o.key, 0)
            if left > 0:
                out.append((o.key, left))
    return out


def uncross(orders: list[CallOrder], tick: int, reference: int) -> Uncross:
    """The clearing price, volume, allocations, prints and residual of a call book,
    computed by the C++ engine. Limit prices must be positive (0 marks a market
    order at the C boundary)."""
    orders = list(orders)
    if any(o.price is not None and o.price <= 0 for o in orders):
        raise ValueError("a limit price must be positive")
    rows = [(o.key, o.side, o.quantity, o.price or 0, o.owner) for o in orders]
    price, volume, imbalance, rule, allocations, pairs, residual = native.uncross(
        rows, tick, reference
    )
    return Uncross(price, volume, imbalance, rule, dict(allocations), pairs, residual)


def reference_uncross(orders: list[CallOrder], tick: int, reference: int) -> Uncross:
    """The Python reference for `uncross`: the clearing price, volume, allocations,
    prints and residual of a call book."""
    orders = list(orders)
    has_limit = any(o.price is not None for o in orders)
    if not has_limit:
        volume = min(_demand(orders, reference), _supply(orders, reference))
        if volume == 0:
            return Uncross(None, 0, 0, "", residual=_residual(orders, {}))
        result = _allocate(orders, reference, volume)
        result.rule = "reference"
        result.residual = _residual(orders, result.allocations)
        return result

    rows = candidates(orders, tick)
    best = max(v for _, _, v, _ in rows)
    if best == 0:
        return Uncross(None, 0, 0, "", residual=_residual(orders, {}))
    rows = [r for r in rows if r[2] == best]

    def single(rows):
        return len(rows) == 1 and rows[0][0] == rows[0][1]

    if single(rows):
        rule, price = "volume", rows[0][0]
    else:
        least = min(abs(r[3]) for r in rows)
        rows = [r for r in rows if abs(r[3]) == least]
        if single(rows):
            rule, price = "imbalance", rows[0][0]
        elif all(r[3] > 0 for r in rows):
            rule, price = "pressure", max(r[1] for r in rows)
        elif all(r[3] < 0 for r in rows):
            rule, price = "pressure", min(r[0] for r in rows)
        else:
            rule, price = "reference", nearest([(r[0], r[1]) for r in rows], reference)
    result = _allocate(orders, price, best)
    result.rule = rule
    result.residual = _residual(orders, result.allocations)
    return result
