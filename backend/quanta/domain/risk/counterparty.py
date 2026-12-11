"""Counterparty exposure: a simplified educational model (PRD 7.2 F; milestone M12).

**Not a production valuation framework.** Trades are not priced from market data:
each is a stated mark-to-market value that moves with one synthetic Brownian risk
factor. There is no term structure, no option pricing, no settlement risk, no
two-way margining, and funding is one flat spread. The figures illustrate how netting, collateral
and the margin period of risk shape exposure; they are not a capital or CVA figure.

Units: values, volatilities and collateral amounts in the base currency; volatilities
are annual standard deviations of the value; time in years; spreads in basis points.

- **Trade value.** V_j(t) = A_j(t) (V_j + d_j s_j W_f(t)) up to its maturity T_j and 0
  after it, with W_f a standard Brownian motion of the trade's factor f, d_j = +/-1 and
  A_j = 1 (`bullet`) or (T_j - t) / T_j (`amortising`). Factors share one correlation.
- **Netting set.** With netting, V(t) = sum_j V_j(t) and the exposure is
  E(t) = max(V(t) - C(t), 0). Without netting, E(t) = sum_j max(V_j(t), 0), and a
  collateral agreement is refused (it needs a netting agreement).
- **Collateral** (one way: the counterparty posts, we do not). C(t) = IA + VM(V(t - delta)),
  where delta is the margin period of risk and VM(v) = max(v - H, 0) when that amount is
  at least the minimum transfer amount, else 0. H is the threshold, IA the independent
  amount. Today's collateral is `held`, or IA + VM(V(0)) when not given.
- **Current exposure** CE = max(V(0) - C(0), 0) with netting; sum_j max(V_j(0), 0) without.
- **Profiles** on a grid t_i = i / steps_per_year, from seeded paths: EE(t) = mean E(t);
  PFE(t) = the q-quantile of E(t) by the risk lab's counting rule (the k-th largest,
  k = ceil(n (1 - q))); EPE = the time average of EE over the set's life; effective EE
  is EE made non-decreasing, and effective EPE its average over the first year. W at
  t_i - delta is drawn from the Brownian bridge between t_(i-1) and t_i, so the margin
  lag is exact on every path.
- **CVA (simplified, unilateral).** CVA = (1 - R) sum_i EE(t_i) (PD(t_i) - PD(t_(i-1)))
  DF(t_i), with a flat hazard rate lambda = s / (1 - R) from the credit spread s,
  PD(t) = 1 - exp(-lambda t) and DF(t) = exp(-r t).
- **Wrong-way risk: a scenario, not a model.** It assumes the counterparty defaults only
  in the paths where its exposure is in the worst `tail` share at each date, and that
  its spread is multiplied by `spread_multiplier`. EE becomes the mean of the k largest
  exposures (k = ceil(n x tail)). It bounds how much adverse dependence could matter;
  it is not an estimate of that dependence.
- **FVA (simplified, on request).** With `funding.spread_bps` s_f, on the same paths:
  FCA = s_f sum_i EE(t_i) dt DF(t_i), the cost of funding the positive exposure, and
  FBA = s_f sum_i ENE(t_i) dt DF(t_i), the benefit of the negative exposure ENE(t) =
  mean max(C(t) - V(t), 0) with netting and sum_j max(-V_j(t), 0) without (the negative
  part of the quantity whose positive part is E). FVA = FBA - FCA, an adjustment to
  value, negative when it is a cost; with no negative exposure it is
  -s_f sum_i EE(t_i) dt DF(t_i). One spread for borrowing and lending, no survival
  weighting, no collateral funding policy: an educational figure, not a production
  valuation.
"""

from __future__ import annotations

import math
from typing import Annotated, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from quanta.domain.risk import fixtures, tail
from quanta.domain.risk.montecarlo import square_root

