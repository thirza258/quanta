"""Risk lab: the advanced Monte Carlo models and the simplified FVA (PRD 7.2 C, 7.2 F).

- Parameter recovery on data simulated here, independently of the models' own
  samplers, from known parameters: GARCH(1,1), the two-state Markov-switching
  Gaussian, the threshold jump estimator and the t copula's degrees of freedom.
- Closed forms: the GARCH unconditional variance omega / (1 - alpha - beta), the
  Merton jump-diffusion's mean and variance, and Kendall's tau of an elliptical
  copula, 2 / pi arcsin(rho).
- Every model is seeded and reproducible, records its fitted parameters in the
  results and the methodology, and refuses degenerate inputs with a 422.
- FVA: a hand-summed small case, the expected negative exposure against its closed
  form, and the counterparty section with and without a funding spread.
"""

import json
import math

import numpy as np
import pytest
from pydantic import ValidationError
from quanta.domain.research import provenance
from quanta.domain.risk import counterparty, mcmodels, montecarlo, report
from scipy import stats
from scipy.stats import norm

RISK = "/api/v1/risk"
ADVANCED = (
    "garch",
    "dcc_garch",
    "regime_switching",
    "jump_diffusion",
    "gaussian_copula",
    "t_copula",
)
M11_DEFAULT_CONFIG_SHA256 = "18467004d64ab685fe641847d9f0a90e451012cda6440d4768045bcc0aeb0711"


def ok(response, status=200) -> dict:
    assert response.status_code == status, response.text
    return response.json()


def sample_history(seed=3, periods=500, assets=4) -> np.ndarray:
    rng = np.random.default_rng(seed)
    mixing = rng.normal(size=(assets, assets)) * 0.004
    return 0.0004 + rng.standard_t(5, size=(periods, assets)) @ mixing


def garch_series(omega, alpha, beta, periods, seed, mu=0.0) -> np.ndarray:
    """A GARCH(1,1) path, written out here rather than taken from the model."""
    rng = np.random.default_rng(seed)
    variance = omega / (1 - alpha - beta)
    out = np.empty(periods + 500)
    for t in range(periods + 500):
        shock = math.sqrt(variance) * rng.standard_normal()
        out[t] = mu + shock
        variance = omega + alpha * shock * shock + beta * variance
    return out[500:]  # burn-in


# ---------------------------------------------------------------- GARCH(1,1)


def test_garch_recovers_known_parameters():
    # Bollerslev (1986): sigma2_t = omega + alpha eps2_(t-1) + beta sigma2_(t-1).
    omega, alpha, beta = 2e-6, 0.08, 0.90
    x = garch_series(omega, alpha, beta, 4000, seed=1, mu=0.0003)
    fitted = mcmodels.fit_garch_series(x)
    assert fitted["alpha"] == pytest.approx(alpha, abs=0.03)
    assert fitted["beta"] == pytest.approx(beta, abs=0.04)
    assert fitted["persistence"] == pytest.approx(alpha + beta, abs=0.02)
    assert fitted["persistence"] < 1
    truth = omega / (1 - alpha - beta)
    assert fitted["unconditional_variance"] == pytest.approx(truth, rel=0.3)
    assert fitted["mu"] == pytest.approx(x.mean())


def test_garch_unconditional_variance_is_omega_over_one_minus_alpha_minus_beta():
    x = garch_series(1e-6, 0.1, 0.85, 1500, seed=4)
    fitted = mcmodels.fit_garch_series(x)
    w, a, b = fitted["omega"], fitted["alpha"], fitted["beta"]
    assert fitted["unconditional_variance"] == pytest.approx(w / (1 - a - b), rel=1e-12)
    # The sampler started at the unconditional variance keeps it: E[eps^2] = omega / (1 - a - b).
    model = mcmodels.Garch(
        mu=np.zeros(1),
        omega=np.array([1e-6]),
        alpha=np.array([0.1]),
        beta=np.array([0.85]),
        correlation=np.eye(1),
        sigma2_start=np.array([1e-6 / 0.05]),
    )
    draws = mcmodels.draw(model, 20_000, 60, seed=8)
    assert np.mean(draws**2) == pytest.approx(1e-6 / 0.05, rel=0.03)


