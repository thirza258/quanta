"""Risk lab M12: factor risk, liquidity-adjusted VaR and counterparty exposure.

- Factor contributions sum to the total variance and volatility; planted exposures are
  recovered; attribution reconstructs the returns; factor_model is unchanged unless
  the decomposition is asked for.
- Liquidity figures match hand arithmetic (written out below): Bangia et al.'s spread
  cost, days to liquidate, the square-root impact, the liquidation-period VaR, and a
  walk of a hand-built M9 order book.
- Counterparty exposure: netting and collateral by hand, EE against its closed form,
  reproducible profiles per seed, and CVA summed by hand over three periods.
- Every section is labelled simulated or hypothetical; another owner gets 404; an M11
  configuration keeps its digest.
"""

import hashlib
import json
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from quanta.domain import econometrics
from quanta.domain.econometrics import FactorRequest, factor_model
from quanta.domain.research import provenance
from quanta.domain.research.metrics import RISK_FREE_DAILY
from quanta.domain.risk import (
    counterparty,
    factors,
    fixtures,
    liquidity,
    portfolio,
    report,
    scenarios,
)
from quanta.engine.orderbook import Book, OrderType, Side
from quanta.main import app
from scipy.stats import norm

RISK = "/api/v1/risk"
# The default configuration's digest before M12 (df9e642): an M11 request must keep it.
M11_DEFAULT_CONFIG_SHA256 = "18467004d64ab685fe641847d9f0a90e451012cda6440d4768045bcc0aeb0711"


def ok(response, status=200) -> dict:
    assert response.status_code == status, response.text
    return response.json()


def book_of(**fields) -> dict:
    return portfolio.normalize(portfolio.PortfolioCreate.model_validate(fields))


# ---------------------------------------------------------------- factor risk


def test_factor_model_is_unchanged_unless_the_decomposition_is_asked_for():
    base = factor_model(FactorRequest(model="ff3", observations=300, seed=3))
    extended = factor_model(
        FactorRequest(model="ff3", observations=300, seed=3, decomposition=True)
    )
    assert "decomposition" not in base
    assert {k: v for k, v in extended.items() if k != "decomposition"} == base
    # In-sample, the systematic share of the variance is the R squared.
    assert extended["decomposition"]["systematic_share"] == pytest.approx(base["r_squared"])


def test_factor_contributions_sum_to_the_total_variance_and_volatility():
    rng = np.random.default_rng(4)
    mixing = np.array([[1.0, 0.3, 0.0], [0.0, 1.0, 0.2], [0.0, 0.0, 1.0]])
    X = rng.normal(0, 0.01, (400, 3)) @ mixing
    y = 0.0002 + X @ np.array([0.9, -0.4, 0.3]) + rng.normal(0, 0.004, 400)
    found = econometrics.factor_risk(y, X, ["A", "B", "C"])
    risk = found["risk"]
    parts = [c["variance_contribution"] for c in risk["contributions"]]
    # sigma_p^2 = b' Sigma_f b + sigma_e^2 = the sample variance of y (ddof = 1).
    assert math.fsum(parts) + risk["residual_variance"] == pytest.approx(
        np.var(y, ddof=1), rel=1e-10
    )
    assert math.fsum(parts) == pytest.approx(risk["systematic_variance"], rel=1e-12)
    # Euler: sum_k b_k (Sigma_f b)_k / sigma_p + sigma_e^2 / sigma_p = sigma_p.
    vols = [c["volatility_contribution"] for c in risk["contributions"]]
    assert math.fsum(vols) + risk["residual"]["volatility_contribution"] == pytest.approx(
        risk["volatility"], rel=1e-12
    )
    assert risk["volatility"] == pytest.approx(np.std(y, ddof=1), rel=1e-10)
    shares = [c["share_of_variance"] for c in risk["contributions"]]
    assert math.fsum(shares) + risk["residual_share"] == pytest.approx(1.0)
    assert risk["systematic_share"] == pytest.approx(found["r_squared"])
    assert np.allclose(risk["factor_covariance"]["daily"], np.cov(X, rowvar=False, ddof=1))
    b = np.array([e["coefficient"] for e in found["exposures"]])
    assert b @ np.cov(X, rowvar=False, ddof=1) @ b == pytest.approx(risk["systematic_variance"])
    concentration = risk["concentration"]
    assert sum(concentration["shares"].values()) == pytest.approx(1.0)
    assert concentration["hhi"] == pytest.approx(
        sum(s**2 for s in concentration["shares"].values())
    )
    assert concentration["largest"] == "A"


def test_planted_exposures_are_recovered_from_the_synthetic_factors():
    periods = 2000
    generated = factors.synthetic(periods, seed=5)
    F = np.column_stack([generated[n] for n in factors.NAMES])
    planted = np.array([1.1, 0.4, -0.3, 0.2, 0.5, -0.6, 0.25, -0.15])
    rng = np.random.default_rng(9)
    returns = RISK_FREE_DAILY + 0.0001 + F @ planted + rng.normal(0, 0.002, periods)
    book = book_of(
        name="Planted",
        positions=[{"id": "P", "asset_class": "equity", "quantity": 100, "price": 10}],
        history={"returns": {"P": returns.tolist()}},
    )
    section = factors.analyse(book, portfolio.matrix(book), factors.FactorConfig(seed=5), [])
    exposures = section["estimated_exposures"]["exposures"]
    assert [e["factor"] for e in exposures] == list(factors.NAMES)
    got = np.array([e["coefficient"] for e in exposures])
    assert got == pytest.approx(planted, abs=0.05)
    for e, truth in zip(exposures, planted):
        assert abs(e["coefficient"] - truth) < 4 * e["standard_error"]
    assert section["estimated_exposures"]["alpha"]["coefficient"] == pytest.approx(0.0001, abs=3e-4)
    assert section["estimated_exposures"]["r_squared"] > 0.9
    assert section["status"] == "computed" and section["nature"] == "simulated_hypothetical"
    assert "not Fama-French" in section["label"]


