"""Risk lab (M11): portfolio risk, VaR and ES, Monte Carlo and hypothetical stress.

- Reference values come from independent calculations: SciPy distributions and
  numerical integration for the parametric methods, hand arithmetic (written out in the
  tests) for the historical rule, the exposures and the scenario sensitivities.
- Every Monte Carlo model is reproducible for a fixed seed and configuration.
- Weights and exposures reconcile; component VaR sums to the total; ES >= VaR.
- Historical scenarios are refused; liquidity is recorded as not modelled (M12).
- Every response says what its data is and that results are simulated or
  hypothetical; another owner gets 404.
"""

import hashlib
import json
import math
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from quanta.db import migrations
from quanta.db.models import Portfolio, ResearchExperiment, ResearchRun
from quanta.db.session import engine, initialize
from quanta.domain.analytics import summarize
from quanta.domain.research.metrics import RISK_FREE_DAILY
from quanta.domain.risk import fixtures, montecarlo, performance, portfolio, report, scenarios, tail
from quanta.main import app
from scipy import integrate, stats
from sqlalchemy import create_engine, inspect
from sqlmodel import Session, SQLModel

RISK = "/api/v1/risk"
DATA = "/api/v1/data"
RISK_TABLES = ("portfolio", "scenario", "riskreport")
TEN = [0.02, -0.01, 0.005, -0.03, 0.015, -0.005, 0.01, -0.02, 0.0, -0.04]


def ok(response, status=200) -> dict:
    assert response.status_code == status, response.text
    return response.json()


def book_of(**fields) -> dict:
    return portfolio.normalize(portfolio.PortfolioCreate.model_validate(fields))


def sample_history(seed=3, periods=500, assets=4) -> np.ndarray:
    rng = np.random.default_rng(seed)
    mixing = rng.normal(size=(assets, assets)) * 0.004
    return 0.0004 + rng.standard_t(5, size=(periods, assets)) @ mixing


# ---------------------------------------------------------------- historical VaR and ES


def test_historical_var_and_es_on_ten_points_by_hand():
    # Losses L = -r, sorted from largest: 0.04, 0.03, 0.02, 0.01, 0.005, 0, -0.005,
    # -0.01, -0.015, -0.02. Rule: k = ceil(n (1 - alpha)), VaR = L(k), ES = mean L(1..k).
    #   alpha 0.90: k = ceil(10 x 0.10) = 1 -> VaR 0.04, ES 0.04
    #   alpha 0.80: k = ceil(10 x 0.20) = 2 -> VaR 0.03, ES (0.04 + 0.03) / 2 = 0.035
    #   alpha 0.75: k = ceil(10 x 0.25) = ceil(2.5) = 3 -> VaR 0.02,
    #               ES (0.04 + 0.03 + 0.02) / 3 = 0.03
    #   alpha 0.50: k = 5 -> VaR 0.005, ES (0.04 + 0.03 + 0.02 + 0.01 + 0.005) / 5 = 0.021
    #   alpha 0.95: k = ceil(0.5) = 1 -> VaR = ES = 0.04 (the worst loss)
    expected = {
        0.90: (0.04, 0.04, 1),
        0.80: (0.03, 0.035, 2),
        0.75: (0.02, 0.03, 3),
        0.50: (0.005, 0.021, 5),
        0.95: (0.04, 0.04, 1),
    }
    for alpha, (var, es, k) in expected.items():
        found = tail.historical(TEN, alpha)
        assert found["tail_count"] == k, alpha
        assert found["var"] == pytest.approx(var, abs=1e-15), alpha
        assert found["es"] == pytest.approx(es, abs=1e-15), alpha
    many = tail.historical_many(TEN, list(expected))
    assert {a: (v["var"], v["es"]) for a, v in many.items()} == {
        a: (tail.historical(TEN, a)["var"], tail.historical(TEN, a)["es"]) for a in expected
    }


def test_the_tail_count_is_not_fooled_by_floating_point():
    # 20 x (1 - 0.95) = 1.0000000000000009 in floating point: still one loss, not two.
    assert 20 * (1 - 0.95) > 1
    assert tail.tail_count(20, 0.95) == 1
    assert tail.tail_count(100, 0.99) == 1
    assert tail.tail_count(250, 0.99) == 3  # Basel: the third-largest of 250 losses
    assert tail.tail_count(10, 0.9999) == 1
    assert tail.tail_count(3, 0.1) == 3


def test_historical_horizon_uses_overlapping_compounded_windows():
    r = [0.01, -0.02, 0.03, 0.0]
    # Two-period windows: 1.01 x 0.98 - 1, 0.98 x 1.03 - 1, 1.03 x 1.00 - 1.
    assert tail.horizon_returns(r, 2).tolist() == pytest.approx([-0.0102, 0.0094, 0.03])
    assert tail.horizon_returns(r, 1).tolist() == r
    # A leveraged portfolio can lose more than its NAV in a period. Ruin is absorbing:
    # two such periods must not compound into a smaller loss, (-0.5)(-0.5) - 1 = -0.75.
    assert tail.horizon_returns([-1.5, -1.5, 0.2], 2).tolist() == [-1.0, -1.0]
    assert tail.horizon_returns([-1.5, 0.2], 1).tolist() == [-1.0, 0.2]


# ---------------------------------------------------------------- parametric methods


@pytest.mark.parametrize("alpha", [0.9, 0.95, 0.99, 0.999])
@pytest.mark.parametrize("horizon", [1, 10])
def test_normal_var_and_es_match_scipy(alpha, horizon):
    mu, sigma = 0.0005, 0.012
    found = tail.normal(mu, sigma, alpha, horizon)
    # Over h periods the loss is N(-h mu, h sigma^2): the sqrt(h) rule.
    loss = stats.norm(loc=-horizon * mu, scale=math.sqrt(horizon) * sigma)
    var = loss.ppf(alpha)
    assert found["var"] == pytest.approx(var, rel=1e-12)
    # ES = sigma phi(z) / (1 - alpha) - mu, and independently E[L | L >= VaR].
    z = stats.norm.ppf(alpha)
    closed = math.sqrt(horizon) * sigma * stats.norm.pdf(z) / (1 - alpha) - horizon * mu
    assert found["es"] == pytest.approx(closed, rel=1e-12)
    conditional = loss.expect(lambda x: x, lb=var, conditional=True)
    assert found["es"] == pytest.approx(conditional, rel=1e-7)
    assert found["es"] >= found["var"]