def test_garch_respects_the_stationarity_constraint():
    # An integrated process (alpha + beta = 1) is fitted inside alpha + beta < 1.
    x = garch_series(1e-6, 0.12, 0.879, 2000, seed=6)
    fitted = mcmodels.fit_garch_series(x)
    assert fitted["alpha"] >= 0 and fitted["beta"] >= 0 and fitted["omega"] > 0
    assert fitted["persistence"] <= 1 - mcmodels.STATIONARITY_MARGIN + 1e-12


def test_garch_without_clustering_is_the_constant_variance_case():
    # alpha = 0 leaves beta unidentified: the fit says so instead of reporting a beta.
    x = np.random.default_rng(8).normal(0.0002, 0.01, 1000)
    fitted = mcmodels.fit_garch_series(x)
    assert fitted["constant_variance"] is True
    assert fitted["alpha"] == 0 and fitted["beta"] == 0 and fitted["half_life"] is None
    assert fitted["unconditional_variance"] == pytest.approx(np.mean((x - x.mean()) ** 2))
    assert fitted["sigma2_next"] == pytest.approx(fitted["unconditional_variance"])
    clustered = mcmodels.fit_garch_series(garch_series(2e-6, 0.08, 0.9, 2000, seed=3))
    assert clustered["constant_variance"] is False


def test_garch_constant_correlation_comes_from_the_standardized_residuals():
    a = garch_series(1e-6, 0.08, 0.9, 1500, seed=11)
    b = 0.6 * a + 0.8 * garch_series(1e-6, 0.08, 0.9, 1500, seed=12)
    model = mcmodels.fit("garch", np.column_stack([a, b]), ["A", "B"])
    corr = model.correlation
    assert corr.shape == (2, 2) and corr[0, 0] == pytest.approx(1.0)
    assert 0.3 < corr[0, 1] < 0.9
    described = model.describe(["A", "B"])
    assert [row["position"] for row in described["positions"]] == ["A", "B"]
    assert described["correlation"]["matrix"][0][1] == pytest.approx(corr[0, 1])


# ---------------------------------------------------------------- regime switching


def regime_series(periods, seed):
    rng = np.random.default_rng(seed)
    transition = np.array([[0.98, 0.02], [0.05, 0.95]])
    means = [np.array([0.0006, 0.0004]), np.array([-0.0015, -0.001])]
    vols = [np.array([0.008, 0.006]), np.array([0.025, 0.02])]
    corr = [0.3, 0.7]
    state = 0
    out, states = np.empty((periods, 2)), np.empty(periods, dtype=int)
    for t in range(periods):
        c = np.array([[1, corr[state]], [corr[state], 1]])
        cov = np.outer(vols[state], vols[state]) * c
        out[t] = rng.multivariate_normal(means[state], cov)
        states[t] = state
        state = int(rng.random() < transition[state, 1])
    return out, states, transition, vols, corr


def test_regime_switching_recovers_known_parameters():
    # Hamilton (1989) filter, Kim smoother, EM: two Gaussian states.
    data, _, transition, vols, corr = regime_series(3000, seed=21)
    model = mcmodels.fit("regime_switching", data, ["A", "B"])
    assert model.converged
    assert model.transition[0, 0] == pytest.approx(transition[0, 0], abs=0.02)
    assert model.transition[1, 1] == pytest.approx(transition[1, 1], abs=0.04)
    for k in (0, 1):  # state 0 is the calm one by construction
        assert np.sqrt(np.diag(model.covariances[k])) == pytest.approx(vols[k], rel=0.15)
        sd = np.sqrt(np.diag(model.covariances[k]))
        assert model.covariances[k][0, 1] / (sd[0] * sd[1]) == pytest.approx(corr[k], abs=0.1)
    assert np.allclose(model.transition.sum(axis=1), 1.0)
    described = model.describe(["A", "B"])
    assert described["regimes"][0]["label"] == "calm"
    assert described["regimes"][1]["label"] == "turbulent"
    assert np.array(described["transition_matrix"]) == pytest.approx(model.transition)
    assert sum(described["stationary"]) == pytest.approx(1.0)
    assert described["converged"] and described["iterations"] >= 1
    assert "trailing mean" in described["initialisation"]


