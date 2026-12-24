"""A market simulation's configuration, its hard limits and its rejection codes.

Everything a simulation does follows from this configuration and its seed, under
one market-model version (MARKET_MODEL_VERSION). docs/MARKET_SIMULATOR.md
describes each field. Times inside a simulation are integer milliseconds from its
start; session lengths here are whole seconds.
"""

from __future__ import annotations

from enum import IntEnum
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_serializer,
    model_validator,
)

from quanta.domain.marketsim import models

# Bumped whenever a change would make a stored configuration and seed produce a
# different simulation, or a stored result a different document: agent
# behaviour, session or auction rules, the random streams, the order book's
# rules version or the result's columns. Version 2 added fees, every order type,
# amends, the scripted user, pegged orders (book rules 3) and the L3 log.
MARKET_MODEL_VERSION = 2
# The agents' random streams are named by this, not by the model version, so a
# version-1 configuration draws the same numbers under version 2.
STREAM_VERSION = 1

MAX_AGENTS = 24
MAX_EVENTS = 150_000
MAX_SESSION_S = 4 * 3600
MAX_SNAPSHOTS = 5_000
MAX_SCHEDULED = 10
MAX_PRICE = 10_000_000  # the simulator's price ceiling, below the book's 10^9
MAX_SIZE = 1_000_000
MAX_QUANTITY = 1_000_000_000  # the book's
MAX_USER_ORDERS = 200
MAX_TICKS = 1_000  # offsets in ticks: limit, stop and peg offsets
MAX_EXTERNAL_EVENTS = 5_000  # events of an external stream (docs/MARKET_SIMULATOR.md)
MAX_SIGNAL_POINTS = 5_000  # target positions of a signal agent's schedule
FEE_LIMITS = {"maker_bps": (-10, 100), "taker_bps": (0, 100), "per_order": (0, 1_000_000)}

# Order types by name, with the book's codes.
ORDER_TYPES = {
    "market": 1,
    "limit": 2,
    "ioc": 3,
    "fok": 4,
    "post_only": 5,
    "stop": 6,
    "stop_limit": 7,
    "iceberg": 8,
    "hidden": 9,
    "peg_primary": 10,
    "peg_midpoint": 11,
}
OrderTypeName = Literal[
    "market",
    "limit",
    "ioc",
    "fok",
    "post_only",
    "stop",
    "stop_limit",
    "iceberg",
    "hidden",
    "peg_primary",
    "peg_midpoint",
]
Resting = Literal["limit", "post_only", "iceberg", "hidden", "peg_primary", "peg_midpoint"]
Taking = Literal["market", "ioc", "fok"]


class Code(IntEnum):
    """Why the simulator refused an order or a simulation. Engine reasons are below 100."""

    SESSION_CLOSED = 101  # an order reached a closed market, or was open at the close
    HALTED = 102  # a new order during a trading halt
    NOT_IN_CALL = 103  # only limit and market orders join a call auction
    PRICE_BAND = 104  # a limit price outside the static price band
    VOLATILITY_INTERRUPTION = 105  # an IOC that would have traded outside the dynamic band
    AUCTION_UNFILLED = 106  # a market order's remainder after an uncross
    CONTINUOUS_ONLY = 107  # a stop or pegged order, cancelled when continuous trading stopped
    AMEND_IN_CALL = 108  # an amend during a call auction
    EVENT_LIMIT = 110  # the simulation's event budget is spent
    AGENT_LIMIT = 111  # more agents than MAX_AGENTS
    SESSION_LIMIT = 112  # a session longer than MAX_SESSION_S
    SNAPSHOT_LIMIT = 113  # more L2 snapshots than MAX_SNAPSHOTS
    OPEN_ORDER_LIMIT = 114  # an agent at its open-order limit


