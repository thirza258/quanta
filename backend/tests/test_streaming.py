"""Streaming pipelines (PRD §8.2E, build-queue item 11): the in-process stream engine.

Every test here is pure: no database, no network and no real sleeping. Time inside a
run is virtual (`streaming.VirtualClock`); the wall clock is injected so the wall-time
bound can be tripped without waiting.

- Each stage: schema validation, UTC normalisation, deduplication within a window,
  watermarks with allowed lateness and a late side output, injected faults with a
  bounded retry policy, bounded queues that block or shed, and the dead-letter sink.
- Determinism: the same seed, specification and input give the same output and metrics.
- The replay source reads stored bars in event-time order at a speed factor.
- Pipeline validation refuses cycles, unknown stages, merges and out-of-bounds values.
"""

from __future__ import annotations

import copy

import pytest
from quanta.domain.data import streaming as st

T0 = "2024-01-02T14:30:00+00:00"
T0_MS = 1704205800000


def trade(event_id: str, time, price=100.0, size=100, side="buy", symbol="SIM.A", **extra):
    return {
        "id": event_id,
        "kind": "trade",
        "symbol": symbol,
        "time": time,
        "price": price,
        "size": size,
        "side": side,
        **extra,
    }


def at(ms: int) -> str:
    """An ISO time `ms` milliseconds after T0, in UTC."""
    seconds, millis = divmod(ms, 1000)
    minutes, seconds = divmod(30 * 60 + seconds, 60)
    return f"2024-01-02T14:{minutes:02d}:{seconds:02d}.{millis:03d}Z"


def inline(events: list[tuple[int, dict]]) -> dict:
    return {"id": "src", "type": "inline", "events": [{"arrival_ms": a, "record": r} for a, r in events]}


def chain(source: dict, *stages: dict, sink: dict | None = None, tick_ms: int = 100) -> dict:
    """A linear pipeline: source, then each stage, then a preview sink."""
    sink = sink or {"id": "out", "type": "preview_sink", "keep": 200}
    nodes = [source, *stages, sink]
    edges = [{"source": a["id"], "target": b["id"]} for a, b in zip(nodes, nodes[1:])]
    return {"tick_ms": tick_ms, "nodes": nodes, "edges": edges}


def run(raw: dict, **kwargs) -> dict:
    spec = st.parse(raw)
    return st.run(spec, **kwargs)


def stage(result: dict, node_id: str) -> dict:
    return next(s for s in result["stages"] if s["id"] == node_id)


def out(result: dict, sink: str = "out") -> list[dict]:
    return result["sinks"][sink]["events"]


def ids(events: list[dict]) -> list[str]:
    return [e["record"]["id"] for e in events]


SCHEMA = {"id": "schema", "type": "validate_schema"}
TIME = {"id": "time", "type": "normalize_time"}


# ---------------------------------------------------------------- schema validation


def test_schema_validation_dead_letters_each_malformed_event_with_its_reason():
    events = [
        trade("ok", T0),
        {k: v for k, v in trade("no-price", T0).items() if k != "price"},
        trade("text-price", T0, price="n/a"),
        trade("negative", T0, size=-5),
        trade("not-finite", T0, price=float("inf")),
        trade("bad-side", T0, side="up"),
        trade("bad-symbol", T0, symbol="no spaces allowed"),
        {"id": "odd", "kind": "news", "symbol": "SIM.A", "time": T0},
        {
            "id": "crossed",
            "kind": "quote",
            "symbol": "SIM.A",
            "time": T0,
            "bid": 101.0,
            "bid_size": 100,
            "ask": 100.0,
            "ask_size": 100,
        },
        {
            "id": "inverted-bar",
            "kind": "bar",
            "symbol": "SIM.A",
            "time": T0,
            "open": 100.0,
            "high": 99.0,
            "low": 101.0,
            "close": 100.0,
            "volume": 10,
        },
        {"kind": "trade", "symbol": "SIM.A", "time": T0, "price": 1.0, "size": 1, "side": "buy"},
    ]
    result = run(chain(inline([(0, e) for e in events]), SCHEMA))
    assert ids(out(result)) == ["ok"]
    reasons = {d["record"].get("id"): d["reason"] for d in result["dead_letters"]["items"]}
    assert reasons == {
        "no-price": "missing_field",
        "text-price": "bad_type",
        "negative": "bad_value",
        "not-finite": "non_finite",
        "bad-side": "bad_value",
        "bad-symbol": "bad_symbol",
        "odd": "unknown_kind",
        "crossed": "crossed_quote",
        "inverted-bar": "inconsistent_bar",
        None: "missing_field",
    }
    letter = result["dead_letters"]["items"][0]
    assert letter["stage"] == "schema" and letter["message"] and letter["seq"] >= 0
    assert all(d["reason"] in st.REASONS for d in result["dead_letters"]["items"])
    metrics = stage(result, "schema")
    assert metrics["received"] == len(events)
    assert metrics["emitted"] == 1
    assert metrics["dead_letters"] == len(events) - 1
    assert result["dead_letters"]["total"] == len(events) - 1
    assert result["dead_letters"]["by_reason"]["missing_field"] == 2


