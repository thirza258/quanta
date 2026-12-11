"""Order-flow imbalance, mark-outs and adverse selection in the market simulator
(docs/MARKET_SIMULATOR.md, "Order-flow imbalance and adverse selection").

- e_n follows Cont, Kukanov and Stoikov (2014) on a hand-computed book sequence,
  including a side that empties and one that appears;
- the regression recovers a known slope; degenerate inputs give None, never NaN;
- a scripted fill followed by a known mid path gives exact mark-outs, and
  effective spread = realized spread + price impact holds for every participant;
- bars and samples that touch a call, a halt or the close are left out;
- the imbalance table's buckets and counts are deterministic;
- the analytics never change the result, its tape or its digest; market-model-1
  results are measured from their snapshots, with event horizons unavailable.
"""

import copy
import hashlib
import json
from pathlib import Path

import pytest
from quanta.domain.marketsim import analytics, microstructure
from quanta.domain.marketsim.config import Market, Session, SimulationConfig, SymmetricMaker
from quanta.domain.marketsim.simulation import SNAPSHOT_COLUMNS, TAPE_COLUMNS, canonical, simulate
from quanta.engine.orderbook import Book, Matching, OrderType, ReportKind, Side, cancel, submit
from test_market_sim import small
from test_market_sim_orders import every_type

FIXTURE = Path(__file__).parent / "fixtures" / "market_sim_v1.json"
MARKETS = "/api/v1/simulator/markets"


# ---------------------------------------------------------------------------
# e_n on a hand-computed book sequence


# (bid, bid size, ask, ask size) after each event; 0 is an empty side.
STATES = [
    (0, 0, 0, 0),  # S0: empty book
    (99, 100, 0, 0),  # S1: a bid appears
    (99, 100, 101, 100),  # S2: an ask appears
    (99, 100, 101, 60),  # S3: a market buy takes 40 from the ask (size-only change)
    (100, 50, 101, 60),  # S4: the bid moves up
    (100, 50, 101, 120),  # S5: the ask grows (size-only change)
    (100, 50, 101, 60),  # S6: the ask shrinks (size-only change)
    (100, 50, 0, 0),  # S7: the ask side empties
    (100, 50, 103, 30),  # S8: an ask appears higher
]
# e_n by hand from I{Pb_n >= Pb_n-1} qb_n - I{Pb_n <= Pb_n-1} qb_n-1
#                  - I{Pa_n <= Pa_n-1} qa_n + I{Pa_n >= Pa_n-1} qa_n-1,
# an empty bid being below every price and an empty ask above every price.
E = [100, -100, 40, 50, -60, 60, 60, -30]


def test_event_ofi_matches_the_hand_computed_contributions():
    got = [microstructure.event_ofi(a, b) for a, b in zip(STATES, STATES[1:], strict=False)]
    assert got == E
    # Bid down: the old bid's size leaves; ask down: the new ask's size arrives.
    assert microstructure.event_ofi((101, 2, 102, 7), (100, 8, 102, 7)) == -2
    assert microstructure.event_ofi((100, 8, 102, 7), (100, 8, 101, 4)) == -4
    # Ask up: the old ask's size leaves; bid side empties.
    assert microstructure.event_ofi((100, 8, 101, 4), (100, 8, 102, 6)) == 4
    assert microstructure.event_ofi((100, 8, 101, 4), (0, 0, 101, 4)) == -8
    # Nothing on either side, before and after.
    assert microstructure.event_ofi((0, 0, 0, 0), (0, 0, 0, 0)) == 0


