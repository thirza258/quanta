"""The shared `Order`, `Execution` and `Simulation` contracts (PRD §9.2).

One shape for three sources that each keep their own:

| Source | Orders | Executions | Simulations |
| --- | --- | --- | --- |
| `engine` (the C++ order book, `quanta.engine.orderbook`) | L3 resting orders and waiting stops | `FILL` reports | none: a book is not stored |
| `market_sim` (M10, `services/market_sim.py`) | the scripted user's blotter | tape rows | the stored simulation |
| `paper_trading` (the stock simulator, `services/simulator.py`) | the run's orders | the run's fills | the run |

Conventions:

- **Prices** are `Decimal`s in currency units, serialised as strings, never floats.
  `price_scale` says how many integer price units make one currency unit at the
  source: the book and the market simulator price in integer units (`price_scale` from
  the simulation's market, 1 for a bare book), paper trading in currency (1).
  `price × price_scale` gives back the source's integer price.
- **Fees** are in currency units too; a negative fee is a rebate.
- **Time** is `time` on the source's own clock, named by `clock`: the book's event
  sequence number, the market simulator's milliseconds from the session start, or
  paper trading's bar time in Unix seconds. The sources do not share a clock.
- **Ids** are strings. Two executions, one per side, describe one trade and share its
  `trade_id`; paper trading records only the learner's side.
- **Statuses** are mapped explicitly; a status a source does not define is refused.
- Every contract is frozen and forbids unknown fields. `contract` and `version` name
  the schema, so a reader can refuse a version it does not know.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Source = Literal["engine", "market_sim", "paper_trading"]
Side = Literal["buy", "sell"]
OrderType = Literal[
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
    "trailing_stop",
]
OrderStatus = Literal[
    "pending",  # accepted but not in the book: in flight, a waiting stop, a held exit
    "open",
    "partially_filled",
    "filled",
    "cancelled",
    "rejected",
    "expired",
    "held",
]
TimeInForce = Literal["day", "gtc", "ioc", "fok"]
Liquidity = Literal["maker", "taker", "auction"]
Clock = Literal["event_sequence", "session_ms", "epoch_seconds"]
VERSION = 1


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Order(Contract):
    contract: Literal["order"] = "order"
    version: Literal[1] = VERSION
    source: Source
    id: str
    participant: str | None = None
    symbol: str | None = None
    side: Side
    type: OrderType
    time_in_force: TimeInForce | None = None
    quantity: int = Field(ge=0, description="The quantity ordered (after any amend).")
    filled_quantity: int = Field(ge=0)
    open_quantity: int | None = Field(None, ge=0)
    limit_price: Decimal | None = None
    stop_price: Decimal | None = None
    average_price: Decimal | None = None
    price_scale: int = Field(1, ge=1)
    status: OrderStatus
    time: int | None = None
    clock: Clock | None = None
    source_ref: dict = Field(
        default_factory=dict, description="The source's own identifiers for this order."
    )


class Execution(Contract):
    contract: Literal["execution"] = "execution"
    version: Literal[1] = VERSION
    source: Source
    id: str
    trade_id: str
    order_id: str | None = None
    participant: str | None = None
    contra_order_id: str | None = None
    contra_participant: str | None = None
    symbol: str | None = None
    side: Side
    quantity: int = Field(gt=0)
    price: Decimal = Field(gt=0)
    price_scale: int = Field(1, ge=1)
    fee: Decimal | None = None
    liquidity: Liquidity | None = None
    venue: str | None = None
    time: int | None = None
    clock: Clock | None = None


class Simulation(Contract):
    contract: Literal["simulation"] = "simulation"
    version: Literal[1] = VERSION
    source: Literal["market_sim", "paper_trading"]
    kind: Literal["market_simulation", "paper_trading_run"]
    id: str
    created_at: str
    simulated: Literal[True] = True
    label: str
    seed: int | None = None
    symbols: list[str] = Field(default_factory=list)
    price_scale: int = Field(1, ge=1)
    configuration: dict = Field(
        default_factory=dict, description="The execution configuration, as the source stored it."
    )
    execution_config_id: str = Field(
        description="SHA-256 of the canonical configuration: the source's own digest where "
        "it keeps one (the market simulator's config_sha256)."
    )
    result_sha256: str | None = None
    orders: int = Field(ge=0)
    executions: int = Field(ge=0)
