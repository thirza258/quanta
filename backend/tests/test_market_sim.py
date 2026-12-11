"""The market simulator (docs/MARKET_SIMULATOR.md): seeded agents around the M9 book.

- the same seed and configuration give the same tape, snapshots and analytics;
- agents act only on the past;
- every participant's cash and inventory reconcile with the tape;
- the order book's invariants hold under agent flow, and the C++ book agrees with
  the Python reference on every event the simulation made;
- the agents follow their models; sessions, auctions, bands and halts behave as
  specified; the hard limits refuse with their codes.
"""

import json

import pytest
from pydantic import ValidationError
from quanta.domain.marketsim import analytics, models
from quanta.domain.marketsim.config import (
    MAX_AGENTS,
    AvellanedaStoikovMaker,
    Code,
    Market,
    MeanReversionTrader,
    MomentumTrader,
    Output,
    PovAgent,
    RetailFlow,
    Session,
    ShortfallAgent,
    SimulationConfig,
    SimulationLimit,
    SymmetricMaker,
    TwapAgent,
    VwapAgent,
)
from quanta.domain.marketsim.simulation import Simulation, simulate
from quanta.engine.orderbook import Book, Matching, decode_log
from reference.orderbook import ReferenceBook
from test_orderbook import Ledger, views


def agents(**overrides):
    base = [
        SymmetricMaker(
            name="maker", half_spread_ticks=2, size=100, interval_ms=500, max_inventory=3_000
        ),
        AvellanedaStoikovMaker(
            name="as", size=100, interval_ms=500, max_inventory=3_000, reaction_delay_ms=20
        ),
        TwapAgent(name="twap", side="sell", quantity=3_000, start_s=60, end_s=300, slices=12),
        VwapAgent(
            name="vwap",
            side="buy",
            quantity=2_000,
            start_s=60,
            end_s=300,
            profile=[3, 2, 1, 1, 2, 3],
        ),
        PovAgent(
            name="pov",
            side="buy",
            quantity=4_000,
            rate=0.1,
            start_s=60,
            end_s=300,
            interval_ms=2_000,
        ),
        ShortfallAgent(
            name="is",
            side="sell",
            quantity=2_000,
            start_s=60,
            end_s=300,
            slices=8,
            risk_aversion=1e-5,
        ),
        MomentumTrader(
            name="momentum",
            interval_ms=1_000,
            lookback_ms=10_000,
            threshold_bps=2,
            data_delay_ms=300,
            information="l2",
        ),
        MeanReversionTrader(
            name="reversion",
            interval_ms=1_500,
            lookback_ms=20_000,
            threshold_bps=3,
            execution="passive",
        ),
        RetailFlow(name="retail", interval_ms=300, max_lots=100, data_delay_ms=150),
    ]
    return [overrides.get(a.name, a) for a in base]


def small(seed=3, market=None, session=None, roster=None, **extra):
    return SimulationConfig(
        seed=seed,
        market=market or Market(),
        session=session or Session(pre_open_s=30, continuous_s=300, closing_auction_s=30),
        agents=roster or agents(),
        **extra,
    )


@pytest.fixture(scope="module")
def baseline():
    config = small()
    result, sim = simulate(config, trace=True)
    return config, result, sim


def rows(result, part="tape"):
    block = result[part]
    return [dict(zip(block["columns"], row, strict=True)) for row in block["rows"]]


# ---------------------------------------------------------------------------
# Reproducibility


def test_each_seed_gives_identical_tapes_and_analytics(baseline):
    config, result, _ = baseline
    again, _ = simulate(config)
    assert again == result
    assert again["result_sha256"] == result["result_sha256"]
    document = config.model_dump(mode="json")
    assert analytics.report(again, document) == analytics.report(result, document)
    # Another seed is another market.
    other, _ = simulate(small(seed=4))
    assert other["tape"]["rows"] != result["tape"]["rows"]
    assert other["result_sha256"] != result["result_sha256"]
    assert len(result["tape"]["rows"]) > 300 and result["stopped"] is None