def test_ofi_sums_events_per_bar_with_depth_and_mid_change():
    # Bars over the hand sequence: (start_ms, end_ms, first state, last state).
    brackets = [(0, 1_000, 0, 3), (1_000, 2_000, 3, 4), (2_000, 3_000, 4, 6), (3_000, 4_000, 6, 6),
                (4_000, 5_000, 6, 8)]  # fmt: skip
    rows = microstructure.ofi_bars(STATES, brackets, tick=1)
    columns = microstructure.BAR_COLUMNS
    bars = [dict(zip(columns, row, strict=True)) for row in rows]
    assert [b["ofi"] for b in bars] == [40, 50, 0, 0, 30]
    assert [b["events"] for b in bars] == [3, 1, 2, 0, 2]
    # The first bar starts on an empty book: no mid, no change.
    assert [b["mid_change_ticks"] for b in bars] == [None, 0.5, 0.0, 0.0, 1.0]
    # Depth: mean (qb + qa) / 2 over the two-sided states after each event; a bar
    # with no event keeps its opening state.
    assert bars[1]["depth"] == 55 and bars[2]["depth"] == (85 + 55) / 2
    assert bars[3]["depth"] == 55 and bars[4]["depth"] == 40  # S7 is one-sided
    assert bars[1]["normalized_ofi"] == pytest.approx(50 / 55)
    # S1 is one-sided: the first bar's depth is S2's and S3's.
    assert bars[0]["depth"] == pytest.approx(((100 + 100) / 2 + (100 + 60) / 2) / 2)


# ---------------------------------------------------------------------------
# Regression


def test_the_regression_recovers_a_known_slope():
    xs = [float(x) for x in range(-20, 21)]
    exact = microstructure.ols(xs, [0.1 + 0.25 * x for x in xs])
    assert exact["n"] == 41
    assert exact["slope"] == pytest.approx(0.25) and exact["intercept"] == pytest.approx(0.1)
    assert exact["r2"] == pytest.approx(1.0) and exact["slope_se"] == pytest.approx(0, abs=1e-12)
    # Deterministic noise that sums to zero and is orthogonal to x.
    noise = [(-1) ** i * 0.5 for i in range(len(xs))]
    noisy = microstructure.ols(xs, [-0.3 + 0.04 * x + e for x, e in zip(xs, noise, strict=True)])
    assert noisy["slope"] == pytest.approx(0.04, abs=2e-3)
    assert 0 < noisy["r2"] < 1 and noisy["slope_se"] > 0
    # Degenerate inputs give None, never NaN or infinity.
    flat = microstructure.ols([1.0] * 5, [1.0, 2.0, 3.0, 4.0, 5.0])
    assert flat["slope"] is None and flat["r2"] is None and flat["n"] == 5
    still = microstructure.ols([1.0, 2.0, 3.0], [2.0, 2.0, 2.0])
    assert still["slope"] == 0 and still["r2"] is None
    assert microstructure.ols([1.0, 2.0], [1.0, 2.0])["slope"] is None


# ---------------------------------------------------------------------------
# A scripted book: one fill, then a known mid path


STEPS = [
    (100, "a_bid", 0, ("buy", 100, 99)),
    (100, "a_ask", 0, ("sell", 100, 101)),
    (500, "take", 1, ("buy", 40, None)),  # a market buy of 40 at 101
    (1_500, "c_bid", 2, ("buy", 50, 100)),
    (2_500, "c_ask", 2, ("sell", 60, 101)),
    (3_500, "a_ask", None, None),  # cancel
    (6_000, "c_ask", None, None),  # cancel: the ask side empties
    (6_000, "c_ask2", 2, ("sell", 30, 103)),
]