def test_schema_validation_can_restrict_the_kinds_it_accepts():
    bar = {
        "id": "b",
        "kind": "bar",
        "symbol": "SIM.A",
        "time": T0,
        "open": 1.0,
        "high": 1.0,
        "low": 1.0,
        "close": 1.0,
        "volume": 0,
    }
    result = run(chain(inline([(0, trade("t", T0)), (0, bar)]), {**SCHEMA, "kinds": ["bar"]}))
    assert ids(out(result)) == ["b"]
    assert result["dead_letters"]["items"][0]["reason"] == "unknown_kind"


# ---------------------------------------------------------------- timestamps


def test_times_are_normalised_to_utc_and_unreadable_times_are_dead_letters():
    events = [
        trade("z", "2024-01-02T14:30:00Z"),
        trade("offset", "2024-01-02T09:30:00-05:00"),
        trade("epoch-s", 1704205800),
        trade("epoch-ms", 1704205800000),
        trade("naive", "2024-01-02T14:30:00"),
        trade("garbage", "yesterday"),
        trade("date-only", "2024-01-02"),
        trade("ancient", "1850-01-01T00:00:00Z"),
    ]
    result = run(chain(inline([(0, e) for e in events]), TIME))
    times = {e["record"]["id"]: e["record"]["time"] for e in out(result)}
    assert times == {
        "z": "2024-01-02T14:30:00+00:00",
        "offset": "2024-01-02T14:30:00+00:00",
        "epoch-s": "2024-01-02T14:30:00+00:00",
        "epoch-ms": "2024-01-02T14:30:00+00:00",
    }
    assert all(e["event_ms"] == T0_MS for e in out(result))
    reasons = {d["record"]["id"]: d["reason"] for d in result["dead_letters"]["items"]}
    assert reasons == {
        "naive": "naive_timestamp",
        "garbage": "bad_timestamp",
        "date-only": "bad_timestamp",
        "ancient": "out_of_range",
    }
    # Converted: the offset time and the two epoch numbers.
    assert stage(result, "time")["converted"] == 3


def test_a_naive_time_is_read_in_the_configured_zone():
    result = run(
        chain(
            inline([(0, trade("naive", "2024-01-02T09:30:00"))]),
            {**TIME, "timezone": "America/New_York"},
        )
    )
    assert out(result)[0]["record"]["time"] == "2024-01-02T14:30:00+00:00"
    assert stage(result, "time")["converted"] == 1


def test_an_unknown_time_zone_is_refused_by_validation():
    errors = st.validate(chain(inline([(0, trade("a", T0))]), {**TIME, "timezone": "Mars/Base"}))
    assert any("Mars/Base" in e["message"] for e in errors)


# ---------------------------------------------------------------- deduplication


def dedup(window_ms: int, key: str = "id") -> dict:
    return {"id": "dedup", "type": "dedup", "key": key, "window_ms": window_ms}


def test_an_exact_duplicate_is_dropped_and_a_conflicting_one_is_a_dead_letter():
    events = [
        (0, trade("a", at(0))),
        (10, trade("a", at(0))),  # redelivered, identical
        (20, trade("a", at(0), price=101.0)),  # same id, different content
        (30, trade("b", at(5))),
    ]
    result = run(chain(inline(events), TIME, dedup(60_000)))
    assert ids(out(result)) == ["a", "b"]
    metrics = stage(result, "dedup")
    assert metrics["duplicates"] == 1
    assert metrics["dead_letters"] == 1
    (letter,) = result["dead_letters"]["items"]
    assert letter["reason"] == "duplicate_conflict" and letter["stage"] == "dedup"


