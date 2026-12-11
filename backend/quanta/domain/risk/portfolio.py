"""Positions, NAV, weights, exposures and concentration (PRD 7.2 A).

Valuation, in the portfolio's base currency:

- **By quantity.** Market value MV = quantity x price x fx_rate, where `fx_rate` is
  base-currency units per one unit of the position's currency: 1 for the base currency,
  and required for any other currency. A negative quantity is a short position.
- **By weight.** MV = weight x NAV, which needs `nav`. With a price, the quantity is
  MV / (price x fx_rate).
- **NAV.** When `nav` is given, cash = NAV - sum(MV). Otherwise NAV = sum(MV) + cash,
  with cash 0 by default. Cash, positive or borrowed, is in the base currency and
  earns nothing in M11. NAV must be positive.

Weights are w_i = MV_i / NAV. They reconcile: sum(w_i) = net exposure / NAV, sum(|w_i|) =
gross exposure / NAV, and sum(w_i) + cash / NAV = 1.

Return history, when given, holds one series per position: simple returns per period
(daily, 252 a year) of the position's asset in the base currency, all of one length.
The portfolio's return in period t is sum_i w_i r_i,t: constant weights, rebalanced to
the starting weights every period, with cash earning nothing.
"""

from __future__ import annotations

import math
from typing import Annotated, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ASSET_CLASSES = ("equity", "bond", "credit", "fx", "commodity", "other")
MAX_POSITIONS = 50
MIN_HISTORY = 20
MAX_HISTORY = 2520
# Positions x periods: bounds the stored row and every computation that reads it.
MAX_HISTORY_CELLS = 60_000

Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Identifier = Annotated[
    str, StringConstraints(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9._:\-]+$")
]
Return = Annotated[float, Field(gt=-1, le=10, allow_inf_nan=False)]


def _number(low: float, high: float, **extra):
    return Field(None, ge=low, le=high, allow_inf_nan=False, **extra)


class Position(BaseModel):
    """One holding. Give exactly one of `quantity` (with `price`) or `weight`.

    Sensitivities feed the hypothetical scenarios (`scenarios.py`):
    - `beta`: equity beta to the equity market (default 1 for equity, else 0);
    - `duration`: modified duration in years; `convexity` in years squared;
    - `spread_duration`: in years, for credit spread shocks;
    - `commodity_beta`: beta to the commodity shock (default 1 for commodities, else 0).
    """

    model_config = ConfigDict(extra="forbid")

    id: Identifier
    name: str | None = Field(None, max_length=120)
    asset_class: Literal["equity", "bond", "credit", "fx", "commodity", "other"]
    currency: Currency | None = None
    quantity: float | None = _number(-1e12, 1e12)
    price: float | None = Field(None, gt=0, le=1e9, allow_inf_nan=False)
    weight: float | None = _number(-10, 10)
    fx_rate: float | None = Field(None, gt=0, le=1e6, allow_inf_nan=False)
    beta: float | None = _number(-10, 10)
    duration: float | None = _number(-50, 100)
    convexity: float | None = _number(-1000, 10000)
    spread_duration: float | None = _number(-50, 100)
    commodity_beta: float | None = _number(-10, 10)
    sector: str | None = Field(None, min_length=1, max_length=80)
    # Finer than the sector (e.g. GICS industry). Kept out of the stored book while unset,
    # so a portfolio saved before it existed keeps its digest.
    industry: str | None = Field(None, min_length=1, max_length=80)
    security_id: str | None = Field(None, min_length=1, max_length=80)

    @model_validator(mode="after")
    def one_size(self):
        if (self.quantity is None) == (self.weight is None):
            raise ValueError(f"Position {self.id}: give exactly one of quantity or weight.")
        if self.quantity is not None and self.price is None:
            raise ValueError(f"Position {self.id}: a quantity needs a price.")
        return self


class History(BaseModel):
    """Per-period simple returns in the base currency, one series per position id."""

    model_config = ConfigDict(extra="forbid")

    dates: list[Annotated[str, StringConstraints(max_length=40)]] | None = Field(
        None, max_length=MAX_HISTORY
    )
    returns: dict[str, list[Return]]

    @model_validator(mode="after")
    def aligned(self):
        lengths = {len(series) for series in self.returns.values()}
        if len(lengths) != 1:
            raise ValueError("Every return series must have the same length.")
        (length,) = lengths
        if not MIN_HISTORY <= length <= MAX_HISTORY:
            raise ValueError(
                f"A return history needs {MIN_HISTORY} to {MAX_HISTORY} periods, not {length}."
            )
        if self.dates is not None and len(self.dates) != length:
            raise ValueError("`dates` must have one entry per return.")
        if length * len(self.returns) > MAX_HISTORY_CELLS:
            raise ValueError(f"A return history holds at most {MAX_HISTORY_CELLS} values.")
        return self


class PortfolioCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    base_currency: Currency = "USD"
    nav: float | None = Field(None, gt=0, le=1e13, allow_inf_nan=False)
    cash: float | None = _number(-1e13, 1e13)
    positions: list[Position] = Field(min_length=1, max_length=MAX_POSITIONS)
    history: History | None = None
    # Owner-checked link to a completed research run (services.risk).
    run_id: str | None = Field(None, min_length=1, max_length=80)

    @model_validator(mode="after")
    def consistent(self):
        ids = [p.id for p in self.positions]
        if len(set(ids)) != len(ids):
            raise ValueError("Position ids must be unique.")
        if self.nav is not None and self.cash is not None:
            raise ValueError("Give nav or cash, not both: cash is NAV minus the positions.")
        for p in self.positions:
            currency = p.currency or self.base_currency
            if p.weight is not None and self.nav is None:
                raise ValueError(f"Position {p.id} is given by weight, which needs nav.")
            if currency == self.base_currency and p.fx_rate not in (None, 1.0):
                raise ValueError(f"Position {p.id} is in the base currency: fx_rate must be 1.")
            if currency != self.base_currency and p.quantity is not None and p.fx_rate is None:
                raise ValueError(
                    f"Position {p.id} is in {currency}: give fx_rate "
                    f"({self.base_currency} per {currency})."
                )
        if self.history is not None and set(self.history.returns) != set(ids):
            raise ValueError("The history needs one return series per position, by id.")
        return self


def sensitivities(position: dict) -> tuple[dict, list[str]]:
    """The sensitivities a scenario uses, and the names that took a default."""
    cls = position["asset_class"]
    defaults = {
        "beta": 1.0 if cls == "equity" else 0.0,
        "duration": 0.0,
        "convexity": 0.0,
        "spread_duration": 0.0,
        "commodity_beta": 1.0 if cls == "commodity" else 0.0,
    }
    given = position.get("given") or {}
    resolved, defaulted = {}, []
    for name, default in defaults.items():
        if given.get(name) is None:
            resolved[name] = default
            defaulted.append(name)
        else:
            resolved[name] = float(given[name])
    return resolved, defaulted


def normalize(payload: PortfolioCreate) -> dict:
    """The stored form: valued positions, NAV, cash and history, in input order."""
    base = payload.base_currency
    rows = []
    for p in payload.positions:
        currency = p.currency or base
        fx = 1.0 if currency == base else p.fx_rate
        if p.quantity is not None:
            value = p.quantity * p.price * fx
            sizing = "quantity"
        else:
            value = p.weight * payload.nav
            sizing = "weight"
        rows.append((p, currency, fx, value, sizing))
    total = math.fsum(value for *_, value, _ in rows)
    if payload.nav is not None:
        nav, cash = float(payload.nav), float(payload.nav) - total
    else:
        cash = float(payload.cash or 0.0)
        nav = total + cash
    if not nav > 0:
        raise ValueError(f"NAV must be positive; these positions and cash give {nav:.2f}.")
    positions = []
    for p, currency, fx, value, sizing in rows:
        quantity = p.quantity
        if quantity is None and p.price is not None and fx:
            quantity = value / (p.price * fx)
        given = {
            name: getattr(p, name)
            for name in ("beta", "duration", "convexity", "spread_duration", "commodity_beta")
        }
        position = {
            "id": p.id,
            "name": p.name or p.id,
            "asset_class": p.asset_class,
            "currency": currency,
            "sizing": sizing,
            "quantity": quantity,
            "price": p.price,
            "fx_rate": fx,
            "market_value": value,
            "weight": value / nav,
            "sector": p.sector,
            "security_id": p.security_id,
            "given": given,
        }
        if p.industry is not None:
            position["industry"] = p.industry
        position["sensitivities"], position["defaulted"] = sensitivities(position)
        positions.append(position)
    history = None
    if payload.history is not None:
        history = {
            "dates": payload.history.dates,
            "returns": {p["id"]: list(payload.history.returns[p["id"]]) for p in positions},
        }
    return {
        "base_currency": base,
        "nav": nav,
        "cash": cash,
        "positions": positions,
        "history": history,
    }


