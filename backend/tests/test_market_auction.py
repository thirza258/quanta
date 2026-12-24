"""Call-auction uncrossing (docs/MARKET_SIMULATOR.md, "Call auctions").

The clearing price is chosen over every tick from the lowest to the highest limit
in the call book:

1. maximise the executable volume V(p) = min(D(p), S(p));
2. then minimise the absolute imbalance |D(p) - S(p)|;
3. then market pressure: the highest price if every remaining price has more
   demand, the lowest if every one has more supply;
4. otherwise the remaining price nearest the reference price, the lower one if two
   are equally near.

D(p) is market buys plus buy limits at or above p; S(p) market sells plus sell
limits at or below p. Each hand-computed test tabulates D, S, V and the imbalance.
"""

import random

import pytest
from quanta.domain.marketsim.auction import BUY, SELL, CallOrder, reference_uncross, uncross
from quanta.engine import EngineError


def order(key, side, quantity, price=None, owner=0):
    return CallOrder(key=key, side=side, quantity=quantity, price=price, owner=owner)


def test_volume_decides():
    # Buys: 1) 100 @ 102, 2) 200 @ 101, 3) 100 @ 100.
    # Sells: 4) 150 @ 99, 5) 100 @ 100, 6) 200 @ 101.   Reference 100.
    #   p     D     S     V    D - S
    #   99   400   150   150   +250
    #  100   400   250   250   +150
    #  101   300   450   300   -150
    #  102   100   450   100   -350
    # V is largest at 101 alone.
    book = [
        order(1, BUY, 100, 102),
        order(2, BUY, 200, 101),
        order(3, BUY, 100, 100),
        order(4, SELL, 150, 99),
        order(5, SELL, 100, 100),
        order(6, SELL, 200, 101),
    ]
    result = uncross(book, tick=1, reference=100)
    assert (result.price, result.volume, result.imbalance, result.rule) == (
        101,
        300,
        -150,
        "volume",
    )
    # Buys at or above 101 (300) all execute. Sells by price then time: 4 gets 150,
    # 5 gets 100, 6 gets the last 50.
    assert result.allocations == {1: 100, 2: 200, 4: 150, 5: 100, 6: 50}
    # Prints pair buyers and sellers in priority order.
    assert result.pairs == [(1, 4, 100), (2, 4, 50), (2, 5, 100), (2, 6, 50)]
    # What is left does not cross: a bid of 100 at 100 and an ask of 150 at 101.
    assert result.residual == [(3, 100), (6, 150)]


def test_imbalance_breaks_a_volume_tie():
    # Buys: 1) 300 @ 101, 2) 50 @ 100.   Sells: 3) 200 @ 99, 4) 100 @ 100, 5) 100 @ 101.
    #   p     D     S     V    D - S
    #   99   350   200   200   +150
    #  100   350   300   300    +50
    #  101   300   400   300   -100
    # V ties at 100 and 101 (300); |D - S| is 50 at 100 and 100 at 101, so 100.
    book = [
        order(1, BUY, 300, 101),
        order(2, BUY, 50, 100),
        order(3, SELL, 200, 99),
        order(4, SELL, 100, 100),
        order(5, SELL, 100, 101),
    ]
    result = uncross(book, tick=1, reference=101)
    assert (result.price, result.volume, result.imbalance, result.rule) == (
        100,
        300,
        50,
        "imbalance",
    )
    # The higher bid has price priority: 1 fills 300 and 2 nothing; sells 3 and 4 fill.
    assert result.allocations == {1: 300, 3: 200, 4: 100}
    assert result.residual == [(2, 50), (5, 100)]


def test_market_pressure_takes_the_highest_price_over_every_tick():
    # Buy 1) 200 @ 103; sell 2) 100 @ 100. Every tick from 100 to 103 counts,
    # including 101 and 102, which no order names:
    #   p     D     S     V    D - S
    #  100   200   100   100   +100
    #  101   200   100   100   +100
    #  102   200   100   100   +100
    #  103   200   100   100   +100
    # V and |D - S| tie everywhere and demand exceeds supply at every price: 103.
    book = [order(1, BUY, 200, 103), order(2, SELL, 100, 100)]
    result = uncross(book, tick=1, reference=100)
    assert (result.price, result.volume, result.rule) == (103, 100, "pressure")
    # Mirrored, supply exceeds demand everywhere: the lowest price, 100.
    book = [order(1, BUY, 100, 103), order(2, SELL, 200, 100)]
    result = uncross(book, tick=1, reference=103)
    assert (result.price, result.volume, result.rule) == (100, 100, "pressure")


