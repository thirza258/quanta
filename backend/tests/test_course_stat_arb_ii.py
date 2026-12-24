# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the stat-arb-ii lessons (42.1-42.9).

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


def _independent_42_1():
    import numpy as np
    from scipy import linalg, stats
    from statsmodels.tsa.coint_tables import c_sja, c_sjt

    T = 250
    S00 = np.array([[1.0, 0.3, 0.2], [0.3, 1.0, 0.25], [0.2, 0.25, 1.0]])
    S11 = np.array([[4.0, 2.0, 1.5], [2.0, 3.0, 1.2], [1.5, 1.2, 2.5]])
    S01 = np.array([[-0.50, 0.20, 0.10], [0.15, -0.20, 0.05], [0.10, 0.05, -0.10]])
    S01b = np.array([[-0.45, 0.10, 0.20], [0.10, -0.20, 0.05], [0.15, 0.05, -0.12]])

    def solve(s01):
        # Generalised symmetric eigenproblem |lambda S11 - S10 S00^-1 S01| = 0.
        lam, vec = linalg.eigh(s01.T @ np.linalg.solve(S00, s01), S11)
        order = np.argsort(lam)[::-1]
        lam, vec = lam[order], vec[:, order]
        return lam, vec[:, 0] / vec[0, 0]

    lam, beta = solve(S01)
    trace = [-T * np.log(1 - lam[r:]).sum() for r in range(3)]
    alpha = S01 @ beta / (beta @ S11 @ beta)
    lam2, beta2 = solve(S01b)
    trace2 = [-T * np.log(1 - lam2[r:]).sum() for r in range(3)]
    A2 = S01b.T @ np.linalg.solve(S00, S01b)
    lam_r = beta @ A2 @ beta / (beta @ S11 @ beta)
    M = np.linalg.solve(S11, S01.T @ np.linalg.solve(S00, S01))
    return {
        "Trace of M:": np.trace(M),
        "Determinant of M x 1e6:": np.linalg.det(M) * 1e6,
        "Eigenvalue 1 (power iteration):": lam[0],
        "Eigenvalue 2:": lam[1],
        "Eigenvalue 3:": lam[2],
        "Trace statistic r=0:": trace[0],
        "Trace statistic r<=1:": trace[1],
        "Trace statistic r<=2:": trace[2],
        "Sum of roots 2 and 3 (trace minus root 1):": lam[1] + lam[2],
        "Convergence ratio, root 2 over root 1:": lam[1] / lam[0],
        "5% trace critical value r=0:": c_sjt(3, 0)[1],
        "5% trace critical value r<=1:": c_sjt(2, 0)[1],
        "5% trace critical value r<=2:": c_sjt(1, 0)[1],
        "Same, no deterministic terms, r=0:": c_sjt(3, -1)[1],
        "Same, no deterministic terms, r<=1:": c_sjt(2, -1)[1],
        "Same, no deterministic terms, r<=2:": c_sjt(1, -1)[1],
        "Max-eigenvalue statistic r=0:": -T * np.log(1 - lam[0]),
        "Max-eigenvalue statistic r=1:": -T * np.log(1 - lam[1]),
        "5% max-eigenvalue critical value r=0:": c_sja(3, 0)[1],
        "5% max-eigenvalue critical value r=1:": c_sja(2, 0)[1],
        "Basket weight B2:": beta[1],
        "Basket weight B3:": beta[2],
        "Loading on B1:": alpha[0],
        "Loading on B2:": alpha[1],
        "Loading on B3:": alpha[2],
        "Basket adjustment per day:": beta @ alpha,
        "Window 2 eigenvalue 1:": lam2[0],
        "Window 2 trace r=0:": trace2[0],
        "Window 2 trace r<=1:": trace2[1],
        "Window 2 basket weight B2:": beta2[1],
        "Window 2 basket weight B3:": beta2[2],
        "Window 1 weights, restricted eigenvalue in window 2:": lam_r,
        "One minus the restricted root:": 1 - lam_r,
        "One minus the window 2 root:": 1 - lam2[0],
        "LR statistic for the window 1 weights:": T * np.log((1 - lam_r) / (1 - lam2[0])),
        "Chi-square 5% critical value, 2 degrees of freedom:": stats.chi2.ppf(0.95, 2),
        "B3 units left unhedged per unit of B1:": beta[2] - beta2[2],
        "Basket move after a 10-point B3 rally:": 10 * (beta[2] - beta2[2]),
        "B1 move that restores the window-2 basket after a lasting 10-point B3 rise:": -10 * beta2[2],
        "First-day move of the window-1 basket, B3 case:": 10 * beta[2],
        "B2 units over-hedged per unit of B1:": beta2[1] - beta[1],
        "B1 move that restores the window-2 basket after a lasting joint rise:": -10 * (beta2[1] + beta2[2]),
        "First-day move of the window-1 basket, joint case:": 10 * (beta[1] + beta[2]),
        "Basket move after a joint 10-point rally in B2 and B3:": 10 * ((beta[1] - beta2[1]) + (beta[2] - beta2[2])),
    }


