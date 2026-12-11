"""The market simulator's fees, order types, scripted user and L3 view
(docs/MARKET_SIMULATOR.md, "Fees", "Order types", "The scripted user", "L3").

- fees are charged per fill and reconcile with the tape, the accounts and the
  execution analytics;
- agents and the scripted user reach the book with every order type the engine
  has, and the book's invariants hold on the run's own event log, in the engine
  and in the Python reference;
- the L3 view, rebuilt from the stored log, is the book as it stood at each
  snapshot, in price-time order, and keeps hidden quantity private;
- simulations stored under market model 1 still load.
"""

import base64
import hashlib
import json
import zlib
from pathlib import Path

import pytest
from pydantic import ValidationError
from quanta.domain.marketsim import analytics, l3
from quanta.domain.marketsim.config import (
    MAX_USER_ORDERS,
    AvellanedaStoikovMaker,
    Code,
    Fees,
    Market,
    MeanReversionTrader,
    MomentumTrader,
    PovAgent,
    RetailFlow,
    Session,
    ShortfallAgent,
    SimulationConfig,
    SymmetricMaker,
    TwapAgent,
    UserParticipant,
    VwapAgent,
    expected_events,
)
from quanta.domain.marketsim.simulation import Simulation, simulate
from quanta.engine.orderbook import (
    Book,
    EventKind,
    OrderType,
    Reason,
    ReportKind,
    Side,
    decode_log,
)
from reference.orderbook import ReferenceBook
from test_orderbook import Ledger, views

FIXTURE = Path(__file__).parent / "fixtures" / "market_sim_v1.json"


def roster():
    """Agents that between them send every order type the engine has, and amends."""
    return [
        SymmetricMaker(
            name="maker", half_spread_ticks=2, size=100, interval_ms=500, max_inventory=3_000
        ),
        SymmetricMaker(
            name="iceberg maker",
            order_type="iceberg",
            display=100,
            half_spread_ticks=2,
            size=300,
            interval_ms=700,
            max_inventory=3_000,
            amend=True,
        ),
        AvellanedaStoikovMaker(
            name="post-only maker",
            order_type="post_only",
            size=100,
            interval_ms=600,
            max_inventory=3_000,
            amend=True,
        ),
        SymmetricMaker(
            name="peg maker",
            order_type="peg_primary",
            peg_offset_ticks=-1,
            size=100,
            interval_ms=900,
            max_inventory=3_000,
        ),
        SymmetricMaker(
            name="hidden maker",
            order_type="hidden",
            half_spread_ticks=1,
            size=100,
            interval_ms=800,
            max_inventory=3_000,
        ),
        TwapAgent(
            name="twap ioc",
            side="sell",
            quantity=3_000,
            start_s=40,
            end_s=200,
            slices=12,
            aggressive_type="ioc",
            limit_ticks=2,
        ),
        VwapAgent(
            name="vwap fok",
            side="buy",
            quantity=2_000,
            start_s=40,
            end_s=200,
            profile=[1, 2, 1],
            aggressive_type="fok",
            limit_ticks=3,
        ),
        PovAgent(
            name="pov midpoint",
            side="buy",
            quantity=2_000,
            rate=0.1,
            start_s=40,
            end_s=200,
            interval_ms=2_000,
            execution="passive",
            passive_type="peg_midpoint",
        ),
        ShortfallAgent(
            name="shortfall amend",
            side="sell",
            quantity=2_000,
            start_s=40,
            end_s=200,
            slices=8,
            execution="passive",
            amend=True,
        ),
        MomentumTrader(
            name="momentum stop",
            interval_ms=1_000,
            lookback_ms=10_000,
            threshold_bps=0.5,
            aggressive_type="stop",
            stop_ticks=1,
        ),
        MeanReversionTrader(
            name="reversion stop-limit",
            interval_ms=1_500,
            lookback_ms=20_000,
            threshold_bps=0.5,
            aggressive_type="stop_limit",
            stop_ticks=1,
            limit_ticks=2,
        ),
        RetailFlow(name="retail", interval_ms=300, max_lots=100, passive_type="hidden"),
        RetailFlow(
            name="retail pegs",
            interval_ms=700,
            max_lots=50,
            passive_type="peg_midpoint",
            aggressive_type="ioc",
            limit_ticks=1,
        ),
    ]