def test_position_exposures_reconcile_and_attribution_rebuilds_the_returns():
    fixture = fixtures.portfolio()
    book = portfolio.normalize(fixture)
    history = portfolio.matrix(book)
    warnings = []
    section = factors.analyse(book, history, factors.FactorConfig(), warnings)
    # OLS slopes are linear in the dependent series: sum_i w_i b_i = b_p.
    assert section["reconciliation"]["max_abs_difference"] < 1e-10
    attribution = section["realized_attribution"]
    returns = history @ portfolio.weights(book)
    assert attribution["portfolio_return"] == pytest.approx(float(np.sum(returns)))
    rebuilt = (
        attribution["risk_free"]
        + attribution["alpha"]
        + math.fsum(attribution["factors"].values())
        + attribution["residual"]
    )
    assert rebuilt == pytest.approx(attribution["portfolio_return"], abs=1e-12)
    last = attribution["path"][-1]
    assert last["index"] == len(returns) - 1
    # Realized attribution is kept apart from the ex-ante risk and the estimated exposures.
    assert {"estimated_exposures", "ex_ante_risk", "realized_attribution"} <= set(section)


def test_the_synthetic_market_factor_is_the_fixture_market_factor():
    # The fixture's growth equity loads 1.2 on its market factor; the synthetic library's
    # SYN-MARKET is that factor, so the regression recovers the loading.
    generated = factors.synthetic(fixtures.PERIODS, fixtures.SEED)
    assert np.array_equal(generated["SYN-MARKET"], fixtures.market_factor())
    growth = np.array(fixtures.history()["SYN-EQ-GROWTH"])
    fit = econometrics.fit_factors(growth, generated["SYN-MARKET"][:, None], ["SYN-MARKET"])
    assert fit["beta"][1] == pytest.approx(1.2, abs=0.1)
    # Made-up names after the PRD list, never a real dataset's.
    assert all(name.startswith("SYN-") for name in factors.NAMES)
    assert len(factors.NAMES) == 8
    assert not {"SMB", "HML", "RMW", "CMA", "MOM"} & set(factors.NAMES)
    assert "not Fama-French" in factors.LABEL and "not market data" in factors.LABEL


def test_rolling_exposures_match_a_direct_regression_on_the_last_window():
    book = portfolio.normalize(fixtures.portfolio())
    history = portfolio.matrix(book)
    config = factors.FactorConfig(
        include=["SYN-MARKET", "SYN-SIZE"], rolling_window=250, rolling_step=50
    )
    section = factors.analyse(book, history, config, [])
    rolling = section["rolling_exposures"]
    assert rolling["status"] == "computed" and rolling["window"] == 250 and rolling["step"] == 50
    # Windows end every 50 periods, the last at the last period: 756, 706, ..., 256.
    assert [w["end"] + 1 for w in rolling["windows"]] == list(range(256, 757, 50))
    last = rolling["windows"][-1]
    assert last["end_date"] == book["history"]["dates"][-1]
    X = factors.factor_matrix(config, len(history))[-250:]
    y = history[-250:] @ portfolio.weights(book) - RISK_FREE_DAILY
    beta = np.linalg.lstsq(np.column_stack([np.ones(250), X]), y, rcond=None)[0]
    assert [last["exposures"]["SYN-MARKET"], last["exposures"]["SYN-SIZE"]] == pytest.approx(
        beta[1:].tolist(), rel=1e-9
    )


def test_custom_factors_are_used_and_checked():
    rng = np.random.default_rng(12)
    periods = 600
    custom = rng.normal(0, 0.01, periods)
    returns = 0.0002 + 0.7 * custom + rng.normal(0, 0.002, periods)
    book = book_of(
        name="Custom",
        positions=[{"id": "P", "asset_class": "equity", "quantity": 1, "price": 100}],
        history={"returns": {"P": returns.tolist()}},
    )
    config = factors.FactorConfig(
        include=[], custom=[{"name": "MY-CARRY", "returns": custom.tolist()}]
    )
    section = factors.analyse(book, portfolio.matrix(book), config, [])
    (exposure,) = section["estimated_exposures"]["exposures"]
    assert exposure["factor"] == "MY-CARRY" and exposure["coefficient"] == pytest.approx(
        0.7, abs=0.02
    )
    assert section["factors"][0]["source"] == "custom"
    assert "supplied by the report's owner" in section["label"]
    assert "Synthetic factor returns" not in section["label"]
    short = factors.FactorConfig(custom=[{"name": "SHORT", "returns": custom[:100].tolist()}])
    with pytest.raises(ValueError, match="has 100 returns"):
        factors.analyse(book, portfolio.matrix(book), short, [])
    with pytest.raises(ValidationError, match="reuse synthetic names"):
        factors.FactorConfig(custom=[{"name": "SYN-VALUE", "returns": custom.tolist()}])
    with pytest.raises(ValidationError, match="at least one factor"):
        factors.FactorConfig(include=[])


# ---------------------------------------------------------------- liquidity