def test_regime_paths_follow_the_transition_matrix():
    model = mcmodels.RegimeSwitching(
        transition=np.array([[0.9, 0.1], [0.3, 0.7]]),
        means=[np.zeros(1), np.zeros(1)],
        covariances=[np.eye(1) * 1e-4, np.eye(1) * 1e-2],
        start=np.array([0.75, 0.25]),
    )
    sampler = model.sampler(20_000)
    rng = np.random.default_rng(3)
    for _ in range(200):
        sampler(rng)
    # Stationary distribution of [[0.9, 0.1], [0.3, 0.7]] is (0.75, 0.25).
    assert np.mean(sampler.state) == pytest.approx(0.25, abs=0.015)


# ---------------------------------------------------------------- jump diffusion


def test_jump_diffusion_matches_its_closed_form_moments():
    # Merton (1976), one period: r = mu + sigma z + sum_(k <= N) Y_k, N ~ Poisson(lambda),
    # Y ~ N(mu_J, sigma_J^2). E r = mu + lambda mu_J; Var r = sigma^2 + lambda (sigma_J^2 + mu_J^2);
    # third central moment lambda (mu_J^3 + 3 mu_J sigma_J^2).
    mu, sigma, lam, mu_j, sigma_j = 0.0004, 0.01, 0.05, -0.03, 0.02
    model = mcmodels.JumpDiffusion(
        mu=np.array([mu]),
        covariance=np.array([[sigma**2]]),
        intensity=np.array([lam]),
        jump_mean=np.array([mu_j]),
        jump_std=np.array([sigma_j]),
    )
    r = mcmodels.draw(model, 200_000, 1, seed=5)[0, :, 0]
    mean = mu + lam * mu_j
    variance = sigma**2 + lam * (sigma_j**2 + mu_j**2)
    third = lam * (mu_j**3 + 3 * mu_j * sigma_j**2)
    assert r.mean() == pytest.approx(mean, abs=4 * math.sqrt(variance / r.size))
    assert r.var() == pytest.approx(variance, rel=0.03)
    assert np.mean((r - r.mean()) ** 3) == pytest.approx(third, rel=0.1)
    described = model.describe(["X"])
    (row,) = described["positions"]
    assert row["implied_mean"] == pytest.approx(mean)
    assert row["implied_variance"] == pytest.approx(variance)


def test_the_threshold_estimator_recovers_known_jumps():
    rng = np.random.default_rng(31)
    periods, lam, mu_j, sigma_j, sigma = 5000, 0.02, -0.05, 0.01, 0.005
    counts = rng.poisson(lam, periods)
    jumps = counts * mu_j + np.sqrt(counts) * sigma_j * rng.standard_normal(periods)
    x = 0.0002 + sigma * rng.standard_normal(periods) + jumps
    model = mcmodels.fit("jump_diffusion", x[:, None], ["X"], jump_threshold=4.0)
    (row,) = model.describe(["X"])["positions"]
    assert row["intensity"] == pytest.approx(lam, rel=0.25)
    assert row["jump_mean"] == pytest.approx(mu_j, abs=0.004)
    # The flagged returns carry the diffusion's own noise too: sigma_J is a little high.
    assert row["jump_std"] == pytest.approx(sigma_j, abs=0.003)
    assert math.sqrt(model.covariance[0, 0]) == pytest.approx(sigma, rel=0.1)
    assert row["jumps_detected"] == int(round(row["intensity"] * periods))


def test_no_jump_above_the_threshold_is_an_estimate_of_zero_intensity():
    x = np.random.default_rng(4).normal(0, 0.01, (600, 1))
    model = mcmodels.fit("jump_diffusion", x, ["X"], jump_threshold=6.0)
    (row,) = model.describe(["X"])["positions"]
    assert row["jumps_detected"] == 0 and row["intensity"] == 0.0
    assert row["jump_mean"] is None and row["jump_std"] is None


# ---------------------------------------------------------------- copulas


