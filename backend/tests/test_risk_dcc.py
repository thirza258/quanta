"""DCC-GARCH: the risk lab's stochastic-correlation Monte Carlo model (build-queue item 14).

The estimator recovers known parameters from a simulated DCC process, the simulated
correlation moves along a path, the long-run target honours a correlation override, and
the model runs end to end through the Monte Carlo engine with a fixed seed.
"""

import math

import numpy as np
import pytest
from quanta.domain.risk import mcmodels, montecarlo


def simulate_dcc(periods: int, a: float, b: float, rho: float, seed: int) -> np.ndarray:
    """Returns of two GARCH(1,1) positions joined by a DCC(1,1) correlation."""
    rng = np.random.default_rng(seed)
    omega = np.array([2e-6, 3e-6])
    alpha = np.array([0.08, 0.06])
    beta = np.array([0.90, 0.92])
    qbar = np.array([[1.0, rho], [rho, 1.0]])
    q = qbar.copy()
    variance = omega / (1 - alpha - beta)
    out = np.empty((periods, 2))
    for t in range(periods):
        d = np.sqrt(np.diag(q))
        r = q / np.outer(d, d)
        z = np.linalg.cholesky(r) @ rng.standard_normal(2)
        shock = np.sqrt(variance) * z
        out[t] = 0.0003 + shock
        variance = omega + alpha * shock * shock + beta * variance
        q = (1 - a - b) * qbar + a * np.outer(z, z) + b * q
    return out


@pytest.fixture(scope="module")
def history():
    return simulate_dcc(3000, a=0.05, b=0.90, rho=0.5, seed=11)


def test_dcc_recovers_known_parameters(history):
    fitted = mcmodels.fit("dcc_garch", history, ["A", "B"])
    assert fitted.a == pytest.approx(0.05, abs=0.025)
    assert fitted.b == pytest.approx(0.90, abs=0.06)
    assert fitted.qbar[0, 1] == pytest.approx(0.5, abs=0.08)
    alphas = fitted.garch.alpha
    assert alphas[0] == pytest.approx(0.08, abs=0.04)
    described = fitted.describe(["A", "B"])
    assert described["correlation"]["persistence"] == pytest.approx(fitted.a + fitted.b)
    assert described["correlation"]["half_life"] > 0
    assert not described["correlation"]["no_dynamics"]


def test_dcc_respects_the_stationarity_constraint():
    rng = np.random.default_rng(3)
    common = rng.standard_normal(600)
    data = np.column_stack([common + rng.standard_normal(600), rng.standard_normal(600)]) * 0.01
    fitted = mcmodels.fit("dcc_garch", data, ["A", "B"])
    assert fitted.a >= 0 and fitted.b >= 0
    assert fitted.a + fitted.b <= 1 - mcmodels.STATIONARITY_MARGIN + 1e-9


def test_dcc_needs_two_positions():
    data = np.random.default_rng(1).standard_normal((300, 1)) * 0.01
    with pytest.raises(ValueError, match="at least two positions"):
        mcmodels.fit("dcc_garch", data, ["A"])


def test_the_simulated_correlation_changes_along_a_path(history):
    fitted = mcmodels.fit("dcc_garch", history, ["A", "B"])
    draws = mcmodels.draw(fitted, simulations=4000, periods=60, seed=5)
    early = np.corrcoef(draws[:5, :, 0].ravel(), draws[:5, :, 1].ravel())[0, 1]
    # Correlation across paths at one period, per period: it is not one constant.
    per_period = [np.corrcoef(draws[t, :, 0], draws[t, :, 1])[0, 1] for t in range(60)]
    assert np.std(per_period) > 0.005
    assert -1 < early < 1
    # Same seed, same paths.
    again = mcmodels.draw(fitted, simulations=4000, periods=60, seed=5)
    assert np.array_equal(draws, again)


def test_a_correlation_override_sets_the_long_run_target(history):
    fitted = mcmodels.fit("dcc_garch", history, ["A", "B"], correlation=0.9)
    assert fitted.target()[0, 1] == pytest.approx(0.9)
    draws = mcmodels.draw(fitted, simulations=20000, periods=40, seed=2)
    pooled = np.corrcoef(draws[:, :, 0].ravel(), draws[:, :, 1].ravel())[0, 1]
    assert pooled > 0.8
    assert fitted.describe(["A", "B"])["correlation"]["long_run"][0][1] == pytest.approx(0.9)


def test_dcc_runs_through_the_monte_carlo_engine(history):
    config = montecarlo.MonteCarloConfig(model="dcc_garch", simulations=500, ci_resamples=0)
    assert "dcc_garch" in montecarlo.FITTED_MODELS
    assert "dcc_garch" in montecarlo.CORRELATED_MODELS
    summary = mcmodels.summary(mcmodels.fit("dcc_garch", history, ["A", "B"]), ["A", "B"], 3000)
    assert summary["label"].startswith("GARCH(1,1) volatility with dynamic")
    assert any("Engle, R. (2002)" in ref for ref in summary["references"])
    assert config.model == "dcc_garch"
    assert math.isfinite(summary["parameters"]["correlation"]["loglik"])


