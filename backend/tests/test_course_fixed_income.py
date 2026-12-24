# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the fixed-income lessons (30.1-30.9).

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


def _independent_30_1():
    from datetime import date

    import numpy as np
    from scipy import optimize

    s = np.array([0.03, 0.035, 0.04])
    t = np.array([1.0, 2.0, 3.0])
    d = (1 + s) ** -t
    cf = np.array([5.0, 5.0, 105.0])
    price = float(cf @ d)

    def pv(y, c):
        flows = np.array([c, c, 100 + c])
        return float(flows @ (1 + y) ** -t)

    ytm = optimize.brentq(lambda y: pv(y, 5.0) - price, -0.05, 0.3, xtol=1e-14)
    p10 = float(np.array([10.0, 10.0, 110.0]) @ d)
    y10 = optimize.brentq(lambda y: pv(y, 10.0) - p10, -0.05, 0.3, xtol=1e-14)
    tw = t * cf * d
    blend = float(tw @ s / tw.sum())
    fwd = d[:-1] / d[1:] - 1
    par3 = (1 - d[2]) / d.sum()
    act = (date(2026, 8, 10) - date(2026, 3, 15)).days
    per = (date(2027, 3, 15) - date(2026, 3, 15)).days
    w = act / per
    dirty = price * (1 + ytm) ** w
    w30 = 145 / 360   # 30/360 bond basis: 30 x 5 + (10 - 15)
    dirty30 = price * (1 + ytm) ** w30
    w360 = act / 360   # the wrong basis: actual days over 360
    day_before = (date(2027, 3, 14) - date(2026, 3, 15)).days
    return {
        "Discount factor 3y:": d[2],
        "3y spot, continuous compounding percent:": np.log(1.04) * 100,
        "3y spot, semiannual compounding percent:": 2 * (np.sqrt(1.04) - 1) * 100,
        "Bond price on the spot curve:": price,
        "Bond price at a flat 4 percent:": pv(0.04, 5.0),
        "Yield to maturity percent:": ytm * 100,
        "Duration-weighted spot average percent:": blend * 100,
        "Yield of the 10 percent bond percent:": y10 * 100,
        "Forward 1y1y percent:": fwd[0] * 100,
        "Forward 2y1y percent:": fwd[1] * 100,
        "Par yield 3y percent:": par3 * 100,
        "Par yield as weighted forwards percent:": float((d * np.array([0.03, fwd[0], fwd[1]])).sum() / d.sum()) * 100,
        "Price change for +100bp:": pv(ytm + 0.01, 5.0) - price,
        "Price change for -100bp:": pv(ytm - 0.01, 5.0) - price,
        "Actual days accrued:": act,
        "Accrued interest ACT/ACT:": 5 * w,
        "Dirty price ACT/ACT:": dirty,
        "Clean price ACT/ACT:": dirty - 5 * w,
        "Accrued interest 30/360:": 5 * w30,
        "Dirty price 30/360:": dirty30,
        "Clean price 30/360:": dirty30 - 5 * w30,
        "Accrued interest, wrong ACT/360 basis:": 5 * w360,
        "Invoice at the quoted clean price, wrong ACT/360 accrued:": round(dirty - 5 * w, 4) + 5 * w360,
        "Invoice overcharge per 100:": 5 * (w360 - w),
        "Invoice overcharge on USD 50m face:": 5 * (w360 - w) * 5e5,
        "Accrued the day before the next coupon, ACT/360:": 5 * day_before / 360,
        "Accrued the day before the next coupon, ACT/ACT:": 5 * day_before / per,
    }


