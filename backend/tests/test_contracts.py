"""Shared contracts (PRD §9.2, build-queue item 4): one Order, Execution and Simulation
shape over the C++ order book, the market simulator and paper trading.

Every adapter is held to real output of its source, not to hand-written records:

- a live `Book` with partial fills, an iceberg and a waiting stop;
- a market simulation with the scripted user, which sends every order type;
- a paper-trading run through the API, with a market order that fills.

Each contract survives a JSON round trip unchanged, and keeps the source's facts:
quantities, integer prices (`price × price_scale`), fees, sides and ids. The read-only
endpoints are owner-scoped like the stores they read.
"""

from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from quanta.contracts import adapters
from quanta.contracts.schemas import Execution, Order, Simulation
from quanta.domain.marketsim.simulation import simulate
from quanta.domain.research import provenance
from quanta.engine.orderbook import Book, OrderType, ReportKind, Side
from quanta.main import app
from test_market_sim import api_config
from test_market_sim_orders import every_type

CONTRACTS = "/api/v1/contracts"
MARKETS = "/api/v1/simulator/markets"
SYMBOL = "NVRA"  # a fictional company of the simulator's generated universe


def round_trips(item):
    """A contract read back from its JSON is the same contract."""
    again = type(item).model_validate_json(item.model_dump_json())
    assert again == item
    return item


# ---------------------------------------------------------------- the C++ order book


@pytest.fixture(scope="module")
def book():
    with Book(tick_size=5, lot_size=10) as live:
        reports = []
        reports += live.submit(1, Side.SELL, OrderType.LIMIT, 100, price=10_050)
        reports += live.submit(2, Side.SELL, OrderType.ICEBERG, 300, price=10_060, display=50)
        reports += live.submit(3, Side.BUY, OrderType.MARKET, 130)
        reports += live.submit(4, Side.BUY, OrderType.STOP, 10, stop_price=10_500)
        reports += live.submit(5, Side.BUY, OrderType.LIMIT, 40, price=10_000)
        yield live, reports


def test_engine_fills_become_two_executions_that_keep_the_report(book):
    live, reports = book
    fills = [r for r in reports if r.kind == ReportKind.FILL]
    assert len(fills) == 2
    executions = [e for r in reports for e in adapters.engine_executions(r, price_scale=100)]
    assert len(executions) == 2 * len(fills)
    for report, (taker, maker) in zip(fills, zip(executions[::2], executions[1::2])):
        round_trips(taker), round_trips(maker)
        assert taker.trade_id == maker.trade_id == f"engine:{report.sequence}"
        assert (taker.side, maker.side) == ("buy", "sell")
        assert (taker.liquidity, maker.liquidity) == ("taker", "maker")
        assert taker.order_id == maker.contra_order_id == str(report.order_id)
        assert maker.order_id == taker.contra_order_id == str(report.resting_order)
        assert (taker.participant, maker.participant) == (
            str(report.participant),
            str(report.resting_participant),
        )
        assert taker.quantity == maker.quantity == report.quantity
        # Integer price units come back exactly from the decimal price.
        assert taker.price * taker.price_scale == report.price
        assert taker.price == Decimal(report.price) / 100
        assert taker.time == report.event and taker.clock == "event_sequence"
    # The book's own accounts agree with the executions, side by side.
    bought = sum(e.quantity for e in executions if e.side == "buy")
    assert bought == sum(a.bought for a in live.accounts())
    # Reports that are not fills are not executions.
    assert all(adapters.engine_executions(r) == [] for r in reports if r.kind != ReportKind.FILL)


def test_engine_resting_orders_and_waiting_stops_become_orders(book):
    live, _ = book
    resting = {o.order_id: o for o in live.orders()}
    orders = {o.id: round_trips(o) for o in map(adapters.engine_order, live.orders())}
    iceberg = orders["2"]
    assert iceberg.type == "iceberg" and iceberg.side == "sell"
    assert iceberg.status == "partially_filled"
    assert (iceberg.quantity, iceberg.filled_quantity, iceberg.open_quantity) == (300, 30, 270)
    assert iceberg.source_ref["display"] == resting[2].display == 50
    assert orders["5"].status == "open" and orders["5"].limit_price == Decimal(10_000)
    (stop,) = map(adapters.engine_order, live.stops())
    assert stop.type == "stop" and stop.status == "pending"
    assert stop.stop_price == Decimal(10_500) and stop.limit_price is None
    assert stop.source_ref["position"] == -1


