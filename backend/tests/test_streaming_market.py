"""Streaming pipelines into the market simulator (PRD §8.2E, build-queue item 11).

A simulation may take an optional external event stream: one extra participant whose
orders are the stream's trades (IOC orders at the print) and quotes (a resting bid and
ask, replaced by each new quote). Without it nothing changes: the default
configurations keep their configuration and result digests, pinned below from the code
before the stream was added.
"""

from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError
from quanta.domain.data import streaming as st
from quanta.domain.data.streaming import market as stream_market
from quanta.domain.marketsim.config import MAX_EXTERNAL_EVENTS, Market, SimulationConfig
from quanta.domain.marketsim.simulation import canonical, simulate

DEFAULT_CONFIG_SHA256 = "51907e0decb45d6c98334c9f099b0839dcdb4fb22d6bb93978e01e2c02c4128e"
USER_CONFIG_SHA256 = "08e8867f3f81d452675f13003fe96983558ca1c1b31e2311c631de1d250c46bd"
# The result digests changed twice since they were pinned, each time in the
# result's `engine_abi` field and nothing else: engine ABI 4 (self-trade prevention
# widened qs_book_config) and ABI 5 (the call-auction uncross moved into the C++
# engine as qs_auction_uncross). Both default runs hold an opening and a closing
# call, so the ABI 5 equality is an end-to-end differential test of the native
# uncross against the Python one it replaced.
# test_only_the_engine_abi_moved_the_result_digests proves it.
DEFAULT_RESULT_SHA256 = "8919789bfe330a5cef8436de779ff3e6a25ba07442496c14ce7757e1ebbb017d"
USER_RESULT_SHA256 = "7d11ad70673b1725bf2ede8624cfb1d92653a98c6afda2e7903823507ffaef38"
EARLIER_ABI_RESULT_SHA256 = {
    3: {
        "default": "575c70e58400352b74d463d290af9f6038e3100e06cacf0043f36dc3ce3505e3",
        "user": "a9962daac275d65e970ff2697715d8303224afb9edb1725d5ed17c8f4842d605",
    },
    4: {
        "default": "5be109bb3a0851f3f9c7b88f49d99419c4250cdd977f2cd7feba098ad8e02ef8",
        "user": "636797f1ae805fce0aa87d6f255dbf3b23cfcce54c04441bc11ffe06e4715f84",
    },
}


def digest(config: SimulationConfig) -> str:
    return hashlib.sha256(canonical(config.model_dump(mode="json"))).hexdigest()


def user_config() -> SimulationConfig:
    return SimulationConfig(
        seed=7,
        user={
            "orders": [
                {
                    "action": "submit",
                    "ref": "a",
                    "at_ms": 200_000,
                    "side": "buy",
                    "type": "limit",
                    "quantity": 100,
                    "price": 9_990,
                },
                {"action": "cancel", "ref": "a", "at_ms": 400_000},
                {
                    "action": "submit",
                    "ref": "b",
                    "at_ms": 500_000,
                    "side": "sell",
                    "type": "market",
                    "quantity": 50,
                },
            ]
        },
    )


def test_the_default_configuration_keeps_its_configuration_and_result_digests():
    config = SimulationConfig()
    assert "external" not in config.model_dump(mode="json")
    assert digest(config) == DEFAULT_CONFIG_SHA256
    result, _ = simulate(config)
    assert result["result_sha256"] == DEFAULT_RESULT_SHA256
    assert "external" not in result


def test_a_configuration_with_a_scripted_user_keeps_its_digests():
    config = user_config()
    assert digest(config) == USER_CONFIG_SHA256
    result, _ = simulate(config)
    assert result["result_sha256"] == USER_RESULT_SHA256


def test_only_the_engine_abi_moved_the_result_digests():
    for name, config in (("default", SimulationConfig()), ("user", user_config())):
        result, _ = simulate(config)
        result.pop("result_sha256")
        assert result["engine_abi"] == 5
        assert len(result["auctions"]) >= 2 if name == "default" else True
        for abi, digests in EARLIER_ABI_RESULT_SHA256.items():
            result["engine_abi"] = abi
            assert hashlib.sha256(canonical(result)).hexdigest() == digests[name], abi


def test_a_stored_configuration_read_back_keeps_its_digest():
    stored = SimulationConfig().model_dump(mode="json")
    assert digest(SimulationConfig.model_validate(stored)) == DEFAULT_CONFIG_SHA256


# ---------------------------------------------------------------- the external participant


def flow() -> list[dict]:
    """A quote that rests, prints that take liquidity, and a quote that replaces it."""
    events = [
        {"at_ms": 61_000, "kind": "quote", "bid": 9_995, "bid_quantity": 300},
        {"at_ms": 61_000, "kind": "quote", "bid": 9_996, "bid_quantity": 300, "ask": 10_004},
    ]
    events[1]["ask_quantity"] = 300
    for i in range(20):
        side = "buy" if i % 2 else "sell"
        price = 10_020 if side == "buy" else 9_980
        events.append(
            {"at_ms": 90_000 + 5_000 * i, "kind": "trade", "side": side, "price": price, "quantity": 100}
        )
    return events


def external_config(events: list[dict] | None = None, **overrides) -> SimulationConfig:
    body = {
        "seed": 3,
        "session": {"continuous_s": 300},
        "external": {"name": "External stream", "label": "Simulated stream", "events": events or flow()},
        **overrides,
    }
    return SimulationConfig.model_validate(body)