def test_a_key_is_remembered_up_to_the_window_boundary_and_forgotten_after_it():
    window = 1_000
    events = [
        (0, trade("x", at(0))),
        (1, trade("y", at(window))),  # newest event time: exactly one window after x
        (2, trade("x", at(0))),  # x is still remembered: dropped
        (3, trade("z", at(window + 1))),  # x falls out of the window
        (4, trade("x", at(0))),  # no longer caught: passes as new
    ]
    result = run(chain(inline(events), TIME, dedup(window)))
    assert ids(out(result)) == ["x", "y", "z", "x"]
    assert stage(result, "dedup")["duplicates"] == 1


def test_content_deduplication_ignores_the_event_id():
    events = [(0, trade("a", at(0))), (1, trade("b", at(0))), (2, trade("c", at(0), price=99.0))]
    result = run(chain(inline(events), TIME, dedup(60_000, key="content")))
    assert ids(out(result)) == ["a", "c"]
    assert stage(result, "dedup")["duplicates"] == 1


# ---------------------------------------------------------------- watermarks


def watermark(out_of_orderness: int, lateness: int) -> dict:
    return {
        "id": "wm",
        "type": "watermark",
        "max_out_of_orderness_ms": out_of_orderness,
        "allowed_lateness_ms": lateness,
    }


def test_events_within_the_out_of_orderness_bound_are_reordered():
    times = [0, 300, 100, 200, 900, 600, 1_500]
    events = [(i, trade(f"e{t}", at(t))) for i, t in enumerate(times)]
    result = run(chain(inline(events), TIME, watermark(500, 0)))
    assert [e["event_ms"] - T0_MS for e in out(result)] == sorted(times)
    assert not any(e["late"] for e in out(result))
    assert stage(result, "wm")["late_accepted"] == 0
    assert result["late_events"]["total"] == 0


def test_lateness_boundary_accepts_at_the_limit_and_side_outputs_one_ms_beyond():
    # No out-of-orderness: the watermark is the newest event time, 10 000.
    events = [
        (0, trade("head", at(10_000))),
        (1, trade("on-watermark", at(10_000))),  # t == watermark: not late
        (2, trade("at-limit", at(9_900))),  # 100 ms behind: exactly the allowed lateness
        (3, trade("beyond", at(9_899))),  # 101 ms behind: side output
    ]
    result = run(chain(inline(events), TIME, watermark(0, 100)))
    emitted = {e["record"]["id"]: e["late"] for e in out(result)}
    assert emitted == {"head": False, "on-watermark": False, "at-limit": True}
    metrics = stage(result, "wm")
    assert metrics["late_accepted"] == 1 and metrics["late_dropped"] == 1
    (late,) = result["late_events"]["items"]
    assert late["record"]["id"] == "beyond"
    assert late["lateness_ms"] == 101 and late["watermark_ms"] == T0_MS + 10_000
    assert late["stage"] == "wm"
    # A late event is not a dead letter: it is the stage's side output.
    assert result["dead_letters"]["total"] == 0


def test_the_late_port_routes_the_side_output_to_its_own_sink():
    events = [(0, trade("a", at(5_000))), (1, trade("old", at(0)))]
    spec = chain(inline(events), TIME, watermark(0, 0))
    spec["nodes"].append({"id": "late", "type": "preview_sink"})
    spec["edges"].append({"source": "wm", "target": "late", "port": "late"})
    result = run(spec)
    assert ids(out(result)) == ["a"]
    assert ids(out(result, "late")) == ["old"]


def test_buffered_events_are_released_at_the_end_of_the_stream():
    events = [(0, trade("a", at(200))), (1, trade("b", at(100)))]
    result = run(chain(inline(events), TIME, watermark(10_000, 0)))
    # Nothing passes the watermark during the run; the end of the stream flushes both.
    assert ids(out(result)) == ["b", "a"]
    assert stage(result, "wm")["buffered_max"] == 2


# ---------------------------------------------------------------- backpressure


def burst(n: int) -> dict:
    return inline([(0, trade(f"e{i:03d}", at(i))) for i in range(n)])


def slow(policy: str, capacity: int = 5, rate: int = 10) -> dict:
    return {
        "id": "slow",
        "type": "validate_schema",
        "rate_per_s": rate,
        "queue": {"capacity": capacity, "policy": policy},
    }


