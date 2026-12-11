"""The risk report: its configuration, and every section assembled from the inputs.

`assemble` is a pure function of (portfolio, scenario, configuration, input labels):
the same inputs and seed give the same results, which is what makes a stored report
reproducible. Every report says its results are simulated or hypothetical, never
actual performance (PRD 12.3), and carries its methodology and limitations.
"""

from __future__ import annotations

import math
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from quanta.domain.research.metrics import PERIODS, RISK_FREE, finite
from quanta.domain.risk import (
    counterparty,
    factors,
    liquidity,
    mcmodels,
    montecarlo,
    performance,
    portfolio,
    scenarios,
    tail,
)
from quanta.domain.risk.counterparty import CounterpartyConfig
from quanta.domain.risk.factors import FactorConfig
from quanta.domain.risk.liquidity import LiquidityConfig

# m22: a scenario now also drives the Monte Carlo and counterparty sections.
ENGINE = "quanta-risk/m22"
# The M12 sections. Each is computed only when the configuration has it, and is left
# out of the stored configuration when absent, so an M11 configuration keeps its digest.
SECTIONS = ("factors", "liquidity", "counterparty")
# Settings added after M12, left out of the stored configuration while unset so that
# an older configuration keeps its digest.
OPTIONAL = {
    "monte_carlo": ("jump_threshold",),
    "counterparty": ("funding",),
    "liquidity": ("commission_bps",),
}
METHODS = ("historical", "parametric", "cornish_fisher", "student_t", "monte_carlo")
NATURE = "simulated_hypothetical"
DISCLAIMER = (
    "Simulated and hypothetical results, computed from the stated inputs and models. "
    "They are not actual performance, not a forecast and not investment advice."
)
NO_HISTORY = "The portfolio has no return history, so this needs data it does not have."
CONVENTIONS = {
    "returns": "Simple returns on NAV per period; 252 periods a year.",
    "loss": "Loss L = -r, as a fraction of NAV; amounts are fractions times NAV.",
    "var_es": (
        "VaR and ES are positive when they are losses, at confidence alpha over the "
        "horizon, and are never clipped at zero: a negative VaR is a gain at that quantile."
    ),
    "drawdown": "Drawdowns are positive depths below the running peak.",
    "horizon": (
        "Parametric methods scale the mean by h and the volatility by sqrt(h) (i.i.d. "
        "returns, constant weights, linear positions). Historical VaR uses overlapping "
        "h-period compounded returns and Monte Carlo simulates h periods: neither scales."
    ),
    "weights": "w_i = MV_i / NAV; sum(w) = net exposure / NAV; leverage = gross / NAV.",
    "risk_free": f"{RISK_FREE:.0%} a year, compounded daily, as in the research platform.",
}
LIMITATIONS = (
    "Results are simulated or hypothetical and describe models of the inputs, never actual "
    "investment performance.",
    "Parameters (means, covariances, moments) are estimated from the stated return history "
    "and carry estimation error; only the Monte Carlo VaR and ES report an interval.",
    "Weights are held constant over the horizon (rebalanced each period); cash and "
    "borrowing earn nothing; there are no transaction or financing costs.",
    "No position is an option or other non-linear instrument; scenario repricing uses "
    "first-order sensitivities (and convexity for rates).",
    "The factor, liquidity and counterparty sections (milestone M12) are computed only "
    "when the configuration requests them; they use simplified, labelled educational "
    "models whose own assumptions and limitations each section states.",
    "Historical stress scenarios are not available: they need validated historical data.",
)


class Limits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    loss: float | None = Field(None, gt=0, le=1, allow_inf_nan=False)
    drawdown: float | None = Field(None, gt=0, le=1, allow_inf_nan=False)


