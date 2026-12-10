"""Closed-form models the market simulator's agents and reports use.

Pure functions, no state. Units are the simulation's: prices in the book's integer
price units (for example cents), quantities in shares, time in seconds. The
formulas and their sources are in docs/MARKET_SIMULATOR.md, "Models".

- Avellaneda, M. and Stoikov, S. (2008). High-frequency trading in a limit order
  book. Quantitative Finance 8(3), 217-224.
- Almgren, R. and Chriss, N. (2000/2001). Optimal execution of portfolio
  transactions. Journal of Risk 3(2), 5-39.
- The square-root impact law, as a reference curve only (for example Tóth et al.
  2011, Physical Review X 1, 021006).
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import NamedTuple

# ---------------------------------------------------------------- Avellaneda–Stoikov


class Quote(NamedTuple):
    reservation: float
    spread: float
    bid: int
    ask: int


def reservation_price(mid: float, inventory: float, gamma: float, sigma: float, remaining: float):
    """r = s - q * gamma * sigma^2 * (T - t)."""
    return mid - inventory * gamma * sigma * sigma * remaining


def optimal_spread(gamma: float, sigma: float, remaining: float, k: float) -> float:
    """delta_a + delta_b = gamma * sigma^2 * (T - t) + (2 / gamma) * ln(1 + gamma / k)."""
    if gamma <= 0 or k <= 0:
        raise ValueError("gamma and k must be positive")
    return gamma * sigma * sigma * remaining + (2.0 / gamma) * math.log1p(gamma / k)


def avellaneda_stoikov(
    mid: float,
    inventory: float,
    gamma: float,
    sigma: float,
    k: float,
    remaining: float,
    tick: int,
) -> Quote:
    """Quotes r -/+ spread / 2, the bid rounded down and the ask up to the tick.

    The finite-horizon approximation of Avellaneda and Stoikov (2008), with constant
    sigma and k. `inventory` is q in shares, `sigma` in price units per square-root
    second, `k` per price unit and `remaining` = T - t in seconds, floored at 0. The
    quotes are always at least one tick apart.
    """
    remaining = max(0.0, remaining)
    r = reservation_price(mid, inventory, gamma, sigma, remaining)
    spread = optimal_spread(gamma, sigma, remaining, k)
    bid = math.floor((r - spread / 2) / tick) * tick
    ask = math.ceil((r + spread / 2) / tick) * tick
    if ask - bid < tick:
        ask = bid + tick
    return Quote(r, spread, int(bid), int(ask))


# ---------------------------------------------------------------- execution schedules


def _lots(total: int, lot: int) -> int:
    if total <= 0 or lot <= 0 or total % lot:
        raise ValueError("the quantity must be a positive whole number of lots")
    return total // lot


def _round_half_up(value: Fraction) -> int:
    return math.floor(value + Fraction(1, 2))


def _children(lots: int, cumulative: list[Fraction], lot: int) -> list[int]:
    """child_j = R(L * F_j) - R(L * F_(j-1)) in lots, R rounding half up; F_N = 1."""
    out, before = [], 0
    for fraction in cumulative:
        target = _round_half_up(lots * fraction)
        out.append((target - before) * lot)
        before = target
    return out


def _exact(value: float | int) -> Fraction:
    """A configured number as the decimal it was written as (0.1 is 1/10, not binary)."""
    return Fraction(value) if isinstance(value, int) else Fraction(repr(float(value)))


def twap_schedule(total: int, slices: int, lot: int) -> list[int]:
    """Equal slices: F_j = j / N."""
    if slices < 1:
        raise ValueError("a schedule needs at least one slice")
    lots = _lots(total, lot)
    return _children(lots, [Fraction(j, slices) for j in range(1, slices + 1)], lot)


def vwap_schedule(total: int, profile: list[float], lot: int) -> list[int]:
    """Slices in proportion to a volume profile: F_j = sum(w_1..w_j) / sum(w)."""
    weights = [_exact(w) for w in profile]
    if not weights or any(w < 0 for w in weights) or sum(weights) <= 0:
        raise ValueError("a volume profile needs non-negative weights with a positive sum")
    lots, whole, running = _lots(total, lot), sum(weights), Fraction(0)
    cumulative = []
    for w in weights:
        running += w
        cumulative.append(running / whole)
    return _children(lots, cumulative, lot)


def pov_target(rate: float, others_volume: int, lot: int) -> int:
    """Own volume that makes `rate` of total volume, own volume included, in whole lots.

    own = rate * (others + own), so own = rate / (1 - rate) * others, rounded down.
    """
    rho = _exact(rate)
    if not 0 < rho < 1:
        raise ValueError("the participation rate must be between 0 and 1")
    return lot * math.floor(rho / (1 - rho) * others_volume / lot)


def almgren_chriss_kappa(
    horizon: float, slices: int, sigma: float, eta: float, gamma: float, risk_aversion: float
) -> float:
    """kappa from cosh(kappa tau) = 1 + kappa~^2 tau^2 / 2, kappa~^2 = lambda sigma^2 / eta~."""
    tau = horizon / slices
    eta_tilde = eta - gamma * tau / 2
    if eta_tilde <= 0:
        raise ValueError("eta - gamma * tau / 2 must be positive: use more slices or less gamma")
    kappa_tilde_sq = risk_aversion * sigma * sigma / eta_tilde
    kappa = math.acosh(1 + kappa_tilde_sq * tau * tau / 2) / tau
    if not math.isfinite(kappa):
        raise ValueError("kappa is not finite: lower risk_aversion or sigma, or raise eta")
    return kappa


def almgren_chriss_holdings(
    total: float,
    horizon: float,
    slices: int,
    sigma: float,
    eta: float,
    gamma: float,
    risk_aversion: float,
) -> list[float]:
    """Holdings x_0..x_N of the optimal liquidation trajectory, x_0 = X and x_N = 0.

    x_j = X sinh(kappa (T - t_j)) / sinh(kappa T), t_j = j tau (Almgren and Chriss,
    discrete-time solution with linear temporary impact eta and permanent impact
    gamma). With risk_aversion = 0 it is the straight line x_j = X (N - j) / N.

    The ratio is evaluated as exp(-kappa t_j) expm1(-2 kappa (T - t_j)) / expm1(-2 kappa T),
    the same value without sinh's overflow past kappa T of about 710.
    """
    if slices < 1 or horizon <= 0:
        raise ValueError("the horizon and the number of slices must be positive")
    kappa = almgren_chriss_kappa(horizon, slices, sigma, eta, gamma, risk_aversion)
    if kappa == 0:
        return [total * (slices - j) / slices for j in range(slices + 1)]
    tau, whole = horizon / slices, math.expm1(-2 * kappa * horizon)
    return [
        total * math.exp(-kappa * j * tau) * math.expm1(-2 * kappa * (horizon - j * tau)) / whole
        for j in range(slices + 1)
    ]


def almgren_chriss_schedule(
    total: int,
    horizon: float,
    slices: int,
    sigma: float,
    eta: float,
    gamma: float,
    risk_aversion: float,
    lot: int,
) -> list[int]:
    """Child quantities n_j = x_(j-1) - x_j in whole lots, rounded cumulatively."""
    if risk_aversion == 0:
        almgren_chriss_kappa(horizon, slices, sigma, eta, gamma, 0.0)  # validates eta~
        return twap_schedule(total, slices, lot)
    lots = _lots(total, lot)
    holdings = almgren_chriss_holdings(1.0, horizon, slices, sigma, eta, gamma, risk_aversion)
    cumulative = [Fraction(1 - x) for x in holdings[1:]]
    cumulative[-1] = Fraction(1)
    return _children(lots, cumulative, lot)


# ---------------------------------------------------------------- square-root impact


def square_root_cost_bps(quantity: float, volume: float, sigma: float, y: float = 1.0) -> float:
    """Expected cost Y * sigma * sqrt(Q / V), in basis points.

    sigma is the volatility over the period whose traded volume is V. A reference
    curve with assumed parameters, not a fitted model.
    """
    if volume <= 0:
        raise ValueError("the period's volume must be positive")
    return y * sigma * math.sqrt(max(0.0, quantity) / volume) * 1e4


def square_root_curve(sigma: float, participations: list[float], y: float = 1.0) -> list[dict]:
    return [
        {"participation": p, "cost_bps": square_root_cost_bps(p, 1.0, sigma, y)}
        for p in participations
    ]
