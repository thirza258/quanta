"""Liquidity-adjusted risk (PRD 7.2 E; milestone M12).

Units: quantities and average daily volume (ADV) in units of the instrument; spreads
relative, (ask - bid) / mid; volatility a daily standard deviation of returns; days
are trading days; amounts in the portfolio's base currency.

- **Exogenous spread cost** (Bangia, Diebold, Schuermann and Stroughair). Liquidating
  at the bid (or buying back at the ask) costs half the spread. With the relative
  spread's mean mu_s and standard deviation sigma_s, the cost of liquidity is
  COL_i = 1/2 |MV_i| (mu_s,i + a sigma_s,i) and LVaR = VaR + sum_i COL_i. The paper
  chooses a for roughly 99 % coverage and finds it between 2.0 and 4.5 empirically,
  because spreads are far from normal; the default here is a = 3.
- **Time to liquidate** at a participation rate rho of ADV: D_i = |q_i| / (rho ADV_i).
- **Market impact** by the square-root law: a fraction Y sigma_i sqrt(|q_i| / ADV_i) of
  |MV_i|, with Y the impact coefficient (default 1, an order-of-magnitude choice, not a
  calibration). Spread over D days with sigma sqrt(D) and volume ADV x D, it gives the
  same figure: the law depends on the size traded, not on the schedule.
- **Book walk.** When a position's inputs carry an order-book snapshot (for example
  the visible L2 depth of an M9 `Book`, via `book_levels`), its cost of immediate
  liquidation is the walk of that depth from the mid: sell into the bids, or buy back
  from the asks, sum_j x_j |mid - p_j|. It replaces the spread and impact model for
  that position. Depth that runs out falls back to the parametric model, with a
  warning; nothing beyond the last level is extrapolated.
- **A stored market simulation (M10).** `config.simulation` names an owned simulation and
  the positions it describes. The service reads its L2 snapshots; `simulated_inputs`
  takes the spread inputs (mean and sample deviation of (ask - bid) / mid over every
  continuous-trading snapshot with both sides) and the depth of one such snapshot (the
  last, unless one is named). ADV and volatility stay the fixture's or the owner's: one
  simulated session is not a day's volume. The simulated price level is not the
  position's, so its walk is valued relative to the simulated mid: the cost is the
  walk's fraction of the notional at the mid, times |MV_i|. Every input used is recorded
  and labelled simulated.
- **Liquidation-period VaR.** Each position is sold in equal daily slices at the
  participation cap: on day t it still holds max(0, 1 - (t - 1) / D_i) of its value.
  Over the schedule the P&L is normal with mean sum_t x_t' mu and variance
  sum_t x_t' Sigma x_t (independent days), from the history's daily mean and covariance.
- **Commission.** With `commission_bps` c, each position pays c / 10,000 x |MV_i| to
  trade out, on top of the spread and impact (or the book walk). Unset, no commission
  is charged and the configuration is stored as it was before the setting existed.
- **Expected liquidation cost** = sum_i (1/2 |MV_i| mu_s,i + impact_i + commission_i),
  or the book walk plus commission. **Liquidation-adjusted loss** at alpha =
  liquidation-period VaR + sum_i (COL_i + impact_i + commission_i), or the book walk in
  place of COL_i + impact_i.

Positions without inputs are listed as not assessed: their cost is unknown, not zero.
"""

from __future__ import annotations

import math

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.stats import norm

from quanta.domain.risk import fixtures, portfolio, scenarios, tail

NATURE = "simulated_hypothetical"
OWNER_LABEL = (
    "Liquidity inputs supplied by the report's owner in its configuration: not verified "
    "by Quanta and not presented as market data."
)
CITATION = (
    "Bangia, A., Diebold, F. X., Schuermann, T. and Stroughair, J. D., 'Modeling "
    "Liquidity Risk, with Implications for Traditional Market Risk Measurement and "
    "Management', in Risk Management: The State of the Art, The New York University "
    "Salomon Center Series on Financial Markets and Institutions, Springer US (Kluwer "
    "Academic), Boston, pp. 3-13, doi:10.1007/978-1-4615-0791-8_1 (Crossref dates it "
    "2001, library catalogues 2002). Earlier as NYU Stern Finance working paper "
    "FIN-99-062 and Wharton Financial Institutions Center working paper 99-06 (1998-99)."
)
IMPACT_CITATION = (
    "Square-root impact law, e.g. Toth, B., Lemperiere, Y., Deremble, C., de Lataillade, "
    "J., Kockelkoren, J. and Bouchaud, J.-P. (2011), 'Anomalous Price Impact and the "
    "Critical Nature of Liquidity in Financial Markets', Physical Review X 1, 021006."
)
MAX_LEVELS = 500
SIMULATION_SOURCE = "market_simulation"
RELATIVE = "relative_to_simulated_mid"
MAX_LIQUIDATION_DAYS = 2520
BUY, SELL = 1, 2  # M9 order-book sides (docs/ORDER_BOOK.md)