def user_orders():
    return [
        {"action": "submit", "ref": "open", "at_ms": 5_000, "side": "buy", "price": 9_950,
         "quantity": 100},
        {"action": "submit", "ref": "stop-in-call", "at_ms": 6_000, "side": "sell",
         "type": "stop", "stop_price": 9_000, "quantity": 100},
        {"action": "amend", "ref": "open", "at_ms": 10_000, "price": 9_960, "quantity": 100},
        {"action": "submit", "ref": "bid", "at_ms": 25_000, "side": "buy", "price": 9_700,
         "quantity": 100},
        {"action": "amend", "ref": "bid", "at_ms": 30_000, "price": 9_705, "quantity": 200},
        {"action": "submit", "ref": "hidden", "at_ms": 31_000, "side": "sell", "type": "hidden",
         "price": 10_300, "quantity": 100},
        {"action": "submit", "ref": "mid", "at_ms": 32_000, "side": "buy",
         "type": "peg_midpoint", "price": 9_500, "quantity": 100},
        {"action": "submit", "ref": "stop", "at_ms": 33_000, "side": "buy", "type": "stop",
         "stop_price": 10_100, "quantity": 100},
        {"action": "submit", "ref": "iceberg", "at_ms": 34_000, "side": "sell",
         "type": "iceberg", "price": 10_250, "quantity": 300, "display": 100},
        {"action": "submit", "ref": "take", "at_ms": 35_000, "side": "buy", "type": "market",
         "quantity": 100},
        {"action": "amend", "ref": "mid", "at_ms": 36_000, "price": 10_000, "quantity": 100},
        {"action": "cancel", "ref": "bid", "at_ms": 150_000},
        {"action": "cancel", "ref": "bid", "at_ms": 151_000},
    ]  # fmt: skip


FEES = Fees(maker_bps=-0.5, taker_bps=2.5, per_order=3)


def every_type(seed=7, matching="price_time", fees=FEES, user=True):
    return SimulationConfig(
        seed=seed,
        market=Market(matching=matching, fees=fees),
        session=Session(
            pre_open_s=20,
            continuous_s=200,
            closing_auction_s=20,
            auctions=[{"at_s": 120, "call_s": 10}],
        ),
        agents=roster(),
        user=UserParticipant(name="You", orders=user_orders()) if user else None,
    )


class Recording(Simulation):
    """Keeps the live book's L3 at every snapshot, to hold the rebuilt view to."""

    def _on_snapshot(self, payload):
        self.seen = getattr(self, "seen", [])
        self.seen.append((self.book.stats().events, self.book.orders()))
        super()._on_snapshot(payload)


@pytest.fixture(scope="module")
def run():
    config = every_type()
    simulation = Recording(config)
    result = simulation.run()
    return config, result, simulation


def rows(result, part="tape"):
    block = result[part]
    return [dict(zip(block["columns"], row, strict=True)) for row in block["rows"]]


def user_events(result):
    return rows(result["user"], "events")


# ---------------------------------------------------------------------------
# Fees


