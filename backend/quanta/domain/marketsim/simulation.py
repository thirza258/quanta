"""The discrete-event market simulation: seeded agents around one M9 order book,
with sessions, call auctions, price bands, volatility interruptions and halts
(docs/MARKET_SIMULATOR.md).

Orchestration is Python and matching is the C++ book: a submit costs about 8 µs
through ctypes, while an agent's decision costs more than that, so moving the
loop to C++ would not change what bounds a run. Every fill, auction prints
included, goes through the book, so `Book.accounts()` is the only cash and
inventory ledger and the book's log replays the whole run.

The event queue is ordered by (time, class, sequence): at one millisecond, session
changes come first, then orders reaching the exchange, then agent decisions, then
L2 snapshots; within a class, the order they were scheduled in. A decision at time
t sees market data at or before t - data_delay and acts at t + reaction_delay, so
no agent can see anything that has not happened yet.
"""

from __future__ import annotations

import bisect
import hashlib
import heapq
import json
import random
from collections import Counter
from dataclasses import dataclass, field

from quanta.domain.marketsim import agents as ag
from quanta.domain.marketsim import auction
from quanta.domain.marketsim.config import (
    MARKET_MODEL_VERSION,
    MAX_PRICE,
    Code,
    SimulationConfig,
    check_limits,
)
from quanta.engine import ABI_VERSION
from quanta.engine.orderbook import (
    RULES_VERSION,
    Book,
    EventKind,
    Matching,
    OrderType,
    Reason,
    ReportKind,
    cancel,
    submit,
)

PHASE, ARRIVAL, WAKE, SNAPSHOT = 0, 1, 2, 3
BEFORE = -(10**12)  # the time of the market record that precedes the simulation
BUY, SELL = ag.BUY, ag.SELL
TAPE_COLUMNS = (
    "time_ms",
    "price",
    "quantity",
    "buyer",
    "seller",
    "aggressor",
    "venue",
    "buy_order",
    "sell_order",
    "mid_before",
    "mid_after",
)
SNAPSHOT_COLUMNS = (
    "time_ms",
    "phase",
    "bids",
    "asks",
    "last",
    "mid",
    "indicative_price",
    "indicative_volume",
)


class Stop(Exception):
    """The event budget is spent."""


@dataclass
class SimOrder:
    handle: int
    agent: int
    side: int
    type: int
    price: int
    quantity: int
    sent_at: int
    arrival: int = 0  # exchange arrival number: time priority in a call auction
    open: int = 0
    status: str = "pending"  # pending, open, filled, cancelled, rejected
    reason: int = 0
    venue: str = ""  # book or call
    book_id: int = 0
    closed_at: int | None = None
    fills: list = field(default_factory=list)  # (time, quantity)


def agent_seed(seed: int, index: int, explicit: int | None) -> int:
    """Each agent's stream depends on the run seed and its position, never on the others."""
    if explicit is not None:
        return explicit
    material = f"quanta-marketsim/{MARKET_MODEL_VERSION}/{seed}/{index}".encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:8], "big")


def canonical(document) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


