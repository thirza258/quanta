"""Hypothetical multi-shock scenarios (PRD 7.2 B and G).

**Hypothetical only.** A historical scenario (the global financial crisis, COVID-19 and
so on) needs validated historical data, which this installation does not have. Quanta
never invents historical shock magnitudes and presents them as history, so creating a
scenario of kind `historical` is refused (`HISTORICAL_REFUSAL`).

**Shocks and units.** Every shock is instantaneous and applied simultaneously:

| Shock | Unit | Applied through |
| --- | --- | --- |
| `equity_market` | relative return (-0.25 = -25 %) | equity beta: r = beta x shock |
| `interest_rates_bps` | absolute parallel shift, basis points | modified duration D and convexity C: r = -D dy + C dy^2 / 2, dy = bps / 10,000 |
| `credit_spreads_bps` | absolute parallel widening, basis points | spread duration SD: r = -SD ds, ds = bps / 10,000 |
| `commodity` | relative return | commodity beta: r = beta_c x shock |
| `fx` | relative change of each currency's value in the base currency (EUR: -0.10) | the position's currency |
| `volatility` | multiplier of every volatility (2.0 doubles it) | the stressed parametric VaR only |
| `correlation` | one correlation for every pair of assets | the stressed parametric VaR only |
| `market_liquidity` | relative change of market liquidity (-0.6: 60 % less) | ADV x (1 + shock), in a report's liquidity section (M12) |

**Valuation.** A position's local return is the sum of its equity, rate, spread and
commodity terms; its base-currency return is (1 + r_local)(1 + r_fx) - 1, and its P&L
is MV x that return. P&L is attributed to each factor as MV x the factor's term, to
`fx` as MV x r_fx, and to `fx_cross` as MV x r_local x r_fx, so the attributions sum to
the total. Local terms add up without cross terms. Cash in the base currency is not
shocked.

No position is an option, so a volatility shock moves no price. It and the correlation
shock feed only the stressed parametric VaR: volatilities multiplied, correlations
replaced, means unchanged. Liquidity (`market_liquidity`, and the `constraints`
`max_participation_rate`, `liquidation_horizon_days`, `spread_multiplier` and
`adv_multiplier`) is not part of the repricing: the losses here include no liquidation
cost. Since M12 a report's liquidity section applies it when the report's configuration
asks for one (`liquidity.py`); otherwise it is reported as not modelled, never silently
ignored.
"""

from __future__ import annotations

import math
from typing import Annotated, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from quanta.domain.risk import tail
from quanta.domain.risk.montecarlo import equicorrelated

HISTORICAL_REFUSAL = (
    "Historical scenarios require validated historical data, which this installation does "
    "not have. Quanta does not invent historical shock magnitudes or present them as "
    "history. Create a hypothetical scenario instead."
)
LIQUIDITY_NOT_MODELLED = (
    "Not part of the scenario repricing: its losses include no liquidation cost or delay. "
    "A report applies it in its liquidity section (M12) when its configuration requests "
    "one (`config.liquidity`)."
)
LIQUIDITY_APPLIED = (
    "Applied in this report's liquidity section (results.liquidity.stressed); the "
    "scenario P&L above still includes no liquidation cost."
)
VOLATILITY_NOTE = (
    "No position is an option, so the volatility shock moves no price: it scales every "
    "volatility in the stressed parametric VaR only."
)
CORRELATION_NOTE = (
    "The correlation shock sets every pairwise correlation to one value in the stressed "
    "parametric VaR only; it moves no price."
)
SOURCE = "User-defined hypothetical scenario"
TEMPLATE_SOURCE = (
    "Quanta template: illustrative hypothetical magnitudes, not calibrated to and not "
    "taken from any historical period."
)
FACTORS = ("equity_market", "interest_rates", "credit_spreads", "commodity", "fx", "fx_cross")
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


def _shock(low: float, high: float, **extra):
    return Field(None, ge=low, le=high, allow_inf_nan=False, **extra)