def _independent_42_2():
    import numpy as np
    from scipy import integrate, special, stats

    b, se, cost = 0.95, 0.5, 0.4
    kappa = -np.log(b)
    sd_eq = se / np.sqrt(1 - b**2)

    def legs(d, k):
        # Expected first-passage times of the standardized OU between -d and +d,
        # from the scale and speed densities; their sum must equal Bertram's cycle.
        up = integrate.quad(lambda y: np.exp(y * y / 2) * np.sqrt(2 * np.pi) * stats.norm.cdf(y), -d, d)[0] / k
        down = integrate.quad(lambda y: np.exp(y * y / 2) * np.sqrt(2 * np.pi) * stats.norm.sf(y), -d, d)[0] / k
        return up, down

    def cycle(d, k):
        return np.pi / k * (special.erfi(d / np.sqrt(2)) - special.erfi(-d / np.sqrt(2)))

    def rate(d, k, s):
        return (2 * d * s - cost) / cycle(d, k)

    grid = np.round(np.arange(1, 61) * 0.05, 2)
    d0 = grid[np.argmax([rate(d, kappa, sd_eq) for d in grid])]
    up, down = legs(d0, kappa)
    bt = 0.99
    kt = -np.log(bt)
    st = se / np.sqrt(1 - bt**2)
    dt = d0 * sd_eq / st
    d2 = grid[np.argmax([rate(d, kt, st) for d in grid])]
    return {
        "Mean-reversion speed kappa per day:": kappa,
        "Stationary sd (points):": sd_eq,
        "Half-life (days):": np.log(2) / kappa,
        "Diffusion sigma per root day:": np.sqrt(2 * kappa) * sd_eq,
        "erfi at d = 0.75:": special.erfi(0.75 / np.sqrt(2)),
        "Largest erfi argument on the grid:": 3 / np.sqrt(2),
        "Optimal band d (sd units):": d0,
        "Band in points:": d0 * sd_eq,
        "Profit per cycle net of cost (points):": 2 * d0 * sd_eq - cost,
        "Expected cycle at optimum (days):": up + down,
        "Expected holding time (days):": up,
        "Profit rate at optimum (points/day):": rate(d0, kappa, sd_eq),
        "Profit per cycle at d = 2 (points):": 4 * sd_eq - cost,
        "Expected cycle at d = 2 (days):": cycle(2.0, kappa),
        "Profit rate at d = 2 (points/day):": rate(2.0, kappa, sd_eq),
        "Gross gain per cycle at d = 0.25 (points):": 0.5 * sd_eq,
        "Profit rate at d = 0.25 (points/day):": rate(0.25, kappa, sd_eq),
        "Cost over stationary sd:": cost / sd_eq,
        "True half-life (days):": np.log(2) / kt,
        "True stationary sd (points):": st,
        "Same point band in true sd units:": dt,
        "True expected cycle (days):": sum(legs(dt, kt)),
        "True profit rate (points/day):": rate(dt, kt, st),
        "Re-optimised band under the true model (sd units):": d2,
        "Re-optimised profit rate (points/day):": rate(d2, kt, st),
        "Re-optimised expected cycle (days):": cycle(d2, kt),
        "Gain from re-optimising (percent):": (rate(d2, kt, st) / rate(dt, kt, st) - 1) * 100,
    }