@pytest.mark.parametrize("nu", [3.0, 5.0, 12.0])
@pytest.mark.parametrize("alpha", [0.95, 0.99])
def test_student_t_var_and_es_match_scipy(nu, alpha):
    mu, sigma = 0.0003, 0.011
    found = tail.student_t(mu, sigma, nu, alpha)
    scale = sigma * math.sqrt((nu - 2) / nu)
    loss = stats.t(df=nu, loc=-mu, scale=scale)
    assert loss.std() == pytest.approx(sigma, rel=1e-12)  # rescaled to the sample sigma
    var = loss.ppf(alpha)
    assert found["var"] == pytest.approx(var, rel=1e-10)
    tail_mean, _ = integrate.quad(lambda x: x * loss.pdf(x), var, np.inf)
    assert found["es"] == pytest.approx(tail_mean / (1 - alpha), rel=1e-7)
    assert found["es"] >= found["var"]
    with pytest.raises(ValueError, match="more than 2"):
        tail.student_t(mu, sigma, 2.0, alpha)


def test_cornish_fisher_reduces_to_normal_and_its_es_integrates_its_quantile():
    mu, sigma, alpha = 0.0004, 0.01, 0.99
    plain = tail.cornish_fisher(mu, sigma, 0.0, 0.0, alpha)
    normal = tail.normal(mu, sigma, alpha)
    assert plain["var"] == pytest.approx(normal["var"], rel=1e-14)
    assert plain["es"] == pytest.approx(normal["es"], rel=1e-14)
    # The argument is the skewness of returns; the expansion of the loss quantile uses
    # the loss skewness S = -(return skewness).
    return_skew, kurt = -0.3, 1.5
    found = tail.cornish_fisher(mu, sigma, return_skew, kurt, alpha)
    assert found["valid"]
    assert found["return_skew"] == return_skew and found["loss_skew"] == 0.3
    skew = -return_skew

    def quantile(u):
        z = stats.norm.ppf(u)
        z_cf = (
            z
            + (z**2 - 1) * skew / 6
            + (z**3 - 3 * z) * kurt / 24
            - (2 * z**3 - 5 * z) * skew**2 / 36
        )
        return -mu + sigma * z_cf

    assert found["var"] == pytest.approx(quantile(alpha), rel=1e-12)
    integral, _ = integrate.quad(quantile, alpha, 1, limit=200)
    assert found["es"] == pytest.approx(integral / (1 - alpha), rel=1e-6)
    assert found["es"] >= found["var"]
    # Horizon: skewness / sqrt(h), excess kurtosis / h under i.i.d. returns.
    ten = tail.cornish_fisher(mu, sigma, return_skew, kurt, alpha, 10)
    assert ten["loss_skew"] == pytest.approx(skew / math.sqrt(10))
    assert ten["excess_kurtosis"] == pytest.approx(kurt / 10)
    # Strong skew with little kurtosis bends the expansion back (its slope
    # 1 + S z / 3 + K (z^2 - 1) / 8 - S^2 (6 z^2 - 5) / 36 is -1.13 at z = 1.645 for a
    # loss skewness S = -2, K = 1, i.e. a return skewness of +2): reported, not hidden.
    assert not tail.cornish_fisher(mu, sigma, 2.0, 1.0, 0.95)["valid"]


@pytest.mark.parametrize("alpha", [0.95, 0.99])
def test_negative_return_skewness_raises_cornish_fisher_var_and_es(alpha):
    # A fat left tail of returns is a fat right tail of losses: VaR and ES go up.
    mu, sigma = 0.0004, 0.01
    normal = tail.normal(mu, sigma, alpha)
    skewed = tail.cornish_fisher(mu, sigma, -0.4, 0.0, alpha)
    assert skewed["valid"]
    assert skewed["var"] > normal["var"] and skewed["es"] > normal["es"]
    mirrored = tail.cornish_fisher(mu, sigma, 0.4, 0.0, alpha)
    assert mirrored["var"] < normal["var"] and mirrored["es"] < normal["es"]
    # Independent check of the sign on a known skewed law: returns
    # r = -sigma (X - k) / sqrt(2k), X ~ chi-square(k), have skewness -sqrt(8 / k) and
    # excess kurtosis 12 / k; their exact loss quantile is sigma (chi2_k^-1(alpha) - k) /
    # sqrt(2k). The expansion must move from the normal answer towards it.
    k = 50
    exact = sigma * (stats.chi2.ppf(alpha, k) - k) / math.sqrt(2 * k)
    found = tail.cornish_fisher(0.0, sigma, -math.sqrt(8 / k), 12 / k, alpha)
    plain = tail.normal(0.0, sigma, alpha)
    assert plain["var"] < exact
    assert abs(found["var"] - exact) < 0.1 * abs(plain["var"] - exact)


def test_component_var_and_es_sum_to_the_portfolio_figures():
    history = sample_history()
    w = np.array([0.5, 0.4, -0.2, 0.3])
    mu, cov = history.mean(axis=0), np.cov(history, rowvar=False, ddof=1)
    returns = history @ w
    for alpha, horizon in ((0.95, 1), (0.99, 10)):
        total = tail.normal(float(returns.mean()), float(returns.std(ddof=1)), alpha, horizon)
        split = tail.components(w, mu, cov, alpha, horizon)
        assert split["sigma"] == pytest.approx(returns.std(ddof=1), rel=1e-12)
        assert split["component_var"].sum() == pytest.approx(total["var"], rel=1e-12)
        assert split["component_es"].sum() == pytest.approx(total["es"], rel=1e-12)
        # Marginal VaR is the gradient of VaR(w) = -h w.mu + sqrt(h) z sqrt(w' Sigma w).
        z = stats.norm.ppf(alpha)

        def var_of(weights):
            return -horizon * weights @ mu + math.sqrt(horizon) * z * math.sqrt(
                weights @ cov @ weights
            )

        for i in range(len(w)):
            bump = np.zeros_like(w)
            bump[i] = 1e-6
            numeric = (var_of(w + bump) - var_of(w - bump)) / 2e-6
            assert split["marginal_var"][i] == pytest.approx(numeric, rel=1e-5)


# ---------------------------------------------------------------- performance


def test_performance_reuses_analytics_summarize():
    returns = sample_history()[:, 0]
    found = performance.summary(returns)
    curve = np.cumprod(1 + returns).tolist()
    reference = summarize(curve, curve, [], 1.0)
    for key in ("total_return", "cagr", "sharpe", "sortino", "calmar"):
        assert found[key] == pytest.approx(reference[key], rel=1e-12), key
    assert found["max_drawdown"] == pytest.approx(-reference["max_drawdown"], rel=1e-12)
    # Sortino reconciles with the reported downside deviation (both annualized).
    excess = (returns.mean() - RISK_FREE_DAILY) * 252
    assert found["sortino"] == pytest.approx(excess / found["downside_deviation"], rel=1e-12)
    assert found["volatility"] == pytest.approx(returns.std(ddof=1) * math.sqrt(252))
    assert found["expected_return"] == pytest.approx(returns.mean() * 252)