class Level(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price: int = Field(ge=1, le=1_000_000_000)
    quantity: float = Field(gt=0, le=1e12, allow_inf_nan=False)


class BookSnapshot(BaseModel):
    """Visible depth, best first. Prices are integers in the book's price unit;
    `price_scale` is the number of those units per one unit of the position's currency
    (100 for cents). Quantities are in the position's units."""

    model_config = ConfigDict(extra="forbid")

    price_scale: int = Field(1, ge=1, le=1_000_000_000)
    bids: list[Level] = Field(min_length=1, max_length=MAX_LEVELS)
    asks: list[Level] = Field(min_length=1, max_length=MAX_LEVELS)

    @model_validator(mode="after")
    def ordered(self):
        bids = [level.price for level in self.bids]
        asks = [level.price for level in self.asks]
        if any(a <= b for a, b in zip(bids, bids[1:])):
            raise ValueError("Bids must be best first: strictly decreasing prices.")
        if any(b <= a for a, b in zip(asks, asks[1:])):
            raise ValueError("Asks must be best first: strictly increasing prices.")
        if bids[0] >= asks[0]:
            raise ValueError("The best bid must be below the best ask.")
        return self


class PositionLiquidity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    adv: float = Field(gt=0, le=1e15, allow_inf_nan=False)
    spread: float = Field(ge=0, le=1, allow_inf_nan=False)
    spread_std: float = Field(0.0, ge=0, le=1, allow_inf_nan=False)
    volatility: float | None = Field(None, gt=0, le=1, allow_inf_nan=False)
    book: BookSnapshot | None = None


class SimulatedBook(BaseModel):
    """Depth and spreads for `positions` from a stored market simulation's snapshots.

    `snapshot` is an index into the simulation's stored L2 snapshots; None takes the
    last continuous-trading snapshot with both sides."""

    model_config = ConfigDict(extra="forbid")

    simulation_id: str = Field(min_length=1, max_length=80)
    snapshot: int | None = Field(None, ge=0, le=1_000_000)
    positions: list[str] = Field(min_length=1, max_length=portfolio.MAX_POSITIONS)

    @model_validator(mode="after")
    def distinct(self):
        if len(set(self.positions)) != len(self.positions):
            raise ValueError("Positions fed by the simulation must be distinct.")
        return self


class LiquidityConfig(BaseModel):
    """Inputs by position id (or the synthetic fixture's) and the model's parameters.

    `simulation`, optional, replaces the spreads and depth of the positions it names with
    a stored market simulation's; those positions keep their ADV and volatility from the
    fixture or the owner's inputs."""

    model_config = ConfigDict(extra="forbid")

    fixture: bool = False
    positions: dict[str, PositionLiquidity] = Field(
        default_factory=dict, max_length=portfolio.MAX_POSITIONS
    )
    participation: float = Field(0.1, gt=0, le=1, allow_inf_nan=False)
    spread_multiple: float = Field(3.0, ge=0, le=10, allow_inf_nan=False)
    impact_coefficient: float = Field(1.0, ge=0, le=10, allow_inf_nan=False)
    # Explicit trading fee in basis points of |MV|; unset is none (and left out of the
    # stored configuration, so older digests hold).
    commission_bps: float | None = Field(None, ge=0, le=500, allow_inf_nan=False)
    use_book: bool = True
    simulation: SimulatedBook | None = None

    @model_validator(mode="after")
    def one_source(self):
        if self.fixture and self.positions:
            raise ValueError("Give liquidity inputs or use the fixture's, not both.")
        return self


# ---------------------------------------------------------------- formulas


def days_to_liquidate(quantity: float, participation: float, adv: float) -> float | None:
    """|q| / (rho x ADV), in trading days; None without volume (it cannot be liquidated)."""
    if adv <= 0:
        return None
    return abs(quantity) / (participation * adv)


def impact_fraction(quantity: float, adv: float, sigma: float, coefficient: float) -> float | None:
    """Square-root law: Y sigma sqrt(|q| / ADV), a fraction of the position's value; None
    without volume."""
    if adv <= 0:
        return None
    return coefficient * sigma * math.sqrt(abs(quantity) / adv)


def spread_cost(value: float, spread: float, spread_std: float, multiple: float) -> float:
    """Bangia et al.: 1/2 |MV| (mu_s + a sigma_s), with relative spreads."""
    return 0.5 * abs(value) * (spread + multiple * spread_std)


def book_levels(depth, price_scale: int = 1) -> dict:
    """A snapshot from M9 L2 levels (`Book.depth(public=True)`): visible quantity only.

    Each level is (side, price, visible, total, orders) with side 1 = buy and 2 = sell,
    bids best first then asks best first. Hidden and reserve quantity are left out: a
    liquidating trader cannot see them."""
    bids, asks = [], []
    for level in depth:
        side, price, visible = level[0], level[1], level[2]
        if visible <= 0:
            continue
        (bids if side == BUY else asks).append({"price": int(price), "quantity": float(visible)})
    return {"price_scale": price_scale, "bids": bids, "asks": asks}


def walk_book(snapshot, quantity: float) -> dict:
    """Cost of liquidating `quantity` at once against the depth (module docstring).

    A long position (quantity > 0) sells into the bids, a short one buys from the asks.
    The cost is in the position's currency, measured from the mid."""
    book = snapshot if isinstance(snapshot, BookSnapshot) else BookSnapshot.model_validate(snapshot)
    scale = book.price_scale
    mid = (book.bids[0].price + book.asks[0].price) / 2
    levels = book.bids if quantity > 0 else book.asks
    remaining, cost, notional, used = abs(quantity), 0.0, 0.0, 0
    for level in levels:
        if remaining <= 0:
            break
        take = min(remaining, level.quantity)
        cost += take * abs(mid - level.price)
        notional += take * level.price
        remaining -= take
        used += 1
    filled = abs(quantity) - remaining
    return {
        "side": "sell" if quantity > 0 else "buy",
        "mid": mid / scale,
        "quantity": abs(quantity),
        "filled": filled,
        "unfilled": remaining,
        "complete": remaining <= 0,
        "levels_used": used,
        "average_price": notional / filled / scale if filled else None,
        "cost": cost / scale,
        "cost_fraction": cost / (filled * mid) if filled else None,
    }


def _usable(row: dict) -> bool:
    """A book one can trade against: continuous trading, a bid and an ask. Call-phase
    snapshots hold the auction's orders, which may cross."""
    return row.get("phase") == "continuous" and bool(row.get("bids")) and bool(row.get("asks"))


def simulated_inputs(rows: list[dict], price_scale: int, snapshot: int | None = None) -> dict:
    """Spreads and depth from a market simulation's stored L2 snapshots.

    `rows` are the snapshots as stored (`time_ms`, `phase`, `bids`, `asks`, ...; each
    side `[price, visible quantity]` best first). The spread inputs are the mean and the
    sample standard deviation (ddof = 1; 0 for one snapshot) of (ask - bid) / mid over
    every usable snapshot; the depth is the named snapshot's, else the last usable one's.
    Raises ValueError when there is no usable snapshot or the named one is not usable."""
    usable = [i for i, row in enumerate(rows) if _usable(row)]
    if not usable:
        raise ValueError("The simulation has no continuous-trading snapshot with a bid and an ask.")
    if snapshot is None:
        index, selected = usable[-1], "last usable"
    else:
        if snapshot >= len(rows):
            raise ValueError(
                f"The simulation stored {len(rows)} snapshots; snapshot {snapshot} does not exist."
            )
        if not _usable(rows[snapshot]):
            raise ValueError(
                f"Snapshot {snapshot} was taken in the {rows[snapshot]['phase']} phase or "
                "has an empty side: choose a continuous-trading snapshot with a bid and an "
                "ask."
            )
        index, selected = snapshot, "named"
    spreads = []
    for i in usable:
        bid, ask = rows[i]["bids"][0][0], rows[i]["asks"][0][0]
        spreads.append((ask - bid) / ((ask + bid) / 2))
    row = rows[index]
    book = BookSnapshot.model_validate(
        {
            "price_scale": price_scale,
            "bids": [{"price": int(p), "quantity": float(q)} for p, q in row["bids"] if q > 0],
            "asks": [{"price": int(p), "quantity": float(q)} for p, q in row["asks"] if q > 0],
        }
    )
    return {
        "spread": float(np.mean(spreads)),
        "spread_std": float(np.std(spreads, ddof=1)) if len(spreads) > 1 else 0.0,
        "spread_snapshots": len(spreads),
        "snapshot": {
            "index": index,
            "time_ms": row["time_ms"],
            "phase": row["phase"],
            "selected": selected,
        },
        "book": book.model_dump(),
        "mid": (book.bids[0].price + book.asks[0].price) / 2 / price_scale,
    }


def schedule(days: np.ndarray) -> np.ndarray:
    """T x n fractions still held on each day: max(0, 1 - (t - 1) / D_i), t = 1..ceil(max D)."""
    horizon = max(1, math.ceil(float(np.max(days)) - 1e-12)) if len(days) else 1
    t = np.arange(1, horizon + 1, dtype=float)[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        held = 1 - (t - 1) / np.where(days > 0, days, 1)
    held = np.where(days[None, :] > 0, held, np.where(t == 1, 1.0, 0.0))
    return np.clip(held, 0.0, 1.0)


def liquidation_var(values, days, mu, cov, alphas, nav: float) -> dict:
    """Normal VaR and ES of the P&L while liquidating on the schedule (module docstring)."""
    values = np.asarray(values, dtype=float)
    exposures = schedule(np.asarray(days, dtype=float)) * values
    mean = float(np.sum(exposures @ np.asarray(mu, dtype=float)))
    variance = float(np.einsum("ti,ij,tj->", exposures, np.atleast_2d(cov), exposures))
    sigma = math.sqrt(max(variance, 0.0))
    rows = []
    for alpha in alphas:
        z = float(norm.ppf(alpha))
        var = -mean + sigma * z
        es = -mean + sigma * float(norm.pdf(z)) / (1 - alpha)
        rows.append(
            {
                "confidence": alpha,
                "var_amount": var,
                "es_amount": es,
                "var": var / nav,
                "es": es / nav,
            }
        )
    return {
        "days": int(exposures.shape[0]),
        "mean_pnl": mean,
        "sigma": sigma,
        "risk": rows,
    }


# ---------------------------------------------------------------- the section


def _inputs(config: LiquidityConfig) -> tuple[dict, str, str]:
    if config.fixture:
        return (
            {k: PositionLiquidity.model_validate(v) for k, v in fixtures.LIQUIDITY.items()},
            "synthetic_fixture",
            fixtures.LIQUIDITY_LABEL,
        )
    return dict(config.positions), "owner", OWNER_LABEL


def _with_simulation(
    book: dict, inputs: dict, source: str, config: LiquidityConfig, simulated: dict | None
) -> tuple[dict, dict]:
    """The inputs with the simulated positions' spreads and depth, and each position's
    source."""
    sources = {p["id"]: source for p in book["positions"] if p["id"] in inputs}
    if config.simulation is None:
        return inputs, sources
    if simulated is None:
        raise ValueError("The simulation named in the liquidity configuration was not read.")
    held = {p["id"] for p in book["positions"]}
    unknown = sorted(set(config.simulation.positions) - held)
    if unknown:
        raise ValueError(
            f"The simulation is mapped to positions not in the portfolio: {', '.join(unknown)}."
        )
    merged = dict(inputs)
    for position_id in config.simulation.positions:
        base = inputs.get(position_id)
        if base is None:
            raise ValueError(
                f"{position_id} takes its depth and spreads from the simulation but has no "
                "ADV: a simulated session is not a day's volume, so give its adv (and "
                "optionally volatility) in liquidity.positions, or use the fixture's inputs."
            )
        merged[position_id] = PositionLiquidity(
            adv=base.adv,
            spread=simulated["spread"],
            spread_std=simulated["spread_std"],
            volatility=base.volatility,
            book=BookSnapshot.model_validate(simulated["book"]),
        )
        sources[position_id] = SIMULATION_SOURCE
    return merged, sources


def _assess(
    book: dict,
    history,
    inputs: dict,
    config: LiquidityConfig,
    *,
    sources: dict | None = None,
    participation: float,
    spread_multiplier: float = 1.0,
    adv_multiplier: float = 1.0,
    vol_multiplier: float = 1.0,
    use_book: bool,
    warnings: list,
) -> dict:
    rows, missing = [], []
    for i, p in enumerate(book["positions"]):
        given = inputs.get(p["id"])
        value = p["market_value"]
        if given is None:
            missing.append({"id": p["id"], "reason": "No liquidity inputs for this position."})
            continue
        spread, spread_std = given.spread * spread_multiplier, given.spread_std * spread_multiplier
        adv = given.adv * adv_multiplier
        row = {
            "id": p["id"],
            "market_value": value,
            "quantity": p["quantity"],
            "adv": adv,
            "spread": spread,
            "spread_std": spread_std,
            "spread_cost": spread_cost(value, spread, spread_std, config.spread_multiple),
            "expected_spread_cost": spread_cost(value, spread, 0.0, 0.0),
            "days_to_liquidate": None,
            "volatility": None,
            "volatility_source": None,
            "impact_fraction": None,
            "impact_cost": None,
            "book": None,
            "input_source": (sources or {}).get(p["id"]),
            "cost_model": "parametric",
            "liquidatable": None,
            "not_assessed": [],
        }
        q = p["quantity"]
        if q is None:
            row["not_assessed"].append(
                "Sized by weight without a price, so it has no quantity: days to liquidate "
                "and impact need one."
            )
        elif adv <= 0:
            row["liquidatable"] = False
            row["not_assessed"].append(
                "No volume after the stress: it cannot be liquidated at any participation "
                "rate, so its days to liquidate and impact are undefined (null)."
            )
        else:
            row["liquidatable"] = True
            row["days_to_liquidate"] = days_to_liquidate(q, participation, adv)
            sigma = given.volatility
            row["volatility_source"] = "input"
            if sigma is None and history is not None:
                sigma = float(np.std(history[:, i], ddof=1))
                row["volatility_source"] = "history (sample, ddof = 1)"
            if sigma is None:
                row["volatility_source"] = None
                row["not_assessed"].append(
                    "No volatility for the impact model: give `volatility` or a history."
                )
            else:
                sigma *= vol_multiplier
                row["volatility"] = sigma
                row["impact_fraction"] = impact_fraction(q, adv, sigma, config.impact_coefficient)
                row["impact_cost"] = abs(value) * row["impact_fraction"]
            if use_book and given.book is not None and q != 0:
                walked = walk_book(given.book, q)
                if row["input_source"] == SIMULATION_SOURCE:
                    # The simulated price level is not the position's: value the walk
                    # as a fraction of the notional at the simulated mid.
                    walked["valuation"] = RELATIVE
                    walked["cost_base"] = (
                        walked["cost_fraction"] * abs(value)
                        if walked["cost_fraction"] is not None
                        else 0.0
                    )
                else:
                    walked["valuation"] = "position_currency"
                    walked["cost_base"] = walked["cost"] * p["fx_rate"]
                row["book"] = walked
                if walked["complete"]:
                    row["cost_model"] = "book"
                else:
                    warnings.append(
                        f"{p['id']}: the book's visible depth covers {walked['filled']:g} of "
                        f"{walked['quantity']:g} units; the parametric model is used instead."
                    )
        commission = abs(value) * (config.commission_bps or 0.0) / 10_000
        row["commission_cost"] = commission
        if row["cost_model"] == "book":
            row["expected_cost"] = row["book"]["cost_base"] + commission
            row["adjusted_cost"] = row["book"]["cost_base"] + commission
        elif row["impact_cost"] is not None:
            row["expected_cost"] = row["expected_spread_cost"] + row["impact_cost"] + commission
            row["adjusted_cost"] = row["spread_cost"] + row["impact_cost"] + commission
        else:
            row["expected_cost"] = None
            row["adjusted_cost"] = None
        rows.append(row)
    gross = math.fsum(abs(p["market_value"]) for p in book["positions"])
    complete = [r for r in rows if r["expected_cost"] is not None]
    days = [r["days_to_liquidate"] for r in rows if r["days_to_liquidate"] is not None]
    every = len(complete) == len(book["positions"])
    covered = math.fsum(abs(r["market_value"]) for r in complete)
    totals = {
        "spread_cost": math.fsum(r["spread_cost"] for r in rows),
        "expected_spread_cost": math.fsum(r["expected_spread_cost"] for r in rows),
        "impact_cost": math.fsum(r["impact_cost"] or 0.0 for r in complete),
        "commission_cost": math.fsum(r["commission_cost"] for r in complete),
        "expected_cost": math.fsum(r["expected_cost"] for r in complete),
        "adjusted_cost": math.fsum(r["adjusted_cost"] for r in complete),
        "max_days_to_liquidate": max(days) if days else None,
    }
    totals["expected_cost_fraction"] = totals["expected_cost"] / book["nav"]
    coverage = {
        "complete": every,
        "assessed_share_of_gross": covered / gross if gross else None,
        "not_assessed": missing
        + [
            {"id": r["id"], "reason": " ".join(r["not_assessed"])}
            for r in rows
            if r["not_assessed"]
        ],
    }
    if not every:
        warnings.append(
            "Liquidity totals cover "
            f"{coverage['assessed_share_of_gross'] or 0:.1%} of gross exposure: the costs of "
            "positions not assessed are unknown, not zero."
        )
    return {
        "positions": rows,
        "totals": totals,
        "coverage": coverage,
        "participation": participation,
    }


def _lvar(var_rows: dict, cost: float, nav: float) -> dict:
    out = {}
    for method, rows in var_rows.items():
        out[method] = [
            {
                "confidence": row["confidence"],
                "var_amount": row["var_amount"],
                "spread_cost_amount": cost,
                "lvar_amount": row["var_amount"] + cost,
                "lvar": (row["var_amount"] + cost) / nav,
                "liquidity_share": cost / (row["var_amount"] + cost)
                if row["var_amount"] + cost
                else None,
            }
            for row in rows
        ]
    return out


def _liquidation(assessed: dict, book: dict, history, cov, alphas) -> dict:
    rows = assessed["positions"]
    if history is None:
        return {
            "status": "unavailable",
            "reason": "Needs a return history for the daily covariance.",
        }
    if not assessed["coverage"]["complete"]:
        return {
            "status": "unavailable",
            "reason": "Every position needs days to liquidate and a cost; see coverage.",
        }
    days = np.array([r["days_to_liquidate"] for r in rows], dtype=float)
    if np.max(days, initial=0.0) > MAX_LIQUIDATION_DAYS:
        return {
            "status": "unavailable",
            "reason": f"Liquidation takes more than {MAX_LIQUIDATION_DAYS} days.",
        }
    values = np.array([r["market_value"] for r in rows], dtype=float)
    mu = history.mean(axis=0)
    found = liquidation_var(values, days, mu, cov, alphas, book["nav"])
    cost = assessed["totals"]["adjusted_cost"]
    found["adjusted_loss"] = [
        {
            "confidence": row["confidence"],
            "liquidation_var_amount": row["var_amount"],
            "cost_amount": cost,
            "loss_amount": row["var_amount"] + cost,
            "loss": (row["var_amount"] + cost) / book["nav"],
        }
        for row in found["risk"]
    ]
    return {"status": "computed", **found}


def stress_parameters(scenario: dict | None, config: LiquidityConfig) -> dict | None:
    """How a scenario changes liquidity, or None when it changes nothing here."""
    if scenario is None:
        return None
    shocks = scenario.get("shocks") or {}
    constraints = scenario.get("constraints") or {}
    if "market_liquidity" not in shocks and not constraints:
        return None
    adv = constraints.get("adv_multiplier")
    adv_source = "constraints.adv_multiplier"
    if adv is None and "market_liquidity" in shocks:
        adv, adv_source = 1 + shocks["market_liquidity"], "1 + shocks.market_liquidity"
    return {
        "spread_multiplier": constraints.get("spread_multiplier", 1.0),
        "adv_multiplier": 1.0 if adv is None else adv,
        "adv_multiplier_source": adv_source if adv is not None else "none",
        "participation": constraints.get("max_participation_rate", config.participation),
        "liquidation_horizon_days": constraints.get("liquidation_horizon_days"),
        "volatility_multiplier": shocks.get("volatility", 1.0),
        "correlation": shocks.get("correlation"),
    }


def analyse(
    book: dict,
    history,
    config: LiquidityConfig,
    var_rows: dict,
    alphas,
    horizon: int,
    scenario: dict | None,
    warnings: list,
    simulated: dict | None = None,
) -> dict:
    """The liquidity section of a report. `var_rows` maps each computed VaR method to
    its rows (confidence, var_amount). `simulated` is what the service read from the
    simulation that `config.simulation` names: `simulated_inputs` plus its record."""
    inputs, source, label = _inputs(config)
    unknown = sorted(set(inputs) - {p["id"] for p in book["positions"]})
    if unknown and source == "owner":
        raise ValueError(
            f"Liquidity inputs name positions not in the portfolio: {', '.join(unknown)}."
        )
    inputs, sources = _with_simulation(book, inputs, source, config, simulated)
    record = None
    if config.simulation is not None:
        record = {
            **simulated["record"],
            "snapshot": simulated["snapshot"],
            "price_scale": simulated["book"]["price_scale"],
            "positions": list(config.simulation.positions),
            "spread": simulated["spread"],
            "spread_std": simulated["spread_std"],
            "spread_snapshots": simulated["spread_snapshots"],
            "mid": simulated["mid"],
            "simulated": True,
        }
        label = (
            f"{label} Depth and spreads of {', '.join(config.simulation.positions)} come "
            f"from simulated market {simulated['record']['simulation_id']} (simulated, not "
            "market data); their ADV and volatility do not."
        )
    nav = book["nav"]
    cov = None if history is None else np.atleast_2d(np.cov(history, rowvar=False, ddof=1))
    base = _assess(
        book,
        history,
        inputs,
        config,
        sources=sources,
        participation=config.participation,
        use_book=config.use_book,
        warnings=warnings,
    )
    base["lvar"] = _lvar(var_rows, base["totals"]["spread_cost"], nav)
    base["liquidation"] = _liquidation(base, book, history, cov, alphas)
    stress = stress_parameters(scenario, config)
    stressed = None
    if stress is not None:
        stressed = _assess(
            book,
            history,
            inputs,
            config,
            sources=sources,
            participation=stress["participation"],
            spread_multiplier=stress["spread_multiplier"],
            adv_multiplier=stress["adv_multiplier"],
            vol_multiplier=stress["volatility_multiplier"],
            use_book=False,
            warnings=warnings,
        )
        stressed["parameters"] = stress
        stressed_cov = None
        if history is not None:
            stressed_cov = scenarios.stressed_covariance(cov, scenario["shocks"])
            w = portfolio.weights(book)
            mu_p = float(w @ history.mean(axis=0))
            sigma = math.sqrt(max(float(w @ stressed_cov @ w), 0.0))
            rows = []
            for alpha in alphas:
                found = tail.normal(mu_p, sigma, alpha, horizon)
                rows.append({"confidence": alpha, "var_amount": found["var"] * nav})
            stressed["lvar"] = _lvar(
                {"parametric_stressed": rows}, stressed["totals"]["spread_cost"], nav
            )
        else:
            stressed["lvar"] = {}
        stressed["liquidation"] = _liquidation(stressed, book, history, stressed_cov, alphas)
        horizon_days = stress["liquidation_horizon_days"]
        beyond = []
        if horizon_days is not None:
            for row in stressed["positions"]:
                d, q = row["days_to_liquidate"], row["quantity"]
                if q is None or q == 0:
                    continue
                if row["adv"] <= 0:
                    beyond.append(
                        {
                            "id": row["id"],
                            "days_to_liquidate": None,
                            "feasible": False,
                            "reason": "No volume after the stress: it cannot be liquidated.",
                        }
                    )
                elif d > horizon_days:
                    sold = horizon_days * stress["participation"] * row["adv"]
                    remaining = abs(q) - sold
                    beyond.append(
                        {
                            "id": row["id"],
                            "days_to_liquidate": d,
                            "remaining_quantity": remaining,
                            "remaining_value": abs(row["market_value"]) * remaining / abs(q),
                            "required_participation": abs(q) / (horizon_days * row["adv"]),
                            "feasible": abs(q) / (horizon_days * row["adv"]) <= 1,
                        }
                    )
        stressed["beyond_horizon"] = beyond
        stressed["note"] = (
            "Stressed: spreads x spread_multiplier, ADV x adv_multiplier, participation "
            "capped by the scenario, the impact volatility x the volatility shock and the "
            "covariance stressed as in the stressed VaR. The book snapshot describes today's "
            "depth, so stressed costs use the parametric model."
        )
    return {
        "status": "computed",
        "nature": NATURE,
        "label": label,
        "inputs": {
            "source": source,
            "label": label,
            "positions": {k: v.model_dump(exclude_none=True) for k, v in sorted(inputs.items())},
            "simulation": record,
        },
        "parameters": {
            "participation": config.participation,
            "spread_multiple": config.spread_multiple,
            "impact_coefficient": config.impact_coefficient,
            "commission_bps": config.commission_bps,
            "use_book": config.use_book,
        },
        **base,
        "stressed": stressed,
        "methodology": methodology(config),
        "assumptions": ASSUMPTIONS,
        "limitations": LIMITATIONS,
    }


ASSUMPTIONS = [
    "Spreads are relative, (ask - bid) / mid; liquidating costs half the spread.",
    "Liquidation proceeds in equal daily slices at the participation cap; ADV is constant.",
    "Days are independent and the daily mean and covariance are the history's.",
    "The square-root law with one coefficient Y for every position; no permanent "
    "impact, no decay and no interaction between positions.",
    "A book snapshot is walked at once against its visible depth, with no "
    "replenishment and no hidden or reserve liquidity.",
    "A simulated book stands for the position's market: its depth in units, its prices "
    "relative to its mid; one simulated session is not taken as a day's volume.",
]
LIMITATIONS = [
    "Liquidity inputs are synthetic or owner-supplied, not market data.",
    "The scaling a of the spread volatility is a stated choice; Bangia et al. find 2.0 "
    "to 4.5 for roughly 99 % coverage, depending on the market.",
    "The impact coefficient Y is not calibrated; real impact depends on the market, the "
    "trader and the schedule.",
    "LVaR adds the spread cost to the VaR of each method; it does not model the "
    "dependence between spreads and prices.",
    "Stress multipliers are hypothetical, not calibrated to any period.",
]


def methodology(config: LiquidityConfig) -> dict:
    return {
        "lvar": (
            "LVaR = VaR + sum_i 1/2 |MV_i| (mu_s,i + a sigma_s,i), relative spreads, "
            f"a = {config.spread_multiple:g} for every confidence level."
        ),
        "citation": CITATION,
        "days_to_liquidate": (
            f"D_i = |q_i| / (rho ADV_i), rho = {config.participation:g} unless a scenario caps it."
        ),
        "impact": (
            f"Square-root law: Y sigma_i sqrt(|q_i| / ADV_i) of |MV_i|, "
            f"Y = {config.impact_coefficient:g}, sigma daily (input, else the history's)."
        ),
        "impact_citation": IMPACT_CITATION,
        "book": (
            "Optional: walk the visible depth from the mid, sum_j x_j |mid - p_j| / "
            "price_scale, converted at the position's fx_rate; it replaces the spread and "
            "impact model for that position when the depth suffices."
        ),
        "liquidation_var": (
            "Normal VaR of sum_t x_t' r_t with x_t,i = MV_i max(0, 1 - (t - 1) / D_i): mean "
            "sum_t x_t' mu, variance sum_t x_t' Sigma x_t. It follows the liquidation "
            "schedule, not the report's horizon_days."
        ),
        "expected_cost": (
            "sum_i (1/2 |MV_i| mu_s,i + impact_i + commission_i), or the book walk plus commission."
        ),
        "commission": (
            "None charged: no commission_bps given."
            if not config.commission_bps
            else f"commission_i = {config.commission_bps:g} / 10,000 x |MV_i|, every "
            "assessed position, on top of the spread and impact or the book walk."
        ),
        "simulation": None
        if config.simulation is None
        else (
            f"Positions {', '.join(config.simulation.positions)}: mu_s and sigma_s are the "
            "mean and sample deviation (ddof = 1) of (ask - bid) / mid over every "
            "continuous-trading snapshot of stored simulation "
            f"{config.simulation.simulation_id} with both sides; the depth is "
            + (
                "the last such snapshot's"
                if config.simulation.snapshot is None
                else f"snapshot {config.simulation.snapshot}'s"
            )
            + ", walked from its mid and valued as a fraction of the notional at the "
            "simulated mid, times |MV_i|. ADV and volatility are not taken from the "
            "simulation."
        ),
        "adjusted_loss": (
            "Liquidation-period VaR + sum_i (COL_i + impact_i + commission_i), or the book "
            "walk in place of COL_i + impact_i."
        ),
        "scenario": (
            "spread_multiplier scales mu_s and sigma_s; ADV is multiplied by "
            "constraints.adv_multiplier, else by 1 + shocks.market_liquidity; "
            "max_participation_rate replaces rho; positions needing more than "
            "liquidation_horizon_days are listed with what remains unsold."
        ),
    }