def _independent_30_2():
    import numpy as np

    k = np.arange(1, 11)
    t = k / 2
    cf = np.full(10, 3.0)
    cf[-1] += 100.0

    def price(z):
        return float(cf @ (1 + z / 2) ** -k)

    y = 0.05
    p = price(y)
    pv = cf * (1 + y / 2) ** -k
    mac = float(t @ pv) / p
    mod = mac / (1 + y / 2)
    conv = float((t * (t + 0.5) * pv).sum()) / (p * (1 + y / 2) ** 2)
    dv01 = mod * p * 1e-4
    h = 1e-4

    def tents(key_index, times, keys=(1.0, 2.0, 3.0, 5.0)):
        # linear interpolation of a unit bump at one key, flat beyond the ends
        unit = np.zeros(len(keys))
        unit[key_index] = 1.0
        return np.interp(times, keys, unit)

    def price_shift(bumps_bp):
        z = y + sum(b * tents(j, t) for j, b in enumerate(bumps_bp)) / 1e4
        return float(cf @ (1 + z / 2) ** -k)

    krs = [(price_shift([-(j == i) for j in range(4)]) - price_shift([(j == i) for j in range(4)])) / 2 for i in range(4)]
    full = price_shift([0, -10, 0, 10]) - p
    pz = lambda z: 100 * (1 + z / 2) ** -4          # 2-year zero, per 100 face
    dvz = 2 * pz(y) / (1 + y / 2) * 1e-4             # analytic DV01, as for the note
    hedge = dv01 * 1e7 / dvz                          # USD face shorted against USD 10m of the note
    hedge_pnl = -(pz(y - 1e-3) - pz(y)) / 100 * hedge
    note_pnl = full / 100 * 1e7
    return {
        "Price per 100:": p,
        "Macaulay duration years:": mac,
        "Modified duration:": mod,
        "Convexity years squared:": conv,
        "DV01 per 100 face:": dv01,
        "Move 100 bp, actual change:": price(y + 0.01) - p,
        "Move -100 bp, duration plus convexity:": mod * p * 0.01 + 0.5 * conv * p * 1e-4,
        "Move 300 bp, actual change:": price(y + 0.03) - p,
        "Move -300 bp, actual change:": price(y - 0.03) - p,
        "Effective duration:": (price(y - h) - price(y + h)) / (2 * p * h),
        "Key-rate DV01 2y:": krs[1],
        "Key-rate DV01 5y:": krs[3],
        "Sum of key-rate DV01s:": sum(krs),
        "Steepener, key-rate estimate per 100:": -(krs[1] * -10 + krs[3] * 10),
        "Steepener, full reprice per 100:": full,
        "2y zero DV01 per 100 face:": dvz,
        "Short face of the 2y zero for a DV01-neutral hedge, USD million:": hedge / 1e6,
        "Steepener, P&L of the short 2y zero:": hedge_pnl,
        "Steepener, P&L of the hedged book:": note_pnl + hedge_pnl,
        "Hedged loss over unhedged loss:": (note_pnl + hedge_pnl) / note_pnl,
        "Hedged book, 2y bucket DV01 in USD per bp:": krs[1] * 1e5 - dvz * hedge / 100,
        "Hedged book, 5y bucket DV01 in USD per bp:": krs[3] * 1e5,
    }