def test_drawdown_and_recovery_by_hand():
    # Wealth: 1, 1.1, 0.88, 0.924, 1.1088, 0.99792. The deepest fall is from 1.1 (index
    # 1) to 0.88 (index 2): 20 %. Wealth first regains 1.1 at index 4: recovery takes
    # 2 periods from the trough and 3 from the peak.
    found = performance.drawdown([0.1, -0.2, 0.05, 0.2, -0.1])
    assert found["max_drawdown"] == pytest.approx(0.2)
    assert (found["peak"], found["trough"], found["recovered_at"]) == (1, 2, 4)
    assert (found["recovery_periods"], found["duration_periods"]) == (2, 3)
    never = performance.drawdown([0.1, -0.5, 0.1])
    assert never["max_drawdown"] == pytest.approx(0.5)
    assert never["recovered"] is False and never["recovery_periods"] is None
    assert performance.drawdown([0.01, 0.02])["max_drawdown"] == 0.0


# ---------------------------------------------------------------- exposures


SMALL = {
    "name": "Hand-checked",
    "base_currency": "USD",
    "cash": 10000,
    "positions": [
        {"id": "A", "asset_class": "equity", "quantity": 100, "price": 50, "sector": "S1"},
        {"id": "B", "asset_class": "equity", "quantity": -40, "price": 25, "sector": "S1"},
        {"id": "C", "asset_class": "bond", "quantity": 20, "price": 100, "duration": 5},
        {
            "id": "D",
            "asset_class": "fx",
            "currency": "EUR",
            "quantity": 1000,
            "price": 1,
            "fx_rate": 1.2,
        },
    ],
}


def test_weights_and_exposures_reconcile_by_hand():
    # MV: A 100 x 50 = 5,000; B -40 x 25 = -1,000; C 20 x 100 = 2,000;
    # D 1,000 x 1 x 1.2 = 1,200 USD. Long 8,200, short -1,000, gross 9,200, net 7,200,
    # NAV = net + cash = 17,200, leverage = 9,200 / 17,200.
    book = book_of(**SMALL)
    found = portfolio.exposures(book)
    assert found["nav"] == 17200 and found["cash"] == 10000
    assert (found["long"], found["short"], found["gross"], found["net"]) == (
        8200,
        -1000,
        9200,
        7200,
    )
    assert found["leverage"] == pytest.approx(9200 / 17200)
    assert found["weights_sum"] == pytest.approx(found["net"] / found["nav"])
    assert found["abs_weights_sum"] == pytest.approx(found["gross"] / found["nav"])
    assert found["weights_sum"] + found["cash_weight"] == pytest.approx(1.0)
    assert found["fx"] == {"EUR": pytest.approx(1200)}
    assert found["by_sector"]["S1"]["net"] == 4000 and found["by_sector"]["S1"]["gross"] == 6000
    # Gross shares 5,000, 1,000, 2,000 and 1,200 of 9,200:
    # HHI = (5,000^2 + 1,000^2 + 2,000^2 + 1,200^2) / 9,200^2 = 31.44e6 / 84.64e6.
    concentration = portfolio.concentration(book)
    assert concentration["positions"]["hhi"] == pytest.approx(31.44e6 / 84.64e6)
    assert concentration["positions"]["effective_number"] == pytest.approx(84.64 / 31.44)
    assert concentration["top"]["1"]["weight"] == pytest.approx(5000 / 17200)
    assert concentration["top"]["3"]["ids"] == ["A", "C", "D"]
    assert concentration["top"]["3"]["weight"] == pytest.approx(8200 / 17200)
    assert concentration["largest"] == "A"


def test_positions_by_weight_take_cash_from_nav():
    book = book_of(
        name="Weights",
        nav=1_000_000,
        positions=[
            {"id": "X", "asset_class": "equity", "weight": 0.6, "price": 20},
            {"id": "Y", "asset_class": "bond", "weight": 0.5},
            {"id": "Z", "asset_class": "equity", "weight": -0.2},
        ],
    )
    found = portfolio.exposures(book)
    assert book["cash"] == pytest.approx(100_000)  # 1,000,000 - 900,000
    assert found["weights_sum"] == pytest.approx(0.9) == found["net"] / found["nav"]
    assert found["leverage"] == pytest.approx(1.3)
    assert book["positions"][0]["quantity"] == pytest.approx(30_000)  # 600,000 / 20


def test_fixture_portfolio_reconciles_and_is_labelled():
    request = fixtures.portfolio()
    book = portfolio.normalize(request)
    found = portfolio.exposures(book)
    values = [p["market_value"] for p in book["positions"]]
    assert found["net"] == pytest.approx(sum(values))
    assert found["nav"] == pytest.approx(found["net"] + fixtures.CASH)
    assert found["weights_sum"] == pytest.approx(found["net"] / found["nav"])
    assert found["short"] < 0  # the short equity
    assert found["fx"]["EUR"] == pytest.approx(2500 * 40 * 1.1 + 150000 * 1.1)
    assert "Synthetic" in fixtures.LABEL and "not historical" in fixtures.LABEL
    assert all(p["id"].startswith("SYN-") for p in book["positions"])
    assert {p["asset_class"] for p in book["positions"]} >= {"equity", "bond", "credit", "fx"}
    # The same seed gives the same history; another seed another one.
    assert fixtures.history() == fixtures.history()
    assert fixtures.history(12) != fixtures.history()


# ---------------------------------------------------------------- Monte Carlo


@pytest.mark.parametrize("model", montecarlo.MODELS)
def test_every_monte_carlo_model_is_reproducible_for_a_seed(model):
    history = sample_history()
    w = [0.4, 0.3, -0.1, 0.2]
    config = montecarlo.MonteCarloConfig(model=model, simulations=2000, ci_resamples=50)
    first = montecarlo.run(history, w, 1e6, config, [0.95, 0.99], 5, seed=42, limits={"loss": 0.02})
    again = montecarlo.run(history, w, 1e6, config, [0.95, 0.99], 5, seed=42, limits={"loss": 0.02})
    assert json.dumps(first, sort_keys=True) == json.dumps(again, sort_keys=True)
    other = montecarlo.run(history, w, 1e6, config, [0.95, 0.99], 5, seed=43, limits={"loss": 0.02})
    assert other["risk"][0]["var"] != first["risk"][0]["var"]
    for row in first["risk"]:
        assert row["es"] >= row["var"]
        low, high = row["var_interval"]
        assert low <= row["var"] <= high
    assert 0 <= first["loss_probability"] <= 1
    assert 0 <= first["limit_breaches"]["loss"]["probability"] <= 1
    assert sum(first["returns"]["histogram"]["counts"]) == 2000
    # More bootstrap resamples never change the simulated paths.
    wider = config.model_copy(update={"ci_resamples": 80})
    changed = montecarlo.run(history, w, 1e6, wider, [0.95], 5, seed=42)
    assert changed["risk"][0]["var"] == first["risk"][0]["var"]