@pytest.mark.parametrize("family", ["gaussian", "t"])
def test_copula_kendalls_tau_is_two_over_pi_arcsin_rho(family):
    # For an elliptical copula, tau = (2 / pi) arcsin(rho) (Lindskog, McNeil and
    # Schmock, 2001).
    rho = np.array([[1.0, 0.5, -0.3], [0.5, 1.0, 0.2], [-0.3, 0.2, 1.0]])
    history = np.sort(np.random.default_rng(1).normal(size=(300, 3)), axis=0)
    model = mcmodels.Copula(family=family, correlation=rho, nu=4.0, history=history)
    u = model.uniforms(np.random.default_rng(9), 20_000)
    assert u.min() > 0 and u.max() < 1
    for i, j in ((0, 1), (0, 2), (1, 2)):
        tau = stats.kendalltau(u[:, i], u[:, j]).statistic
        assert tau == pytest.approx(2 / math.pi * math.asin(rho[i, j]), abs=0.015)


def t_copula_sample(periods, rho, nu, seed):
    rng = np.random.default_rng(seed)
    d = rho.shape[0]
    z = rng.standard_normal((periods, d)) @ np.linalg.cholesky(rho).T
    w = rng.chisquare(nu, periods)
    u = stats.t.cdf(z * np.sqrt(nu / w)[:, None], nu)
    # Arbitrary marginals: the copula fit sees ranks only.
    return np.column_stack([stats.expon.ppf(u[:, 0]), stats.norm.ppf(u[:, 1]) * 0.02, u[:, 2]])


def test_t_copula_recovers_its_degrees_of_freedom_and_correlation():
    rho = np.array([[1.0, 0.5, 0.5], [0.5, 1.0, 0.5], [0.5, 0.5, 1.0]])
    data = t_copula_sample(2000, rho, 5.0, seed=17)
    model = mcmodels.fit("t_copula", data, ["A", "B", "C"])
    assert 3.5 <= model.nu <= 8.0
    assert model.correlation == pytest.approx(rho, abs=0.06)
    described = model.describe(["A", "B", "C"])
    assert described["family"] == "t" and described["nu"] == pytest.approx(model.nu)
    assert described["nu_bounds"] == list(mcmodels.NU_BOUNDS)
    # The Gaussian copula fits the same correlation by the same inversion.
    gaussian = mcmodels.fit("gaussian_copula", data, ["A", "B", "C"])
    assert gaussian.correlation == pytest.approx(model.correlation)
    assert gaussian.nu is None


def test_copula_draws_only_historical_values_per_position():
    history = sample_history(periods=200, assets=3)
    model = mcmodels.fit("gaussian_copula", history, ["A", "B", "C"])
    draws = mcmodels.draw(model, 500, 2, seed=1)
    for j in range(3):
        assert set(np.round(draws[:, :, j].ravel(), 14)) <= set(np.round(history[:, j], 14))


# ---------------------------------------------------------------- the Monte Carlo run


@pytest.mark.parametrize("model", ADVANCED)
def test_every_advanced_model_is_reproducible_and_reports_its_fit(model):
    history = sample_history()
    w = [0.4, 0.3, -0.1, 0.2]
    config = montecarlo.MonteCarloConfig(model=model, simulations=1000, ci_resamples=20)
    names = ["A", "B", "C", "D"]
    first = montecarlo.run(history, w, 1e6, config, [0.95], 5, seed=42, names=names)
    again = montecarlo.run(history, w, 1e6, config, [0.95], 5, seed=42, names=names)
    assert json.dumps(first, sort_keys=True) == json.dumps(again, sort_keys=True)
    other = montecarlo.run(history, w, 1e6, config, [0.95], 5, seed=43, names=names)
    assert other["risk"][0]["var"] != first["risk"][0]["var"]
    assert other["fit"] == first["fit"]  # the fit does not depend on the seed
    fit = first["fit"]
    assert fit["model"] == model
    assert fit["estimator"] and fit["assumptions"] and fit["limitations"]
    assert fit["references"]
    assert fit["observations"] == 500
    for key in ("loss_probability", "ruin_probability"):
        assert 0 <= first[key] <= 1
    assert first["drawdown"]["quantiles"] and first["risk"][0]["var_interval"]
    assert sum(first["returns"]["histogram"]["counts"]) == 1000