def _independent_42_3():
    import numpy as np

    C = np.array([[1.0, 0.6, 0.5, 0.4], [0.6, 1.0, 0.55, 0.45],
                  [0.5, 0.55, 1.0, 0.35], [0.4, 0.45, 0.35, 1.0]])
    lam, vec = np.linalg.eigh(C)
    lam, vec = lam[::-1], vec[:, ::-1]
    v1 = vec[:, 0] * np.sign(vec[0, 0])
    v2 = vec[:, 1] * np.sign(vec[3, 1])
    a, b, se, X, F2 = 0.02, 0.90, 0.60, -1.6, -1.2
    m = a / (1 - b)
    sd_eq = se / np.sqrt(1 - b**2)
    # Loading of z_M1 on F2 = cov(z, F2)/var(F2), computed from C directly.
    load2 = (C @ v2)[3] / (v2 @ C @ v2)
    X2 = X - load2 * F2
    return {
        "Eigenvalue 1:": lam[0],
        "Variance explained by factor 1 (percent):": lam[0] / np.trace(C) * 100,
        "Eigenvector 1, B1:": v1[0],
        "Eigenvector 1, B2:": v1[1],
        "Eigenvector 1, B3:": v1[2],
        "Eigenvector 1, M1 (M1 loading on factor 1):": (C @ v1)[3] / (v1 @ C @ v1),
        "Eigenvalue 2:": lam[1],
        "Convergence ratio lambda2/lambda1:": lam[1] / lam[0],
        "Variance explained by factor 2 (percent):": lam[1] / np.trace(C) * 100,
        "Eigenvalues 3 and 4 together:": lam[2] + lam[3],
        "Eigenvector 2, B1:": v2[0],
        "Eigenvector 2, B2:": v2[1],
        "Eigenvector 2, B3:": v2[2],
        "Eigenvector 2, M1 (M1 loading on factor 2):": load2,
        "Factor 1 and 2 covariance v1'Cv2:": abs(v1 @ C @ v2),
        "Residual mean-reversion speed per day:": -np.log(b),
        "Residual half-life (days):": np.log(2) / -np.log(b),
        "Equilibrium mean m:": m,
        "Equilibrium sd:": sd_eq,
        "One-factor s-score:": (X - m) / sd_eq,
        "Part of X explained by factor 2:": load2 * F2,
        "Two-factor residual X:": X2,
        "Two-factor s-score (AR parameters held fixed):": (X2 - m) / sd_eq,
    }