def scripted(steps=STEPS, until_ms=40_000, interval_ms=1_000, phases=None):
    """Applies timed steps to a book as the harness does, with a snapshot every
    `interval_ms` after the steps at that millisecond. Returns (result, config, log)."""
    book = Book(1, 1, Matching.PRICE_TIME)
    ids, tape, snapshots = {}, [], []

    def top():
        t = book.top()
        return t.bid, t.bid_quantity, t.ask, t.ask_quantity

    def mid():
        bid, _, ask, _ = top()
        return (bid + ask) / 2 if bid and ask else None

    pending = list(steps)
    for now in range(0, until_ms + 1, interval_ms):
        while pending and pending[0][0] <= now:
            time, label, agent, order = pending.pop(0)
            before = mid()
            if order is None:
                event = cancel(ids[label])
            else:
                side, quantity, price = order
                kind = OrderType.MARKET if price is None else OrderType.LIMIT
                event = submit(agent + 1, Side.BUY if side == "buy" else Side.SELL, kind,
                               quantity, price or 0)  # fmt: skip
            first = len(tape)
            for r in book.apply(event):
                if r.kind == ReportKind.ACCEPTED:
                    ids[label] = r.order_id
                if r.kind == ReportKind.FILL:
                    buyer = r.participant if r.side == Side.BUY else r.resting_participant
                    seller = r.resting_participant if r.side == Side.BUY else r.participant
                    tape.append([time, r.price, r.quantity, buyer - 1, seller - 1, int(r.side),
                                 "continuous", 0, 0, before, None, 0, 0])  # fmt: skip
            for row in tape[first:]:
                row[10] = mid()
        bid, bid_size, ask, ask_size = top()
        snapshots.append(
            [now, "continuous", [[bid, bid_size]] if bid else [], [[ask, ask_size]] if ask else [],
             tape[-1][1] if tape else 0, mid(), None, None, book.stats().events]
        )  # fmt: skip
    result = {
        "market_model_version": 2,
        "tape": {"columns": list(TAPE_COLUMNS), "rows": tape},
        "snapshots": {"columns": list(SNAPSHOT_COLUMNS), "rows": snapshots},
        "phases": phases or [{"time_ms": 0, "phase": "continuous", "cause": "session"}],
        "accounts": [{"agent": 0}, {"agent": 1}, {"agent": 2}],
    }
    config = {"market": {"tick_size": 1}, "output": {"snapshot_interval_ms": interval_ms}}
    return result, config, book.save()


def horizon(block, unit, value):
    [row] = [h for h in block["horizons"] if h["unit"] == unit and h["horizon"] == value]
    return row


def test_the_scripted_book_replays_to_the_hand_states():
    result, _, log = scripted()
    states, fills = microstructure.replay(log)
    assert states == STATES
    assert fills == [3]  # the market buy, the log's third event
    assert result["tape"]["rows"][0][9] == 100.0  # mid before the fill


def test_mark_outs_and_the_spread_decomposition_on_a_known_mid_path():
    result, config, log = scripted()
    out = microstructure.analyse(result, config, log)
    taker, maker, other = (out["participants"][i] for i in (1, 0, 2))
    assert other["fills"] == 0 and all(h["fills"] == 0 for h in other["horizons"])
    assert taker["fills"] == maker["fills"] == 1 and taker["quantity"] == 40
    assert (taker["took_quantity"], taker["provided_quantity"]) == (40, 0)
    assert (maker["took_quantity"], maker["provided_quantity"]) == (0, 40)

    # Fill: buy 40 at 101, mid before 100. One event later the mid is 100.5
    # (the bid moved up); five events later 101.5 (the ask left and came back higher).
    for unit, value, after in (("events", 1, 100.5), ("events", 5, 101.5),
                               ("ms", 1_000, 100.5), ("ms", 5_000, 101.5),
                               ("ms", 30_000, 101.5)):  # fmt: skip
        t, m = horizon(taker, unit, value), horizon(maker, unit, value)
        assert t["fills"] == m["fills"] == 1 and t["dropped"] == 0
        # Mark-out P&L: s q (m_h - p), in the participant's own direction.
        assert t["markout"] == pytest.approx(40 * (after - 101))
        assert m["markout"] == pytest.approx(-40 * (after - 101))
        assert t["markout_bps"] == pytest.approx((after - 101) / 100 * 1e4)
        assert m["markout_bps"] == pytest.approx(-t["markout_bps"])
        # Huang-Stoll with the trade's sign d = +1 (a buyer-initiated trade).
        effective, realized, impact = 100.0, (101 - after) / 100 * 1e4, (after - 100) / 100 * 1e4
        for side in (t["took"], m["provided"]):
            assert side["quantity"] == 40
            assert side["effective_bps"] == pytest.approx(effective)
            assert side["realized_bps"] == pytest.approx(realized)
            assert side["impact_bps"] == pytest.approx(impact)
            assert side["adverse_share"] == pytest.approx(impact / effective)
            assert side["effective_bps"] == pytest.approx(side["realized_bps"] + side["impact_bps"])
        assert t["provided"]["quantity"] == 0 and t["provided"]["effective_bps"] is None
        # The maker's mark-out is its realized spread; the taker's is minus it.
        assert m["markout_bps"] == pytest.approx(m["provided"]["realized_bps"])
        assert t["markout_bps"] == pytest.approx(-t["took"]["realized_bps"])
    # Thirty events later there is no event: the horizon leaves the log, so it is dropped.
    late = horizon(taker, "events", 30)
    assert late["fills"] == 0 and late["dropped"] == 1 and late["markout_bps"] is None

    market = out["market"]
    assert market["available"] and market["source"] == "book_log" and market["unit"] == "events"
    five = [s for s in market["spreads"] if s["unit"] == "events" and s["horizon"] == 5][0]
    assert five["trades"] == 1 and five["effective_bps"] == pytest.approx(100.0)
    assert five["impact_bps"] == pytest.approx(150.0) and five["realized_bps"] == pytest.approx(-50)