def test_a_stored_configuration_replays_bit_for_bit(baseline):
    config, result, sim = baseline
    stored = json.loads(json.dumps(config.model_dump(mode="json")))
    replayed, again = simulate(SimulationConfig.model_validate(stored))
    assert replayed["result_sha256"] == result["result_sha256"]
    assert again.book_log == sim.book_log
    # The record names the model, the book rules and the engine it ran under.
    assert (result["market_model_version"], result["book_rules_version"]) == (2, 3)
    assert result["engine_abi"] == 3


# ---------------------------------------------------------------------------
# Causality


def test_agents_see_only_the_past(baseline):
    config, _, sim = baseline
    assert len(sim.trace) > 1_000
    for index, time, view, _actions in sim.trace:
        spec = config.agents[index]
        assert view.time == time
        assert view.as_of == time - spec.data_delay_ms
        assert view.seen <= view.as_of
        if spec.information == "trades":
            assert view.bid == view.ask == 0
        if spec.information != "l2":
            assert view.depth == ()


def test_the_future_does_not_change_the_past(baseline):
    # An extra agent that first acts at 200 s leaves everything before 200 s as it was.
    config, result, _ = baseline
    late = TwapAgent(name="late", side="buy", quantity=5_000, start_s=200, end_s=300, slices=5)
    changed, _ = simulate(small(roster=agents() + [late]))
    before = [r for r in result["tape"]["rows"] if r[0] < 200_000]
    assert [r for r in changed["tape"]["rows"] if r[0] < 200_000] == before
    assert len(before) > 100
    after_a = [r for r in result["tape"]["rows"] if r[0] >= 200_000]
    after_b = [r for r in changed["tape"]["rows"] if r[0] >= 200_000]
    assert after_a != after_b


# ---------------------------------------------------------------------------
# Accounting and the book's invariants


def test_cash_and_inventory_reconcile_with_the_tape_for_every_participant(baseline):
    config, result, sim = baseline
    tape = rows(result)
    mark = tape[-1]["price"]  # the closing auction's price
    assert result["auctions"][-1]["kind"] == "closing" and result["auctions"][-1]["price"] == mark
    total_position = total_cash = 0
    for account in result["accounts"]:
        index = account["agent"]
        position = cash = trade_pnl = 0
        for t in tape:
            if t["buyer"] == index:
                position += t["quantity"]
                cash -= t["price"] * t["quantity"]
                trade_pnl += t["quantity"] * (mark - t["price"])
            if t["seller"] == index:
                position -= t["quantity"]
                cash += t["price"] * t["quantity"]
                trade_pnl += t["quantity"] * (t["price"] - mark)
        assert (account["position"], account["cash"], account["mark"]) == (position, cash, mark)
        # Cash plus inventory at the mark is the starting capital plus the trades' P&L.
        capital = round(config.agents[index].capital * config.market.price_scale)
        assert account["capital"] == capital
        assert capital + account["cash"] + account["position"] * mark == capital + trade_pnl
        assert account["equity"] == capital + trade_pnl and account["pnl"] == trade_pnl
        total_position += position
        total_cash += cash
    assert total_position == 0 and total_cash == 0
    # The book's own ledger, rebuilt from its log, says the same.
    ledger = {a.participant: a for a in Book.load(sim.book_log).accounts()}
    for account in result["accounts"]:
        row = ledger.get(account["participant"])
        assert ((row.position, row.cash) if row else (0, 0)) == (
            account["position"],
            account["cash"],
        )


@pytest.mark.parametrize("matching", ["price_time", "pro_rata"])
def test_the_book_invariants_hold_under_agent_flow(matching):
    config = small(
        seed=11,
        market=Market(matching=matching),
        session=Session(
            pre_open_s=20,
            continuous_s=120,
            closing_auction_s=20,
            auctions=[{"at_s": 70, "call_s": 10}],
        ),
    )
    result, sim = simulate(config)
    settings, events = decode_log(sim.book_log)
    assert len(events) == result["book_events"] > 500
    book = Book(settings["tick_size"], settings["lot_size"], settings["matching"])
    reference = ReferenceBook(settings["tick_size"], settings["lot_size"], settings["matching"])
    assert settings["matching"] == (Matching.PRO_RATA if matching == "pro_rata" else 0)
    ledger = Ledger(settings["tick_size"], settings["lot_size"])
    for event in events:
        reports = book.apply(event)
        assert reports == reference.apply(event)
        ledger.take(event, reports)
        ledger.check(book)
    assert views(book) == views(reference)
    assert ledger.filled > 0 and ledger.cancelled > 0