def test_unknown_source_values_are_refused():
    with pytest.raises(ValueError, match="Unknown paper-trading order status"):
        adapters.paper_order(
            {"id": "x", "kind": "market", "side": "buy", "quantity": 1, "status": "lost"}
        )
    with pytest.raises(ValueError, match="Unknown paper-trading order kind"):
        adapters.paper_order({"id": "x", "kind": "peg", "side": "buy", "quantity": 1})
    with pytest.raises(ValidationError):
        Order(source="engine", id="1", side="buy", type="limit", quantity=1,
              filled_quantity=0, status="open", extra="no")  # fmt: skip
    with pytest.raises(ValidationError):
        Execution(source="engine", id="1", trade_id="1", side="buy", quantity=1, price="-1")


# ---------------------------------------------------------------- the market simulator


@pytest.fixture(scope="module")
def market():
    config = every_type()
    result, _ = simulate(config)
    return config, result


def test_market_sim_tape_rows_become_executions_per_side(market):
    config, result = market
    scale = config.market.price_scale
    tape = adapters._tape(result)
    executions = adapters.market_sim_executions(result, price_scale=scale)
    assert len(executions) == 2 * len(tape) == adapters.market_sim_execution_count(result)
    for row, buy, sell in zip(tape, executions[::2], executions[1::2]):
        round_trips(buy), round_trips(sell)
        assert (buy.side, sell.side) == ("buy", "sell")
        assert buy.trade_id == sell.trade_id
        assert buy.order_id == sell.contra_order_id == str(row["buy_order"])
        assert sell.order_id == buy.contra_order_id == str(row["sell_order"])
        assert (buy.participant, sell.participant) == (str(row["buyer"]), str(row["seller"]))
        assert buy.price * scale == row["price"] and buy.quantity == row["quantity"]
        assert buy.fee * scale == Decimal(str(row["buyer_fee"]))
        assert sell.fee * scale == Decimal(str(row["seller_fee"]))
        assert buy.venue == row["venue"] and buy.time == row["time_ms"]
        if row["aggressor"] == 0:
            assert buy.liquidity == sell.liquidity == "auction"
        else:
            taker = buy if row["aggressor"] == 1 else sell
            maker = sell if taker is buy else buy
            assert (taker.liquidity, maker.liquidity) == ("taker", "maker")
    # Volume and fees reconcile with the simulator's own accounts.
    volume = sum(e.quantity for e in executions if e.side == "buy")
    assert volume == sum(a["bought"] for a in result["accounts"])
    fees = sum(e.fee for e in executions)
    assert fees * scale == sum(Decimal(str(a["fees"])) for a in result["accounts"])
    # Paging counts executions.
    page = adapters.market_sim_executions(result, price_scale=scale, offset=3, limit=4)
    assert page == executions[3:7]


def test_market_sim_user_blotter_becomes_orders(market):
    config, result = market
    scale = config.market.price_scale
    blotter = result["user"]["orders"]
    orders = [round_trips(o) for o in adapters.market_sim_orders(result, price_scale=scale)]
    assert [o.id for o in orders] == [b["ref"] for b in blotter]
    assert {o.type for o in orders} == {b["type"] for b in blotter}
    for order, row in zip(orders, blotter):
        assert order.participant == str(result["user"]["participant"])
        assert (order.quantity, order.filled_quantity, order.open_quantity) == (
            row["quantity"],
            row["filled"],
            row["open"],
        )
        assert order.limit_price == (Decimal(row["price"]) / scale if row["price"] else None)
        assert order.source_ref["order_ids"] == row["order_ids"]
        assert order.status == row["status"] or (
            order.status == "partially_filled" and row["status"] == "open"
        )
        if row["filled"]:
            expected = Decimal(str(row["average_price"])) / scale
            assert order.average_price == expected
    assert {"filled", "cancelled", "rejected"} <= {o.status for o in orders}