def _independent_30_3():
    import numpy as np

    pars = [0.035, 0.0395, 0.0425]
    d = [1 / 1.03]
    for y in pars:
        d.append((1 - y * sum(d)) / (1 + y))
    d = np.array(d)
    t = np.arange(1.0, 5.0)
    zc = -np.log(d) / t

    def df_linzero(x):
        return float(np.exp(-np.interp(x, t, zc) * x))

    def df_logdf(x):
        return float(np.exp(np.interp(x, t, np.log(d))))

    fa = df_linzero(2.5) / df_linzero(3.5) - 1
    fb = df_logdf(2.5) / df_logdf(3.5) - 1
    slope = np.diff(zc)          # zero-curve slopes on [1,2], [2,3], [3,4]
    d5_true = (1 - 0.0445 * d.sum()) / 1.0445    # Lesson 30.9's 5-year par quote
    d5_fz = d[3] ** 1.25                          # flat continuous zero: z(5) = z(4)
    d5_ff = d[3] ** 2 / d[2]                      # flat forward: ln d stays linear past 4y

    def par5(d5):
        return (1 - d5) / (d.sum() + d5)

    return {
        "Discount factor 2y:": d[1],
        "Discount factor 3y:": d[2],
        "Discount factor 4y:": d[3],
        "Repriced 4y par bond:": 100 * (0.0425 * d.sum() + d[3]),
        "1y deposit-equivalent rate ACT/360 percent:": (1.03 - 1) * 360 / 365 * 100,
        "Zero 4y annual percent:": (d[3] ** -0.25 - 1) * 100,
        "Zero 3y continuous percent:": zc[2] * 100,
        "Forward 2y-3y percent:": (d[1] / d[2] - 1) * 100,
        "Forward 3y-4y percent:": (d[2] / d[3] - 1) * 100,
        "DF 2.5y, linear zero:": df_linzero(2.5),
        "DF 2.5y, linear log DF:": df_logdf(2.5),
        "DF 3.5y, linear log DF:": df_logdf(3.5),
        "Forward 2.5y-3.5y annual, linear zero percent:": fa * 100,
        "Forward 2.5y-3.5y annual, linear log DF percent:": fb * 100,
        "Linear zero: forward just before 3y percent:": (zc[2] + 3 * slope[1]) * 100,
        "Linear zero: forward just after 3y percent:": (zc[2] + 3 * slope[2]) * 100,
        "Linear zero: forward drop at 3y, bp:": 3 * (slope[1] - slope[2]) * 1e4,
        "Linear log DF: forward on 3y-4y percent:": np.log(d[2] / d[3]) * 100,
        "Zero-curve slope 2y-3y, percent per year:": slope[1] * 100,
        "Zero-curve slope 3y-4y, percent per year:": slope[2] * 100,
        "Flat-zero extrapolation: 5y discount factor:": d5_fz,
        "Flat-zero extrapolation: implied 5y par yield percent:": par5(d5_fz) * 100,
        "Flat-zero extrapolation: miss against the 4.45% quote, bp:": (0.0445 - par5(d5_fz)) * 1e4,
        "Flat-zero extrapolation: overvaluation of 1m paid at 5y:": 1e6 * (d5_fz - d5_true),
        "Flat-forward extrapolation: implied 5y par yield percent:": par5(d5_ff) * 100,
        "Flat-forward extrapolation: miss against the 4.45% quote, bp:": (0.0445 - par5(d5_ff)) * 1e4,
        "Flat-zero extrapolation: forward drop at 4y, bp:": (np.log(d[2] / d[3]) - zc[3]) * 1e4,
    }


def _independent_30_4():
    import numpy as np

    tau = np.array([1, 2, 3, 5, 7, 10], dtype=float)
    y = np.array([5.90, 6.32, 6.53, 6.77, 6.78, 6.86])

    def X(lam, t):
        x = lam * np.atleast_1d(t)
        l1 = (1 - np.exp(-x)) / x
        return np.column_stack([np.ones_like(x), l1, l1 - np.exp(-x)])

    def fit(lam):
        beta, *_ = np.linalg.lstsq(X(lam, tau), y, rcond=None)
        resid = y - X(lam, tau) @ beta
        return beta, np.sqrt(np.mean(resid ** 2)) * 100, resid * 100

    b, rmse, resid = fit(0.6)
    y7 = float((X(0.6, 7.0) @ b)[0])
    out = {
        "beta0 (long-end level) percent:": b[0],
        "beta1 (slope) percent:": b[1],
        "beta2 (curvature) percent:": b[2],
        "Fitted short rate beta0+beta1 percent:": b[0] + b[1],
        "Maturity 7 y, residual bp:": resid[4],
        "Maturity 5 y, residual bp:": resid[3],
        "RMSE at lambda 0.6, bp:": rmse,
        "7y pricing error, fitted minus observed:": 100 * np.exp(-y7 * 0.07) - 100 * np.exp(-0.0678 * 7),
    }
    for lam in (0.3, 0.45, 0.9):
        bl, rl, _ = fit(lam)
        out[f"lambda {lam} RMSE bp:"] = rl
        out[f"lambda {lam} fitted 30y percent:"] = float((X(lam, 30.0) @ bl)[0])
    from scipy import optimize
    xstar = optimize.brentq(lambda x: np.exp(-x) / x - (1 - np.exp(-x)) / x**2 + np.exp(-x), 0.5, 5.0)
    out["Curvature loading peaks at lambda*tau:"] = xstar

    # The same data with the 10-year yield 3bp higher, refitted on the grid.
    y2 = y.copy()
    y2[5] = 6.89

    def fit2(lam):
        beta, *_ = np.linalg.lstsq(X(lam, tau), y2, rcond=None)
        return beta, np.sqrt(np.mean((y2 - X(lam, tau) @ beta) ** 2)) * 100

    grid2 = {lam: fit2(lam) for lam in (0.3, 0.45, 0.6, 0.9)}
    best2 = min(grid2, key=lambda lam: grid2[lam][1])
    b2, r2 = grid2[best2]
    b6, r6 = grid2[0.6]

    def y30(lam, beta):
        return float((X(lam, 30.0) @ beta)[0])

    base30 = y30(0.6, b)
    out["Base RMSE gap, lambda 0.9 minus 0.6, bp:"] = fit(0.9)[1] - fit(0.6)[1]
    out["10y yield up 3bp: best lambda on the grid:"] = best2
    out["10y yield up 3bp: RMSE at lambda 0.6, bp:"] = r6
    out["10y yield up 3bp: RMSE at the best lambda, bp:"] = r2
    out["10y yield up 3bp: beta2 at the best lambda, percent:"] = b2[2]
    out["10y yield up 3bp: hump maturity at the best lambda, years:"] = xstar / best2
    out["10y yield up 3bp: fitted 30y at the best lambda, percent:"] = y30(best2, b2)
    out["10y yield up 3bp: change in the fitted 30y, bp:"] = (y30(best2, b2) - base30) * 100
    out["10y yield up 3bp, lambda fixed at 0.6: beta2 percent:"] = b6[2]
    out["10y yield up 3bp, lambda fixed at 0.6: change in the fitted 30y, bp:"] = (y30(0.6, b6) - base30) * 100
    return out


