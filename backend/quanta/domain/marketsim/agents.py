"""The simulated participants: market makers, execution agents, signal traders and
retail flow (docs/MARKET_SIMULATOR.md, "Participants").

An agent never sees the book. At each wake-up the harness gives it a `View`: the
public market data as it stood `data_delay_ms` earlier, and its own orders, fills,
cash and position as known at that time. It answers with actions, which reach the
exchange `reaction_delay_ms` later. Each agent draws from its own random stream.
"""

from __future__ import annotations

import math
import random
from bisect import bisect_right
from dataclasses import dataclass, replace

from quanta.domain.marketsim import config as cfg
from quanta.domain.marketsim import models

BUY, SELL = 1, 2
TYPES = cfg.ORDER_TYPES
MARKET, LIMIT, IOC, FOK, POST_ONLY = 1, 2, 3, 4, 5
STOP, STOP_LIMIT, ICEBERG, HIDDEN, PEG_PRIMARY, PEG_MIDPOINT = 6, 7, 8, 9, 10, 11
PEGS = (PEG_PRIMARY, PEG_MIDPOINT)
STOPS = (STOP, STOP_LIMIT)

PRE_OPEN, AUCTION, CONTINUOUS = "pre_open", "auction", "continuous"
CLOSING_AUCTION, HALTED, CLOSED = "closing_auction", "halted", "closed"
CALL_PHASES = (PRE_OPEN, AUCTION, CLOSING_AUCTION)


@dataclass(frozen=True)
class Submit:
    side: int
    type: int
    quantity: int
    price: int = 0  # the limit; a pegged order's cap (0 for none)
    stop_price: int = 0
    display: int = 0  # an iceberg's slice
    offset: int = 0  # a primary peg's offset, in ticks


@dataclass(frozen=True)
class Cancel:
    handle: int


@dataclass(frozen=True)
class Amend:
    """A new price and open quantity for a resting order; the book decides its priority."""

    handle: int
    price: int
    quantity: int


@dataclass(frozen=True)
class OwnOrder:
    handle: int
    side: int
    type: int
    price: int
    open: int  # quantity not known to be filled
    sent_at: int


@dataclass(frozen=True)
class View:
    time: int  # the decision time
    as_of: int  # time - data_delay: nothing later is in this view
    seen: int  # time of the newest market record used, at or before as_of
    phase: str
    reference: int  # the static reference price
    last: int  # last trade price, 0 if none
    volume: int  # market volume so far
    bid: int  # 0 if none, or if the agent sees trades only
    bid_qty: int
    ask: int
    ask_qty: int
    indicative: int  # indicative auction price in a call phase, 0 if none
    depth: tuple  # ((side, price, quantity), ...) from the newest L2 snapshot (l2 only)
    position: int
    cash: int  # price units: sales minus purchases
    bought: int
    sold: int
    orders: tuple[OwnOrder, ...]

    @property
    def mid(self) -> float | None:
        return (self.bid + self.ask) / 2 if self.bid and self.ask else None

    def price_hint(self) -> float:
        """The best estimate of the price: mid, then indicative, then last, then reference."""
        return self.mid or self.indicative or self.last or self.reference


@dataclass(frozen=True)
class Env:
    tick: int
    lot: int
    price_scale: int
    continuous_start: int  # ms
    continuous_end: int  # ms
    end: int  # ms


def exponential(rng: random.Random, mean: float) -> int:
    """An exponential wait in whole milliseconds, at least 1, from one uniform draw."""
    return max(1, round(-mean * math.log(1.0 - rng.random())))


def floor_tick(price: float, tick: int) -> int:
    return max(tick, math.floor(price / tick) * tick)


def ceil_tick(price: float, tick: int) -> int:
    return max(tick, math.ceil(price / tick) * tick)