NATURE = "simulated_hypothetical"
MODEL = (
    "Simplified educational model: stated trade values driven by synthetic Brownian "
    "factors, one-way collateral, flat hazard rates. Not a production-grade valuation, "
    "exposure or CVA framework, and not a regulatory figure."
)
OWNER_LABEL = (
    "Counterparties, netting sets and trades supplied by the report's owner in its "
    "configuration: not verified by Quanta and not market data."
)
FVA = (
    "Simplified educational model, not a production valuation: FVA = FBA - FCA with one "
    "flat funding spread s_f for borrowing and lending. FCA = s_f sum_i EE(t_i) dt "
    "DF(t_i) funds the positive exposure; FBA = s_f sum_i ENE(t_i) dt DF(t_i) is the "
    "benefit of the negative exposure. No survival weighting, no collateral funding "
    "policy, no funding curve; the FBA overlaps with a DVA, which is not computed."
)
FVA_NOT_REQUESTED = (
    "FVA is not requested: give counterparty.funding.spread_bps, a flat funding spread, "
    "for the simplified funding adjustment."
)
TRADING_DAYS = 252
MAX_GRID = 600
MAX_WORK = 50_000_000
MAX_TRADES = 200
Identifier = Annotated[
    str, StringConstraints(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9._:\-]+$")
]
Amount = Annotated[float, Field(ge=0, le=1e13, allow_inf_nan=False)]