class RiskConfig(BaseModel):
    """Everything a report's numbers depend on besides its inputs, the seed included."""

    model_config = ConfigDict(extra="forbid")

    confidence: list[float] = Field(
        default_factory=lambda: [0.95, 0.99], min_length=1, max_length=5
    )
    horizon_days: int = Field(1, ge=1, le=montecarlo.MAX_HORIZON)
    methods: list[
        Literal["historical", "parametric", "cornish_fisher", "student_t", "monte_carlo"]
    ] = Field(default_factory=lambda: list(METHODS), min_length=1, max_length=len(METHODS))
    dof: float = Field(5.0, gt=2, le=100, allow_inf_nan=False)
    monte_carlo: montecarlo.MonteCarloConfig = Field(default_factory=montecarlo.MonteCarloConfig)
    limits: Limits = Field(default_factory=Limits)
    seed: int = Field(7, ge=0, le=2**32 - 1)
    factors: FactorConfig | None = None
    liquidity: LiquidityConfig | None = None
    counterparty: CounterpartyConfig | None = None

    @model_validator(mode="after")
    def canonical(self):
        for alpha in self.confidence:
            if not (0.8 <= alpha <= 0.999 and math.isfinite(alpha)):
                raise ValueError("Each confidence level must be between 0.8 and 0.999.")
        if len(set(self.confidence)) != len(self.confidence):
            raise ValueError("Confidence levels must be distinct.")
        if len(set(self.methods)) != len(self.methods):
            raise ValueError("Methods must be distinct.")
        self.confidence = sorted(self.confidence)
        self.methods = [m for m in METHODS if m in self.methods]
        return self


def dump(config: RiskConfig) -> dict:
    """The stored configuration: defaults applied, absent M12 sections left out, and a
    liquidity section without a simulation stored as it was before one could feed it,
    so their digests do not change. So are an unset jump threshold and funding spread."""
    dumped = config.model_dump(mode="json")
    for name in SECTIONS:
        if dumped.get(name) is None:
            dumped.pop(name, None)
    if "liquidity" in dumped and dumped["liquidity"].get("simulation") is None:
        dumped["liquidity"].pop("simulation", None)
    for section, keys in OPTIONAL.items():
        for key in keys:
            if section in dumped and dumped[section].get(key) is None:
                dumped[section].pop(key, None)
    return dumped


def clean(value):
    """JSON-safe: numpy scalars to Python, non-finite floats to None."""
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, np.ndarray):
        return [clean(v) for v in value.tolist()]
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return finite(value)
    return value


def _row(alpha: float, var: float, es: float, nav: float, **extra) -> dict:
    return {
        "confidence": alpha,
        "var": var,
        "es": es,
        "var_amount": var * nav,
        "es_amount": es * nav,
        **extra,
    }


def _performance(book: dict, history: np.ndarray, returns: np.ndarray) -> dict:
    positions = []
    for i, p in enumerate(book["positions"]):
        direction = 1.0 if p["market_value"] >= 0 else -1.0
        positions.append(
            {
                "id": p["id"],
                "direction": "long" if direction > 0 else "short",
                **performance.summary(direction * history[:, i]),
            }
        )
    return {
        "status": "computed",
        "portfolio": performance.summary(returns),
        "positions": positions,
        "note": (
            "Positions are measured standalone, on their own return series signed by "
            "direction, as if each were held alone at constant size."
        ),
    }