TWO = {
    "name": "Two positions",
    "cash": 1_000_000,
    "positions": [
        {"id": "A", "asset_class": "equity", "quantity": 10_000, "price": 100},
        {"id": "B", "asset_class": "equity", "quantity": -5_000, "price": 100},
    ],
}
TWO_INPUTS = {
    "A": {"adv": 200_000, "spread": 0.002, "spread_std": 0.001, "volatility": 0.02},
    "B": {"adv": 100_000, "spread": 0.004, "spread_std": 0.002, "volatility": 0.02},
}


def test_bangia_lvar_on_a_small_portfolio_by_hand():
    book = book_of(**TWO)  # MV: A 1,000,000, B -500,000; NAV 1,500,000
    config = liquidity.LiquidityConfig(positions=TWO_INPUTS, spread_multiple=3.0)
    var_rows = {"parametric": [{"confidence": 0.99, "var_amount": 30_000.0}]}
    section = liquidity.analyse(book, None, config, var_rows, [0.99], 1, None, [])
    # COL_A = 1/2 x 1,000,000 x (0.002 + 3 x 0.001) = 2,500
    # COL_B = 1/2 x   500,000 x (0.004 + 3 x 0.002) = 2,500
    rows = {r["id"]: r for r in section["positions"]}
    assert rows["A"]["spread_cost"] == pytest.approx(2_500)
    assert rows["B"]["spread_cost"] == pytest.approx(2_500)
    assert section["totals"]["spread_cost"] == pytest.approx(5_000)
    (row,) = section["lvar"]["parametric"]
    # LVaR = VaR + sum COL = 30,000 + 5,000 = 35,000, a fraction 35,000 / 1,500,000 of NAV.
    assert row["lvar_amount"] == pytest.approx(35_000)
    assert row["lvar"] == pytest.approx(35_000 / 1_500_000)
    assert row["liquidity_share"] == pytest.approx(5_000 / 35_000)
    # Expected spread cost uses the mean spread only: 1/2 (1,000,000 x 0.002 + 500,000 x 0.004).
    assert section["totals"]["expected_spread_cost"] == pytest.approx(2_000)
    assert "Risk Management: The State of the Art" in section["methodology"]["citation"]
    assert "a = 3" in section["methodology"]["lvar"]


def test_days_to_liquidate_and_square_root_impact_match_their_formulas():
    # 50,000 units at 10 % of an ADV of 200,000: 50,000 / 20,000 = 2.5 days.
    assert liquidity.days_to_liquidate(50_000, 0.1, 200_000) == pytest.approx(2.5)
    assert liquidity.days_to_liquidate(-50_000, 0.1, 200_000) == pytest.approx(2.5)
    # Y sigma sqrt(q / ADV) = 0.5 x 0.02 x sqrt(0.25) = 0.005.
    assert liquidity.impact_fraction(50_000, 200_000, 0.02, 0.5) == pytest.approx(0.005)
    book = book_of(**TWO)
    config = liquidity.LiquidityConfig(positions=TWO_INPUTS, participation=0.1)
    section = liquidity.analyse(book, None, config, {}, [0.99], 1, None, [])
    rows = {r["id"]: r for r in section["positions"]}
    # A: 10,000 / (0.1 x 200,000) = 0.5 days; impact 0.02 x sqrt(0.05) x 1,000,000.
    assert rows["A"]["days_to_liquidate"] == pytest.approx(0.5)
    assert rows["A"]["impact_cost"] == pytest.approx(0.02 * math.sqrt(0.05) * 1_000_000)
    assert rows["B"]["days_to_liquidate"] == pytest.approx(0.5)
    assert rows["B"]["impact_cost"] == pytest.approx(0.02 * math.sqrt(0.05) * 500_000)
    # Expected cost = half the mean spread + impact.
    assert rows["A"]["expected_cost"] == pytest.approx(1_000 + 0.02 * math.sqrt(0.05) * 1_000_000)
    assert section["coverage"]["complete"] is True
    assert section["totals"]["max_days_to_liquidate"] == pytest.approx(0.5)


def test_liquidation_period_var_by_hand():
    # One position of 1,000,000 sold over D = 2.5 days holds 1, 0.6 and 0.2 of it on
    # days 1 to 3: the mean P&L is 1,000,000 x 0.0005 x 1.8 = 900 and the standard
    # deviation 1,000,000 x 0.02 x sqrt(1 + 0.36 + 0.04).
    found = liquidity.liquidation_var([1_000_000.0], [2.5], [0.0005], [[0.0004]], [0.99], 2e6)
    assert found["days"] == 3
    sigma = 1_000_000 * 0.02 * math.sqrt(1.4)
    assert found["mean_pnl"] == pytest.approx(900)
    assert found["sigma"] == pytest.approx(sigma)
    z = norm.ppf(0.99)
    (row,) = found["risk"]
    assert row["var_amount"] == pytest.approx(-900 + sigma * z)
    assert row["es_amount"] == pytest.approx(-900 + sigma * norm.pdf(z) / 0.01)
    assert row["var"] == pytest.approx(row["var_amount"] / 2e6)