class Counterparty(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Identifier
    name: str = Field(min_length=1, max_length=120)
    credit_spread_bps: float = Field(ge=0, le=10_000, allow_inf_nan=False)
    recovery: float = Field(0.4, ge=0, le=0.99, allow_inf_nan=False)


class Trade(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Identifier
    value: float = Field(ge=-1e13, le=1e13, allow_inf_nan=False)
    volatility: Amount = 0.0
    maturity_years: float = Field(gt=0, le=30, allow_inf_nan=False)
    profile: Literal["bullet", "amortising"] = "bullet"
    factor: Identifier = "market"
    direction: Literal[1, -1] = 1


class Collateral(BaseModel):
    model_config = ConfigDict(extra="forbid")

    threshold: Amount = 0.0
    minimum_transfer_amount: Amount = 0.0
    margin_period_of_risk_days: int = Field(10, ge=1, le=60)
    independent_amount: Amount = 0.0
    held: Amount | None = None


class NettingSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Identifier
    counterparty: Identifier
    netting: bool = True
    collateral: Collateral | None = None
    trades: list[Trade] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def collateral_needs_netting(self):
        if self.collateral is not None and not self.netting:
            raise ValueError(
                f"Netting set {self.id}: a collateral agreement needs a netting agreement."
            )
        return self


class Funding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A flat funding spread over the discount rate, for borrowing and lending alike.
    spread_bps: float = Field(ge=0, le=2_000, allow_inf_nan=False)


class WrongWay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tail: float = Field(0.1, gt=0, le=0.5, allow_inf_nan=False)
    spread_multiplier: float = Field(1.0, ge=1, le=10, allow_inf_nan=False)


class CounterpartyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fixture: bool = False
    counterparties: list[Counterparty] = Field(default_factory=list, max_length=20)
    netting_sets: list[NettingSet] = Field(default_factory=list, max_length=20)
    simulations: int = Field(2000, ge=100, le=20_000)
    steps_per_year: int = Field(12, ge=4, le=52)
    pfe_quantile: float = Field(0.95, ge=0.8, le=0.999, allow_inf_nan=False)
    factor_correlation: float = Field(0.0, ge=-1, le=1, allow_inf_nan=False)
    discount_rate: float = Field(0.03, ge=-0.05, le=0.2, allow_inf_nan=False)
    wrong_way: WrongWay = Field(default_factory=WrongWay)
    # Unset: no FVA, and the stored configuration leaves it out (report.OPTIONAL).
    funding: Funding | None = None

    @model_validator(mode="after")
    def consistent(self):
        if self.fixture and (self.counterparties or self.netting_sets):
            raise ValueError("Give counterparties and netting sets or use the fixture's, not both.")
        if not self.fixture and not self.netting_sets:
            raise ValueError("The counterparty section needs netting sets (or `fixture`).")
        counterparties, sets = self.resolved()
        known = [c.id for c in counterparties]
        if len(set(known)) != len(known):
            raise ValueError("Counterparty ids must be distinct.")
        if len({s.id for s in sets}) != len(sets):
            raise ValueError("Netting set ids must be distinct.")
        trades = [t.id for s in sets for t in s.trades]
        if len(set(trades)) != len(trades):
            raise ValueError("Trade ids must be distinct.")
        if len(trades) > MAX_TRADES:
            raise ValueError(f"At most {MAX_TRADES} trades.")
        for s in sets:
            if s.counterparty not in known:
                raise ValueError(f"Netting set {s.id} names an unknown counterparty.")
            if s.collateral is not None:
                lag = s.collateral.margin_period_of_risk_days / TRADING_DAYS
                if lag > 1 / self.steps_per_year + 1e-12:
                    raise ValueError(
                        f"Netting set {s.id}: the margin period of risk "
                        f"({s.collateral.margin_period_of_risk_days} days) must not exceed "
                        f"the time step (1/{self.steps_per_year} year)."
                    )
        factors = {t.factor for s in sets for t in s.trades}
        if len(factors) > 1 and self.factor_correlation < -1 / (len(factors) - 1) - 1e-12:
            raise ValueError(
                f"A correlation of {self.factor_correlation} between {len(factors)} factors "
                f"is impossible: it needs at least {-1 / (len(factors) - 1):.4f}."
            )
        steps = grid_points(sets, self.steps_per_year)
        if steps > MAX_GRID:
            raise ValueError(f"The time grid has {steps} points; the limit is {MAX_GRID}.")
        lags = {s.collateral.margin_period_of_risk_days for s in sets if s.collateral}
        work = self.simulations * steps * (len(trades) * (1 + len(lags)) + len(factors))
        if work > MAX_WORK:
            raise ValueError(
                f"This simulation needs {work:,} path values; the limit is {MAX_WORK:,}. "
                "Use fewer simulations, steps or trades."
            )
        return self

    def resolved(self) -> tuple[list[Counterparty], list[NettingSet]]:
        if self.fixture:
            return (
                [Counterparty.model_validate(c) for c in fixtures.COUNTERPARTIES],
                [NettingSet.model_validate(s) for s in fixtures.NETTING_SETS],
            )
        return list(self.counterparties), list(self.netting_sets)


def grid_points(sets: list[NettingSet], steps_per_year: int) -> int:
    horizon = max((t.maturity_years for s in sets for t in s.trades), default=0.0)
    return max(1, math.ceil(horizon * steps_per_year - 1e-9))


# ---------------------------------------------------------------- formulas


def variation_margin(value, threshold: float, minimum_transfer: float):
    """VM(v) = max(v - H, 0) when it is at least the minimum transfer amount, else 0."""
    call = np.maximum(np.asarray(value, dtype=float) - threshold, 0.0)
    return np.where(call >= minimum_transfer, call, 0.0)


def collateral_now(value: float, collateral: Collateral | None) -> float:
    if collateral is None:
        return 0.0
    if collateral.held is not None:
        return float(collateral.held)
    return collateral.independent_amount + float(
        variation_margin(value, collateral.threshold, collateral.minimum_transfer_amount)
    )


def current_exposure(netting_set: NettingSet) -> dict:
    """Today's exposure after netting and collateral (module docstring)."""
    values = [t.value for t in netting_set.trades]
    value = math.fsum(values)
    gross_positive = math.fsum(max(v, 0.0) for v in values)
    held = collateral_now(value, netting_set.collateral)
    if netting_set.netting:
        exposure = max(value - held, 0.0)
        netting_benefit = gross_positive - max(value, 0.0)
        collateral_benefit = max(value, 0.0) - exposure
    else:
        exposure, netting_benefit, collateral_benefit = gross_positive, 0.0, 0.0
    return {
        "value": value,
        "gross_positive_value": gross_positive,
        "collateral": held,
        "collateral_source": (
            "none"
            if netting_set.collateral is None
            else "held"
            if netting_set.collateral.held is not None
            else "CSA rule at today's value"
        ),
        "exposure": exposure,
        "netting_benefit": netting_benefit,
        "collateral_benefit": collateral_benefit,
    }


def cva(times, ee, spread: float, recovery: float, rate: float) -> dict:
    """(1 - R) sum_i EE(t_i) (PD(t_i) - PD(t_(i-1))) DF(t_i); spread as a decimal."""
    hazard = spread / (1 - recovery)
    rows, total, previous = [], 0.0, 0.0
    for t, exposure in zip(times, ee):
        pd = 1 - math.exp(-hazard * t)
        df = math.exp(-rate * t)
        term = (1 - recovery) * exposure * (pd - previous) * df
        rows.append({"time": t, "ee": exposure, "pd": pd, "dpd": pd - previous, "df": df})
        total += term
        previous = pd
    return {
        "cva": total,
        "hazard_rate": hazard,
        "spread": spread,
        "recovery": recovery,
        "rows": rows,
    }


def fva(times, ee, ene, spread: float, rate: float, dt: float) -> dict:
    """FCA = s sum EE dt DF, FBA = s sum ENE dt DF, FVA = FBA - FCA; spread as a decimal."""
    rows, cost, benefit = [], 0.0, 0.0
    for t, positive, negative in zip(times, ee, ene):
        df = math.exp(-rate * t)
        cost += spread * positive * dt * df
        benefit += spread * negative * dt * df
        rows.append({"time": t, "ee": positive, "ene": negative, "dt": dt, "df": df})
    return {"fca": cost, "fba": benefit, "fva": benefit - cost, "spread": spread, "terms": rows}


def _value(trade: Trade, t: float, w: np.ndarray) -> np.ndarray:
    if t > trade.maturity_years + 1e-12:
        return np.zeros_like(w)
    scale = 1.0 if trade.profile == "bullet" else (trade.maturity_years - t) / trade.maturity_years
    return scale * (trade.value + trade.direction * trade.volatility * w)


def _tail_mean(values: np.ndarray, share: float) -> float:
    k = max(1, math.ceil(len(values) * share - 1e-9))
    return float(np.mean(np.partition(values, len(values) - k)[len(values) - k :]))


def _pfe(values: np.ndarray, quantile: float) -> float:
    k = tail.tail_count(len(values), quantile)
    return float(np.partition(values, len(values) - k)[len(values) - k])


def simulate(config: CounterpartyConfig, seed: int) -> dict:
    """Seeded exposure paths, reduced at each date to the profiles (module docstring)."""
    counterparties, sets = config.resolved()
    steps = grid_points(sets, config.steps_per_year)
    dt = 1 / config.steps_per_year
    times = [(i + 1) * dt for i in range(steps)]
    factors = sorted({t.factor for s in sets for t in s.trades})
    index = {f: k for k, f in enumerate(factors)}
    correlation = np.full((len(factors), len(factors)), config.factor_correlation)
    np.fill_diagonal(correlation, 1.0)
    root = square_root(correlation)
    lags = sorted(
        {s.collateral.margin_period_of_risk_days for s in sets if s.collateral}, reverse=True
    )
    n = config.simulations
    rng = np.random.default_rng(np.random.SeedSequence([seed, 2]))
    w_prev = np.zeros((len(factors), n))
    by_set = {s.id: {"ee": [], "pfe": [], "ene": []} for s in sets}
    by_cp = {c.id: {"ee": [], "pfe": [], "ee_wrong_way": [], "ene": []} for c in counterparties}
    for i, t in enumerate(times):
        t_prev = t - dt
        w_now = w_prev + math.sqrt(dt) * (root @ rng.standard_normal((len(factors), n)))
        lagged, anchor_t, anchor_w = {}, t_prev, w_prev
        for days in lags:  # longest lag first: bridge points in time order
            s_time = t - days / TRADING_DAYS
            span = t - anchor_t
            weight = (s_time - anchor_t) / span if span > 0 else 0.0
            variance = (s_time - anchor_t) * (t - s_time) / span if span > 0 else 0.0
            noise = root @ rng.standard_normal((len(factors), n))
            point = anchor_w + weight * (w_now - anchor_w) + math.sqrt(max(variance, 0.0)) * noise
            lagged[days] = (s_time, point)
            anchor_t, anchor_w = s_time, point
        cp_exposure = {c.id: np.zeros(n) for c in counterparties}
        cp_negative = {c.id: np.zeros(n) for c in counterparties}
        for s in sets:
            values = [_value(tr, t, w_now[index[tr.factor]]) for tr in s.trades]
            if s.netting:
                total = np.sum(values, axis=0)
                held = np.zeros(n)
                if s.collateral is not None:
                    c = s.collateral
                    s_time, point = lagged[c.margin_period_of_risk_days]
                    past = np.sum(
                        [_value(tr, s_time, point[index[tr.factor]]) for tr in s.trades], axis=0
                    )
                    held = c.independent_amount + variation_margin(
                        past, c.threshold, c.minimum_transfer_amount
                    )
                exposure = np.maximum(total - held, 0.0)
                negative = np.maximum(held - total, 0.0)
            else:
                exposure = np.sum([np.maximum(v, 0.0) for v in values], axis=0)
                negative = np.sum([np.maximum(-v, 0.0) for v in values], axis=0)
            by_set[s.id]["ee"].append(float(np.mean(exposure)))
            by_set[s.id]["pfe"].append(_pfe(exposure, config.pfe_quantile))
            by_set[s.id]["ene"].append(float(np.mean(negative)))
            cp_exposure[s.counterparty] += exposure
            cp_negative[s.counterparty] += negative
        for c in counterparties:
            exposure = cp_exposure[c.id]
            by_cp[c.id]["ee"].append(float(np.mean(exposure)))
            by_cp[c.id]["pfe"].append(_pfe(exposure, config.pfe_quantile))
            by_cp[c.id]["ee_wrong_way"].append(_tail_mean(exposure, config.wrong_way.tail))
            by_cp[c.id]["ene"].append(float(np.mean(cp_negative[c.id])))
        w_prev = w_now
    return {"times": times, "factors": factors, "sets": by_set, "counterparties": by_cp}


def _summary(times, ee, pfe, life: float, steps_per_year: int, ene=None) -> dict:
    """Profile figures; `ene`, when given (a funding spread is set), joins the profile."""
    points = max(1, min(len(times), math.ceil(life * steps_per_year - 1e-9)))
    effective, running = [], 0.0
    for value in ee:
        running = max(running, value)
        effective.append(running)
    first_year = max(1, min(points, steps_per_year))
    return {
        "life_years": life,
        "epe": float(np.mean(ee[:points])),
        "effective_epe": float(np.mean(effective[:first_year])),
        "peak_pfe": max(pfe[:points]),
        "peak_pfe_time": times[int(np.argmax(pfe[:points]))],
        "peak_ee": max(ee[:points]),
        "profile": [
            {"time": t, "ee": e, "effective_ee": f, "pfe": p}
            | ({} if ene is None else {"ene": ene[i]})
            for i, (t, e, f, p) in enumerate(zip(times[:points], ee, effective, pfe))
        ],
    }


def _shares(values: dict) -> dict:
    total = math.fsum(values.values())
    if total <= 0:
        return {"shares": dict.fromkeys(values, None), "hhi": None, "effective_number": None}
    shares = {k: v / total for k, v in values.items()}
    hhi = math.fsum(s * s for s in shares.values())
    largest = max(sorted(shares), key=lambda k: shares[k])
    return {
        "shares": shares,
        "hhi": hhi,
        "effective_number": 1 / hhi,
        "largest": largest,
        "largest_share": shares[largest],
    }


def analyse(config: CounterpartyConfig, seed: int) -> dict:
    """The counterparty section of a report."""
    counterparties, sets = config.resolved()
    paths = simulate(config, seed)
    times = paths["times"]
    funded = config.funding is not None
    set_rows = []
    for s in sets:
        life = max(t.maturity_years for t in s.trades)
        profile = paths["sets"][s.id]
        set_rows.append(
            {
                "id": s.id,
                "counterparty": s.counterparty,
                "netting": s.netting,
                "collateral": None if s.collateral is None else s.collateral.model_dump(),
                "trades": [t.model_dump() for t in s.trades],
                "current": current_exposure(s),
                **_summary(times, profile["ee"], profile["pfe"], life, config.steps_per_year),
            }
        )
    cp_rows = []
    for c in counterparties:
        mine = [r for r in set_rows if r["counterparty"] == c.id]
        life = max((r["life_years"] for r in mine), default=0.0)
        profile = paths["counterparties"][c.id]
        points = max(1, min(len(times), math.ceil(life * config.steps_per_year - 1e-9)))
        spread = c.credit_spread_bps / 10_000
        base = cva(times[:points], profile["ee"][:points], spread, c.recovery, config.discount_rate)
        wrong = cva(
            times[:points],
            profile["ee_wrong_way"][:points],
            spread * config.wrong_way.spread_multiplier,
            c.recovery,
            config.discount_rate,
        )
        cp_rows.append(
            {
                "id": c.id,
                "name": c.name,
                "credit_spread_bps": c.credit_spread_bps,
                "recovery": c.recovery,
                "netting_sets": [r["id"] for r in mine],
                "current_exposure": math.fsum(r["current"]["exposure"] for r in mine),
                **(
                    _summary(
                        times,
                        profile["ee"],
                        profile["pfe"],
                        life,
                        config.steps_per_year,
                        profile["ene"] if funded else None,
                    )
                    if mine
                    else {"epe": 0.0, "effective_epe": 0.0, "peak_pfe": 0.0, "profile": []}
                ),
                "cva": {k: v for k, v in base.items() if k != "rows"} | {"terms": base["rows"]},
                **(
                    {
                        "fva": fva(
                            times[:points],
                            profile["ee"][:points],
                            profile["ene"][:points],
                            config.funding.spread_bps / 10_000,
                            config.discount_rate,
                            1 / config.steps_per_year,
                        )
                        if mine
                        else fva([], [], [], config.funding.spread_bps / 10_000, 0.0, 0.0)
                    }
                    if funded
                    else {}
                ),
                "wrong_way": {
                    "kind": "scenario",
                    "tail": config.wrong_way.tail,
                    "spread_multiplier": config.wrong_way.spread_multiplier,
                    "cva": wrong["cva"],
                    "cva_ratio": wrong["cva"] / base["cva"] if base["cva"] else None,
                    "peak_ee": max(profile["ee_wrong_way"][:points]) if mine else 0.0,
                },
            }
        )
    totals = {
        "current_exposure": math.fsum(r["current_exposure"] for r in cp_rows),
        "epe": math.fsum(r["epe"] for r in cp_rows),
        "cva": math.fsum(r["cva"]["cva"] for r in cp_rows),
        "cva_wrong_way": math.fsum(r["wrong_way"]["cva"] for r in cp_rows),
    }
    if funded:
        for measure in ("fca", "fba", "fva"):
            totals[measure] = math.fsum(r["fva"][measure] for r in cp_rows)
    return {
        "status": "computed",
        "nature": NATURE,
        "model": MODEL,
        "label": fixtures.COUNTERPARTY_LABEL if config.fixture else OWNER_LABEL,
        "inputs": {"source": "synthetic_fixture" if config.fixture else "owner"},
        "parameters": {
            "simulations": config.simulations,
            "steps_per_year": config.steps_per_year,
            "pfe_quantile": config.pfe_quantile,
            "factor_correlation": config.factor_correlation,
            "discount_rate": config.discount_rate,
            "wrong_way": config.wrong_way.model_dump(),
            "seed_stream": "SeedSequence([seed, 2])",
            "factors": paths["factors"],
        },
        "netting_sets": set_rows,
        "counterparties": cp_rows,
        "totals": totals,
        "concentration": {
            "by_epe": _shares({r["id"]: r["epe"] for r in cp_rows}),
            "by_current_exposure": _shares({r["id"]: r["current_exposure"] for r in cp_rows}),
        },
        "wrong_way_note": (
            "Wrong-way risk is a scenario, not a model: default is assumed to fall only in "
            "the paths where the counterparty's exposure is in its worst "
            f"{config.wrong_way.tail:.0%} at each date, with its spread x "
            f"{config.wrong_way.spread_multiplier:g}. It bounds the effect of adverse "
            "dependence; it does not estimate it."
        ),
        "fva": (
            {
                "status": "computed",
                "model": FVA,
                "spread_bps": config.funding.spread_bps,
                "formula": "FVA = FBA - FCA; FCA = s_f sum EE dt DF; FBA = s_f sum ENE dt DF",
                "sign": "An adjustment to value: negative is a net funding cost.",
            }
            if funded
            else {"status": "not requested", "reason": FVA_NOT_REQUESTED}
        ),
        "methodology": methodology(config),
        "assumptions": ASSUMPTIONS,
        "limitations": LIMITATIONS,
    }


ASSUMPTIONS = [
    "Each trade's value is a stated mark-to-market plus a Brownian move of one factor, "
    "scaled down linearly for amortising trades, and zero after its maturity.",
    "Collateral is one way (received, never posted), in the base currency, with no "
    "haircut; variation margin follows the value one margin period of risk earlier.",
    "Netting sets of one counterparty do not net with each other; exposures add.",
    "Hazard rates are flat, from the credit spread and recovery: lambda = s / (1 - R); "
    "discounting is flat at the stated rate.",
    "Default is independent of exposure, except in the wrong-way scenario.",
]
LIMITATIONS = [
    MODEL,
    "No real counterparty, rating or market data; the inputs are synthetic or owner-supplied.",
    "Monte Carlo profiles carry simulation error; they are reproducible for a seed.",
    "CVA is unilateral (no own default, no DVA). FVA, when a funding spread is given, is "
    "a simplified flat-spread figure with no survival weighting and no funding policy.",
    "The wrong-way figure is a scenario bound, not a calibrated wrong-way model.",
]


def methodology(config: CounterpartyConfig) -> dict:
    return {
        "model": MODEL,
        "value": "V_j(t) = A_j(t) (V_j + d_j s_j W_f(t)) up to T_j, 0 after it",
        "exposure": "E(t) = max(V(t) - C(t), 0) with netting; sum_j max(V_j(t), 0) without",
        "collateral": (
            "C(t) = IA + VM(V(t - MPoR)); VM(v) = max(v - H, 0) when >= MTA, else 0; one way"
        ),
        "profiles": (
            f"EE = mean, PFE = {config.pfe_quantile:.1%} quantile (k-th largest, k = "
            "ceil(n (1 - q))), EPE = time average of EE over the life, effective EPE = "
            "average of the running maximum of EE over the first year"
        ),
        "cva": (
            "(1 - R) sum_i EE(t_i) (PD(t_i) - PD(t_(i-1))) DF(t_i), lambda = s / (1 - R), "
            "PD(t) = 1 - exp(-lambda t), DF(t) = exp(-r t); simplified, unilateral"
        ),
        "wrong_way": (
            f"Scenario: EE replaced by the mean of the worst {config.wrong_way.tail:.0%} "
            f"of exposures at each date, spread x {config.wrong_way.spread_multiplier:g}"
        ),
        "fva": FVA if config.funding is not None else FVA_NOT_REQUESTED,
        "grid": f"t_i = i / {config.steps_per_year} years up to the longest maturity",
    }


# ---------------------------------------------------------------- under a scenario

SCENARIO_APPLIED = {
    "credit_spreads_bps": "Added to every counterparty's credit spread (floored at 0 bp).",
    "volatility": "Multiplies every trade's value volatility.",
    "correlation": "Sets the correlation shared by the trades' risk factors.",
    "interest_rates_bps": "Added to the flat discount rate (within -5 % to 20 %).",
}
SCENARIO_NOT_APPLIED = (
    "Trade values are stated, not priced from market factors, so equity, commodity, FX "
    "and liquidity shocks do not move them."
)


def stressed_config(config: CounterpartyConfig, shocks: dict):
    """The configuration under a scenario's shocks, which shocks moved it and which not.

    The counterparties and netting sets are materialised (the fixture's too), so the
    stressed configuration is self-contained."""
    counterparties, sets = config.resolved()
    applied, not_applied = {}, []
    spread = shocks.get("credit_spreads_bps")
    if spread is not None:
        counterparties = [
            c.model_copy(
                update={"credit_spread_bps": min(10_000.0, max(0.0, c.credit_spread_bps + spread))}
            )
            for c in counterparties
        ]
        applied["credit_spreads_bps"] = spread
    multiplier = shocks.get("volatility")
    if multiplier is not None:
        sets = [
            s.model_copy(
                update={
                    "trades": [
                        t.model_copy(update={"volatility": t.volatility * multiplier})
                        for t in s.trades
                    ]
                }
            )
            for s in sets
        ]
        applied["volatility"] = multiplier
    update = {
        "fixture": False,
        "counterparties": counterparties,
        "netting_sets": sets,
    }
    rho = shocks.get("correlation")
    factors = {t.factor for s in sets for t in s.trades}
    if rho is not None:
        if len(factors) < 2:
            not_applied.append(
                {"shock": "correlation", "reason": "The trades share one risk factor."}
            )
        elif rho < -1 / (len(factors) - 1) - 1e-12:
            not_applied.append(
                {
                    "shock": "correlation",
                    "reason": f"Impossible for {len(factors)} factors (at least "
                    f"{-1 / (len(factors) - 1):.4f}).",
                }
            )
        else:
            update["factor_correlation"] = rho
            applied["correlation"] = rho
    rates = shocks.get("interest_rates_bps")
    if rates is not None:
        moved = config.discount_rate + rates / 10_000
        if -0.05 <= moved <= 0.2:
            update["discount_rate"] = moved
            applied["interest_rates_bps"] = rates
        else:
            not_applied.append(
                {
                    "shock": "interest_rates_bps",
                    "reason": f"The discount rate would be {moved:.2%}, outside -5 % to 20 %.",
                }
            )
    for key in ("equity_market", "commodity", "fx", "market_liquidity"):
        if shocks.get(key) is not None:
            not_applied.append({"shock": key, "reason": SCENARIO_NOT_APPLIED})
    stressed = CounterpartyConfig.model_validate(
        {**config.model_dump(), **{k: v for k, v in update.items()}}
        | {
            "counterparties": [c.model_dump() for c in update["counterparties"]],
            "netting_sets": [s.model_dump() for s in update["netting_sets"]],
        }
    )
    return stressed, applied, not_applied


def under_scenario(config: CounterpartyConfig, scenario: dict, seed: int, base: dict) -> dict:
    """The counterparty section recomputed under a scenario, beside the base figures.

    The same seed draws the same Brownian paths, so the change is the shocks' alone."""
    shocks = scenario["shocks"]
    stressed, applied, not_applied = stressed_config(config, shocks)
    if not applied:
        return {
            "status": "not applied",
            "reason": "None of the scenario's shocks moves the counterparty model.",
            "not_applied": not_applied,
        }
    result = analyse(stressed, seed)
    before = {r["id"]: r for r in base["counterparties"]}
    rows = [
        {
            "id": r["id"],
            "credit_spread_bps": r["credit_spread_bps"],
            "epe": r["epe"],
            "peak_pfe": r["peak_pfe"],
            "cva": r["cva"]["cva"],
            "epe_change": r["epe"] - before[r["id"]]["epe"],
            "cva_change": r["cva"]["cva"] - before[r["id"]]["cva"]["cva"],
        }
        for r in result["counterparties"]
    ]
    return {
        "status": "computed",
        "scenario": scenario.get("name"),
        "applied": applied,
        "how": {k: SCENARIO_APPLIED[k] for k in applied},
        "not_applied": not_applied,
        "parameters": {
            "factor_correlation": stressed.factor_correlation,
            "discount_rate": stressed.discount_rate,
        },
        "counterparties": rows,
        "totals": result["totals"],
        "change": {
            key: result["totals"][key] - base["totals"][key]
            for key in result["totals"]
            if key in base["totals"]
        },
        "note": (
            "Recomputed with the same seed, so the paths are the same and the change is "
            "the shocks' alone. " + MODEL
        ),
    }