class SimulationLimit(ValueError):
    """A configuration over a hard limit, with the code the API returns."""

    def __init__(self, code: Code, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


Side = Literal["buy", "sell"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AgentBase(_Model):
    """What every participant has (PRD §5.2 C)."""

    name: str = Field(min_length=1, max_length=60)
    capital: float = Field(1_000_000.0, gt=0, le=1e12, allow_inf_nan=False)
    max_inventory: int = Field(10_000, ge=0, le=100_000_000)
    interval_ms: int = Field(1_000, ge=50, le=3_600_000)
    arrival: Literal["fixed", "poisson"] = "fixed"
    information: Literal["trades", "l1", "l2"] = "l1"
    data_delay_ms: int = Field(0, ge=0, le=60_000)
    reaction_delay_ms: int = Field(0, ge=0, le=60_000)
    execution: Literal["passive", "aggressive"] = "aggressive"
    max_open_orders: int = Field(20, ge=1, le=200)
    seed: int | None = Field(None, ge=0, le=2**63 - 1)
    # Risk tolerance, the same for every kind: the loss, as a fraction of capital and
    # marked to the price hint before fees, at which the agent cancels its orders and
    # from then on only reduces its position. Unset, the agent has no loss limit.
    max_loss: float | None = Field(None, gt=0, le=1, allow_inf_nan=False)

    @model_serializer(mode="wrap")
    def _without_unset_risk(self, handler):
        """Leave `max_loss` out while unset, so every configuration made before it
        dumps, and so digests, exactly as before."""
        data = handler(self)
        if isinstance(data, dict):
            if self.max_loss is None:
                data.pop("max_loss", None)
            if getattr(self, "source", None) is None:
                data.pop("source", None)
        return data


class _Display(_Model):
    """An iceberg's displayed slice: whole lots, at most the order (one lot if unset)."""

    display: int | None = Field(None, ge=1, le=MAX_SIZE)


class _Quoting(_Display):
    """How a market maker rests its quotes (docs/MARKET_SIMULATOR.md, "Order types")."""

    order_type: Literal["limit", "post_only", "iceberg", "hidden", "peg_primary"] = "limit"
    # A primary peg's offset from the same-side reference; never aggressive, or a
    # maker's two pegs could meet and trade with each other.
    peg_offset_ticks: int = Field(0, ge=-MAX_TICKS, le=0)
    amend: bool = False  # move a quote by amending it rather than cancel and replace

    @model_validator(mode="after")
    def _quoting(self):
        if self.amend and self.order_type == "peg_primary":
            raise ValueError("a pegged order cannot be amended: set amend to false")
        if self.display is not None and self.display > self.size:
            raise ValueError("display must be at most size")
        return self


class SymmetricMaker(_Quoting, AgentBase):
    kind: Literal["symmetric_maker"] = "symmetric_maker"
    half_spread_ticks: int = Field(2, ge=1, le=10_000)
    size: int = Field(100, ge=1, le=MAX_SIZE)
    execution: Literal["passive"] = "passive"


class AvellanedaStoikovMaker(_Quoting, AgentBase):
    kind: Literal["avellaneda_stoikov"] = "avellaneda_stoikov"
    gamma: float = Field(2e-6, ge=1e-12, le=10, allow_inf_nan=False)  # risk aversion
    sigma: float = Field(2.0, ge=0, le=1e6, allow_inf_nan=False)  # price units / sqrt(s)
    k: float = Field(0.4, ge=1e-6, le=1e6, allow_inf_nan=False)  # order-arrival decay
    size: int = Field(100, ge=1, le=MAX_SIZE)
    execution: Literal["passive"] = "passive"


class _Routing(_Display):
    """The order types an agent uses: `passive_type` when execution is passive,
    `aggressive_type` when it is aggressive. IOC and FOK orders are priced
    `limit_ticks` beyond the far touch."""

    passive_type: Resting = "limit"
    aggressive_type: Taking = "market"
    limit_ticks: int = Field(0, ge=0, le=MAX_TICKS)


class _Parent(_Routing, AgentBase):
    """An institutional parent order, worked between start_s and end_s."""

    side: Side = "buy"
    quantity: int = Field(10_000, ge=1, le=100_000_000)
    start_s: int = Field(120, ge=0, le=MAX_SESSION_S)
    end_s: int = Field(1_500, ge=1, le=MAX_SESSION_S)
    amend: bool = False  # passive: move the working order by amending it

    @model_validator(mode="after")
    def _window(self):
        if self.end_s <= self.start_s:
            raise ValueError("end_s must be after start_s")
        if self.amend and self.passive_type.startswith("peg"):
            raise ValueError("a pegged order cannot be amended: set amend to false")
        return self


class TwapAgent(_Parent):
    kind: Literal["twap"] = "twap"
    slices: int = Field(20, ge=1, le=500)


class VwapAgent(_Parent):
    kind: Literal["vwap"] = "vwap"
    profile: list[Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]] = Field(
        default_factory=lambda: [1.4, 1.1, 0.9, 0.8, 0.8, 0.9, 1.1, 1.5],
        min_length=1,
        max_length=500,
    )


class PovAgent(_Parent):
    kind: Literal["pov"] = "pov"
    rate: float = Field(0.1, gt=0, le=0.5, allow_inf_nan=False)
    interval_ms: int = Field(5_000, ge=50, le=3_600_000)


class ShortfallAgent(_Parent):
    """Implementation shortfall on the Almgren–Chriss trajectory."""

    kind: Literal["implementation_shortfall"] = "implementation_shortfall"
    slices: int = Field(20, ge=1, le=500)
    sigma: float = Field(2.0, ge=0, le=1e6, allow_inf_nan=False)  # price units / sqrt(s)
    eta: float = Field(0.05, gt=0, le=1e6, allow_inf_nan=False)  # temporary impact
    gamma: float = Field(0.0, ge=0, le=1e6, allow_inf_nan=False)  # permanent impact
    risk_aversion: float = Field(1e-6, ge=0, le=1e3, allow_inf_nan=False)  # lambda


class _Signal(_Routing, AgentBase):
    lookback_ms: int = Field(30_000, ge=100, le=3_600_000)
    threshold_bps: float = Field(5.0, gt=0, le=10_000, allow_inf_nan=False)
    size: int = Field(100, ge=1, le=MAX_SIZE)
    max_inventory: int = Field(2_000, ge=0, le=100_000_000)
    # A stop entry waits stop_ticks beyond the touch: a breakout confirmed by a trade.
    aggressive_type: Literal["market", "ioc", "fok", "stop", "stop_limit"] = "market"
    stop_ticks: int = Field(1, ge=0, le=MAX_TICKS)


class MomentumTrader(_Signal):
    kind: Literal["momentum"] = "momentum"


class MeanReversionTrader(_Signal):
    kind: Literal["mean_reversion"] = "mean_reversion"


class SignalPoint(_Model):
    at_ms: int = Field(ge=0, le=MAX_SESSION_S * 1000)
    target: int = Field(ge=-100_000_000, le=100_000_000)  # shares; negative is short


class SignalSource(_Model):
    """Where a schedule came from when Quanta built it from a registered model version
    (services/model_signals.py). Informational: the schedule alone drives the agent."""

    model_id: str = Field(min_length=1, max_length=64)
    model_version_id: str = Field(min_length=1, max_length=64)
    version: int = Field(ge=1)
    stage: str = Field(max_length=32)
    dataset_version_id: str = Field(min_length=1, max_length=64)
    signals_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bars: int = Field(ge=1, le=MAX_SIGNAL_POINTS)
    bar_ms: int = Field(ge=1, le=3_600_000)
    first_bar: str = Field(max_length=40)
    last_bar: str = Field(max_length=40)
    synthetic: bool


class SignalAgent(_Routing, AgentBase):
    """An external signal: a schedule of target positions by time. At each decision the
    agent trades toward the latest target it can see (after `data_delay_ms`), at most
    `size` per decision, by its execution style. Before the first point the target is 0."""

    kind: Literal["signal"] = "signal"
    points: list[SignalPoint] = Field(min_length=1, max_length=MAX_SIGNAL_POINTS)
    size: int = Field(100, ge=1, le=MAX_SIZE)
    source: SignalSource | None = None

    @model_validator(mode="after")
    def _schedule(self):
        times = [p.at_ms for p in self.points]
        if any(b <= a for a, b in zip(times, times[1:])):
            raise ValueError("signal points must be in strictly increasing at_ms order")
        if any(abs(p.target) > self.max_inventory for p in self.points):
            raise ValueError("every signal target must be within max_inventory")
        return self


class RetailFlow(_Routing, AgentBase):
    """Poisson arrivals of market and limit orders from many small accounts. The
    "market" share uses `aggressive_type`, the rest `passive_type`; a pegged order
    takes the limit price it would have had as its cap."""

    kind: Literal["retail"] = "retail"
    arrival: Literal["fixed", "poisson"] = "poisson"
    interval_ms: int = Field(500, ge=50, le=3_600_000)
    information: Literal["trades", "l1", "l2"] = "l1"
    market_share: float = Field(0.3, ge=0, le=1, allow_inf_nan=False)
    buy_share: float = Field(0.5, ge=0, le=1, allow_inf_nan=False)
    max_lots: int = Field(5, ge=1, le=10_000)
    max_offset_ticks: int = Field(10, ge=0, le=10_000)
    order_ttl_ms: int = Field(60_000, ge=100, le=3_600_000)
    max_inventory: int = Field(1_000_000, ge=0, le=100_000_000)
    max_open_orders: int = Field(50, ge=1, le=200)


Agent = Annotated[
    SymmetricMaker
    | AvellanedaStoikovMaker
    | TwapAgent
    | VwapAgent
    | PovAgent
    | ShortfallAgent
    | MomentumTrader
    | MeanReversionTrader
    | RetailFlow
    | SignalAgent,
    Field(discriminator="kind"),
]


class Fees(_Model):
    """Per-fill fees in basis points of the notional, and a fee per executed order.

    The aggressor pays `taker_bps` and the resting order `maker_bps` (negative is a
    rebate); in an auction both sides pay `taker_bps`. `per_order` (price units) is
    charged once, on an order's first fill.
    """

    maker_bps: float = Field(0.0, ge=-10, le=100, allow_inf_nan=False)
    taker_bps: float = Field(0.0, ge=0, le=100, allow_inf_nan=False)
    per_order: int = Field(0, ge=0, le=1_000_000)

    @field_validator("maker_bps", "taker_bps")
    @classmethod
    def _hundredths(cls, value: float) -> float:
        if abs(value * 100 - round(value * 100)) > 1e-9:
            raise ValueError("fees are in hundredths of a basis point at most")
        return value

    @model_validator(mode="after")
    def _net(self):
        if self.maker_bps + self.taker_bps < 0:
            raise ValueError("the maker rebate cannot exceed the taker fee")
        return self


SelfTradeMode = Literal["none", "cancel_newest", "cancel_oldest", "cancel_both"]


class Market(_Model):
    # A label only: the profile the fields were filled from (EXCHANGE_PROFILES). The
    # fields themselves are what the simulation runs on, so editing a profile later
    # never changes a stored configuration.
    profile: str | None = Field(None, min_length=1, max_length=40)
    tick_size: int = Field(1, ge=1, le=10_000)
    lot_size: int = Field(1, ge=1, le=10_000)
    matching: Literal["price_time", "pro_rata"] = "price_time"
    reference_price: int = Field(10_000, ge=1, le=MAX_PRICE)  # the previous close
    price_scale: int = Field(100, ge=1, le=1_000_000)  # price units per currency unit
    static_band_bps: int | None = Field(1_000, ge=1, le=10_000)
    volatility_band_bps: int | None = Field(300, ge=1, le=10_000)
    volatility_auction_s: int = Field(30, ge=1, le=3_600)
    circuit_breaker_bps: int | None = Field(None, ge=1, le=10_000)
    halt_s: int = Field(120, ge=1, le=3_600)
    reopen_auction_s: int = Field(30, ge=1, le=3_600)
    fees: Fees = Field(default_factory=Fees)
    # What happens when an order would trade with its own participant's order
    # (docs/ORDER_BOOK.md#self-trade-prevention, docs/MARKET_SIMULATOR.md).
    self_trade_prevention: SelfTradeMode = "none"

    @model_serializer(mode="wrap")
    def _without_defaults_added_later(self, handler):
        """Leave out the fields added after market model 2 while unset, so every
        configuration made before them dumps, and so digests, exactly as before."""
        data = handler(self)
        if isinstance(data, dict):
            if self.profile is None:
                data.pop("profile", None)
            if self.self_trade_prevention == "none":
                data.pop("self_trade_prevention", None)
        return data

    @model_validator(mode="after")
    def _grid(self):
        if self.reference_price % self.tick_size:
            raise ValueError("reference_price must be a multiple of tick_size")
        return self


# Named exchange profiles (PRD §5.2B): venue rules a configuration can start from.
# They are teaching archetypes, not any real exchange's rulebook: every value is
# illustrative. A profile fills `Market`'s venue fields (never the instrument's
# reference price or price scale) and its name is kept as `Market.profile`, a label;
# the stored configuration holds the fields, so a later edit here never changes it.
EXCHANGE_PROFILES: dict[str, dict] = {
    "continuous_equity": {
        "title": "Continuous equity book (illustrative)",
        "description": (
            "Price-time priority, maker rebate and taker fee, a static price band, "
            "volatility interruptions and cancel-newest self-trade prevention."
        ),
        "market": {
            "tick_size": 1,
            "lot_size": 1,
            "matching": "price_time",
            "static_band_bps": 1_000,
            "volatility_band_bps": 300,
            "volatility_auction_s": 30,
            "circuit_breaker_bps": None,
            "halt_s": 120,
            "reopen_auction_s": 30,
            "fees": {"maker_bps": -0.2, "taker_bps": 0.3, "per_order": 0},
            "self_trade_prevention": "cancel_newest",
        },
    },
    "pro_rata_futures": {
        "title": "Pro-rata futures book (illustrative)",
        "description": (
            "Pro-rata allocation on a coarser tick, tighter bands, a circuit breaker "
            "with a halt and reopening call, and cancel-oldest self-trade prevention."
        ),
        "market": {
            "tick_size": 5,
            "lot_size": 1,
            "matching": "pro_rata",
            "static_band_bps": 500,
            "volatility_band_bps": 200,
            "volatility_auction_s": 30,
            "circuit_breaker_bps": 700,
            "halt_s": 300,
            "reopen_auction_s": 60,
            "fees": {"maker_bps": 0.1, "taker_bps": 0.1, "per_order": 0},
            "self_trade_prevention": "cancel_oldest",
        },
    },
    "thin_market": {
        "title": "Thin market with wide bands (illustrative)",
        "description": (
            "Price-time priority with wide static and dynamic bands, longer "
            "volatility auctions, a flat taker fee and cancel-both self-trade prevention."
        ),
        "market": {
            "tick_size": 1,
            "lot_size": 1,
            "matching": "price_time",
            "static_band_bps": 2_000,
            "volatility_band_bps": 800,
            "volatility_auction_s": 60,
            "circuit_breaker_bps": None,
            "halt_s": 120,
            "reopen_auction_s": 30,
            "fees": {"maker_bps": 0.0, "taker_bps": 1.0, "per_order": 0},
            "self_trade_prevention": "cancel_both",
        },
    },
    "teaching_baseline": {
        "title": "Teaching baseline: no protections",
        "description": (
            "Price-time priority with no bands, no circuit breaker, no fees and no "
            "self-trade prevention, to see the book without venue rules."
        ),
        "market": {
            "tick_size": 1,
            "lot_size": 1,
            "matching": "price_time",
            "static_band_bps": None,
            "volatility_band_bps": None,
            "volatility_auction_s": 30,
            "circuit_breaker_bps": None,
            "halt_s": 120,
            "reopen_auction_s": 30,
            "fees": {"maker_bps": 0.0, "taker_bps": 0.0, "per_order": 0},
            "self_trade_prevention": "none",
        },
    },
}


def apply_profile(name: str, market: Market | None = None) -> Market:
    """`market` (the default if none) with a profile's venue fields and its label.

    The instrument's reference price is moved down to the profile's tick grid."""
    try:
        profile = EXCHANGE_PROFILES[name]
    except KeyError:
        raise ValueError(f"unknown exchange profile {name!r}") from None
    base = (market or Market()).model_dump()
    base.update(profile["market"], profile=name)
    tick = base["tick_size"]
    base["reference_price"] = max(tick, base["reference_price"] // tick * tick)
    return Market.model_validate(base)


def profiles_view() -> list[dict]:
    return [
        {
            "name": name,
            "title": profile["title"],
            "description": profile["description"],
            "illustrative": True,
            "market": profile["market"],
        }
        for name, profile in EXCHANGE_PROFILES.items()
    ]


class Auction(_Model):
    at_s: int = Field(ge=0, le=MAX_SESSION_S)
    call_s: int = Field(30, ge=1, le=3_600)


class Halt(_Model):
    at_s: int = Field(ge=0, le=MAX_SESSION_S)
    duration_s: int = Field(60, ge=1, le=3_600)


class Session(_Model):
    """Pre-open call, continuous trading, closing call; then the market is closed."""

    pre_open_s: int = Field(60, ge=0, le=MAX_SESSION_S)
    continuous_s: int = Field(1_800, ge=1, le=MAX_SESSION_S)
    closing_auction_s: int = Field(60, ge=0, le=MAX_SESSION_S)
    auctions: list[Auction] = Field(default_factory=list, max_length=MAX_SCHEDULED)
    halts: list[Halt] = Field(default_factory=list, max_length=MAX_SCHEDULED)

    @property
    def end_s(self) -> int:
        return self.pre_open_s + self.continuous_s + self.closing_auction_s


class Output(_Model):
    snapshot_interval_ms: int = Field(1_000, ge=100, le=3_600_000)
    snapshot_depth: int = Field(5, ge=1, le=20)


Ref = Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")]
AtMs = Annotated[int, Field(ge=0, le=MAX_SESSION_S * 1000)]


class UserSubmit(_Model):
    """A new order. `price` is the limit (a pegged order's cap, 0 for none) and is 0
    for market and stop orders. The book checks tick, lot and display when it
    arrives, and the simulator the session and the price band."""

    action: Literal["submit"] = "submit"
    ref: Ref
    at_ms: AtMs
    side: Side
    type: OrderTypeName = "limit"
    quantity: int = Field(ge=0, le=MAX_QUANTITY)
    price: int = Field(0, ge=0, le=MAX_PRICE)
    stop_price: int = Field(0, ge=0, le=MAX_PRICE)
    display: int = Field(0, ge=0, le=MAX_QUANTITY)
    peg_offset_ticks: int = Field(0, ge=-MAX_TICKS, le=MAX_TICKS)


class UserAmend(_Model):
    """A new price and open quantity for an order submitted earlier."""

    action: Literal["amend"]
    ref: Ref
    at_ms: AtMs
    price: int = Field(ge=0, le=MAX_PRICE)
    quantity: int = Field(ge=0, le=MAX_QUANTITY)


class UserCancel(_Model):
    action: Literal["cancel"]
    ref: Ref
    at_ms: AtMs


UserAction = Annotated[UserSubmit | UserAmend | UserCancel, Field(discriminator="action")]


class UserParticipant(_Model):
    """The learner's own participant: a script of timed orders, amends and cancels.
    Each reaches the exchange at `at_ms`, with no data or reaction delay."""

    name: str = Field("You", min_length=1, max_length=60)
    capital: float = Field(1_000_000.0, gt=0, le=1e12, allow_inf_nan=False)
    orders: list[UserAction] = Field(default_factory=list, max_length=MAX_USER_ORDERS)

    @model_validator(mode="after")
    def _references(self):
        submitted: dict[str, int] = {}
        for action in self.orders:
            if isinstance(action, UserSubmit):
                if action.ref in submitted:
                    raise ValueError(f"order reference {action.ref!r} is used twice")
                submitted[action.ref] = action.at_ms
            elif action.ref not in submitted:
                raise ValueError(f"{action.action} of {action.ref!r}: no earlier submit")
            elif action.at_ms < submitted[action.ref]:
                raise ValueError(f"{action.action} of {action.ref!r} is before its submit")
        return self


class ExternalEvent(_Model):
    """One event of an external stream, already on the simulator's grid: a trade (an
    IOC order at its price) or a quote (the stream's resting bid and ask, replaced by
    the next quote). A side with no price or no quantity has no resting order."""

    at_ms: AtMs
    kind: Literal["trade", "quote"]
    side: Side = "buy"
    price: int = Field(0, ge=0, le=MAX_PRICE)
    quantity: int = Field(0, ge=0, le=MAX_QUANTITY)
    bid: int = Field(0, ge=0, le=MAX_PRICE)
    bid_quantity: int = Field(0, ge=0, le=MAX_QUANTITY)
    ask: int = Field(0, ge=0, le=MAX_PRICE)
    ask_quantity: int = Field(0, ge=0, le=MAX_QUANTITY)

    @model_validator(mode="after")
    def _shape(self):
        if self.kind == "trade" and not (self.price and self.quantity):
            raise ValueError("an external trade needs a price and a quantity")
        if self.kind == "quote":
            if not (self.bid and self.bid_quantity) and not (self.ask and self.ask_quantity):
                raise ValueError("an external quote needs a bid or an ask, with a quantity")
            if self.bid and self.ask and self.bid >= self.ask:
                raise ValueError("an external quote's bid must be below its ask")
        return self


class ExternalStream(_Model):
    """An external event stream (a stream pipeline's simulator sink): the background
    flow of one more participant, after the agents and the scripted user. Its events
    reach the exchange at `at_ms`, in order, with no delay; the agents see them only
    through the book and the tape."""

    kind: Literal["external"] = "external"
    name: str = Field("External stream", min_length=1, max_length=60)
    label: str = Field("", max_length=300)  # what the stream is; recorded, not used
    capital: float = Field(1_000_000.0, gt=0, le=1e12, allow_inf_nan=False)
    events: list[ExternalEvent] = Field(min_length=1, max_length=MAX_EXTERNAL_EVENTS)

    @model_validator(mode="after")
    def _ordered(self):
        times = [event.at_ms for event in self.events]
        if any(b < a for a, b in zip(times, times[1:])):
            raise ValueError("external events must be in time order")
        return self


def default_agents() -> list:
    return [
        SymmetricMaker(
            name="Symmetric maker",
            half_spread_ticks=3,
            size=200,
            interval_ms=500,
            max_inventory=5_000,
        ),
        AvellanedaStoikovMaker(
            name="Avellaneda-Stoikov maker", size=200, interval_ms=500, max_inventory=5_000
        ),
        TwapAgent(
            name="TWAP seller", side="sell", quantity=12_000, start_s=120, end_s=1_620, slices=30
        ),
        PovAgent(name="POV buyer", side="buy", quantity=6_000, rate=0.05, start_s=300, end_s=1_500),
        MomentumTrader(name="Momentum", interval_ms=2_000, data_delay_ms=200),
        MeanReversionTrader(
            name="Mean reversion", interval_ms=3_000, lookback_ms=60_000, threshold_bps=8.0
        ),
        RetailFlow(name="Retail flow", interval_ms=400, max_lots=300),
    ]


class SimulationConfig(_Model):
    seed: int = Field(0, ge=0, le=2**63 - 1)
    market: Market = Field(default_factory=Market)
    session: Session = Field(default_factory=Session)
    output: Output = Field(default_factory=Output)
    agents: list[Agent] = Field(default_factory=default_agents, min_length=1)
    user: UserParticipant | None = None
    max_events: int = Field(100_000, ge=1)
    external: ExternalStream | None = None

    @model_serializer(mode="wrap")
    def _without_absent_stream(self, handler):
        """Leave `external` out when there is none, so every configuration made before it
        existed dumps, and so digests, exactly as before."""
        data = handler(self)
        if self.external is None and isinstance(data, dict):
            data.pop("external", None)
        return data

    @model_validator(mode="after")
    def _lots(self):
        lot = self.market.lot_size
        for agent in self.agents:
            for name in ("size", "quantity", "display"):
                value = getattr(agent, name, None)
                if value is not None and value % lot:
                    raise ValueError(f"{agent.name}: {name} must be a multiple of lot_size {lot}")
            if isinstance(agent, SignalAgent):
                if any(p.target % lot for p in agent.points):
                    raise ValueError(
                        f"{agent.name}: every target must be a multiple of lot_size {lot}"
                    )
                if agent.points[-1].at_ms > self.session.end_s * 1000:
                    raise ValueError(
                        f"{agent.name}: every signal point must be at or before the session's end"
                    )
        names = [agent.name for agent in self.agents]
        if self.user is not None:
            names.append(self.user.name)
        if self.external is not None:
            names.append(self.external.name)
        if len(set(names)) != len(names):
            raise ValueError("agent names, the user's and the external stream's must be unique")
        end_ms = self.session.end_s * 1000
        if self.user is not None and any(a.at_ms > end_ms for a in self.user.orders):
            raise ValueError(f"every user order must be at or before the session's end ({end_ms})")
        if self.external is not None and self.external.events[-1].at_ms > end_ms:
            raise ValueError(
                f"every external event must be at or before the session's end ({end_ms})"
            )
        return self

    @model_validator(mode="after")
    def _runnable(self):
        """Refuse here what a model would refuse during the run."""
        end_ms = self.session.end_s * 1000
        for agent in self.agents:
            if isinstance(agent, VwapAgent) and sum(agent.profile) <= 0:
                raise ValueError(f"{agent.name}: the volume profile needs a positive sum")
            if isinstance(agent, ShortfallAgent):
                horizon = shortfall_horizon_s(agent, end_ms)
                if horizon <= 0:
                    raise ValueError(f"{agent.name}: start_s must be before the session ends")
                try:
                    models.almgren_chriss_schedule(
                        agent.quantity,
                        horizon,
                        agent.slices,
                        agent.sigma,
                        agent.eta,
                        agent.gamma,
                        agent.risk_aversion,
                        self.market.lot_size,
                    )
                except (ValueError, ArithmeticError) as error:
                    raise ValueError(f"{agent.name}: {error}") from None
        return self


def shortfall_horizon_s(agent: ShortfallAgent, end_ms: int) -> float:
    """Seconds the Almgren–Chriss schedule spans: the window, cut at the session's end."""
    return (min(agent.end_s * 1000, end_ms - 1) - agent.start_s * 1000) / 1000


def expected_events(config: SimulationConfig) -> int:
    """A rough count of exchange events the agents will cause, for the up-front check."""
    end_ms = config.session.end_s * 1000
    total = 0
    for agent in config.agents:
        if isinstance(agent, (SymmetricMaker, AvellanedaStoikovMaker)):
            total += 2 * end_ms // agent.interval_ms  # requotes of changed sides
        elif isinstance(agent, (TwapAgent, ShortfallAgent)):
            total += 2 * agent.slices + 2
        elif isinstance(agent, VwapAgent):
            total += 2 * len(agent.profile) + 2
        elif isinstance(agent, PovAgent):
            total += 2 * (agent.end_s - agent.start_s) * 1000 // agent.interval_ms
        elif isinstance(agent, RetailFlow):
            total += 2 * end_ms // agent.interval_ms
        else:
            total += end_ms // agent.interval_ms
    if config.user is not None:
        total += 2 * len(config.user.orders)  # each, and its cancel when a call or the close comes
    if config.external is not None:
        # A trade is one order; a quote cancels and replaces both sides.
        total += sum(1 if e.kind == "trade" else 4 for e in config.external.events)
    return total


def check_limits(config: SimulationConfig) -> None:
    """Refuse a configuration over a hard limit before anything runs."""
    if len(config.agents) > MAX_AGENTS:
        raise SimulationLimit(Code.AGENT_LIMIT, f"A simulation has at most {MAX_AGENTS} agents.")
    if config.session.end_s > MAX_SESSION_S:
        raise SimulationLimit(
            Code.SESSION_LIMIT, f"A session lasts at most {MAX_SESSION_S} seconds."
        )
    snapshots = config.session.end_s * 1000 // config.output.snapshot_interval_ms + 1
    if snapshots > MAX_SNAPSHOTS:
        raise SimulationLimit(
            Code.SNAPSHOT_LIMIT,
            f"At most {MAX_SNAPSHOTS} L2 snapshots: lengthen snapshot_interval_ms.",
        )
    if config.max_events > MAX_EVENTS:
        raise SimulationLimit(Code.EVENT_LIMIT, f"max_events is at most {MAX_EVENTS}.")
    expected = expected_events(config)
    if expected > config.max_events:
        raise SimulationLimit(
            Code.EVENT_LIMIT,
            f"These agents would need about {expected} events, more than max_events "
            f"({config.max_events}): use fewer or slower agents, or a shorter session.",
        )
