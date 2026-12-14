"""A pure-Python limit order book, the oracle the C++ book is held to.

It implements docs/ORDER_BOOK.md without looking at backend/engine/src/orderbook.cpp
and without its data structures, pegged orders included. There are no price levels or queues here: one
dict holds every resting order, and whenever priority matters the orders are
filtered and sorted afresh. That is slow and deliberately plain, so a
disagreement with the engine points at a rule rather than at shared
bookkeeping. It shares only the record types and constants of
quanta.engine.orderbook, which mirror the C header.

If the two disagree, docs/ORDER_BOOK.md decides which is wrong.
"""

from quanta.engine.orderbook import (
    MAX_FILLS,
    MAX_PEG_OFFSET,
    MAX_PRICE,
    MAX_QUANTITY,
    PRIORITY_LOST,
    Account,
    Event,
    EventKind,
    Level,
    Matching,
    Order,
    OrderType,
    Reason,
    ReportKind,
    SelfTrade,
    Side,
    Stats,
    Top,
    check_config,
    encode_log,
)
from quanta.engine.orderbook import Report as _Report

INT64 = (-(2**63), 2**63 - 1)
STOPS = (OrderType.STOP, OrderType.STOP_LIMIT)
ANY_PRICE = (OrderType.MARKET, OrderType.STOP)
PEGS = (OrderType.PEG_PRIMARY, OrderType.PEG_MIDPOINT)


class _Order:
    __slots__ = (
        "id",
        "participant",
        "side",
        "type",
        "price",
        "stop_price",
        "display",
        "open",
        "visible",
        "filled",
        "stamp",
        "waiting",
        "cap",
        "offset",
    )

    def __init__(self, oid, event):
        self.id = oid
        self.participant = event.participant
        self.side = event.side
        self.type = event.type
        self.price = 0 if event.type in PEGS else event.price
        self.stop_price = event.stop_price
        self.display = event.display
        self.open = event.quantity
        self.visible = 0
        self.filled = 0
        self.stamp = 0
        self.waiting = False
        self.cap = event.price if event.type in PEGS else 0
        self.offset = event.peg_offset

    @property
    def hidden(self):
        return self.type in (OrderType.HIDDEN, OrderType.PEG_MIDPOINT)


def _int64(value):
    if not INT64[0] <= value <= INT64[1]:
        raise OverflowError("participant cash left int64")
    return value