class Agent:
    def __init__(self, index: int, spec, env: Env, rng: random.Random):
        self.index = index
        self.spec = spec
        self.env = env
        self.rng = rng
        self.capital = round(spec.capital * env.price_scale)
        # When the loss limit was breached (simulated ms), or None.
        self.stopped_at: int | None = None

    @property
    def participant(self) -> int:
        return self.index + 1

    def first_wake(self) -> int | None:
        return self._after(0)

    def next_wake(self, now: int) -> int | None:
        return self._after(now)

    def _after(self, now: int) -> int | None:
        step = (
            exponential(self.rng, self.spec.interval_ms)
            if self.spec.arrival == "poisson"
            else self.spec.interval_ms
        )
        wake = now + step
        return wake if wake < self.env.end else None

    def decide(self, view: View) -> list:
        raise NotImplementedError

    def act(self, view: View) -> list:
        """`decide`, held to the loss limit (`max_loss`, the agent's risk tolerance).

        The agent always decides, so its random stream advances exactly as without a
        limit. Once the loss marked to the price hint (before fees) reaches `max_loss`
        of capital, the breach is permanent: every open order is cancelled at each
        decision, and only orders that bring the position toward zero are sent."""
        actions = self.decide(view)
        limit = getattr(self.spec, "max_loss", None)
        if limit is None:
            return actions
        if self.stopped_at is None:
            loss = -(view.cash + view.position * view.price_hint())
            if loss >= limit * self.capital:
                self.stopped_at = view.time
        if self.stopped_at is None:
            return actions
        return self.reduce_only(view, actions)

    def reduce_only(self, view: View, actions: list) -> list:
        out = [Cancel(o.handle) for o in view.orders]
        room = abs(view.position)
        closing = SELL if view.position > 0 else BUY
        for action in actions:
            if room == 0:
                break
            if not isinstance(action, Submit) or action.side != closing or action.type in STOPS:
                continue
            quantity = min(action.quantity, room)
            display = min(action.display, quantity) if action.display else 0
            out.append(replace(action, quantity=quantity, display=display))
            room -= quantity
        return out

    # -- shared rules

    def buying_power(self, view: View) -> int:
        """Capital plus cash, less what open buy orders could cost."""
        hint = view.ask or view.price_hint()
        committed = sum(o.open * (o.price or hint) for o in view.orders if o.side == BUY)
        return self.capital + view.cash - committed

    def can_buy(self, view: View, quantity: int, price: float) -> bool:
        pending = sum(o.open for o in view.orders if o.side == BUY)
        return (
            view.position + pending + quantity <= self.spec.max_inventory
            and self.buying_power(view) >= quantity * price
        )

    def can_sell(self, view: View, quantity: int) -> bool:
        pending = sum(o.open for o in view.orders if o.side == SELL)
        return view.position - pending - quantity >= -self.spec.max_inventory

    def touch(self, view: View, side: int) -> int:
        """The near side's best price, or the price hint rounded away from the far side."""
        if side == BUY:
            return view.bid or floor_tick(view.price_hint(), self.env.tick)
        return view.ask or ceil_tick(view.price_hint(), self.env.tick)

    def far(self, view: View, side: int, ticks: int) -> int:
        """A marketable limit: `ticks` beyond the far side's best price."""
        tick = self.env.tick
        if side == BUY:
            return (view.ask or ceil_tick(view.price_hint(), tick)) + ticks * tick
        return max(tick, (view.bid or floor_tick(view.price_hint(), tick)) - ticks * tick)

    def take(self, view: View, side: int, quantity: int) -> Submit:
        """An order that takes liquidity, by the agent's `aggressive_type`."""
        kind = TYPES[getattr(self.spec, "aggressive_type", "market")]
        if kind == MARKET:
            return Submit(side, MARKET, quantity)
        return Submit(side, kind, quantity, self.far(view, side, self.spec.limit_ticks))

    def rest(self, side: int, quantity: int, price: int, kind: int, view: View) -> Submit:
        """A resting order of type `kind` at `price`. A pegged order is priced by the book
        and capped at `price` only when `cap` says so; outside continuous trading, where a
        peg cannot wait, it is a limit order."""
        if kind in PEGS:
            if view.phase != CONTINUOUS:
                return Submit(side, LIMIT, quantity, price)
            offset = getattr(self.spec, "peg_offset_ticks", 0) if kind == PEG_PRIMARY else 0
            return Submit(side, kind, quantity, price if self.cap else 0, offset=offset)
        if kind == ICEBERG:
            display = min(self.spec.display or self.env.lot, quantity)
            return Submit(side, ICEBERG, quantity, price, display=display)
        return Submit(side, kind, quantity, price)

    cap = False  # whether a pegged order is capped at the price the agent would have used


# ---------------------------------------------------------------- market makers