class Simulation:
    def __init__(self, config: SimulationConfig, trace: bool = False):
        check_limits(config)
        self.config = config
        market, session = config.market, config.session
        self.tick, self.lot = market.tick_size, market.lot_size
        matching = Matching.PRO_RATA if market.matching == "pro_rata" else Matching.PRICE_TIME
        self.book = Book(self.tick, self.lot, matching)
        self.open_ms = session.pre_open_s * 1000
        self.close_ms = self.open_ms + session.continuous_s * 1000
        self.end_ms = session.end_s * 1000
        self.env = ag.Env(
            self.tick, self.lot, market.price_scale, self.open_ms, self.close_ms, self.end_ms
        )
        self.agents = [
            ag.build(i, spec, self.env, random.Random(agent_seed(config.seed, i, spec.seed)))
            for i, spec in enumerate(config.agents)
        ]
        self.queue: list = []
        self.sequence = 0
        self.now = 0
        self.orders: dict[int, SimOrder] = {}
        self.by_book: dict[int, SimOrder] = {}
        self.call: dict[int, SimOrder] = {}
        self.arrivals = 0
        self.events = 0
        self.epoch = 0
        self.phase = ag.PRE_OPEN if session.pre_open_s > 0 else ag.CONTINUOUS
        self.static_ref = market.reference_price
        self.last = 0
        self.volume = 0
        self.indicative = (0, 0)
        self.circuit_used = False
        self.moving = False
        self.stopped = None
        self.tape: list[list] = []
        self.snapshots: list[list] = []
        self.phases = [{"time_ms": 0, "phase": self.phase, "cause": "session"}]
        self.auctions: list[dict] = []
        self.rejections: list[Counter] = [Counter() for _ in self.agents]
        self.live: list[list[int]] = [[] for _ in self.agents]
        self.known = [
            ([], [], [], [], []) for _ in self.agents
        ]  # times, position, cash, bought, sold
        self.history_t: list[int] = []
        self.history: list[tuple] = []
        self.trace = [] if trace else None
        self.arrival: dict[str, dict] = {}  # parent orders: time and true mid at the first decision
        self.now = BEFORE
        self._record()  # the state before the start, never overwritten
        self.now = 0

    # ------------------------------------------------------------------ the loop

    def push(self, time: int, klass: int, kind: str, payload=None) -> None:
        self.sequence += 1
        heapq.heappush(self.queue, (time, klass, self.sequence, kind, payload))

    def run(self) -> dict:
        session = self.config.session
        if session.pre_open_s > 0:
            self.push(self.open_ms, PHASE, "uncross", ("opening", self.epoch))
        self.push(self.close_ms, PHASE, "close")
        for item in session.auctions:
            if self.open_ms <= item.at_s * 1000 < self.close_ms:
                self.push(item.at_s * 1000, PHASE, "auction", item.call_s * 1000)
        for item in session.halts:
            if self.open_ms <= item.at_s * 1000 < self.close_ms:
                self.push(item.at_s * 1000, PHASE, "halt", item.duration_s * 1000)
        for agent in self.agents:
            wake = agent.first_wake()
            if wake is not None:
                self.push(wake, WAKE, "wake", agent.index)
        self.push(0, SNAPSHOT, "snapshot")
        handlers = {
            "uncross": self._on_uncross,
            "close": self._on_close,
            "auction": self._on_auction,
            "halt": self._on_halt,
            "reopen": self._on_reopen,
            "arrive": self._on_arrive,
            "wake": self._on_wake,
            "snapshot": self._on_snapshot,
        }
        while self.queue:
            time, _, _, kind, payload = heapq.heappop(self.queue)
            self.now = time
            try:
                handlers[kind](payload)
            except Stop:
                self.stopped = {
                    "code": int(Code.EVENT_LIMIT),
                    "reason": "EVENT_LIMIT",
                    "time_ms": time,
                    "detail": f"The event budget of {self.config.max_events} was spent.",
                }
                break
        return self.result()

    def spend(self) -> None:
        if self.events >= self.config.max_events:
            raise Stop
        self.events += 1

    # ------------------------------------------------------------------ market data

    def mid(self) -> float | None:
        top = self.book.top()
        return (top.bid + top.ask) / 2 if top.bid and top.ask else None

    def _record(self) -> None:
        top = self.book.top()
        entry = (
            self.phase,
            top.bid,
            top.bid_quantity,
            top.ask,
            top.ask_quantity,
            self.last,
            self.volume,
            self.indicative[0],
            self.static_ref,
        )
        if self.history_t and self.history_t[-1] == self.now:
            self.history[-1] = entry
        else:
            self.history_t.append(self.now)
            self.history.append(entry)

    def _view(self, index: int) -> ag.View:
        agent = self.agents[index]
        spec = agent.spec
        as_of = self.now - spec.data_delay_ms
        at = bisect.bisect_right(self.history_t, as_of) - 1
        seen = self.history_t[at]
        phase, bid, bid_qty, ask, ask_qty, last, volume, indicative, reference = self.history[at]
        if spec.information == "trades":
            bid = bid_qty = ask = ask_qty = indicative = 0
        depth = ()
        if spec.information == "l2":
            k = bisect.bisect_right(self.snapshots, as_of, key=lambda row: row[0]) - 1
            if k >= 0:
                row = self.snapshots[k]
                depth = tuple((BUY, p, q) for p, q in row[2]) + tuple(
                    (SELL, p, q) for p, q in row[3]
                )
        times, position, cash, bought, sold = self.known[index]
        n = bisect.bisect_right(times, as_of)
        own = []
        keep = []
        for handle in self.live[index]:
            order = self.orders[handle]
            if order.closed_at is not None and order.closed_at <= as_of:
                continue  # known closed: the agent forgets it
            keep.append(handle)
            filled = sum(q for t, q in order.fills if t <= as_of)
            own.append(
                ag.OwnOrder(
                    handle,
                    order.side,
                    order.type,
                    order.price,
                    order.quantity - filled,
                    order.sent_at,
                )
            )
        self.live[index] = keep
        return ag.View(
            time=self.now,
            as_of=as_of,
            seen=seen,
            phase=phase,
            reference=reference,
            last=last,
            volume=volume,
            bid=bid,
            bid_qty=bid_qty,
            ask=ask,
            ask_qty=ask_qty,
            indicative=indicative,
            depth=depth,
            position=position[n - 1] if n else 0,
            cash=cash[n - 1] if n else 0,
            bought=bought[n - 1] if n else 0,
            sold=sold[n - 1] if n else 0,
            orders=tuple(own),
        )

    # ------------------------------------------------------------------ agents

    def _on_wake(self, index: int) -> None:
        agent = self.agents[index]
        if isinstance(agent, ag.Parent) and str(index) not in self.arrival:
            mid = self.mid()
            self.arrival[str(index)] = {
                "time_ms": self.now,
                "mid": mid or self.last or self.static_ref,
            }
        view = self._view(index)
        actions = agent.decide(view)
        delay = agent.spec.reaction_delay_ms
        if self.trace is not None:
            self.trace.append((index, self.now, view, tuple(actions)))
        for action in actions:
            if isinstance(action, ag.Cancel):
                self.push(self.now + delay, ARRIVAL, "arrive", ("cancel", action.handle))
                continue
            live = sum(1 for h in self.live[index] if self.orders[h].status in ("pending", "open"))
            if live >= agent.spec.max_open_orders:
                self.rejections[index][int(Code.OPEN_ORDER_LIMIT)] += 1
                continue
            handle = len(self.orders) + 1
            order = SimOrder(
                handle, index, action.side, action.type, action.price, action.quantity, self.now
            )
            self.orders[handle] = order
            self.live[index].append(handle)
            self.push(self.now + delay, ARRIVAL, "arrive", ("submit", handle))
        wake = agent.next_wake(self.now)
        if wake is not None:
            self.push(wake, WAKE, "wake", index)

    # ------------------------------------------------------------------ the exchange

    def _close(self, order: SimOrder, status: str, reason: int = 0) -> None:
        order.status, order.reason, order.closed_at, order.open = status, int(reason), self.now, 0

    def _reject(self, order: SimOrder, code: int) -> None:
        self.rejections[order.agent][int(code)] += 1
        self._close(order, "rejected", code)

    def _in_band(self, price: int) -> bool:
        bps = self.config.market.static_band_bps
        if bps is None or price == 0:
            return True
        band = self.static_ref * bps // 10_000
        return self.static_ref - band <= price <= self.static_ref + band

    def _on_arrive(self, payload) -> None:
        kind, handle = payload
        order = self.orders[handle]
        if kind == "cancel":
            self._cancel(order)
            return
        self.arrivals += 1
        order.arrival = self.arrivals
        if not 0 <= order.price <= MAX_PRICE:
            return self._reject(order, Reason.INVALID_PRICE)  # a model quoting off the scale
        if self.phase == ag.CLOSED:
            return self._reject(order, Code.SESSION_CLOSED)
        if self.phase == ag.HALTED:
            return self._reject(order, Code.HALTED)
        if not self._in_band(order.price):
            return self._reject(order, Code.PRICE_BAND)
        if self.phase in ag.CALL_PHASES:
            if order.type not in (ag.LIMIT, ag.MARKET):
                return self._reject(order, Code.NOT_IN_CALL)
            self.spend()
            self._to_call(order, order.quantity)
            self._record()
            return
        if self._breaches(order):
            self._enter(ag.AUCTION, "volatility")
            self.push(
                self.now + self.config.market.volatility_auction_s * 1000,
                PHASE,
                "uncross",
                ("volatility", self.epoch),
            )
            if order.type == ag.IOC:
                return self._reject(order, Code.VOLATILITY_INTERRUPTION)
            self.spend()
            self._to_call(order, order.quantity)
            self._record()
            return
        self.spend()
        before = len(self.tape)
        self._book(
            submit(order.agent + 1, order.side, order.type, order.quantity, order.price),
            primary=order,
        )
        self._circuit_breaker(before)

    def _cancel(self, order: SimOrder) -> None:
        if order.status != "open":
            return  # filled, cancelled or rejected before the cancel arrived
        if order.venue == "call":
            self.spend()
            del self.call[order.handle]
            self._close(order, "cancelled", Reason.CANCEL_REQUESTED)
            self._record()
        else:
            self.spend()
            self._book(cancel(order.book_id))

    def _to_call(self, order: SimOrder, quantity: int) -> None:
        order.status, order.venue, order.open = "open", "call", quantity
        self.call[order.handle] = order

    def _book(
        self,
        event,
        primary: SimOrder | None = None,
        child: SimOrder | None = None,
        venue: str = "continuous",
    ) -> None:
        mid_before = self.mid()
        first = len(self.tape)
        for r in self.book.apply(event):
            if r.kind == ReportKind.ACCEPTED:
                owner = child or primary
                self.by_book[r.order_id] = owner
                if primary is not None:
                    primary.book_id, primary.venue, primary.status = r.order_id, "book", "open"
                    primary.open = r.quantity
            elif r.kind == ReportKind.REJECTED:
                if event.kind == EventKind.SUBMIT and primary is not None:
                    self.rejections[primary.agent][int(r.reason)] += 1
                    self._close(primary, "rejected", r.reason)
            elif r.kind == ReportKind.FILL:
                taker, maker = self.by_book[r.order_id], self.by_book[r.resting_order]
                buy, sell = (taker, maker) if r.side == BUY else (maker, taker)
                aggressor = r.side if venue == "continuous" else 0
                self._fill(buy, sell, r.price, r.quantity, aggressor, venue, mid_before)
            elif r.kind == ReportKind.CANCELLED:
                order = self.by_book[r.order_id]
                if not self.moving and order.status == "open":
                    self._close(order, "cancelled", r.reason)
        if len(self.tape) > first:
            after = self.mid()
            for row in self.tape[first:]:
                row[10] = after
        self._record()

    def _fill(
        self,
        buy: SimOrder,
        sell: SimOrder,
        price: int,
        quantity: int,
        aggressor: int,
        venue: str,
        mid_before: float | None,
    ) -> None:
        for order in (buy, sell):
            order.open -= quantity
            order.fills.append((self.now, quantity))
            if order.open == 0:
                order.status, order.closed_at = "filled", self.now
        self.last = price
        self.volume += quantity
        self.tape.append(
            [
                self.now,
                price,
                quantity,
                buy.agent,
                sell.agent,
                aggressor,
                venue,
                buy.handle,
                sell.handle,
                mid_before,
                None,
            ]
        )
        for index, sign in ((buy.agent, 1), (sell.agent, -1)):
            times, position, cash, bought, sold = self.known[index]
            p, c, b, s = (position[-1], cash[-1], bought[-1], sold[-1]) if times else (0, 0, 0, 0)
            times.append(self.now)
            position.append(p + sign * quantity)
            cash.append(c - sign * price * quantity)
            bought.append(b + (quantity if sign > 0 else 0))
            sold.append(s + (quantity if sign < 0 else 0))

    def _breaches(self, order: SimOrder) -> bool:
        """Whether the order would print outside the dynamic band around the last trade."""
        bps = self.config.market.volatility_band_bps
        if bps is None:
            return False
        top = self.book.top()
        best = top.ask if order.side == BUY else top.bid
        if not best:
            return False
        limit = order.price if order.type != ag.MARKET else None

        def reaches(price):
            if limit is None:
                return True
            return price <= limit if order.side == BUY else price >= limit

        if not reaches(best):
            return False
        worst, left = None, order.quantity
        for level in self.book.depth():
            if level.side == order.side:
                continue
            if not reaches(level.price):
                break
            worst, left = level.price, left - level.total
            if left <= 0:
                break
        reference = self.last or self.static_ref
        band = reference * bps // 10_000
        return worst is not None and abs(worst - reference) > band

    def _circuit_breaker(self, first: int) -> None:
        bps = self.config.market.circuit_breaker_bps
        if bps is None or self.circuit_used or len(self.tape) == first:
            return
        reference = self.config.market.reference_price
        band = reference * bps // 10_000
        if any(abs(row[1] - reference) > band for row in self.tape[first:]):
            self.circuit_used = True
            self._enter(ag.HALTED, "circuit_breaker")
            self.push(self.now + self.config.market.halt_s * 1000, PHASE, "reopen", self.epoch)

    # ------------------------------------------------------------------ sessions

    def _enter(self, phase: str, cause: str) -> None:
        moving = phase in ag.CALL_PHASES and self.phase not in ag.CALL_PHASES
        self.phase = phase
        self.epoch += 1
        self.phases.append({"time_ms": self.now, "phase": phase, "cause": cause})
        if moving:
            self._move_to_call()
        if phase not in ag.CALL_PHASES:
            self.indicative = (0, 0)
        self._record()

    def _move_to_call(self) -> None:
        """Every resting order leaves the book for the call, keeping its arrival priority."""
        self.moving = True
        try:
            for resting in self.book.orders():
                order = self.by_book[resting.order_id]
                self.spend()
                self._book(cancel(resting.order_id))
                self._to_call(order, resting.quantity)
        finally:
            self.moving = False

    def _on_close(self, _payload) -> None:
        if self.phase == ag.CLOSED:
            return
        closing = self.config.session.closing_auction_s
        if closing > 0:
            self._enter(ag.CLOSING_AUCTION, "session")
            self.push(self.end_ms, PHASE, "uncross", ("closing", self.epoch))
        else:
            self._close_market()

    def _on_auction(self, call_ms: int) -> None:
        if self.phase != ag.CONTINUOUS:
            return  # an on-demand auction only interrupts continuous trading
        self._enter(ag.AUCTION, "on_demand")
        self.push(self.now + call_ms, PHASE, "uncross", ("intraday", self.epoch))

    def _on_halt(self, duration_ms: int) -> None:
        if self.phase != ag.CONTINUOUS:
            return
        self._enter(ag.HALTED, "scheduled_halt")
        self.push(self.now + duration_ms, PHASE, "reopen", self.epoch)

    def _on_reopen(self, epoch: int) -> None:
        if epoch != self.epoch or self.phase != ag.HALTED:
            return
        self._enter(ag.AUCTION, "reopening")
        self.push(
            self.now + self.config.market.reopen_auction_s * 1000,
            PHASE,
            "uncross",
            ("reopening", self.epoch),
        )

    def _on_uncross(self, payload) -> None:
        kind, epoch = payload
        if epoch != self.epoch:
            return  # superseded: the closing call took over this auction
        orders = list(self.call.values())
        by_key = {o.arrival: o for o in orders}
        reference = self.last or self.static_ref
        result = auction.uncross(
            [
                auction.CallOrder(
                    o.arrival, o.side, o.open, o.price if o.type == ag.LIMIT else None, o.agent
                )
                for o in orders
            ],
            self.tick,
            reference,
        )
        self.auctions.append(
            {
                "time_ms": self.now,
                "kind": kind,
                "price": result.price,
                "volume": result.volume,
                "imbalance": result.imbalance,
                "rule": result.rule or None,
                "reference": reference,
                "orders": len(orders),
            }
        )
        self.call = {}
        if result.price is not None:
            for buy_key, sell_key, quantity in result.pairs:
                buy, sell = by_key[buy_key], by_key[sell_key]
                self.spend()
                self._book(
                    submit(buy.agent + 1, BUY, OrderType.LIMIT, quantity, result.price),
                    child=buy,
                    venue=kind,
                )
                self.spend()
                self._book(
                    submit(sell.agent + 1, SELL, OrderType.LIMIT, quantity, result.price),
                    child=sell,
                    venue=kind,
                )
            self.static_ref = result.price
        if kind == "closing":
            for key, _ in result.residual:
                self._close(by_key[key], "cancelled", Code.SESSION_CLOSED)
            self._close_market()
            return
        for key, quantity in result.residual:
            order = by_key[key]
            if order.type == ag.MARKET:
                self._close(order, "cancelled", Code.AUCTION_UNFILLED)
                continue
            self.spend()
            printed = len(self.tape)
            self._book(
                submit(order.agent + 1, order.side, OrderType.LIMIT, quantity, order.price),
                primary=order,
            )
            if len(self.tape) != printed:
                raise AssertionError("an auction residual crossed the book")
        self._enter(ag.CONTINUOUS, kind)

    def _close_market(self) -> None:
        self.moving = True
        try:
            for resting in self.book.orders():
                order = self.by_book[resting.order_id]
                self.spend()
                self._book(cancel(resting.order_id))
                self._close(order, "cancelled", Code.SESSION_CLOSED)
        finally:
            self.moving = False
        for order in self.call.values():
            self._close(order, "cancelled", Code.SESSION_CLOSED)
        self.call = {}
        self._enter(ag.CLOSED, "session")

    # ------------------------------------------------------------------ snapshots

    def _on_snapshot(self, _payload) -> None:
        depth = self.config.output.snapshot_depth
        if self.phase in ag.CALL_PHASES:
            orders = list(self.call.values())
            result = auction.uncross(
                [
                    auction.CallOrder(
                        o.arrival, o.side, o.open, o.price if o.type == ag.LIMIT else None, o.agent
                    )
                    for o in orders
                ],
                self.tick,
                self.last or self.static_ref,
            )
            self.indicative = (result.price or 0, result.volume)
            levels = {BUY: Counter(), SELL: Counter()}
            for o in orders:
                if o.type == ag.LIMIT:
                    levels[o.side][o.price] += o.open
            bids = sorted(levels[BUY].items(), key=lambda x: -x[0])[:depth]
            asks = sorted(levels[SELL].items())[:depth]
            self._record()
        else:
            bids, asks = [], []
            for level in self.book.depth():
                target = bids if level.side == BUY else asks
                if len(target) < depth:
                    target.append((level.price, level.visible))
        self.snapshots.append(
            [
                self.now,
                self.phase,
                [list(x) for x in bids],
                [list(x) for x in asks],
                self.last,
                self.mid(),
                self.indicative[0] or None,
                self.indicative[1] if self.indicative[0] else None,
            ]
        )
        following = self.now + self.config.output.snapshot_interval_ms
        if following <= self.end_ms and self.phase != ag.CLOSED:
            self.push(following, SNAPSHOT, "snapshot")

    # ------------------------------------------------------------------ the result

    def accounts(self) -> list[dict]:
        ledger = {a.participant: a for a in self.book.accounts()}
        mark = self.last or self.config.market.reference_price
        scale = self.config.market.price_scale
        out = []
        for agent in self.agents:
            row = ledger.get(agent.participant)
            position, cash = (row.position, row.cash) if row else (0, 0)
            bought, sold = (row.bought, row.sold) if row else (0, 0)
            pnl = cash + position * mark
            out.append(
                {
                    "agent": agent.index,
                    "name": agent.spec.name,
                    "kind": agent.spec.kind,
                    "participant": agent.participant,
                    "capital": agent.capital,
                    "cash": cash,
                    "position": position,
                    "bought": bought,
                    "sold": sold,
                    "mark": mark,
                    "pnl": pnl,
                    "equity": agent.capital + pnl,
                    "pnl_currency": pnl / scale,
                }
            )
        return out

    def order_summary(self) -> list[dict]:
        out = []
        for agent in self.agents:
            mine = [o for o in self.orders.values() if o.agent == agent.index]
            submitted = sum(o.quantity for o in mine)
            filled = sum(q for o in mine for _, q in o.fills)
            reasons = Counter()
            for o in mine:
                if o.status in ("cancelled", "rejected"):
                    reasons[f"{o.status}:{o.reason}"] += 1
            for code, n in self.rejections[agent.index].items():
                if code == int(Code.OPEN_ORDER_LIMIT):
                    reasons[f"refused:{code}"] += n
            out.append(
                {
                    "agent": agent.index,
                    "orders": len(mine),
                    "submitted": submitted,
                    "filled": filled,
                    "open": sum(o.open for o in mine if o.status == "open"),
                    "outcomes": dict(sorted(reasons.items())),
                }
            )
        return out

    def result(self) -> dict:
        log = self.book.save()
        document = {
            "market_model_version": MARKET_MODEL_VERSION,
            "book_rules_version": RULES_VERSION,
            "engine_abi": ABI_VERSION,
            "seed": self.config.seed,
            "stopped": self.stopped,
            "events": self.events,
            "book_events": self.book.stats().events,
            "phases": self.phases,
            "auctions": self.auctions,
            "arrivals": self.arrival,
            "tape": {"columns": list(TAPE_COLUMNS), "rows": self.tape},
            "snapshots": {"columns": list(SNAPSHOT_COLUMNS), "rows": self.snapshots},
            "orders": self.order_summary(),
            "accounts": self.accounts(),
            "book_log_sha256": hashlib.sha256(log).hexdigest(),
        }
        document["result_sha256"] = hashlib.sha256(canonical(document)).hexdigest()
        self.book_log = log
        return document


def simulate(config: SimulationConfig, trace: bool = False) -> tuple[dict, Simulation]:
    simulation = Simulation(config, trace=trace)
    return simulation.run(), simulation