class Shocks(BaseModel):
    """Simultaneous shocks with explicit units (module docstring). Unknown keys are refused."""

    model_config = ConfigDict(extra="forbid")

    equity_market: float | None = _shock(-1, 5)
    interest_rates_bps: float | None = _shock(-1000, 2000)
    credit_spreads_bps: float | None = _shock(-1000, 5000)
    commodity: float | None = _shock(-1, 5)
    fx: dict[Currency, Annotated[float, Field(gt=-1, le=5, allow_inf_nan=False)]] | None = Field(
        None, max_length=20
    )
    volatility: float | None = Field(None, gt=0, le=10, allow_inf_nan=False)
    correlation: float | None = _shock(-1, 1)
    market_liquidity: float | None = _shock(-1, 1)

    @model_validator(mode="after")
    def some(self):
        if not self.model_dump(exclude_none=True):
            raise ValueError("A scenario needs at least one shock.")
        return self


class Constraints(BaseModel):
    """Liquidation constraints of PRD 7.2 G, applied by a report's liquidity section (M12).

    - `max_participation_rate`: the share of average daily volume sold per day;
    - `liquidation_horizon_days`: trading days to liquidate in; positions that need
      more are listed with what remains unsold;
    - `spread_multiplier`: relative bid-ask spreads (mean and volatility) x this;
    - `adv_multiplier`: average daily volume x this (or give `market_liquidity`)."""

    model_config = ConfigDict(extra="forbid")

    max_participation_rate: float | None = Field(None, gt=0, le=1, allow_inf_nan=False)
    liquidation_horizon_days: int | None = Field(None, ge=1, le=250)
    spread_multiplier: float | None = Field(None, gt=0, le=50, allow_inf_nan=False)
    adv_multiplier: float | None = Field(None, gt=0, le=10, allow_inf_nan=False)


class Dependency(BaseModel):
    """A stated link between shocks, e.g. spreads widen because equities fall.

    Recorded so the scenario's assumptions are explicit; M11 applies the shocks as given
    and never derives one from another."""

    model_config = ConfigDict(extra="forbid")

    shock: str = Field(min_length=1, max_length=40)
    depends_on: str = Field(min_length=1, max_length=40)
    note: str = Field("", max_length=500)


class ScenarioCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    kind: Literal["hypothetical", "historical"] = "hypothetical"
    shocks: Shocks
    constraints: Constraints | None = None
    dependencies: list[Dependency] = Field(default_factory=list, max_length=20)
    source: str = Field(SOURCE, min_length=1, max_length=500)
    methodology: str = Field("", max_length=2000)
    limitations: list[Annotated[str, StringConstraints(max_length=500)]] = Field(
        default_factory=list, max_length=20
    )

    @model_validator(mode="after")
    def known_dependencies(self):
        if (
            self.shocks.market_liquidity is not None
            and self.constraints is not None
            and self.constraints.adv_multiplier is not None
        ):
            raise ValueError(
                "Give market_liquidity or constraints.adv_multiplier, not both: each sets "
                "the volume multiplier."
            )
        named = set(self.shocks.model_dump(exclude_none=True))
        for link in self.dependencies:
            for name in (link.shock, link.depends_on):
                if name not in named:
                    raise ValueError(f"Dependency names {name!r}, which is not a shock here.")
        return self


def refuse_historical(kind: str) -> None:
    if kind == "historical":
        raise ValueError(HISTORICAL_REFUSAL)


def describe(scenario: ScenarioCreate) -> dict:
    """The stored form: shocks with their units, what is and is not modelled."""
    refuse_historical(scenario.kind)
    shocks = scenario.shocks.model_dump(exclude_none=True)
    constraints = scenario.constraints.model_dump(exclude_none=True) if scenario.constraints else {}
    return {
        "name": scenario.name,
        "kind": scenario.kind,
        "shocks": shocks,
        "constraints": constraints,
        "dependencies": [d.model_dump() for d in scenario.dependencies],
        "source": scenario.source,
        "methodology": scenario.methodology,
        "limitations": list(scenario.limitations),
        "units": {name: UNITS[name] for name in shocks},
        "not_modelled": not_modelled(shocks, constraints),
    }


