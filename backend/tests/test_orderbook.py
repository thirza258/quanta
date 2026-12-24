"""The limit order book: the C++ engine against its Python reference, the PRD §14
market-simulator invariants, and replay from the saved event log.

The rules are docs/ORDER_BOOK.md. Hand-worked cases for each order type are the
C++ unit tests (backend/engine/tests/test_orderbook.cpp). Here, seeded random
streams of thousands of events check three things after every event:

- the engine and `reference/orderbook.py` (an independent implementation)
  produce identical reports and views;
- the engine's own output keeps the invariants, judged from its reports alone;
- the saved log rebuilds the same book.

Pegged orders (rules version 3) are in every random stream; the properties
they add are that a peg never trades through its cap, a midpoint peg never
displays, and re-pricing is a pure function of the log.

Without `hypothesis` (no new dependency), the streams are random.Random loops
with fixed seeds, so a failure reproduces exactly.
"""

import random
from collections import defaultdict

import pytest
from quanta import engine
from quanta.engine.orderbook import (
    LOG_MAGIC,
    MAX_FILLS,
    MAX_PEG_OFFSET,
    MAX_PRICE,
    RULES_VERSION,
    Account,
    Book,
    Event,
    EventKind,
    Level,
    Matching,
    Order,
    OrderType,
    Reason,
    Report,
    ReportKind,
    SelfTrade,
    Side,
    Stats,
    Top,
    amend,
    cancel,
    decode_log,
    encode_log,
    submit,
)
from reference.orderbook import ReferenceBook

ALL_TYPES = {
    OrderType.LIMIT: 30,
    OrderType.MARKET: 5,
    OrderType.IOC: 7,
    OrderType.FOK: 5,
    OrderType.POST_ONLY: 8,
    OrderType.STOP: 5,
    OrderType.STOP_LIMIT: 5,
    OrderType.ICEBERG: 9,
    OrderType.HIDDEN: 8,
    OrderType.PEG_PRIMARY: 6,
    OrderType.PEG_MIDPOINT: 6,
}
PEGS = (OrderType.PEG_PRIMARY, OrderType.PEG_MIDPOINT)
# Displayed, never-waiting types only, for the matching-rule property: every
# fill can then be predicted from the L3 view before the event.
PLAIN_TYPES = {
    OrderType.LIMIT: 30,
    OrderType.MARKET: 5,
    OrderType.IOC: 7,
    OrderType.FOK: 5,
    OrderType.POST_ONLY: 8,
}
CONFIGS = [(1, 1), (5, 10), (25, 100)]