def test_the_student_t_model_keeps_the_sample_covariance():
    # Cov(R) = Sigma nu / (nu - 2) for scale Sigma; the model scales by (nu - 2) / nu.
    rng = np.random.default_rng(5)
    history = rng.normal(0.0005, 0.01, size=(400, 2)) @ np.array([[1.0, 0.0], [0.6, 0.8]])
    mu, cov = history.mean(axis=0), np.cov(history, rowvar=False, ddof=1)
    for w in ([1.0, 0.0], [0.0, 1.0], [0.5, 0.5], [1.0, -1.0]):
        w = np.array(w)
        config = montecarlo.MonteCarloConfig(model="student_t", simulations=20000)
        draws = montecarlo.simulate(history, w, config, 1, seed=9, dof=8.0)["returns"]
        assert draws.var(ddof=1) == pytest.approx(w @ cov @ w, rel=0.05)
        assert draws.mean() == pytest.approx(w @ mu, abs=4 * math.sqrt(w @ cov @ w / 20000))
    fat = montecarlo.MonteCarloConfig(model="student_t", simulations=20000)
    thin = montecarlo.MonteCarloConfig(model="normal", simulations=20000)
    w = np.array([0.5, 0.5])
    t_paths = montecarlo.simulate(history, w, fat, 1, seed=9, dof=4.0)["returns"]
    n_paths = montecarlo.simulate(history, w, thin, 1, seed=9)["returns"]
    assert stats.kurtosis(t_paths) > stats.kurtosis(n_paths) + 1


def test_monte_carlo_normal_agrees_with_the_parametric_normal():
    history = sample_history()
    w = np.array([0.4, 0.3, -0.1, 0.2])
    returns = history @ w
    config = montecarlo.MonteCarloConfig(model="normal", simulations=20000, ci_resamples=0)
    simulated = montecarlo.run(history, w, 1.0, config, [0.95, 0.99], 1, seed=1)
    for row in simulated["risk"]:
        closed = tail.normal(returns.mean(), returns.std(ddof=1), row["confidence"])
        assert row["var"] == pytest.approx(closed["var"], rel=0.04)
        assert row["es"] == pytest.approx(closed["es"], rel=0.05)


def test_the_bootstrap_draws_only_historical_rows():
    history = sample_history(periods=60)
    w = np.array([0.4, 0.3, -0.1, 0.2])
    observed = set(np.round(history @ w, 12))
    config = montecarlo.MonteCarloConfig(model="bootstrap", simulations=500)
    drawn = montecarlo.simulate(history, w, config, 1, seed=2)["returns"]
    assert set(np.round(drawn, 12)) <= observed


def test_the_block_bootstrap_draws_consecutive_rows():
    # Distinct, increasing returns make each window identifiable: a 3-period path from
    # one block of length 3 must compound three consecutive historical returns.
    periods = 40
    history = (np.arange(1, periods + 1) * 1e-4)[:, None]
    windows = {round(v, 12) for v in tail.horizon_returns(history[:, 0], 3)}
    config = montecarlo.MonteCarloConfig(model="block_bootstrap", simulations=300, block_length=3)
    paths = montecarlo.simulate(history, [1.0], config, 3, seed=4)
    assert paths["block_length"] == 3
    assert {round(v, 12) for v in paths["returns"]} <= windows
    # The default block length is round(T^(1/3)), at least 1 and at most T.
    assert montecarlo.default_block_length(756) == 9
    assert montecarlo.default_block_length(20) == 3
    assert montecarlo.default_block_length(1) == 1
    too_long = montecarlo.MonteCarloConfig(model="block_bootstrap", block_length=50)
    with pytest.raises(ValueError, match="exceeds"):
        montecarlo.simulate(history, [1.0], too_long, 3, seed=4)


def test_monte_carlo_is_capped():
    with pytest.raises(ValidationError):
        montecarlo.MonteCarloConfig(simulations=montecarlo.MAX_SIMULATIONS + 1)
    with pytest.raises(ValidationError):
        montecarlo.MonteCarloConfig(ci_resamples=montecarlo.MAX_RESAMPLES + 1)
    with pytest.raises(ValidationError):
        report.RiskConfig(horizon_days=montecarlo.MAX_HORIZON + 1)
    with pytest.raises(ValueError, match="limit is 20,000,000"):
        montecarlo.check_size(20_000, 252, 8)
    montecarlo.check_size(20_000, 125, 8)


def test_leverage_can_ruin_a_path_and_ruin_is_absorbing():
    history = np.array([[-0.2], [0.05]] * 15)
    config = montecarlo.MonteCarloConfig(model="bootstrap", simulations=500, ci_resamples=0)
    found = montecarlo.run(history, [6.0], 1.0, config, [0.95], 3, seed=1)
    assert found["ruin_probability"] > 0
    assert min(found["returns"]["quantiles"].values()) >= -1.0


# ---------------------------------------------------------------- ES >= VaR everywhere


def test_es_is_at_least_var_for_every_method():
    book = portfolio.normalize(fixtures.portfolio())
    for horizon in (1, 5):
        config = report.RiskConfig(
            confidence=[0.9, 0.95, 0.99, 0.995],
            horizon_days=horizon,
            monte_carlo={"simulations": 3000, "ci_resamples": 20},
        )
        results = report.assemble(book, None, config, {"synthetic": True, "label": "x"})
        methods = results["var"]["methods"]
        assert set(methods) == {"historical", "parametric", "cornish_fisher", "student_t"}
        rows = [r for m in methods.values() for r in m["risk"]] + results["monte_carlo"]["risk"]
        assert len(rows) == 5 * 4
        for row in rows:
            assert row["es"] >= row["var"] - 1e-15, row
            assert row["var_amount"] == pytest.approx(row["var"] * book["nav"])
        # VaR increases with the confidence level, method by method.
        for m in methods.values():
            vars_ = [r["var"] for r in m["risk"]]
            assert vars_ == sorted(vars_)