def _value_at_risk(book, history, returns, config: RiskConfig, warnings: list) -> dict:
    nav, h, alphas = book["nav"], config.horizon_days, config.confidence
    w = portfolio.weights(book)
    m = tail.moments(returns)
    out = {"horizon": h, "methods": {}}
    for alpha in alphas:
        if len(returns) * (1 - alpha) < 1:
            warnings.append(
                f"At {alpha:.1%} the {len(returns)}-period history holds fewer than one loss "
                "beyond the VaR: the historical VaR is its worst loss."
            )
    if "historical" in config.methods:
        sample = tail.horizon_returns(returns, h)
        found = tail.historical_many(sample, alphas)
        standalone = {
            str(alpha): [
                {
                    "id": p["id"],
                    **tail.historical(tail.horizon_returns(w[i] * history[:, i], h), alpha),
                }
                for i, p in enumerate(book["positions"])
            ]
            for alpha in alphas
        }
        out["methods"]["historical"] = {
            "status": "computed",
            "sample": len(sample),
            "windows": "overlapping" if h > 1 else "single periods",
            "risk": [
                _row(a, found[a]["var"], found[a]["es"], nav, tail_count=found[a]["tail_count"])
                for a in alphas
            ],
            "standalone": standalone,
        }
        if h > 1:
            warnings.append(
                "Historical VaR over several periods uses overlapping windows, which are "
                "serially dependent: its sample is smaller than it looks."
            )
    if "parametric" in config.methods:
        mu = history.mean(axis=0)
        cov = np.atleast_2d(np.cov(history, rowvar=False, ddof=1))
        rows, parts = [], {}
        for alpha in alphas:
            found = tail.normal(m["mean"], m["std"], alpha, h)
            rows.append(_row(alpha, found["var"], found["es"], nav, z=found["z"]))
            split = tail.components(w, mu, cov, alpha, h)
            var_total = found["var"]
            parts[str(alpha)] = [
                {
                    "id": p["id"],
                    "weight": w[i],
                    "marginal_var": split["marginal_var"][i],
                    "component_var": split["component_var"][i],
                    "component_es": split["component_es"][i],
                    "component_var_amount": split["component_var"][i] * nav,
                    "component_es_amount": split["component_es"][i] * nav,
                    "share_of_var": split["component_var"][i] / var_total if var_total else None,
                }
                for i, p in enumerate(book["positions"])
            ]
        out["methods"]["parametric"] = {
            "status": "computed",
            "mean": m["mean"],
            "std": m["std"],
            "risk": rows,
            "components": parts,
        }
    if "cornish_fisher" in config.methods:
        rows = []
        for alpha in alphas:
            found = tail.cornish_fisher(
                m["mean"], m["std"], m["skew"], m["excess_kurtosis"], alpha, h
            )
            rows.append(_row(alpha, found["var"], found["es"], nav, valid=found["valid"]))
            if not found["valid"]:
                warnings.append(f"Cornish-Fisher at {alpha:.1%}: {found['note']}")
        out["methods"]["cornish_fisher"] = {
            "status": "computed",
            "return_skew": m["skew"],
            "loss_skew": -m["skew"],
            "excess_kurtosis": m["excess_kurtosis"],
            "risk": rows,
        }
    if "student_t" in config.methods:
        rows = []
        for alpha in alphas:
            found = tail.student_t(m["mean"], m["std"], config.dof, alpha, h)
            rows.append(_row(alpha, found["var"], found["es"], nav))
        out["methods"]["student_t"] = {"status": "computed", "dof": config.dof, "risk": rows}
    return out


def _scenario(
    book: dict, history, scenario: dict, config: RiskConfig, liquidity_applied: bool = False
) -> dict:
    applied = scenarios.apply(book, scenario)
    stressed = None
    shocks = scenario["shocks"]
    if history is not None and (
        shocks.get("volatility") is not None or shocks.get("correlation") is not None
    ):
        stressed = scenarios.stressed_var(
            portfolio.weights(book),
            history,
            shocks,
            config.confidence,
            config.horizon_days,
            book["nav"],
        )
    not_modelled = scenario.get("not_modelled") or scenarios.not_modelled(
        shocks, scenario.get("constraints") or {}
    )
    notes = []
    if shocks.get("volatility") is not None:
        notes.append(scenarios.VOLATILITY_NOTE)
    if shocks.get("correlation") is not None:
        notes.append(scenarios.CORRELATION_NOTE)
    if stressed is None and notes:
        notes.append("The stressed VaR needs a return history, which this portfolio lacks.")
    return {
        "id": scenario.get("id"),
        "name": scenario["name"],
        "kind": scenario["kind"],
        "nature": "hypothetical",
        "source": scenario["source"],
        "shocks": shocks,
        "units": scenario.get("units") or {k: scenarios.UNITS[k] for k in shocks},
        "constraints": scenario.get("constraints") or {},
        "dependencies": scenario.get("dependencies") or [],
        "author_methodology": scenario.get("methodology") or "",
        "author_limitations": scenario.get("limitations") or [],
        **applied,
        "stressed_var": stressed,
        "not_modelled": [] if liquidity_applied else not_modelled,
        "liquidity": (
            [{**item, "reason": scenarios.LIQUIDITY_APPLIED} for item in not_modelled]
            if liquidity_applied
            else []
        ),
        "notes": notes,
        "valuation": (
            "Instantaneous repricing at the stated market values through each position's "
            "sensitivities; local factor terms add up, and the currency shock compounds "
            "with them: r = (1 + r_local)(1 + r_fx) - 1."
        ),
        "dependency_handling": (
            "Shocks are applied simultaneously as given; M11 never derives one shock from "
            "another. Stated dependencies are recorded, not applied."
        ),
    }