def _independent_42_4():
    import numpy as np

    alpha = np.array([1.8, -1.2, 0.6, -0.9, 0.4])
    B = np.column_stack([np.ones(5), [1.2, 0.8, 1.0, 1.1, 0.9], [1.0, 1.0, 0.0, 0.0, 0.0]])
    coef, *_ = np.linalg.lstsq(B, alpha, rcond=None)
    P = B @ np.linalg.pinv(B)
    res = (np.eye(5) - P) @ alpha
    w = 100 * res / np.abs(res).sum()
    wn = 100 * alpha / np.abs(alpha).sum()
    # GLS weights by solving the KKT system of the constrained problem directly.
    D = np.diag([4.0, 4.0, 9.0, 9.0, 1.0])
    kkt = np.block([[D, B], [B.T, np.zeros((3, 3))]])
    sol = np.linalg.solve(kkt, np.concatenate([alpha, np.zeros(3)]))
    wd = 100 * sol[:5] / np.abs(sol[:5]).sum()
    true_beta = np.array([1.5, 0.8, 1.0, 1.1, 0.9])
    B2 = np.column_stack([np.ones(5), true_beta, B[:, 2]])
    r2 = alpha - B2 @ np.linalg.lstsq(B2, alpha, rcond=None)[0]
    w2 = 100 * r2 / np.abs(r2).sum()
    return {
        "Determinant of B'B:": np.linalg.det(B.T @ B),
        "Condition number of B'B (largest over smallest eigenvalue):": np.linalg.cond(B.T @ B),
        "Coefficient on ones:": coef[0],
        "Coefficient on beta:": coef[1],
        "Coefficient on bank dummy:": coef[2],
        "Residual B1:": res[0],
        "Residual B2:": res[1],
        "Residual M1:": res[2],
        "Residual M2:": res[3],
        "Residual M3:": res[4],
        "Fitted value M3:": (P @ alpha)[4],
        "Fitted value M2:": (P @ alpha)[3],
        "Residual gross:": np.abs(res).sum(),
        "Weight B1:": w[0],
        "Weight B2:": w[1],
        "Weight M1:": w[2],
        "Weight M2:": w[3],
        "Weight M3:": w[4],
        "Exposures B'w (dollar, beta, bank):": abs((B.T @ w)[2]),
        "Long side:": w[w > 0].sum(),
        "Short side:": w[w < 0].sum(),
        "Expected return of the neutral book per 100 gross:": alpha @ w / 100,
        "Naive book dollar exposure:": (B.T @ wn)[0],
        "Naive book beta exposure:": (B.T @ wn)[1],
        "Naive book bank exposure:": (B.T @ wn)[2],
        "Expected return of the naive book per 100 gross:": alpha @ wn / 100,
        "Return kept by neutrality (percent of naive):": (alpha @ w) / (alpha @ wn) * 100,
        "Share of squared signal norm kept, |(I-P)alpha|^2 / |alpha|^2 (percent):": res @ res / (alpha @ alpha) * 100,
        "GLS weight B1:": wd[0],
        "GLS weight B2:": wd[1],
        "GLS weight M1:": wd[2],
        "GLS weight M2:": wd[3],
        "GLS weight M3:": wd[4],
        "True beta exposure of the 'neutral' book:": w @ true_beta,
        "Loss on a 10% market fall per 100 gross:": 0.10 * (w @ true_beta),
        "Determinant of B'B with the corrected beta:": np.linalg.det(B2.T @ B2),
        "Condition number of B'B with the corrected beta:": np.linalg.cond(B2.T @ B2),
        "Re-hedged weight B1:": w2[0],
        "Re-hedged weight B2:": w2[1],
        "Re-hedged weight M1:": w2[2],
        "Re-hedged weight M2:": w2[3],
        "Re-hedged weight M3:": w2[4],
    }


def _independent_42_5():
    import numpy as np
    from scipy import optimize

    # Lesson 4.27 convention: one-way turnover 24 a year = 48 trades of A/20 per name a year.
    def net(A, borrow=0.015, trades=48):
        cost = 0.5 * 0.02 * np.sqrt(A / 20 / 5e6)
        return A * (0.09 - trades * (5e-4 + cost) - borrow / 2)

    def best(borrow, trades=48):
        r = optimize.minimize_scalar(lambda A: -net(A, borrow, trades) / 1e4, bounds=(1e4, 3e7),
                                     method="bounded", options={"xatol": 1e-4})
        return r.x

    a_star = best(0.015)
    a_zero = optimize.brentq(lambda A: net(A), 1e5, 3e7, xtol=1e-6)
    a8 = best(0.08)
    a_half = best(0.015, trades=24)
    # Peak-impact reading: the cost is two thirds of the formula.
    a_peak = optimize.minimize_scalar(
        lambda A: -(A * (0.09 - 48 * (5e-4 + (2 / 3) * 0.5 * 0.02 * np.sqrt(A / 20 / 5e6)) - 0.0075)) / 1e4,
        bounds=(1e4, 3e7), method="bounded", options={"xatol": 1e-4}).x
    out = {
        "Spread and fee drag per year (percent):": 48 * 5e-4 * 100,
        "Linear net edge k (percent):": (0.09 - 48 * 5e-4 - 0.015 / 2) * 100,
        "Impact coefficient h x 1e5:": 48 * 0.5 * 0.02 / np.sqrt(20 * 5e6) * 1e5,
        "Profit-maximizing gross A* (USD):": a_star,
        "Net P&L at A* (USD):": net(a_star),
        "Net return at A* (percent):": net(a_star) / a_star * 100,
        "Break-even gross A0 (USD):": a_zero,
        "A0 / A*:": a_zero / a_star,
        "Participation per trade at A* (percent of ADV):": a_star / 20 / 5e6 * 100,
        "k with miscounted turnover (percent):": (0.09 - 24 * 5e-4 - 0.0075) * 100,
        "h x 1e5 with miscounted turnover:": 24 * 0.5 * 0.02 / np.sqrt(20 * 5e6) * 1e5,
        "A* if turnover is miscounted as one trade per unit (USD):": a_half,
        "Ratio to the correct A*:": a_half / a_star,
        "A* if Y measured peak impact, cost two thirds of it (USD):": a_peak,
        "Fall in A* (percent):": (1 - a8 / a_star) * 100,
        "A* at 8% borrow (USD):": a8,
        "Net P&L at the new A* (USD):": net(a8, 0.08),
        "Net P&L at the old A* with 8% borrow (USD):": net(a_star, 0.08),
        "Break-even gross at 8% borrow (USD):": optimize.brentq(lambda A: net(A, 0.08), 1e4, 3e7, xtol=1e-6),
        "Long exposure left after a full recall at A* (USD):": 0.5 * a_star,
        "Loss on a 10% market fall after the recall (USD):": 0.5 * a_star * 0.10,
        "Recall loss over the year's expected net P&L:": 0.5 * a_star * 0.10 / net(a_star),
    }
    for size, label in ((2.5e5, "A = 0.25m"), (1e6, "A = 1m"), (2e6, "A = 2m")):
        cost = 0.5 * 0.02 * np.sqrt(size / 20 / 5e6)
        out[f"{label} participation per trade (percent of ADV):"] = size / 20 / 5e6 * 100
        out[f"{label} impact per trade (bp):"] = cost * 1e4
        out[f"{label} annual impact cost (USD):"] = 48 * size * cost
        out[f"{label} annual net P&L (USD):"] = net(size)
        out[f"{label} net return (percent):"] = net(size) / size * 100
    return out