# ---------------------------------------------------------------- scenarios


SCENARIO_BOOK = {
    "name": "Scenario hand check",
    "base_currency": "USD",
    "positions": [
        {"id": "EQ", "asset_class": "equity", "quantity": 1000, "price": 100, "beta": 1.2},
        {
            "id": "GOVT",
            "asset_class": "bond",
            "quantity": 2000,
            "price": 100,
            "duration": 6,
            "convexity": 50,
        },
        {
            "id": "CORP",
            "asset_class": "credit",
            "quantity": 1000,
            "price": 100,
            "duration": 4,
            "convexity": 20,
            "spread_duration": 4,
        },
        {
            "id": "EUEQ",
            "asset_class": "equity",
            "currency": "EUR",
            "quantity": 1000,
            "price": 100,
            "fx_rate": 1.1,
            "beta": 0.9,
        },
        {"id": "CMD", "asset_class": "commodity", "quantity": 100, "price": 500},
        {
            "id": "FX",
            "asset_class": "fx",
            "currency": "EUR",
            "quantity": 50000,
            "price": 1,
            "fx_rate": 1.1,
        },
    ],
}
SHOCKS = {
    "equity_market": -0.25,
    "interest_rates_bps": 150,
    "credit_spreads_bps": 300,
    "commodity": -0.10,
    "fx": {"EUR": -0.10},
    "volatility": 2.0,
    "market_liquidity": -0.6,
}


def described(shocks=SHOCKS, **fields) -> dict:
    return scenarios.describe(
        scenarios.ScenarioCreate.model_validate({"name": "Hand", "shocks": shocks, **fields})
    )


def test_scenario_pnl_matches_hand_computed_sensitivities():
    # dy = 150 / 10,000 = 0.015; ds = 300 / 10,000 = 0.03.
    #   EQ    100,000 x (1.2 x -0.25 = -0.30)                         = -30,000
    #   GOVT  200,000 x (-6 x 0.015 + 0.5 x 50 x 0.015^2 = -0.084375) = -16,875
    #   CORP  rates 100,000 x (-4 x 0.015 + 0.5 x 20 x 0.015^2 = -0.05775) = -5,775
    #         spread 100,000 x (-4 x 0.03 = -0.12)                    = -12,000
    #   EUEQ  110,000: equity 0.9 x -0.25 = -0.225 -> -24,750; fx -0.10 -> -11,000;
    #         cross 110,000 x -0.225 x -0.10 = +2,475; total 110,000 x (0.775 x 0.9 - 1)
    #         = -33,275
    #   CMD   50,000 x (default commodity beta 1 x -0.10)             = -5,000
    #   FX    55,000 x -0.10                                          = -5,500
    # Total -108,425 on a NAV of 615,000. Volatility and liquidity move no price.
    book = book_of(**SCENARIO_BOOK)
    found = scenarios.apply(book, described())
    by_id = {p["id"]: p for p in found["positions"]}
    expected = {
        "EQ": -30000,
        "GOVT": -16875,
        "CORP": -17775,
        "EUEQ": -33275,
        "CMD": -5000,
        "FX": -5500,
    }
    for name, pnl in expected.items():
        assert by_id[name]["pnl"] == pytest.approx(pnl, abs=1e-6), name
    assert found["pnl"] == pytest.approx(-108425, abs=1e-6)
    assert found["loss"] == pytest.approx(108425, abs=1e-6)
    assert found["return_on_nav"] == pytest.approx(-108425 / 615000)
    assert found["by_factor"] == pytest.approx(
        {
            "equity_market": -54750,
            "interest_rates": -22650,
            "credit_spreads": -12000,
            "commodity": -5000,
            "fx": -16500,
            "fx_cross": 2475,
        }
    )
    assert sum(found["by_factor"].values()) == pytest.approx(found["pnl"])
    assert by_id["EUEQ"]["attribution"]["fx_cross"] == pytest.approx(2475)
    assert "commodity_beta" in by_id["CMD"]["defaulted"]
    assert found["affected_factors"] == sorted(scenarios.FACTORS)


def test_volatility_and_correlation_shocks_feed_only_the_stressed_var():
    history = sample_history(assets=3)
    w = np.array([0.5, 0.3, 0.2])
    cov = np.cov(history, rowvar=False, ddof=1)
    sd = np.sqrt(np.diag(cov))
    doubled = scenarios.stressed_var(w, history, {"volatility": 2.0}, [0.99], 1, 1.0)
    assert doubled["stressed_sigma"] == pytest.approx(2 * doubled["sigma"])
    # With rho for every pair: sigma_p^2 = sum w_i^2 s_i^2 + rho sum_{i != j} w_i w_j s_i s_j.
    rho = 0.9
    by_hand = sum(w[i] ** 2 * sd[i] ** 2 for i in range(3)) + rho * sum(
        w[i] * w[j] * sd[i] * sd[j] for i in range(3) for j in range(3) if i != j
    )
    broken = scenarios.stressed_var(w, history, {"correlation": rho}, [0.99], 1, 1.0)
    assert broken["stressed_sigma"] == pytest.approx(math.sqrt(by_hand))
    mu_p = float(w @ history.mean(axis=0))
    assert broken["risk"][0]["stressed_var"] == pytest.approx(
        tail.normal(mu_p, math.sqrt(by_hand), 0.99)["var"]
    )
    # rho must be at least -1 / (n - 1) = -0.5 for three assets.
    with pytest.raises(ValueError, match="impossible"):
        scenarios.stressed_var(w, history, {"correlation": -0.6}, [0.99], 1, 1.0)
    book = book_of(**SCENARIO_BOOK)
    assert scenarios.apply(book, described({"volatility": 3.0}))["pnl"] == 0


def test_liquidity_is_recorded_as_not_modelled():
    severe = next(t for t in scenarios.templates() if t["id"] == "severe_liquidity_shock")
    body = severe["scenario"]
    assert body["shocks"] == {
        "equity_market": -0.25,
        "volatility": 2.0,
        "interest_rates_bps": 150,
        "credit_spreads_bps": 300,
        "market_liquidity": -0.6,
    }
    assert body["constraints"] == {"max_participation_rate": 0.1, "liquidation_horizon_days": 5}
    found = scenarios.describe(scenarios.ScenarioCreate.model_validate(body))
    items = {entry["item"] for entry in found["not_modelled"]}
    assert items == {
        "market_liquidity",
        "constraints.max_participation_rate",
        "constraints.liquidation_horizon_days",
    }
    # Not part of the repricing; since M12 a report's liquidity section applies them.
    assert all(e["reason"] == scenarios.LIQUIDITY_NOT_MODELLED for e in found["not_modelled"])
    assert "liquidity section" in scenarios.LIQUIDITY_NOT_MODELLED
    assert found["units"]["interest_rates_bps"].startswith("absolute parallel shift")
    # Every template is a valid hypothetical scenario that names no historical period.
    for template in scenarios.templates():
        assert template["scenario"]["kind"] == "hypothetical"
        assert "not calibrated" in template["scenario"]["source"]


