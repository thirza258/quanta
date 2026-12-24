"""The discrete-event market simulation: seeded agents around one M9 order book,
with sessions, call auctions, price bands, volatility interruptions and halts,
fees, every order type the book has, and a scripted user (docs/MARKET_SIMULATOR.md).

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
from dataclasses import dataclass, field, replace

from quanta.core.cancel import checkpoint as safe_point
from quanta.domain.marketsim import agents as ag
from quanta.domain.marketsim import auction
from quanta.domain.marketsim.config import (
    MARKET_MODEL_VERSION,
    MAX_PRICE,
    MAX_QUANTITY,
    ORDER_TYPES,
    STREAM_VERSION,
    Code,
    SimulationConfig,
    UserSubmit,
    check_limits,
)
from quanta.engine import ABI_VERSION
from quanta.engine.orderbook import (
    MAX_PRICE as BOOK_MAX_PRICE,
)
from quanta.engine.orderbook import (
    RULES_VERSION,
    Book,
    EventKind,
    Matching,
    OrderType,
    Reason,
    ReportKind,
    SelfTrade,
    amend,
    cancel,
    submit,
)

PHASE, ARRIVAL, WAKE, SNAPSHOT = 0, 1, 2, 3
CHECKPOINT = 512  # queue items between safe points (a power of two)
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
    "buyer_fee",
    "seller_fee",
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
    "book_events",  # the book's event count: its L3 is the log's first book_events events
)
USER_EVENT_COLUMNS = ("time_ms", "ref", "event", "price", "quantity", "open", "reason")
TYPE_NAMES = {code: name for name, code in ORDER_TYPES.items()}
# A call auction takes priced resting orders and market orders; each is a limit at its price.
CALL_TYPES = (ag.LIMIT, ag.MARKET, ag.POST_ONLY, ag.ICEBERG, ag.HIDDEN)
# Orders that never take liquidity on arrival: the dynamic band does not apply to them.
NEVER_TAKE = (ag.POST_ONLY, *ag.STOPS, *ag.PEGS)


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
    stop_price: int = 0
    display: int = 0
    offset: int = 0  # a primary peg's offset, in ticks
    ref: str | None = None  # the scripted user's reference
    pegged: int = 0  # a pegged order's current price, 0 while it has none
    book_ids: list = field(default_factory=list)  # every id the book gave it
    notional: int = 0  # sum of price * quantity over its fills
    fees: int = 0
    charged: bool = False  # whether the per-order fee is paid
    amends: int = 0


class UserAccount:
    """The scripted user, where the simulation lists participants."""

    def __init__(self, index: int, spec, price_scale: int):
        self.index = index
        self.spec = spec
        self.capital = round(spec.capital * price_scale)

    @property
    def participant(self) -> int:
        return self.index + 1


def agent_seed(seed: int, index: int, explicit: int | None) -> int:
    """Each agent's stream depends on the run seed and its position, never on the others."""
    if explicit is not None:
        return explicit
    material = f"quanta-marketsim/{STREAM_VERSION}/{seed}/{index}".encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:8], "big")