def assemble(
    book: dict,
    scenario: dict | None,
    config: RiskConfig,
    inputs: dict,
    simulated: dict | None = None,
) -> dict:
    """Every section of a report. `inputs` carries the portfolio's `synthetic` and `label`;
    `simulated`, the snapshots read from the simulation the liquidity section names
    (`liquidity.simulated_inputs` and its record), so this stays a pure function."""
    if config.monte_carlo.correlation is not None:
        # Refused for any report, so no stored configuration claims an impossible rho.
        montecarlo.check_correlation(config.monte_carlo.correlation, len(book["positions"]))
    history = portfolio.matrix(book)
    returns = portfolio.portfolio_returns(book)
    if history is not None and "monte_carlo" in config.methods:
        # Refuse an oversized simulation before computing anything else.
        montecarlo.check_size(config.monte_carlo.simulations, config.horizon_days, history.shape[1])
    warnings: list[str] = []
    positions = [
        {
            key: p[key]
            for key in (
                "id",
                "name",
                "asset_class",
                "currency",
                "market_value",
                "weight",
                "sensitivities",
                "defaulted",
            )
        }
        for p in book["positions"]
    ]
    results = {
        "nature": NATURE,
        "disclaimer": DISCLAIMER,
        "synthetic": inputs["synthetic"],
        "label": inputs["label"],
        "conventions": CONVENTIONS,
        "portfolio": {
            "nav": book["nav"],
            "base_currency": book["base_currency"],
            "exposures": portfolio.exposures(book),
            "concentration": portfolio.concentration(book),
            "positions": positions,
            "history_periods": None if history is None else int(history.shape[0]),
        },
    }
    unavailable = {"status": "unavailable", "reason": NO_HISTORY}
    if history is None:
        results["performance"] = unavailable
        results["var"] = {
            "horizon": config.horizon_days,
            "methods": {m: unavailable for m in config.methods if m != "monte_carlo"},
        }
    else:
        results["performance"] = _performance(book, history, returns)
        results["var"] = _value_at_risk(book, history, returns, config, warnings)
    if "monte_carlo" not in config.methods:
        results["monte_carlo"] = {"status": "not requested"}
    elif history is None:
        results["monte_carlo"] = unavailable
    else:
        results["monte_carlo"] = {
            "status": "computed",
            **montecarlo.run(
                history,
                portfolio.weights(book),
                book["nav"],
                config.monte_carlo,
                config.confidence,
                config.horizon_days,
                config.seed,
                config.dof,
                config.limits.model_dump(),
                [p["id"] for p in book["positions"]],
            ),
        }
    _sections(results, book, history, scenario, config, warnings, simulated)
    results["warnings"] = warnings
    return clean(results)


def _var_rows(results: dict) -> dict:
    """Each computed VaR method's rows (confidence, var_amount), Monte Carlo included."""
    rows = {
        method: entry["risk"]
        for method, entry in results["var"]["methods"].items()
        if entry.get("status") == "computed"
    }
    if results["monte_carlo"].get("status") == "computed":
        rows["monte_carlo"] = results["monte_carlo"]["risk"]
    return rows


def _sections(
    results, book, history, scenario, config: RiskConfig, warnings, simulated=None
) -> None:
    """The scenario and the M12 sections: factors, liquidity, counterparty."""
    not_requested = {"status": "not requested"}
    unavailable = {"status": "unavailable", "reason": NO_HISTORY}
    if config.factors is None:
        results["factors"] = not_requested
    elif history is None:
        results["factors"] = unavailable
    else:
        results["factors"] = factors.analyse(book, history, config.factors, warnings)
    applied = False
    if config.liquidity is None:
        results["liquidity"] = not_requested
    else:
        results["liquidity"] = liquidity.analyse(
            book,
            history,
            config.liquidity,
            _var_rows(results),
            config.confidence,
            config.horizon_days,
            scenario,
            warnings,
            simulated,
        )
        applied = results["liquidity"]["stressed"] is not None
    results["scenario"] = (
        None if scenario is None else _scenario(book, history, scenario, config, applied)
    )
    if config.counterparty is None:
        results["counterparty"] = not_requested
    else:
        results["counterparty"] = counterparty.analyse(config.counterparty, config.seed)
        if scenario is not None:
            results["counterparty"]["scenario"] = counterparty.under_scenario(
                config.counterparty, scenario, config.seed, results["counterparty"]
            )
    if scenario is not None:
        results["scenario"]["monte_carlo"] = _scenario_monte_carlo(
            book, history, scenario, config, results
        )


