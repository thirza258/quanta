"""The signal agent, the loss limit and a staging model in the market simulator (labs
PRD §5.2C: external signal input and risk tolerance; §6.2E: Staging is "available for
controlled simulation").

- A `signal` agent trades toward a schedule of target positions. The schedule is part
  of the configuration, so a stored run replays without the registry or the sandbox.
- `max_loss` gives every agent kind one meaning of risk tolerance: past the loss, the
  agent cancels its orders and may only reduce its position.
- POST /simulator/markets/signal-agent turns the caller's Staging (or Production-ready)
  model version into such an agent.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from quanta.domain.marketsim.config import SimulationConfig
from quanta.domain.marketsim.simulation import simulate
from quanta.main import app
from quanta.services import experiments
from test_model_registry import MODELS, register, walk
from test_research_registry import completed

SIGNAL = "/api/v1/simulator/markets/signal-agent"

MAKER = {"kind": "symmetric_maker", "name": "Maker", "half_spread_ticks": 2, "size": 500}
RETAIL = {"kind": "retail", "name": "Flow", "interval_ms": 400}


def config(*agents, **fields) -> SimulationConfig:
    return SimulationConfig(
        seed=11,
        session={"pre_open_s": 60, "continuous_s": 900, "closing_auction_s": 60},
        agents=[MAKER, RETAIL, *agents],
        **fields,
    )


def signal(points, **fields) -> dict:
    return {
        "kind": "signal",
        "name": "Signal",
        "points": points,
        "size": 200,
        "max_inventory": 1_000,
        "interval_ms": 1_000,
        **fields,
    }


def account(result, name) -> dict:
    return next(a for a in result["accounts"] if a["name"] == name)


def tape(result) -> list[dict]:
    columns = result["tape"]["columns"]
    return [dict(zip(columns, row)) for row in result["tape"]["rows"]]


def peak(result, name) -> int:
    index = account(result, name)["agent"]
    position = top = 0
    for t in tape(result):
        position += (t["quantity"] if t["buyer"] == index else 0) - (
            t["quantity"] if t["seller"] == index else 0
        )
        top = max(top, abs(position))
    return top


# ---------------------------------------------------------------- configuration


def test_unset_new_fields_leave_every_dump_as_before():
    dumped = config().model_dump(mode="json")
    assert all("max_loss" not in a for a in dumped["agents"])
    limited = config(dict(RETAIL, name="Limited", max_loss=0.01)).model_dump(mode="json")
    assert limited["agents"][-1]["max_loss"] == 0.01
    plain = config(signal([{"at_ms": 120_000, "target": 500}])).model_dump(mode="json")
    assert "source" not in plain["agents"][-1]


@pytest.mark.parametrize(
    "points, message",
    [
        ([{"at_ms": 200_000, "target": 500}, {"at_ms": 100_000, "target": 0}], "increasing"),
        ([{"at_ms": 120_000, "target": 5_000}], "max_inventory"),
        ([{"at_ms": 120_000, "target": 150}], "lot_size"),
        ([{"at_ms": 2_000_000, "target": 500}], "session"),
    ],
)
def test_a_schedule_it_cannot_follow_is_refused(points, message):
    with pytest.raises(ValidationError, match=message):
        config(signal(points), market={"lot_size": 100})


def test_a_loss_limit_is_a_fraction_of_capital():
    for bad in (0, -0.1, 1.5):
        with pytest.raises(ValidationError):
            config(dict(RETAIL, name="Limited", max_loss=bad))


# ---------------------------------------------------------------- the signal agent


def test_the_signal_agent_reaches_each_target_within_its_limits():
    result, _ = simulate(
        config(
            signal(
                [
                    {"at_ms": 120_000, "target": 600},
                    {"at_ms": 500_000, "target": -400},
                    {"at_ms": 800_000, "target": 0},
                ]
            )
        )
    )
    me = account(result, "Signal")
    assert me["position"] == 0
    assert me["bought"] >= 1_000 and me["sold"] >= 1_000
    assert 600 <= peak(result, "Signal") <= 1_000


def test_a_later_signal_point_leaves_earlier_events_untouched():
    first, _ = simulate(
        config(signal([{"at_ms": 120_000, "target": 600}, {"at_ms": 700_000, "target": 0}]))
    )
    second, _ = simulate(
        config(signal([{"at_ms": 120_000, "target": 600}, {"at_ms": 700_000, "target": -600}]))
    )
    cut = 700_000
    before = [t for t in tape(first) if t["time_ms"] < cut]
    assert before and before == [t for t in tape(second) if t["time_ms"] < cut]
    assert first["result_sha256"] != second["result_sha256"]


def test_a_run_with_a_signal_agent_replays_identically():
    cfg = config(signal([{"at_ms": 120_000, "target": 600}, {"at_ms": 600_000, "target": 0}]))
    stored = SimulationConfig.model_validate(cfg.model_dump(mode="json"))
    assert simulate(cfg)[0]["result_sha256"] == simulate(stored)[0]["result_sha256"]


# ---------------------------------------------------------------- the loss limit


def test_past_its_loss_limit_an_agent_only_reduces_its_position():
    momentum = {
        "kind": "momentum",
        "name": "Chaser",
        "lookback_ms": 10_000,
        "threshold_bps": 1,
        "size": 300,
        "max_inventory": 3_000,
        "interval_ms": 1_000,
        "capital": 50_000,
        "max_loss": 0.0001,
    }
    result, _ = simulate(config(momentum))
    me = account(result, "Chaser")
    assert me["max_loss"] == 0.0001
    stopped = me["stopped_out_ms"]
    assert stopped is not None
    index = me["agent"]
    position = 0
    for t in tape(result):
        delta = (t["quantity"] if t["buyer"] == index else 0) - (
            t["quantity"] if t["seller"] == index else 0
        )
        if delta and t["time_ms"] > stopped:
            assert abs(position + delta) <= abs(position), (t, position)
        position += delta
    # Without the limit the same agent keeps trading.
    free, _ = simulate(config(dict(momentum, max_loss=None)))
    assert "stopped_out_ms" not in account(free, "Chaser")


# ---------------------------------------------------------------- a staging model


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture
def loose_gate(monkeypatch):
    monkeypatch.setenv("QUANTA_MODEL_MAX_DRAWDOWN", "1")
    monkeypatch.setenv("QUANTA_MODEL_MIN_DSR", "0")
    monkeypatch.setenv("QUANTA_MODEL_MAX_PBO", "1")


def test_only_the_owners_staging_model_becomes_a_signal_agent(client, loose_gate):
    _, run = completed(client)
    created = register(client, run["id"])
    model_id = created["id"]
    version_id = created["versions"][0]["id"]
    body = {
        "model_version_id": version_id,
        "quantity": 600,
        "bar_ms": 10_000,
        "start_ms": 60_000,
        "bars": 80,
    }
    # Development: not available for simulation yet.
    refused = client.post(SIGNAL, json=body)
    assert refused.status_code == 409, refused.text
    walk(client, model_id, 1, "validation", "approved", "staging")
    made = client.post(SIGNAL, json=body)
    assert made.status_code == 200, made.text
    answer = made.json()
    agent = answer["agent"]
    assert agent["kind"] == "signal" and agent["source"]["model_version_id"] == version_id
    assert agent["source"]["stage"] == "staging" and agent["source"]["bars"] == 80
    assert {p["target"] for p in agent["points"]} <= {0, 600}
    assert "not the model's returns" in answer["evidence"]
    # Another owner cannot see it.
    with TestClient(app) as stranger:
        assert stranger.post(SIGNAL, json=body).status_code == 404
    # The agent runs, and the stored run replays identically after the model is archived.
    cfg = SimulationConfig(
        seed=3,
        session={"pre_open_s": 60, "continuous_s": 900, "closing_auction_s": 60},
        agents=[MAKER, RETAIL, agent],
    )
    sim = client.post(
        "/api/v1/simulator/markets", json=cfg.model_dump(mode="json"), params={"wait": 60}
    )
    assert sim.status_code == 201, sim.text
    walk(client, model_id, 1, "archived")
    replay = client.post(f"/api/v1/simulator/markets/{sim.json()['id']}/replay")
    assert replay.status_code == 200, replay.text
    assert replay.json()["identical"] is True
    # Unknown version: 404.
    assert client.post(SIGNAL, json=dict(body, model_version_id="nope")).status_code == 404
    assert client.get(f"{MODELS}/{model_id}").status_code == 200