# ---------------------------------------------------------------------------
# The agents follow their models


def test_the_avellaneda_stoikov_agent_quotes_the_closed_form(baseline):
    config, _, sim = baseline
    index = next(i for i, a in enumerate(config.agents) if a.kind == "avellaneda_stoikov")
    spec, end = config.agents[index], (30 + 300) * 1000
    checked = 0
    for agent, time, view, actions in sim.trace:
        if agent != index or view.phase in ("halted", "closed"):
            continue
        quote = models.avellaneda_stoikov(
            view.price_hint(),
            view.position,
            spec.gamma,
            spec.sigma,
            spec.k,
            max(0, end - time) / 1000,
            config.market.tick_size,
        )
        for action in actions:
            if hasattr(action, "side"):
                assert action.price == (quote.bid if action.side == 1 else quote.ask)
                checked += 1
    assert checked > 50


def test_execution_agents_work_their_schedules(baseline):
    config, result, sim = baseline
    by_name = {a.spec.name: a for a in sim.agents}
    assert by_name["twap"].children == models.twap_schedule(3_000, 12, 1)
    assert by_name["vwap"].children == models.vwap_schedule(2_000, [3, 2, 1, 1, 2, 3], 1)
    assert by_name["is"].children == models.almgren_chriss_schedule(
        2_000, 240.0, 8, 2.0, 0.05, 0.0, 1e-5, 1
    )
    # Front-loaded: the Almgren-Chriss trader sells faster than TWAP would.
    assert by_name["is"].children[0] > 2_000 / 8
    # Each aggressive decision tops filled-plus-open up to the slice's target.
    for name in ("twap", "vwap", "is"):
        agent = by_name[name]
        for index, time, view, actions in sim.trace:
            if index != agent.index or view.phase != "continuous" or time >= agent.end:
                continue
            j = max(k for k, t in enumerate(agent.times) if t <= time)
            done = view.bought if agent.side == 1 else view.sold
            pending = sum(o.open for o in view.orders)
            sent = sum(a.quantity for a in actions if hasattr(a, "quantity"))
            assert sent == max(0, agent.targets[j] - done - pending)
    report = analytics.report(result, config.model_dump(mode="json"))
    execution = {row["name"]: row for row in report["execution"]}
    for name in ("twap", "vwap", "is"):
        assert execution[name]["fill_rate"] == 1.0
    # POV holds its share of the volume traded while it worked.
    assert execution["pov"]["participation"] == pytest.approx(0.1, abs=0.02)


# ---------------------------------------------------------------------------
# Sessions, auctions, bands and halts


def test_the_session_runs_pre_open_auction_continuous_closing_auction_closed(baseline):
    _, result, _ = baseline
    assert [(p["time_ms"], p["phase"], p["cause"]) for p in result["phases"]] == [
        (0, "pre_open", "session"),
        (30_000, "continuous", "opening"),
        (330_000, "closing_auction", "session"),
        (360_000, "closed", "session"),
    ]
    opening, closing = result["auctions"]
    assert (opening["kind"], opening["time_ms"]) == ("opening", 30_000)
    assert (closing["kind"], closing["time_ms"]) == ("closing", 360_000)
    tape = rows(result)
    for t in tape:
        if t["venue"] == "continuous":
            assert 30_000 <= t["time_ms"] < 330_000 and t["aggressor"] in (1, 2)
        else:
            assert t["aggressor"] == 0 and t["time_ms"] in (30_000, 360_000)
            assert t["price"] == (opening if t["venue"] == "opening" else closing)["price"]
    assert sum(t["quantity"] for t in tape if t["venue"] == "opening") == opening["volume"] > 0
    assert sum(t["quantity"] for t in tape if t["venue"] == "closing") == closing["volume"] > 0
    # Snapshots during a call show the indicative price; L2 is only in continuous trading.
    snaps = rows(result, "snapshots")
    assert any(s["indicative_price"] for s in snaps if s["phase"] == "pre_open")
    assert all(s["indicative_price"] is None for s in snaps if s["phase"] == "continuous")