class Flow:
    """A seeded stream of events around a price that follows the last trade.

    It sees the book only through its public views, so the same stream can
    drive either implementation. About one event in twenty is invalid.
    """

    def __init__(self, seed, tick, lot, types=ALL_TYPES, invalid=0.05):
        self.rng = random.Random(seed)
        self.tick, self.lot = tick, lot
        self.types, self.weights = list(types), list(types.values())
        self.invalid = invalid
        self.mid = 1000
        self.events = 0

    def price(self, spread=8):
        return max(1, self.mid + self.rng.randint(-spread, spread)) * self.tick

    def lots(self, high=12):
        return self.rng.randint(1, high) * self.lot

    def __call__(self, orders, stops, last_price):
        self.events += 1
        if last_price:
            self.mid = last_price // self.tick
        roll = self.rng.random()
        if roll < 0.62:
            return self.submit()
        live = orders + stops
        if roll < 0.80:
            return self.amend(orders, stops, live)
        if roll < 0.985:
            return cancel(self.target(live))
        return Event(self.rng.choice([0, 4, 77]), order_id=self.target(live))

    def target(self, live):
        roll = self.rng.random()
        if live and roll < 0.8:
            return self.rng.choice(live).order_id
        if roll < 0.95:
            return self.rng.randint(1, self.events)  # closed, or never an order
        return self.rng.choice([0, -3, self.events + 10])

    def submit(self):
        rng = self.rng
        kind = rng.choices(self.types, self.weights)[0]
        side = rng.choice([Side.BUY, Side.SELL])
        quantity = self.lots()
        price = 0 if kind in (OrderType.MARKET, OrderType.STOP) else self.price()
        if kind in PEGS and rng.random() < 0.5:
            price = 0  # a peg without a cap
        stop = self.price(4) if kind in (OrderType.STOP, OrderType.STOP_LIMIT) else 0
        display = (
            self.rng.randint(1, quantity // self.lot) * self.lot if kind == OrderType.ICEBERG else 0
        )
        offset = rng.randint(-3, 3) if kind == OrderType.PEG_PRIMARY else 0
        event = submit(rng.randint(1, 6), side, kind, quantity, price, stop, display, offset)
        if rng.random() < self.invalid:
            stops = (OrderType.STOP, OrderType.STOP_LIMIT)
            field, value = rng.choice(
                [
                    ("side", 3),
                    ("type", rng.choice([0, 12])),
                    ("participant", -1),
                    ("quantity", 0),
                    ("quantity", quantity + self.lot // 2 if self.lot > 1 else -5),
                    ("price", price + 1 if self.tick > 1 else MAX_PRICE + 1),
                    ("price", 0 if price else self.tick),
                    ("stop_price", stop + 1 if self.tick > 1 and stop else self.tick),
                    ("display", quantity + self.lot),
                    ("peg_offset", MAX_PEG_OFFSET + 1 if kind == OrderType.PEG_PRIMARY else 1),
                ]
                # A stop's own price is broken more often: stops are rarer now there are pegs.
                + ([("stop_price", stop + 1 if self.tick > 1 else 0)] if kind in stops else [])
            )
            event = event._replace(**{field: value})
        return event

    def amend(self, orders, stops, live):
        rng = self.rng
        if stops and rng.random() < 0.05:  # refused: a waiting stop cannot be amended
            return amend(rng.choice(stops).order_id, self.price(), self.lots())
        if not orders or rng.random() < 0.1:
            return amend(self.target(live), self.price(), self.lots())
        order = rng.choice(orders)
        roll = rng.random()
        if roll < 0.35:  # same price, smaller or equal: keeps priority
            quantity = rng.randint(1, max(1, order.quantity // self.lot)) * self.lot
            return amend(order.order_id, order.price, quantity)
        if roll < 0.5:  # same price, larger: loses priority
            return amend(order.order_id, order.price, order.quantity + self.lots(4))
        if roll < 0.95:  # new price, possibly crossing
            return amend(order.order_id, self.price(), self.lots())
        return amend(order.order_id, rng.choice([0, order.price + 1]), self.lot // 2 or 0)


def views(book):
    return {
        "orders": book.orders(),
        "depth": book.depth(),
        "top": book.top(),
        "stops": book.stops(),
        "accounts": book.accounts(),
        "stats": book.stats(),
    }


def run(book, flow, count, each=None):
    """Drive a book with `count` events; returns every event and every report."""
    events, reports = [], []
    orders, stops, last = book.orders(), book.stops(), 0
    for _ in range(count):
        event = flow(orders, stops, last)
        before = orders
        produced = book.apply(event)
        orders, stops, last = book.orders(), book.stops(), book.top().last_price
        events.append(event)
        reports.extend(produced)
        if each:
            each(event, produced, before)
    return events, reports


# ---------------------------------------------------------------------------
# The binding


def test_the_library_is_the_new_abi_and_records_match_the_c_layouts():
    assert engine.ABI_VERSION == 5
    assert engine.library().qs_abi_version() == 5
    # Every C field is int64: the struct sizes the engine static_asserts.
    sizes = {Event: 80, Report: 112, Top: 56, Level: 40, Order: 96, Account: 40, Stats: 64}
    for record, size in sizes.items():
        assert len(record._fields) * 8 == size


def test_the_wrapper_refuses_bad_configuration_and_closed_books():
    for bad in [(0, 1, 0), (1, 0, 0), (1, 1, 2), (MAX_PRICE + 1, 1, 0), (1.5, 1, 0), (True, 1, 0)]:
        with pytest.raises(ValueError):
            Book(*bad)
        with pytest.raises(ValueError):
            ReferenceBook(*bad)
    book = Book()
    book.close()
    with pytest.raises(ValueError, match="closed"):
        book.top()
    book.close()  # twice is harmless
    with Book() as scoped:
        scoped.submit(1, Side.BUY, OrderType.LIMIT, 1, 10)
    with pytest.raises(ValueError):
        scoped.orders()


def test_public_views_hide_hidden_orders_reserves_and_owners():
    book = Book()
    book.submit(1, Side.SELL, OrderType.HIDDEN, 5, 101)
    book.submit(2, Side.SELL, OrderType.ICEBERG, 30, 102, display=10)
    book.submit(3, Side.SELL, OrderType.LIMIT, 4, 102)
    assert book.depth() == [Level(Side.SELL, 101, 0, 5, 1), Level(Side.SELL, 102, 14, 34, 2)]
    assert book.depth(public=True) == [Level(Side.SELL, 102, 14, 14, 2)]
    public = book.orders(public=True)
    assert [(o.order_id, o.quantity, o.participant, o.display) for o in public] == [
        (2, 10, 0, 0),
        (3, 4, 0, 0),
    ]
    assert book.top() == Top(0, 0, 102, 14, 0, 0, 0)


# ---------------------------------------------------------------------------
# Differential: engine and reference after every event


@pytest.mark.parametrize("matching", list(Matching))
@pytest.mark.parametrize(
    ("seed", "tick", "lot"), [(11, *CONFIGS[0]), (15, *CONFIGS[1]), (13, *CONFIGS[2])]
)
def test_the_engine_and_the_reference_agree_after_every_event(matching, seed, tick, lot):
    book, reference = Book(tick, lot, matching), ReferenceBook(tick, lot, matching)
    flow = Flow(seed, tick, lot)
    seen_kinds, seen_reasons, seen_types = set(), set(), set()

    def compare(event, produced, _before):
        assert produced == reference.apply(event), event
        assert views(book) == views(reference), event
        seen_kinds.update(r.kind for r in produced)
        seen_reasons.update(r.reason for r in produced)
        seen_types.add(event.type)

    run(book, flow, 3000, compare)
    assert book.save() == reference.save()
    # The stream reached every report kind, order type and most reasons.
    assert seen_kinds == set(ReportKind)
    assert set(OrderType) <= seen_types
    # Random streams never reach the fill cap; capped_stream below does. Self-trade
    # prevention is off here; the self-trade tests below reach its reason.
    unreachable = {Reason.NONE, Reason.FILL_LIMIT, Reason.SELF_TRADE}
    if tick == 1:
        unreachable |= {Reason.TICK_SIZE, Reason.STOP_TICK_SIZE}
    if lot == 1:
        unreachable.add(Reason.LOT_SIZE)
    assert seen_reasons >= set(Reason) - unreachable, sorted(
        set(Reason) - unreachable - seen_reasons
    )


# ---------------------------------------------------------------------------
# Self-trade prevention (docs/ORDER_BOOK.md#self-trade-prevention)

STP_MODES = [mode for mode in SelfTrade if mode != SelfTrade.NONE]


@pytest.mark.parametrize("matching", list(Matching))
@pytest.mark.parametrize("mode", STP_MODES)
@pytest.mark.parametrize(("seed", "tick", "lot"), [(61, *CONFIGS[0]), (62, *CONFIGS[2])])
def test_self_trade_prevention_agrees_with_the_reference_and_never_self_trades(
    matching, mode, seed, tick, lot
):
    """Six participants cross each other at random, so streams meet their own orders often."""
    book = Book(tick, lot, matching, mode)
    reference = ReferenceBook(tick, lot, matching, mode)
    prevented = []

    def compare(event, produced, _before):
        assert produced == reference.apply(event), event
        assert views(book) == views(reference), event
        for report in produced:
            if report.kind == ReportKind.FILL:
                assert report.participant != report.resting_participant, report
            if report.reason == Reason.SELF_TRADE:
                assert report.kind == ReportKind.CANCELLED
                prevented.append(report)

    run(book, Flow(seed, tick, lot), 2000, compare)
    assert book.save() == reference.save()
    assert len(prevented) > 10
    rebuilt = Book.load(book.save())
    assert views(rebuilt) == views(book)
    assert rebuilt.save() == book.save()


@pytest.mark.parametrize("matching", list(Matching))
@pytest.mark.parametrize("mode", STP_MODES)
def test_self_trade_prevention_keeps_the_market_invariants(matching, mode):
    tick, lot = CONFIGS[0]
    book = Book(tick, lot, matching, mode)
    ledger = Ledger(tick, lot)

    def each(event, produced, _before):
        ledger.take(event, produced)
        ledger.check(book)

    run(book, Flow(63, tick, lot), 1500, each)
    assert ledger.filled > 0 and ledger.cancelled > 0


def test_self_trade_prevention_off_writes_the_old_log_format():
    events = [
        submit(1, Side.SELL, OrderType.LIMIT, 5, 100),
        submit(1, Side.BUY, OrderType.LIMIT, 5, 100),
    ]
    off, on = Book(), Book(self_trade=SelfTrade.CANCEL_NEWEST)
    for event in events:
        off.apply(event)
        on.apply(event)
    # Off: format 2, 48-byte header, and the participant trades with itself as before.
    assert off.save() == encode_log(1, 1, Matching.PRICE_TIME, off.events())
    assert int.from_bytes(off.save()[8:12], "little") == 2 and len(off.save()) == 48 + 160
    assert off.top().last_price == 100
    # On: format 3, the mode after matching, and no trade.
    log = on.save()
    assert int.from_bytes(log[8:12], "little") == 3 and len(log) == 56 + 160
    assert decode_log(log)[0]["self_trade"] == SelfTrade.CANCEL_NEWEST
    assert on.top().last_price == 0
    assert Book.load(log).save() == log
    with pytest.raises(ValueError):
        Book.load(log[:40] + bytes(8) + log[48:])  # format 3 saying "none"
    with pytest.raises(ValueError):
        decode_log(log[:40] + bytes(8) + log[48:])
    with pytest.raises(ValueError):
        Book(self_trade=4)


# ---------------------------------------------------------------------------
# Properties of the engine's own output (PRD §14, "Market simulator")


class Ledger:
    """What the reports alone say about every order and participant."""

    def __init__(self, tick, lot):
        self.tick, self.lot = tick, lot
        self.open = {}
        self.closed = set()
        self.submitted = self.filled = self.cancelled = self.rejected = 0
        self.accounts = defaultdict(lambda: [0, 0, 0, 0])
        self.caps = {}  # pegged order -> (side, cap), for the cap property
        self.repriced = 0

    def close(self, order_id):
        del self.open[order_id]
        self.closed.add(order_id)

    def take(self, event, reports):
        for r in reports:
            oid = r.order_id
            if r.kind == ReportKind.ACCEPTED:
                assert oid not in self.open and oid not in self.closed
                self.open[oid] = r.quantity
                self.submitted += r.quantity
                if event.type in PEGS:
                    self.caps[oid] = (event.side, event.price)
            elif r.kind == ReportKind.REJECTED:
                if event.kind == EventKind.SUBMIT:
                    assert oid not in self.open and oid not in self.closed
                    self.closed.add(oid)
                    self.submitted += r.quantity
                    self.rejected += r.quantity
                else:
                    assert r.remaining == self.open.get(oid, 0)
            elif r.kind == ReportKind.FILL:
                self.fill(r)
            elif r.kind == ReportKind.CANCELLED:
                # A closed order is never cancelled twice: it has no open entry.
                assert self.open[oid] == r.quantity > 0
                self.cancelled += r.quantity
                self.close(oid)
            elif r.kind == ReportKind.AMENDED:
                assert self.open[oid] == r.quantity
                change = r.remaining - r.quantity
                if change > 0:
                    self.submitted += change
                else:
                    self.cancelled -= change
                self.open[oid] = r.remaining
            elif r.kind == ReportKind.TRIGGERED:
                assert self.open[oid] == r.quantity == r.remaining
            elif r.kind == ReportKind.REPLENISHED:
                assert self.open[oid] == r.remaining
                assert 0 < r.quantity <= r.remaining and r.quantity % self.lot == 0
            elif r.kind == ReportKind.REPRICED:
                # Only a pegged order is re-priced, to a price on the grid within its cap.
                assert self.open[oid] == r.quantity == r.remaining and oid in self.caps
                assert r.price % self.tick == 0 and r.price >= 0
                if r.price:
                    self.within_cap(oid, r.price)
                self.repriced += 1

    def fill(self, r):
        taker, maker, qty = r.order_id, r.resting_order, r.quantity
        # A filled or cancelled order never executes again.
        assert taker not in self.closed and maker not in self.closed
        # No execution exceeds the quantity either order has open.
        assert 0 < qty <= self.open[taker] and qty <= self.open[maker]
        self.open[taker] -= qty
        self.open[maker] -= qty
        assert (self.open[taker], self.open[maker]) == (r.remaining, r.resting_remaining)
        assert qty % self.lot == 0 and r.price % self.tick == 0 and r.price > 0
        # A pegged order never trades through its cap.
        for oid in (taker, maker):
            if oid in self.caps:
                self.within_cap(oid, r.price)
        self.filled += 2 * qty  # once for each order
        buyer, seller = (
            (r.participant, r.resting_participant)
            if r.side == Side.BUY
            else (r.resting_participant, r.participant)
        )
        self.accounts[buyer][0] += qty
        self.accounts[buyer][1] -= qty * r.price
        self.accounts[buyer][2] += qty
        self.accounts[seller][0] -= qty
        self.accounts[seller][1] += qty * r.price
        self.accounts[seller][3] += qty
        for oid in (taker, maker):
            if self.open[oid] == 0:
                self.close(oid)

    def within_cap(self, oid, price):
        side, cap = self.caps[oid]
        if cap:
            assert price <= cap if side == Side.BUY else price >= cap

    def check(self, book):
        resting, waiting = book.orders(), book.stops()
        # Open quantity per order, from the reports, is exactly the book plus waiting stops.
        assert {o.order_id: o.quantity for o in resting + waiting} == self.open
        # Conservation: submitted = filled + open + cancelled + rejected.
        assert (
            self.submitted == self.filled + sum(self.open.values()) + self.cancelled + self.rejected
        )
        # Cash and inventory reconcile with the executions, and net to zero.
        accounts = book.accounts()
        assert accounts == [Account(p, *self.accounts[p]) for p in sorted(self.accounts)]
        assert sum(a.position for a in accounts) == 0
        assert sum(a.cash for a in accounts) == 0
        # The book is never crossed, hidden orders included.
        levels = book.depth()
        bids = [lv.price for lv in levels if lv.side == Side.BUY]
        asks = [lv.price for lv in levels if lv.side == Side.SELL]
        if bids and asks:
            assert max(bids) < min(asks)
        assert bids == sorted(bids, reverse=True) and asks == sorted(asks)
        # Every resting order respects the tick and the lot; slices are whole lots.
        for o in resting:
            assert o.price % self.tick == 0 and o.quantity % self.lot == 0 and o.quantity > 0
            assert o.visible % self.lot == 0 and 0 <= o.visible <= o.quantity
            # Hidden orders and midpoint pegs never display; everything else does.
            assert (o.visible == 0) == (o.type in (OrderType.HIDDEN, OrderType.PEG_MIDPOINT))
        # A waiting order is a stop, or a peg without a price; neither is displayed.
        for o in waiting:
            assert o.visible == 0 and o.position == -1
            assert (
                o.price == 0 if o.type in PEGS else o.type in (OrderType.STOP, OrderType.STOP_LIMIT)
            )
        # L1 agrees with L2.
        top = book.top()
        shown = [lv for lv in levels if lv.visible > 0]
        best_bid = next((lv for lv in shown if lv.side == Side.BUY), None)
        best_ask = next((lv for lv in shown if lv.side == Side.SELL), None)
        assert (top.bid, top.bid_quantity) == (
            (best_bid.price, best_bid.visible) if best_bid else (0, 0)
        )
        assert (top.ask, top.ask_quantity) == (
            (best_ask.price, best_ask.visible) if best_ask else (0, 0)
        )


@pytest.mark.parametrize("matching", list(Matching))
@pytest.mark.parametrize(("seed", "tick", "lot"), [(21, *CONFIGS[0]), (22, *CONFIGS[2])])
def test_the_market_simulator_invariants_hold_after_every_event(matching, seed, tick, lot):
    book = Book(tick, lot, matching)
    ledger = Ledger(tick, lot)

    def each(event, produced, _before):
        ledger.take(event, produced)
        ledger.check(book)

    run(book, Flow(seed, tick, lot), 2000, each)
    assert ledger.filled > 0 and ledger.cancelled > 0 and ledger.rejected > 0


def expected_fills(before, event, matching, lot):
    """The fills the configured rule implies, from the L3 view before the event.

    Valid only for streams without icebergs, hidden orders or stops, where
    every resting order is displayed in full and nothing triggers.
    """
    if event.kind == EventKind.SUBMIT:
        side, kind, limit, quantity = event.side, event.type, event.price, event.quantity
        if kind == OrderType.POST_ONLY:
            return []
    elif event.kind == EventKind.AMEND:
        order = next(o for o in before if o.order_id == event.order_id)
        if event.price == order.price:
            return []
        side, kind, limit, quantity = order.side, order.type, event.price, event.quantity
    else:
        return []

    def marketable(price):
        if kind == OrderType.MARKET:
            return True
        return price <= limit if side == Side.BUY else price >= limit

    levels = {}
    for o in before:  # L3 is in priority order: best level first, queue order within it
        if o.side != side and marketable(o.price):
            levels.setdefault(o.price, []).append(o)
    if kind == OrderType.FOK and sum(o.quantity for q in levels.values() for o in q) < quantity:
        return []
    fills = []
    for price, queue in levels.items():
        if quantity == 0:
            break
        offers = [o.quantity for o in queue]
        if matching == Matching.PRICE_TIME:
            shares = []
            for offer in offers:
                shares.append(min(offer, quantity - sum(shares)))
        elif quantity >= sum(offers):
            shares = offers
        else:
            x, total = quantity // lot, sum(offers) // lot
            shares = [x * (offer // lot) // total for offer in offers]
            leftover = x - sum(shares)
            shares = [(s + (1 if i < leftover else 0)) * lot for i, s in enumerate(shares)]
        fills += [(o.order_id, price, s) for o, s in zip(queue, shares, strict=True) if s]
        quantity -= sum(shares)
    return fills


@pytest.mark.parametrize("matching", list(Matching))
@pytest.mark.parametrize(("seed", "tick", "lot"), [(31, 1, 1), (32, 5, 10)])
def test_fills_follow_the_configured_allocation_rule(matching, seed, tick, lot):
    book = Book(tick, lot, matching)
    checked = 0

    def each(event, produced, before):
        nonlocal checked
        if any(r.kind == ReportKind.REJECTED for r in produced):
            assert not any(r.kind == ReportKind.FILL for r in produced)
            return
        actual = [
            (r.resting_order, r.price, r.quantity) for r in produced if r.kind == ReportKind.FILL
        ]
        assert actual == expected_fills(before, event, matching, lot), event
        checked += bool(actual)

    run(book, Flow(seed, tick, lot, PLAIN_TYPES), 2000, each)
    assert checked > 100


def test_pro_rata_differs_from_price_time_on_the_same_stream():
    # The configuration chooses the rule: one stream, two books, different fills.
    fills = {}
    for matching in Matching:
        _, reports = run(Book(1, 1, matching), Flow(5, 1, 1, PLAIN_TYPES), 600)
        fills[matching] = [
            (r.resting_order, r.quantity) for r in reports if r.kind == ReportKind.FILL
        ]
    assert fills[Matching.PRICE_TIME] != fills[Matching.PRO_RATA]


# ---------------------------------------------------------------------------
# The fill cap (rules version 2): no event makes more than MAX_FILLS fills


def capped_stream(lot):
    """Events that reach the cap by every path: a market sweep, released stops,
    a crossing amend, and a FOK that is killed by the bound or by quantity."""
    q = lot  # one lot
    return [
        submit(1, Side.SELL, OrderType.ICEBERG, 6000 * q, 100, display=q),  # 1
        submit(2, Side.SELL, OrderType.HIDDEN, 50 * q, 100),  # 2
        submit(3, Side.SELL, OrderType.ICEBERG, 6000 * q, 101, display=q),  # 3
        submit(1, Side.SELL, OrderType.LIMIT, 30 * q, 102),  # 4
        submit(4, Side.BUY, OrderType.STOP, 7 * q, stop_price=100),  # 5: waits
        submit(5, Side.BUY, OrderType.STOP_LIMIT, 9 * q, 101, 101),  # 6: waits
        submit(5, Side.BUY, OrderType.STOP_LIMIT, 9 * q, 99, 100),  # 7: waits
        # 6000 fills at 100, 1 on the hidden order, 3999 at 101: then the cap.
        # The stops at 100 and 101 trigger; the marketable ones are cancelled,
        # the stop-limit at 99 is not marketable and rests.
        submit(6, Side.BUY, OrderType.MARKET, 14000 * q),  # 8
        submit(6, Side.BUY, OrderType.FOK, 10001 * q, 101),  # 9: too little quantity
        submit(7, Side.SELL, OrderType.ICEBERG, 12000 * q, 98, display=q),  # 10: 1 fill at 99
        submit(8, Side.BUY, OrderType.LIMIT, 5 * q, 97),  # 11
        amend(11, 98, 12000 * q),  # 12: 10000 fills, then 2000 lots cancelled
        submit(8, Side.BUY, OrderType.FOK, 1991 * q, 98),  # 13: 1991 slices, fills
        submit(9, Side.SELL, OrderType.ICEBERG, 10001 * q, 103, display=q),  # 14
        submit(6, Side.BUY, OrderType.FOK, (10001 + 2001 + 30) * q, 103),  # 15: bound > cap
        submit(6, Side.BUY, OrderType.IOC, 3 * q, 103),  # 16: trades again
    ]


@pytest.mark.parametrize("matching", list(Matching))
@pytest.mark.parametrize("lot", [1, 10])
def test_the_fill_cap_agrees_with_the_reference_and_keeps_the_invariants(matching, lot):
    book, reference = Book(1, lot, matching), ReferenceBook(1, lot, matching)
    ledger = Ledger(1, lot)
    produced = []
    for event in capped_stream(lot):
        reports = book.apply(event)
        assert reports == reference.apply(event), event
        assert views(book) == views(reference), event
        ledger.take(event, reports)
        ledger.check(book)
        produced.append(reports)
    assert book.save() == reference.save()
    fills = [sum(r.kind == ReportKind.FILL for r in reports) for reports in produced]
    assert max(fills) == MAX_FILLS
    assert fills[7] == fills[11] == MAX_FILLS
    limited = [
        (r.order_id, r.quantity // lot)
        for reports in produced
        for r in reports
        if r.reason == Reason.FILL_LIMIT
    ]
    # The sweep's remainder, the two marketable stops, the amended bid's
    # remainder, and the FOK whose bound exceeds the cap.
    assert limited == [(8, 14000 - 6000 - 50 - 3999), (5, 7), (6, 9), (11, 2000), (15, 12032)]
    assert produced[8][-1].reason == Reason.FOK_UNFILLABLE
    assert fills[12] == 1991 and fills[15] == 3


# ---------------------------------------------------------------------------
# Pegged orders (rules version 3)

PEG_HEAVY = {
    OrderType.LIMIT: 30,
    OrderType.MARKET: 4,
    OrderType.IOC: 4,
    OrderType.HIDDEN: 4,
    OrderType.PEG_PRIMARY: 14,
    OrderType.PEG_MIDPOINT: 14,
}


@pytest.mark.parametrize("matching", list(Matching))
@pytest.mark.parametrize(("seed", "tick", "lot"), [(51, 1, 1), (52, 5, 10)])
def test_pegged_orders_keep_their_cap_never_display_and_reprice_deterministically(
    matching, seed, tick, lot
):
    book, reference = Book(tick, lot, matching), ReferenceBook(tick, lot, matching)
    ledger = Ledger(tick, lot)
    peg_fills = {OrderType.PEG_PRIMARY: 0, OrderType.PEG_MIDPOINT: 0}
    capped = 0

    def each(event, produced, _before):
        nonlocal capped
        assert produced == reference.apply(event), event
        assert views(book) == views(reference), event
        ledger.take(event, produced)
        ledger.check(book)
        types = {o.order_id: o.type for o in book.orders() + book.stops()}
        for r in produced:
            if r.kind == ReportKind.FILL:
                for oid in (r.order_id, r.resting_order):
                    if types.get(oid) in peg_fills:
                        peg_fills[types[oid]] += 1
                    capped += bool(ledger.caps.get(oid, (0, 0))[1])
        # A midpoint peg is never displayed: not in the public feed, L1 or L2.
        mids = {o.order_id for o in book.orders() if o.type == OrderType.PEG_MIDPOINT}
        assert not mids & {o.order_id for o in book.orders(public=True)}
        public = sum(level.visible for level in book.depth(public=True))
        shown = sum(o.visible for o in book.orders() if o.order_id not in mids)
        assert public == shown

    events, reports = run(book, Flow(seed, tick, lot, PEG_HEAVY), 2000, each)
    assert ledger.repriced > 200 and capped > 0
    assert all(count > 20 for count in peg_fills.values()), peg_fills
    # Re-pricing is part of the rules, not of the log: replaying the log gives
    # every report again, including every re-price, in the engine and the reference.
    log = book.save()
    assert log == reference.save()
    _, decoded = decode_log(log)
    again = Book(tick, lot, matching)
    assert [r for e in decoded for r in again.apply(e)] == reports
    assert views(Book.load(log)) == views(book)


def test_a_primary_peg_follows_the_reference_and_loses_priority_when_repriced():
    book, reference = Book(), ReferenceBook()
    steps = [
        submit(1, Side.BUY, OrderType.LIMIT, 10, 100),  # 1
        submit(2, Side.SELL, OrderType.LIMIT, 10, 105),  # 2
        submit(3, Side.BUY, OrderType.PEG_PRIMARY, 5),  # 3: pegs to 100, behind order 1
        submit(4, Side.BUY, OrderType.LIMIT, 10, 101),  # 4: re-prices the peg to 101
        cancel(4),  # 5: back to 100, now behind order 1 only by a new stamp
        submit(5, Side.BUY, OrderType.LIMIT, 10, 100),  # 6: joins behind the peg
        amend(3, 100, 5),  # 7: refused, a peg is not amendable
    ]
    reports = []
    for event in steps:
        produced = book.apply(event)
        assert produced == reference.apply(event)
        reports += produced
    repriced = [r for r in reports if r.kind == ReportKind.REPRICED]
    assert [(r.price, r.flags) for r in repriced] == [(100, 0), (101, 1), (100, 1)]
    queue = [o.order_id for o in book.orders() if o.side == Side.BUY]
    assert queue == [1, 3, 6]
    assert reports[-1].reason == Reason.NOT_AMENDABLE
    assert views(book) == views(reference)


# ---------------------------------------------------------------------------
# Replay from the saved log


@pytest.mark.parametrize("matching", list(Matching))
def test_a_book_rebuilt_from_its_log_is_identical(matching):
    tick, lot = 5, 10
    book = Book(tick, lot, matching)
    cuts = {1, 250, 777, 1499}
    at_cut = {}

    def each(event, produced, _before):
        if book.stats().events in cuts:
            at_cut[book.stats().events] = views(book)

    events, reports = run(book, Flow(41, tick, lot), 1500, each)
    log = book.save()

    # The bytes: header, then the events as applied (submits carry their ids).
    config, decoded = decode_log(log)
    assert log[:8] == LOG_MAGIC and len(log) == 48 + 80 * len(events)
    assert config == {
        "tick_size": tick,
        "lot_size": lot,
        "matching": matching,
        "self_trade": SelfTrade.NONE,
    }
    assert decoded == [
        e._replace(order_id=n) if e.kind == EventKind.SUBMIT else e for n, e in enumerate(events, 1)
    ]

    # One call from the bytes rebuilds the same book and the same log.
    rebuilt = Book.load(log)
    assert views(rebuilt) == views(book)
    assert rebuilt.save() == log

    # Applying the decoded events again gives every report again, in both implementations.
    again, reference = Book(tick, lot, matching), ReferenceBook(tick, lot, matching)
    replayed, oracle = [], []
    for event in decoded:
        replayed += again.apply(event)
        oracle += reference.apply(event)
    assert replayed == reports == oracle

    # A prefix of the log is the book as it stood at that event.
    for cut, state in at_cut.items():
        assert views(Book.load(encode_log(tick, lot, matching, decoded[:cut]))) == state


def test_a_log_is_refused_when_corrupt_or_written_under_other_rules():
    book = Book()
    book.submit(1, Side.BUY, OrderType.LIMIT, 10, 100)
    book.submit(2, Side.SELL, OrderType.LIMIT, 4, 100)
    log = bytearray(book.save())
    assert Book.load(bytes(log)).orders() == book.orders()

    def broken(offset, value):
        bad = bytearray(log)
        bad[offset] = value
        return bytes(bad)

    with pytest.raises(ValueError, match="rules"):
        Book.load(broken(12, RULES_VERSION + 1))
    for bad in [
        broken(0, ord("X")),  # magic
        broken(8, 9),  # format
        broken(40, 3),  # event count
        broken(48 + 24, 9),  # a submit's id
        bytes(log[:-1]),
        b"",
    ]:
        with pytest.raises(ValueError):
            Book.load(bad)
    for bad in [
        broken(0, ord("X")),
        broken(8, 9),
        broken(12, RULES_VERSION + 1),
        broken(12, 1),  # rules 1, M9's, had no fill cap
        broken(12, 2),  # rules 2 had no pegged orders
        broken(8, 1),  # format 1 had no peg offset
        broken(40, 3),
        bytes(log[:20]),
    ]:
        with pytest.raises(ValueError):
            decode_log(bad)
