"""Pure adapters from each source's records to the shared contracts (contracts/schemas.py).

Each function reads a record exactly as its source returns or stores it and builds a
contract; none writes anything, and no source's behaviour or stored format changes.
A status, side or order type a source does not define raises `ValueError`.
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from itertools import islice

from quanta.contracts.schemas import Execution, Order, Simulation
from quanta.domain.research import provenance
from quanta.engine import orderbook

ENGINE = "engine"
MARKET_SIM = "market_sim"
PAPER = "paper_trading"

SIDES = {int(orderbook.Side.BUY): "buy", int(orderbook.Side.SELL): "sell"}
ENGINE_TYPES = {int(t): t.name.lower() for t in orderbook.OrderType}
# Order types that are a time in force on the book and in the market simulator.
TIME_IN_FORCE = {"ioc": "ioc", "fok": "fok"}
MARKET_SIM_STATUS = {
    "pending": "pending",
    "open": "open",
    "filled": "filled",
    "cancelled": "cancelled",
    "rejected": "rejected",
}
PAPER_STATUS = {
    "working": "open",
    "partially_filled": "partially_filled",
    "filled": "filled",
    "canceled": "cancelled",
    "expired": "expired",
    "rejected": "rejected",
    "held": "held",
}
PAPER_TYPES = ("market", "limit", "stop", "stop_limit", "trailing_stop")
# The market simulator's tape: which side took liquidity (0: an auction uncross).
AGGRESSOR = {0: None, 1: "buy", 2: "sell"}


def _known(mapping: dict, value, what: str):
    try:
        return mapping[value]
    except KeyError, TypeError:
        raise ValueError(f"Unknown {what} {value!r}.") from None


def _price(units, price_scale: int) -> Decimal | None:
    """An integer price in source units as currency; 0 or None means none."""
    if not units:
        return None
    return Decimal(int(units)) / Decimal(price_scale)


def _money(value, price_scale: int = 1) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value)) / Decimal(price_scale)


def _decimal(value) -> Decimal | None:
    """A decimal string or number as stored, or None for empty."""
    if value is None or value == "":
        return None
    return Decimal(str(value))


def _progress(quantity: int, filled: int, status: str) -> str:
    """`open` once some of an open order has filled is `partially_filled`."""
    if status == "open" and 0 < filled < quantity:
        return "partially_filled"
    return status


# ---------------------------------------------------------------- the C++ order book


def engine_order(
    order: orderbook.Order, *, price_scale: int = 1, symbol: str | None = None
) -> Order:
    """A resting order from `Book.orders()`, or a waiting stop or parked peg from
    `Book.stops()` (position -1). The book's `quantity` is the open quantity."""
    kind = _known(ENGINE_TYPES, order.type, "engine order type")
    waiting = order.position < 0
    total = order.quantity + order.filled
    status = "pending" if waiting else _progress(total, order.filled, "open")
    return Order(
        source=ENGINE,
        id=str(order.order_id),
        participant=str(order.participant),
        symbol=symbol,
        side=_known(SIDES, order.side, "engine side"),
        type=kind,
        time_in_force=TIME_IN_FORCE.get(kind),
        quantity=total,
        filled_quantity=order.filled,
        open_quantity=order.quantity,
        limit_price=_price(order.price, price_scale),
        stop_price=_price(order.stop_price, price_scale),
        price_scale=price_scale,
        status=status,
        time=order.priority or None,
        clock="event_sequence" if order.priority else None,
        source_ref={
            "order_id": order.order_id,
            "visible": order.visible,
            "display": order.display,
            "priority": order.priority,
            "position": order.position,
        },
    )