def test_on_demand_auctions_and_halts():
    config = small(
        session=Session(
            pre_open_s=30,
            continuous_s=300,
            closing_auction_s=30,
            auctions=[{"at_s": 150, "call_s": 20}],
            halts=[{"at_s": 250, "duration_s": 15}],
        ),
        market=Market(reopen_auction_s=10),
    )
    result, _ = simulate(config)
    phases = [(p["time_ms"], p["phase"], p["cause"]) for p in result["phases"]]
    assert phases[1:7] == [
        (30_000, "continuous", "opening"),
        (150_000, "auction", "on_demand"),
        (170_000, "continuous", "intraday"),
        (250_000, "halted", "scheduled_halt"),
        (265_000, "auction", "reopening"),
        (275_000, "continuous", "reopening"),
    ]
    assert [(a["time_ms"], a["kind"]) for a in result["auctions"]] == [
        (30_000, "opening"),
        (170_000, "intraday"),
        (275_000, "reopening"),
        (360_000, "closing"),
    ]
    # Nothing trades in a call or a halt; an auction prints only at its uncross.
    for t in rows(result):
        assert not 150_000 <= t["time_ms"] < 170_000
        assert not 250_000 <= t["time_ms"] < 275_000
        if t["venue"] in ("intraday", "reopening"):
            assert t["time_ms"] in (170_000, 275_000)
    # Orders that reached the exchange during the halt were refused with HALTED.
    halted = sum(o["outcomes"].get(f"rejected:{int(Code.HALTED)}", 0) for o in result["orders"])
    assert halted > 0


def test_static_price_bands_refuse_limit_orders_outside_them():
    # A 4 bps band around 10000 is 9996..10004; retail limits reach 10 ticks away.
    result, _ = simulate(small(market=Market(static_band_bps=4, volatility_band_bps=None)))
    refused = sum(
        o["outcomes"].get(f"rejected:{int(Code.PRICE_BAND)}", 0) for o in result["orders"]
    )
    assert refused > 0
    assert all(9_996 <= row[1] <= 10_004 for row in result["tape"]["rows"] if row[6] == "opening")


def test_a_trade_outside_the_dynamic_band_interrupts_into_a_volatility_auction():
    big = RetailFlow(name="retail", interval_ms=300, max_lots=2_000, market_share=0.6)
    result, _ = simulate(
        small(
            market=Market(volatility_band_bps=3, volatility_auction_s=5), roster=agents(retail=big)
        )
    )
    interruptions = [
        p for p in result["phases"] if p["cause"] == "volatility" and p["phase"] == "auction"
    ]
    assert interruptions
    volatility = [a for a in result["auctions"] if a["kind"] == "volatility"]
    assert len(volatility) == len(interruptions)
    for phase, auction in zip(interruptions, volatility, strict=True):
        assert auction["time_ms"] == phase["time_ms"] + 5_000


def test_the_circuit_breaker_halts_once_then_reopens_by_auction():
    big = RetailFlow(name="retail", interval_ms=300, max_lots=2_000, market_share=0.6)
    result, _ = simulate(
        small(
            market=Market(
                volatility_band_bps=None, circuit_breaker_bps=5, halt_s=20, reopen_auction_s=10
            ),
            roster=agents(retail=big),
        )
    )
    breaks = [p for p in result["phases"] if p["cause"] == "circuit_breaker"]
    assert len(breaks) == 1
    at = breaks[0]["time_ms"]
    phases = [(p["time_ms"], p["phase"], p["cause"]) for p in result["phases"]]
    assert (at + 20_000, "auction", "reopening") in phases
    assert (at + 30_000, "continuous", "reopening") in phases


# ---------------------------------------------------------------------------
# Hard limits


def test_hard_limits_refuse_with_their_codes():
    many = [RetailFlow(name=f"retail {i}", interval_ms=60_000) for i in range(MAX_AGENTS + 1)]
    cases = [
        (small(roster=many), Code.AGENT_LIMIT),
        (
            small(
                session=Session(pre_open_s=2 * 3600, continuous_s=3 * 3600, closing_auction_s=0),
                max_events=150_000,
                roster=[RetailFlow(name="r", interval_ms=60_000)],
            ),
            Code.SESSION_LIMIT,
        ),
        # 1060 s of snapshots every 100 ms is 10 601 snapshots.
        (
            small(
                output=Output(snapshot_interval_ms=100),
                session=Session(pre_open_s=30, continuous_s=1_000, closing_auction_s=30),
            ),
            Code.SNAPSHOT_LIMIT,
        ),
        (small(max_events=10**9), Code.EVENT_LIMIT),
        (small(max_events=500), Code.EVENT_LIMIT),  # the agents would need far more
    ]
    for config, code in cases:
        with pytest.raises(SimulationLimit) as caught:
            Simulation(config)
        assert caught.value.code == code