UNITS = {
    "equity_market": "relative return of the equity market (decimal)",
    "interest_rates_bps": "absolute parallel shift of interest rates, basis points",
    "credit_spreads_bps": "absolute parallel change of credit spreads, basis points",
    "commodity": "relative return of commodity prices (decimal)",
    "fx": "relative change of each currency's value in the base currency (decimal)",
    "volatility": "multiplier of every asset volatility",
    "correlation": "correlation assigned to every pair of assets",
    "market_liquidity": "relative change of market liquidity (decimal)",
}


def not_modelled(shocks: dict, constraints: dict) -> list[dict]:
    out = []
    if "market_liquidity" in shocks:
        out.append(
            {
                "item": "market_liquidity",
                "value": shocks["market_liquidity"],
                "reason": LIQUIDITY_NOT_MODELLED,
            }
        )
    for name, value in sorted(constraints.items()):
        out.append(
            {"item": f"constraints.{name}", "value": value, "reason": LIQUIDITY_NOT_MODELLED}
        )
    return out


def position_terms(position: dict, shocks: dict) -> dict:
    """The local return terms of one position under the shocks (module docstring)."""
    s = position["sensitivities"]
    dy = shocks.get("interest_rates_bps", 0.0) / 10_000
    ds = shocks.get("credit_spreads_bps", 0.0) / 10_000
    return {
        "equity_market": s["beta"] * shocks.get("equity_market", 0.0),
        "interest_rates": -s["duration"] * dy + 0.5 * s["convexity"] * dy * dy,
        "credit_spreads": -s["spread_duration"] * ds,
        "commodity": s["commodity_beta"] * shocks.get("commodity", 0.0),
    }


def apply(book: dict, scenario: dict) -> dict:
    """Instantaneous P&L of every position and of the portfolio, attributed by factor."""
    shocks = scenario["shocks"]
    base = book["base_currency"]
    fx_shocks = shocks.get("fx") or {}
    nav = book["nav"]
    rows, totals = [], dict.fromkeys(FACTORS, 0.0)
    affected = set()
    for p in book["positions"]:
        terms = position_terms(p, shocks)
        local = math.fsum(terms.values())
        r_fx = fx_shocks.get(p["currency"], 0.0) if p["currency"] != base else 0.0
        value = p["market_value"]
        pnl = {name: value * term for name, term in terms.items()}
        pnl["fx"] = value * r_fx
        pnl["fx_cross"] = value * local * r_fx
        total = value * ((1 + local) * (1 + r_fx) - 1)
        for name, amount in pnl.items():
            totals[name] += amount
            if amount != 0:
                affected.add(name)
        rows.append(
            {
                "id": p["id"],
                "market_value": value,
                "sensitivities": p["sensitivities"],
                "defaulted": p["defaulted"],
                "terms": terms,
                "local_return": local,
                "fx_return": r_fx,
                "return": (1 + local) * (1 + r_fx) - 1,
                "pnl": total,
                "attribution": pnl,
            }
        )
    total = math.fsum(r["pnl"] for r in rows)
    unmatched = sorted(
        c for c in fx_shocks if c == base or all(p["currency"] != c for p in book["positions"])
    )
    return {
        "pnl": total,
        "loss": -total,
        "return_on_nav": total / nav,
        "nav_after": nav + total,
        "by_factor": totals,
        "affected_factors": sorted(affected),
        "positions": rows,
        "fx_shocks_without_exposure": unmatched,
    }


def stressed_covariance(covariance, shocks: dict) -> np.ndarray:
    """Covariance with volatilities times `volatility` and correlations set to `correlation`."""
    cov = np.atleast_2d(np.asarray(covariance, dtype=float))
    if shocks.get("correlation") is not None:
        cov = equicorrelated(cov, shocks["correlation"])
    multiplier = shocks.get("volatility")
    if multiplier is not None:
        cov = cov * multiplier**2
    return cov


