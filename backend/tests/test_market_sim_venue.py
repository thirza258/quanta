"""Venue rules of the market simulator: self-trade prevention and exchange profiles.

docs/ORDER_BOOK.md#self-trade-prevention specifies the book's rule and
docs/MARKET_SIMULATOR.md#venue-rules the simulator's, call phases included.
"""

import json

import pytest
from quanta.domain.marketsim.config import (
    EXCHANGE_PROFILES,
    Market,
    Session,
    SimulationConfig,
    SymmetricMaker,
    apply_profile,
    profiles_view,
)
from quanta.domain.marketsim.simulation import simulate
from quanta.engine.orderbook import Reason, SelfTrade, decode_log
from quanta.services import market_sim as service

SESSION = Session(pre_open_s=10, continuous_s=40, closing_auction_s=10)
WIDE_MAKER = SymmetricMaker(
    name="maker", half_spread_ticks=50, size=100, interval_ms=1_000, max_inventory=2_000
)
MODES = ["none", "cancel_newest", "cancel_oldest", "cancel_both"]


def run(mode, orders, **market):
    config = SimulationConfig(
        seed=3,
        market=Market(self_trade_prevention=mode, **market),
        session=SESSION,
        agents=[WIDE_MAKER],
        user={"orders": orders},
    )
    result, simulation = simulate(config)
    blotter = {o["ref"]: o for o in result["user"]["orders"]}
    return result, blotter, simulation


def own_prints(result):
    tape = result["tape"]
    columns = tape["columns"]
    buyer, seller = columns.index("buyer"), columns.index("seller")
    return [row for row in tape["rows"] if row[buyer] == row[seller]]


def test_an_unset_mode_and_profile_leave_every_stored_configuration_unchanged():
    default = SimulationConfig().model_dump(mode="json")
    assert "self_trade_prevention" not in default["market"]
    assert "profile" not in default["market"]
    explicit = SimulationConfig(market=Market(self_trade_prevention="none")).model_dump(mode="json")
    assert json.dumps(explicit, sort_keys=True) == json.dumps(default, sort_keys=True)
    on = SimulationConfig(market=Market(self_trade_prevention="cancel_both"))
    assert on.model_dump(mode="json")["market"]["self_trade_prevention"] == "cancel_both"
    assert SimulationConfig.model_validate(on.model_dump(mode="json")) == on
    with pytest.raises(ValueError):
        Market(self_trade_prevention="cancel_everything")


CONTINUOUS = [  # inside the wide maker's spread, a second apart, after the open
    {"action": "submit", "ref": "sell", "at_ms": 20_000, "side": "sell", "price": 10_000,
     "quantity": 10},
    {"action": "submit", "ref": "buy", "at_ms": 21_000, "side": "buy", "price": 10_000,
     "quantity": 10},
]  # fmt: skip


@pytest.mark.parametrize(
    ("mode", "cancelled"),
    [
        ("cancel_newest", {"buy"}),
        ("cancel_oldest", {"sell"}),
        ("cancel_both", {"buy", "sell"}),
    ],
)
def test_continuous_trading_prevents_a_self_trade_as_configured(mode, cancelled):
    result, blotter, simulation = run(mode, CONTINUOUS)
    prevented = {ref for ref, order in blotter.items() if order["reason"] == Reason.SELF_TRADE}
    assert prevented == cancelled
    for ref in cancelled:
        assert blotter[ref]["status"] == "cancelled" and blotter[ref]["filled"] == 0
    assert own_prints(result) == []
    assert decode_log(simulation.book_log)[0]["self_trade"] == SelfTrade[mode.upper()]


def test_without_prevention_the_participant_trades_with_itself():
    result, blotter, simulation = run("none", CONTINUOUS)
    assert blotter["buy"]["filled"] == blotter["sell"]["filled"] == 10
    assert len(own_prints(result)) == 1
    # The book log keeps its old format, and so the old bytes.
    assert int.from_bytes(simulation.book_log[8:12], "little") == 2


CALL = [  # both in the pre-open call, crossing each other
    {"action": "submit", "ref": "sell", "at_ms": 1_000, "side": "sell", "price": 10_000,
     "quantity": 10},
    {"action": "submit", "ref": "buy", "at_ms": 2_000, "side": "buy", "price": 10_050,
     "quantity": 10},
    {"action": "submit", "ref": "apart", "at_ms": 3_000, "side": "buy", "price": 9_990,
     "quantity": 10},  # below its own sell: no cross, so never touched
]  # fmt: skip