def fee(notional, bps):
    """Fees round up, in the exchange's favour; rebates round toward zero."""
    centi = round(bps * 100)
    return -(-(notional * centi) // 1_000_000)


def test_fees_reconcile_cash_and_inventory_with_the_tape(run):
    config, result, simulation = run
    tape = rows(result)
    assert tape and all({"buyer_fee", "seller_fee"} <= set(t) for t in tape)
    charged = set()  # orders that already paid the per-order fee
    for t in tape:
        notional = t["price"] * t["quantity"]
        if t["aggressor"] == 0:  # an auction print: both sides pay the taker rate
            rates = (FEES.taker_bps, FEES.taker_bps)
        elif t["aggressor"] == Side.BUY:
            rates = (FEES.taker_bps, FEES.maker_bps)
        else:
            rates = (FEES.maker_bps, FEES.taker_bps)
        expected = []
        for order, rate in zip((t["buy_order"], t["sell_order"]), rates, strict=True):
            ticket = FEES.per_order if order not in charged else 0
            charged.add(order)
            expected.append(fee(notional, rate) + ticket)
        assert [t["buyer_fee"], t["seller_fee"]] == expected
    assert any(t["buyer_fee"] < 3 or t["seller_fee"] < 3 for t in tape)  # a rebate was paid
    mark = result["accounts"][0]["mark"]
    total_fees = total_cash = total_position = 0
    for account in result["accounts"]:
        index = account["agent"]
        position = cash = fees = 0
        for t in tape:
            if t["buyer"] == index:
                position += t["quantity"]
                cash -= t["price"] * t["quantity"]
                fees += t["buyer_fee"]
            if t["seller"] == index:
                position -= t["quantity"]
                cash += t["price"] * t["quantity"]
                fees += t["seller_fee"]
        assert (account["position"], account["cash"], account["fees"]) == (position, cash, fees)
        assert account["pnl_before_fees"] == cash + position * mark
        assert account["pnl"] == cash - fees + position * mark
        assert account["equity"] == account["capital"] + account["pnl"]
        total_fees += fees
        total_cash += cash
        total_position += position
    assert total_position == 0 and total_cash == 0
    # The book's ledger has the gross cash; the fees are the simulator's, never the book's.
    ledger = {a.participant: a for a in Book.load(simulation.book_log).accounts()}
    for account in result["accounts"]:
        row = ledger.get(account["participant"])
        assert ((row.position, row.cash) if row else (0, 0)) == (
            account["position"],
            account["cash"],
        )
    report = analytics.report(result, config.model_dump(mode="json"))
    assert report["market"]["fees"] == total_fees > 0
    for row in report["execution"]:
        if row.get("fills"):
            assert row["total_cost_bps"] == pytest.approx(row["slippage_bps"] + row["fee_bps"])
            assert row["fees"] == next(
                a["fees"] for a in result["accounts"] if a["agent"] == row["agent"]
            )


def test_without_fees_a_run_is_as_before():
    # A schedule of zeros charges nothing: pnl is the pnl before fees.
    result, _ = simulate(every_type(fees=Fees(), user=False))
    assert all(t["buyer_fee"] == t["seller_fee"] == 0 for t in rows(result))
    assert all(a["fees"] == 0 and a["pnl"] == a["pnl_before_fees"] for a in result["accounts"])


def test_the_fee_schedule_is_validated():
    for bad in [
        {"maker_bps": -11},
        {"taker_bps": -1},
        {"taker_bps": 101},
        {"maker_bps": -5, "taker_bps": 4},  # a net rebate
        {"taker_bps": 1.005},  # more than two decimals
        {"per_order": -1},
        {"per_order": 1_000_001},
    ]:
        with pytest.raises(ValidationError):
            Fees(**bad)
    assert Fees(maker_bps=-2.25, taker_bps=3).maker_bps == -2.25


# ---------------------------------------------------------------------------
# Every order type, under the book's invariants


@pytest.mark.parametrize("matching", ["price_time", "pro_rata"])
def test_every_order_type_reaches_the_book_and_its_invariants_hold(matching):
    config = every_type(seed=11, matching=matching)
    result, simulation = simulate(config)
    settings, events = decode_log(simulation.book_log)
    assert len(events) == result["book_events"]
    book = Book(settings["tick_size"], settings["lot_size"], settings["matching"])
    reference = ReferenceBook(settings["tick_size"], settings["lot_size"], settings["matching"])
    ledger = Ledger(settings["tick_size"], settings["lot_size"])
    kinds, types = set(), set()
    for event in events:
        reports = book.apply(event)
        # The engine and the Python reference agree on every event the run made.
        assert reports == reference.apply(event)
        # No fill beyond what was open, no fill of a closed order, fees aside the
        # book's cash and inventory reconcile; pegs keep their caps.
        ledger.take(event, reports)
        ledger.check(book)
        kinds.update(r.kind for r in reports)
        if event.kind == EventKind.SUBMIT:
            types.add(event.type)
    assert views(book) == views(reference)
    assert types == set(OrderType)
    assert {ReportKind.AMENDED, ReportKind.REPRICED, ReportKind.TRIGGERED} <= kinds
    assert ReportKind.REPLENISHED in kinds
    assert any(e.kind == EventKind.AMEND for e in events)
    # The simulator's own orders agree: never filled beyond their quantity, never after closing.
    for order in simulation.orders.values():
        filled = sum(q for _, q in order.fills)
        assert filled <= order.quantity
        if order.closed_at is not None:
            assert all(t <= order.closed_at for t, _ in order.fills)
        if order.status == "filled":
            assert filled == order.quantity and order.open == 0


def test_the_same_seed_gives_the_same_result_with_every_order_type(run):
    config, result, simulation = run
    again, other = simulate(config)
    assert again == result
    assert other.book_log == simulation.book_log
    changed, _ = simulate(every_type(seed=8))
    assert changed["result_sha256"] != result["result_sha256"]


def test_stops_and_pegs_leave_when_continuous_trading_stops(run):
    _, result, simulation = run
    calls = [p for p in result["phases"] if p["phase"] in ("auction", "closing_auction", "halted")]
    assert calls
    tape = rows(result)
    for phase in calls:
        end = next(
            (p["time_ms"] for p in result["phases"] if p["time_ms"] > phase["time_ms"]),
            None,
        )
        # Nothing prints in continuous trading while a call or halt lasts.
        assert not [
            t
            for t in tape
            if t["venue"] == "continuous" and phase["time_ms"] < t["time_ms"] < (end or 10**12)
        ]
    stopped = [
        o
        for o in simulation.orders.values()
        if o.reason == Code.CONTINUOUS_ONLY and o.status == "cancelled"
    ]
    assert stopped and all(
        o.type in (OrderType.STOP, OrderType.STOP_LIMIT, OrderType.PEG_PRIMARY,
                   OrderType.PEG_MIDPOINT)
        for o in stopped
    )  # fmt: skip
    # An order that moved to a call kept the quantity the book cancelled, and the close
    # leaves nothing in the book, waiting or resting.
    for order in simulation.orders.values():
        filled = sum(q for _, q in order.fills)
        assert order.open == 0 and filled <= order.quantity
    assert simulation.book.orders() == [] and simulation.book.stops() == []


# ---------------------------------------------------------------------------
# The scripted user


def test_the_scripted_user_submits_amends_and_cancels(run):
    config, result, simulation = run
    user = result["user"]
    assert user["name"] == "You" and user["agent"] == len(config.agents)
    blotter = {o["ref"]: o for o in user["orders"]}
    assert set(blotter) == {o["ref"] for o in user_orders() if o["action"] == "submit"}
    events = user_events(result)
    by_ref = {}
    for e in events:
        by_ref.setdefault(e["ref"], []).append(e)
    # A stop cannot wait in a call; an amend cannot change a call order.
    assert blotter["stop-in-call"]["status"] == "rejected"
    assert blotter["stop-in-call"]["reason"] == Code.NOT_IN_CALL
    assert any(
        e["event"] == "amend_rejected" and e["reason"] == Code.AMEND_IN_CALL for e in by_ref["open"]
    )
    # The bid was amended in the book, then cancelled; the second cancel finds it closed.
    bid = [e["event"] for e in by_ref["bid"]]
    assert bid[:2] == ["accepted", "amended"] and "cancelled" in bid
    assert by_ref["bid"][1]["price"] == 9_705 and by_ref["bid"][1]["open"] == 200
    assert by_ref["bid"][-1]["event"] == "cancel_rejected"
    assert by_ref["bid"][-1]["reason"] == Reason.ORDER_CLOSED
    # A pegged order is priced by the book and refuses an amend.
    mid = [e["event"] for e in by_ref["mid"]]
    assert "repriced" in mid
    assert any(
        e["event"] == "amend_rejected" and e["reason"] == Reason.NOT_AMENDABLE
        for e in by_ref["mid"]
    )
    assert blotter["take"]["status"] == "filled" and blotter["take"]["filled"] == 100
    assert blotter["take"]["fees"] > 0 and blotter["take"]["average_price"] > 0
    # The user's account is one of the accounts, and its fills are on the tape.
    account = result["accounts"][-1]
    assert account["kind"] == "user" and account["agent"] == user["agent"]
    bought = sum(t["quantity"] for t in rows(result) if t["buyer"] == user["agent"])
    assert account["bought"] == bought >= 100
    summary = result["orders"][-1]
    assert summary["agent"] == user["agent"] and summary["orders"] == len(blotter)


def test_the_scripted_user_is_refused_by_tick_lot_band_and_session_rules():
    orders = [
        {"action": "submit", "ref": "tick", "at_ms": 30_000, "side": "buy", "price": 9_901,
         "quantity": 10},
        {"action": "submit", "ref": "lot", "at_ms": 30_000, "side": "buy", "price": 9_900,
         "quantity": 15},
        {"action": "submit", "ref": "band", "at_ms": 30_000, "side": "buy", "price": 5_000,
         "quantity": 10},
        {"action": "submit", "ref": "call-tick", "at_ms": 1_000, "side": "buy", "price": 9_903,
         "quantity": 10},
        {"action": "submit", "ref": "late", "at_ms": 60_000, "side": "buy", "price": 9_900,
         "quantity": 10},
        {"action": "submit", "ref": "display", "at_ms": 30_000, "side": "sell",
         "type": "iceberg", "price": 10_500, "quantity": 30, "display": 15},
        {"action": "submit", "ref": "ok", "at_ms": 30_000, "side": "buy", "price": 9_800,
         "quantity": 10},
        {"action": "amend", "ref": "ok", "at_ms": 31_000, "price": 9_801, "quantity": 10},
    ]  # fmt: skip
    config = SimulationConfig(
        seed=1,
        market=Market(tick_size=5, lot_size=10),
        session=Session(pre_open_s=10, continuous_s=40, closing_auction_s=10),
        agents=[
            SymmetricMaker(name="maker", size=100, interval_ms=1_000, max_inventory=2_000),
            RetailFlow(name="retail", interval_ms=700, max_lots=20),
        ],
        user=UserParticipant(orders=orders),
    )
    result, _ = simulate(config)
    blotter = {o["ref"]: o for o in result["user"]["orders"]}
    assert blotter["tick"]["reason"] == Reason.TICK_SIZE
    assert blotter["lot"]["reason"] == Reason.LOT_SIZE
    assert blotter["band"]["reason"] == Code.PRICE_BAND
    assert blotter["call-tick"]["reason"] == Reason.TICK_SIZE  # checked before the call too
    assert blotter["late"]["reason"] == Code.SESSION_CLOSED
    assert blotter["display"]["reason"] == Reason.INVALID_DISPLAY
    assert all(blotter[r]["status"] == "rejected" for r in blotter if r != "ok")
    assert blotter["ok"]["status"] in ("open", "cancelled", "filled")
    refused = [e for e in user_events(result) if e["event"] == "amend_rejected"]
    assert [(e["ref"], e["reason"]) for e in refused] == [("ok", Reason.TICK_SIZE)]
    outcomes = result["orders"][-1]["outcomes"]
    assert outcomes[f"rejected:{int(Reason.TICK_SIZE)}"] == 2
    assert outcomes[f"amend_rejected:{int(Reason.TICK_SIZE)}"] == 1


def test_the_scripted_user_is_validated_for_shape_references_and_time():
    base = {"action": "submit", "ref": "a", "at_ms": 1_000, "side": "buy", "price": 100,
            "quantity": 1}  # fmt: skip
    session = Session(pre_open_s=10, continuous_s=40, closing_auction_s=10)
    for orders in [
        [base, base],  # a reference used twice
        [{"action": "cancel", "ref": "a", "at_ms": 2_000}],  # nothing to cancel
        [base, {"action": "amend", "ref": "a", "at_ms": 500, "price": 100, "quantity": 1}],
        [base | {"at_ms": 60_001}],  # after the session
        [base | {"type": "teleport"}],
        [base | {"ref": "has space"}],
        [base | {"ref": f"r{i}"} for i in range(MAX_USER_ORDERS + 1)],
    ]:
        with pytest.raises(ValidationError):
            SimulationConfig(session=session, user={"orders": orders})
    with pytest.raises(ValidationError):  # the user's name is an agent's
        SimulationConfig(user={"name": "Retail flow"})
    plain = SimulationConfig(session=session)
    users = SimulationConfig(session=session, user={"orders": [base]})
    assert expected_events(users) == expected_events(plain) + 2


def test_agent_order_types_are_validated():
    with pytest.raises(ValidationError):  # a pegged order cannot be amended
        SymmetricMaker(name="m", order_type="peg_primary", amend=True)
    # Makers peg passively, or their two pegs could meet and trade with each other.
    with pytest.raises(ValidationError):
        SymmetricMaker(name="m", order_type="peg_primary", peg_offset_ticks=1)
    with pytest.raises(ValidationError):  # stops are for signal traders
        RetailFlow(name="r", aggressive_type="stop")
    with pytest.raises(ValidationError):
        TwapAgent(name="t", passive_type="peg_midpoint", amend=True)
    with pytest.raises(ValidationError):  # the display is whole lots
        SimulationConfig(
            market=Market(lot_size=10),
            agents=[SymmetricMaker(name="m", order_type="iceberg", size=100, display=15)],
        )


# ---------------------------------------------------------------------------
# L3


def test_the_l3_view_rebuilt_from_the_log_is_the_book_at_each_snapshot(run):
    _, result, simulation = run
    snapshots = rows(result, "snapshots")
    assert len(snapshots) == len(simulation.seen) > 100
    packed = l3.pack(simulation.book_log)
    log = l3.unpack(packed, result["book_log_sha256"])
    assert log == simulation.book_log
    for k, (snap, (events, orders)) in enumerate(zip(snapshots, simulation.seen, strict=True)):
        assert snap["book_events"] == events
        if k % 7:
            continue
        book = l3.book_at(log, events)
        assert book.orders() == orders
        if snap["phase"] == "continuous":
            # The stored L2 snapshot is the visible part of the same book.
            depth = [lv for lv in book.depth() if lv.visible > 0]
            bids = [[lv.price, lv.visible] for lv in depth if lv.side == Side.BUY]
            asks = [[lv.price, lv.visible] for lv in depth if lv.side == Side.SELL]
            levels = len(snap["bids"]), len(snap["asks"])
            assert (bids[: levels[0]], asks[: levels[1]]) == (snap["bids"], snap["asks"])


def test_l3_queue_positions_follow_price_time_priority(run):
    _, result, simulation = run
    _, events = decode_log(simulation.book_log)
    book = Book(1, 1)
    checked = 0
    for event in events:
        before = book.orders()
        reports = book.apply(event)
        # Positions count 0, 1, ... within a level: the displayed tier by time, then the hidden.
        levels = {}
        for o in book.orders():
            levels.setdefault((o.side, o.price), []).append(o)
        for queue in levels.values():
            assert [o.position for o in queue] == list(range(len(queue)))
            tiers = [o.visible == 0 for o in queue]
            assert tiers == sorted(tiers)
            for tier in (False, True):
                stamps = [o.priority for o in queue if (o.visible == 0) == tier]
                assert stamps == sorted(stamps)
        # A submit that trades first, before anything else moves, meets the head of
        # the best opposite queue.
        fills = [r for r in reports if r.kind == ReportKind.FILL]
        lead = reports[: reports.index(fills[0])] if fills else []
        own = reports[0].order_id
        if (
            event.kind == EventKind.SUBMIT
            and fills
            and fills[0].order_id == own
            and all(r.order_id == own for r in lead)
            and {r.kind for r in lead} <= {ReportKind.ACCEPTED, ReportKind.REPRICED}
        ):
            head = next(o for o in before if o.order_id == fills[0].resting_order)
            assert head.position == 0
            checked += 1
    assert checked > 100


def test_the_l3_view_keeps_hidden_quantity_private(run):
    config, result, simulation = run
    document = config.model_dump(mode="json")
    snapshots = rows(result, "snapshots")
    log = simulation.book_log
    mine = {i for o in result["user"]["orders"] for i in o["order_ids"]}
    seen_hidden = seen_own_hidden = seen_reserve = 0
    for index, snap in enumerate(snapshots):
        if snap["phase"] != "continuous" or index % 5:
            continue
        view = l3.view(result, document, log, index, levels=20)
        assert view["available"] and view["index"] == index
        book = {o.order_id: o for o in l3.book_at(log, snap["book_events"]).orders()}
        for row in view["orders"]:
            order = book[row["order_id"]]
            assert row["mine"] == (row["order_id"] in mine)
            assert row["position"] == order.position and row["price"] == order.price
            if row["mine"]:
                assert row["quantity"] == order.quantity and row["ref"]
                seen_own_hidden += row["hidden"]
            elif order.visible == 0:
                assert row["hidden"] and row["quantity"] is None and row["visible"] == 0
                seen_hidden += 1
            else:
                # Others' displayed orders show only what is displayed, never an iceberg's reserve.
                assert row["quantity"] == row["visible"] == order.visible
                seen_reserve += order.quantity > order.visible
        sides = {(r["side"], r["level"]) for r in view["orders"] if not r["mine"]}
        assert all(level < 20 for _, level in sides)
    assert seen_hidden and seen_own_hidden and seen_reserve


def test_the_l3_view_in_a_call_says_the_orders_wait_in_the_auction(run):
    config, result, simulation = run
    snapshots = rows(result, "snapshots")
    index = next(i for i, s in enumerate(snapshots) if s["phase"] == "pre_open")
    view = l3.view(result, config.model_dump(mode="json"), simulation.book_log, index, levels=5)
    assert view["available"] and view["phase"] == "pre_open"
    assert view["orders"] == [] and "call" in view["note"]


# ---------------------------------------------------------------------------
# Simulations stored under market model 1


def v1():
    return json.loads(FIXTURE.read_text())


def test_a_market_model_1_configuration_reruns_to_the_same_tape():
    fixture = v1()
    stored = fixture["stored"]
    assert stored["market_model_version"] == 1
    config = SimulationConfig.model_validate(stored["config"])
    result, _ = simulate(config)
    assert result["market_model_version"] == 2
    old, new = stored["tape"]["rows"], result["tape"]["rows"]
    assert [row[:11] for row in new] == old and len(old) == 25
    assert [row[:8] for row in result["snapshots"]["rows"]] == stored["snapshots"]["rows"]
    # Analytics read the old document, without fees.
    report = analytics.report(stored, stored["config"])
    assert report["market"]["trades"] == 25 and report["market"]["fees"] == 0
    assert all(p["fees"] == 0 for p in report["participants"])


def test_a_market_model_1_simulation_still_loads(client):
    from quanta.db.models import Artifact
    from quanta.db.session import engine
    from quanta.services import market_sim
    from sqlmodel import Session as DB

    markets = "/api/v1/simulator/markets"
    made = client.post(
        markets,
        json=SimulationConfig(
            seed=2,
            session=Session(pre_open_s=5, continuous_s=20, closing_auction_s=5),
            agents=[SymmetricMaker(name="m", size=100, interval_ms=1_000)],
        ).model_dump(mode="json"),
    ).json()
    fixture = v1()
    data = json.dumps(fixture["stored"], sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(data).hexdigest() == fixture["stored_sha256"]
    with DB(engine) as db:
        owner = db.get(Artifact, made["id"]).owner
        sha256 = market_sim._keep(data)
        db.add(
            Artifact(
                id="v1-simulation",
                owner=owner,
                kind="market_simulation",
                sha256=sha256,
                size=len(data),
                media_type="application/json",
                storage_ref=f"simulations/{sha256[:2]}/{sha256}",
                producer_kind="market_simulation",
                producer_id="v1-simulation",
                provenance=fixture["provenance"],
            )
        )
        db.commit()
    path = f"{markets}/v1-simulation"
    detail = client.get(path).json()
    assert detail["market_model_version"] == 1 and detail["user"] is None
    assert detail["l3_available"] is False and len(detail["accounts"]) == 2
    tape = client.get(f"{path}/tape").json()
    assert tape["total"] == 25 and "buyer_fee" not in tape["rows"][0]
    assert client.get(f"{path}/snapshots", params={"limit": 2}).json()["rows"]
    report = client.get(f"{path}/analytics").json()
    assert report["market"]["trades"] == 25
    # No book log: order-flow imbalance is sampled from the snapshots, per-event horizons
    # are unavailable, and the time horizons are measured.
    micro = report["microstructure"]
    assert micro["source"] == "snapshots" and "market model 1" in micro["note"]
    assert {h["unit"] for h in micro["horizons"]} == {"ms"}
    assert all(p["adverse_selection"]["available"] for p in report["participants"])
    view = client.get(f"{path}/l3", params={"index": 3}).json()
    assert view["available"] is False and "market model 1" in view["note"]
    assert client.post(f"{path}/replay").status_code == 409
    assert {s["id"] for s in client.get(markets).json()} == {made["id"], "v1-simulation"}


def test_the_api_stores_the_log_for_l3_and_counts_it_toward_the_quota(client):
    from quanta.db.models import Artifact
    from quanta.db.session import engine
    from quanta.services import market_sim
    from sqlmodel import Session as DB

    markets = "/api/v1/simulator/markets"
    defaults = client.get(f"{markets}/defaults").json()
    assert defaults["limits"]["fees"] == {
        "maker_bps": [-10, 100],
        "taker_bps": [0, 100],
        "per_order": [0, 1_000_000],
    }
    assert defaults["limits"]["user_orders"] == MAX_USER_ORDERS
    assert defaults["limits"]["l3_levels"] == l3.MAX_LEVELS
    assert defaults["codes"]["CONTINUOUS_ONLY"] == 107
    assert "peg_midpoint" in defaults["order_types"]
    config = every_type(seed=3)
    config = config.model_copy(
        update={"session": Session(pre_open_s=20, continuous_s=60, closing_auction_s=20)}
    )
    payload = config.model_dump(mode="json")
    payload["user"]["orders"] = [o for o in payload["user"]["orders"] if o["at_ms"] < 80_000]
    created = client.post(markets, json=payload)
    assert created.status_code == 201, created.text
    made = created.json()
    with DB(engine) as db:
        row = db.get(Artifact, made["id"])
        stored = json.loads(market_sim._path(row.sha256).read_bytes())
    packed = stored["book_log"]
    assert packed["encoding"] == "zlib+base64"
    log = zlib.decompress(base64.b64decode(packed["data"]))
    assert hashlib.sha256(log).hexdigest() == stored["book_log_sha256"]
    # The packed log is part of the stored bytes the quota counts.
    assert made["size"] == row.size == len(market_sim._path(row.sha256).read_bytes())
    assert len(packed["data"]) < len(log) / 3
    detail = client.get(f"{markets}/{made['id']}").json()
    assert detail["l3_available"] is True and detail["user"]["name"] == "You"
    assert "book_log" not in detail
    snaps = client.get(f"{markets}/{made['id']}/snapshots", params={"limit": 200}).json()["rows"]
    index = next(i for i, s in enumerate(snaps) if s["phase"] == "continuous" and s["bids"])
    view = client.get(f"{markets}/{made['id']}/l3", params={"index": index, "levels": 3}).json()
    assert view["available"] is True and view["simulated"] is True
    assert view["time_ms"] == snaps[index]["time_ms"]
    assert all(r["level"] < 3 or r["mine"] for r in view["orders"])
    assert client.get(f"{markets}/{made['id']}/l3", params={"index": 10**6}).status_code == 404
    assert client.get(f"{markets}/{made['id']}/l3", params={"levels": 0}).status_code == 422
    assert client.post(f"{markets}/{made['id']}/replay").json()["identical"] is True