class Maker(Agent):
    """Two-sided quotes, kept while they are still wanted and replaced otherwise."""

    def quotes(self, view: View) -> tuple[int, int]:
        raise NotImplementedError

    def decide(self, view: View) -> list:
        if view.phase in (HALTED, CLOSED):
            return []
        bid, ask = self.quotes(view)
        size = self.spec.size
        wanted = {}
        if view.position + size <= self.spec.max_inventory and self.buying_power(view) >= 0:
            wanted[BUY] = bid
        if view.position - size >= -self.spec.max_inventory:
            wanted[SELL] = ask
        kind = TYPES[self.spec.order_type]
        amend = self.spec.amend and view.phase == CONTINUOUS
        actions, kept = [], set()
        for order in view.orders:
            free = order.side in wanted and order.side not in kept
            if free and (order.type in PEGS or wanted[order.side] == order.price):
                kept.add(order.side)  # a pegged quote follows the market by itself
            elif free and amend and order.type == kind:
                actions.append(Amend(order.handle, wanted[order.side], size))
                kept.add(order.side)
            else:
                actions.append(Cancel(order.handle))
        for side, price in wanted.items():
            if side not in kept:
                actions.append(self.rest(side, size, price, kind, view))
        return actions


class SymmetricQuoter(Maker):
    """Quotes a fixed number of ticks either side of the observed mid."""

    def quotes(self, view: View) -> tuple[int, int]:
        tick, mid = self.env.tick, view.price_hint()
        half = self.spec.half_spread_ticks * tick
        return floor_tick(mid - half, tick), ceil_tick(mid + half, tick)


class AvellanedaStoikov(Maker):
    """Avellaneda and Stoikov (2008): quotes around r = s - q gamma sigma^2 (T - t).

    s is the observed mid, q the position known to the agent, T the end of
    continuous trading and t the decision time, in seconds.
    """

    def quotes(self, view: View) -> tuple[int, int]:
        spec = self.spec
        remaining = max(0, self.env.continuous_end - view.time) / 1000
        quote = models.avellaneda_stoikov(
            view.price_hint(),
            view.position,
            spec.gamma,
            spec.sigma,
            spec.k,
            remaining,
            self.env.tick,
        )
        return quote.bid, quote.ask


# ---------------------------------------------------------------- execution agents


class Parent(Agent):
    """Works a parent order. The schedule says how much should be done by each wake."""

    def __init__(self, index, spec, env, rng):
        super().__init__(index, spec, env, rng)
        self.side = BUY if spec.side == "buy" else SELL
        self.start = spec.start_s * 1000
        self.end = min(spec.end_s * 1000, env.end - 1)

    def done(self, view: View) -> int:
        return view.bought if self.side == BUY else view.sold

    def work(self, view: View, target: int, final: bool) -> list:
        """Orders that bring filled-plus-open quantity to `target`, by the execution policy."""
        if view.phase != CONTINUOUS:
            return []
        lot, total = self.env.lot, self.spec.quantity
        target = min(target, total)
        done = self.done(view)
        if self.spec.execution == "aggressive" or final:
            actions = [Cancel(o.handle) for o in view.orders] if final else []
            pending = 0 if final else sum(o.open for o in view.orders)
            need = (target - done - pending) // lot * lot
            if need > 0 and self._affordable(view, need):
                actions.append(self.take(view, self.side, need))
            return actions
        need = (target - done) // lot * lot
        price = self.touch(view, self.side)
        kind = TYPES[self.spec.passive_type]
        working = [o for o in view.orders if o.type == kind]
        if kind in PEGS and len(view.orders) == len(working) == 1 and working[0].open == need:
            return []  # the pegged order follows the touch by itself
        if self.spec.amend and len(view.orders) == len(working) == 1 and need > 0:
            # One working order: move it to the touch and the quantity still needed.
            order = working[0]
            if (order.price, order.open) == (price, need):
                return []
            return [Amend(order.handle, price, need)]
        actions = [Cancel(o.handle) for o in view.orders]
        if need > 0 and self._affordable(view, need):
            actions.append(self.rest(self.side, need, price, kind, view))
        return actions

    def _affordable(self, view: View, quantity: int) -> bool:
        if self.side == SELL:
            return True
        price = view.ask or view.price_hint()
        return self.capital + view.cash >= quantity * price