def test_the_reference_price_breaks_a_tie_of_opposite_imbalances():
    # Buys: 1) 300 @ 101, 2) 100 @ 100.   Sells: 3) 200 @ 99, 4) 100 @ 100, 5) 100 @ 101.
    #   p     D     S     V    D - S
    #   99   400   200   200   +200
    #  100   400   300   300   +100
    #  101   300   400   300   -100
    # V ties at 100 and 101, |D - S| ties at 100, and the signs differ: the price
    # nearest the reference wins.
    book = [
        order(1, BUY, 300, 101),
        order(2, BUY, 100, 100),
        order(3, SELL, 200, 99),
        order(4, SELL, 100, 100),
        order(5, SELL, 100, 101),
    ]
    assert uncross(book, tick=1, reference=105).price == 101
    assert uncross(book, tick=1, reference=95).price == 100
    result = uncross(book, tick=1, reference=100)
    assert (result.price, result.volume, result.rule) == (100, 300, "reference")


def test_zero_imbalance_over_a_range_takes_the_reference_inside_it():
    # Buy 1) 100 @ 105; sell 2) 100 @ 101; tick 1.
    #   p        D     S     V    D - S
    #  101-105  100   100   100     0
    # Every price from 101 to 105 ties on V and on |D - S| = 0. Reference 103 lies
    # inside the range, so 103; reference 110 is above it, so the nearest, 105.
    book = [order(1, BUY, 100, 105), order(2, SELL, 100, 101)]
    assert uncross(book, tick=1, reference=103).price == 103
    assert uncross(book, tick=1, reference=110).price == 105
    assert uncross(book, tick=1, reference=90).price == 101
    # On a tick of 5 (limits 100 and 120) the prices are 100, 105, ... 120; reference 110.
    coarse = [order(1, BUY, 10, 120), order(2, SELL, 10, 100)]
    assert uncross(coarse, tick=5, reference=110).price == 110


def test_equally_near_prices_take_the_lower():
    # Buys: 1) 10 @ 104 and 2) 10 @ 100; sells: 3) 10 @ 100 and 4) 10 @ 104.
    #   p        D     S     V    D - S
    #  100      20    10    10    +10
    #  101-103  10    10    10      0
    #  104      10    20    10    -10
    # 101 to 103 tie with zero imbalance; reference 102 is inside: 102. Two separate
    # candidates equally near the reference are rare in a real book, so the
    # tie-break is checked on `nearest` itself: candidates are (low, high) ranges.
    book = [
        order(1, BUY, 10, 104),
        order(2, BUY, 10, 100),
        order(3, SELL, 10, 100),
        order(4, SELL, 10, 104),
    ]
    assert uncross(book, tick=1, reference=102).price == 102
    from quanta.domain.marketsim.auction import nearest

    assert nearest([(100, 100), (104, 104)], 102) == 100
    assert nearest([(100, 101), (103, 104)], 102) == 101


def test_market_orders_and_empty_auctions():
    # Market orders count at every price. Market buy 1) 50; sells 2) 30 @ 100, 3) 40 @ 101.
    #   p     D     S     V    D - S
    #  100    50    30    30    +20
    #  101    50    70    50    -20
    result = uncross(
        [order(1, BUY, 50), order(2, SELL, 30, 100), order(3, SELL, 40, 101)], tick=1, reference=99
    )
    assert (result.price, result.volume) == (101, 50)
    assert result.allocations == {1: 50, 2: 30, 3: 20}
    # Only market orders: they cross at the reference price.
    only = uncross([order(1, BUY, 40), order(2, SELL, 25)], tick=1, reference=100)
    assert (only.price, only.volume, only.rule) == (100, 25, "reference")
    assert only.residual == [(1, 15)]  # the market remainder; the caller cancels it
    # Nothing crosses: no price, no trades, everything carries over.
    none = uncross([order(1, BUY, 10, 99), order(2, SELL, 10, 100)], tick=1, reference=100)
    assert (none.price, none.volume, none.pairs) == (None, 0, [])
    assert none.residual == [(1, 10), (2, 10)]
    assert uncross([], tick=1, reference=100).price is None
    # Market buys first, then limit buys by price, then time.
    ranked = uncross(
        [
            order(1, BUY, 10, 105),
            order(2, BUY, 10),
            order(3, BUY, 10, 105),
            order(4, SELL, 25, 100),
        ],
        tick=1,
        reference=100,
    )
    assert ranked.allocations == {2: 10, 1: 10, 3: 5, 4: 25}