def test_the_event_budget_stops_a_run_deterministically():
    config = small()
    first = Simulation(config)
    first.config = config.model_copy(update={"max_events": 800})
    result = first.run()
    assert result["stopped"]["code"] == int(Code.EVENT_LIMIT) == 110
    assert result["events"] == 800
    second = Simulation(config)
    second.config = first.config
    assert second.run() == result


def test_an_agent_at_its_open_order_limit_is_refused():
    # A maker allowed one open order wants two quotes: the second is refused.
    narrow = SymmetricMaker(
        name="maker",
        half_spread_ticks=2,
        size=100,
        interval_ms=500,
        max_inventory=3_000,
        max_open_orders=1,
    )
    result, _ = simulate(small(roster=agents(maker=narrow)))
    maker = result["orders"][0]
    assert maker["outcomes"].get(f"refused:{int(Code.OPEN_ORDER_LIMIT)}", 0) > 0


# ---------------------------------------------------------------------------
# Analytics


def test_every_report_is_labelled_simulated_and_decomposes_cost(baseline):
    config, result, _ = baseline
    report = analytics.report(result, config.model_dump(mode="json"))
    assert report["simulated"] is True and "Simulated" in report["label"]
    assert report["square_root_reference"]["assumptions"]["Y"] == 1.0
    assert report["square_root_reference"]["curve"]
    for row in report["execution"]:
        assert row["slippage_bps"] == pytest.approx(
            row["permanent_impact_bps"] + row["temporary_impact_bps"]
        )
        assert 0 < row["participation"] <= 1
        assert row["square_root_reference_bps"] > 0
    market = report["market"]
    assert market["volume"] == sum(r[2] for r in result["tape"]["rows"])
    assert market["average_quoted_spread"] >= 1
    makers = [p for p in report["participants"] if p["kind"].endswith(("maker", "stoikov"))]
    assert all(p["max_abs_inventory"] <= 3_000 + 100 for p in makers)


# ---------------------------------------------------------------------------
# The API: owner-scoped, synchronous, stored as M1 artifacts

MARKETS = "/api/v1/simulator/markets"


def api_config(**changes):
    config = small(
        session=Session(pre_open_s=20, continuous_s=120, closing_auction_s=20),
        roster=agents()[:3] + agents()[-1:],
    ).model_dump(mode="json")
    return config | changes