def _independent_42_6():
    import numpy as np

    z = np.array([0.2, -0.5, 0.8, -0.3, 0.4, -0.9, 0.6, 0.1, 1.2, 1.8, 1.5, 2.4, 2.1, 2.8, 3.0, 2.6])
    S = np.zeros(len(z))
    s = 0.0
    for t, x in enumerate(z):
        s = max(0.0, s + x - 0.5)
        S[t] = s
    a4 = int(np.argmax(S > 4.0))
    a8 = int(np.argmax(S > 8.0))
    entry = int(np.argmax(z > 2.0))
    ssr = np.array([((z[:b] - z[:b].mean()) ** 2).sum() + ((z[b:] - z[b:].mean()) ** 2).sum()
                    for b in range(1, len(z))])
    best = int(np.argmin(ssr)) + 1
    after = z[entry + 1:] - z[entry]
    E, G, L = 100.0, 600.0, 6.0
    E1 = E - 0.03 * G
    G1 = L * E1
    E2 = E1 - 0.01 * G1
    return {
        "CUSUM after observation 9:": S[8],
        "CUSUM after observation 10:": S[9],
        "CUSUM after observation 11:": S[10],
        "Alarm with h = 4 at observation:": a4 + 1,
        "CUSUM at the h = 4 alarm:": S[a4],
        "First entry signal at observation:": entry + 1,
        "Alarm with h = 8 at observation:": a8 + 1,
        "CUSUM at the h = 8 alarm:": S[a8],
        "Loss on the short when h = 8 exits (z units):": z[a8] - z[entry],
        "Worst mark-to-market loss without a monitor (z units):": after.max(),
        "Observation of the worst loss:": entry + 2 + int(np.argmax(after)),
        "Loss stop at 0.6 fires at observation:": entry + 2 + int(np.argmax(after >= 0.6 - 1e-9)),
        "Open loss at the last observation (z units):": z[-1] - z[entry],
        "SSR with no break:": ((z - z.mean()) ** 2).sum(),
        "Best break after observation:": best,
        "SSR at the best break:": ssr.min(),
        "SSR with the break after observation 9:": ssr[8],
        "Mean before the break:": z[:best].mean(),
        "Mean after the break:": z[best:].mean(),
        "Equity after the move:": E1,
        "Leverage after the move:": G / E1,
        "Gross to cut (sell longs, buy back shorts):": G - G1,
        "Second-round loss:": 0.01 * G1,
        "Equity after the second round:": E2,
        "Further gross to cut:": G1 - L * E2,
        "Total gross cut:": G - L * E2,
    }