def test_the_scripted_book_gives_hand_computed_bars():
    result, config, log = scripted(until_ms=6_000)
    ofi = microstructure.analyse(result, config, log)["market"]["ofi"]
    bars = [dict(zip(ofi["columns"], row, strict=True)) for row in ofi["rows"]]
    assert [(b["start_ms"], b["end_ms"]) for b in bars] == [
        (0, 1_000), (1_000, 2_000), (2_000, 3_000), (3_000, 4_000), (4_000, 5_000), (5_000, 6_000)
    ]  # fmt: skip
    assert [b["ofi"] for b in bars] == [40, 50, -60, 60, 0, 30]
    assert [b["mid_change_ticks"] for b in bars] == [None, 0.5, 0.0, 0.0, 0.0, 1.0]
    # Five bars have a mid change; the regression is theirs.
    assert ofi["regression"]["n"] == 5
    xs, ys = [50, -60, 60, 0, 30], [0.5, 0.0, 0.0, 0.0, 1.0]
    assert ofi["regression"]["slope"] == pytest.approx(microstructure.ols(xs, ys)["slope"])
    assert ofi["stylized_slope"] == 0.5


# ---------------------------------------------------------------------------
# The imbalance table


def test_the_imbalance_table_buckets_hand_states():
    table = microstructure.imbalance_table(STATES, [(0, 8)], tick=1, horizons=(1,))
    [one] = table["horizons"]
    assert one["horizon"] == 1 and one["samples"] == 4
    rows = {(r["low"], r["high"]): r for r in one["rows"]}
    assert [(r["low"], r["high"]) for r in one["rows"]] == [
        (-1.0, -0.6), (-0.6, -0.2), (-0.2, 0.2), (0.2, 0.6), (0.6, 1.0)
    ]  # fmt: skip
    # S2: imbalance 0, no move. S4: -0.09, no move. Both in the middle bucket.
    middle = rows[(-0.2, 0.2)]
    assert middle["count"] == 2 and middle["mean_change_ticks"] == 0
    assert middle["unchanged"] == 2 and middle["hit_rate"] == 0.0  # S4 is a miss; S2 has no sign
    # S3: +0.25 and the mid rose half a tick.
    up = rows[(0.2, 0.6)]
    assert (up["count"], up["mean_change_ticks"], up["up"], up["hit_rate"]) == (1, 0.5, 1, 1.0)
    # S5: -0.41 and no move: a miss.
    down = rows[(-0.6, -0.2)]
    assert (down["count"], down["unchanged"], down["hit_rate"]) == (1, 1, 0.0)
    empty = rows[(0.6, 1.0)]
    assert empty["count"] == 0 and empty["mean_change_ticks"] is None and empty["hit_rate"] is None


def test_the_imbalance_table_is_deterministic_on_a_run():
    config = small()
    result, sim = simulate(config)
    document = config.model_dump(mode="json")
    first = microstructure.analyse(result, document, sim.book_log)["market"]["imbalance"]
    again = microstructure.analyse(result, document, sim.book_log)["market"]["imbalance"]
    assert first == again
    assert [h["horizon"] for h in first["horizons"]] == list(microstructure.EVENT_HORIZONS)
    for h in first["horizons"]:
        assert sum(r["count"] for r in h["rows"]) == h["samples"] > 100
        for r in h["rows"]:
            assert r["up"] + r["down"] + r["unchanged"] == r["count"]