def test_the_historical_models_report_no_fit():
    history = sample_history()
    config = montecarlo.MonteCarloConfig(simulations=200, ci_resamples=0)
    assert "fit" not in montecarlo.run(history, [0.25] * 4, 1.0, config, [0.95], 1, seed=1)


@pytest.mark.parametrize("model", ADVANCED)
def test_too_short_a_history_is_refused(model):
    history = sample_history(periods=mcmodels.MIN_OBSERVATIONS[model] - 1)
    config = montecarlo.MonteCarloConfig(model=model, simulations=200)
    with pytest.raises(ValueError, match="at least"):
        montecarlo.run(history, [0.25] * 4, 1.0, config, [0.95], 1, seed=1)


@pytest.mark.parametrize("model", ADVANCED)
def test_a_constant_position_is_refused(model):
    history = sample_history()
    history[:, 2] = 0.001
    config = montecarlo.MonteCarloConfig(model=model, simulations=200)
    with pytest.raises(ValueError, match="C"):
        montecarlo.run(history, [0.25] * 4, 1.0, config, [0.95], 1, seed=1, names=list("ABCD"))


def test_a_copula_needs_two_positions():
    config = montecarlo.MonteCarloConfig(model="t_copula", simulations=200)
    with pytest.raises(ValueError, match="two positions"):
        montecarlo.run(sample_history(assets=1), [1.0], 1.0, config, [0.95], 1, seed=1)


def test_failure_to_converge_is_refused_never_replaced(monkeypatch):
    history = sample_history()
    monkeypatch.setattr(mcmodels, "EM_MAX_ITERATIONS", 2)
    config = montecarlo.MonteCarloConfig(model="regime_switching", simulations=200)
    with pytest.raises(ValueError, match="did not converge"):
        montecarlo.run(history, [0.25] * 4, 1.0, config, [0.95], 1, seed=1)
    monkeypatch.setattr(mcmodels, "GARCH_MAX_ITERATIONS", 1)
    config = montecarlo.MonteCarloConfig(model="garch", simulations=200)
    with pytest.raises(ValueError, match="did not converge"):
        montecarlo.run(history, [0.25] * 4, 1.0, config, [0.95], 1, seed=1)


def test_the_jump_threshold_is_bounded_and_belongs_to_the_jump_model():
    montecarlo.MonteCarloConfig(model="jump_diffusion", jump_threshold=3.0)
    with pytest.raises(ValidationError, match="jump-diffusion"):
        montecarlo.MonteCarloConfig(model="garch", jump_threshold=3.0)
    for bad in (1.0, 20.0, float("nan")):
        with pytest.raises(ValidationError):
            montecarlo.MonteCarloConfig(model="jump_diffusion", jump_threshold=bad)
    # A lower threshold flags more jumps.
    history = sample_history()
    low = montecarlo.MonteCarloConfig(model="jump_diffusion", jump_threshold=2.5, simulations=200)
    high = montecarlo.MonteCarloConfig(model="jump_diffusion", jump_threshold=6.0, simulations=200)
    found = [
        sum(
            row["jumps_detected"]
            for row in montecarlo.run(history, [0.25] * 4, 1.0, c, [0.95], 1, seed=1)["fit"][
                "parameters"
            ]["positions"]
        )
        for c in (low, high)
    ]
    assert found[0] > found[1]


def test_the_correlation_override_reaches_the_advanced_models():
    history = sample_history()
    for model in ADVANCED:
        sample = montecarlo.MonteCarloConfig(model=model, simulations=500, ci_resamples=0)
        stressed = sample.model_copy(update={"correlation": 0.9})
        a = montecarlo.run(history, [0.25] * 4, 1.0, sample, [0.99], 3, seed=2)
        b = montecarlo.run(history, [0.25] * 4, 1.0, stressed, [0.99], 3, seed=2)
        assert b["correlation"] == 0.9
        assert b["risk"][0]["var"] > a["risk"][0]["var"], model