class ReferenceBook:
    def __init__(
        self, tick_size=1, lot_size=1, matching=Matching.PRICE_TIME, self_trade=SelfTrade.NONE
    ):
        check_config(tick_size, lot_size, matching, self_trade)
        self.tick = tick_size
        self.lot = lot_size
        self.matching = int(matching)
        self.self_trade = int(self_trade)
        self.self_stopped = False  # self-trade prevention stopped the current aggressor
        self.log = []
        self.live = {}  # every open order, resting or waiting, by id
        self.resting = {}  # the orders in the book, by id
        self.ledger = {}  # participant -> [position, cash, bought, sold]
        self.stamps = 0
        self.report_count = 0
        self.last = (0, 0)
        self.marked = set()  # stops triggered, not yet released
        self.out = []
        self.fills = 0  # fills made by the current event, for the fill cap
        self.pegs = set()  # live pegged orders
        self.parked = set()  # pegged orders without a price
        self.reference = (0, 0)  # the reference the pegs were last priced against

    # ------------------------------------------------------------------ events

    def apply(self, event):
        event = Event(*event)
        number = len(self.log) + 1
        if event.kind == EventKind.SUBMIT:
            event = event._replace(order_id=number)
        self.log.append(event)
        self.out = []
        self.fills = 0
        if event.kind == EventKind.SUBMIT:
            self._submit(event)
        elif event.kind == EventKind.AMEND:
            self._amend(event)
        elif event.kind == EventKind.CANCEL:
            self._cancel(event)
        else:
            self._report(ReportKind.REJECTED, reason=Reason.INVALID_EVENT)
        self._reprice()
        return list(self.out)

    def _report(
        self,
        kind,
        reason=0,
        flags=0,
        order=0,
        participant=0,
        side=0,
        price=0,
        qty=0,
        left=0,
        maker=None,
    ):
        self.report_count += 1
        resting = (maker.id, maker.participant, maker.open) if maker else (0, 0, 0)
        self.out.append(
            _Report(
                self.report_count,
                len(self.log),
                int(kind),
                int(reason),
                side,
                flags,
                order,
                participant,
                price,
                qty,
                left,
                *resting,
            )
        )

    def _submit_reason(self, e):
        if e.side not in (Side.BUY, Side.SELL):
            return Reason.INVALID_SIDE
        if not OrderType.MARKET <= e.type <= OrderType.PEG_MIDPOINT:
            return Reason.INVALID_TYPE
        if e.participant < 0:
            return Reason.INVALID_PARTICIPANT
        if not 1 <= e.quantity <= MAX_QUANTITY:
            return Reason.INVALID_QUANTITY
        if e.quantity % self.lot:
            return Reason.LOT_SIZE
        if e.type in ANY_PRICE:
            if e.price != 0:
                return Reason.INVALID_PRICE
        elif e.type in PEGS and e.price == 0:
            pass  # a peg without a cap
        else:
            if not 1 <= e.price <= MAX_PRICE:
                return Reason.INVALID_PRICE
            if e.price % self.tick:
                return Reason.TICK_SIZE
        if e.type in STOPS:
            if not 1 <= e.stop_price <= MAX_PRICE:
                return Reason.INVALID_STOP_PRICE
            if e.stop_price % self.tick:
                return Reason.STOP_TICK_SIZE
        elif e.stop_price != 0:
            return Reason.INVALID_STOP_PRICE
        if e.type == OrderType.ICEBERG:
            if not 1 <= e.display <= e.quantity or e.display % self.lot:
                return Reason.INVALID_DISPLAY
        elif e.display != 0:
            return Reason.INVALID_DISPLAY
        if e.type == OrderType.PEG_PRIMARY:
            if not -MAX_PEG_OFFSET <= e.peg_offset <= MAX_PEG_OFFSET:
                return Reason.INVALID_PEG_OFFSET
        elif e.peg_offset != 0:
            return Reason.INVALID_PEG_OFFSET
        if e.type == OrderType.POST_ONLY and self._crosses(e.side, e.price):
            return Reason.POST_ONLY_WOULD_CROSS
        return Reason.NONE

    def _submit(self, e):
        oid = e.order_id
        reason = self._submit_reason(e)
        if reason:
            self._report(
                ReportKind.REJECTED, reason, 0, oid, e.participant, e.side, e.price, e.quantity, 0
            )
            return
        order = _Order(oid, e)
        self.live[oid] = order
        self._report(
            ReportKind.ACCEPTED, 0, 0, oid, e.participant, e.side, e.price, e.quantity, e.quantity
        )
        if order.type in STOPS:
            order.waiting = True
            if self.last[0] and self._through(order, self.last[0], self.last[0]):
                self.marked.add(oid)
        elif (
            order.type == OrderType.FOK
            and self.self_trade != SelfTrade.NONE
            and any(
                o.participant == order.participant
                for o in self._others(order.side)
                if self._acceptable(order.side, order.type, order.price, o.price)
            )
        ):
            self._report(
                ReportKind.CANCELLED,
                Reason.SELF_TRADE,
                0,
                oid,
                order.participant,
                order.side,
                order.price,
                order.open,
                0,
            )
            del self.live[oid]
        elif order.type == OrderType.FOK and self._available(order) < order.open:
            self._report(
                ReportKind.CANCELLED,
                Reason.FOK_UNFILLABLE,
                0,
                oid,
                order.participant,
                order.side,
                order.price,
                order.open,
                0,
            )
            del self.live[oid]
        elif order.type == OrderType.FOK and self._fill_bound(order) > MAX_FILLS - self.fills:
            self._report(
                ReportKind.CANCELLED,
                Reason.FILL_LIMIT,
                0,
                oid,
                order.participant,
                order.side,
                order.price,
                order.open,
                0,
            )
            del self.live[oid]
        elif order.type in PEGS:
            self.pegs.add(oid)
            order.price = self._peg_price(order, *self._reference())
            self._report(
                ReportKind.REPRICED,
                0,
                0,
                oid,
                order.participant,
                order.side,
                order.price,
                order.open,
                order.open,
            )
            if order.price:
                self._aggress(order)
            else:
                self.parked.add(oid)
        else:
            self._aggress(order)
        self._release()

    def _known(self, oid):
        return 1 <= oid <= len(self.log) and self.log[oid - 1].kind == EventKind.SUBMIT

    def _amend_reason(self, e):
        if not self._known(e.order_id):
            return Reason.UNKNOWN_ORDER
        order = self.live.get(e.order_id)
        if order is None:
            return Reason.ORDER_CLOSED
        if order.waiting or order.type in PEGS:
            return Reason.NOT_AMENDABLE
        if not 1 <= e.quantity <= MAX_QUANTITY:
            return Reason.INVALID_QUANTITY
        if e.quantity % self.lot:
            return Reason.LOT_SIZE
        if not 1 <= e.price <= MAX_PRICE:
            return Reason.INVALID_PRICE
        if e.price % self.tick:
            return Reason.TICK_SIZE
        if order.type == OrderType.POST_ONLY and self._crosses(order.side, e.price):
            return Reason.POST_ONLY_WOULD_CROSS
        return Reason.NONE

    def _amend(self, e):
        reason = self._amend_reason(e)
        order = self.live.get(e.order_id)
        if reason:
            who = (order.participant, order.side, order.open) if order else (0, 0, 0)
            self._report(
                ReportKind.REJECTED,
                reason,
                0,
                e.order_id,
                who[0],
                who[1],
                e.price,
                e.quantity,
                who[2],
            )
            return
        before = order.open
        if e.price == order.price and e.quantity <= before:
            order.open = e.quantity
            order.visible = min(order.visible, order.open)
            self._report(
                ReportKind.AMENDED,
                0,
                0,
                order.id,
                order.participant,
                order.side,
                order.price,
                before,
                order.open,
            )
            return
        del self.resting[order.id]
        order.price, order.open = e.price, e.quantity
        self._report(
            ReportKind.AMENDED,
            0,
            PRIORITY_LOST,
            order.id,
            order.participant,
            order.side,
            order.price,
            before,
            order.open,
        )
        self._aggress(order)
        self._release()

    def _cancel(self, e):
        if not self._known(e.order_id):
            self._report(ReportKind.REJECTED, Reason.UNKNOWN_ORDER, 0, e.order_id)
            return
        order = self.live.get(e.order_id)
        if order is None:
            self._report(ReportKind.REJECTED, Reason.ORDER_CLOSED, 0, e.order_id)
            return
        self._report(
            ReportKind.CANCELLED,
            Reason.CANCEL_REQUESTED,
            0,
            order.id,
            order.participant,
            order.side,
            order.price,
            order.open,
            0,
        )
        self._forget(order)

    # ---------------------------------------------------------------- matching

    @staticmethod
    def _acceptable(side, order_type, limit, price):
        if order_type in ANY_PRICE:
            return True
        return price <= limit if side == Side.BUY else price >= limit

    def _others(self, side):
        return [o for o in self.resting.values() if o.side != side]

    def _best_price(self, side):
        """The best price on `side`, hidden orders included, or None."""
        prices = [o.price for o in self.resting.values() if o.side == side]
        if not prices:
            return None
        return max(prices) if side == Side.BUY else min(prices)

    def _crosses(self, side, price):
        best = self._best_price(Side.SELL if side == Side.BUY else Side.BUY)
        return best is not None and self._acceptable(side, OrderType.LIMIT, price, best)

    def _available(self, order):
        return sum(
            o.open
            for o in self._others(order.side)
            if self._acceptable(order.side, order.type, order.price, o.price)
        )

    def _fill_bound(self, order):
        """At most how many fills a FOK can make: one per resting order and one per
        iceberg slice, over whole price levels from the best until they cover the
        order; never more than its lots, as every fill is at least a lot."""
        prices = sorted(
            {o.price for o in self._others(order.side)},
            reverse=order.side == Side.SELL,
        )
        covered = slices = 0
        for price in prices:
            if not self._acceptable(order.side, order.type, order.price, price):
                break
            for o in self._others(order.side):
                if o.price != price:
                    continue
                covered += o.open
                reserve = o.open - o.visible
                if o.type == OrderType.ICEBERG and reserve > 0:
                    slices += 1 + -(-reserve // o.display)
                else:
                    slices += 1
            if covered >= order.open:
                break
        return min(slices, order.open // self.lot)

    def _tier(self, side, price, hidden):
        """Orders resting at one price and tier, in priority order."""
        tier = [
            o
            for o in self.resting.values()
            if o.side == side and o.price == price and o.hidden == hidden
        ]
        return sorted(tier, key=lambda o: o.stamp)

    def _aggress(self, taker):
        """One matching run, then the remainder's fate, then stop marking."""
        printed = []
        other = Side.SELL if taker.side == Side.BUY else Side.BUY
        capped = False
        self.self_stopped = False
        while taker.open > 0 and not capped and not self.self_stopped:
            price = self._best_price(other)
            if price is None or not self._acceptable(taker.side, taker.type, taker.price, price):
                break
            for hidden in (False, True):
                if taker.open == 0 or self.self_stopped:
                    break
                if self.matching == Matching.PRICE_TIME:
                    capped = not self._time_priority(taker, other, price, hidden, printed)
                else:
                    capped = not self._pro_rata(taker, other, price, hidden, printed)
                if capped:
                    break
        if printed:
            low, high = min(printed), max(printed)
            for oid in sorted(self.live):
                order = self.live[oid]
                if order.waiting and oid not in self.marked and self._through(order, low, high):
                    self.marked.add(oid)
        self._remainder(taker, capped)

    def _offer(self, order, hidden):
        return order.open if hidden else order.visible

    def _time_priority(self, taker, side, price, hidden, printed):
        """False when the fill cap stopped the aggressor."""
        while taker.open > 0:
            tier = self._tier(side, price, hidden)
            if not tier:
                return True
            if self.fills == MAX_FILLS:
                return False
            first = tier[0]
            if self.self_trade and first.participant == taker.participant:
                if self.self_trade != SelfTrade.CANCEL_NEWEST:
                    self._cancel_self(first)
                if self.self_trade != SelfTrade.CANCEL_OLDEST:
                    self.self_stopped = True
                    return True
                continue
            self._trade(
                taker, first, min(taker.open, self._offer(first, hidden)), price, hidden, printed
            )
            self._settle(first, hidden)
        return True

    def _pro_rata(self, taker, side, price, hidden, printed):
        if self.self_trade:
            # Once, on entering the tier: every own order in it, in priority order.
            own = [o for o in self._tier(side, price, hidden) if o.participant == taker.participant]
            if own:
                if self.self_trade != SelfTrade.CANCEL_NEWEST:
                    for order in own:
                        self._cancel_self(order)
                if self.self_trade != SelfTrade.CANCEL_OLDEST:
                    self.self_stopped = True
                    return True
        while taker.open > 0:
            tier = self._tier(side, price, hidden)
            if not tier:
                return True
            offers = [self._offer(o, hidden) for o in tier]
            if taker.open >= sum(offers):
                shares = offers
            else:
                lots, level_lots = taker.open // self.lot, sum(offers) // self.lot
                shares = [lots * (offer // self.lot) // level_lots for offer in offers]
                for i in range(lots - sum(shares)):
                    shares[i] += 1
                shares = [share * self.lot for share in shares]
            if self.fills + sum(1 for share in shares if share) > MAX_FILLS:
                return False  # a round is all or nothing
            for order, share in zip(tier, shares, strict=True):
                if share:
                    self._trade(taker, order, share, price, hidden, printed)
            for order, share in zip(tier, shares, strict=True):
                if share:
                    self._settle(order, hidden)
        return True

    def _trade(self, taker, maker, qty, price, hidden, printed):
        assert 0 < qty <= min(taker.open, maker.open)
        self.fills += 1
        taker.open -= qty
        taker.filled += qty
        maker.open -= qty
        maker.filled += qty
        if not hidden:
            maker.visible -= qty
        buyer, seller = (taker, maker) if taker.side == Side.BUY else (maker, taker)
        for who, sign in ((buyer, 1), (seller, -1)):
            row = self.ledger.setdefault(who.participant, [0, 0, 0, 0])
            row[0] = _int64(row[0] + sign * qty)
            row[1] = _int64(row[1] - sign * price * qty)
            row[2 if sign > 0 else 3] += qty
        self.last = (price, qty)
        printed.append(price)
        self._report(
            ReportKind.FILL,
            0,
            0,
            taker.id,
            taker.participant,
            taker.side,
            price,
            qty,
            taker.open,
            maker,
        )

    def _settle(self, maker, hidden):
        """After a fill: a finished order leaves; an exhausted iceberg slice reloads at the back."""
        if maker.open == 0:
            self._forget(maker)
        elif not hidden and maker.visible == 0:
            maker.visible = min(maker.display, maker.open)
            maker.stamp = self._stamp()
            self._report(
                ReportKind.REPLENISHED,
                0,
                PRIORITY_LOST,
                maker.id,
                maker.participant,
                maker.side,
                maker.price,
                maker.visible,
                maker.open,
            )

    def _remainder(self, order, capped):
        if order.open == 0:
            self._forget(order)
            return
        assert order.type != OrderType.FOK
        if self.self_stopped:
            self._report(
                ReportKind.CANCELLED,
                Reason.SELF_TRADE,
                0,
                order.id,
                order.participant,
                order.side,
                order.price,
                order.open,
                0,
            )
            self._forget(order)
            return
        if capped or order.type in ANY_PRICE or order.type == OrderType.IOC:
            if capped:
                reason = Reason.FILL_LIMIT
            elif order.type == OrderType.IOC:
                reason = Reason.UNFILLED_IOC
            else:
                reason = Reason.UNFILLED_MARKET
            self._report(
                ReportKind.CANCELLED,
                reason,
                0,
                order.id,
                order.participant,
                order.side,
                order.price,
                order.open,
                0,
            )
            self._forget(order)
            return
        if order.hidden:
            order.visible = 0
        elif order.type == OrderType.ICEBERG:
            order.visible = min(order.display, order.open)
        else:
            order.visible = order.open
        order.stamp = self._stamp()
        self.resting[order.id] = order

    def _stamp(self):
        self.stamps += 1
        return self.stamps

    def _cancel_self(self, maker):
        self._report(
            ReportKind.CANCELLED,
            Reason.SELF_TRADE,
            0,
            maker.id,
            maker.participant,
            maker.side,
            maker.price,
            maker.open,
            0,
        )
        self._forget(maker)

    def _forget(self, order):
        self.live.pop(order.id, None)
        self.resting.pop(order.id, None)
        self.pegs.discard(order.id)
        self.parked.discard(order.id)

    # -------------------------------------------------------------------- pegs

    def _reference(self):
        """The best displayed bid and ask among orders that are not pegged (0 for none)."""
        best = {Side.BUY: 0, Side.SELL: 0}
        for o in self.resting.values():
            if o.type in PEGS or o.visible == 0:
                continue
            now = best[o.side]
            if not now or (o.price > now if o.side == Side.BUY else o.price < now):
                best[o.side] = o.price
        return best[Side.BUY], best[Side.SELL]

    def _peg_price(self, order, bid, ask):
        buy = order.side == Side.BUY
        if order.type == OrderType.PEG_PRIMARY:
            if buy:
                if not bid:
                    return 0
                price = bid + order.offset * self.tick
                if ask:
                    price = min(price, ask - self.tick)
            else:
                if not ask:
                    return 0
                price = ask - order.offset * self.tick
                if bid:
                    price = max(price, bid + self.tick)
        else:
            if not bid or not ask or bid >= ask:
                return 0
            ticks = (ask - bid) // self.tick
            half = ticks // 2 * self.tick
            price = bid + half if buy else ask - half
        if order.cap:
            price = min(price, order.cap) if buy else max(price, order.cap)
        return price if 1 <= price <= MAX_PRICE else 0

    def _reprice(self):
        """While the reference has moved, re-price every peg whose price changes, in
        id order, against the reference as it stood when the pass began."""
        while True:
            bid, ask = self._reference()
            if (bid, ask) == self.reference:
                return
            self.reference = (bid, ask)
            for oid in sorted(self.pegs):
                order = self.live.get(oid)
                if order is None:
                    continue
                target = self._peg_price(order, bid, ask)
                if target == order.price:
                    continue
                self.resting.pop(oid, None)
                self.parked.discard(oid)
                order.price, order.visible, order.stamp = target, 0, 0
                self._report(
                    ReportKind.REPRICED,
                    0,
                    PRIORITY_LOST,
                    oid,
                    order.participant,
                    order.side,
                    target,
                    order.open,
                    order.open,
                )
                if target:
                    self._aggress(order)
                else:
                    self.parked.add(oid)
            self._release()

    @staticmethod
    def _through(stop, low, high):
        return high >= stop.stop_price if stop.side == Side.BUY else low <= stop.stop_price

    def _release(self):
        while self.marked:
            oid = min(self.marked)
            self.marked.discard(oid)
            stop = self.live[oid]
            stop.waiting = False
            self._report(
                ReportKind.TRIGGERED,
                0,
                0,
                oid,
                stop.participant,
                stop.side,
                stop.price,
                stop.open,
                stop.open,
            )
            self._aggress(stop)

    # ------------------------------------------------------------------- views

    def _book_order(self):
        """Resting orders in book order: bids best first, then asks, each level by tier and stamp."""

        def key(o):
            return (o.side, -o.price if o.side == Side.BUY else o.price, o.hidden, o.stamp)

        return sorted(self.resting.values(), key=key)

    def orders(self):
        out, level, position = [], None, 0
        for o in self._book_order():
            position = position + 1 if (o.side, o.price) == level else 0
            level = (o.side, o.price)
            out.append(
                Order(
                    o.id,
                    o.participant,
                    o.side,
                    o.type,
                    o.price,
                    o.stop_price,
                    o.open,
                    o.visible,
                    o.display,
                    o.filled,
                    o.stamp,
                    position,
                )
            )
        return out

    def depth(self):
        out = []
        for o in self._book_order():
            visible = 0 if o.hidden else o.visible
            if out and (out[-1].side, out[-1].price) == (o.side, o.price):
                last = out[-1]
                out[-1] = last._replace(
                    visible=last.visible + visible,
                    total=last.total + o.open,
                    orders=last.orders + 1,
                )
            else:
                out.append(Level(o.side, o.price, visible, o.open, 1))
        return out

    def top(self):
        best = {}
        for level in self.depth():
            if level.visible > 0 and level.side not in best:
                best[level.side] = (level.price, level.visible)
        bid, bid_qty = best.get(Side.BUY, (0, 0))
        ask, ask_qty = best.get(Side.SELL, (0, 0))
        spread = ask - bid if bid and ask else 0
        return Top(bid, bid_qty, ask, ask_qty, spread, *self.last)

    def stops(self):
        waiting = sorted(oid for oid, o in self.live.items() if o.waiting or oid in self.parked)
        out = []
        for oid in waiting:
            o = self.live[oid]
            out.append(
                Order(
                    o.id,
                    o.participant,
                    o.side,
                    o.type,
                    o.price,
                    o.stop_price,
                    o.open,
                    0,
                    o.display,
                    o.filled,
                    0,
                    -1,
                )
            )
        return out

    def accounts(self):
        return [Account(p, *self.ledger[p]) for p in sorted(self.ledger)]

    def stats(self):
        levels = self.depth()
        return Stats(
            len(self.log),
            self.report_count,
            len(self.out),
            sum(1 for level in levels if level.side == Side.BUY),
            sum(1 for level in levels if level.side == Side.SELL),
            len(self.resting),
            len(self.stops()),
            len(self.ledger),
        )

    def save(self):
        return encode_log(self.tick, self.lot, self.matching, self.log, self.self_trade)
