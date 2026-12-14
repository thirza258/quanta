"""The liquidity-dependent cost: book walks on hand-made snapshots and a simulation."""

import pytest
from quanta.domain.marketsim import analytics, liquidity
from quanta.domain.marketsim.simulation import simulate
from test_market_sim import small


def snap(time_ms, bids, asks, phase="continuous"):
    mid = (bids[0][0] + asks[0][0]) / 2 if bids and asks else None
    return {"time_ms": time_ms, "phase": phase, "bids": bids, "asks": asks, "mid": mid}


BOOK = snap(1_000, bids=[[99.0, 100], [98.0, 200]], asks=[[101.0, 100], [102.0, 300]])


def test_a_walk_takes_levels_best_first():
    assert liquidity.walk([[101.0, 100], [102.0, 300]], 250) == (250, (101 * 100 + 102 * 150) / 250)
    assert liquidity.walk([[101.0, 100]], 500) == (100, 101.0)
    assert liquidity.walk([], 10) == (0, None)


def test_the_walk_cost_is_signed_against_the_mid():
    # Mid 100. A buy of 250 averages 101.6: 160 bps. A sell of 250 averages 98.4: 160 bps.
    buy = liquidity.walk_cost_bps(BOOK, "buy", 250)
    sell = liquidity.walk_cost_bps(BOOK, "sell", 250)
    assert buy["cost_bps"] == pytest.approx(160.0)
    assert sell["cost_bps"] == pytest.approx(160.0)
    assert buy["covered"] and buy["depth"] == 400 and buy["size_to_depth"] == 250 / 400
    too_big = liquidity.walk_cost_bps(BOOK, "buy", 1_000)
    assert too_big["covered"] is False and too_big["walked"] == 400


def test_the_arrival_book_is_the_last_usable_snapshot_at_or_before_arrival():
    later = snap(5_000, bids=[[99.0, 10]], asks=[[110.0, 10]])
    auction = snap(500, bids=[[99.0, 1]], asks=[[101.0, 1]], phase="pre_open")
    snapshots = [auction, BOOK, later]
    times = [s["time_ms"] for s in snapshots]
    found = liquidity.at_arrival(snapshots, times, 4_999, "buy", 100)
    assert found["snapshot_ms"] == 1_000 and found["cost_bps"] == pytest.approx(100.0)
    # Before any usable snapshot, the first one after is used.
    assert liquidity.at_arrival(snapshots, times, 0, "buy", 100)["snapshot_ms"] == 1_000
    assert liquidity.at_arrival([auction], [500], 600, "buy", 1) is None


def test_the_curve_reports_cost_and_coverage_by_size():
    thin = snap(2_000, bids=[[99.0, 20]], asks=[[101.0, 20]])
    found = liquidity.curve([BOOK, thin], fractions=[0.1, 1.0])
    # Mean displayed depth: asks (400 + 20) / 2 = 210, bids (300 + 20) / 2 = 160; 185.
    assert found["mean_depth"] == 185 and found["snapshots"] == 2
    small_size, large = found["points"]
    assert small_size["quantity"] == 18 and small_size["buy_coverage"] == 1.0
    assert small_size["buy_cost_bps"] == pytest.approx(100.0)
    assert large["quantity"] == 185 and large["buy_coverage"] == 0.5
    # Only BOOK fills 185 to buy: 100 at 101 and 85 at 102.
    assert large["buy_cost_bps"] == pytest.approx(((101 * 100 + 102 * 85) / 185 - 100) / 100 * 1e4)
    assert liquidity.curve([]) == {"mean_depth": None, "points": []}


def test_a_simulation_report_has_the_curve_and_each_parent_order_its_arrival_walk():
    config = small()
    result, sim = simulate(config)
    report = analytics.report(result, config.model_dump(mode="json"), log=sim.book_log)
    assert report["analytics_version"] == 3
    curve = report["market"]["liquidity_cost"]
    assert curve["snapshots"] > 0 and len(curve["points"]) == len(liquidity.FRACTIONS)
    costs = [p["buy_cost_bps"] for p in curve["points"] if p["buy_coverage"] == 1.0]
    assert costs == sorted(costs)  # a larger size never walks cheaper in the same books
    measured = [row for row in report["execution"] if row.get("fills")]
    assert measured
    for row in measured:
        book = row["arrival_book"]
        assert book["depth"] > 0 and book["size_to_depth"] == row["quantity"] / book["depth"]
        if book["covered"]:
            assert row["saved_vs_sweep_bps"] == pytest.approx(
                row["book_walk_cost_bps"] - row["slippage_bps"]
            )
        else:
            assert row["book_walk_cost_bps"] is None and row["saved_vs_sweep_bps"] is None