# ---------------------------------------------------------------- reports through the API


def _history_portfolio(periods: int) -> dict:
    data = sample_history(periods=periods, assets=2)
    return {
        "name": "Two assets",
        "base_currency": "USD",
        "cash": 0,
        "positions": [
            {"id": "AAA", "asset_class": "equity", "quantity": 100, "price": 50},
            {"id": "BBB", "asset_class": "equity", "quantity": 50, "price": 40},
        ],
        "history": {"returns": {"AAA": data[:, 0].tolist(), "BBB": data[:, 1].tolist()}},
    }


def test_an_advanced_model_report_records_its_fit_in_the_methodology(client):
    held = ok(client.post(f"{RISK}/portfolios", json=_history_portfolio(400)), 201)
    body = {
        "portfolio_id": held["id"],
        "config": {
            "methods": ["parametric", "monte_carlo"],
            "monte_carlo": {"model": "garch", "simulations": 500, "ci_resamples": 0},
        },
    }
    made = ok(client.post(f"{RISK}/reports", json=body), 201)
    mc = made["results"]["monte_carlo"]
    assert mc["model"] == "garch"
    names = [row["position"] for row in mc["fit"]["parameters"]["positions"]]
    assert names == ["AAA", "BBB"]
    stated = made["methodology"]["monte_carlo"]
    assert stated["fit"] == mc["fit"]
    assert "GARCH(1,1)" in made["methodology"]["methods"]["monte_carlo"]
    again = ok(client.post(f"{RISK}/reports", json=body), 201)
    assert again["results"] == made["results"]
    assert again["config_sha256"] == made["config_sha256"]
    # The stored configuration leaves out an unset jump threshold.
    assert "jump_threshold" not in made["config"]["monte_carlo"]


def test_degenerate_inputs_get_a_clear_422(client):
    held = ok(client.post(f"{RISK}/portfolios", json=_history_portfolio(120)), 201)
    for model in ("garch", "regime_switching", "jump_diffusion"):
        response = client.post(
            f"{RISK}/reports",
            json={
                "portfolio_id": held["id"],
                "config": {"monte_carlo": {"model": model, "simulations": 200}},
            },
        )
        assert response.status_code == 422, model
        assert "at least" in response.json()["detail"]


def test_default_and_historical_configurations_keep_their_digest():
    assert provenance.digest(report.dump(report.RiskConfig())) == M11_DEFAULT_CONFIG_SHA256
    dumped = report.dump(
        report.RiskConfig.model_validate({"monte_carlo": {"model": "jump_diffusion"}})
    )
    assert "jump_threshold" not in dumped["monte_carlo"]
    with_threshold = report.dump(
        report.RiskConfig.model_validate(
            {"monte_carlo": {"model": "jump_diffusion", "jump_threshold": 3.5}}
        )
    )
    assert with_threshold["monte_carlo"]["jump_threshold"] == 3.5


# ---------------------------------------------------------------- simplified FVA


def test_fva_matches_a_hand_computed_case():
    # EE = 100, 80, 50 and ENE = 20, 30, 10 at t = 1, 2, 3 years (dt = 1),
    # s_f = 100 bp, r = 3 %: FCA = 0.01 (100 e^-0.03 + 80 e^-0.06 + 50 e^-0.09)
    #   = 0.01 (97.0446 + 75.3412 + 45.6966) = 2.180823;
    # FBA = 0.01 (20 e^-0.03 + 30 e^-0.06 + 10 e^-0.09) = 0.01 (19.4089 + 28.2529 + 9.1393)
    #   = 0.568012; FVA = FBA - FCA = -1.612811.
    found = counterparty.fva(
        [1.0, 2.0, 3.0], [100.0, 80.0, 50.0], [20.0, 30.0, 10.0], 0.01, 0.03, 1.0
    )
    fca = 0.01 * (100 * math.exp(-0.03) + 80 * math.exp(-0.06) + 50 * math.exp(-0.09))
    fba = 0.01 * (20 * math.exp(-0.03) + 30 * math.exp(-0.06) + 10 * math.exp(-0.09))
    assert found["fca"] == pytest.approx(fca, rel=1e-12)
    assert found["fba"] == pytest.approx(fba, rel=1e-12)
    assert found["fva"] == pytest.approx(fba - fca, rel=1e-12)
    assert found["fca"] == pytest.approx(2.180823, abs=1e-6)
    assert found["fba"] == pytest.approx(0.568012, abs=1e-6)
    assert found["fva"] == pytest.approx(-1.612811, abs=1e-6)
    assert [row["df"] for row in found["terms"]] == pytest.approx(
        [math.exp(-0.03), math.exp(-0.06), math.exp(-0.09)]
    )