def fee(notional: int, centi_bps: int) -> int:
    """A fee in price units: rounded up, in the exchange's favour; a rebate (negative)
    rounds toward zero. Exact integers: centi_bps is hundredths of a basis point."""
    return -(-(notional * centi_bps) // 1_000_000)


def canonical(document) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


class Simulation:
    def __init__(self, config: SimulationConfig, trace: bool = False):
        check_limits(config)
        self.config = config
        market, session = config.market, config.session
        self.tick, self.lot = market.tick_size, market.lot_size
        matching = Matching.PRO_RATA if market.matching == "pro_rata" else Matching.PRICE_TIME
        self.self_trade = SelfTrade[market.self_trade_prevention.upper()]
        self.book = Book(self.tick, self.lot, matching, self.self_trade)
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
        self.user = (
            UserAccount(len(self.agents), config.user, market.price_scale)
            if config.user is not None
            else None
        )
        # An external event stream trades as one more participant, after the user.
        self.external = (
            UserAccount(
                len(self.agents) + (self.user is not None), config.external, market.price_scale
            )
            if config.external is not None
            else None
        )
        self.external_quotes: dict[int, SimOrder] = {}
        self.external_counts = Counter()
        # Everyone with an account: the agents, then the scripted user, then the stream.
        self.participants = (
            self.agents
            + ([self.user] if self.user else [])
            + ([self.external] if self.external else [])
        )
        fees = market.fees
        self.maker_fee, self.taker_fee = round(fees.maker_bps * 100), round(fees.taker_bps * 100)
        self.order_fee = fees.per_order
        self.queue: list = []
        self.sequence = 0
        self.now = 0
        self.orders: dict[int, SimOrder] = {}
        self.by_book: dict[int, SimOrder] = {}
        self.call: dict[int, SimOrder] = {}
        self.refs: dict[str, SimOrder] = {}
        self.user_events: list[list] = []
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
        count = len(self.participants)
        self.rejections: list[Counter] = [Counter() for _ in range(count)]
        self.amend_refusals: list[Counter] = [Counter() for _ in range(count)]
        self.fee_totals = [0] * count
        self.live: list[list[int]] = [[] for _ in range(count)]
        self.known = [
            ([], [], [], [], []) for _ in range(count)
        ]  # times, position, cash net of fees, bought, sold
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
        if self.user is not None:
            for action in self.user.spec.orders:
                self.push(action.at_ms, ARRIVAL, "user", action)
        self.push(0, SNAPSHOT, "snapshot")
        if self.external is not None:
            for event in self.external.spec.events:
                self.push(event.at_ms, ARRIVAL, "external", event)
        handlers = {
            "uncross": self._on_uncross,
            "close": self._on_close,
            "auction": self._on_auction,
            "halt": self._on_halt,
            "reopen": self._on_reopen,
            "arrive": self._on_arrive,
            "user": self._on_user,
            "wake": self._on_wake,
            "snapshot": self._on_snapshot,
            "external": self._on_external,
        }
        steps = 0
        while self.queue:
            time, _, _, kind, payload = heapq.heappop(self.queue)
            self.now = time
            steps += 1
            if not steps & (CHECKPOINT - 1):
                # A safe point for a queued job: stop here when cancelled (core/cancel.py).
                safe_point(max(0, time) // 1000, self.end_ms // 1000, "session seconds")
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
        actions = agent.act(view)
        delay = agent.spec.reaction_delay_ms
        if self.trace is not None:
            self.trace.append((index, self.now, view, tuple(actions)))
        for action in actions:
            if isinstance(action, ag.Cancel):
                self.push(self.now + delay, ARRIVAL, "arrive", ("cancel", action.handle))
                continue
            if isinstance(action, ag.Amend):
                change = ("amend", action.handle, action.price, action.quantity)
                self.push(self.now + delay, ARRIVAL, "arrive", change)
                continue
            live = sum(1 for h in self.live[index] if self.orders[h].status in ("pending", "open"))
            if live >= agent.spec.max_open_orders:
                self.rejections[index][int(Code.OPEN_ORDER_LIMIT)] += 1
                continue
            handle = len(self.orders) + 1
            order = SimOrder(
                handle,
                index,
                action.side,
                action.type,
                action.price,
                action.quantity,
                self.now,
                stop_price=action.stop_price,
                display=action.display,
                offset=action.offset,
            )
            self.orders[handle] = order
            self.live[index].append(handle)
            self.push(self.now + delay, ARRIVAL, "arrive", ("submit", handle))
        wake = agent.next_wake(self.now)
        if wake is not None:
            self.push(wake, WAKE, "wake", index)

    def _on_user(self, action) -> None:
        """One instruction of the scripted user, at its time, with no delay."""
        if isinstance(action, UserSubmit):
            handle = len(self.orders) + 1
            order = SimOrder(
                handle,
                self.user.index,
                BUY if action.side == "buy" else SELL,
                ORDER_TYPES[action.type],
                action.price,
                action.quantity,
                self.now,
                stop_price=action.stop_price,
                display=action.display,
                offset=action.peg_offset_ticks,
                ref=action.ref,
            )
            self.orders[handle] = order
            self.refs[action.ref] = order
            self._on_arrive(("submit", handle))
            return
        order = self.refs[action.ref]
        if action.action == "amend":
            self._amend(order, action.price, action.quantity)
        elif order.status != "open":
            self._note(order, "cancel_rejected", order.price, 0, 0, Reason.ORDER_CLOSED)
        else:
            self._cancel(order)

    def _on_external(self, event) -> None:
        """One event of the external stream, at its time, with no delay: a trade is an
        IOC order at its price; a quote cancels the stream's resting bid and ask and
        rests the new ones."""
        index = self.external.index
        if event.kind == "trade":
            self.external_counts["trades"] += 1
            side = BUY if event.side == "buy" else SELL
            self._external_order(index, side, ag.IOC, event.price, event.quantity)
            return
        self.external_counts["quotes"] += 1
        for side, price, quantity in (
            (BUY, event.bid, event.bid_quantity),
            (SELL, event.ask, event.ask_quantity),
        ):
            resting = self.external_quotes.pop(side, None)
            if resting is not None:
                self._cancel(resting)
            if price and quantity:
                self.external_quotes[side] = self._external_order(
                    index, side, ag.LIMIT, price, quantity
                )

    def _external_order(self, index: int, side: int, kind: int, price: int, quantity: int):
        handle = len(self.orders) + 1
        order = SimOrder(handle, index, side, kind, price, quantity, self.now)
        self.orders[handle] = order
        self._on_arrive(("submit", handle))
        return order

    def external_result(self) -> dict:
        return {
            "name": self.external.spec.name,
            "label": self.external.spec.label,
            "agent": self.external.index,
            "participant": self.external.participant,
            "events": len(self.external.spec.events),
            "trades": self.external_counts["trades"],
            "quotes": self.external_counts["quotes"],
        }

    # ------------------------------------------------------------------ the exchange

    def _note(self, order: SimOrder, event: str, price, quantity, left, reason=0) -> None:
        """An entry in the scripted user's order-event tape."""
        if order.ref is not None:
            row = [self.now, order.ref, event, price, quantity, left, int(reason)]
            self.user_events.append(row)

    def _close(self, order: SimOrder, status: str, reason: int = 0) -> None:
        self._note(order, status, order.price, order.open or order.quantity, 0, reason)
        order.status, order.reason, order.closed_at, order.open = status, int(reason), self.now, 0

    def _reject(self, order: SimOrder, code: int) -> None:
        self.rejections[order.agent][int(code)] += 1
        order.open = 0
        self._close(order, "rejected", code)

    def _in_band(self, price: int) -> bool:
        bps = self.config.market.static_band_bps
        if bps is None or price == 0:
            return True
        band = self.static_ref * bps // 10_000
        return self.static_ref - band <= price <= self.static_ref + band

    def _call_reason(self, order: SimOrder) -> int:
        """The book's own checks, for an order that waits in a call instead of the book."""
        if not 1 <= order.quantity <= MAX_QUANTITY:
            return Reason.INVALID_QUANTITY
        if order.quantity % self.lot:
            return Reason.LOT_SIZE
        if order.type == ag.MARKET:
            if order.price != 0:
                return Reason.INVALID_PRICE
        else:
            if not 1 <= order.price <= BOOK_MAX_PRICE:
                return Reason.INVALID_PRICE
            if order.price % self.tick:
                return Reason.TICK_SIZE
        if order.stop_price:
            return Reason.INVALID_STOP_PRICE
        if order.type == ag.ICEBERG:
            if not 1 <= order.display <= order.quantity or order.display % self.lot:
                return Reason.INVALID_DISPLAY
        elif order.display:
            return Reason.INVALID_DISPLAY
        if order.offset:
            return Reason.INVALID_PEG_OFFSET
        return Reason.NONE

    def _join_call(self, order: SimOrder, refusal: int) -> None:
        """An arriving order joins the call, or is refused with `refusal` or the book's reason."""
        if order.type not in CALL_TYPES:
            return self._reject(order, refusal)
        reason = self._call_reason(order)
        if reason:
            return self._reject(order, reason)
        self.spend()
        if self.self_trade != SelfTrade.NONE and self._self_trade_in_call(order):
            return
        self._to_call(order, order.quantity)
        self._note(order, "accepted", order.price, order.quantity, order.quantity)
        self._record()

    def _self_trade_in_call(self, order: SimOrder) -> bool:
        """Self-trade prevention in a call: an arriving order meets every call order of
        its participant on the other side that it crosses (a market order crosses
        anything). True when the arriving order itself is cancelled.

        A call has no matching sequence, so the modes act on the whole set the arriving
        order meets: cancel-newest cancels the arriving order, cancel-oldest the orders
        it meets (in arrival order), cancel-both all of them. Orders moved into the call
        from the book never cross each other, because the book held no crossed orders."""
        own = [
            waiting
            for waiting in sorted(self.call.values(), key=lambda o: o.arrival)
            if waiting.agent == order.agent
            and waiting.side != order.side
            and self._call_cross(order, waiting)
        ]
        if not own:
            return False
        if self.self_trade != SelfTrade.CANCEL_NEWEST:
            for waiting in own:
                del self.call[waiting.handle]
                self._close(waiting, "cancelled", Reason.SELF_TRADE)
        if self.self_trade == SelfTrade.CANCEL_OLDEST:
            return False
        self._note(order, "accepted", order.price, order.quantity, order.quantity)
        self._close(order, "cancelled", Reason.SELF_TRADE)
        self._record()
        return True

    @staticmethod
    def _call_cross(a: SimOrder, b: SimOrder) -> bool:
        buy, sell = (a, b) if a.side == BUY else (b, a)
        if buy.type == ag.MARKET or sell.type == ag.MARKET:
            return True
        return buy.price >= sell.price

    def _on_arrive(self, payload) -> None:
        kind, handle = payload[0], payload[1]
        order = self.orders[handle]
        if kind == "cancel":
            self._cancel(order)
            return
        if kind == "amend":
            self._amend(order, payload[2], payload[3])
            return
        self.arrivals += 1
        order.arrival = self.arrivals
        if not 0 <= order.price <= MAX_PRICE or not 0 <= order.stop_price <= MAX_PRICE:
            return self._reject(order, Reason.INVALID_PRICE)  # a model quoting off the scale
        if self.phase == ag.CLOSED:
            return self._reject(order, Code.SESSION_CLOSED)
        if self.phase == ag.HALTED:
            return self._reject(order, Code.HALTED)
        if not self._in_band(order.price):
            return self._reject(order, Code.PRICE_BAND)
        if self.phase in ag.CALL_PHASES:
            return self._join_call(order, Code.NOT_IN_CALL)
        if self._breaches(order):
            self._interrupt()
            if order.type in (ag.IOC, ag.FOK):
                return self._reject(order, Code.VOLATILITY_INTERRUPTION)
            return self._join_call(order, Code.VOLATILITY_INTERRUPTION)
        self.spend()
        before = len(self.tape)
        self._book(
            submit(
                order.agent + 1,
                order.side,
                order.type,
                order.quantity,
                order.price,
                order.stop_price,
                order.display,
                order.offset,
            ),
            primary=order,
        )
        self._circuit_breaker(before)

    def _interrupt(self) -> None:
        """A volatility interruption: a call auction, uncrossed after volatility_auction_s."""
        self._enter(ag.AUCTION, "volatility")
        self.push(
            self.now + self.config.market.volatility_auction_s * 1000,
            PHASE,
            "uncross",
            ("volatility", self.epoch),
        )

    def _amend(self, order: SimOrder, price: int, quantity: int) -> None:
        """A new price and open quantity for a resting order; the book keeps or loses its
        priority. Refused when the order is closed, in a call, a halt or a closed market,
        or outside the static band; an amend that would trade outside the dynamic band
        interrupts trading, as an arriving order would, and is refused."""
        code = Reason.NONE
        if order.status != "open":
            code = Reason.ORDER_CLOSED
        elif self.phase == ag.CLOSED:
            code = Code.SESSION_CLOSED
        elif self.phase == ag.HALTED:
            code = Code.HALTED
        elif self.phase in ag.CALL_PHASES or order.venue == "call":
            code = Code.AMEND_IN_CALL
        elif not 0 <= price <= MAX_PRICE:
            code = Reason.INVALID_PRICE
        elif not self._in_band(price):
            code = Code.PRICE_BAND
        elif order.type not in NEVER_TAKE and self._breaches(
            replace(order, price=price, quantity=quantity)
        ):
            self._interrupt()
            code = Code.VOLATILITY_INTERRUPTION
        if code:
            self._refuse_amend(order, price, quantity, code)
            return
        self.spend()
        before = len(self.tape)
        self._book(amend(order.book_id, price, quantity), amended=order)
        self._circuit_breaker(before)

    def _refuse_amend(self, order: SimOrder, price: int, quantity: int, code: int) -> None:
        self.amend_refusals[order.agent][int(code)] += 1
        self._note(order, "amend_rejected", price, quantity, order.open, code)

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
            before = len(self.tape)
            self._book(cancel(order.book_id))
            # A cancel can move the pegs' reference, and a re-priced peg can trade.
            self._circuit_breaker(before)

    def _to_call(self, order: SimOrder, quantity: int) -> None:
        order.status, order.venue, order.open = "open", "call", quantity
        self.call[order.handle] = order

    def _book(
        self,
        event,
        primary: SimOrder | None = None,
        child: SimOrder | None = None,
        venue: str = "continuous",
        amended: SimOrder | None = None,
    ) -> list:
        mid_before = self.mid()
        first = len(self.tape)
        reports = self.book.apply(event)
        for r in reports:
            if r.kind == ReportKind.ACCEPTED:
                owner = child or primary
                self.by_book[r.order_id] = owner
                if primary is not None:
                    primary.book_id, primary.venue, primary.status = r.order_id, "book", "open"
                    primary.open = r.quantity
                    primary.book_ids.append(r.order_id)
                    self._note(primary, "accepted", r.price, r.quantity, r.remaining)
            elif r.kind == ReportKind.REJECTED:
                if event.kind == EventKind.SUBMIT and primary is not None:
                    self.rejections[primary.agent][int(r.reason)] += 1
                    self._close(primary, "rejected", r.reason)
                elif event.kind == EventKind.AMEND and amended is not None:
                    self._refuse_amend(amended, event.price, event.quantity, r.reason)
            elif r.kind == ReportKind.FILL:
                taker, maker = self.by_book[r.order_id], self.by_book[r.resting_order]
                buy, sell = (taker, maker) if r.side == BUY else (maker, taker)
                aggressor = r.side if venue == "continuous" else 0
                self._fill(buy, sell, r.price, r.quantity, aggressor, venue, mid_before)
            elif r.kind == ReportKind.CANCELLED:
                order = self.by_book[r.order_id]
                if not self.moving and order.status == "open":
                    self._close(order, "cancelled", r.reason)
            elif r.kind == ReportKind.AMENDED:
                order = self.by_book[r.order_id]
                filled = order.quantity - order.open
                order.price, order.open = r.price, r.remaining
                order.quantity = filled + r.remaining
                order.amends += 1
                self._note(order, "amended", r.price, r.remaining, r.remaining)
            elif r.kind == ReportKind.REPRICED:
                order = self.by_book[r.order_id]
                order.pegged = r.price
                self._note(order, "repriced", r.price, r.quantity, r.remaining)
            elif r.kind == ReportKind.TRIGGERED:
                self._note(self.by_book[r.order_id], "triggered", r.price, r.quantity, r.remaining)
        if len(self.tape) > first:
            after = self.mid()
            for row in self.tape[first:]:
                row[10] = after
        self._record()
        return reports

    def _charge(self, order: SimOrder, notional: int, rate: int) -> int:
        """The fee one side of a fill pays: the rate on the notional, plus the per-order
        fee on the order's first fill."""
        amount = fee(notional, rate)
        if not order.charged:
            order.charged = True
            amount += self.order_fee
        order.fees += amount
        self.fee_totals[order.agent] += amount
        return amount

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
        # The aggressor takes and the resting order makes; an auction print takes both ways.
        notional = price * quantity
        buy_rate = self.maker_fee if aggressor == SELL else self.taker_fee
        sell_rate = self.maker_fee if aggressor == BUY else self.taker_fee
        fees = (self._charge(buy, notional, buy_rate), self._charge(sell, notional, sell_rate))
        for order in (buy, sell):
            order.open -= quantity
            order.notional += notional
            order.fills.append((self.now, quantity))
            if order.open == 0:
                order.status, order.closed_at = "filled", self.now
            self._note(order, "fill", price, quantity, order.open)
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
                fees[0],
                fees[1],
            ]
        )
        for index, sign, paid in ((buy.agent, 1, fees[0]), (sell.agent, -1, fees[1])):
            times, position, cash, bought, sold = self.known[index]
            p, c, b, s = (position[-1], cash[-1], bought[-1], sold[-1]) if times else (0, 0, 0, 0)
            times.append(self.now)
            position.append(p + sign * quantity)
            cash.append(c - sign * price * quantity - paid)
            bought.append(b + (quantity if sign > 0 else 0))
            sold.append(s + (quantity if sign < 0 else 0))

    def _breaches(self, order: SimOrder) -> bool:
        """Whether the order would print outside the dynamic band around the last trade."""
        bps = self.config.market.volatility_band_bps
        if bps is None or order.type in NEVER_TAKE:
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
        leaving = self.phase == ag.CONTINUOUS and phase != ag.CONTINUOUS
        moving = phase in ag.CALL_PHASES and self.phase not in ag.CALL_PHASES
        self.phase = phase
        self.epoch += 1
        self.phases.append({"time_ms": self.now, "phase": phase, "cause": cause})
        if leaving:
            self._cancel_waiting(Code.CONTINUOUS_ONLY)
        if moving:
            self._move_to_call()
        if phase not in ag.CALL_PHASES:
            self.indicative = (0, 0)
        self._record()

    def _cancel_waiting(self, code: int) -> None:
        """Stops and pegged orders live only in continuous trading: when it stops, they are
        cancelled, before anything else leaves the book. Cancelling them moves neither the
        pegs' reference nor a trade, so nothing can trade while the rest is moved."""
        pegs = [o.order_id for o in self.book.orders() if o.type in ag.PEGS]
        waiting = [o.order_id for o in self.book.stops()]
        self.moving = True
        try:
            for order_id in sorted(pegs + waiting):
                order = self.by_book[order_id]
                self.spend()
                self._book(cancel(order_id))
                if order.status == "open":
                    self._close(order, "cancelled", code)
        finally:
            self.moving = False

    def _move_to_call(self) -> None:
        """Every resting order leaves the book for the call, keeping its arrival priority
        and the open quantity the book cancelled."""
        self.moving = True
        try:
            for resting in self.book.orders():
                order = self.by_book[resting.order_id]
                self.spend()
                reports = self._book(cancel(resting.order_id))
                for r in reports:
                    if r.kind == ReportKind.CANCELLED and r.order_id == resting.order_id:
                        self._to_call(order, r.quantity)
                        self._note(order, "moved_to_call", order.price, r.quantity, r.quantity)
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

    def _call_orders(self, orders: list[SimOrder]) -> list:
        return [
            auction.CallOrder(
                o.arrival, o.side, o.open, None if o.type == ag.MARKET else o.price, o.agent
            )
            for o in orders
        ]

    def _on_uncross(self, payload) -> None:
        kind, epoch = payload
        if epoch != self.epoch:
            return  # superseded: the closing call took over this auction
        orders = list(self.call.values())
        by_key = {o.arrival: o for o in orders}
        reference = self.last or self.static_ref
        result = auction.uncross(self._call_orders(orders), self.tick, reference)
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
            # The remainder goes back to the book as what it was; a triggered
            # stop-limit is a limit order by now.
            kind_back = OrderType.LIMIT if order.type == ag.STOP_LIMIT else order.type
            display = min(order.display, quantity) if kind_back == ag.ICEBERG else 0
            self.spend()
            printed = len(self.tape)
            self._book(
                submit(order.agent + 1, order.side, kind_back, quantity, order.price, 0, display),
                primary=order,
            )
            if len(self.tape) != printed:
                raise AssertionError("an auction residual crossed the book")
        self._enter(ag.CONTINUOUS, kind)

    def _close_market(self) -> None:
        self._cancel_waiting(Code.SESSION_CLOSED)
        self.moving = True
        try:
            for resting in self.book.orders():
                order = self.by_book[resting.order_id]
                self.spend()
                self._book(cancel(resting.order_id))
                if order.status == "open":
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
                self._call_orders(orders), self.tick, self.last or self.static_ref
            )
            self.indicative = (result.price or 0, result.volume)
            # What a call shows: priced orders, an iceberg's slice, never a hidden order.
            levels = {BUY: Counter(), SELL: Counter()}
            for o in orders:
                if o.type in (ag.MARKET, ag.HIDDEN):
                    continue
                shown = min(o.display, o.open) if o.type == ag.ICEBERG else o.open
                levels[o.side][o.price] += shown
            bids = sorted(levels[BUY].items(), key=lambda x: -x[0])[:depth]
            asks = sorted(levels[SELL].items())[:depth]
            self._record()
        else:
            bids, asks = [], []
            for level in self.book.depth():
                target = bids if level.side == BUY else asks
                if level.visible > 0 and len(target) < depth:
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
                self.book.stats().events,
            ]
        )
        following = self.now + self.config.output.snapshot_interval_ms
        if following <= self.end_ms and self.phase != ag.CLOSED:
            self.push(following, SNAPSHOT, "snapshot")

    # ------------------------------------------------------------------ the result

    @staticmethod
    def _kind(participant) -> str:
        return getattr(participant.spec, "kind", "user")

    def accounts(self) -> list[dict]:
        ledger = {a.participant: a for a in self.book.accounts()}
        mark = self.last or self.config.market.reference_price
        scale = self.config.market.price_scale
        out = []
        for agent in self.participants:
            row = ledger.get(agent.participant)
            position, cash = (row.position, row.cash) if row else (0, 0)
            bought, sold = (row.bought, row.sold) if row else (0, 0)
            fees = self.fee_totals[agent.index]
            gross = cash + position * mark
            pnl = gross - fees
            out.append(
                {
                    "agent": agent.index,
                    "name": agent.spec.name,
                    "kind": self._kind(agent),
                    "participant": agent.participant,
                    "capital": agent.capital,
                    "cash": cash,  # from trades alone; the fees are below
                    "position": position,
                    "bought": bought,
                    "sold": sold,
                    "mark": mark,
                    "fees": fees,
                    "pnl_before_fees": gross,
                    "pnl": pnl,
                    "equity": agent.capital + pnl,
                    "pnl_currency": pnl / scale,
                }
                # Only an agent with a loss limit reports one, so results without
                # limits keep their digests.
                | (
                    {"max_loss": agent.spec.max_loss, "stopped_out_ms": agent.stopped_at}
                    if getattr(agent.spec, "max_loss", None) is not None
                    else {}
                )
            )
        return out

    def order_summary(self) -> list[dict]:
        out = []
        for agent in self.participants:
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
            for code, n in self.amend_refusals[agent.index].items():
                reasons[f"amend_rejected:{code}"] += n
            out.append(
                {
                    "agent": agent.index,
                    "orders": len(mine),
                    "submitted": submitted,
                    "filled": filled,
                    "open": sum(o.open for o in mine if o.status == "open"),
                    "amends": sum(o.amends for o in mine),
                    "outcomes": dict(sorted(reasons.items())),
                }
            )
        return out

    def user_result(self) -> dict | None:
        """The scripted user's blotter and order-event tape."""
        if self.user is None:
            return None
        blotter = []
        for order in self.orders.values():
            if order.ref is None:
                continue
            filled = sum(q for _, q in order.fills)
            blotter.append(
                {
                    "ref": order.ref,
                    "submitted_ms": order.sent_at,
                    "side": "buy" if order.side == BUY else "sell",
                    "type": TYPE_NAMES.get(order.type, str(order.type)),
                    "quantity": order.quantity,
                    "price": order.price,
                    "stop_price": order.stop_price,
                    "display": order.display,
                    "peg_offset_ticks": order.offset,
                    "status": order.status,
                    "reason": order.reason,
                    "filled": filled,
                    "average_price": order.notional / filled if filled else None,
                    "fees": order.fees,
                    "open": order.open,
                    "amends": order.amends,
                    "order_id": order.book_id or None,
                    "order_ids": order.book_ids,
                }
            )
        return {
            "name": self.user.spec.name,
            "agent": self.user.index,
            "participant": self.user.participant,
            "orders": blotter,
            "events": {"columns": list(USER_EVENT_COLUMNS), "rows": self.user_events},
        }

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
            "user": self.user_result(),
            "book_log_sha256": hashlib.sha256(log).hexdigest(),
        }
        if self.external is not None:  # absent otherwise, so other results keep their digest
            document["external"] = self.external_result()
        document["result_sha256"] = hashlib.sha256(canonical(document)).hexdigest()
        self.book_log = log
        return document


def simulate(config: SimulationConfig, trace: bool = False) -> tuple[dict, Simulation]:
    simulation = Simulation(config, trace=trace)
    return simulation.run(), simulation