# ---------------------------------------------------------------------------
# Runs: phases, mapping, identity, the scripted user


def halting():
    return small(
        session=Session(
            pre_open_s=30,
            continuous_s=300,
            closing_auction_s=30,
            auctions=[{"at_s": 150, "call_s": 20}],
            halts=[{"at_s": 250, "duration_s": 15}],
        ),
        market=Market(reopen_auction_s=10),
    )


def test_the_rebuilt_l1_matches_every_continuous_snapshot():
    for config in (halting(), every_type()):
        result, sim = simulate(config)
        states, fills = microstructure.replay(sim.book_log)
        assert len(fills) == len(result["tape"]["rows"])
        columns = result["snapshots"]["columns"]
        for row in result["snapshots"]["rows"]:
            snap = dict(zip(columns, row, strict=True))
            if snap["phase"] != "continuous":
                continue
            bid, bid_size, ask, ask_size = states[snap["book_events"]]
            assert (bid, bid_size) == (tuple(snap["bids"][0]) if snap["bids"] else (0, 0))
            assert (ask, ask_size) == (tuple(snap["asks"][0]) if snap["asks"] else (0, 0))


def test_bars_and_marks_leave_out_calls_halts_and_the_close():
    config = halting()
    result, sim = simulate(config)
    out = microstructure.analyse(result, config.model_dump(mode="json"), sim.book_log)
    ofi = out["market"]["ofi"]
    continuous = []
    phases = result["phases"]
    for i, p in enumerate(phases):
        if p["phase"] == "continuous":
            end = phases[i + 1]["time_ms"] if i + 1 < len(phases) else float("inf")
            continuous.append((p["time_ms"], end))
    for row in ofi["rows"]:
        bar = dict(zip(ofi["columns"], row, strict=True))
        # Every bar lies inside one continuous stretch, entry excluded.
        assert any(lo <= bar["start_ms"] and bar["end_ms"] < hi for lo, hi in continuous)
    assert ofi["excluded_bars"] > 0
    assert ofi["regression"]["n"] > 100 and ofi["regression"]["slope"] > 0
    # Auction prints are counted apart, never marked out.
    auction_quantity = sum(r[2] for r in result["tape"]["rows"] if r[5] == 0)
    blocks = out["participants"].values()
    assert sum(b["auction_quantity"] for b in blocks) == 2 * auction_quantity
    assert out["market"]["excluded"]["auction_fills"] == sum(
        1 for r in result["tape"]["rows"] if r[5] == 0
    )


def test_effective_equals_realized_plus_impact_for_every_participant():
    config = every_type()
    result, sim = simulate(config)
    report = analytics.report(result, config.model_dump(mode="json"), log=sim.book_log)
    seen_user = False
    for p in report["participants"]:
        block = p["adverse_selection"]
        assert block["available"]
        for h in block["horizons"]:
            for role in ("provided", "took"):
                side = h[role]
                if not side["quantity"]:
                    continue
                assert side["effective_bps"] == pytest.approx(
                    side["realized_bps"] + side["impact_bps"], abs=1e-9
                )
            # Mark-out = realized spread on provided fills, minus it on taken ones.
            if h["quantity"]:
                provided, took = h["provided"], h["took"]
                expected = (provided["realized_bps"] or 0) * provided["quantity"] - (
                    took["realized_bps"] or 0
                ) * took["quantity"]
                assert h["markout_bps"] * h["quantity"] == pytest.approx(expected, abs=1e-6)
        if p["kind"] == "user":
            seen_user = True
            assert block["fills"] > 0
    assert seen_user
    makers = [p for p in report["participants"] if p["kind"] in ("symmetric_maker",
                                                                 "avellaneda_stoikov")]  # fmt: skip
    # Not every maker of this roster trades; those that do provide liquidity.
    assert sum(p["adverse_selection"]["provided_quantity"] > 0 for p in makers) >= 2
    # Execution rows carry their agent's block.
    for row in report["execution"]:
        assert row["adverse_selection"] == report["participants"][row["agent"]]["adverse_selection"]
    json.dumps(report, allow_nan=False)  # no NaN or infinity anywhere