def _independent_30_5():
    import numpy as np
    from scipy import stats

    a, b, s, r0, T = 0.3, 0.05, 0.01, 0.03, 5.0
    B = (1 - np.exp(-a * T)) / a
    # Vasicek price from the Gaussian integral of r: E[exp(-X)] = exp(-mean + var/2).
    mean_int = b * T + (r0 - b) * B
    var_int = s**2 / a**2 * (T - 2 * B + (1 - np.exp(-2 * a * T)) / (2 * a))
    p_vas = np.exp(-mean_int + var_int / 2)
    m1 = r0 * np.exp(-a) + b * (1 - np.exp(-a))
    sd1 = np.sqrt(s**2 * (1 - np.exp(-2 * a)) / (2 * a))
    sc = s / np.sqrt(r0)
    g = np.sqrt(a**2 + 2 * sc**2)
    den = (g + a) * np.expm1(g * T) + 2 * g
    p_cir = (2 * g * np.exp((a + g) * T / 2) / den) ** (2 * a * b / sc**2) * np.exp(-2 * np.expm1(g * T) / den * r0)

    def vas_yield(tau):
        Bt = (1 - np.exp(-a * tau)) / a
        mi = b * tau + (r0 - b) * Bt
        vi = s**2 / a**2 * (tau - 2 * Bt + (1 - np.exp(-2 * a * tau)) / (2 * a))
        return (mi - vi / 2) / tau

    # Euler recursion mean without noise: r_{k+1} = r_k + a(b - r_k)dt, 12 steps.
    r = r0
    for _ in range(12):
        r = r + a * (b - r) / 12
    # The same bond if the true speed is 0.1, priced from the Gaussian integral of r.
    at = 0.1
    Bt = (1 - np.exp(-at * T)) / at
    p_true = np.exp(-(b * T + (r0 - b) * Bt) + s**2 / at**2 * (T - 2 * Bt + (1 - np.exp(-2 * at * T)) / (2 * at)) / 2)
    mt = r0 * np.exp(-at) + b * (1 - np.exp(-at))
    st = np.sqrt(s**2 * (1 - np.exp(-2 * at)) / (2 * at))
    return {
        "Half-life of a rate shock, years:": np.log(2) / a,
        "Vasicek B(5):": B,
        "Vasicek 5y zero price:": p_vas,
        "Vasicek 5y yield, continuous, percent:": -np.log(p_vas) / T * 100,
        "Vasicek long yield limit percent:": (b - s**2 / (2 * a**2)) * 100,
        "Vasicek mean of r(1) percent:": m1 * 100,
        "Vasicek sd of r(1) percent:": sd1 * 100,
        "Q-probability r(1) < 0, per million:": stats.norm.cdf(-m1 / sd1) * 1e6,
        "Same with sigma doubled, percent:": stats.norm.cdf(-m1 / (2 * sd1)) * 100,
        "CIR gamma:": g,
        "CIR 5y zero price:": p_cir,
        "CIR minus Vasicek 5y yield, bp:": (np.log(p_vas) - np.log(p_cir)) / T * 1e4,
        "Feller ratio 2ab / sigma_c^2:": 2 * a * b / sc**2,
        "Vasicek minus Cedar zero at 1 y, bp:": (vas_yield(1.0) * 100 - 2.9559) * 100,
        "Vasicek minus Cedar zero at 4 y, bp:": (vas_yield(4.0) * 100 - 4.2006) * 100,
        "Euler 12-step mean without noise percent:": r * 100,
        "True a = 0.1: half-life, years:": np.log(2) / at,
        "True a = 0.1: 5y zero price:": p_true,
        "True a = 0.1: 5y yield, continuous, percent:": -np.log(p_true) / T * 100,
        "Model a = 0.3 minus true 5y yield, bp:": (np.log(p_true) - np.log(p_vas)) / T * 1e4,
        "True a = 0.1: 5y yield loading on r, B/tau:": Bt / T,
        "Share of a short-rate move covered by the a = 0.3 loading, percent:": B / Bt * 100,
        "True a = 0.1: Q-probability r(1) < 0, percent:": stats.norm.cdf(-mt / st) * 100,
        "True a = 0.1: long yield limit percent:": (b - s**2 / (2 * at**2)) * 100,
    }