# ---------------------------------------------------------------- the API


def test_a_stored_simulation_reads_as_contracts(client):
    created = client.post(MARKETS, json=api_config())
    assert created.status_code == 201, created.text
    made = created.json()
    url = f"{CONTRACTS}/simulations/market/{made['id']}"
    response = client.get(url, params={"limit": 10})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    simulation = Simulation.model_validate(body["simulation"])
    assert simulation.source == "market_sim" and simulation.id == made["id"]
    assert simulation.execution_config_id == made["config_sha256"]
    assert simulation.result_sha256 == made["result_sha256"]
    assert simulation.seed == made["seed"] and simulation.simulated is True
    assert body["total"] == simulation.executions == 2 * made["headline"]["trades"]
    assert len(body["executions"]) == 10 and body["offset"] == 0 and body["limit"] == 10
    executions = [Execution.model_validate(e) for e in body["executions"]]
    # The tape the simulator serves is what the executions say, side by side.
    tape = client.get(f"{MARKETS}/{made['id']}/tape", params={"limit": 5}).json()["rows"]
    for row, buy in zip(tape, executions[::2]):
        assert buy.price * simulation.price_scale == row["price"]
        assert buy.quantity == row["quantity"] and buy.order_id == str(row["buy_order"])
    later = client.get(url, params={"offset": 10, "limit": 4}).json()
    assert [e["id"] for e in later["executions"]] == [
        f"trade-{n // 2}:{'buy' if n % 2 == 0 else 'sell'}" for n in range(10, 14)
    ]
    with TestClient(app) as other:
        assert other.get(url).status_code == 404
    assert client.get(f"{CONTRACTS}/simulations/market/{uuid4()}").status_code == 404


def paper_run(client) -> dict:
    run = client.post("/api/v1/simulator/runs", json={"id": str(uuid4())}).json()
    placed = client.post(
        f"/api/v1/simulator/runs/{run['id']}/orders",
        json={
            "id": str(uuid4()),
            "version": run["version"],
            "symbol": SYMBOL,
            "side": "buy",
            "quantity": 10,
        },
    )
    assert placed.status_code == 200, placed.text
    advanced = client.post(
        f"/api/v1/simulator/runs/{run['id']}/advance",
        json={"id": str(uuid4()), "version": placed.json()["version"]},
    )
    assert advanced.status_code == 200, advanced.text
    return advanced.json()


def test_a_paper_trading_run_reads_as_contracts(client):
    run = paper_run(client)
    assert run["fills"], "the market order filled"
    url = f"{CONTRACTS}/simulations/paper/{run['id']}"
    response = client.get(url)
    assert response.status_code == 200, response.text
    body = response.json()
    simulation = Simulation.model_validate(body["simulation"])
    assert simulation.source == "paper_trading" and simulation.id == run["id"]
    assert simulation.execution_config_id == provenance.digest(run["config"])
    assert simulation.orders == len(run["orders"]) and simulation.executions == len(run["fills"])
    assert SYMBOL in simulation.symbols
    (order,) = [Order.model_validate(o) for o in body["orders"]]
    (stored,) = run["orders"]
    assert order.id == stored["id"] and order.status == "filled" and order.type == "market"
    assert order.filled_quantity == order.quantity == stored["quantity"] == 10
    assert order.average_price == Decimal(str(stored["average"]))
    assert order.time_in_force == stored["tif"].lower()
    executions = [Execution.model_validate(e) for e in body["executions"]]
    assert [e.id for e in executions] == [f["id"] for f in run["fills"]]
    for execution, fill in zip(executions, run["fills"]):
        round_trips(execution)
        assert execution.order_id == fill["order_id"] == order.id
        assert execution.price == Decimal(str(fill["price"]))
        assert execution.fee == Decimal(str(fill["fee"]))
        assert execution.quantity == fill["quantity"] and execution.time == fill["time"]
        assert execution.clock == "epoch_seconds" and execution.price_scale == 1
    with TestClient(app) as other:
        assert other.get(url).status_code == 404
