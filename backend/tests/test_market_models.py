"""The market simulator's closed forms (docs/MARKET_SIMULATOR.md, "Models"):
Avellaneda–Stoikov quotes, the TWAP, VWAP, POV and Almgren–Chriss schedules, and
the square-root impact reference curve. Each test puts its arithmetic in the
comments, so the expected numbers can be checked by hand.
"""

import math
from fractions import Fraction

import pytest
from quanta.domain.marketsim import models

# ---------------------------------------------------------------------------
# Avellaneda & Stoikov (2008), Quantitative Finance 8(3), 217-224


def test_reservation_price_and_spread_equal_the_closed_form():
    # s = 10000, q = 200, gamma = 0.01, sigma = 2 (price units per sqrt(second)),
    # T - t = 30 s, k = 0.5 (per price unit).
    # r = s - q * gamma * sigma^2 * (T - t) = 10000 - 200 * 0.01 * 4 * 30 = 10000 - 240 = 9760
    # spread = gamma * sigma^2 * (T - t) + (2 / gamma) * ln(1 + gamma / k)
    #        = 0.01 * 4 * 30 + 200 * ln(1.02) = 1.2 + 3.9605261... = 5.1605261...
    r = models.reservation_price(10000, 200, 0.01, 2.0, 30.0)
    spread = models.optimal_spread(0.01, 2.0, 30.0, 0.5)
    assert r == pytest.approx(9760.0, abs=1e-9)
    assert spread == pytest.approx(1.2 + 200 * math.log(1.02), abs=1e-12)
    assert spread == pytest.approx(5.160526, abs=1e-6)
    # Flat inventory: the reservation price is the mid.
    assert models.reservation_price(10000, 0, 0.01, 2.0, 30.0) == 10000
    # Short inventory raises it: q = -50 gives 10000 + 50 * 0.01 * 4 * 30 = 10060.
    assert models.reservation_price(10000, -50, 0.01, 2.0, 30.0) == pytest.approx(10060.0)
    # At the horizon only the order-arrival term is left: (2 / 0.01) * ln(1.02).
    assert models.optimal_spread(0.01, 2.0, 0.0, 0.5) == pytest.approx(200 * math.log(1.02))


def test_avellaneda_stoikov_quotes_round_outward_to_the_tick():
    # Quotes are r -/+ spread / 2 = 9760 -/+ 2.5802630... = 9757.4197... and 9762.5802...
    # The bid rounds down and the ask up: tick 1 gives 9757 / 9763, tick 5 gives 9755 / 9765.
    quote = models.avellaneda_stoikov(10000, 200, 0.01, 2.0, 0.5, 30.0, tick=1)
    assert quote.reservation == pytest.approx(9760.0)
    assert quote.spread == pytest.approx(5.160526, abs=1e-6)
    assert (quote.bid, quote.ask) == (9757, 9763)
    coarse = models.avellaneda_stoikov(10000, 200, 0.01, 2.0, 0.5, 30.0, tick=5)
    assert (coarse.bid, coarse.ask) == (9755, 9765)
    # A spread below one tick still leaves the quotes one tick apart.
    tight = models.avellaneda_stoikov(10000, 0, 1e-9, 1e-6, 1e9, 1.0, tick=1)
    assert tight.ask - tight.bid >= 1
    with pytest.raises(ValueError):
        models.avellaneda_stoikov(10000, 0, 0.0, 2.0, 0.5, 30.0, tick=1)
    with pytest.raises(ValueError):
        models.avellaneda_stoikov(10000, 0, 0.01, 2.0, 0.0, 30.0, tick=1)


# ---------------------------------------------------------------------------
# Execution schedules: children are cumulative targets rounded to whole lots,
# child_j = R(L * F_j) - R(L * F_(j-1)), R rounding half up, so they sum to L.


def test_twap_splits_evenly_and_rounds_cumulatively():
    # 1000 shares in lots of 10 = 100 lots over 7 slices: R(100 * j / 7) for j = 1..7 is
    # 14, 29, 43, 57, 71, 86, 100 (14.29, 28.57, 42.86, 57.14, 71.43, 85.71, 100),
    # so the children are 14, 15, 14, 14, 14, 15, 14 lots.
    children = models.twap_schedule(1000, 7, lot=10)
    assert children == [140, 150, 140, 140, 140, 150, 140]
    assert sum(children) == 1000
    assert all(abs(c - 1000 / 7) <= 10 for c in children)
    assert models.twap_schedule(300, 3, lot=100) == [100, 100, 100]
    with pytest.raises(ValueError):
        models.twap_schedule(1005, 3, lot=10)  # not whole lots


def test_vwap_follows_the_volume_profile():
    # Profile 1, 2, 3, 4 (sum 10): cumulative fractions 0.1, 0.3, 0.6, 1.0.
    # 500 lots of 1: R(50), R(150), R(300), R(500) give children 50, 100, 150, 200.
    assert models.vwap_schedule(500, [1, 2, 3, 4], lot=1) == [50, 100, 150, 200]
    # 33 lots of 100 over 0.2, 0.3, 0.5: R(6.6) = 7, R(16.5) = 17, R(33) = 33,
    # so 7, 10 and 16 lots.
    assert models.vwap_schedule(3300, [0.2, 0.3, 0.5], lot=100) == [700, 1000, 1600]
    # A flat profile is TWAP.
    assert models.vwap_schedule(1000, [1] * 7, lot=10) == models.twap_schedule(1000, 7, lot=10)
    with pytest.raises(ValueError):
        models.vwap_schedule(100, [1, -1], lot=1)