def stressed_var(book_weights, history, shocks: dict, alphas, horizon: int, nav: float) -> dict:
    """Parametric normal VaR and ES before and after the volatility and correlation shocks."""
    data = np.asarray(history, dtype=float)
    w = np.asarray(book_weights, dtype=float)
    mu = data.mean(axis=0)
    cov = np.atleast_2d(np.cov(data, rowvar=False, ddof=1))
    stressed = stressed_covariance(cov, shocks)
    mu_p = float(w @ mu)
    before = math.sqrt(max(float(w @ cov @ w), 0.0))
    after = math.sqrt(max(float(w @ stressed @ w), 0.0))
    rows = []
    for alpha in alphas:
        base, shocked = (
            tail.normal(mu_p, before, alpha, horizon),
            tail.normal(mu_p, after, alpha, horizon),
        )
        rows.append(
            {
                "confidence": alpha,
                "var": base["var"],
                "es": base["es"],
                "stressed_var": shocked["var"],
                "stressed_es": shocked["es"],
                "var_amount": base["var"] * nav,
                "stressed_var_amount": shocked["var"] * nav,
                "stressed_es_amount": shocked["es"] * nav,
            }
        )
    return {
        "volatility_multiplier": shocks.get("volatility"),
        "correlation": shocks.get("correlation"),
        "sigma": before,
        "stressed_sigma": after,
        "risk": rows,
    }


TEMPLATES = (
    {
        "id": "equity_decline",
        "name": "Equity market decline",
        "shocks": {"equity_market": -0.2},
    },
    {
        "id": "volatility_expansion",
        "name": "Sudden volatility expansion",
        "shocks": {"volatility": 2.0},
    },
    {
        "id": "rate_shock",
        "name": "Interest-rate shock",
        "shocks": {"interest_rates_bps": 200},
    },
    {
        "id": "spread_widening",
        "name": "Credit spread widening",
        "shocks": {"credit_spreads_bps": 250},
    },
    {
        "id": "currency_depreciation",
        "name": "Currency depreciation against the base currency",
        "shocks": {"fx": {"EUR": -0.1}},
    },
    {
        "id": "liquidity_deterioration",
        "name": "Liquidity deterioration",
        "shocks": {"market_liquidity": -0.5},
        "constraints": {"max_participation_rate": 0.1, "liquidation_horizon_days": 5},
    },
    {
        "id": "commodity_shock",
        "name": "Commodity price shock",
        "shocks": {"commodity": -0.3},
    },
    {
        "id": "correlation_breakdown",
        "name": "Correlation breakdown",
        "shocks": {"correlation": 0.9, "volatility": 1.5},
    },
    {
        "id": "severe_liquidity_shock",
        "name": "Severe Liquidity Shock",
        "shocks": {
            "equity_market": -0.25,
            "volatility": 2.0,
            "interest_rates_bps": 150,
            "credit_spreads_bps": 300,
            "market_liquidity": -0.6,
        },
        "constraints": {"max_participation_rate": 0.1, "liquidation_horizon_days": 5},
        "dependencies": [
            {
                "shock": "credit_spreads_bps",
                "depends_on": "equity_market",
                "note": "Spreads are assumed to widen together with the equity decline.",
            }
        ],
    },
)


def templates() -> list[dict]:
    """The hypothetical templates, each a valid scenario body, labelled illustrative."""
    out = []
    for template in TEMPLATES:
        body = {
            "name": template["name"],
            "kind": "hypothetical",
            "shocks": template["shocks"],
            "constraints": template.get("constraints"),
            "dependencies": template.get("dependencies", []),
            "source": TEMPLATE_SOURCE,
            "methodology": "",
            "limitations": [],
        }
        ScenarioCreate.model_validate(body)
        out.append({"id": template["id"], "scenario": body})
    return out