def test_unknown_shocks_and_dependencies_are_refused():
    with pytest.raises(ValidationError):
        scenarios.ScenarioCreate.model_validate({"name": "x", "shocks": {"equity": -0.2}})
    with pytest.raises(ValidationError):
        scenarios.ScenarioCreate.model_validate({"name": "x", "shocks": {}})
    with pytest.raises(ValidationError, match="not a shock here"):
        scenarios.ScenarioCreate.model_validate(
            {
                "name": "x",
                "shocks": {"equity_market": -0.2},
                "dependencies": [{"shock": "volatility", "depends_on": "equity_market"}],
            }
        )


def test_a_historical_scenario_is_refused():
    request = scenarios.ScenarioCreate.model_validate(
        {"name": "Some crisis", "kind": "historical", "shocks": {"equity_market": -0.5}}
    )
    with pytest.raises(ValueError, match="require validated historical data"):
        scenarios.describe(request)


# ---------------------------------------------------------------- API


def test_the_fixture_portfolio_through_the_api(client):
    body = ok(client.post(f"{RISK}/portfolios/fixture"), 201)
    assert body["synthetic"] is True and "not historical" in body["label"]
    assert "never actual performance" in body["note"]
    again = ok(client.post(f"{RISK}/portfolios/fixture"), 200)
    assert again["id"] == body["id"]
    exposures = body["exposures"]
    assert exposures["weights_sum"] == pytest.approx(exposures["net"] / exposures["nav"])
    assert exposures["cash"] + exposures["net"] == pytest.approx(exposures["nav"])
    assert sum(p["weight"] for p in body["positions"]) == pytest.approx(exposures["weights_sum"])
    assert body["history"]["periods"] == fixtures.PERIODS
    listed = ok(client.get(f"{RISK}/portfolios"))["portfolios"]
    assert [p["id"] for p in listed] == [body["id"]]
    assert client.get(f"{RISK}/portfolios").headers["cache-control"] == "no-store"


def test_a_report_end_to_end(client):
    held = ok(client.post(f"{RISK}/portfolios/fixture"), 201)
    templates = ok(client.get(f"{RISK}/scenario-templates"))
    assert "require validated historical data" in templates["historical"]
    severe = next(t for t in templates["templates"] if t["id"] == "severe_liquidity_shock")
    scenario = ok(client.post(f"{RISK}/scenarios", json=severe["scenario"]), 201)
    assert scenario["nature"] == "hypothetical" and scenario["kind"] == "hypothetical"
    assert {e["item"] for e in scenario["not_modelled"]} >= {"market_liquidity"}
    config = {
        "confidence": [0.99, 0.95],
        "horizon_days": 5,
        "monte_carlo": {"model": "block_bootstrap", "simulations": 2000, "ci_resamples": 50},
        "limits": {"loss": 0.05, "drawdown": 0.05},
        "seed": 123,
    }
    request = {"portfolio_id": held["id"], "scenario_id": scenario["id"], "config": config}
    first = ok(client.post(f"{RISK}/reports", json=request), 201)
    results = first["results"]
    assert first["nature"] == results["nature"] == "simulated_hypothetical"
    assert "not actual performance" in first["disclaimer"]
    assert first["synthetic"] is True and first["label"] == held["label"]
    # The stored configuration has its defaults applied and sorted; its digest is the
    # canonical JSON's SHA-256.
    assert first["config"]["confidence"] == [0.95, 0.99]
    assert first["config"]["methods"] == list(report.METHODS)
    canonical = json.dumps(first["config"], sort_keys=True, separators=(",", ":")).encode()
    assert first["config_sha256"] == hashlib.sha256(canonical).hexdigest()
    assert first["seed"] == 123 == first["provenance"]["seed"]
    assert first["provenance"]["portfolio"]["sha256"] == held["sha256"]
    assert first["provenance"]["scenario"]["sha256"] == scenario["sha256"]
    assert first["provenance"]["libraries"]["numpy"]
    assert any("M12" in line for line in first["methodology"]["limitations"])
    for method in ("historical", "parametric", "cornish_fisher", "student_t"):
        for row in results["var"]["methods"][method]["risk"]:
            assert row["es"] >= row["var"]
    mc = results["monte_carlo"]
    assert mc["status"] == "computed" and mc["model"] == "block_bootstrap"
    assert mc["block_length"] == 9 and mc["horizon"] == 5
    assert set(mc["limit_breaches"]) == {"loss", "drawdown"}
    stress = results["scenario"]
    assert stress["nature"] == "hypothetical" and stress["pnl"] < 0
    assert sum(stress["by_factor"].values()) == pytest.approx(stress["pnl"])
    assert stress["stressed_var"]["stressed_sigma"] == pytest.approx(
        2 * stress["stressed_var"]["sigma"]
    )
    assert {e["item"] for e in stress["not_modelled"]} == {
        "market_liquidity",
        "constraints.max_participation_rate",
        "constraints.liquidation_horizon_days",
    }
    assert scenarios.VOLATILITY_NOTE in stress["notes"]
    components = results["var"]["methods"]["parametric"]["components"]["0.99"]
    total = results["var"]["methods"]["parametric"]["risk"][1]
    assert sum(c["component_var_amount"] for c in components) == pytest.approx(total["var_amount"])

    # Same inputs, configuration and seed: identical results and digest.
    second = ok(client.post(f"{RISK}/reports", json=request), 201)
    assert second["results"] == first["results"]
    assert second["config_sha256"] == first["config_sha256"]
    # Another seed moves only the simulation.
    reseeded = ok(
        client.post(f"{RISK}/reports", json={**request, "config": {**config, "seed": 124}}),
        201,
    )
    assert reseeded["results"]["var"] == first["results"]["var"]
    assert reseeded["results"]["monte_carlo"] != first["results"]["monte_carlo"]
    assert reseeded["config_sha256"] != first["config_sha256"]

    compared = ok(
        client.get(f"{RISK}/reports/compare", params={"ids": [first["id"], second["id"]]})
    )
    assert compared["same"] == {"portfolio": True, "scenario": True, "config": True}
    assert "not actual performance" in compared["disclaimer"]
    rows = {r["key"]: r["values"] for r in compared["rows"]}
    assert rows["historical.var_amount.0.99"][0] == rows["historical.var_amount.0.99"][1]
    assert "scenario.pnl" in rows and "monte_carlo.loss_probability" in rows
    against = ok(
        client.get(f"{RISK}/reports/compare", params={"ids": [first["id"], reseeded["id"]]})
    )
    assert against["same"]["config"] is False and against["same"]["portfolio"] is True

    listed = ok(client.get(f"{RISK}/reports", params={"portfolio_id": held["id"]}))
    assert len(listed["reports"]) == 3 and listed["nature"] == "simulated_hypothetical"
    assert all("headline" in r and r["synthetic"] for r in listed["reports"])
    fetched = ok(client.get(f"{RISK}/reports/{first['id']}"))
    assert fetched["results"] == first["results"]