def engine_executions(
    report: orderbook.Report, *, price_scale: int = 1, symbol: str | None = None
) -> list[Execution]:
    """The two sides of a `FILL` report: the aggressor (taker) and the resting order
    (maker). Any other report is not an execution: []."""
    if report.kind != orderbook.ReportKind.FILL:
        return []
    taker = _known(SIDES, report.side, "engine side")
    maker = "sell" if taker == "buy" else "buy"
    trade = f"engine:{report.sequence}"
    common = {
        "source": ENGINE,
        "trade_id": trade,
        "symbol": symbol,
        "quantity": report.quantity,
        "price": _price(report.price, price_scale),
        "price_scale": price_scale,
        "time": report.event,
        "clock": "event_sequence",
    }
    return [
        Execution(
            **common,
            id=f"{trade}:{taker}",
            side=taker,
            order_id=str(report.order_id),
            participant=str(report.participant),
            contra_order_id=str(report.resting_order),
            contra_participant=str(report.resting_participant),
            liquidity="taker",
        ),
        Execution(
            **common,
            id=f"{trade}:{maker}",
            side=maker,
            order_id=str(report.resting_order),
            participant=str(report.resting_participant),
            contra_order_id=str(report.order_id),
            contra_participant=str(report.participant),
            liquidity="maker",
        ),
    ]


# ---------------------------------------------------------------- the market simulator


def _tape(result: dict) -> list[dict]:
    block = result["tape"]
    return [dict(zip(block["columns"], row, strict=True)) for row in block["rows"]]


def _tape_sides(result: dict) -> Iterator[tuple[int, dict, str]]:
    for index, row in enumerate(_tape(result)):
        yield index, row, "buy"
        yield index, row, "sell"


def _tape_execution(index: int, row: dict, side: str, price_scale: int) -> Execution:
    aggressor = _known(AGGRESSOR, row["aggressor"], "tape aggressor")
    buying = side == "buy"
    trade = f"trade-{index}"
    mine, theirs = ("buy", "sell") if buying else ("sell", "buy")
    if aggressor is None:
        liquidity = "auction"
    else:
        liquidity = "taker" if aggressor == side else "maker"
    return Execution(
        source=MARKET_SIM,
        id=f"{trade}:{side}",
        trade_id=trade,
        order_id=str(row[f"{mine}_order"]),
        participant=str(row["buyer" if buying else "seller"]),
        contra_order_id=str(row[f"{theirs}_order"]),
        contra_participant=str(row["seller" if buying else "buyer"]),
        side=side,
        quantity=row["quantity"],
        price=_price(row["price"], price_scale),
        price_scale=price_scale,
        fee=_money(row["buyer_fee" if buying else "seller_fee"], price_scale),
        liquidity=liquidity,
        venue=row["venue"],
        time=row["time_ms"],
        clock="session_ms",
    )


def market_sim_executions(
    result: dict, *, price_scale: int, offset: int = 0, limit: int | None = None
) -> list[Execution]:
    """Two executions per tape row, buy side first, in tape order; `offset` and
    `limit` count executions."""
    stop = None if limit is None else offset + limit
    return [
        _tape_execution(index, row, side, price_scale)
        for index, row, side in islice(_tape_sides(result), offset, stop)
    ]


def market_sim_execution_count(result: dict) -> int:
    return 2 * len(result["tape"]["rows"])


def market_sim_orders(result: dict, *, price_scale: int) -> list[Order]:
    """The scripted user's blotter, the only orders a stored simulation keeps one by
    one; the agents' orders are summarised per agent and reach the tape as trades."""
    user = result.get("user")
    if not user:
        return []
    out = []
    for order in user["orders"]:
        kind = order["type"]
        if kind not in ENGINE_TYPES.values():
            raise ValueError(f"Unknown market simulator order type {kind!r}.")
        status = _known(MARKET_SIM_STATUS, order["status"], "market simulator order status")
        out.append(
            Order(
                source=MARKET_SIM,
                id=str(order["ref"]),
                participant=str(user["participant"]),
                side=_known({"buy": "buy", "sell": "sell"}, order["side"], "side"),
                type=kind,
                time_in_force=TIME_IN_FORCE.get(kind),
                quantity=order["quantity"],
                filled_quantity=order["filled"],
                open_quantity=order["open"],
                limit_price=_price(order["price"], price_scale),
                stop_price=_price(order["stop_price"], price_scale),
                average_price=_money(order["average_price"], price_scale),
                price_scale=price_scale,
                status=_progress(order["quantity"], order["filled"], status),
                time=order["submitted_ms"],
                clock="session_ms",
                source_ref={
                    "ref": order["ref"],
                    "order_id": order["order_id"],
                    "order_ids": order["order_ids"],
                    "reason": order["reason"],
                    "amends": order["amends"],
                    "fees": order["fees"],
                },
            )
        )
    return out