def _independent_42_7():
    import numpy as np

    q = np.array([0.40, 0.25, 0.10])
    bid = np.array([99.8, 199.6, 49.9])
    ask = np.array([100.2, 200.4, 50.1])
    mid = (bid + ask) / 2
    unit, fee, etf_bid = 50000, 1500.0, 95.60
    nav, buy, sell = q @ mid, q @ ask, q @ bid
    fair = q @ np.array([102.0, mid[1], mid[2]])
    buy_reopen = q @ np.array([102.2, ask[1], ask[2]])
    fin = unit * buy * 0.05 / 365
    return {
        "NAV per share at mid:": nav,
        "Basket cost per share at the asks:": buy,
        "Basket value per share at the bids:": sell,
        "Lower bound (redeem):": sell - fee / unit,
        "Upper bound (create):": buy + fee / unit,
        "Premium of the ETF bid to NAV (bp):": (etf_bid / nav - 1) * 1e4,
        "ETF bid above the upper bound:": etf_bid - buy - fee / unit,
        "Basket purchase for one unit:": unit * buy,
        "ETF sale for one unit:": unit * etf_bid,
        "Gross creation arbitrage:": unit * (etf_bid - buy),
        "Profit after the fee, before financing:": unit * (etf_bid - buy) - fee,
        "One day of financing at 5%:": fin,
        "Profit after financing:": unit * (etf_bid - buy) - fee - fin,
        "Band with one day of financing, lower:": sell - fee / unit - buy * 0.05 / 365,
        "Band with one day of financing, upper:": buy + fee / unit + buy * 0.05 / 365,
        "Fair NAV with A at 102:": fair,
        "ETF bid relative to fair NAV (bp):": (etf_bid / fair - 1) * 1e4,
        "Basket cost per share after A reopens:": buy_reopen,
        "P&L of the 'arbitrage' after the reopening:": unit * (etf_bid - buy_reopen) - fee,
    }


def _independent_42_8():
    import numpy as np
    from statsmodels.stats.multitest import multipletests

    p = np.array([0.0004, 0.003, 0.008, 0.012, 0.021, 0.04, 0.09, 0.2, 0.45, 0.8])
    m, q, pairs = len(p), 0.05, 190
    cm = (1.0 / np.arange(1, m + 1)).sum()
    count = {meth: int(multipletests(p, alpha=q, method=meth)[0].sum())
             for meth in ("bonferroni", "holm", "fdr_bh", "fdr_by")}
    adj = multipletests(p, alpha=q, method="fdr_bh")[1]
    # Family of 190: the other 180 p-values are at least 0.05; correct over the whole family.
    padded = np.concatenate([p, np.linspace(0.05, 0.99, 180)])
    return {
        "Candidate pairs:": pairs,
        "Expected false positives at 5% if every null is true:": pairs * q,
        "Chance of at least one false positive (independent tests):": 1 - (1 - q) ** pairs,
        "Expected smallest of 190 null p-values:": 1 / (pairs + 1),
        "Raw rejections at 5%:": int((p < q).sum()),
        "Bonferroni threshold:": q / m,
        "Bonferroni rejections:": count["bonferroni"],
        "Holm threshold for rank 3:": q / (m - 2),
        "Holm rejections:": count["holm"],
        "BH threshold for rank 5:": 5 * q / m,
        "BH threshold for rank 6:": 6 * q / m,
        "BH rejections:": count["fdr_bh"],
        "c(m) for m = 10:": cm,
        "BY threshold for rank 2:": 2 * q / (m * cm),
        "BY threshold for rank 3:": 3 * q / (m * cm),
        "BY rejections:": count["fdr_by"],
        "BH-adjusted p, rank 5:": adj[4],
        "BH-adjusted p, rank 6:": adj[5],
        "BH threshold for rank 1 over 190 tests:": q / pairs,
        "BH rejections over 190 tests:": int(multipletests(padded, alpha=q, method="fdr_bh")[0].sum()),
        "Bonferroni rejections over 190 tests:": int(multipletests(padded, alpha=q, method="bonferroni")[0].sum()),
    }