def test_a_report_without_history_or_scenario(client):
    held = ok(client.post(f"{RISK}/portfolios", json=SMALL), 201)
    assert held["synthetic"] is False and "not verified" in held["label"]
    found = ok(client.post(f"{RISK}/reports", json={"portfolio_id": held["id"]}), 201)
    results = found["results"]
    assert results["performance"]["status"] == "unavailable"
    assert results["monte_carlo"]["status"] == "unavailable"
    assert all(m["status"] == "unavailable" for m in results["var"]["methods"].values())
    assert results["scenario"] is None and found["scenario_id"] is None
    assert results["portfolio"]["exposures"]["leverage"] == pytest.approx(9200 / 17200)
    assert results["nature"] == "simulated_hypothetical"


def test_a_left_skewed_history_raises_the_reported_cornish_fisher_var(client):
    # Returns r = 0.0005 - 0.01 (X - 50) / 10, X ~ chi-square(50): skewness about -0.4,
    # excess kurtosis about 0.24. With the loss skewness taken as -(return skewness),
    # Cornish-Fisher must exceed the normal VaR at every level; with the sign reversed
    # it would fall below it.
    rng = np.random.default_rng(21)
    returns = 0.0005 - 0.01 * (rng.chisquare(50, 2000) - 50) / 10
    body = {
        "name": "Left-skewed",
        "positions": [{"id": "SKEW", "asset_class": "equity", "quantity": 1000, "price": 100}],
        "history": {"returns": {"SKEW": returns.tolist()}},
    }
    held = ok(client.post(f"{RISK}/portfolios", json=body), 201)
    config = {"methods": ["parametric", "cornish_fisher"], "confidence": [0.95, 0.99]}
    found = ok(
        client.post(f"{RISK}/reports", json={"portfolio_id": held["id"], "config": config}), 201
    )
    methods = found["results"]["var"]["methods"]
    cf = methods["cornish_fisher"]
    assert cf["return_skew"] < -0.2 and cf["loss_skew"] == -cf["return_skew"]
    for normal, adjusted in zip(methods["parametric"]["risk"], cf["risk"]):
        assert adjusted["valid"]
        assert adjusted["var"] > normal["var"] and adjusted["es"] > normal["es"]


def test_a_historical_scenario_is_refused_by_the_api(client):
    response = client.post(
        f"{RISK}/scenarios",
        json={"name": "A crisis", "kind": "historical", "shocks": {"equity_market": -0.4}},
    )
    assert response.status_code == 422
    assert "require validated historical data" in response.json()["detail"]
    assert ok(client.get(f"{RISK}/scenarios"))["scenarios"] == []


def test_bad_requests_are_refused(client):
    held = ok(client.post(f"{RISK}/portfolios/fixture"), 201)
    cases = [
        ("scenarios", {"name": "x", "shocks": {"equity": -0.2}}),
        ("scenarios", {"name": "x", "shocks": {"interest_rates_bps": 99999}}),
        ("portfolios", {**SMALL, "nav": 5}),  # nav and cash
        (
            "portfolios",
            {"name": "w", "positions": [{"id": "A", "asset_class": "equity", "weight": 1}]},
        ),
        (
            "portfolios",
            {
                "name": "fx",
                "positions": [
                    {
                        "id": "E",
                        "asset_class": "equity",
                        "currency": "EUR",
                        "quantity": 1,
                        "price": 1,
                    }
                ],
            },
        ),
        (
            "portfolios",
            {
                "name": "short",
                "cash": -100,
                "positions": [{"id": "A", "asset_class": "equity", "quantity": 1, "price": 50}],
            },
        ),
        (
            "portfolios",
            {
                "name": "history",
                "positions": [{"id": "A", "asset_class": "equity", "quantity": 1, "price": 50}],
                "history": {"returns": {"A": [0.01] * 5}},
            },
        ),
        (
            "reports",
            {
                "portfolio_id": held["id"],
                "config": {"horizon_days": 252, "monte_carlo": {"simulations": 20000}},
            },
        ),
        (
            "reports",
            {
                "portfolio_id": held["id"],
                "config": {"monte_carlo": {"model": "bootstrap", "correlation": 0.5}},
            },
        ),
        ("reports", {"portfolio_id": held["id"], "config": {"confidence": [0.5]}}),
        ("reports", {"portfolio_id": held["id"], "config": {"unknown": 1}}),
    ]
    for path, body in cases:
        response = client.post(f"{RISK}/{path}", json=body)
        assert response.status_code == 422, (path, body, response.text)
    # rho = -0.5 is impossible for eight assets (it needs rho >= -1/7).
    scenario = ok(
        client.post(f"{RISK}/scenarios", json={"name": "rho", "shocks": {"correlation": -0.5}}),
        201,
    )
    response = client.post(
        f"{RISK}/reports", json={"portfolio_id": held["id"], "scenario_id": scenario["id"]}
    )
    assert response.status_code == 422 and "impossible" in response.json()["detail"]
    response = client.get(f"{RISK}/reports/compare", params={"ids": ["a"]})
    assert response.status_code == 422