def test_liquidation_within_a_day_gives_the_one_day_parametric_var():
    rng = np.random.default_rng(2)
    history = rng.normal(0.0003, 0.01, (300, 2))
    body = {
        **TWO,
        "history": {"returns": {"A": history[:, 0].tolist(), "B": history[:, 1].tolist()}},
    }
    held = book_of(**body)
    config = report.RiskConfig(
        methods=["parametric"], confidence=[0.99], liquidity={"positions": TWO_INPUTS}
    )
    results = report.assemble(held, None, config, {"synthetic": False, "label": "test"})
    section = results["liquidity"]
    parametric = results["var"]["methods"]["parametric"]["risk"][0]["var_amount"]
    liquidation = section["liquidation"]
    assert liquidation["status"] == "computed" and liquidation["days"] == 1
    assert liquidation["risk"][0]["var_amount"] == pytest.approx(parametric, rel=1e-9)
    cost = section["totals"]["adjusted_cost"]
    assert liquidation["adjusted_loss"][0]["loss_amount"] == pytest.approx(parametric + cost)
    # LVaR adds the spread cost to every computed method.
    assert section["lvar"]["parametric"][0]["lvar_amount"] == pytest.approx(
        parametric + section["totals"]["spread_cost"]
    )


def hand_built_book() -> list:
    with Book() as book:
        book.submit(1, Side.BUY, OrderType.LIMIT, 100, 9998)
        book.submit(1, Side.BUY, OrderType.LIMIT, 200, 9995)
        book.submit(1, Side.BUY, OrderType.LIMIT, 500, 9990)
        book.submit(2, Side.SELL, OrderType.LIMIT, 150, 10002)
        book.submit(2, Side.SELL, OrderType.LIMIT, 300, 10006)
        # A hidden bid inside the spread: no liquidating trader can see it.
        book.submit(3, Side.BUY, OrderType.HIDDEN, 1000, 9999)
        assert any(level.price == 9999 for level in book.depth())
        return book.depth(public=True)


def test_walking_a_hand_built_m9_book_gives_the_hand_computed_cost():
    snapshot = liquidity.book_levels(hand_built_book(), price_scale=100)
    assert [level["price"] for level in snapshot["bids"]] == [9998, 9995, 9990]
    # Mid = (9,998 + 10,002) / 2 = 10,000 cents. Selling 250: 100 at 99.98 (2 cents
    # below the mid each) and 150 at 99.95 (5 cents each): 200 + 750 = 950 cents.
    sell = liquidity.walk_book(snapshot, 250)
    assert sell["mid"] == pytest.approx(100.0)
    assert sell["cost"] == pytest.approx(9.50)
    assert sell["average_price"] == pytest.approx((100 * 99.98 + 150 * 99.95) / 250)
    assert sell["complete"] and sell["levels_used"] == 2
    # Buying back 200 (a short): 150 at 100.02 and 50 at 100.06: 300 + 300 = 600 cents.
    buy = liquidity.walk_book(snapshot, -200)
    assert buy["side"] == "buy" and buy["cost"] == pytest.approx(6.00)
    # The visible bids hold 800: selling 1,000 leaves 200 unfilled; nothing is extrapolated.
    short = liquidity.walk_book(snapshot, 1_000)
    assert short["filled"] == 800 and short["unfilled"] == 200 and not short["complete"]
    assert short["cost"] == pytest.approx((100 * 2 + 200 * 5 + 500 * 10) / 100)


def test_a_book_snapshot_replaces_the_parametric_cost_and_falls_back_when_shallow():
    snapshot = liquidity.book_levels(hand_built_book(), price_scale=100)
    body = {
        "name": "Book",
        "base_currency": "USD",
        "cash": 100_000,
        "positions": [
            {"id": "DEEP", "asset_class": "equity", "quantity": 250, "price": 100},
            {
                "id": "THIN",
                "asset_class": "equity",
                "currency": "EUR",
                "fx_rate": 1.1,
                "quantity": 1_000,
                "price": 100,
            },
        ],
    }
    inputs = {
        "DEEP": {"adv": 5_000, "spread": 0.0004, "volatility": 0.01, "book": snapshot},
        "THIN": {"adv": 5_000, "spread": 0.0004, "volatility": 0.01, "book": snapshot},
    }
    warnings = []
    section = liquidity.analyse(
        book_of(**body),
        None,
        liquidity.LiquidityConfig(positions=inputs),
        {},
        [0.99],
        1,
        None,
        warnings,
    )
    rows = {r["id"]: r for r in section["positions"]}
    assert rows["DEEP"]["cost_model"] == "book"
    assert rows["DEEP"]["expected_cost"] == pytest.approx(9.50)
    assert rows["THIN"]["cost_model"] == "parametric"
    assert rows["THIN"]["book"]["unfilled"] == 200
    assert any("THIN" in w and "parametric model is used" in w for w in warnings)
    off = liquidity.analyse(
        book_of(**body),
        None,
        liquidity.LiquidityConfig(positions=inputs, use_book=False),
        {},
        [0.99],
        1,
        None,
        [],
    )
    assert all(r["cost_model"] == "parametric" for r in off["positions"])


def test_positions_without_inputs_are_not_assessed_rather_than_free():
    warnings = []
    section = liquidity.analyse(
        book_of(**TWO),
        None,
        liquidity.LiquidityConfig(positions={"A": TWO_INPUTS["A"]}),
        {},
        [0.99],
        1,
        None,
        warnings,
    )
    assert section["coverage"]["complete"] is False
    assert [m["id"] for m in section["coverage"]["not_assessed"]] == ["B"]
    assert section["coverage"]["assessed_share_of_gross"] == pytest.approx(1_000_000 / 1_500_000)
    assert any("unknown, not zero" in w for w in warnings)
    with pytest.raises(ValueError, match="not in the portfolio"):
        liquidity.analyse(
            book_of(**TWO),
            None,
            liquidity.LiquidityConfig(positions={"NOPE": TWO_INPUTS["A"]}),
            {},
            [0.99],
            1,
            None,
            [],
        )