def _independent_30_6():
    import numpy as np
    from scipy import integrate, optimize, stats

    lam = 0.02 / 0.6
    r, R = 0.04, 0.40
    t = np.arange(1.0, 6.0)
    cf = np.array([7.0, 7.0, 7.0, 7.0, 107.0])
    surv = np.exp(-lam * t)
    disc = np.exp(-r * t)
    zero_rec = float(cf @ (disc * surv))
    # Recovery of par: integrate the default density times the discounted recovery.
    rp = zero_rec + integrate.quad(lambda u: 100 * R * lam * np.exp(-(r + lam) * u), 0, 5)[0]
    rmv = float(cf @ np.exp(-(r + lam * (1 - R)) * t))
    rt = float(cf @ (disc * (surv + R * (1 - surv))))
    rf = float(cf @ disc)

    def ycont(p):
        return optimize.brentq(lambda y: float(cf @ np.exp(-y * t)) - p, -0.2, 0.5)

    V, D, sv, rr, T = 100.0, 80.0, 0.25, 0.03, 1.0
    d1 = (np.log(V / D) + (rr + sv**2 / 2) * T) / (sv * np.sqrt(T))
    d2 = d1 - sv * np.sqrt(T)
    E = V * stats.norm.cdf(d1) - D * np.exp(-rr * T) * stats.norm.cdf(d2)
    debt = V - E
    d2p = (np.log(V / D) + (0.08 - sv**2 / 2) * T) / (sv * np.sqrt(T))

    def merton_debt(TT):
        # debt = default-free debt minus a Black-Scholes put on the assets
        a1 = (np.log(V / D) + (rr + sv**2 / 2) * TT) / (sv * np.sqrt(TT))
        a2 = a1 - sv * np.sqrt(TT)
        put = D * np.exp(-rr * TT) * stats.norm.cdf(-a2) - V * stats.norm.cdf(-a1)
        debt_ = D * np.exp(-rr * TT) - put
        return (-np.log(debt_ / D) / TT - rr) * 1e4, stats.norm.cdf(-a2), put / (D * np.exp(-rr * TT) * stats.norm.cdf(-a2))

    s3, pd3, lgd3 = merton_debt(0.25)
    s1m = merton_debt(1 / 12)[0]
    return {
        "Hazard rate percent per year:": lam * 100,
        "5y survival probability:": np.exp(-5 * lam),
        "5y cumulative default probability percent:": (1 - np.exp(-5 * lam)) * 100,
        "Risk-free price:": rf,
        "Price, recovery of market value:": rmv,
        "Price, recovery of par:": rp,
        "Price, recovery of treasury:": rt,
        "Price, zero recovery:": zero_rec,
        "Spread, recovery of par, bp:": (ycont(rp) - ycont(rf)) * 1e4,
        "Spread, recovery of treasury, bp:": (ycont(rt) - ycont(rf)) * 1e4,
        "Merton d1:": d1,
        "Equity value:": E,
        "Debt value:": debt,
        "Merton credit spread, bp:": (-np.log(debt / D) / T - rr) * 1e4,
        "Risk-neutral default probability percent:": stats.norm.cdf(-d2) * 100,
        "Real-world default probability percent:": stats.norm.cdf(-d2p) * 100,
        "Merton spread, debt due in 3 months, bp:": s3,
        "Merton default probability over 3 months, percent:": pd3 * 100,
        "Merton implied loss given default, 3 months, percent:": lgd3 * 100,
        "Merton spread, debt due in 1 month, bp:": s1m,
        "Miss against a 1-month quote of 200bp, bp:": 200 - s1m,
    }