def brute_force(orders, tick, reference):
    """The four rules applied literally, price by price."""
    limits = [o.price for o in orders if o.price is not None]
    if not limits:
        return None
    rows = []
    for p in range(min(limits), max(limits) + 1, tick):
        d = sum(o.quantity for o in orders if o.side == BUY and (o.price is None or o.price >= p))
        s = sum(o.quantity for o in orders if o.side == SELL and (o.price is None or o.price <= p))
        rows.append((p, min(d, s), d - s))
    best = max(v for _, v, _ in rows)
    if best == 0:
        return None
    rows = [r for r in rows if r[1] == best]
    low = min(abs(i) for _, _, i in rows)
    rows = [r for r in rows if abs(r[2]) == low]
    if all(i > 0 for _, _, i in rows):
        return max(p for p, _, _ in rows), best
    if all(i < 0 for _, _, i in rows):
        return min(p for p, _, _ in rows), best
    return min((abs(p - reference), p) for p, _, _ in rows)[1], best


@pytest.mark.parametrize("seed", range(6))
def test_random_books_agree_with_the_literal_rules_and_leave_no_cross(seed):
    rng = random.Random(seed)
    for _ in range(300):
        tick = rng.choice([1, 5])
        orders = []
        for key in range(rng.randint(0, 12)):
            market = rng.random() < 0.15
            price = None if market else tick * rng.randint(95, 105)
            orders.append(order(key, rng.choice([BUY, SELL]), 10 * rng.randint(1, 9), price))
        reference = tick * rng.randint(93, 107)
        if not any(o.price is not None for o in orders):
            continue  # market-only books cross at the reference, checked above
        result = uncross(orders, tick=tick, reference=reference)
        expected = brute_force(orders, tick, reference) or (None, 0)
        assert (result.price, result.volume) == expected, orders
        by_key = {o.key: o for o in orders}
        # Allocations total V on each side and never exceed an order's quantity.
        for side in (BUY, SELL):
            filled = sum(q for k, q in result.allocations.items() if by_key[k].side == side)
            assert filled == result.volume
        assert all(0 < q <= by_key[k].quantity for k, q in result.allocations.items())
        assert sum(q for *_, q in result.pairs) == result.volume
        # The limit residual never crosses, so it can rest in a continuous book.
        rest = [(by_key[k], q) for k, q in result.residual if by_key[k].price is not None]
        bids = [o.price for o, _ in rest if o.side == BUY]
        asks = [o.price for o, _ in rest if o.side == SELL]
        if bids and asks:
            assert max(bids) < min(asks)


# ---------------------------------------------------------------- the C++ engine


def random_book(rng):
    tick = rng.choice([1, 2, 5, 25])
    keys = rng.sample(range(10_000), rng.randint(0, 24))  # unique, not in arrival order
    orders = []
    for key in keys:
        market = rng.random() < 0.2
        price = None if market else tick * rng.randint(80, 120)
        quantity = rng.choice([1, 3, 10, 100, 1000, 2**39]) * rng.randint(1, 2)
        orders.append(order(key, rng.choice([BUY, SELL]), quantity, price, rng.randint(0, 5)))
    # References off the tick grid and outside the book's prices, too.
    reference = tick * rng.randint(70, 130) + rng.choice([0, 0, 0, 1])
    return orders, tick, reference


@pytest.mark.parametrize("seed", range(8))
def test_the_engine_uncross_is_the_python_reference_on_random_books(seed):
    rng = random.Random(1000 + seed)
    for _ in range(400):
        orders, tick, reference = random_book(rng)
        native = uncross(orders, tick, reference)
        python = reference_uncross(orders, tick, reference)
        assert native == python, (orders, tick, reference)
        # Field equality ignores the order of the allocations; the order is priority order.
        assert list(native.allocations.items()) == list(python.allocations.items())


def test_the_engine_uncross_matches_on_the_edge_books():
    books = [
        [],
        [order(1, BUY, 40), order(2, SELL, 25)],
        [order(1, BUY, 40), order(2, BUY, 25)],
        [order(1, SELL, 5, 100)],
        [order(1, BUY, 10, 99), order(2, SELL, 10, 100)],
        [order(1, BUY, 10, 100), order(2, SELL, 10, 100), order(3, BUY, 5, 100)],
        [order(5, BUY, 2**40, 2**53), order(6, SELL, 2**40, 1)],
    ]
    for book in books:
        for tick, reference in ((1, 100), (5, 97), (1, 0)):
            assert uncross(book, tick, reference) == reference_uncross(book, tick, reference)


def test_the_engine_refuses_a_book_it_cannot_represent():
    with pytest.raises(ValueError):
        uncross([order(1, BUY, 10, 0)], 1, 100)  # 0 would read as a market order
    with pytest.raises(EngineError, match="unique"):
        uncross([order(1, BUY, 10, 100), order(1, SELL, 10, 100)], 1, 100)
    with pytest.raises(EngineError, match="quantity"):
        uncross([order(1, BUY, 2**40 + 1, 100)], 1, 100)
    with pytest.raises(EngineError, match="tick"):
        uncross([order(1, BUY, 10, 100)], 0, 100)