def test_a_blocking_queue_holds_the_producer_back_and_loses_nothing():
    result = run(chain(burst(100), slow("block")))
    assert len(out(result)) == 100
    metrics = stage(result, "slow")
    assert metrics["shed"] == 0
    assert metrics["queue_depth_max"] == 5
    assert metrics["policy"] == {"capacity": 5, "policy": "block"}
    assert stage(result, "src")["blocked_ticks"] > 0
    # Ten events a second: the last waits about ten seconds of virtual time.
    assert 9_000 <= metrics["lag_ms"]["max"] <= 10_500
    assert 9_500 <= result["virtual_ms"] <= 10_500
    assert ids(out(result)) == [f"e{i:03d}" for i in range(100)]


def test_shedding_the_newest_drops_arrivals_while_the_queue_is_full():
    result = run(chain(burst(100), slow("shed_newest")))
    metrics = stage(result, "slow")
    delivered = ids(out(result))
    assert metrics["shed"] > 0 and metrics["shed"] + len(delivered) == 100
    assert delivered[:5] == [f"e{i:03d}" for i in range(5)]
    assert "e099" not in delivered
    assert stage(result, "src")["blocked_ticks"] == 0
    assert metrics["queue_depth_max"] <= 5


def test_shedding_the_oldest_keeps_the_newest_arrivals():
    result = run(chain(burst(100), slow("shed_oldest")))
    metrics = stage(result, "slow")
    delivered = ids(out(result))
    assert metrics["shed"] > 0 and metrics["shed"] + len(delivered) == 100
    assert delivered[-1] == "e099"
    assert metrics["policy"]["policy"] == "shed_oldest"


# ---------------------------------------------------------------- retry


def faults(transient: float = 0.0, permanent: float = 0.0, retry: dict | None = None) -> dict:
    node = {
        "id": "faulty",
        "type": "inject_faults",
        "seed": 3,
        "transient_rate": transient,
        "permanent_rate": permanent,
    }
    if retry is not None:
        node["retry"] = retry
    return node


def test_the_retry_policy_backs_off_exponentially_up_to_its_cap():
    policy = st.RetryPolicy(max_attempts=5, initial_backoff_ms=100, multiplier=2.0, max_backoff_ms=300)
    assert [policy.delay(n) for n in (1, 2, 3, 4)] == [100, 200, 300, 300]


def test_retries_stop_at_the_attempt_cap_and_dead_letter_the_event():
    retry = {"max_attempts": 3, "initial_backoff_ms": 100, "multiplier": 2.0, "max_backoff_ms": 1_000}
    events = [(0, trade("a", at(0))), (0, trade("b", at(1)))]
    result = run(chain(inline(events), faults(transient=1.0, retry=retry), tick_ms=10))
    assert out(result) == []
    letters = result["dead_letters"]["items"]
    assert [d["reason"] for d in letters] == ["retries_exhausted", "retries_exhausted"]
    assert all(d["attempts"] == 3 for d in letters)
    metrics = stage(result, "faulty")
    assert metrics["retries"] == 4  # two retries for each of the two events
    # The backoff runs on the virtual clock: 100 + 200 ms per event, one event at a time.
    assert result["virtual_ms"] >= 600


def test_a_transient_failure_that_clears_is_retried_and_delivered():
    retry = {"max_attempts": 10, "initial_backoff_ms": 10, "multiplier": 1.0, "max_backoff_ms": 10}
    events = [(0, trade(f"e{i}", at(i))) for i in range(20)]
    result = run(chain(inline(events), faults(transient=0.5, retry=retry), tick_ms=10))
    assert len(out(result)) == 20
    assert stage(result, "faulty")["retries"] > 0
    assert result["dead_letters"]["total"] == 0


def test_without_a_retry_policy_a_transient_failure_is_dead_lettered_at_once():
    result = run(chain(inline([(0, trade("a", at(0)))]), faults(transient=1.0)))
    (letter,) = result["dead_letters"]["items"]
    assert letter["reason"] == "retries_exhausted" and letter["attempts"] == 1
    assert stage(result, "faulty")["retries"] == 0


def test_a_permanent_failure_is_never_retried():
    retry = {"max_attempts": 5, "initial_backoff_ms": 10, "multiplier": 2.0, "max_backoff_ms": 100}
    result = run(chain(inline([(0, trade("a", at(0)))]), faults(permanent=1.0, retry=retry)))
    (letter,) = result["dead_letters"]["items"]
    assert letter["reason"] == "permanent_failure" and letter["attempts"] == 1
    assert stage(result, "faulty")["retries"] == 0


# ---------------------------------------------------------------- the simulated source