def market_sim_simulation(
    *, simulation_id: str, created_at: str, recorded: dict, label: str, result: dict
) -> Simulation:
    """A stored market simulation: its artifact row's provenance and its result."""
    config = recorded["config"]
    return Simulation(
        source=MARKET_SIM,
        kind="market_simulation",
        id=simulation_id,
        created_at=created_at,
        label=label,
        seed=recorded.get("seed"),
        price_scale=market_sim_price_scale(config),
        configuration=config,
        # The simulator's own digest of its canonical configuration.
        execution_config_id=recorded["config_sha256"],
        result_sha256=recorded.get("result_sha256"),
        orders=len((result.get("user") or {}).get("orders") or []),
        executions=market_sim_execution_count(result),
    )


def market_sim_price_scale(config: dict) -> int:
    return int((config.get("market") or {}).get("price_scale") or 1)


# ---------------------------------------------------------------- paper trading


def paper_order(order: dict) -> Order:
    kind = order["kind"]
    if kind not in PAPER_TYPES:
        raise ValueError(f"Unknown paper-trading order kind {kind!r}.")
    status = _known(PAPER_STATUS, order["status"], "paper-trading order status")
    filled = int(order.get("filled") or 0)
    quantity = int(order["quantity"])
    average = _decimal(order.get("average"))
    live = status in ("open", "partially_filled")
    return Order(
        source=PAPER,
        id=str(order["id"]),
        symbol=order.get("symbol"),
        side=_known({"buy": "buy", "sell": "sell"}, order["side"], "side"),
        type=kind,
        time_in_force=_known({"DAY": "day", "GTC": "gtc"}, order.get("tif", "GTC"), "tif"),
        quantity=quantity,
        filled_quantity=filled,
        open_quantity=quantity - filled if live else 0,
        limit_price=_decimal(order.get("limit_price")),
        stop_price=_decimal(order.get("stop_price")),
        average_price=average if filled else None,
        status=_progress(quantity, filled, status),
        time=order.get("time"),
        clock="epoch_seconds" if order.get("time") is not None else None,
        source_ref={
            k: order[k] for k in ("parent_id", "oco_group", "role", "reason") if order.get(k)
        },
    )


def paper_execution(fill: dict) -> Execution:
    """One fill of the learner's order; the simulated market's side is not recorded."""
    return Execution(
        source=PAPER,
        id=str(fill["id"]),
        trade_id=str(fill["id"]),
        order_id=str(fill["order_id"]),
        symbol=fill.get("symbol"),
        side=_known({"buy": "buy", "sell": "sell"}, fill["side"], "side"),
        quantity=int(fill["quantity"]),
        price=_decimal(fill["price"]),
        fee=_decimal(fill.get("fee")),
        time=fill.get("time"),
        clock="epoch_seconds" if fill.get("time") is not None else None,
    )


def paper_simulation(*, run_id: str, created_at: str, state: dict) -> Simulation:
    """A paper-trading run: its configuration, orders and fills as stored."""
    config = state.get("config") or {}
    symbols = sorted(
        {o["symbol"] for o in state.get("orders", []) if o.get("symbol")}
        | ({config["symbol"]} if config.get("symbol") else set())
    )
    return Simulation(
        source=PAPER,
        kind="paper_trading_run",
        id=run_id,
        created_at=created_at,
        label=config.get("source") or "Paper trading run",
        seed=config.get("seed"),
        symbols=symbols,
        configuration=config,
        execution_config_id=provenance.digest(config),
        orders=len(state.get("orders", [])),
        executions=len(state.get("fills", [])),
    )