def test_liquidity_deterioration_through_the_scenario_constraints():
    body = {
        **TWO,
        "positions": [
            *TWO["positions"],
            {"id": "C", "asset_class": "credit", "quantity": 30_000, "price": 10},
        ],
    }
    inputs = {
        **TWO_INPUTS,
        "C": {"adv": 10_000, "spread": 0.01, "spread_std": 0.004, "volatility": 0.005},
    }
    config = liquidity.LiquidityConfig(positions=inputs)
    base = liquidity.analyse(book_of(**body), None, config, {}, [0.99], 1, None, [])
    severe = next(t for t in scenarios.templates() if t["id"] == "severe_liquidity_shock")
    described = scenarios.describe(scenarios.ScenarioCreate.model_validate(severe["scenario"]))
    stressed = liquidity.analyse(book_of(**body), None, config, {}, [0.99], 1, described, [])[
        "stressed"
    ]
    assert stressed["parameters"]["adv_multiplier"] == pytest.approx(0.4)  # 1 + (-0.6)
    assert stressed["parameters"]["participation"] == pytest.approx(0.1)
    rows = {r["id"]: r for r in stressed["positions"]}
    # C: 30,000 / (0.1 x 0.4 x 10,000) = 75 days, beyond the 5-day horizon. In 5 days it
    # sells 5 x 0.1 x 4,000 = 2,000; 28,000 remain; it would need 30,000 / (5 x 4,000) =
    # 150 % of the volume.
    assert rows["C"]["days_to_liquidate"] == pytest.approx(75)
    (beyond,) = stressed["beyond_horizon"]
    assert beyond["id"] == "C" and beyond["remaining_quantity"] == pytest.approx(28_000)
    assert beyond["remaining_value"] == pytest.approx(300_000 * 28_000 / 30_000)
    assert beyond["required_participation"] == pytest.approx(1.5) and beyond["feasible"] is False
    # The volatility shock (x 2) doubles the impact volatility; impact scales with
    # sqrt(1 / 0.4) for the lower volume.
    assert rows["A"]["impact_fraction"] == pytest.approx(2 * 0.02 * math.sqrt(10_000 / 80_000))

    custom = scenarios.describe(
        scenarios.ScenarioCreate.model_validate(
            {
                "name": "Spreads and volume",
                "shocks": {"equity_market": -0.1},
                "constraints": {
                    "spread_multiplier": 2.0,
                    "adv_multiplier": 0.5,
                    "max_participation_rate": 0.2,
                },
            }
        )
    )
    again = liquidity.analyse(book_of(**body), None, config, {}, [0.99], 1, custom, [])
    # Spreads x 2 double every spread cost; 0.2 x 0.5 = 0.1 x 1 leaves the days unchanged.
    assert again["stressed"]["totals"]["spread_cost"] == pytest.approx(
        2 * base["totals"]["spread_cost"]
    )
    for row, before in zip(again["stressed"]["positions"], base["positions"]):
        assert row["days_to_liquidate"] == pytest.approx(before["days_to_liquidate"])
    with pytest.raises(ValidationError, match="not both"):
        scenarios.ScenarioCreate.model_validate(
            {
                "name": "Both",
                "shocks": {"market_liquidity": -0.5},
                "constraints": {"adv_multiplier": 0.5},
            }
        )


# ---------------------------------------------------------------- counterparty


def trade(trade_id, value, **fields):
    return {"id": trade_id, "value": value, "maturity_years": 2, **fields}


THREE = [trade("T1", 100.0), trade("T2", -40.0), trade("T3", 30.0)]


def netting_set(**fields):
    return counterparty.NettingSet.model_validate(
        {"id": "NS", "counterparty": "C", "trades": THREE, **fields}
    )


def test_netting_and_collateral_reduce_exposure_by_hand():
    # Values +100, -40 and +30.
    netted = counterparty.current_exposure(netting_set())
    assert netted["value"] == 90 and netted["gross_positive_value"] == 130
    assert netted["exposure"] == 90 and netted["netting_benefit"] == 40
    # Without netting each positive value counts: 100 + 30.
    assert counterparty.current_exposure(netting_set(netting=False))["exposure"] == 130
    # Threshold 20, minimum transfer 5: the call is 90 - 20 = 70 >= 5, so 70 is held
    # and the exposure is 90 - 70 = 20.
    csa = {"threshold": 20, "minimum_transfer_amount": 5}
    held = counterparty.current_exposure(netting_set(collateral=csa))
    assert held["collateral"] == 70 and held["exposure"] == 20
    assert held["collateral_benefit"] == 70
    # Threshold 88: the call of 2 is below the minimum transfer amount, so nothing moves.
    below = counterparty.current_exposure(
        netting_set(collateral={"threshold": 88, "minimum_transfer_amount": 5})
    )
    assert below["collateral"] == 0 and below["exposure"] == 90
    # An independent amount of 10 adds to the variation margin: 90 - (10 + 70) = 10.
    with_ia = counterparty.current_exposure(
        netting_set(collateral={**csa, "independent_amount": 10})
    )
    assert with_ia["exposure"] == 10
    # Collateral actually held overrides the CSA rule.
    assert (
        counterparty.current_exposure(netting_set(collateral={**csa, "held": 100}))["exposure"] == 0
    )
    with pytest.raises(ValidationError, match="needs a netting agreement"):
        netting_set(netting=False, collateral=csa)