SCENARIO_MC = (
    "The scenario's volatility shock m scales every simulated return's deviation from "
    "the sample mean, r' = mu + m (r - mu), before the model is estimated, which "
    "multiplies the covariance by m^2; its correlation shock is the Monte Carlo "
    "correlation override (parametric and fitted models only). The same seed and paths "
    "are used. `with_shock` adds the instantaneous scenario loss to every path's loss: "
    "the horizon returns then act on the pre-shock weights, a first-order approximation."
)


def _scenario_monte_carlo(book, history, scenario, config: RiskConfig, results) -> dict:
    """Monte Carlo VaR and ES under the scenario, beside the base run (`SCENARIO_MC`)."""
    if "monte_carlo" not in config.methods:
        return {"status": "not requested"}
    if history is None:
        return {"status": "unavailable", "reason": NO_HISTORY}
    shocks = scenario["shocks"]
    mc = config.monte_carlo
    applied, not_applied = {}, []
    data = np.asarray(history, dtype=float)
    multiplier = shocks.get("volatility")
    if multiplier is not None:
        mean = data.mean(axis=0)
        data = mean + multiplier * (data - mean)
        applied["volatility"] = multiplier
    rho = shocks.get("correlation")
    if rho is not None:
        if mc.model in montecarlo.CORRELATED_MODELS:
            mc = mc.model_copy(update={"correlation": rho})
            applied["correlation"] = rho
        else:
            not_applied.append(
                {
                    "shock": "correlation",
                    "reason": f"The {mc.model} model resamples whole rows: no override applies.",
                }
            )
    instantaneous = results["scenario"]["loss"] / book["nav"]
    try:
        run = montecarlo.run(
            data,
            portfolio.weights(book),
            book["nav"],
            mc,
            config.confidence,
            config.horizon_days,
            config.seed,
            config.dof,
            config.limits.model_dump(),
            [p["id"] for p in book["positions"]],
        )
    except ValueError as exc:
        return {"status": "unavailable", "reason": str(exc)}
    base = {row["confidence"]: row for row in (results.get("monte_carlo") or {}).get("risk") or []}
    rows = []
    for row in run["risk"]:
        before = base.get(row["confidence"]) or {}
        rows.append(
            {
                "confidence": row["confidence"],
                "var": row["var"],
                "es": row["es"],
                "base_var": before.get("var"),
                "base_es": before.get("es"),
                "var_with_shock": row["var"] + instantaneous,
                "es_with_shock": row["es"] + instantaneous,
                "var_amount_with_shock": (row["var"] + instantaneous) * book["nav"],
            }
        )
    return {
        "status": "computed",
        "model": mc.model,
        "applied": applied,
        "not_applied": not_applied,
        "instantaneous_loss": instantaneous,
        "risk": rows,
        "method": SCENARIO_MC,
    }


def _monte_carlo_model(mc: montecarlo.MonteCarloConfig) -> str:
    if mc.model not in montecarlo.FITTED_MODELS:
        return mc.model
    return f"{mc.model} ({mcmodels.LABELS[mc.model]}, fitted to the history)"


def _monte_carlo_method(mc: montecarlo.MonteCarloConfig, results: dict | None) -> dict:
    """The model and correlation; for a fitted model, its estimator and fitted
    parameters (results.monte_carlo.fit), or null when Monte Carlo did not run."""
    out = {"model": mc.model, "correlation": montecarlo.correlation_assumption(mc)}
    if mc.model in montecarlo.FITTED_MODELS:
        fit = ((results or {}).get("monte_carlo") or {}).get("fit")
        out["fit"] = fit
        if mc.model == "jump_diffusion":
            out["jump_threshold"] = (
                mcmodels.DEFAULT_JUMP_THRESHOLD if mc.jump_threshold is None else mc.jump_threshold
            )
    return out