def simulated(**overrides) -> dict:
    node = {
        "id": "src",
        "type": "simulated",
        "seed": 11,
        "duration_s": 60,
        "trade_rate_per_s": 4,
        "quote_rate_per_s": 2,
        "bar_interval_s": 15,
        "faults": {
            "duplicate_rate": 0.05,
            "conflict_rate": 0.02,
            "malformed_rate": 0.05,
            "naive_time_rate": 0.03,
            "late_rate": 0.03,
            "late_delay_ms": 8_000,
        },
    }
    node.update(overrides)
    return node


def full(source: dict) -> dict:
    return chain(
        source,
        SCHEMA,
        TIME,
        dedup(60_000),
        watermark(500, 1_000),
    )


def test_the_simulated_source_emits_trades_quotes_and_bars_with_its_faults():
    result = run(full(simulated()))
    kinds = {e["record"]["kind"] for e in out(result)}
    assert kinds == {"trade", "quote", "bar"}
    assert result["simulated"] is True and "Simulated" in result["label"]
    reasons = set(result["dead_letters"]["by_reason"])
    assert {"naive_timestamp", "duplicate_conflict"} <= reasons
    assert reasons & {"missing_field", "bad_type", "bad_value", "crossed_quote"}
    assert stage(result, "dedup")["duplicates"] > 0
    assert result["late_events"]["total"] > 0
    # In event-time order after the watermark, late-accepted events aside.
    on_time = [e["event_ms"] for e in out(result) if not e["late"]]
    assert on_time == sorted(on_time)


def test_the_same_seed_specification_and_input_give_the_same_output_and_metrics():
    spec = full(simulated())
    first, second = run(copy.deepcopy(spec)), run(copy.deepcopy(spec))
    for volatile in ("wall_ms",):
        first.pop(volatile), second.pop(volatile)
    assert first == second
    assert first["digests"]["output_sha256"] == second["digests"]["output_sha256"]
    other = run(full(simulated(seed=12)))
    assert other["digests"]["output_sha256"] != first["digests"]["output_sha256"]


def test_a_run_stops_at_its_event_bound():
    result = run(full(simulated()), limits=st.Limits(max_events=50, max_wall_ms=10_000))
    assert result["status"] == "stopped" and result["stop_reason"] == "max_events"
    assert stage(result, "src")["emitted"] == 50


def test_a_run_stops_at_its_wall_time_bound():
    ticks = iter(range(0, 10**9, 1_000))  # every reading is one second later

    result = run(
        full(simulated()),
        limits=st.Limits(max_events=10_000, max_wall_ms=2_500),
        wall=lambda: next(ticks) / 1000,
    )
    assert result["status"] == "stopped" and result["stop_reason"] == "wall_time"


def test_the_timeline_is_bounded_and_covers_the_run():
    result = run(full(simulated(duration_s=600)))
    timeline = result["timeline"]
    assert 0 < len(timeline) <= st.MAX_TIMELINE_POINTS
    assert timeline[0]["t_ms"] == 0 and timeline[-1]["t_ms"] <= result["virtual_ms"]
    assert sum(p["emitted"] for p in timeline) == stage(result, "src")["emitted"]
    assert set(timeline[0]["depth"]) == {"schema", "time", "dedup", "wm", "out"}


# ---------------------------------------------------------------- replay


def bars() -> list[dict]:
    rows = []
    for security in ("BBB", "AAA"):
        for day in ("2024-01-04", "2024-01-02", "2024-01-03"):
            close = 10.0 + int(day[-1])
            rows.append(
                {
                    "security_id": security,
                    "time": day,
                    "open": close,
                    "high": close + 1,
                    "low": close - 1,
                    "close": close,
                    "volume": 1000.0,
                }
            )
    return rows


REPLAY_SOURCE = {"id": "src", "type": "replay", "dataset_id": "d1"}
DATASET = {"dataset_id": "d1", "number": 2, "version_id": "v2", "sha256": "ab" * 32}


def replay() -> st.ReplayInput:
    return st.ReplayInput(rows=bars(), dataset={**DATASET, "synthetic": True, "label": "x"})


def test_replay_emits_stored_bars_in_event_time_order_at_the_session_close():
    result = run(chain({**REPLAY_SOURCE}), replay=replay())
    events = out(result)
    assert [(e["record"]["time"], e["record"]["symbol"]) for e in events] == [
        (f"{day}T21:00:00+00:00", sid)
        for day in ("2024-01-02", "2024-01-03", "2024-01-04")
        for sid in ("AAA", "BBB")
    ]
    assert events[0]["record"]["id"] == "d1:v2:AAA:2024-01-02"
    assert all(e["arrival_ms"] == 0 for e in events)  # as fast as possible: one burst
    assert result["source"]["dataset"]["version_id"] == "v2"