def _independent_30_7():
    import numpy as np

    def boot(shift):
        quotes = np.array([0.03, 0.035, 0.0395, 0.0425]) + shift
        d = [1 / (1 + quotes[0])]
        for y in quotes[1:]:
            d.append((1 - y * sum(d)) / (1 + y))
        return np.array(d)

    d = boot(0.0)
    A = d.sum()
    S = (1 - d[-1]) / A
    N, K = 1e7, 0.04
    value = lambda dd: N * (K * dd.sum() - (1 - dd[-1]))
    n = np.array([1, 1, 1, 1, 3])
    sofr = np.array([4.30, 4.31, 4.29, 4.32, 4.35]) / 100
    g = np.prod(1 + sofr * n / 360)
    indo = np.array([5.90, 5.92, 5.88, 5.91, 5.95]) / 100
    gi = np.prod(1 + indo * n / 365)
    fwd = np.r_[1 / d[0], d[:-1] / d[1:]] - 1      # one-year overnight forwards
    basis = 0.0015
    float_term = N * float(d @ (fwd + basis))        # term forwards projected, discounted on the overnight curve
    return {
        "Annuity, sum of discount factors:": A,
        "4y par swap rate percent:": S * 100,
        "Fixed leg PV:": N * K * A,
        "Floating leg PV:": N * (1 - d[-1]),
        "Receive-fixed swap value:": N * A * (K - S),
        "Annuity DV01 per bp of swap rate:": N * A * 1e-4,
        "Curve DV01, central difference:": (value(boot(-1e-4)) - value(boot(1e-4))) / 2,
        "SOFR-style growth factor:": g,
        "SOFR-style compounded rate ACT/360 percent:": (g - 1) * 360 / 7 * 100,
        "Day-weighted simple average percent:": float(sofr @ n) / 7 * 100,
        "Interest on USD 10m for the week:": (g - 1) * N,
        "INDONIA-style compounded rate ACT/365 percent:": (gi - 1) * 365 / 7 * 100,
        "Interest on Rp 100 billion for the week, Rp:": (gi - 1) * 1e11,
        "Term-rate floating leg PV:": float_term,
        "Par rate on the term index percent:": float(d @ (fwd + basis)) / A * 100,
        "Receive-fixed swap value on the term index:": N * K * A - float_term,
        "Single-curve overstatement of the receiver's value:": float_term - N * (1 - d[-1]),
        "Overstatement in annuity DV01s:": (float_term - N * (1 - d[-1])) / (N * A * 1e-4),
        "Single-curve value of a 4.40% receive-fixed par swap on the term index:": N * A * (0.044 - S),
    }