def test_the_analytics_never_change_the_result_or_its_digest():
    config = halting()
    result, sim = simulate(config)
    kept = copy.deepcopy(result)
    report = analytics.report(result, config.model_dump(mode="json"), log=sim.book_log)
    assert result == kept
    body = {k: v for k, v in result.items() if k != "result_sha256"}
    assert hashlib.sha256(canonical(body)).hexdigest() == result["result_sha256"]
    again, _ = simulate(config)
    assert again["result_sha256"] == result["result_sha256"]
    assert again["tape"] == result["tape"]
    assert report["analytics_version"] == analytics.ANALYTICS_VERSION == 2
    assert report["microstructure"]["source"] == "book_log"


def test_without_a_log_the_snapshots_are_used_and_event_horizons_are_unavailable():
    config = small()
    result, _ = simulate(config)
    report = analytics.report(result, config.model_dump(mode="json"))
    micro = report["microstructure"]
    assert micro["source"] == "snapshots" and micro["unit"] == "snapshots"
    assert "not per event" in micro["note"]
    assert {h["unit"] for h in micro["horizons"]} == {"ms"}
    for p in report["participants"]:
        assert {h["unit"] for h in p["adverse_selection"]["horizons"]} <= {"ms"}


def test_a_market_model_1_result_is_measured_from_its_snapshots():
    stored = json.loads(FIXTURE.read_text())["stored"]
    report = analytics.report(stored, stored["config"])
    micro = report["microstructure"]
    assert micro["available"] and micro["source"] == "snapshots"
    assert "market model 1" in micro["note"]
    assert micro["ofi"]["rows"] and micro["imbalance"]["horizons"][0]["unit"] == "snapshots"
    json.dumps(report, allow_nan=False)


def test_a_one_maker_run_has_no_trades_to_mark_out():
    config = SimulationConfig(
        seed=2,
        session=Session(pre_open_s=0, continuous_s=20, closing_auction_s=0),
        agents=[SymmetricMaker(name="m", size=100, interval_ms=1_000)],
    )
    result, sim = simulate(config)
    report = analytics.report(result, config.model_dump(mode="json"), log=sim.book_log)
    block = report["participants"][0]["adverse_selection"]
    assert block["fills"] == 0 and all(h["markout_bps"] is None for h in block["horizons"])
    json.dumps(report, allow_nan=False)


# ---------------------------------------------------------------------------
# The API


def test_the_api_reports_microstructure_from_the_stored_log(client, monkeypatch):
    from quanta.domain.marketsim import l3

    config = every_type().model_copy(
        update={"session": Session(pre_open_s=10, continuous_s=60, closing_auction_s=10)}
    )
    payload = config.model_dump(mode="json")
    payload["user"]["orders"] = [o for o in payload["user"]["orders"] if o["at_ms"] < 60_000]
    made = client.post(MARKETS, json=payload)
    assert made.status_code == 201, made.text
    path = f"{MARKETS}/{made.json()['id']}/analytics"
    report = client.get(path).json()
    assert report["analytics_version"] == 2 and report["simulated"] is True
    micro = report["microstructure"]
    assert micro["available"] and micro["source"] == "book_log" and micro["simulated"] is True
    assert {h["unit"] for h in micro["horizons"]} == {"events", "ms"}
    user = [p for p in report["participants"] if p["kind"] == "user"][0]
    assert user["adverse_selection"]["fills"] > 0

    # A log that cannot be read degrades this section, not the report.
    def damaged(*_):
        raise ValueError("the stored book log does not match its digest")

    monkeypatch.setattr(l3, "unpack", damaged)
    fallback = client.get(path)
    assert fallback.status_code == 200
    assert fallback.json()["microstructure"]["source"] == "snapshots"
    assert "damaged" in fallback.json()["microstructure"]["note"]