def test_expected_negative_exposure_matches_its_closed_form():
    # NE(t) = max(-(V + sigma W(t)), 0): ENE = sigma sqrt(t) phi(d) - V Phi(-d), d = V / (sigma sqrt(t)).
    sigma, value = 1_000_000.0, 200_000.0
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
            "funding": {"spread_bps": 50},
        }
    )
    section = counterparty.analyse(config, seed=11)
    (party,) = section["counterparties"]
    for point in party["profile"]:
        scale = sigma * math.sqrt(point["time"])
        d = value / scale
        assert point["ene"] == pytest.approx(scale * norm.pdf(d) - value * norm.cdf(-d), rel=0.05)
    terms = party["fva"]["terms"]
    by_hand = 0.005 * sum(t["ee"] * 0.25 * t["df"] for t in terms)
    assert party["fva"]["fca"] == pytest.approx(by_hand, rel=1e-12)
    assert party["fva"]["fva"] == pytest.approx(party["fva"]["fba"] - party["fva"]["fca"])


def test_the_counterparty_section_shows_fva_beside_cva_only_when_asked():
    plain = counterparty.analyse(counterparty.CounterpartyConfig(fixture=True, simulations=300), 5)
    assert plain["fva"]["status"] == "not requested"
    assert "fva" not in plain["totals"]
    assert all("fva" not in row for row in plain["counterparties"])
    funded = counterparty.analyse(
        counterparty.CounterpartyConfig(fixture=True, simulations=300, funding={"spread_bps": 80}),
        5,
    )
    # The same paths: funding adds figures and changes none.
    assert funded["totals"]["cva"] == plain["totals"]["cva"]
    assert funded["totals"]["epe"] == plain["totals"]["epe"]
    fva = funded["fva"]
    assert fva["status"] == "computed" and "Simplified educational model" in fva["model"]
    assert "not a production" in fva["model"]
    assert fva["spread_bps"] == 80
    totals = funded["totals"]
    assert totals["fca"] >= 0 and totals["fba"] >= 0
    assert totals["fva"] == pytest.approx(totals["fba"] - totals["fca"])
    assert totals["fva"] == pytest.approx(sum(r["fva"]["fva"] for r in funded["counterparties"]))
    assert "FVA" in funded["methodology"]["fva"]


def test_an_unset_funding_spread_keeps_the_counterparty_digest():
    plain = report.RiskConfig.model_validate({"counterparty": {"fixture": True}})
    assert "funding" not in report.dump(plain)["counterparty"]
    with pytest.raises(ValidationError):
        counterparty.CounterpartyConfig(fixture=True, funding={"spread_bps": -1})


def test_fva_reaches_the_report_and_its_headline(client):
    fixture = ok(client.post(f"{RISK}/portfolios/fixture"), 201)
    made = ok(
        client.post(
            f"{RISK}/reports",
            json={
                "portfolio_id": fixture["id"],
                "config": {
                    "methods": ["parametric"],
                    "counterparty": {
                        "fixture": True,
                        "simulations": 300,
                        "funding": {"spread_bps": 60},
                    },
                },
            },
        ),
        201,
    )
    assert made["results"]["counterparty"]["fva"]["status"] == "computed"
    listed = ok(client.get(f"{RISK}/reports", params={"portfolio_id": fixture["id"]}))
    (row,) = [r for r in listed["reports"] if r["id"] == made["id"]]
    assert row["headline"]["counterparty.fva"] == pytest.approx(
        made["results"]["counterparty"]["totals"]["fva"]
    )