def test_replay_speed_maps_event_time_to_virtual_time_without_sleeping():
    spec = chain({**REPLAY_SOURCE, "speed": 86_400})  # one day of event time a second
    result = run(spec, replay=replay())
    arrivals = sorted({e["arrival_ms"] for e in out(result)})
    assert arrivals == [0, 1_000, 2_000]
    assert result["virtual_ms"] >= 2_000


def test_replay_passes_through_the_stages_unchanged():
    result = run(chain({**REPLAY_SOURCE}, SCHEMA, TIME, dedup(86_400_000)), replay=replay())
    assert len(out(result)) == 6 and result["dead_letters"]["total"] == 0


# ---------------------------------------------------------------- validation


def messages(raw: dict) -> str:
    return " | ".join(e["message"] for e in st.validate(raw))


def base() -> dict:
    return chain(inline([(0, trade("a", T0))]), SCHEMA, TIME)


def test_a_valid_pipeline_has_no_errors_and_parses():
    assert st.validate(base()) == []
    spec = st.parse(base())
    assert [n.id for n in spec.nodes] == ["src", "schema", "time", "out"]


def test_a_cycle_is_refused():
    raw = base()
    raw["nodes"].insert(3, {"id": "again", "type": "validate_schema"})
    raw["edges"] = [
        {"source": "src", "target": "schema"},
        {"source": "schema", "target": "time"},
        {"source": "time", "target": "again"},
        {"source": "again", "target": "time"},
        {"source": "again", "target": "out"},
    ]
    assert "cycle" in messages(raw)


def test_an_unknown_stage_type_is_refused():
    raw = base()
    raw["nodes"][1] = {"id": "schema", "type": "teleport"}
    assert "teleport" in messages(raw)
    with pytest.raises(st.SpecError):
        st.parse(raw)


@pytest.mark.parametrize(
    ("change", "needle"),
    [
        (lambda r: r["edges"].append({"source": "out", "target": "schema"}), "sink"),
        (lambda r: r["edges"].append({"source": "src", "target": "time"}), "one input"),
        (lambda r: r["edges"].append({"source": "src", "target": "ghost"}), "ghost"),
        (lambda r: r["nodes"].append({"id": "src", "type": "preview_sink"}), "unique"),
        (lambda r: r["nodes"].append({"id": "src2", "type": "simulated"}), "one source"),
        (lambda r: r["nodes"].append({"id": "loose", "type": "preview_sink"}), "loose"),
        (lambda r: r["nodes"].pop(), "sink"),
        (
            lambda r: r["edges"].append({"source": "schema", "target": "out", "port": "late"}),
            "late",
        ),
    ],
)
def test_malformed_graphs_are_refused(change, needle):
    raw = base()
    change(raw)
    assert needle in messages(raw), messages(raw)


def test_stages_that_need_event_times_need_a_normaliser_upstream():
    raw = chain(inline([(0, trade("a", T0))]), SCHEMA, dedup(1_000))
    assert "normalize_time" in messages(raw)
    raw = chain(inline([(0, trade("a", T0))]), SCHEMA, watermark(0, 0))
    assert "normalize_time" in messages(raw)


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r["nodes"][1].update(queue={"capacity": 10**9}),
        lambda r: r["nodes"][1].update(queue={"capacity": 5, "policy": "teleport"}),
        lambda r: r["nodes"][1].update(rate_per_s=0),
        lambda r: r["nodes"][1].update(retry={"max_attempts": 99}),
        lambda r: r.update(tick_ms=0),
        lambda r: r["nodes"].extend({"id": f"n{i}", "type": "preview_sink"} for i in range(40)),
        lambda r: r["nodes"][0].update(events=[{"arrival_ms": 0, "record": {}}] * 5_000),
    ],
)
def test_values_out_of_bounds_are_refused(change):
    raw = base()
    change(raw)
    assert st.validate(raw)


def test_the_designer_templates_are_valid():
    for name, template in st.TEMPLATES.items():
        spec = copy.deepcopy(template["spec"])
        if template["needs_dataset"]:
            spec["nodes"][0]["dataset_id"] = "d1"
        assert st.validate(spec) == [], name