def methodology(config: RiskConfig, scenario: dict | None, results: dict | None = None) -> dict:
    """What every number in the report means, how it was computed, and its limits.
    `results` gives a fitted Monte Carlo model's parameters."""
    mc = config.monte_carlo
    return {
        "engine": ENGINE,
        "nature": NATURE,
        "disclaimer": DISCLAIMER,
        "conventions": CONVENTIONS,
        "periods_per_year": PERIODS,
        "estimation": (
            "Means, covariances and moments are sample estimates over the portfolio's whole "
            "return history (covariance and standard deviation with ddof = 1; skewness and "
            "excess kurtosis as moment estimators)."
        ),
        "methods": {
            "historical": (
                "Empirical quantile of the loss sample: k = ceil(n (1 - alpha)); VaR is the "
                "k-th largest loss and ES the mean of the k largest."
            ),
            "parametric": (
                "Normal: VaR = -h mu + sqrt(h) sigma z_alpha; ES = -h mu + sqrt(h) sigma "
                "phi(z_alpha) / (1 - alpha). Component VaR and ES are the Euler allocation "
                "w_i (-h mu_i + sqrt(h) z (Sigma w)_i / sigma_p), which sums to the total."
            ),
            "cornish_fisher": (
                "Normal quantile of the loss adjusted for the loss skewness S_L = -S_r "
                "(minus the return skewness), scaled S_L / sqrt(h), and the excess kurtosis "
                "K / h; "
                "ES in closed form from the adjusted quantile; flagged when not monotone."
            ),
            "student_t": (
                f"Student t with {config.dof:g} degrees of freedom rescaled to the sample "
                "standard deviation; sqrt(h) scaling is an approximation for h > 1."
            ),
            "monte_carlo": (
                f"{mc.simulations} paths of {config.horizon_days} period(s), model "
                f"{_monte_carlo_model(mc)}, seed {config.seed}; "
                + (
                    "the sample correlation; "
                    if mc.correlation is None
                    else f"every pairwise correlation overridden to rho = {mc.correlation:g}; "
                )
                + "VaR and ES by the empirical rule with "
                f"{mc.ci_resamples} percentile-bootstrap resamples at {mc.ci_level:.0%}."
            ),
        },
        "monte_carlo": _monte_carlo_method(mc, results),
        "performance": (
            "Total return, CAGR, Sharpe, Sortino, Calmar and maximum drawdown from "
            "analytics.summarize, as in research reports; expected return is the "
            "annualized arithmetic mean; downside deviation is the root mean square of "
            "min(r - r_f, 0)."
        ),
        "exposure": (
            "Market value MV = quantity x price x fx_rate (or weight x NAV); gross = "
            "sum |MV|, net = sum MV, leverage = gross / NAV; concentration by the "
            "Herfindahl-Hirschman index of gross shares."
        ),
        "scenario": None
        if scenario is None
        else {
            "kind": "hypothetical",
            "valuation": "Sensitivity-based instantaneous repricing (docs/RISK_LAB.md).",
            "formulas": {
                "equity_market": "r = beta x shock",
                "interest_rates_bps": "r = -D dy + C dy^2 / 2, dy = bps / 10,000",
                "credit_spreads_bps": "r = -SD ds, ds = bps / 10,000",
                "commodity": "r = beta_c x shock",
                "fx": "r = (1 + r_local)(1 + r_fx) - 1",
                "volatility": "sigma_i x multiplier in the stressed parametric VaR",
                "correlation": "every pairwise correlation = rho in the stressed parametric VaR",
                "market_liquidity": (
                    "ADV x (1 + shock) in the liquidity section, when the report has one"
                ),
            },
        },
        "limitations": list(LIMITATIONS),
        "factors": None if config.factors is None else factors.methodology(),
        "liquidity": None if config.liquidity is None else liquidity.methodology(config.liquidity),
        "counterparty": None
        if config.counterparty is None
        else counterparty.methodology(config.counterparty),
    }