def test_pov_targets_a_share_of_total_volume():
    # Rate rho of total volume, own volume included: own = rho / (1 - rho) * others.
    # rho = 0.1 and 9000 shares by others: 0.1 / 0.9 * 9000 = 1000 exactly.
    assert models.pov_target(0.1, 9000, lot=1) == 1000
    # rho = 0.2, others 1234, lots of 10: 0.25 * 1234 = 308.5 -> 30 whole lots = 300.
    assert models.pov_target(0.2, 1234, lot=10) == 300
    # Exact arithmetic: 0.3 / 0.7 * 7000 is 3000, never 2999 from binary rounding.
    assert models.pov_target(0.3, 7000, lot=1) == 3000
    assert models.pov_target(0.25, 0, lot=1) == 0
    target = models.pov_target(0.15, 12345, lot=5)
    assert target == 5 * math.floor(Fraction(15, 85) * 12345 / 5)
    with pytest.raises(ValueError):
        models.pov_target(1.0, 10, lot=1)


def test_almgren_chriss_holdings_do_not_overflow_for_a_steep_trajectory():
    # kappa T is far past 710, where sinh(kappa T) overflows a double; the holdings use
    # sinh(a) / sinh(b) = exp(a - b) expm1(-2a) / expm1(-2b) instead.
    kappa = models.almgren_chriss_kappa(100.0, 500, 1e3, 1e-6, 0.0, 1e3)
    assert kappa * 100.0 > 710
    holdings = models.almgren_chriss_holdings(1.0, 100.0, 500, 1e3, 1e-6, 0.0, 1e3)
    assert holdings[0] == pytest.approx(1.0) and holdings[-1] == 0.0
    assert all(math.isfinite(x) for x in holdings)
    assert all(a >= b for a, b in zip(holdings, holdings[1:]))
    with pytest.raises(ValueError):
        models.almgren_chriss_kappa(100.0, 5, 1e300, 1e-300, 0.0, 1e3)


def test_almgren_chriss_holdings_equal_the_closed_form():
    # Almgren & Chriss (2000/2001), J. Risk 3(2): x_j = X sinh(kappa (T - t_j)) / sinh(kappa T),
    # with eta~ = eta - gamma tau / 2, kappa~^2 = lambda sigma^2 / eta~ and
    # cosh(kappa tau) = 1 + kappa~^2 tau^2 / 2.
    # T = 10, N = 5, tau = 2, sigma = 0.5, eta = 0.1, gamma = 0.02, lambda = 0.04:
    # eta~ = 0.1 - 0.02 = 0.08; kappa~^2 = 0.04 * 0.25 / 0.08 = 0.125;
    # cosh(kappa tau) = 1 + 0.125 * 4 / 2 = 1.25, so kappa tau = acosh(1.25) = ln 2.
    # sinh(m ln 2) = (2^m - 2^-m) / 2, so x_j / X = sinh((5 - j) ln 2) / sinh(5 ln 2)
    # = (2^(5-j) - 2^(j-5)) / (32 - 1/32) = 510/1023, 252/1023, 120/1023, 48/1023, 0.
    holdings = models.almgren_chriss_holdings(1023, 10.0, 5, 0.5, 0.1, 0.02, 0.04)
    assert holdings == pytest.approx([1023, 510, 252, 120, 48, 0], abs=1e-9)
    assert models.almgren_chriss_kappa(10.0, 5, 0.5, 0.1, 0.02, 0.04) == pytest.approx(
        math.log(2) / 2
    )
    # Whole lots: X = 1023 lots of 1 trades 513, 258, 132, 72, 48.
    assert models.almgren_chriss_schedule(1023, 10.0, 5, 0.5, 0.1, 0.02, 0.04, lot=1) == [
        513,
        258,
        132,
        72,
        48,
    ]
    # Risk-neutral (lambda = 0) is the straight line, which is TWAP.
    line = models.almgren_chriss_holdings(1000, 10.0, 5, 0.5, 0.1, 0.02, 0.0)
    assert line == [1000, 800, 600, 400, 200, 0]
    assert models.almgren_chriss_schedule(
        1000, 10.0, 5, 0.5, 0.1, 0.02, 0.0, lot=10
    ) == models.twap_schedule(1000, 5, lot=10)
    # And lambda -> 0 tends to it.
    near = models.almgren_chriss_holdings(1000, 10.0, 5, 0.5, 0.1, 0.02, 1e-12)
    assert near == pytest.approx(line, abs=1e-6)
    # More risk aversion trades faster at the start.
    eager = models.almgren_chriss_holdings(1000, 10.0, 5, 0.5, 0.1, 0.02, 1.0)
    assert eager[1] < 510 / 1023 * 1000 < line[1]
    with pytest.raises(ValueError):  # eta~ <= 0: permanent impact too large for this tau
        models.almgren_chriss_holdings(1000, 10.0, 5, 0.5, 0.01, 0.02, 0.04)


# ---------------------------------------------------------------------------
# Square-root impact (reference curve only)


def test_square_root_reference_curve():
    # cost = Y * sigma * sqrt(Q / V): Y = 1, sigma = 2% over the period, Q / V = 4%:
    # 0.02 * 0.2 = 0.004 = 40 bps.
    assert models.square_root_cost_bps(400, 10_000, 0.02) == pytest.approx(40.0)
    assert models.square_root_cost_bps(400, 10_000, 0.02, y=0.5) == pytest.approx(20.0)
    assert models.square_root_cost_bps(0, 10_000, 0.02) == 0.0
    curve = models.square_root_curve(0.02, [0.01, 0.04, 0.25])
    assert [round(point["cost_bps"], 9) for point in curve] == [20.0, 40.0, 100.0]
    with pytest.raises(ValueError):
        models.square_root_cost_bps(1, 0, 0.02)
