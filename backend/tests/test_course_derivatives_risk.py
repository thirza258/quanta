# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the derivatives-risk lessons (28.1-28.9).

Each expected figure is computed from its definition with numpy or scipy, not copied from the
lesson. Each worksheet runs exactly as the lesson page runs it (guided Python runtime, or a C17
compile and run), and must print the same figures to the precision it prints them."""

import re
import shutil
import subprocess

import pytest
from quanta.domain.analytics import DatasetParams, generate, strategy_data
from quanta.domain.catalog import CATALOG, LESSONS
from quanta.execution.runner import run

NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
C_IDS = []


def _independent_28_1():
    import numpy as np
    from scipy.optimize import brentq
    from scipy.stats import norm

    S, K, T, vol, r, q = 100.0, 105.0, 0.5, 0.20, 0.03, 0.0

    def call(s, v):
        a = (np.log(s / K) + (r - q + 0.5 * v * v) * T) / (v * np.sqrt(T))
        return s * np.exp(-q * T) * norm.cdf(a) - K * np.exp(-r * T) * norm.cdf(a - v * np.sqrt(T))

    d1 = (np.log(S / K) + (r - q + 0.5 * vol**2) * T) / (vol * np.sqrt(T))
    d2 = d1 - vol * np.sqrt(T)
    c = call(S, vol)
    p = K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)
    delta = norm.cdf(d1)
    gamma = norm.pdf(d1) / (S * vol * np.sqrt(T))
    vega = S * norm.pdf(d1) * np.sqrt(T)
    theta = -S * norm.pdf(d1) * vol / (2 * np.sqrt(T)) - r * K * np.exp(-r * T) * norm.cdf(d2)
    theta_p = -S * norm.pdf(d1) * vol / (2 * np.sqrt(T)) + r * K * np.exp(-r * T) * norm.cdf(-d2)
    iv = brentq(lambda v: call(S, v) - 5.0, 1e-4, 4.0, xtol=1e-14)
    n = -10000

    # Fat-tailed market: a 0.75/0.25 mixture of lognormal terminal laws with variances 0.02 and 0.10.
    def euro(k, v, kind):
        a = (np.log(S / k) + (r - q + 0.5 * v * v) * T) / (v * np.sqrt(T))
        b = a - v * np.sqrt(T)
        if kind == "call":
            return S * np.exp(-q * T) * norm.cdf(a) - k * np.exp(-r * T) * norm.cdf(b)
        return k * np.exp(-r * T) * norm.cdf(-b) - S * np.exp(-q * T) * norm.cdf(-a)

    weights, variances = np.array([0.75, 0.25]), np.array([0.02, 0.10])

    def mixed(k, kind):
        return float(sum(w * euro(k, np.sqrt(s2), kind) for w, s2 in zip(weights, variances)))

    def iv_of(price, k, kind):
        return brentq(lambda v: euro(k, v, kind) - price, 1e-4, 3.0, xtol=1e-14)

    m105, m80, m125, m100 = mixed(105.0, "call"), mixed(80.0, "put"), mixed(125.0, "call"), mixed(100.0, "call")
    return {
        "Fat tails: 105 call worth:": m105,
        "Fat tails: BSM 105 call at 20% minus true value:": c - m105,
        "Fat tails: 80 put worth:": m80,
        "Fat tails: BSM 80 put at 20%:": euro(80.0, vol, "put"),
        "Fat tails: 125 call worth:": m125,
        "Fat tails: BSM 125 call at 20%:": euro(125.0, vol, "call"),
        "Fat tails: implied vol K=80 percent:": iv_of(m80, 80.0, "put") * 100,
        "Fat tails: implied vol K=100 percent:": iv_of(m100, 100.0, "call") * 100,
        "Fat tails: implied vol K=125 percent:": iv_of(m125, 125.0, "call") * 100,
        "d1:": d1,
        "d2:": d2,
        "Call price:": c,
        "Put price:": p,
        "Parity right side:": S - K * np.exp(-r * T),
        "Call delta:": delta,
        "Put delta:": delta - 1,
        "Gamma:": gamma,
        "Vega per vol point:": vega / 100,
        "Call theta per year:": theta,
        "Call theta per calendar day:": theta / 365,
        "Put theta per year:": theta_p,
        "Call rho per 1% rate:": K * T * np.exp(-r * T) * norm.cdf(d2) / 100,
        "Put rho per 1% rate:": -K * T * np.exp(-r * T) * norm.cdf(-d2) / 100,
        "Gamma term:": 0.5 * vol**2 * S**2 * gamma,
        "Implied volatility percent:": iv * 100,
        "Book delta in shares:": n * delta,
        "Book vega per vol point:": n * vega / 100,
        "Full repricing P&L for -10:": n * (call(90.0, vol) - c),
        "Full repricing P&L for +10:": n * (call(110.0, vol) - c),
        "Delta-gamma P&L for +10:": n * (delta * 10 + 0.5 * gamma * 100),
    }


def _independent_28_2():
    import numpy as np
    from scipy.stats import norm

    S, K, T, vol, r = 100.0, 100.0, 1.0, 0.25, 0.03
    d1 = (np.log(S / K) + (r + 0.5 * vol**2) * T) / (vol * np.sqrt(T))
    bs = K * np.exp(-r * T) * norm.cdf(-(d1 - vol * np.sqrt(T))) - S * norm.cdf(-d1)

    def tree(N, american, record=None):
        dt = T / N
        up = np.exp(vol * np.sqrt(dt))
        prob = (np.exp(r * dt) - 1 / up) / (up - 1 / up)
        prices = S * up ** (2.0 * np.arange(N + 1) - N)
        values = np.maximum(K - prices, 0.0)
        info = {}
        for i in range(N - 1, -1, -1):
            values = np.exp(-r * dt) * (prob * values[1:] + (1 - prob) * values[:-1])
            prices = prices[:-1] * up
            if american:
                exercise = K - prices
                if i == record:
                    info["boundary"] = prices[exercise > values].max()
                values = np.maximum(values, exercise)
            if i == 1:
                info["delta"] = (values[1] - values[0]) / (S * up - S / up)
        return values[0], info

    def trinomial(N, american):
        dt = T / N
        dx = np.sqrt(3.0) * vol * np.sqrt(dt)
        nu = r - 0.5 * vol**2
        m2 = (vol**2 * dt + (nu * dt) ** 2) / dx**2
        pu, pd, pm = 0.5 * (m2 + nu * dt / dx), 0.5 * (m2 - nu * dt / dx), 1 - m2
        grid = np.arange(-N, N + 1)
        values = np.maximum(K - S * np.exp(grid * dx), 0.0)
        for i in range(N - 1, -1, -1):
            values = np.exp(-r * dt) * (pu * values[2:] + pm * values[1:-1] + pd * values[:-2])
            if american:
                values = np.maximum(values, K - S * np.exp(np.arange(-i, i + 1) * dx))
        return values[0], pu, pm, pd

    def stretched(N, lam, american):
        # The same moment-matched trinomial lattice with spacing lam * vol * sqrt(dt), any lam.
        dt = T / N
        dx = lam * vol * np.sqrt(dt)
        nu = r - 0.5 * vol**2
        m2 = (vol**2 * dt + (nu * dt) ** 2) / dx**2
        pu, pd, pm = 0.5 * (m2 + nu * dt / dx), 0.5 * (m2 - nu * dt / dx), 1 - m2
        values = np.maximum(K - S * np.exp(np.arange(-N, N + 1) * dx), 0.0)
        for i in range(N - 1, -1, -1):
            values = np.exp(-r * dt) * (pu * values[2:] + pm * values[1:-1] + pd * values[:-2])
            if american:
                values = np.maximum(values, K - S * np.exp(np.arange(-i, i + 1) * dx))
        return values[0], pm

    bad30, pm_bad = stretched(30, 0.9, False)
    factor = np.exp(-r * T / 30) * (2 * pm_bad - 1)
    failure = {
        "Unstable tree European put N=30:": bad30,
        "Unstable tree European put N=31:": stretched(31, 0.9, False)[0],
        "Unstable tree European put N=60:": stretched(60, 0.9, False)[0],
        "Unstable tree American put N=30:": stretched(30, 0.9, True)[0],
        "Unstable tree American put N=31:": stretched(31, 0.9, True)[0],
        "Alternating-pattern factor per step:": factor,
        "Alternating-pattern growth over 30 steps:": abs(factor) ** 30,
    }

    e50, info_e = tree(50, False)
    e49, _ = tree(49, False)
    e24, _ = tree(24, False)
    e48, _ = tree(48, False)
    e25, _ = tree(25, False)
    a50, info_a = tree(50, True, 25)
    a24, _ = tree(24, True)
    a48, _ = tree(48, True)
    t30 = trinomial(30, False)
    dt = 0.02
    up = np.exp(vol * np.sqrt(dt))
    return {
        "Up factor u:": up,
        "Risk-neutral up probability p:": (np.exp(r * dt) - 1 / up) / (up - 1 / up),
        "Black-Scholes put:": bs,
        "CRR European put N=50:": e50,
        "CRR European put N=49:": e49,
        "Average of N=49 and N=50:": 0.5 * (e49 + e50),
        "Richardson 2P(48) - P(24):": 2 * e48 - e24,
        "Richardson across parities 2P(50) - P(25):": 2 * e50 - e25,
        "CRR American put N=50:": a50,
        "Richardson American put:": 2 * a48 - a24,
        "Exercise boundary at t=0.5:": info_a["boundary"],
        "American put delta:": info_a["delta"],
        "European put delta from tree:": info_e["delta"],
        "Trinomial p_mid:": t30[2],
        "Trinomial European put N=30:": t30[0],
        "Trinomial American put N=30:": trinomial(30, True)[0],
        **failure,
    }


def _independent_28_3():
    import math

    import numpy as np
    from scipy.integrate import quad
    from scipy.optimize import brentq
    from scipy.stats import norm

    S, r = 100.0, 0.03

    def bs(s, k, t, v):
        d1 = (np.log(s / k) + (r + 0.5 * v * v) * t) / (v * np.sqrt(t))
        return s * norm.cdf(d1) - k * np.exp(-r * t) * norm.cdf(d1 - v * np.sqrt(t))

    def smile(k, t):
        y = np.log(k / (S * np.exp(r * t)))
        return 0.20 - 0.10 * y + 0.10 * y * y

    def price(k, t):
        return bs(S, k, t, smile(k, t))

    out = {}
    local = {}
    for k in (90.0, 100.0, 110.0):
        ct = (price(k, 0.51) - price(k, 0.49)) / 0.02
        ck = (price(k + 1, 0.5) - price(k - 1, 0.5)) / 2
        ckk = price(k + 1, 0.5) - 2 * price(k, 0.5) + price(k - 1, 0.5)
        local[k] = np.sqrt((ct + r * k * ck) / (0.5 * k * k * ckk))
        out[f"K={k:.0f} implied vol percent:"] = smile(k, 0.5) * 100
        out[f"K={k:.0f} dC/dT:"] = ct
        out[f"K={k:.0f} local vol percent:"] = local[k] * 100
    out["Local skew over implied skew:"] = (local[110.0] - local[90.0]) / (smile(110.0, 0.5) - smile(90.0, 0.5))
    v = smile(100.0, 0.5)
    d1 = (np.log(S / 100) + (r + 0.5 * v * v) * 0.5) / (v * np.sqrt(0.5))
    slope = -(-0.10 + 0.20 * np.log(100 / (S * np.exp(r * 0.5)))) / S
    out["Sticky-strike delta:"] = norm.cdf(d1)
    out["Sticky-moneyness delta:"] = norm.cdf(d1) + S * norm.pdf(d1) * np.sqrt(0.5) * slope

    # Heston: the same LCG stream, Box-Muller pairs drawn path-major, applied to antithetic pairs.
    v0, kappa, theta, xi, rho, T, nstep, npair = 0.04, 2.0, 0.04, 0.5, -0.7, 1.0, 12, 200
    state = 2026
    z1 = np.empty((npair, nstep))
    z2 = np.empty((npair, nstep))
    for i in range(npair):
        for j in range(nstep):
            state = (1103515245 * state + 12345) % 2147483648
            u1 = (state + 0.5) / 2147483648
            state = (1103515245 * state + 12345) % 2147483648
            radius = math.sqrt(-2.0 * math.log(u1))
            angle = 2.0 * math.pi * (state + 0.5) / 2147483648
            z1[i, j] = radius * math.cos(angle)
            z2[i, j] = radius * math.sin(angle)
    w = rho * z1 + math.sqrt(1 - rho * rho) * z2
    dt = T / nstep
    finals = []
    negatives = 0
    for sign in (1.0, -1.0):
        x = np.zeros(npair)
        var = np.full(npair, v0)
        for j in range(nstep):
            vp = np.maximum(var, 0.0)
            x = x + r * dt - 0.5 * dt * vp + sign * np.sqrt(vp * dt) * z1[:, j]
            var = var + kappa * dt * (theta - vp) + sign * xi * np.sqrt(vp * dt) * w[:, j]
            negatives += int((var < 0).sum())
        finals.append(S * np.exp(x))
    disc = np.exp(-r * T)

    def mc(k):
        return 0.5 * disc * (np.maximum(finals[0] - k, 0) + np.maximum(finals[1] - k, 0))

    def implied(p, k):
        return brentq(lambda s: bs(S, k, T, s) - p, 1e-4, 2.0, xtol=1e-14)

    # Semi-analytic Heston (characteristic function in the stable form), for the references.
    def heston(k):
        def cf(u):
            b = kappa - rho * xi * 1j * u
            d = np.sqrt(b * b + xi * xi * (1j * u + u * u))
            g = (b - d) / (b + d)
            e = np.exp(-d * T)
            c = r * 1j * u * T + kappa * theta / xi**2 * ((b - d) * T - 2 * np.log((1 - g * e) / (1 - g)))
            dd = (b - d) / xi**2 * (1 - e) / (1 - g * e)
            return np.exp(c + dd * v0 + 1j * u * np.log(S))
        p1 = 0.5 + quad(lambda u: (np.exp(-1j * u * np.log(k)) * cf(u - 1j) / (1j * u * cf(-1j))).real, 1e-8, 200, limit=500)[0] / np.pi
        p2 = 0.5 + quad(lambda u: (np.exp(-1j * u * np.log(k)) * cf(u) / (1j * u)).real, 1e-8, 200, limit=500)[0] / np.pi
        return S * p1 - k * np.exp(-r * T) * p2

    atm = mc(100.0)
    se = atm.std(ddof=1) / np.sqrt(npair)
    out["Variance steps below zero:"] = negatives
    out["Heston MC call K=90:"] = mc(90.0).mean()
    out["Heston MC call K=100:"] = atm.mean()
    out["Standard error K=100:"] = se
    out["Heston MC call K=110:"] = mc(110.0).mean()
    out["MC implied vol K=90 percent:"] = implied(mc(90.0).mean(), 90.0) * 100
    out["MC implied vol K=100 percent:"] = implied(atm.mean(), 100.0) * 100
    out["MC implied vol K=110 percent:"] = implied(mc(110.0).mean(), 110.0) * 100
    for k in (90.0, 100.0, 110.0):
        out[f"Semi-analytic implied vol K={k:.0f} percent:"] = implied(heston(k), k) * 100
    out["MC minus reference at K=100 in standard errors:"] = (atm.mean() - heston(100.0)) / se

    # Quote error at K = 100: only the middle price of the strike stencil carries it.
    def dupire(err, step):
        ct = (price(100.0, 0.51) - price(100.0, 0.49)) / 0.02
        ck = (price(100.0 + step, 0.5) - price(100.0 - step, 0.5)) / (2 * step)
        stencil = np.array([price(100.0 - step, 0.5), price(100.0, 0.5) + err, price(100.0 + step, 0.5)])
        ckk = float(np.dot(stencil, [1.0, -2.0, 1.0])) / step**2
        return ckk, (np.sqrt((ct + r * 100.0 * ck) / (0.5 * 100.0**2 * ckk)) if ckk > 0 else float("nan"))

    vega_atm = S * norm.pdf(d1) * np.sqrt(0.5)
    out["Quote error 0.01 in vol points:"] = 0.01 / (vega_atm / 100)
    out["Error +0.01: d2C/dK2:"] = dupire(0.01, 1.0)[0]
    out["Error +0.01: local vol percent:"] = dupire(0.01, 1.0)[1] * 100
    out["Error -0.01: local vol percent:"] = dupire(-0.01, 1.0)[1] * 100
    out["Error +0.014: d2C/dK2:"] = dupire(0.014, 1.0)[0]
    out["Strike step 5, no error: local vol percent:"] = dupire(0.0, 5.0)[1] * 100
    out["Strike step 5, error +0.01: local vol percent:"] = dupire(0.01, 5.0)[1] * 100
    return out


def _independent_28_4():
    import numpy as np
    from scipy.stats import norm

    F, T = 100.0, 1.0

    def hagan(k, t, a, b, r, n):
        x = np.log(F / k)
        fk = (F * k) ** ((1 - b) / 2)
        z = n / a * fk * x
        ratio = 1.0 if abs(z) < 1e-12 else z / np.log((np.sqrt(1 - 2 * r * z + z * z) + z - r) / (1 - r))
        head = a / (fk * (1 + (1 - b) ** 2 * x**2 / 24 + (1 - b) ** 4 * x**4 / 1920))
        tail = (1 - b) ** 2 * a**2 / (24 * fk**2) + r * b * n * a / (4 * fk) + (2 - 3 * r**2) * n**2 / 24
        return head * ratio * (1 + tail * t)

    def corrected(k, t, a, b, r, n):
        x = np.log(F / k)
        fk = (F * k) ** ((1 - b) / 2)
        zh = n / a * (F ** (1 - b) - k ** (1 - b)) / (1 - b)
        head = n * x / np.log((np.sqrt(1 - 2 * r * zh + zh * zh) + zh - r) / (1 - r))
        tail = (1 - b) ** 2 * a**2 / (24 * fk**2) + r * b * n * a / (4 * fk) + (2 - 3 * r**2) * n**2 / 24
        return head * (1 + tail * t)

    def black(k, w):
        d1 = (np.log(F / k) + 0.5 * w) / np.sqrt(w)
        return F * norm.cdf(d1) - k * norm.cdf(d1 - np.sqrt(w))

    def fly(vol, k, t):
        return black(k - 5, vol(k - 5, t, 2.0, 0.5, -0.3, 0.4) ** 2 * t) - 2 * black(k, vol(k, t, 2.0, 0.5, -0.3, 0.4) ** 2 * t) + black(k + 5, vol(k + 5, t, 2.0, 0.5, -0.3, 0.4) ** 2 * t)

    def shape(r, n):
        v = [hagan(k, T, 2.0, 0.5, r, n) for k in (90.0, 100.0, 110.0)]
        return 100 * (v[0] - v[2]), 100 * (v[0] + v[2] - 2 * v[1])

    def svi(k, a, b, r, m, s):
        return a + b * (r * (k - m) + np.sqrt((k - m) ** 2 + s * s))

    def g(k, a, b, r, m, s):
        w = svi(k, a, b, r, m, s)
        w1 = b * (r + (k - m) / np.sqrt((k - m) ** 2 + s * s))
        w2 = b * s * s / ((k - m) ** 2 + s * s) ** 1.5
        return (1 - k * w1 / (2 * w)) ** 2 - w1**2 / 4 * (1 / w + 0.25) + w2 / 2

    good = (0.02, 0.1, -0.4, 0.05, 0.2)
    bad = (0.03, 0.25, 0.9, 0.1, 0.08)
    short = (0.01, 0.15, -0.9, 0.0, 0.1)
    grid = np.linspace(-1.0, 1.0, 41)

    def svi_fly(k, p):
        return black(k - 5, svi(np.log((k - 5) / F), *p)) - 2 * black(k, svi(np.log(k / F), *p)) + black(k + 5, svi(np.log((k + 5) / F), *p))

    out = {}
    for k in (80.0, 90.0, 100.0, 110.0, 120.0):
        out[f"SABR vol K={k:.0f} percent:"] = hagan(k, T, 2.0, 0.5, -0.3, 0.4) * 100
    out["Hagan vol K=80, 4 decimals:"] = hagan(80.0, T, 2.0, 0.5, -0.3, 0.4) * 100
    out["Corrected vol K=80, 4 decimals:"] = corrected(80.0, T, 2.0, 0.5, -0.3, 0.4) * 100
    out["Skew, base:"], out["Curvature, base:"] = shape(-0.3, 0.4)
    out["Skew, rho = 0:"], out["Curvature, rho = 0:"] = shape(0.0, 0.4)
    out["Skew, nu = 0.2:"], out["Curvature, nu = 0.2:"] = shape(-0.3, 0.2)
    out["T=10 butterfly at K=15, Hagan:"] = fly(hagan, 15.0, 10.0)
    out["T=10 butterfly at K=15, corrected:"] = fly(corrected, 15.0, 10.0)
    out["T=10 butterfly at K=30, Hagan:"] = fly(hagan, 30.0, 10.0)
    out["Good slice minimum total variance:"] = 0.02 + 0.1 * 0.2 * np.sqrt(1 - 0.16)
    out["Good slice k=-0.4 vol percent:"] = np.sqrt(svi(-0.4, *good)) * 100
    out["Good slice k=0.0 vol percent:"] = np.sqrt(svi(0.0, *good)) * 100
    out["Good slice min g on [-1, 1]:"] = g(grid, *good).min()
    out["Bad slice min g on [-1, 1]:"] = g(grid, *bad).min()
    out["Bad slice k at min g:"] = grid[g(grid, *bad).argmin()]
    out["Butterfly K=130, bad slice:"] = svi_fly(130.0, bad)
    out["Butterfly K=150, bad slice:"] = svi_fly(150.0, bad)
    out["Butterfly K=130, good slice:"] = svi_fly(130.0, good)
    out["Total variance k=-0.4, T=0.5:"] = svi(-0.4, *short)
    out["Total variance k=-0.4, T=1:"] = svi(-0.4, *good)

    # Beta = 1 refit of the same smile: root-find alpha on the at-the-money vol, rho on the skew.
    from scipy.optimize import brentq

    def vol_at(f, k, a, b, rh):
        x = np.log(f / k)
        fk = (f * k) ** ((1 - b) / 2)
        z = 0.4 / a * fk * x
        ratio = 1.0 if abs(z) < 1e-12 else z / np.log((np.sqrt(1 - 2 * rh * z + z * z) + z - rh) / (1 - rh))
        head = a / (fk * (1 + (1 - b) ** 2 * x**2 / 24 + (1 - b) ** 4 * x**4 / 1920))
        tail = (1 - b) ** 2 * a**2 / (24 * fk**2) + rh * b * 0.4 * a / (4 * fk) + (2 - 3 * rh**2) * 0.16 / 24
        return head * ratio * (1 + tail * T)

    atm = vol_at(F, F, 2.0, 0.5, -0.3)
    skew = vol_at(F, 90.0, 2.0, 0.5, -0.3) - vol_at(F, 110.0, 2.0, 0.5, -0.3)

    def alpha_for(rh):
        return brentq(lambda a: vol_at(F, F, a, 1.0, rh) - atm, 1e-4, 5.0, xtol=1e-15)

    rho1 = brentq(lambda rh: vol_at(F, 90.0, alpha_for(rh), 1.0, rh) - vol_at(F, 110.0, alpha_for(rh), 1.0, rh) - skew, -0.99, 0.5, xtol=1e-15)
    alpha1 = alpha_for(rho1)
    strikes = np.array([80.0, 90.0, 100.0, 110.0, 120.0])

    def delta(a, b, rh, comove):
        da = rh * 0.4 * 0.5 / F**b if comove else 0.0
        up, dn = vol_at(F + 0.5, 100.0, a + da, b, rh), vol_at(F - 0.5, 100.0, a - da, b, rh)

        def price(f, v):
            # Undiscounted Black call at T = 1, where the total standard deviation is v.
            return f * norm.cdf(np.log(f / 100.0) / v + v / 2) - 100.0 * norm.cdf(np.log(f / 100.0) / v - v / 2)

        return price(F + 0.5, up) - price(F - 0.5, dn)

    out["Beta 1 refit rho:"] = rho1
    out["Beta 1 refit alpha:"] = alpha1
    out["Largest vol gap K=80 to 120, points:"] = 100 * max(abs(vol_at(F, k, alpha1, 1.0, rho1) - vol_at(F, k, 2.0, 0.5, -0.3)) for k in strikes)
    out["Fixed-alpha delta K=100, beta 0.5:"] = delta(2.0, 0.5, -0.3, False)
    out["Fixed-alpha delta K=100, beta 1:"] = delta(alpha1, 1.0, rho1, False)
    out["Co-moved delta K=100, beta 0.5:"] = delta(2.0, 0.5, -0.3, True)
    out["Co-moved delta K=100, beta 1:"] = delta(alpha1, 1.0, rho1, True)
    out["ATM vol at F=90, alpha fixed, beta 0.5:"] = 100 * vol_at(90.0, 90.0, 2.0, 0.5, -0.3)
    out["ATM vol at F=90, alpha fixed, beta 1:"] = 100 * vol_at(90.0, 90.0, alpha1, 1.0, rho1)
    out["ATM vol at F=90, alpha co-moved, beta 0.5:"] = 100 * vol_at(90.0, 90.0, 2.0 + (-0.3) * 0.4 * (-10.0) / F**0.5, 0.5, -0.3)
    out["ATM vol at F=90, alpha co-moved, beta 1:"] = 100 * vol_at(90.0, 90.0, alpha1 + rho1 * 0.4 * (-10.0) / F, 1.0, rho1)
    return out


def _independent_28_5():
    import numpy as np
    from scipy.stats import norm

    S, K, H, T, vol, r = 100.0, 100.0, 90.0, 1.0, 0.25, 0.03

    def call(s, k, t, v):
        d1 = (np.log(s / k) + (r + 0.5 * v * v) * t) / (v * np.sqrt(t))
        return s * norm.cdf(d1) - k * np.exp(-r * t) * norm.cdf(d1 - v * np.sqrt(t))

    def knock_in(s, h):
        lam = (r + 0.5 * vol**2) / vol**2
        y = np.log(h * h / (s * K)) / (vol * np.sqrt(T)) + lam * vol * np.sqrt(T)
        return s * (h / s) ** (2 * lam) * norm.cdf(y) - K * np.exp(-r * T) * (h / s) ** (2 * lam - 2) * norm.cdf(y - vol * np.sqrt(T))

    def knock_out(s, h):
        return call(s, K, T, vol) - knock_in(s, h)

    h_day = H * np.exp(-0.5826 * vol * np.sqrt(1 / 252))
    h_week = H * np.exp(-0.5826 * vol * np.sqrt(1 / 52))
    n = 12
    nu = r - 0.5 * vol**2
    mu = np.log(S) + nu * T * (n + 1) / (2 * n)
    sd = vol * np.sqrt(T * (n + 1) * (2 * n + 1) / (6 * n * n))
    d1 = (mu - np.log(K) + sd**2) / sd
    geo = np.exp(-r * T) * (np.exp(mu + 0.5 * sd**2) * norm.cdf(d1) - K * norm.cdf(d1 - sd))

    def digital(tau):
        d2 = (np.log(S / K) + (r - 0.5 * vol**2) * tau) / (vol * np.sqrt(tau))
        return np.exp(-r * tau) * norm.cdf(d2), np.exp(-r * tau) * norm.pdf(d2) / (S * vol * np.sqrt(tau))

    v92 = knock_out(92.0, H)
    d92 = knock_out(92.5, H) - knock_out(91.5, H)
    return {
        "Gap scenario: knock-out at S = H + 2:": v92,
        "Gap scenario: delta at S = H + 2:": d92,
        "Gap scenario: unwind at the barrier, P&L per option:": v92 - (92.0 - 90.0) * d92,
        "Gap scenario: gap to S = H - 5, P&L per option:": v92 - (92.0 - 85.0) * d92,
        "Gap scenario: gap loss over the option's value:": ((92.0 - 85.0) * d92 - v92) / v92,
        "Gap scenario: one-day move in standard deviations:": np.log(85.0 / 92.0) * np.sqrt(252) / vol,
        "Vanilla call:": call(S, K, T, vol),
        "Down-and-in call:": knock_in(S, H),
        "Down-and-out call:": knock_out(S, H),
        "Call at the reflected spot:": call(H * H / S, K, T, vol),
        "Adjusted barrier, daily monitoring:": h_day,
        "Down-and-out call, daily monitoring:": knock_out(S, h_day),
        "Down-and-in call, daily monitoring:": knock_in(S, h_day),
        "Adjusted barrier, weekly monitoring:": h_week,
        "Down-and-out call, weekly monitoring:": knock_out(S, h_week),
        "Down-and-out delta at S=91:": knock_out(91.5, H) - knock_out(90.5, H),
        "Vanilla delta at S=91:": call(91.5, K, T, vol) - call(90.5, K, T, vol),
        "Digital price, one year left:": digital(1.0)[0],
        "Digital delta, one day left:": digital(1 / 252)[1],
        "Geometric average volatility:": sd,
        "Geometric Asian call, 12 fixings:": geo,
    }


def _independent_28_6():
    import math

    import numpy as np
    from scipy.stats import norm

    S, K, T, vol, r, n, npath = 100.0, 100.0, 1.0, 0.25, 0.03, 12, 500
    state = 28
    z = np.empty((npath, n))
    for p in range(npath):
        for i in range(n // 2):
            state = (1103515245 * state + 12345) % 2147483648
            u1 = (state + 0.5) / 2147483648
            state = (1103515245 * state + 12345) % 2147483648
            rad = math.sqrt(-2.0 * math.log(u1))
            ang = 2.0 * math.pi * (state + 0.5) / 2147483648
            z[p, 2 * i] = rad * math.cos(ang)
            z[p, 2 * i + 1] = rad * math.sin(ang)
    dt = T / n
    nu = r - 0.5 * vol**2
    disc = np.exp(-r * T)
    x = np.log(S) + np.cumsum(nu * dt + vol * np.sqrt(dt) * z, axis=1)
    st = np.exp(x[:, -1])
    y = disc * np.maximum(np.exp(x).mean(axis=1) - K, 0.0)
    g = disc * np.maximum(np.exp(x.mean(axis=1)) - K, 0.0)
    mu = np.log(S) + nu * T * (n + 1) / (2 * n)
    var = vol**2 * T * (n + 1) * (2 * n + 1) / (6 * n * n)
    g1 = (mu - np.log(K) + var) / np.sqrt(var)
    geo = disc * (np.exp(mu + 0.5 * var) * norm.cdf(g1) - K * norm.cdf(g1 - np.sqrt(var)))
    d1 = (np.log(S / K) + (r + 0.5 * vol**2) * T) / (vol * np.sqrt(T))
    cov = np.cov(y, g)
    coef = -cov[0, 1] / cov[1, 1]
    rho = cov[0, 1] / np.sqrt(cov[0, 0] * cov[1, 1])
    eu = disc * np.maximum(st - K, 0.0)
    euler = disc * np.maximum(S * np.prod(1 + r * dt + vol * np.sqrt(dt) * z, axis=1) - K, 0.0)
    pw = disc * (st > K) * st / S
    lr = eu * np.sqrt(dt) * z.sum(axis=1) / (S * vol * T)

    # Down-and-out call, barrier 90: checked at the 12 fixings, and with the Brownian-bridge factor.
    H = 90.0
    logs = np.c_[np.full(npath, np.log(S)), x] - np.log(H)
    above = (logs[:, 1:] > 0).all(axis=1)
    crossing = np.exp(-2 * logs[:, :-1] * logs[:, 1:] / (vol**2 * dt))
    bridge_surv = np.where(above, np.prod(1 - np.where(above[:, None], crossing, 0.0), axis=1), 0.0)
    naive, bridged = eu * above, eu * bridge_surv
    diff = naive - bridged
    lam = (r + 0.5 * vol**2) / vol**2

    def knock_in(h):
        y = np.log(h * h / (S * K)) / (vol * np.sqrt(T)) + lam * vol * np.sqrt(T)
        return S * (h / S) ** (2 * lam) * norm.cdf(y) - K * disc * (h / S) ** (2 * lam - 2) * norm.cdf(y - vol * np.sqrt(T))

    call = S * norm.cdf(d1) - K * disc * norm.cdf(d1 - vol * np.sqrt(T))
    closed = call - knock_in(H)

    def se(a):
        return a.std(ddof=1) / np.sqrt(npath)

    return {
        "Down-and-out, barrier checked at 12 fixings:": naive.mean(),
        "Down-and-out, 12 fixings, standard error:": se(naive),
        "Down-and-out, Brownian-bridge correction:": bridged.mean(),
        "Down-and-out, bridge, standard error:": se(bridged),
        "Down-and-out, closed form, continuous:": closed,
        "Fixings estimate minus closed form, in standard errors:": (naive.mean() - closed) / se(naive),
        "Bridge estimate minus closed form, in standard errors:": (bridged.mean() - closed) / se(bridged),
        "Fixings minus bridge, same paths:": diff.mean(),
        "Fixings minus bridge, standard error:": se(diff),
        "Fixings minus bridge, in standard errors:": diff.mean() / se(diff),
        "Closed form at the monthly shifted barrier:": call - knock_in(H * np.exp(-0.5826 * vol * np.sqrt(dt))),
        "Black-Scholes call:": S * norm.cdf(d1) - K * disc * norm.cdf(d1 - vol * np.sqrt(T)),
        "Geometric Asian, exact:": geo,
        "Arithmetic Asian, plain estimate:": y.mean(),
        "Plain standard error:": np.sqrt(cov[0, 0] / npath),
        "Geometric Asian, simulated:": g.mean(),
        "Control coefficient:": coef,
        "Correlation arithmetic-geometric:": rho,
        "Arithmetic Asian, control variate:": y.mean() + coef * (g.mean() - geo),
        "Control-variate standard error:": np.sqrt(cov[0, 0] * (1 - rho**2) / npath),
        "Variance reduction factor:": 1 / (1 - rho**2),
        "European call, exact scheme:": eu.mean(),
        "European call standard error:": eu.std(ddof=1) / np.sqrt(npath),
        "European call, Euler scheme:": euler.mean(),
        "Euler minus exact:": (euler - eu).mean(),
        "Euler minus exact, standard error:": (euler - eu).std(ddof=1) / np.sqrt(npath),
        "Pathwise delta:": pw.mean(),
        "Pathwise delta standard error:": pw.std(ddof=1) / np.sqrt(npath),
        "Likelihood-ratio delta:": lr.mean(),
        "Likelihood-ratio delta standard error:": lr.std(ddof=1) / np.sqrt(npath),
    }


def _independent_28_7():
    import numpy as np
    from scipy.optimize import brentq
    from scipy.stats import norm

    def black(f, k, t, v, cp):
        d1 = (np.log(f / k) + 0.5 * v * v * t) / (v * np.sqrt(t))
        return cp * (f * norm.cdf(cp * d1) - k * norm.cdf(cp * (d1 - v * np.sqrt(t))))

    def bach(f, k, t, vn, cp):
        d = (f - k) / (vn * np.sqrt(t))
        return cp * (f - k) * norm.cdf(cp * d) + vn * np.sqrt(t) * norm.pdf(d)

    P = np.exp(-np.array([0.030, 0.034, 0.037, 0.039]) * np.array([1.0, 2.0, 3.0, 4.0]))
    tau, N, K = 365 / 360, 1e7, 0.04
    F = (P[:-1] / P[1:] - 1) / tau
    T = np.array([1.0, 2.0, 3.0])
    vols = np.array([0.26, 0.25, 0.24])
    caplets = N * tau * P[1:] * black(F, K, T, vols, 1)
    floor = (N * tau * P[1:] * black(F, K, T, vols, -1)).sum()
    A = tau * P[1:].sum()
    S = (P[0] - P[-1]) / A
    payer = N * A * black(S, K, 1.0, 0.25, 1)
    vn = brentq(lambda x: bach(S, K, 1.0, x, 1) - payer / (N * A), 1e-5, 0.05, xtol=1e-16)
    low = S - 0.01
    held_normal = N * A * bach(low, K, 1.0, vn, 1)
    held_black = N * A * black(low, K, 1.0, 0.25, 1)
    d_black = norm.cdf((np.log(S / K) + 0.5 * 0.25**2) / 0.25)
    d_normal = norm.cdf((S - K) / vn)
    return {
        "Forward swap rate after the fall, percent:": 100 * low,
        "Payer after the fall, normal vol held:": held_normal,
        "Payer after the fall, Black vol held at 25%:": held_black,
        "Black mark too low by, percent:": 100 * (held_normal - held_black) / held_normal,
        "Black vol that matches, percent:": 100 * brentq(lambda v: N * A * black(low, K, 1.0, v, 1) - held_normal, 0.01, 1.0, xtol=1e-14),
        "Black delta of the payer:": d_black,
        "Bachelier delta of the payer:": d_normal,
        "Hedge gap per basis point:": N * A * (d_black - d_normal) * 1e-4,
        "Discount factor 2y:": P[1],
        "Discount factor 3y:": P[2],
        "Discount factor 4y:": P[3],
        "Forward 1y-2y, percent:": 100 * F[0],
        "Forward 3y-4y, percent:": 100 * F[2],
        "Caplet 1y-2y:": caplets[0],
        "Caplet 3y-4y:": caplets[2],
        "Cap:": caplets.sum(),
        "Caplet 3y-4y, variance to 4y:": N * tau * P[3] * black(F[2], K, 4.0, 0.24, 1),
        "Floor:": floor,
        "Forward payer swap at 4%:": N * tau * (P[1:] * (F - K)).sum(),
        "Annuity:": A,
        "Forward swap rate, percent:": 100 * S,
        "Payer swaption, Black 25%:": payer,
        "Receiver swaption, Black 25%:": N * A * black(S, K, 1.0, 0.25, -1),
        "Matching normal vol, bp:": 1e4 * vn,
        "Rule sigma*sqrt(FK), bp:": 1e4 * 0.25 * np.sqrt(S * K),
        "Payer swaption, Bachelier at sigma*F:": N * A * bach(S, K, 1.0, 0.25 * S, 1),
        "ATM at 1%, Black 25%, bp:": 1e4 * black(0.01, 0.01, 1.0, 0.25, 1),
        "ATM at 1%, Bachelier matched, bp:": 1e4 * bach(0.01, 0.01, 1.0, vn, 1),
        "Floorlet at F=-0.20%, Bachelier, bp:": 1e4 * bach(-0.002, 0.0, 1.0, 0.008, -1),
    }


def _independent_28_8():
    import math

    import numpy as np
    from scipy.stats import norm

    S0, K, T, vol, r, n, npath, kappa, book = 100.0, 100.0, 0.25, 0.20, 0.03, 20, 100, 0.0025, 10000.0

    def call(s, tau, v, k):
        sq = v * np.sqrt(tau)
        d1 = (np.log(s / k) + (r + 0.5 * v * v) * tau) / sq
        return s * norm.cdf(d1) - k * np.exp(-r * tau) * norm.cdf(d1 - sq), norm.cdf(d1), norm.pdf(d1) / (s * sq), s * norm.pdf(d1) * np.sqrt(tau) / 100

    state = 219
    z = np.empty((npath, n))
    for p in range(npath):
        for i in range(n // 2):
            state = (1103515245 * state + 12345) % 2147483648
            u1 = (state + 0.5) / 2147483648
            state = (1103515245 * state + 12345) % 2147483648
            rad = math.sqrt(-2.0 * math.log(u1))
            ang = 2.0 * math.pi * (state + 0.5) / 2147483648
            z[p, 2 * i] = rad * math.cos(ang)
            z[p, 2 * i + 1] = rad * math.sin(ang)
    dt = T / n
    prem, d0, g0, v0 = call(S0, T, vol, K)
    x = np.log(S0) + np.cumsum((r - 0.5 * vol**2) * dt + vol * np.sqrt(dt) * z, axis=1)
    S = np.c_[np.full(npath, S0), np.exp(x)]
    _, D, G, _ = call(S[:, :n], T - np.arange(n) * dt, vol, K)
    D[:, 0], G[:, 0] = d0, g0
    disc = np.exp(-r * np.arange(n + 1) * dt)

    def hedge(every):
        dh = D[:, (np.arange(n) // every) * every]
        gains = (dh * (S[:, 1:] * disc[1:] - S[:, :-1] * disc[:-1])).sum(axis=1)
        cost = kappa * (np.abs(np.diff(dh, axis=1)) * S[:, 1:n] * disc[1:n]).sum(axis=1)
        return prem + gains - np.maximum(S[:, -1] - K, 0) * disc[-1], cost

    p20, c20 = hedge(1)
    p5, c5 = hedge(4)
    R = np.diff(S, axis=1) / S[:, :-1]
    attr = (disc[:-1] * 0.5 * G * S[:, :-1] ** 2 * (vol**2 * dt - R**2)).sum(axis=1)
    lel = [vol * np.sqrt(1 + np.sqrt(2 / np.pi) * 2 * kappa / (vol * np.sqrt(T / m))) for m in (20, 5)]
    move = 2.5758293035489 * vol * S0 / np.sqrt(252)
    t1 = T - 1 / 252
    c2, dd2, g2, v2 = call(S0, 0.5, vol, 105.0)
    n2 = book * g0 / g2
    stock = book * d0 - n2 * dd2
    up_h = -book * (call(S0 + move, t1, vol, K)[0] - prem) + n2 * (call(S0 + move, 0.5 - 1 / 252, vol, 105.0)[0] - c2) + stock * move
    gap = call(108.0, t1, vol, K)

    # Student t(4) daily returns with the same variance: quantile and tail from scipy.stats.t.
    from scipy.stats import t as student

    q995 = student.ppf(0.995, 4)
    move_t = q995 / np.sqrt(2.0) * vol * S0 / np.sqrt(252)
    tail = 2 * student.sf(norm.ppf(0.995) * np.sqrt(2.0), 4)
    return {
        "t(4) 99.5% quantile:": q995,
        "One-day 99% move under t(4):": move_t,
        "Delta-gamma loss under t(4):": 0.5 * book * g0 * move_t**2,
        "Full revaluation P&L under t(4), up:": -book * (call(S0 + move_t, t1, vol, K)[0] - prem) + book * d0 * move_t,
        "Full revaluation P&L under t(4), down:": -book * (call(S0 - move_t, t1, vol, K)[0] - prem) - book * d0 * move_t,
        "Chance a t(4) day exceeds the normal 99% move, percent:": 100 * tail,
        "Expected exceedances per 252 days, t(4):": 252 * tail,
        "Call premium:": prem,
        "Delta:": d0,
        "Gamma:": g0,
        "Vega per vol point:": v0,
        "Path 1 final price:": S[0, -1],
        "Path 1 realized vol:": np.sqrt((R[0] ** 2).sum() / T),
        "Path 1 P&L, 20 rebalances:": p20[0],
        "Path 1 gamma attribution:": attr[0],
        "Path 1 P&L, 5 rebalances:": p5[0],
        "Mean P&L, 20 rebalances:": p20.mean(),
        "SD of P&L, 20 rebalances:": p20.std(ddof=1),
        "Mean P&L, 5 rebalances:": p5.mean(),
        "SD of P&L, 5 rebalances:": p5.std(ddof=1),
        "Mean trading cost, 20 rebalances:": c20.mean(),
        "Mean trading cost, 5 rebalances:": c5.mean(),
        "Leland vol, 20 rebalances:": lel[0],
        "Leland add-on, 20 rebalances:": call(S0, T, lel[0], K)[0] - prem,
        "Leland add-on, 5 rebalances:": call(S0, T, lel[1], K)[0] - prem,
        "Delta-gamma loss:": 0.5 * book * g0 * move**2,
        "One day of time decay on the book:": -book * (call(S0, t1, vol, K)[0] - prem),
        "Full revaluation P&L, down:": -book * (call(S0 - move, t1, vol, K)[0] - prem) - book * d0 * move,
        "Hedge call gamma:": g2,
        "Hedge calls bought:": n2,
        "Book vega after, per point:": -book * v0 + n2 * v2,
        "Gamma-hedged P&L, up:": up_h,
        "Gap: shares to buy:": book * (gap[1] - d0),
        "Gap: full revaluation P&L:": -book * (gap[0] - prem) + book * d0 * 8.0,
    }


def _independent_28_9():
    import math

    import numpy as np
    from scipy.optimize import brentq
    from scipy.stats import norm

    S, K, T, vol, r, q = 100.0, 100.0, 0.5, 0.25, 0.03, 0.01

    def bsm(s, k, t, v):
        sq = v * np.sqrt(t)
        d1 = (np.log(s / k) + (r - q + 0.5 * v * v) * t) / sq
        call = s * np.exp(-q * t) * norm.cdf(d1) - k * np.exp(-r * t) * norm.cdf(d1 - sq)
        put = k * np.exp(-r * t) * norm.cdf(sq - d1) - s * np.exp(-q * t) * norm.cdf(-d1)
        return call, put, np.exp(-q * t) * norm.cdf(d1), np.exp(-q * t) * norm.pdf(d1) / (s * sq), s * np.exp(-q * t) * norm.pdf(d1) * np.sqrt(t) / 100

    def crr(n):
        dt = T / n
        u = np.exp(vol * np.sqrt(dt))
        d = 1 / u
        p = (np.exp((r - q) * dt) - d) / (u - d)
        v = np.maximum(S * u ** (2 * np.arange(n + 1) - n) - K, 0.0)
        delta = 0.0
        for i in range(n - 1, -1, -1):
            v = np.exp(-r * dt) * (p * v[1:] + (1 - p) * v[:-1])
            if i == 1:
                delta = (v[1] - v[0]) / (S * u - S * d)
        return v[0], delta, p

    def normals(seed, count):
        state, out = seed, np.empty(count)
        for j in range(count // 2):
            state = (1103515245 * state + 12345) % 2147483648
            u1 = (state + 0.5) / 2147483648
            state = (1103515245 * state + 12345) % 2147483648
            rad, ang = math.sqrt(-2.0 * math.log(u1)), 2.0 * math.pi * (state + 0.5) / 2147483648
            out[2 * j], out[2 * j + 1] = rad * math.cos(ang), rad * math.sin(ang)
        return out

    g = bsm(S, K, T, vol)
    up, dn = bsm(S + 1, K, T, vol)[0], bsm(S - 1, K, T, vol)[0]
    c50, d50, p50 = crr(50)
    c51 = crr(51)[0]
    z = normals(2895, 3000)
    drift, sd, disc = (r - q - 0.5 * vol**2) * T, vol * np.sqrt(T), np.exp(-r * T)
    y = 0.5 * disc * (np.maximum(S * np.exp(drift + sd * z) - K, 0) + np.maximum(S * np.exp(drift - sd * z) - K, 0))
    se = y.std(ddof=1) / np.sqrt(len(y))
    nh, npath = 10, 100
    dth = T / nh
    zz = normals(2896, nh * npath).reshape(npath, nh)
    path = np.c_[np.full(npath, S), S * np.exp(np.cumsum((r - q - 0.5 * vol**2) * dth + vol * np.sqrt(dth) * zz, axis=1))]
    tau = T - np.arange(nh) * dth
    D = np.exp(-q * tau) * norm.cdf((np.log(path[:, :nh] / K) + (r - q + 0.5 * vol**2) * tau) / (vol * np.sqrt(tau)))
    D[:, 0] = g[2]
    tt = np.exp(-r * np.arange(nh + 1) * dth)
    trades = D[:, 1:] - D[:, :-1] * np.exp(q * dth)
    cost = 0.0025 * (np.abs(trades) * path[:, 1:nh] * tt[1:nh]).sum(axis=1)
    pnl = g[0] + (D * (np.exp(q * dth) * path[:, 1:] * tt[1:] - path[:, :-1] * tt[:-1])).sum(axis=1) - np.maximum(path[:, -1] - K, 0) * tt[-1]
    vol_l = vol * np.sqrt(1 + np.sqrt(2 / np.pi) * 0.005 / (vol * np.sqrt(dth)))
    # Expected hedged P&L of the short call if the paths realize 30%: E[discounted payoff] = BSM(30%).
    c30 = bsm(S, K, T, 0.30)[0]
    return {
        "BSM call at 30%:": c30,
        "Expected hedged P&L at 30% realized:": g[0] - c30,
        "Expected loss over the premium, percent:": 100 * (c30 - g[0]) / g[0],
        "Expected loss over the N=50 tree error:": (c30 - g[0]) / abs(c50 - g[0]),
        "Expected loss in MC standard errors:": (c30 - g[0]) / se,
        "BSM call:": g[0],
        "BSM put:": g[1],
        "Analytic delta:": g[2],
        "Analytic gamma:": g[3],
        "Analytic vega per point:": g[4],
        "Bump delta:": (up - dn) / 2,
        "Bump gamma:": up - 2 * g[0] + dn,
        "CRR up probability, N=50:": p50,
        "CRR call, N=50:": c50,
        "CRR call, N=51:": c51,
        "CRR average of N=50 and 51:": 0.5 * (c50 + c51),
        "CRR delta, N=50:": d50,
        "Vol implied by the tree price, percent:": 100 * brentq(lambda v: bsm(S, K, T, v)[0] - c50, 0.05, 0.6),
        "Vol implied by a 7.62 mark, percent:": 100 * brentq(lambda v: bsm(S, K, T, v)[0] - 7.62, 0.05, 0.6),
        "MC call, antithetic:": y.mean(),
        "MC standard error:": se,
        "MC minus BSM in standard errors:": (y.mean() - g[0]) / se,
        "Hedged P&L mean, 10 rebalances:": pnl.mean(),
        "Hedged P&L SD, 10 rebalances:": pnl.std(ddof=1),
        "Mean trading cost:": cost.mean(),
        "Leland vol, percent:": 100 * vol_l,
        "Leland add-on:": bsm(S, K, T, vol_l)[0] - g[0],
    }


EXPECTED = {
    "28.1": _independent_28_1,
    "28.2": _independent_28_2,
    "28.3": _independent_28_3,
    "28.4": _independent_28_4,
    "28.5": _independent_28_5,
    "28.6": _independent_28_6,
    "28.7": _independent_28_7,
    "28.8": _independent_28_8,
    "28.9": _independent_28_9,
}


def _output(lesson, tmp_path):
    if lesson.get("codeLanguage") == "c":
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if compiler is None:
            pytest.skip("no C compiler")
        source = tmp_path / "worksheet.c"
        source.write_text(lesson["code"])
        binary = tmp_path / "worksheet"
        subprocess.run(
            [compiler, "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror", str(source), "-o", str(binary), "-lm"],
            check=True,
            capture_output=True,
        )
        out = subprocess.run([str(binary)], check=True, capture_output=True, text=True, timeout=20).stdout
        assert out.strip() == lesson["expectedOutput"].strip()
        return out
    return run(lesson["code"], strategy_data(generate(DatasetParams(years=1)), 50))["stdout"]


@pytest.mark.parametrize("lesson_id", sorted(EXPECTED))
def test_worksheet_matches_independent_computation(lesson_id, tmp_path):
    lines = _output(LESSONS[lesson_id], tmp_path).splitlines()
    for label, expected in EXPECTED[lesson_id]().items():
        line = next((ln for ln in lines if ln.startswith(label)), None)
        assert line is not None, f"{lesson_id}: no line starts with {label!r}"
        printed = NUMBER.findall(line[len(label):])[-1]
        decimals = len(printed.split(".")[1]) if "." in printed and "e" not in printed.lower() else 0
        tolerance = max(0.5 * 10 ** -decimals + 1e-12, abs(expected) * 1e-9)
        assert abs(float(printed) - expected) <= tolerance, (lesson_id, label, printed, expected)


def test_course_shape():
    course = next(c for c in CATALOG if c["id"] == "derivatives-risk")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"28.{i}" for i in range(1, 10)]
    assert [m["part"] for m in course["modules"]] == ["1"] * 4 + ["2"] * 4 + ["3"]
    assert [e["kind"] for e in course["exams"]] == ["checkpoint", "checkpoint", "final"]
    assert course["exams"][-1]["moduleIds"] == ids
    keys = [q["answer"] for m in course["modules"] for q in m["exercises"]]
    keys += [q["answer"] for e in course["exams"] for q in e["questions"]]
    # The builder places keys by a hash of the prompt, so no position dominates.
    assert max(keys.count(i) for i in range(3)) <= 0.6 * len(keys)
    for m in course["modules"]:
        assert 2 <= len(m["references"]) <= 12
        assert m["realWorld"]["caseId"]
        assert len(m["terms"]) >= 2