def test_collateral_with_a_margin_lag_in_the_simulation_by_hand():
    # With no volatility every path is the same: V = 90, collateral 70 (threshold 20),
    # so the exposure is 20 at every date up to the maturity and 0 after it.
    config = counterparty.CounterpartyConfig.model_validate(
        {
            "counterparties": [{"id": "C", "name": "Hand", "credit_spread_bps": 100}],
            "netting_sets": [
                {
                    "id": "NS",
                    "counterparty": "C",
                    "trades": THREE,
                    "collateral": {"threshold": 20, "minimum_transfer_amount": 5},
                }
            ],
            "simulations": 100,
            "steps_per_year": 4,
        }
    )
    section = counterparty.analyse(config, seed=1)
    (row,) = section["netting_sets"]
    assert [p["ee"] for p in row["profile"]] == pytest.approx([20.0] * 8)
    assert row["epe"] == pytest.approx(20) and row["peak_pfe"] == pytest.approx(20)
    assert row["current"]["exposure"] == pytest.approx(20)


@pytest.mark.parametrize("value", [0.0, 200_000.0])
def test_expected_exposure_matches_its_closed_form(value):
    # E(t) = max(V + sigma W(t), 0): EE = sigma sqrt(t) phi(d) + V Phi(d), d = V / (sigma sqrt(t)).
    sigma = 1_000_000.0
    config = counterparty.CounterpartyConfig.model_validate(
        {
            "counterparties": [{"id": "C", "name": "Closed form", "credit_spread_bps": 100}],
            "netting_sets": [
                {
                    "id": "NS",
                    "counterparty": "C",
                    "trades": [
                        {"id": "F", "value": value, "volatility": sigma, "maturity_years": 1}
                    ],
                }
            ],
            "simulations": 20_000,
            "steps_per_year": 4,
        }
    )
    (row,) = counterparty.analyse(config, seed=11)["netting_sets"]
    for point in row["profile"]:
        scale = sigma * math.sqrt(point["time"])
        d = value / scale
        assert point["ee"] == pytest.approx(scale * norm.pdf(d) + value * norm.cdf(d), rel=0.05)
        assert point["pfe"] == pytest.approx(max(value + scale * norm.ppf(0.95), 0), rel=0.05)


def test_exposure_profiles_are_reproducible_per_seed():
    config = counterparty.CounterpartyConfig(fixture=True, simulations=500)
    first = counterparty.analyse(config, seed=5)
    assert counterparty.analyse(config, seed=5) == first
    other = counterparty.analyse(config, seed=6)
    assert other["totals"]["epe"] != first["totals"]["epe"]
    # The current exposure does not depend on the seed.
    assert other["totals"]["current_exposure"] == first["totals"]["current_exposure"]
    assert first["label"] == fixtures.COUNTERPARTY_LABEL
    assert "Simplified educational model" in first["model"]
    assert first["fva"]["status"] == "not requested"


def test_cva_matches_the_hand_summed_formula_over_three_periods():
    ee = [100.0, 80.0, 50.0]
    spread, recovery, rate = 0.02, 0.4, 0.03
    found = counterparty.cva([1.0, 2.0, 3.0], ee, spread, recovery, rate)
    hazard = 0.02 / 0.6
    pd1, pd2, pd3 = (1 - math.exp(-hazard * t) for t in (1, 2, 3))
    by_hand = 0.6 * (
        100 * (pd1 - 0) * math.exp(-0.03)
        + 80 * (pd2 - pd1) * math.exp(-0.06)
        + 50 * (pd3 - pd2) * math.exp(-0.09)
    )
    assert found["hazard_rate"] == pytest.approx(hazard)
    assert found["cva"] == pytest.approx(by_hand, rel=1e-12)
    assert [r["dpd"] for r in found["rows"]] == pytest.approx([pd1, pd2 - pd1, pd3 - pd2])


def test_wrong_way_scenario_and_concentration():
    config = counterparty.CounterpartyConfig(
        fixture=True, simulations=500, wrong_way={"tail": 0.1, "spread_multiplier": 2.0}
    )
    section = counterparty.analyse(config, seed=3)
    for row in section["counterparties"]:
        assert row["wrong_way"]["kind"] == "scenario"
        assert row["wrong_way"]["cva"] >= row["cva"]["cva"]
    assert "a scenario, not a model" in section["wrong_way_note"]
    assert section["totals"]["cva_wrong_way"] > section["totals"]["cva"]
    by_epe = section["concentration"]["by_epe"]
    assert sum(by_epe["shares"].values()) == pytest.approx(1.0)
    assert by_epe["hhi"] == pytest.approx(sum(s**2 for s in by_epe["shares"].values()))
    assert section["totals"]["epe"] == pytest.approx(
        sum(r["epe"] for r in section["counterparties"])
    )


def test_counterparty_inputs_are_bounded():
    base = {
        "counterparties": [{"id": "C", "name": "x", "credit_spread_bps": 100}],
        "netting_sets": [
            {
                "id": "NS",
                "counterparty": "C",
                "trades": THREE,
                "collateral": {"margin_period_of_risk_days": 10},
            }
        ],
    }
    # Weekly steps are shorter than a 10-day margin period of risk.
    with pytest.raises(ValidationError, match="must not exceed the time step"):
        counterparty.CounterpartyConfig.model_validate({**base, "steps_per_year": 52})
    with pytest.raises(ValidationError, match="the limit is"):
        counterparty.CounterpartyConfig.model_validate(
            {
                **base,
                "simulations": 20_000,
                "netting_sets": [
                    {
                        "id": "NS",
                        "counterparty": "C",
                        "trades": [trade(f"T{i}", 1.0, maturity_years=30) for i in range(50)],
                    }
                ],
            }
        )
    with pytest.raises(ValidationError, match="unknown counterparty"):
        counterparty.CounterpartyConfig.model_validate(
            {**base, "netting_sets": [{**base["netting_sets"][0], "counterparty": "Z"}]}
        )