def test_the_api_runs_stores_pages_and_replays_a_simulation(client):
    from quanta.db.models import Artifact, TradingRun
    from quanta.db.session import engine
    from quanta.services import market_sim
    from sqlmodel import Session as DB
    from sqlmodel import select

    defaults = client.get(f"{MARKETS}/defaults").json()
    assert defaults["limits"]["agents"] == MAX_AGENTS and defaults["run"] == "synchronous"
    assert defaults["codes"]["EVENT_LIMIT"] == 110
    with DB(engine) as db:
        runs = len(db.exec(select(TradingRun)).all())

    created = client.post(MARKETS, json=api_config())
    assert created.status_code == 201, created.text
    assert created.headers["cache-control"] == "no-store"
    made = created.json()
    assert made["simulated"] is True and "Simulated" in made["label"]
    assert (made["market_model_version"], made["book_rules_version"]) == (2, 3)
    assert made["headline"]["trades"] > 0 and made["stopped"] is None

    listed = client.get(MARKETS).json()
    assert [s["id"] for s in listed] == [made["id"]]
    detail = client.get(f"{MARKETS}/{made['id']}").json()
    assert detail["config"]["seed"] == 3 and detail["phases"][0]["phase"] == "pre_open"
    assert len(detail["accounts"]) == 4

    page = client.get(f"{MARKETS}/{made['id']}/tape", params={"offset": 2, "limit": 5}).json()
    assert page["simulated"] is True and len(page["rows"]) == 5 and page["offset"] == 2
    assert page["total"] == made["headline"]["trades"]
    assert set(page["rows"][0]) >= {"time_ms", "price", "quantity", "buyer", "seller", "venue"}
    snaps = client.get(f"{MARKETS}/{made['id']}/snapshots", params={"limit": 3}).json()
    assert len(snaps["rows"]) == 3 and snaps["rows"][0]["phase"] == "pre_open"
    report = client.get(f"{MARKETS}/{made['id']}/analytics").json()
    assert report["simulated"] is True and report["market"]["trades"] == page["total"]
    assert client.get(f"{MARKETS}/{made['id']}/tape", params={"limit": 0}).status_code == 422

    replayed = client.post(f"{MARKETS}/{made['id']}/replay").json()
    assert replayed["identical"] is True
    assert replayed["replayed_sha256"] == made["result_sha256"]

    # One artifact row, its bytes kept and verified; paper trading untouched.
    with DB(engine) as db:
        row = db.get(Artifact, made["id"])
        assert (row.kind, row.producer_kind, row.producer_id) == (
            "market_simulation",
            "market_simulation",
            made["id"],
        )
        assert market_sim._path(row.sha256).is_file()
        assert market_sim.STORAGE / row.storage_ref == market_sim._path(row.sha256)
        assert len(db.exec(select(TradingRun)).all()) == runs


def test_the_api_refuses_over_limit_configurations_with_their_codes(client):
    many = [
        RetailFlow(name=f"retail {i}", interval_ms=60_000).model_dump(mode="json")
        for i in range(MAX_AGENTS + 1)
    ]
    response = client.post(MARKETS, json=api_config(agents=many))
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == int(Code.AGENT_LIMIT)
    response = client.post(MARKETS, json=api_config(max_events=50))
    assert response.status_code == 422
    assert response.json()["detail"]["reason"] == "EVENT_LIMIT"
    assert client.post(MARKETS, json=api_config(unknown=1)).status_code == 422
    assert client.post(MARKETS, json=api_config(seed=-1)).status_code == 422


def test_configurations_the_models_cannot_run_are_refused_before_running(client):
    from quanta.domain.marketsim.config import ShortfallAgent, VwapAgent

    session = Session(pre_open_s=20, continuous_s=120, closing_auction_s=20)
    refused = [
        # tau = 100 s / 5 = 20 s, so eta~ = 0.05 - 0.01 * 20 / 2 = -0.05.
        ShortfallAgent(name="is", start_s=30, end_s=130, slices=5, eta=0.05, gamma=0.01),
        # Starts after the session's last millisecond: no horizon to schedule over.
        ShortfallAgent(name="is", start_s=160, end_s=200),
        VwapAgent(name="vwap", profile=[0.0, 0.0], start_s=30, end_s=130),
    ]
    base = small(session=session, roster=agents()[:1]).model_dump(mode="json")
    for agent in refused:
        config = base | {"agents": base["agents"] + [agent.model_dump(mode="json")]}
        with pytest.raises(ValidationError):
            SimulationConfig.model_validate(config)
        response = client.post(MARKETS, json=config)
        assert response.status_code == 422, response.text
    # kappa T far above sinh's overflow (about 710) still schedules and runs.
    steep = ShortfallAgent(
        name="is", start_s=30, end_s=130, slices=500, sigma=1e3, eta=1e-6, risk_aversion=1e3
    )
    result, _ = simulate(small(session=session, roster=agents()[:1] + [steep]))
    assert result["stopped"] is None


def test_another_owner_cannot_see_a_simulation(client):
    from fastapi.testclient import TestClient
    from quanta.main import app

    made = client.post(MARKETS, json=api_config(seed=9)).json()
    with TestClient(app) as other:
        for suffix in ("", "/tape", "/snapshots", "/analytics"):
            assert other.get(f"{MARKETS}/{made['id']}{suffix}").status_code == 404
        assert other.post(f"{MARKETS}/{made['id']}/replay").status_code == 404
        assert other.get(MARKETS).json() == []
    assert client.get(f"{MARKETS}/not-a-simulation").status_code == 404