def test_another_owner_gets_404(client):
    held = ok(client.post(f"{RISK}/portfolios/fixture"), 201)
    scenario = ok(
        client.post(f"{RISK}/scenarios", json={"name": "s", "shocks": {"equity_market": -0.1}}),
        201,
    )
    made = ok(client.post(f"{RISK}/reports", json={"portfolio_id": held["id"]}), 201)
    mine = ok(client.post(f"{RISK}/reports", json={"portfolio_id": held["id"]}), 201)
    with TestClient(app) as other:
        for url in (
            f"{RISK}/portfolios/{held['id']}",
            f"{RISK}/scenarios/{scenario['id']}",
            f"{RISK}/reports/{made['id']}",
        ):
            assert other.get(url).status_code == 404, url
        response = other.get(f"{RISK}/reports/compare", params={"ids": [made["id"], mine["id"]]})
        assert response.status_code == 404
        response = other.post(f"{RISK}/reports", json={"portfolio_id": held["id"]})
        assert response.status_code == 404
        theirs = ok(other.post(f"{RISK}/portfolios/fixture"), 201)
        response = other.post(
            f"{RISK}/reports",
            json={"portfolio_id": theirs["id"], "scenario_id": scenario["id"]},
        )
        assert response.status_code == 404
        assert other.get(f"{RISK}/scenarios").json()["scenarios"] == []
        assert [p["id"] for p in other.get(f"{RISK}/portfolios").json()["portfolios"]] == [
            theirs["id"]
        ]
        assert other.get(f"{RISK}/reports").json()["reports"] == []
    assert client.get(f"{RISK}/portfolios/nope").status_code == 404
    assert client.get(f"{RISK}/reports/nope").status_code == 404


def _owner_of(portfolio_id: str) -> str:
    with Session(engine) as db:
        return db.get(Portfolio, portfolio_id).owner


def _run(owner: str, status: str) -> str:
    """A research run row of `owner`, without running a pipeline."""
    experiment = ResearchExperiment(
        id=str(uuid.uuid4()),
        owner=owner,
        number=1,
        title="Linked",
        hypothesis="h",
        hypothesis_registered_at="2026-12-10T00:00:00+00:00",
        spec={},
    )
    run = ResearchRun(
        id=str(uuid.uuid4()),
        experiment_id=experiment.id,
        owner=owner,
        number=1,
        status=status,
        spec={},
    )
    with Session(engine) as db:
        db.add(experiment)
        db.commit()
        db.add(run)
        db.commit()
        return run.id


def test_a_portfolio_links_a_completed_run_of_its_owner(client):
    owner = _owner_of(ok(client.post(f"{RISK}/portfolios/fixture"), 201)["id"])
    done, queued = _run(owner, "completed"), _run(owner, "queued")
    linked = ok(client.post(f"{RISK}/portfolios", json={**SMALL, "run_id": done}), 201)
    assert linked["links"]["run_id"] == done
    assert "stores no positions" in linked["source"]
    response = client.post(f"{RISK}/portfolios", json={**SMALL, "run_id": queued})
    assert response.status_code == 409
    with TestClient(app) as other:
        response = other.post(f"{RISK}/portfolios", json={**SMALL, "run_id": done})
        assert response.status_code == 404
    found = ok(client.post(f"{RISK}/reports", json={"portfolio_id": linked["id"]}), 201)
    assert found["provenance"]["portfolio"]["run_id"] == done


def test_a_portfolio_from_a_universe_snapshot(client):
    store = ok(client.post(f"{DATA}/datasets/fixtures", json={}), 201)
    snapshot = ok(
        client.post(
            f"{DATA}/datasets/{store['id']}/universes/SYN-BROAD/snapshots",
            json={"as_of": "2021-12-31"},
        ),
        201,
    )
    held = ok(
        client.post(f"{RISK}/portfolios/from-snapshot", json={"dataset_id": snapshot["id"]}), 201
    )
    assert held["synthetic"] is True and "not historical" in held["label"]
    assert held["links"]["dataset_id"] == snapshot["id"]
    assert held["links"]["dataset_version_id"] == snapshot["versions"][-1]["version_id"]
    members = snapshot["versions"][-1]["meta"]["members"]
    eligible = [m for m in members if m["bars"] > portfolio.MIN_HISTORY]
    assert len(held["positions"]) == len(eligible)
    assert sum(p["weight"] for p in held["positions"]) == pytest.approx(1.0)
    assert held["exposures"]["cash"] == pytest.approx(0, abs=1e-6)
    # The history covers the sessions every member shares, as close-to-close returns.
    assert held["history"]["periods"] == min(m["bars"] for m in eligible) - 1
    found = ok(client.post(f"{RISK}/reports", json={"portfolio_id": held["id"]}), 201)
    assert (
        found["provenance"]["portfolio"]["dataset_version_id"]
        == held["links"]["dataset_version_id"]
    )
    assert found["results"]["performance"]["status"] == "computed"
    chosen = {members[0]["security_id"]: 0.7, members[1]["security_id"]: 0.3}
    weighted = ok(
        client.post(
            f"{RISK}/portfolios/from-snapshot",
            json={"dataset_id": snapshot["id"], "weights": chosen, "nav": 500000},
        ),
        201,
    )
    assert {p["id"]: p["weight"] for p in weighted["positions"]} == pytest.approx(chosen)
    response = client.post(
        f"{RISK}/portfolios/from-snapshot",
        json={"dataset_id": snapshot["id"], "weights": {"not-a-member": 1.0}},
    )
    assert response.status_code == 422
    response = client.post(f"{RISK}/portfolios/from-snapshot", json={"dataset_id": store["id"]})
    assert response.status_code == 409  # a store, not a snapshot
    with TestClient(app) as other:
        response = other.post(
            f"{RISK}/portfolios/from-snapshot", json={"dataset_id": snapshot["id"]}
        )
        assert response.status_code == 404


# ---------------------------------------------------------------- migration


def test_revision_0005_adds_the_risk_tables_to_earlier_and_legacy_databases(tmp_path):
    from alembic import command
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(migrations.config())
    assert script.get_revision("0005").down_revision == "0004"
    earlier = create_engine(f"sqlite:///{tmp_path / 'earlier.db'}")
    with earlier.begin() as connection:
        command.upgrade(migrations.config(connection), "0004")
    assert not set(RISK_TABLES) & set(inspect(earlier).get_table_names())
    assert initialize(earlier) == "upgraded"
    legacy = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    baseline = [SQLModel.metadata.tables[name] for name in migrations.BASELINE_TABLES]
    SQLModel.metadata.create_all(legacy, tables=baseline)
    assert initialize(legacy) == "adopted"
    for each in (earlier, legacy):
        assert set(RISK_TABLES) <= set(inspect(each).get_table_names())
        with each.connect() as connection:
            assert migrations.current(connection) == migrations.head()
            assert migrations.drift(connection) == []
        each.dispose()


def test_the_risk_tables_are_self_contained():
    assert not set(RISK_TABLES) & set(migrations.BASELINE_TABLES)
    for name in RISK_TABLES:
        assert not SQLModel.metadata.tables[name].foreign_keys, name