def weights(book: dict) -> np.ndarray:
    return np.array([p["market_value"] / book["nav"] for p in book["positions"]], dtype=float)


def matrix(book: dict) -> np.ndarray | None:
    """The history as a T x n array, columns in position order, or None."""
    history = book.get("history")
    if not history:
        return None
    return np.array([history["returns"][p["id"]] for p in book["positions"]], dtype=float).T.copy()


def portfolio_returns(book: dict) -> np.ndarray | None:
    """sum_i w_i r_i,t per period: constant weights, cash earning nothing."""
    history = matrix(book)
    return None if history is None else history @ weights(book)


def _group(positions: list[dict], key: str, nav: float) -> dict:
    groups: dict[str, dict] = {}
    for p in positions:
        name = p.get(key) or "unassigned"
        entry = groups.setdefault(name, {"net": 0.0, "gross": 0.0})
        entry["net"] += p["market_value"]
        entry["gross"] += abs(p["market_value"])
    for entry in groups.values():
        entry["net_weight"] = entry["net"] / nav
        entry["gross_weight"] = entry["gross"] / nav
    return dict(sorted(groups.items()))


def exposures(book: dict) -> dict:
    """Long, short, gross and net exposure, leverage, and the reconciliation of weights.

    leverage = gross exposure / NAV. `fx` is the net exposure in each currency other
    than the base currency."""
    nav, positions = book["nav"], book["positions"]
    values = np.array([p["market_value"] for p in positions], dtype=float)
    long = math.fsum(v for v in values if v > 0)
    short = math.fsum(v for v in values if v < 0)
    gross, net = long - short, long + short
    w = weights(book)
    by_currency = _group(positions, "currency", nav)
    return {
        "nav": nav,
        "cash": book["cash"],
        "long": long,
        "short": short,
        "gross": gross,
        "net": net,
        "gross_to_nav": gross / nav,
        "net_to_nav": net / nav,
        "leverage": gross / nav,
        "cash_weight": book["cash"] / nav,
        "weights_sum": math.fsum(w),
        "abs_weights_sum": math.fsum(abs(w)),
        "by_asset_class": _group(positions, "asset_class", nav),
        "by_currency": by_currency,
        "by_sector": _group(positions, "sector", nav),
        "by_industry": _group(positions, "industry", nav),
        "fx": {
            currency: entry["net"]
            for currency, entry in by_currency.items()
            if currency != book["base_currency"]
        },
    }


def _hhi(values: list[float]) -> dict:
    total = math.fsum(values)
    if total <= 0:
        return {"hhi": None, "effective_number": None}
    shares = [v / total for v in values]
    hhi = math.fsum(s * s for s in shares)
    return {"hhi": hhi, "effective_number": 1 / hhi}


def concentration(book: dict, top: tuple[int, ...] = (1, 3, 5)) -> dict:
    """Herfindahl-Hirschman index of gross shares, effective number and top-n weights.

    Gross share s_i = |MV_i| / sum_j |MV_j|; HHI = sum_i s_i^2; effective number = 1 / HHI.
    Top-n weights are the n largest |w_i| (of NAV), summed. The same index is given by
    asset class, sector, industry and currency, from their gross exposures."""
    positions = book["positions"]
    gross = [abs(p["market_value"]) for p in positions]
    order = sorted(range(len(positions)), key=lambda i: (-gross[i], positions[i]["id"]))
    nav, total = book["nav"], math.fsum(gross)
    groups = {}
    for key in ("asset_class", "sector", "industry", "currency"):
        grouped = _group(positions, key, nav)
        groups[key] = _hhi([g["gross"] for g in grouped.values()])
    return {
        "positions": _hhi(gross),
        **{f"by_{key}": value for key, value in groups.items()},
        "top": {
            str(n): {
                "weight": math.fsum(gross[i] for i in order[:n]) / nav,
                "share_of_gross": math.fsum(gross[i] for i in order[:n]) / total if total else None,
                "ids": [positions[i]["id"] for i in order[:n]],
            }
            for n in top
            if n <= len(positions)
        },
        "largest": positions[order[0]]["id"] if positions else None,
    }