def _independent_30_8():
    import numpy as np

    L, y = 1e10, 0.06
    pvl = L / (1 + y) ** 7
    # Solve the two matching equations as a linear system.
    w3, w10 = np.linalg.solve(np.array([[1.0, 1.0], [3.0, 10.0]]), np.array([1.0, 7.0]))
    f3 = w3 * pvl * (1 + y) ** 3
    f10 = w10 * pvl * (1 + y) ** 10

    def pv_zero(face, t, rate):
        return face / (1 + rate) ** t

    def surplus(s3, s7, s10):
        return pv_zero(f3, 3, y + s3) + pv_zero(f10, 10, y + s10) - pv_zero(L, 7, y + s7)

    def conv(t):   # second derivative of (1+y)^-t over (1+y)^-t
        return t * (t + 1) / (1 + y) ** 2

    tw = lambda t: -0.005 + (t - 3) / 7 * 0.01
    p3 = pv_zero(f3, 3, 0.07)
    p10 = pv_zero(f10, 10, 0.07)
    pvl2 = L / 1.06 ** 7
    fly = surplus(0.002, -0.002, 0.002)
    # DV01s (Rp per bp) of the 3y zero, the 10y zero and the liability: t/(1+y) x PV x 1e-4
    dvs = [t / (1 + y) * pv_zero(face, t, y) * 1e-4 for face, t in ((f3, 3), (f10, 10), (L, 7))]
    return {
        "Liability PV, Rp:": pvl,
        "PV weight in the 10y zero:": w10,
        "Face of the 3y zero, Rp:": f3,
        "Face of the 10y zero, Rp:": f10,
        "Asset convexity:": w3 * conv(3) + w10 * conv(10),
        "Liability convexity:": conv(7),
        "DV01 of the liability, Rp:": 7 / (1 + y) * pvl * 1e-4,
        "Surplus after +100bp parallel, Rp:": surplus(0.01, 0.01, 0.01),
        "Surplus after -100bp parallel, Rp:": surplus(-0.01, -0.01, -0.01),
        "Surplus after the twist, Rp:": surplus(tw(3), tw(7), tw(10)),
        "Surplus after the reverse twist, Rp:": surplus(-tw(3), -tw(7), -tw(10)),
        "Asset Macaulay duration after +100bp:": (3 * p3 + 10 * p10) / (p3 + p10),
        "Fisher-Weil face of the 3y zero, Rp:": w3 * pvl2 * 1.05 ** 3,
        "Fisher-Weil face of the 10y zero, Rp:": w10 * pvl2 * 1.065 ** 10,
        "Surplus after the curvature move, Rp:": fly,
        "Curvature-move loss, percent of the liability PV:": -fly / pvl * 100,
        "Curvature-move loss over the +100bp parallel gain:": -fly / surplus(0.01, 0.01, 0.01),
        "Key-rate DV01 estimate of the curvature move, Rp:": -(dvs[0] + dvs[1]) * 20 - dvs[2] * 20,
    }