def test_the_external_stream_trades_as_its_own_participant():
    config = external_config()
    result, _ = simulate(config)
    account = result["accounts"][-1]
    assert account["kind"] == "external" and account["name"] == "External stream"
    assert account["bought"] + account["sold"] > 0
    assert result["external"]["events"] == len(flow())
    assert result["external"]["trades"] == 20 and result["external"]["quotes"] == 2
    assert result["external"]["participant"] == account["participant"]
    # The stream's orders are in the tape like anyone's.
    tape = result["tape"]["rows"]
    index = account["agent"]
    assert any(row[3] == index or row[4] == index for row in tape)
    orders = result["orders"][-1]
    assert orders["agent"] == index and orders["orders"] > 0


def test_a_simulation_with_an_external_stream_is_reproducible():
    first, _ = simulate(external_config())
    second, _ = simulate(external_config())
    assert first["result_sha256"] == second["result_sha256"]
    without, _ = simulate(external_config().model_copy(update={"external": None}))
    assert without["result_sha256"] != first["result_sha256"]
    assert "external" in external_config().model_dump(mode="json")


@pytest.mark.parametrize(
    "events",
    [
        [{"at_ms": 100, "kind": "quote", "bid": 10_010, "bid_quantity": 1, "ask": 10_000, "ask_quantity": 1}],
        [{"at_ms": 100, "kind": "trade", "side": "buy", "price": 0, "quantity": 1}],
        [
            {"at_ms": 200, "kind": "trade", "side": "buy", "price": 10_000, "quantity": 1},
            {"at_ms": 100, "kind": "trade", "side": "buy", "price": 10_000, "quantity": 1},
        ],
        [{"at_ms": 100, "kind": "trade", "side": "buy", "price": 10_000, "quantity": 1}]
        * (MAX_EXTERNAL_EVENTS + 1),
        [{"at_ms": 10**8, "kind": "trade", "side": "buy", "price": 10_000, "quantity": 1}],
    ],
)
def test_a_malformed_external_stream_is_refused(events):
    with pytest.raises(ValidationError):
        external_config(events)


# ---------------------------------------------------------------- stream events to orders


def view(seq, event_ms, record):
    return {"seq": seq, "arrival_ms": 0, "event_ms": event_ms, "late": False, "record": record}


def test_stream_events_are_mapped_to_the_simulator_grid():
    t0 = 1_704_205_800_000
    events = [
        view(0, t0, {"kind": "quote", "symbol": "A", "bid": 99.954, "bid_size": 250, "ask": 100.05, "ask_size": 100}),
        view(1, t0 + 1_000, {"kind": "trade", "symbol": "A", "price": 100.02, "size": 149, "side": "buy"}),
        view(2, t0 + 2_000, {"kind": "trade", "symbol": "B", "price": 5.0, "size": 100, "side": "buy"}),
        view(3, t0 + 3_000, {"kind": "bar", "symbol": "A", "open": 100, "high": 101, "low": 99, "close": 99.5, "volume": 10**6}),
        view(4, t0 + 10**7, {"kind": "trade", "symbol": "A", "price": 100.0, "size": 100, "side": "sell"}),
    ]
    stream, counts = stream_market.external_flow(
        events, market=Market(lot_size=10), open_ms=60_000, close_ms=660_000, symbol=None, compression=1
    )
    assert counts["symbol"] == "A" and counts["reference_price"] == 10_000
    assert counts["other_symbols"] == 1 and counts["outside_session"] == 1
    quote, trade, bar = stream["events"]
    assert quote == {
        "at_ms": 60_000,
        "kind": "quote",
        "bid": 9_995,
        "bid_quantity": 250,
        "ask": 10_005,
        "ask_quantity": 100,
    }
    assert trade == {"at_ms": 61_000, "kind": "trade", "side": "buy", "price": 10_002, "quantity": 150}
    assert bar["kind"] == "trade" and bar["side"] == "sell" and bar["price"] == 9_950
    assert bar["quantity"] == stream_market.MAX_PRINT
    # The mapped stream is a valid simulator input.
    SimulationConfig.model_validate(
        {"market": {"lot_size": 10, "reference_price": counts["reference_price"]}, "external": stream}
    )


def test_nothing_to_map_gives_no_stream():
    stream, counts = stream_market.external_flow(
        [], market=Market(), open_ms=0, close_ms=1_000, symbol=None, compression=1
    )
    assert stream is None and counts["mapped"] == 0


def test_the_template_pipeline_feeds_a_simulation_end_to_end():
    spec = st.parse(st.TEMPLATES["simulated_to_simulator"]["spec"])
    result = st.run(spec)
    events = result["sinks"]["market"]["events"]
    stream, counts = stream_market.external_flow(
        events, market=Market(), open_ms=60_000, close_ms=660_000, symbol=None, compression=1
    )
    assert counts["mapped"] > 50
    config = SimulationConfig.model_validate(
        {
            "seed": 1,
            "market": {"reference_price": counts["reference_price"]},
            "session": {"continuous_s": 600},
            "max_events": 150_000,
            "external": stream,
        }
    )
    outcome, _ = simulate(config)
    account = outcome["accounts"][-1]
    assert account["kind"] == "external" and account["bought"] + account["sold"] > 0