# ---------------------------------------------------------------- reports and API


def test_an_m11_configuration_keeps_its_digest():
    assert provenance.digest(report.dump(report.RiskConfig())) == M11_DEFAULT_CONFIG_SHA256
    assert set(report.dump(report.RiskConfig())) & set(report.SECTIONS) == set()


M12_CONFIG = {
    "confidence": [0.95, 0.99],
    "monte_carlo": {"simulations": 500, "ci_resamples": 0},
    "factors": {"rolling_window": 252, "rolling_step": 63},
    "liquidity": {"fixture": True},
    "counterparty": {"fixture": True, "simulations": 400},
    "seed": 9,
}


def test_an_m12_report_end_to_end(client):
    held = ok(client.post(f"{RISK}/portfolios/fixture"), 201)
    templates = ok(client.get(f"{RISK}/scenario-templates"))["templates"]
    severe = next(t for t in templates if t["id"] == "severe_liquidity_shock")
    scenario = ok(client.post(f"{RISK}/scenarios", json=severe["scenario"]), 201)
    request = {"portfolio_id": held["id"], "scenario_id": scenario["id"], "config": M12_CONFIG}
    first = ok(client.post(f"{RISK}/reports", json=request), 201)
    results = first["results"]
    canonical = json.dumps(first["config"], sort_keys=True, separators=(",", ":")).encode()
    assert first["config_sha256"] == hashlib.sha256(canonical).hexdigest()
    assert set(report.SECTIONS) <= set(first["config"])
    assert first["provenance"]["engine"] == report.ENGINE

    factor = results["factors"]
    assert factor["status"] == "computed" and factor["nature"] == "simulated_hypothetical"
    assert "not Fama-French" in factor["label"]
    for key in ("methodology", "assumptions", "limitations"):
        assert factor[key]

    liquid = results["liquidity"]
    assert liquid["status"] == "computed" and liquid["inputs"]["source"] == "synthetic_fixture"
    assert liquid["label"] == fixtures.LIQUIDITY_LABEL
    assert set(liquid["lvar"]) == {
        "historical",
        "parametric",
        "cornish_fisher",
        "student_t",
        "monte_carlo",
    }
    stressed = liquid["stressed"]
    # Beyond the 5-day horizon at 10 % of 40 % of the volume: the corporate bond,
    # 2,000 / (0.1 x 0.4 x 2,000) = 25 days, and the euro equity, 2,500 / (0.1 x 0.4 x
    # 8,000) = 7.8125 days.
    beyond = {b["id"]: b for b in stressed["beyond_horizon"]}
    assert set(beyond) == {"SYN-CORP-5Y", "SYN-EQ-EURO"}
    assert beyond["SYN-CORP-5Y"]["days_to_liquidate"] == pytest.approx(25)
    assert beyond["SYN-EQ-EURO"]["days_to_liquidate"] == pytest.approx(7.8125)
    assert liquid["liquidation"]["status"] == "computed"
    # The scenario's liquidity items moved from not modelled to applied.
    stress = results["scenario"]
    assert stress["not_modelled"] == []
    assert {e["item"] for e in stress["liquidity"]} == {
        "market_liquidity",
        "constraints.max_participation_rate",
        "constraints.liquidation_horizon_days",
    }
    assert all(e["reason"] == scenarios.LIQUIDITY_APPLIED for e in stress["liquidity"])

    exposure = results["counterparty"]
    assert exposure["status"] == "computed" and "Simplified educational model" in exposure["model"]
    assert exposure["fva"]["status"] == "not requested"
    assert exposure["label"] == fixtures.COUNTERPARTY_LABEL

    methodology = first["methodology"]
    assert "Risk Management: The State of the Art" in methodology["liquidity"]["citation"]
    assert methodology["counterparty"]["fva"]
    assert any("M12" in line for line in methodology["limitations"])

    second = ok(client.post(f"{RISK}/reports", json=request), 201)
    assert second["results"] == first["results"]
    compared = ok(
        client.get(f"{RISK}/reports/compare", params={"ids": [first["id"], second["id"]]})
    )
    keys = {r["key"] for r in compared["rows"]}
    assert {
        "factors.systematic_share",
        "liquidity.expected_cost",
        "liquidity.lvar_amount.parametric.0.99",
        "liquidity.adjusted_loss.0.99",
        "counterparty.cva",
        "counterparty.epe",
    } <= keys

    # Without the sections, the report says they were not requested, and its stored
    # configuration has no M12 keys.
    plain = ok(client.post(f"{RISK}/reports", json={"portfolio_id": held["id"]}), 201)
    assert plain["config_sha256"] == M11_DEFAULT_CONFIG_SHA256
    for name in report.SECTIONS:
        assert plain["results"][name] == {"status": "not requested"}
        assert name not in plain["config"]