def _independent_30_9():
    import numpy as np
    from scipy import optimize

    quotes = np.array([0.03, 0.035, 0.0395, 0.0425, 0.0445, 0.047, 0.049])
    t = np.arange(1, 11, dtype=float)

    def bootstrap(q):
        d = np.ones(11)
        d[1] = 1 / (1 + q[0])
        for T, c in zip([2, 3, 4, 5], q[1:5]):
            d[T] = (1 - c * d[1:T].sum()) / (1 + c)

        def with_node(lo, hi, x):
            out = d.copy()
            w = np.arange(lo, hi + 1) - lo
            out[lo:hi + 1] = np.exp(np.log(out[lo]) + w / (hi - lo) * (np.log(x) - np.log(out[lo])))
            return out

        x7 = optimize.brentq(lambda x: q[5] * with_node(5, 7, x)[1:8].sum() + x - 1, 0.3, 1.0, xtol=1e-15)
        d = with_node(5, 7, x7)
        x10 = optimize.brentq(lambda x: q[6] * with_node(7, 10, x)[1:11].sum() + x - 1, 0.3, 1.0, xtol=1e-15)
        return with_node(7, 10, x10)[1:]

    d = bootstrap(quotes)
    fwd = np.r_[1 / d[0], d[:-1] / d[1:]] - 1
    nodes = np.array([1, 2, 3, 4, 5, 7, 10])
    zn = -np.log(d[nodes - 1]) / nodes * 100

    def design(lam, tau):
        x = lam * tau
        slope = (1 - np.exp(-x)) / x
        return np.column_stack([np.ones_like(x), slope, slope - np.exp(-x)])

    def ns_fit(lam):
        beta = np.linalg.lstsq(design(lam, nodes.astype(float)), zn, rcond=None)[0]
        resid = zn - design(lam, nodes.astype(float)) @ beta
        return beta, np.sqrt(np.mean(resid ** 2)) * 100

    grid = 0.1 * np.arange(1, 21)
    rmses = np.array([ns_fit(g)[1] for g in grid])
    lam = grid[np.argmin(rmses)]
    beta, rmse = ns_fit(lam)
    d_ns = np.exp(-(design(lam, t) @ beta) / 100 * t)

    book = [(3, 5.0, 1e7), (5, 6.0, 1e7), (10, 4.0, 5e6)]

    def flows(T, c):
        cf = np.zeros(10)
        cf[:T] = c
        cf[T - 1] += 100
        return cf

    def value(dfs):
        return sum(flows(T, c) @ dfs * face / 100 for T, c, face in book)

    def shifted(dz):   # dz: rate change at each of the ten annual dates
        return d * np.exp(-dz * t)

    v0 = value(d)
    analytic = sum((flows(T, c) * t) @ d * face / 100 for T, c, face in book) * 1e-4
    bump = (value(shifted(-1e-4 * np.ones(10))) - value(shifted(1e-4 * np.ones(10)))) / 2
    tents = [np.interp(t, [2, 5, 10], np.eye(3)[i]) for i in range(3)]
    krd = [(value(shifted(-1e-4 * w)) - value(shifted(1e-4 * w))) / 2 for w in tents]
    twist = np.interp(t, [2, 10], [-0.0025, 0.0025])
    quote_dv01 = (value(bootstrap(quotes - 1e-4)) - value(bootstrap(quotes + 1e-4))) / 2
    bad = quotes.copy()
    bad[5] = 0.0407                      # the 7-year quote typed as 4.07% instead of 4.70%
    db = bootstrap(bad)
    fb = np.r_[1 / db[0], db[:-1] / db[1:]] - 1
    return {
        "Year 5 discount factor:": d[4],
        "Year 7 discount factor:": d[6],
        "Year 10 discount factor:": d[9],
        "Year 10 zero rate, continuous, percent:": -np.log(d[9]) / 10 * 100,
        "Highest 1y forward, annual, percent:": fwd.max() * 100,
        "Highest 1y forward, continuous, percent:": np.log1p(fwd.max()) * 100,
        "NS RMSE at lambda 0.3, bp:": ns_fit(0.3)[1],
        "NS RMSE at lambda 0.6, bp:": ns_fit(0.6)[1],
        "Best lambda on the grid 0.1 to 2.0:": round(float(lam), 1),
        "NS RMSE at the best lambda, bp:": rmse,
        "beta0 (long-end level) percent:": beta[0],
        "beta2 (curvature) percent:": beta[2],
        "Bond 10 y price, bootstrap curve:": flows(10, 4.0) @ d,
        "Bond 5 y price, NS minus bootstrap, cents per 100:": (flows(5, 6.0) @ d_ns - flows(5, 6.0) @ d) * 100,
        "Portfolio value, bootstrap curve:": v0,
        "Portfolio value, NS minus bootstrap:": value(d_ns) - v0,
        "Analytic DV01, parallel zero shift:": analytic,
        "Bump-and-reprice DV01, parallel zero shift:": bump,
        "DV01 to a 1bp bump of every par quote:": quote_dv01,
        "Key-rate DV01 at 5y:": krd[1],
        "Sum of key-rate DV01s:": sum(krd),
        "Value change, +100bp parallel:": value(shifted(0.01 * np.ones(10))) - v0,
        "Value change, twist -25bp at 2y to +25bp at 10y:": value(shifted(twist)) - v0,
        "Mistyped 7y quote, lowest 1y forward, annual, percent:": fb.min() * 100,
        "Mistyped 7y quote, forward 7y-10y, annual, percent:": fb[7] * 100,
        "Mistyped 7y quote, portfolio value change:": value(db) - v0,
        "Mistyped 7y quote, price of a 7y bond with a 4.70% coupon:": flows(7, 4.7) @ db,
        "Mistyped 7y quote, forward jump at the 5y node, bp:": (fb[5] - fb[4]) * 1e4,
        "Mistyped 7y quote, forward jump at the 7y node, bp:": (fb[7] - fb[6]) * 1e4,
        "Correct curve, forward jump at the 7y node, bp:": (fwd[7] - fwd[6]) * 1e4,
    }


EXPECTED = {
    "30.1": _independent_30_1,
    "30.2": _independent_30_2,
    "30.3": _independent_30_3,
    "30.4": _independent_30_4,
    "30.5": _independent_30_5,
    "30.6": _independent_30_6,
    "30.7": _independent_30_7,
    "30.8": _independent_30_8,
    "30.9": _independent_30_9,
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
    course = next(c for c in CATALOG if c["id"] == "fixed-income")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"30.{i}" for i in range(1, 10)]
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