@pytest.mark.parametrize(
    ("mode", "cancelled"),
    [
        ("cancel_newest", {"buy"}),
        ("cancel_oldest", {"sell"}),
        ("cancel_both", {"buy", "sell"}),
    ],
)
def test_a_call_phase_prevents_a_self_trade_as_orders_arrive(mode, cancelled):
    result, blotter, _ = run(mode, CALL)
    prevented = {ref for ref, order in blotter.items() if order["reason"] == Reason.SELF_TRADE}
    assert prevented == cancelled
    assert own_prints(result) == []


def test_a_call_market_order_crosses_its_own_limit_order():
    orders = [
        {"action": "submit", "ref": "sell", "at_ms": 1_000, "side": "sell", "price": 10_200,
         "quantity": 10},
        {"action": "submit", "ref": "buy", "at_ms": 2_000, "side": "buy", "type": "market",
         "quantity": 10},
    ]  # fmt: skip
    _, blotter, _ = run("cancel_newest", orders)
    assert blotter["buy"]["reason"] == Reason.SELF_TRADE


@pytest.mark.parametrize("mode", MODES[1:])
def test_the_default_agents_never_trade_with_themselves_under_prevention(mode):
    config = SimulationConfig(seed=11, market=Market(self_trade_prevention=mode))
    first, _ = simulate(config)
    again, _ = simulate(config)
    assert first["result_sha256"] == again["result_sha256"]
    assert own_prints(first) == []


def test_profiles_resolve_to_explicit_fields_and_keep_only_a_label():
    for name, profile in EXCHANGE_PROFILES.items():
        market = apply_profile(name)
        assert market.profile == name
        for field, value in profile["market"].items():
            got = getattr(market, field)
            got = got.model_dump() if hasattr(got, "model_dump") else got
            assert got == value, (name, field)
        assert market.reference_price % market.tick_size == 0
        config = SimulationConfig(market=market, session=SESSION)
        stored = config.model_dump(mode="json")
        assert stored["market"]["profile"] == name
        # The stored configuration holds every field, so it does not depend on the profile.
        assert SimulationConfig.model_validate(stored) == config
    with pytest.raises(ValueError, match="unknown exchange profile"):
        apply_profile("nasdaq")
    views = profiles_view()
    assert [v["name"] for v in views] == list(EXCHANGE_PROFILES)
    assert all(v["illustrative"] and "(illustrative)" in v["title"] or "baseline" in v["name"]
               for v in views)  # fmt: skip
    published = service.defaults()
    assert published["profiles"] == views
    assert published["self_trade_modes"] == MODES


def test_a_profile_runs_end_to_end():
    for name in EXCHANGE_PROFILES:
        config = SimulationConfig(seed=5, market=apply_profile(name), session=SESSION)
        result, _ = simulate(config)
        assert result["events"] > 0
        if config.market.self_trade_prevention != "none":
            assert own_prints(result) == []


def test_a_simulation_stored_under_the_previous_engine_abi_still_replays_identical(client):
    import hashlib as _hashlib

    from quanta.db.models import Artifact
    from quanta.db.session import engine
    from quanta.domain.marketsim.simulation import canonical
    from sqlmodel import Session as DB

    config = SimulationConfig(seed=4, session=SESSION, agents=[WIDE_MAKER])
    made = client.post(
        "/api/v1/simulator/markets", json=config.model_dump(mode="json"), params={"wait": 30}
    ).json()
    result, _ = simulate(config)
    result.pop("result_sha256")
    result["engine_abi"] = 3
    as_abi_3 = _hashlib.sha256(canonical(result)).hexdigest()
    with DB(engine) as db:
        row = db.get(Artifact, made["id"])
        row.provenance = {**row.provenance, "engine_abi": 3, "result_sha256": as_abi_3}
        db.add(row)
        db.commit()
    replayed = client.post(f"/api/v1/simulator/markets/{made['id']}/replay").json()
    assert replayed["identical"] is True
    assert replayed["engine_abi"] == {"recorded": 3, "replayed": 4}
    # A real difference is still reported.
    with DB(engine) as db:
        row = db.get(Artifact, made["id"])
        row.provenance = {**row.provenance, "result_sha256": "0" * 64}
        db.add(row)
        db.commit()
    assert (
        client.post(f"/api/v1/simulator/markets/{made['id']}/replay").json()["identical"] is False
    )