def _independent_42_9():
    import numpy as np

    B = np.column_stack([np.ones(5), [1.2, 0.8, 1.0, 1.1, 0.9], [1.0, 1.0, 0.0, 0.0, 0.0]])
    s = np.array([-1.8, 1.6, -1.4, 1.5, 0.3])
    signal = np.where(np.abs(s) > 1.25, -s, 0.0)
    coef = np.linalg.lstsq(B, signal, rcond=None)[0]
    res = signal - B @ coef
    w = 100 * res / np.abs(res).sum()
    R = np.array([[0.8, -0.5, 0.4, -0.3, 0.1], [0.5, -0.2, 0.3, -0.4, 0.0], [-0.3, 0.2, 0.1, 0.2, -0.1],
                  [-1.6, 1.1, -0.9, 0.8, 0.1], [-1.9, 1.4, -1.0, 1.2, -0.2]])
    pnl = R @ w / 100
    cum = np.cumsum(pnl)
    borrow = -w[w < 0].sum() * 0.0003
    net = cum - 0.10 - borrow * np.arange(1, 6)
    f5 = np.linalg.lstsq(B, R[4], rcond=None)[0]
    u5 = R[4] - B @ f5
    drift = w * np.prod(1 + R[:4] / 100, axis=0)
    out = {
        "Coefficient on ones:": coef[0],
        "Coefficient on beta:": coef[1],
        "Coefficient on bank dummy:": coef[2],
        "Fitted signal for M3:": (B @ coef)[4],
        "Weight B1:": w[0],
        "Weight B2:": w[1],
        "Weight M1:": w[2],
        "Weight M2:": w[3],
        "Weight M3:": w[4],
        "Short gross:": -w[w < 0].sum(),
        "Borrow per day per 100 gross:": borrow,
        "Stop at cumulative net -1.0 fires on day:": int(np.argmax(net <= -1.0)) + 1,
        "Stop overshoot beyond -1.0:": -1.0 - net[int(np.argmax(net <= -1.0))],
        "Day 5 factor part of P&L:": abs((B.T @ w) @ f5) / 100,
        "Day 5 residual part w'u:": w @ u5 / 100,
        "Day 5 loss on M2 short:": w[3] * R[4, 3] / 100,
        "Day 5 loss on M1 long:": w[2] * R[4, 2] / 100,
        "Day 5 loss on B1 long:": w[0] * R[4, 0] / 100,
        "Day 5 loss on B2 short:": w[1] * R[4, 1] / 100,
        "Day 5 result on M3 long:": w[4] * R[4, 4] / 100,
        "Day 5 residual contribution, M2:": w[3] * u5[3] / 100,
        "Day 5 residual contribution, M1:": w[2] * u5[2] / 100,
        "Day 5 residual contribution, B1:": w[0] * u5[0] / 100,
        "Day 5 residual contribution, B2:": w[1] * u5[1] / 100,
        "Day 5 residual contribution, M3:": w[4] * u5[4] / 100,
        "Cumulative gross P&L with drifting positions:": float(sum(
            (w * np.prod(1 + R[:d] / 100, axis=0)) @ R[d] / 100 for d in range(5))),
        "Dollar exposure after four days of drift:": drift.sum(),
        "Beta exposure after four days of drift:": drift @ B[:, 1],
    }
    for d in range(5):
        out[f"Day {d + 1} P&L per 100 gross:"] = pnl[d]
        out[f"Day {d + 1} cumulative gross P&L:"] = cum[d]
        out[f"Day {d + 1} cumulative net P&L:"] = net[d]
    return out


EXPECTED = {
    "42.1": _independent_42_1,
    "42.2": _independent_42_2,
    "42.3": _independent_42_3,
    "42.4": _independent_42_4,
    "42.5": _independent_42_5,
    "42.6": _independent_42_6,
    "42.7": _independent_42_7,
    "42.8": _independent_42_8,
    "42.9": _independent_42_9,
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
    course = next(c for c in CATALOG if c["id"] == "stat-arb-ii")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"42.{i}" for i in range(1, 10)]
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
