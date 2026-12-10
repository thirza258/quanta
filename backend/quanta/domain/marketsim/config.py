"""A market simulation's configuration, its hard limits and its rejection codes.

Everything a simulation does follows from this configuration and its seed, under
one market-model version (MARKET_MODEL_VERSION). docs/MARKET_SIMULATOR.md
describes each field. Times inside a simulation are integer milliseconds from its
start; session lengths here are whole seconds.
"""

from __future__ import annotations

from enum import IntEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quanta.domain.marketsim import models

# Bumped whenever a change would make a stored configuration and seed produce a
# different simulation: agent behaviour, session or auction rules, the random
# streams, or the order book's rules version.
MARKET_MODEL_VERSION = 1

MAX_AGENTS = 24
MAX_EVENTS = 150_000
MAX_SESSION_S = 4 * 3600
MAX_SNAPSHOTS = 5_000
MAX_SCHEDULED = 10
MAX_PRICE = 10_000_000  # the simulator's price ceiling, below the book's 10^9
MAX_SIZE = 1_000_000


class Code(IntEnum):
    """Why the simulator refused an order or a simulation. Engine reasons are below 100."""

    SESSION_CLOSED = 101  # an order reached a closed market, or was open at the close
    HALTED = 102  # a new order during a trading halt
    NOT_IN_CALL = 103  # only limit and market orders join a call auction
    PRICE_BAND = 104  # a limit price outside the static price band
    VOLATILITY_INTERRUPTION = 105  # an IOC that would have traded outside the dynamic band
    AUCTION_UNFILLED = 106  # a market order's remainder after an uncross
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


class SymmetricMaker(AgentBase):
    kind: Literal["symmetric_maker"] = "symmetric_maker"
    half_spread_ticks: int = Field(2, ge=1, le=10_000)
    size: int = Field(100, ge=1, le=MAX_SIZE)
    execution: Literal["passive"] = "passive"


class AvellanedaStoikovMaker(AgentBase):
    kind: Literal["avellaneda_stoikov"] = "avellaneda_stoikov"
    gamma: float = Field(2e-6, ge=1e-12, le=10, allow_inf_nan=False)  # risk aversion
    sigma: float = Field(2.0, ge=0, le=1e6, allow_inf_nan=False)  # price units / sqrt(s)
    k: float = Field(0.4, ge=1e-6, le=1e6, allow_inf_nan=False)  # order-arrival decay
    size: int = Field(100, ge=1, le=MAX_SIZE)
    execution: Literal["passive"] = "passive"


class _Parent(AgentBase):
    """An institutional parent order, worked between start_s and end_s."""

    side: Side = "buy"
    quantity: int = Field(10_000, ge=1, le=100_000_000)
    start_s: int = Field(120, ge=0, le=MAX_SESSION_S)
    end_s: int = Field(1_500, ge=1, le=MAX_SESSION_S)

    @model_validator(mode="after")
    def _window(self):
        if self.end_s <= self.start_s:
            raise ValueError("end_s must be after start_s")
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


class _Signal(AgentBase):
    lookback_ms: int = Field(30_000, ge=100, le=3_600_000)
    threshold_bps: float = Field(5.0, gt=0, le=10_000, allow_inf_nan=False)
    size: int = Field(100, ge=1, le=MAX_SIZE)
    max_inventory: int = Field(2_000, ge=0, le=100_000_000)


class MomentumTrader(_Signal):
    kind: Literal["momentum"] = "momentum"


class MeanReversionTrader(_Signal):
    kind: Literal["mean_reversion"] = "mean_reversion"


class RetailFlow(AgentBase):
    """Poisson arrivals of market and limit orders from many small accounts."""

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
    | RetailFlow,
    Field(discriminator="kind"),
]


class Market(_Model):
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

    @model_validator(mode="after")
    def _grid(self):
        if self.reference_price % self.tick_size:
            raise ValueError("reference_price must be a multiple of tick_size")
        return self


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
    max_events: int = Field(100_000, ge=1)

    @model_validator(mode="after")
    def _lots(self):
        lot = self.market.lot_size
        for agent in self.agents:
            for name in ("size", "quantity"):
                value = getattr(agent, name, None)
                if value is not None and value % lot:
                    raise ValueError(f"{agent.name}: {name} must be a multiple of lot_size {lot}")
        names = [agent.name for agent in self.agents]
        if len(set(names)) != len(names):
            raise ValueError("agent names must be unique")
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