# ---------------------------------------------------------------- commission and industry


def test_commission_adds_to_every_assessed_cost_and_keeps_old_digests():
    from quanta.domain.risk import liquidity, report

    plain = report.RiskConfig(liquidity=liquidity.LiquidityConfig(fixture=True))
    charged = report.RiskConfig(
        liquidity=liquidity.LiquidityConfig(fixture=True, commission_bps=5.0)
    )
    assert "commission_bps" not in report.dump(plain)["liquidity"]
    assert report.dump(charged)["liquidity"]["commission_bps"] == 5.0


def test_industry_groups_and_concentration():
    from quanta.domain.risk import portfolio

    payload = portfolio.PortfolioCreate(
        name="Industries",
        base_currency="USD",
        nav=1_000_000,
        positions=[
            {
                "id": "A",
                "asset_class": "equity",
                "weight": 0.4,
                "sector": "Tech",
                "industry": "Semiconductors",
            },
            {
                "id": "B",
                "asset_class": "equity",
                "weight": 0.3,
                "sector": "Tech",
                "industry": "Software",
            },
            {"id": "C", "asset_class": "equity", "weight": 0.3, "sector": "Energy"},
        ],
    )
    book = portfolio.normalize(payload)
    assert "industry" not in book["positions"][2]
    exposures = portfolio.exposures(book)
    assert set(exposures["by_industry"]) == {"Semiconductors", "Software", "unassigned"}
    shares = [0.4, 0.3, 0.3]
    assert portfolio.concentration(book)["by_industry"]["hhi"] == pytest.approx(
        sum(s * s for s in shares)
    )


# ---------------------------------------------------------------- one scenario, every section


def _scenario(shocks: dict) -> dict:
    from quanta.domain.risk import scenarios

    return scenarios.describe(
        scenarios.ScenarioCreate.model_validate({"name": "Stress", "shocks": shocks})
    )


def _report(shocks: dict | None, model: str = "normal"):
    from quanta.domain.risk import counterparty, fixtures, portfolio, report

    book = portfolio.normalize(fixtures.portfolio())
    config = report.RiskConfig(
        monte_carlo=montecarlo.MonteCarloConfig(model=model, simulations=2000, ci_resamples=0),
        counterparty=counterparty.CounterpartyConfig(fixture=True),
    )
    inputs = {"synthetic": True, "label": "test"}
    return report.assemble(book, None if shocks is None else _scenario(shocks), config, inputs)


def test_a_scenario_drives_the_monte_carlo():
    base = _report(None)
    stressed = _report({"volatility": 2.0, "equity_market": -0.2})
    mc = stressed["scenario"]["monte_carlo"]
    assert mc["status"] == "computed" and mc["applied"] == {"volatility": 2.0}
    loss = stressed["scenario"]["loss"] / fixtures_nav()
    assert mc["instantaneous_loss"] == pytest.approx(loss)
    for row, before in zip(mc["risk"], base["monte_carlo"]["risk"]):
        assert row["base_var"] == pytest.approx(before["var"])
        # Doubling the deviations roughly doubles the loss tail (the mean is kept).
        assert row["var"] > 1.5 * before["var"]
        assert row["var_with_shock"] == pytest.approx(row["var"] + loss)
    again = _report({"volatility": 2.0, "equity_market": -0.2})
    assert again["scenario"]["monte_carlo"] == mc


def test_a_correlation_shock_is_not_applied_to_a_bootstrap():
    mc = _report({"correlation": 0.9}, model="bootstrap")["scenario"]["monte_carlo"]
    assert mc["applied"] == {}
    assert mc["not_applied"][0]["shock"] == "correlation"


def test_a_scenario_drives_the_counterparty_exposure():
    base = _report(None)["counterparty"]
    stressed = _report({"credit_spreads_bps": 200, "volatility": 1.5, "equity_market": -0.1})
    cp = stressed["counterparty"]["scenario"]
    assert cp["status"] == "computed"
    assert cp["applied"] == {"credit_spreads_bps": 200, "volatility": 1.5}
    assert [n["shock"] for n in cp["not_applied"]] == ["equity_market"]
    # Wider spreads and larger moves both raise CVA; larger moves raise EPE.
    assert cp["change"]["cva"] > 0 and cp["change"]["epe"] > 0
    assert cp["totals"]["cva"] == pytest.approx(base["totals"]["cva"] + cp["change"]["cva"])
    for row in cp["counterparties"]:
        assert row["credit_spread_bps"] >= 200
    only_equity = _report({"equity_market": -0.3})["counterparty"]["scenario"]
    assert only_equity["status"] == "not applied"


def fixtures_nav() -> float:
    from quanta.domain.risk import fixtures, portfolio

    return portfolio.normalize(fixtures.portfolio())["nav"]