class Scheduled(Parent):
    """TWAP, VWAP and implementation shortfall: a fixed list of child quantities."""

    def __init__(self, index, spec, env, rng, children: list[int]):
        super().__init__(index, spec, env, rng)
        self.children = children
        n = len(children)
        self.times = [self.start + j * (self.end - self.start) // n for j in range(n)]
        self.targets = []
        running = 0
        for child in children:
            running += child
            self.targets.append(running)

    def first_wake(self):
        return self.times[0] if self.times[0] < self.env.end else None

    def next_wake(self, now):
        for t in self.times + [self.end]:
            if t > now:
                return t
        return None

    def decide(self, view: View) -> list:
        if view.time >= self.end:
            return self.work(view, self.spec.quantity, final=True)
        slice_index = max(j for j, t in enumerate(self.times) if t <= view.time)
        return self.work(view, self.targets[slice_index], final=False)


def twap(index, spec, env, rng):
    return Scheduled(
        index, spec, env, rng, models.twap_schedule(spec.quantity, spec.slices, env.lot)
    )


def vwap(index, spec, env, rng):
    return Scheduled(
        index, spec, env, rng, models.vwap_schedule(spec.quantity, spec.profile, env.lot)
    )


def shortfall(index, spec, env, rng):
    children = models.almgren_chriss_schedule(
        spec.quantity,
        cfg.shortfall_horizon_s(spec, env.end),
        spec.slices,
        spec.sigma,
        spec.eta,
        spec.gamma,
        spec.risk_aversion,
        env.lot,
    )
    return Scheduled(index, spec, env, rng, children)


class Participation(Parent):
    """POV: keeps own volume at `rate` of total volume since it started."""

    def __init__(self, index, spec, env, rng):
        super().__init__(index, spec, env, rng)
        self.baseline: int | None = None

    def first_wake(self):
        return self.start if self.start < self.env.end else None

    def next_wake(self, now):
        wake = now + self.spec.interval_ms
        if now < self.end <= wake:
            return self.end
        return wake if wake <= self.end else None

    def decide(self, view: View) -> list:
        if self.baseline is None:
            self.baseline = view.volume - view.bought - view.sold
        others = view.volume - self.baseline - view.bought - view.sold
        target = models.pov_target(self.spec.rate, max(0, others), self.env.lot)
        # The end of the window ends the order: what is left is not chased.
        if view.time >= self.end:
            return [Cancel(o.handle) for o in view.orders]
        return self.work(view, target, final=False)


# ---------------------------------------------------------------- signal traders


class Signal(Agent):
    """Trades `size` on a signal from the mids it has observed itself."""

    def __init__(self, index, spec, env, rng):
        super().__init__(index, spec, env, rng)
        self.history: list[tuple[int, float]] = []

    def signal(self, mid: float) -> int:
        raise NotImplementedError

    def decide(self, view: View) -> list:
        if view.phase != CONTINUOUS or view.mid is None:
            return []
        if not self.history or self.history[-1][0] < view.seen:
            self.history.append((view.seen, view.mid))
        horizon = view.seen - self.spec.lookback_ms
        while len(self.history) > 1 and self.history[1][0] <= horizon:
            self.history.pop(0)
        if self.history[0][0] > horizon:
            return []  # not enough history yet
        direction = self.signal(view.mid)
        size = self.spec.size
        passive = self.spec.execution == "passive"
        stops = not passive and TYPES[self.spec.aggressive_type] in STOPS
        # Passive orders and waiting stops are renewed at each decision.
        actions = [Cancel(o.handle) for o in view.orders] if passive or stops else []
        if direction > 0 and self.can_buy(view, size, view.ask or view.mid):
            side = BUY
        elif direction < 0 and self.can_sell(view, size):
            side = SELL
        else:
            return actions
        if passive:
            kind = TYPES[self.spec.passive_type]
            actions.append(self.rest(side, size, self.touch(view, side), kind, view))
        elif stops:
            actions.append(self.stop(view, side, size))
        else:
            actions.append(self.take(view, side, size))
        return actions

    def stop(self, view: View, side: int, size: int) -> Submit:
        """A stop `stop_ticks` beyond the far touch; a stop-limit's limit `limit_ticks`
        beyond its stop."""
        spec, tick = self.spec, self.env.tick
        trigger = self.far(view, side, spec.stop_ticks)
        if spec.aggressive_type == "stop":
            return Submit(side, STOP, size, stop_price=trigger)
        step = spec.limit_ticks * tick
        limit = trigger + step if side == BUY else max(tick, trigger - step)
        return Submit(side, STOP_LIMIT, size, limit, stop_price=trigger)


class Momentum(Signal):
    """Buys after a rise of threshold_bps over the lookback, sells after a fall."""

    def signal(self, mid: float) -> int:
        then = self.history[0][1]
        move = (mid - then) / then * 1e4
        return (
            1 if move >= self.spec.threshold_bps else -1 if move <= -self.spec.threshold_bps else 0
        )


class MeanReversion(Signal):
    """Sells threshold_bps above the lookback's average mid, buys as far below it."""

    def signal(self, mid: float) -> int:
        average = sum(m for _, m in self.history) / len(self.history)
        gap = (mid - average) / average * 1e4
        return -1 if gap >= self.spec.threshold_bps else 1 if gap <= -self.spec.threshold_bps else 0


class Target(Agent):
    """Trades toward the target position of the latest signal point it can see: an
    external signal, or a registered model's positions (services/model_signals.py)."""

    def __init__(self, index, spec, env, rng):
        super().__init__(index, spec, env, rng)
        self.times = [p.at_ms for p in spec.points]

    def target(self, view: View) -> int:
        i = bisect_right(self.times, view.as_of) - 1
        return self.spec.points[i].target if i >= 0 else 0

    def decide(self, view: View) -> list:
        if view.phase != CONTINUOUS:
            return []
        passive = self.spec.execution == "passive"
        # A passive agent renews its working order at each decision; an aggressive one
        # counts what it already has working.
        actions = [Cancel(o.handle) for o in view.orders] if passive else []
        pending = 0 if passive else sum(o.open if o.side == BUY else -o.open for o in view.orders)
        gap = self.target(view) - view.position - pending
        lot = self.env.lot
        quantity = min(self.spec.size, abs(gap)) // lot * lot
        if quantity == 0:
            return actions
        side = BUY if gap > 0 else SELL
        if side == BUY:
            limit = self.spec.max_inventory - view.position - (0 if passive else max(pending, 0))
            price = view.ask or view.price_hint()
            if limit < quantity or self.buying_power(view) < quantity * price:
                return actions
        elif (
            view.position - (0 if passive else -min(pending, 0)) - quantity
            < -self.spec.max_inventory
        ):
            return actions
        if passive:
            kind = TYPES[self.spec.passive_type]
            actions.append(self.rest(side, quantity, self.touch(view, side), kind, view))
        else:
            actions.append(self.take(view, side, quantity))
        return actions


# ---------------------------------------------------------------- retail flow


class Retail(Agent):
    """Poisson arrivals: market orders with probability market_share, else limit orders
    up to max_offset_ticks from the price (a quarter of the range is marketable).
    Limit orders older than order_ttl_ms are cancelled."""

    def decide(self, view: View) -> list:
        if view.phase in (HALTED, CLOSED):
            return []
        spec, tick, rng = self.spec, self.env.tick, self.rng
        actions = [
            Cancel(o.handle) for o in view.orders if o.sent_at <= view.time - spec.order_ttl_ms
        ]
        # Every arrival draws the same numbers, whatever it then sends, so one
        # decision never shifts the next one's stream.
        buy = rng.random() < spec.buy_share
        market = rng.random() < spec.market_share
        quantity = self.env.lot * rng.randint(1, spec.max_lots)
        offset = rng.randint(-(spec.max_offset_ticks // 4), spec.max_offset_ticks) * tick
        if len(view.orders) - len(actions) >= spec.max_open_orders:
            return actions
        hint = view.price_hint()
        if market and view.phase == CONTINUOUS:
            if buy and self.can_buy(view, quantity, view.ask or hint):
                actions.append(self.take(view, BUY, quantity))
            elif not buy and self.can_sell(view, quantity):
                actions.append(self.take(view, SELL, quantity))
            return actions
        kind = TYPES[spec.passive_type]
        if buy:
            price = floor_tick(hint, tick) - offset
            if price >= tick and self.can_buy(view, quantity, price):
                actions.append(self.rest(BUY, quantity, price, kind, view))
        else:
            price = ceil_tick(hint, tick) + offset
            if price >= tick and self.can_sell(view, quantity):
                actions.append(self.rest(SELL, quantity, price, kind, view))
        return actions

    cap = True  # a retail peg is capped at the limit it would have had


BUILDERS = {
    "symmetric_maker": SymmetricQuoter,
    "avellaneda_stoikov": AvellanedaStoikov,
    "twap": twap,
    "vwap": vwap,
    "implementation_shortfall": shortfall,
    "pov": Participation,
    "momentum": Momentum,
    "mean_reversion": MeanReversion,
    "retail": Retail,
    "signal": Target,
}


def build(index: int, spec: cfg.AgentBase, env: Env, rng: random.Random) -> Agent:
    return BUILDERS[spec.kind](index, spec, env, rng)