def test_bad_m12_requests_are_refused(client):
    held = ok(client.post(f"{RISK}/portfolios/fixture"), 201)

    def post(config):
        return client.post(f"{RISK}/reports", json={"portfolio_id": held["id"], "config": config})

    short = {"custom": [{"name": "MINE", "returns": [0.0] * 30}]}
    assert post({"factors": short}).status_code == 422
    assert post({"factors": {"include": ["SMB"]}}).status_code == 422
    assert (
        post({"liquidity": {"positions": {"NOPE": {"adv": 1, "spread": 0.01}}}}).status_code == 422
    )
    assert post({"liquidity": {"fixture": True, "positions": {}, "extra": 1}}).status_code == 422
    assert post({"counterparty": {}}).status_code == 422
    assert post({"counterparty": {"fixture": True, "steps_per_year": 52}}).status_code == 422


def test_another_owner_gets_404_for_an_m12_report(client):
    held = ok(client.post(f"{RISK}/portfolios/fixture"), 201)
    made = ok(
        client.post(
            f"{RISK}/reports",
            json={
                "portfolio_id": held["id"],
                "config": {"liquidity": {"fixture": True}, "methods": ["parametric"]},
            },
        ),
        201,
    )
    with TestClient(app) as other:
        assert other.get(f"{RISK}/reports/{made['id']}").status_code == 404
        response = other.post(
            f"{RISK}/reports", json={"portfolio_id": held["id"], "config": M12_CONFIG}
        )
        assert response.status_code == 404
        assert other.get(f"{RISK}/reports").json()["reports"] == []


def strict(response) -> dict:
    """The body parsed as strict JSON: NaN or Infinity anywhere fails the test."""

    def refuse(constant):
        raise AssertionError(f"Non-finite number in the response: {constant}")

    return json.loads(response.text, parse_constant=refuse)


def test_no_volume_cannot_be_liquidated_and_never_yields_a_non_finite_number(client):
    assert liquidity.days_to_liquidate(1_000, 0.1, 0) is None
    assert liquidity.impact_fraction(1_000, 0, 0.02, 1.0) is None
    held = ok(client.post(f"{RISK}/portfolios/fixture"), 201)
    dry = {
        "name": "No volume",
        "shocks": {"market_liquidity": -1},
        "constraints": {"liquidation_horizon_days": 5},
    }
    scenario = ok(client.post(f"{RISK}/scenarios", json=dry), 201)
    request = {
        "portfolio_id": held["id"],
        "scenario_id": scenario["id"],
        "config": {"methods": ["parametric"], "liquidity": {"fixture": True}},
    }
    response = client.post(f"{RISK}/reports", json=request)
    assert response.status_code == 201, response.text
    liquid = strict(response)["results"]["liquidity"]
    assert all(row["liquidatable"] is True for row in liquid["positions"])
    stressed = liquid["stressed"]
    assert stressed["parameters"]["adv_multiplier"] == 0
    for row in stressed["positions"]:
        assert row["liquidatable"] is False
        assert row["days_to_liquidate"] is None and row["impact_cost"] is None
        assert row["expected_cost"] is None and "cannot be liquidated" in " ".join(
            row["not_assessed"]
        )
    assert stressed["coverage"]["complete"] is False
    assert stressed["liquidation"]["status"] == "unavailable"
    assert len(stressed["beyond_horizon"]) == len(fixtures.POSITIONS)
    assert all(b["feasible"] is False for b in stressed["beyond_horizon"])
    stored = strict(client.get(f"{RISK}/reports/{strict(response)['id']}"))
    assert stored["results"] == strict(response)["results"]
    # A zero or negative volume multiplier is refused outright.
    for multiplier in (0, -0.5):
        body = {
            **dry,
            "shocks": {"equity_market": -0.1},
            "constraints": {"adv_multiplier": multiplier},
        }
        assert client.post(f"{RISK}/scenarios", json=body).status_code == 422


def test_a_non_finite_result_is_stored_and_returned_as_null(client, monkeypatch):
    from quanta.services import risk as service

    real = service.report.assemble

    def poisoned(*args):
        results = real(*args)
        results["warnings"].append(float("inf"))
        results["portfolio"]["nav_check"] = float("nan")
        return results

    monkeypatch.setattr(service.report, "assemble", poisoned)
    held = ok(client.post(f"{RISK}/portfolios/fixture"), 201)
    response = client.post(f"{RISK}/reports", json={"portfolio_id": held["id"]})
    assert response.status_code == 201, response.text
    body = strict(response)
    assert body["results"]["warnings"][-1] is None
    assert body["results"]["portfolio"]["nav_check"] is None
    assert strict(client.get(f"{RISK}/reports/{body['id']}"))["results"] == body["results"]


def test_the_factor_decomposition_through_the_http_route(client):
    plain = ok(client.post("/api/v1/analytics/factors", json={"model": "ff5", "observations": 400}))
    assert "decomposition" not in plain
    body = {"model": "ff5", "observations": 400, "decomposition": True}
    found = ok(client.post("/api/v1/analytics/factors", json=body))
    assert {k: v for k, v in found.items() if k != "decomposition"} == plain
    risk = found["decomposition"]
    parts = [c["variance_contribution"] for c in risk["contributions"]]
    assert math.fsum(parts) + risk["residual_variance"] == pytest.approx(risk["total_variance"])
    vols = [c["volatility_contribution"] for c in risk["contributions"]]
    assert math.fsum(vols) + risk["residual"]["volatility_contribution"] == pytest.approx(
        risk["volatility"]
    )
    assert risk["systematic_share"] == pytest.approx(plain["r_squared"])
    assert [c["factor"] for c in risk["contributions"]] == ["Market", "SMB", "HML", "RMW", "CMA"]
