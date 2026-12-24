# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the causal-inference-finance lessons (38.1-38.9).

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


def _independent_38_1():
    import numpy as np

    is_large = np.array([True] * 4 + [False] * 4)
    y0 = np.where(is_large, 14.0, 32.0)
    tau = np.where(is_large, -1.0, -4.0)
    d = np.array([1, 1, 1, 0, 1, 0, 0, 0], dtype=bool)

    def contrasts(treat, untreated):
        y = np.where(treat, untreated + tau, untreated)
        eff = {s: y[(is_large == s) & treat].mean() - y[(is_large == s) & ~treat].mean() for s in (True, False)}
        w_treated = (treat & is_large).sum() / treat.sum()
        ate = is_large.mean() * eff[True] + (1 - is_large.mean()) * eff[False]
        att = w_treated * eff[True] + (1 - w_treated) * eff[False]
        return y, eff, ate, att

    y, eff, ate_adj, att_adj = contrasts(d, y0)
    naive = y[d].mean() - y[~d].mean()
    bias = y0[d].mean() - y0[~d].mean()
    y0_conf = y0.copy()
    y0_conf[4] = 26.0
    y_conf, eff_conf, ate_conf, _ = contrasts(d, y0_conf)
    d_rand = np.array([1, 1, 0, 0, 1, 1, 0, 0], dtype=bool)
    y_rand = np.where(d_rand, y0 + tau, y0)
    keep = y_rand <= 30
    keep_self = y <= 30
    return {
        "ATE (bps):": tau.mean(),
        "ATT (bps):": tau[d].mean(),
        "ATU (bps):": tau[~d].mean(),
        "Mean spread of joiners (bps):": y[d].mean(),
        "Mean spread of non-joiners (bps):": y[~d].mean(),
        "Naive difference (bps):": naive,
        "Selection bias (bps):": bias,
        "ATT plus selection bias (bps):": tau[d].mean() + bias,
        "Large-cap contrast (bps):": eff[True],
        "Small-cap contrast (bps):": eff[False],
        "Adjusted ATE (bps):": ate_adj,
        "Adjusted ATT (bps):": att_adj,
        "Confounded naive difference (bps):": y_conf[d].mean() - y_conf[~d].mean(),
        "Confounded small-cap contrast (bps):": eff_conf[False],
        "Confounded adjusted ATE (bps):": ate_conf,
        "Randomized naive difference (bps):": y_rand[d_rand].mean() - y_rand[~d_rand].mean(),
        "Survivors' difference, randomized (bps):": y_rand[d_rand & keep].mean() - y_rand[~d_rand & keep].mean(),
        "Survivors' difference, self-selected (bps):": y[d & keep_self].mean() - y[~d & keep_self].mean(),
    }


def _independent_38_2():
    import numpy as np
    from scipy import stats

    c = stats.chi2.ppf(0.95, 1)
    zq = stats.norm.ppf(0.975)
    p1, p0 = 0.5, 0.1
    v_pi = p1 * (1 - p1) / 100 + p0 * (1 - p0) / 100
    v_rho, cov = 0.09, -0.0052
    vcov = np.array([[v_rho, cov], [cov, v_pi]])

    def summary(pi, rho):
        beta = rho / pi
        grad = np.array([1 / pi, -rho / pi ** 2])           # d beta / d(rho, pi)
        se = float(np.sqrt(grad @ vcov @ grad))
        coeffs = np.array([pi ** 2 - c * v_pi, -2 * (rho * pi - c * cov), rho ** 2 - c * v_rho])
        disc = coeffs[1] ** 2 - 4 * coeffs[0] * coeffs[2]
        roots = np.sort(np.roots(coeffs).real) if disc > 0 else None
        return beta, pi ** 2 / v_pi, se, coeffs, disc, roots

    beta, f_stat, se, coeffs, disc, roots = summary(p1 - p0, -1.2)
    wb, wf, wse, wco, wdisc, _ = summary(0.06, -0.18)
    return {
        "Complier share (first stage):": p1 - p0,
        "First-stage SE:": np.sqrt(v_pi),
        "Wald estimate, LATE (bps):": beta,
        "First-stage F:": f_stat,
        "Delta-method SE (bps):": se,
        "Wald interval lower (bps):": beta - zq * se,
        "Wald interval upper (bps):": beta + zq * se,
        "AR coefficient a:": coeffs[0],
        "AR coefficient b:": coeffs[1],
        "AR coefficient c0:": coeffs[2],
        "AR discriminant:": disc,
        "AR set lower (bps):": roots[0],
        "AR set upper (bps):": roots[1],
        "Weak case first-stage F:": wf,
        "Weak case delta-method SE (bps):": wse,
        "Weak case Wald interval lower (bps):": wb - zq * wse,
        "Weak case Wald interval upper (bps):": wb + zq * wse,
        "Weak case AR coefficient a:": wco[0],
        "Weak case AR discriminant:": wdisc,
        "Exclusion bias, weak first stage (bps):": -0.1 / 0.06,
    }


def _independent_38_3():
    import numpy as np

    def build(levels, starts, slope, extra_never=None):
        rows = []
        for unit, (level, g) in enumerate(zip(levels, starts)):
            for t in range(1, 7):
                k = t - g + 1
                tau = slope * k if t >= g else 0.0
                rows.append((unit, t, float(t >= g), level + tau, tau))
        if extra_never is not None:
            for t in range(1, 7):
                rows.append((len(levels), t, 0.0, extra_never, 0.0))
        return np.array(rows)

    def twfe(data):
        units = np.unique(data[:, 0]).astype(int)
        X = [data[:, 2]]
        X += [(data[:, 0] == u).astype(float) for u in units]
        X += [(data[:, 1] == t).astype(float) for t in range(2, 7)]
        coef, *_ = np.linalg.lstsq(np.column_stack(X), data[:, 3], rcond=None)
        return coef[0]

    data = build([20.0, 24.0], [2, 4], -2.0)
    treated = data[:, 2] == 1
    # Residualize D on the two sets of dummies by least squares.
    units = np.unique(data[:, 0]).astype(int)
    dummies = np.column_stack([(data[:, 0] == u).astype(float) for u in units] +
                              [(data[:, 1] == t).astype(float) for t in range(2, 7)])
    fitted = dummies @ np.linalg.lstsq(dummies, data[:, 2], rcond=None)[0]
    r = data[:, 2] - fitted
    w = r[treated] / r[treated].sum()
    ye = data[data[:, 0] == 0, 3]
    yl = data[data[:, 0] == 1, 3]
    dd_a = (ye[1:3].mean() - ye[0]) - (yl[1:3].mean() - yl[0])
    dd_b = (yl[3:].mean() - yl[1:3].mean()) - (ye[3:].mean() - ye[1:3].mean())
    w_a = (twfe(data) - dd_b) / (dd_a - dd_b)   # solves w*dd_a + (1-w)*dd_b = TWFE
    const = build([20.0, 24.0], [2, 4], 0.0)
    const[:, 3] = const[:, 3] - 3.0 * const[:, 2]
    return {
        "True average effect on treated cells (bps):": data[treated, 4].mean(),
        "Residual treatment, early cohort, quarter 2:": r[1],
        "Sum of squared residual treatment:": (r ** 2).sum(),
        "TWFE estimate (bps):": twfe(data),
        "Weight, early cohort, quarters 2-3:": w[0],
        "Weight, early cohort, quarters 4-6:": w[2],
        "Weight, late cohort, quarters 4-6:": w[-1],
        "Weighted sum of cell effects (bps):": float(w @ data[treated, 4]),
        "2x2 early vs not-yet-treated late (bps):": dd_a,
        "2x2 late vs already-treated early (bps):": dd_b,
        "Weight on early vs not-yet-treated:": w_a,
        "ATT(2,2) vs not-yet-treated (bps):": (ye[1] - ye[0]) - (yl[1] - yl[0]),
        "ATT(2,3) vs not-yet-treated (bps):": (ye[2] - ye[0]) - (yl[2] - yl[0]),
        "TWFE with a constant effect of -3 bps (bps):": twfe(const),
        "TWFE with a never-treated stock added (bps):": twfe(build([20.0, 24.0], [2, 4], -2.0, extra_never=22.0)),
    }


def _independent_38_4():
    import itertools

    import numpy as np

    units = np.array([[24.2, 24.4, 24.7, 24.7, 21.8, 21.8],
                      [20, 21, 22, 21, 22, 23],
                      [30, 29, 28, 29, 28, 27],
                      [25, 27, 26, 28, 27, 26],
                      [40, 41, 43, 42, 44, 45]], dtype=float)
    grid = np.array([w for w in itertools.product(range(11), repeat=4) if sum(w) == 10]) / 10.0
    # itertools.product orders the grid exactly as the worksheet's nested loops do.

    def fit(target, donor_rows):
        synth = grid @ donor_rows                     # every grid point at once
        pre_mspe = ((target[:4] - synth[:, :4]) ** 2).mean(axis=1)
        best = int(np.argmin(pre_mspe))               # first minimum, as in the worksheet
        gaps = target - synth[best]
        post_mspe = (gaps[4:] ** 2).mean()
        return grid[best], pre_mspe[best], post_mspe, post_mspe / pre_mspe[best], gaps

    w, pre, post, ratio, gaps = fit(units[0], units[1:])
    placebo = [fit(units[j], np.delete(units, j, axis=0)) for j in range(1, 5)]
    ratios = [p[3] for p in placebo]
    rank = 1 + sum(r >= ratio for r in ratios)
    no_effect = units.copy()
    no_effect[0, 4:] += 3.0
    without = []
    for j in range(1, 5):
        w_j = placebo[j - 1][0]
        gaps_wo = units[j] - w_j @ np.delete(no_effect, j, axis=0)
        without.append((gaps_wo[4:] ** 2).mean() / placebo[j - 1][1])
    contaminated = units.copy()
    contaminated[1, 4:] -= 3.0
    wc, _, _, _, gc = fit(contaminated[0], contaminated[1:])
    return {
        "Grid size:": len(grid),
        "Treated weight on D1:": w[0],
        "Treated weight on D3:": w[2],
        "Treated pre-period MSPE:": pre,
        "Treated gap, quarter 5 (bps):": gaps[4],
        "Treated post-period MSPE:": post,
        "Treated post/pre ratio:": ratio,
        "Placebo D1 pre-period MSPE:": placebo[0][1],
        "Placebo D1 ratio:": ratios[0],
        "Placebo D2 ratio:": ratios[1],
        "Placebo D3 ratio:": ratios[2],
        "Placebo D4 pre-period MSPE:": placebo[3][1],
        "Placebo D4 ratio:": ratios[3],
        "Rank of the treated ratio:": rank,
        "Placebo p-value:": rank / 5,
        "Gap with a contaminated donor, quarter 5 (bps):": gc[4],
        "Gap with a contaminated donor, quarter 6 (bps):": gc[5],
        "Placebo D1 ratio without the treated effect:": without[0],
        "Placebo D2 ratio without the treated effect:": without[1],
        "Placebo D3 ratio without the treated effect:": without[2],
    }


def _independent_38_5():
    import numpy as np
    from scipy import stats

    x = np.arange(-10, 10).astype(float)
    noise = np.array([.3, -.2, .1, -.3, .2, -.1, .2, -.2, .1, 0, -.1, .2, -.3, .1, .2, -.2, .1, -.1, .3, -.2])
    m = 20 + 0.4 * x + 0.03 * x ** 2 - 3 * (x >= 0)
    y = m + noise

    def side_fit(xs, ys, degree):
        coef = np.polynomial.polynomial.polyfit(xs, ys, degree)
        X = np.vander(xs, degree + 1, increasing=True)
        w = np.linalg.solve(X.T @ X, X.T)[0]          # row of the hat matrix for the value at zero
        return coef[0], (w ** 2).sum(), w

    def rd(yy, h, degree=1):
        r = (x >= 0) & (x < h)
        l = (x < 0) & (x >= -h)
        cr, vr, _ = side_fit(x[r], yy[r], degree)
        cl, vl, wl = side_fit(x[l], yy[l], degree)
        return cr - cl, cr, cl, vr + vl, wl

    out = {}
    est3, cr3, cl3, _, _ = rd(y, 3)
    out["Right intercept, h = 3 (bps):"] = cr3
    out["Left value at zero, h = 3 (bps):"] = cl3
    for h in (3, 5, 10):
        est, _, _, var, _ = rd(y, h)
        out[f"Local linear estimate, h = {h} (bps):"] = est
        out[f"Noiseless local linear estimate, h = {h} (bps):"] = rd(m, h)[0]
        out[f"Variance multiplier, h = {h}:"] = var
    q_est, _, _, q_var, q_wl = rd(y, 10, degree=4)
    out["Naive difference of means (bps):"] = y[x >= 0].mean() - y[x < 0].mean()
    out["Noise standard deviation (bps):"] = noise.std()
    out["Quartic estimate (bps):"] = q_est
    out["Noiseless quartic estimate (bps):"] = rd(m, 10, degree=4)[0]
    out["Variance multiplier, quartic:"] = q_var
    out["Implied SE, quartic (bps):"] = noise.std() * np.sqrt(q_var)
    out["Quartic weight on score -1:"] = q_wl[-1]
    out["Quartic weight on score -3:"] = q_wl[-3]
    se_q = noise.std() * np.sqrt(q_var)
    se_l = noise.std() * np.sqrt(rd(y, 5)[3])
    bias_l = rd(m, 5)[0] + 3.0
    out["Bias of the local fit, h = 5 (bps):"] = bias_l
    out["Chance of an error above 1 bp, quartic:"] = 2 * stats.norm.sf(1 / se_q)
    out["Chance of an error above 1 bp, local fit h = 5:"] = stats.norm.sf((1 - bias_l) / se_l) + stats.norm.cdf((-1 - bias_l) / se_l)
    z = (44 - 31) / np.sqrt(62 / 4)
    out["Bunching z-statistic:"] = z
    out["Bunching one-sided p-value:"] = stats.norm.sf(z)
    out["Log ratio of adjacent bin counts:"] = np.log(44 / 18)
    return out


def _independent_38_6():
    import numpy as np
    from scipy import stats

    n, sigma, mean_ar = 25, 1.0, 0.60
    out = {}
    se0 = sigma / np.sqrt(n)
    t0 = mean_ar / se0
    out["Naive standard error (percent):"] = se0
    out["Naive t-statistic:"] = t0
    out["Naive two-sided p-value:"] = 2 * stats.norm.sf(t0)
    for rho in (0.05, 0.2):
        cov = sigma ** 2 * (rho * np.ones((n, n)) + (1 - rho) * np.eye(n))   # equicorrelated covariance
        w = np.full(n, 1 / n)
        se = float(np.sqrt(w @ cov @ w))
        out[f"Adjusted standard error, rho = {rho} (percent):"] = se
        out[f"Adjusted t, rho = {rho}:"] = mean_ar / se
        out[f"Adjusted two-sided p, rho = {rho}:"] = 2 * stats.norm.sf(mean_ar / se)
        # The event-day cross-section estimates the standard error as sigma*sqrt(1 - rho)/sqrt(n);
        # rescaling the reported t of 3.0 to the true standard error gives the adjusted statistic.
        se_cs = sigma * np.sqrt(1 - rho) / np.sqrt(n)
        out[f"Kolari-Pynnonen t, rho = {rho}:"] = t0 * se_cs / se
    out["Critical correlation for 1.96:"] = ((t0 / stats.norm.ppf(0.975)) ** 2 - 1) / (n - 1)
    from scipy.optimize import brentq
    c24 = stats.t.ppf(0.975, n - 1)
    out["Critical correlation, cross-sectional test at t(24):"] = brentq(
        lambda r: t0 * np.sqrt((1 - r) / (1 + (n - 1) * r)) - c24, 0.0, 0.5)
    stock = np.array([0.30, -0.20, 0.25, -0.10])
    bench = np.full(4, 0.03)
    out["CAR (percent):"] = 100 * (stock - bench).sum()
    out["BHAR (percent):"] = 100 * (np.prod(1 + stock) - np.prod(1 + bench))
    bhars = np.array([-0.40, -0.30, -0.20, -0.10, 1.50])
    out["Mean three-year BHAR (percent):"] = 100 * bhars.mean()
    out["Median three-year BHAR (percent):"] = 100 * np.median(bhars)
    out["Benchmark error compounded over 36 months (percent):"] = 100 * (1.005 ** 36 - 1)
    return out


def _independent_38_7():
    import numpy as np

    xb = np.repeat(np.arange(4), 6)
    d = np.array([0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1, 0, 0, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1], dtype=float)
    e = np.array([.1, -.2, .2, -.1, 0, .1, -.1, .2, 0, -.2, .1, 0, .2, -.1, .1, -.2, 0, .1, 0, .1, -.1, .2, -.2, 0])
    tau = np.where(xb >= 2, -4.0, -1.0)
    y = 10 + np.array([0, 2, 7, 15])[xb] + tau * d + e
    fold = np.arange(24) % 2

    def nuisance(v, cross):
        out = np.empty(24)
        for i in range(24):
            same_bin = xb == xb[i]
            use = same_bin & (fold != fold[i]) if cross else same_bin
            out[i] = v[use].mean()
        return out

    m_hat, l_hat = nuisance(d, True), nuisance(y, True)
    v, yt = d - m_hat, y - l_hat
    est = lambda mask: (v[mask] * yt[mask]).sum() / (v[mask] ** 2).sum()
    allm = np.ones(24, dtype=bool)
    p = np.array([d[xb == b].mean() for b in range(4)])
    w = p * (1 - p) / (p * (1 - p)).sum()
    mi, li = nuisance(d, False), nuisance(y, False)
    return {
        "ATE (bps):": tau.mean(),
        "ATT (bps):": tau[d == 1].mean(),
        "Naive difference (bps):": y[d == 1].mean() - y[d == 0].mean(),
        "Variance weight, bins 0 and 3:": w[0],
        "Variance weight, bins 1 and 2:": w[1],
        "Variance-weighted target (bps):": float(w @ np.array([-1, -1, -4, -4])),
        "Cross-fitted estimate (bps):": est(allm),
        "Even-fold estimate (bps):": est(fold == 0),
        "Odd-fold estimate (bps):": est(fold == 1),
        "Even-fold residual sum of squares:": (v[fold == 0] ** 2).sum(),
        "Estimate, bins 0-1 (bps):": est(xb < 2),
        "Estimate, bins 2-3 (bps):": est(xb >= 2),
        "Full-sample nuisance estimate (bps):": ((d - mi) * (y - li)).sum() / ((d - mi) ** 2).sum(),
        "Stocks with fold propensity 0 or 1:": int(np.isin(m_hat, [0.0, 1.0]).sum()),
        "Treatment residual of stock 18:": v[18],
        "Treatment residual of stock 5:": v[5],
    }


def _independent_38_8():
    import numpy as np
    from scipy import stats

    est, se, dof = -2.0, 2.0 / 3.0, 200
    t = est / se
    f = abs(t) / np.sqrt(dof)

    # Robustness value: the equal partial R2 at which the bias formula equals |estimate|.
    def bias(r2y, r2d):
        return se * np.sqrt(dof) * np.sqrt(r2y * r2d / (1 - r2d))

    from scipy.optimize import brentq
    rv = brentq(lambda r: bias(r, r) - abs(est), 1e-9, 0.999)
    t_crit = stats.t.ppf(0.975, dof - 1)
    # For significance: the equal partial R2 at which |estimate| - bias equals t_crit times the
    # confounder-adjusted standard error, se * sqrt((1 - r2y)/(1 - r2d)) * sqrt(dof/(dof - 1)).
    rv_a = brentq(lambda r: abs(est) - bias(r, r) - t_crit * se * np.sqrt(dof / (dof - 1)), 1e-9, 0.9)
    tr = np.array([-8, -6, -5, -4, -3, -2, -1, 0, 2.0])
    co = np.array([-4, -3, -2, -2, -1, 0, 1, 3.0])
    p = (0.9 - 0.8) / 0.9
    k = int(round(p * len(tr)))
    srt = np.sort(tr)
    power = stats.norm.cdf(-stats.norm.ppf(0.975) + 1.25) + stats.norm.cdf(-stats.norm.ppf(0.975) - 1.25)
    return {
        "t-statistic:": t,
        "Partial R2 of the treatment:": t ** 2 / (t ** 2 + dof),
        "Robustness value:": rv,
        "Robustness value for significance:": rv_a,
        "Bias from a confounder with partial R2 of 0.10 (bps):": bias(0.10, 0.10),
        "Estimate after that bias (bps):": est + bias(0.10, 0.10),
        "Oster bias-adjusted coefficient (bps):": -2.0 - (-3.0 + 2.0) * (0.39 - 0.30) / (0.30 - 0.10),
        "Oster delta that brings the coefficient to zero:": -2.0 * 0.20 / (-1.0 * 0.09),
        "Survivor comparison (bps):": tr.mean() - co.mean(),
        "Trimming share:": p,
        "Lee lower bound (bps):": srt[: len(tr) - k].mean() - co.mean(),
        "Lee upper bound (bps):": srt[k:].mean() - co.mean(),
        "Pre-trend p-value:": 2 * stats.norm.sf(1.25),
        "Power against the slope that explains the full effect:": power,
        "Slope detectable with 80% power (bps per quarter):": (stats.norm.ppf(0.975) + stats.norm.ppf(0.8)) * 0.4,
    }


def _independent_38_9():
    import itertools

    import numpy as np
    from scipy import stats
    from scipy.optimize import brentq

    P = np.array([[10.2, 10.4, 11.0, 11.6, 9.6, 8.3],
                  [11.8, 12.6, 13.2, 13.4, 10.6, 10.8],
                  [20.1, 20.5, 20.8, 21.7, 22.3, 22.0],
                  [21.9, 22.7, 22.9, 23.5, 23.7, 24.9]])
    treated = np.array([True, True, False, False])
    ch = P[:, 4:].mean(axis=1) - P[:, :4].mean(axis=1)
    did = ch[treated].mean() - ch[~treated].mean()
    gap = P[treated].mean(axis=0) - P[~treated].mean(axis=0)
    pl = P[:, 2:4].mean(axis=1) - P[:, :2].mean(axis=1)
    res = stats.ttest_ind(ch[treated], ch[~treated], equal_var=False)
    se = did / res.statistic
    dof = 2
    t = did / se
    # Robustness value: the equal partial R2 at which the omitted-variable bias equals |DiD|.
    rv = brentq(lambda r: se * np.sqrt(dof) * r / np.sqrt(1 - r) - abs(did), 1e-9, 1 - 1e-12)
    null = []
    for idx in itertools.combinations(range(4), 2):
        m = np.zeros(4, dtype=bool)
        m[list(idx)] = True
        null.append(ch[m].mean() - ch[~m].mean())
    null = np.array(null)
    pch = P[:, 2:4].mean(axis=1) - P[:, :2].mean(axis=1)
    pl_res = stats.ttest_ind(pch[treated], pch[~treated])          # pooled variance, 2 df
    pl_did = pch[treated].mean() - pch[~treated].mean()
    pl_se = pl_did / pl_res.statistic
    pl_null = []
    for idx in itertools.combinations(range(4), 2):
        m = np.zeros(4, dtype=bool)
        m[list(idx)] = True
        pl_null.append(pch[m].mean() - pch[~m].mean())
    return {
        "Placebo standard error (bps):": pl_se,
        "Placebo t-statistic:": pl_res.statistic,
        "Placebo two-sided p-value, t with 2 df:": pl_res.pvalue,
        "Smallest placebo effect detectable at 5%, t with 2 df (bps):": stats.t.ppf(0.975, 2) * pl_se,
        "Placebo one-sided randomization p-value:": (np.array(pl_null) >= pl_did - 1e-9).mean(),
        "Pre-period level gap, control minus treated (bps):": P[~treated, :4].mean() - P[treated, :4].mean(),
        "Change, stock A (bps):": ch[0],
        "Change, stock C (bps):": ch[2],
        "Difference in differences (bps):": did,
        "Event path, month 3 (bps):": gap[2] - gap[3],
        "Event path, month 6 (bps):": gap[5] - gap[3],
        "Placebo DiD at month 3 (bps):": pl[treated].mean() - pl[~treated].mean(),
        "Standard error (bps):": se,
        "t-statistic:": t,
        "Two-sided p-value, t with 2 df:": 2 * stats.t.sf(abs(t), dof),
        "Robustness value:": rv,
        "One-sided randomization p-value:": (null <= did + 1e-9).mean(),
        "Two-sided randomization p-value:": (np.abs(null) >= abs(did) - 1e-9).mean(),
        "Month-4 baseline estimate (bps):": (gap[4] + gap[5]) / 2 - gap[3],
        "Highest treated-average pre-period spread (bps):": P[treated, :4].mean(axis=0).max(),
        "Lowest donor pre-period spread (bps):": P[~treated, :4].min(),
    }


EXPECTED = {
    "38.1": _independent_38_1,
    "38.2": _independent_38_2,
    "38.3": _independent_38_3,
    "38.4": _independent_38_4,
    "38.5": _independent_38_5,
    "38.6": _independent_38_6,
    "38.7": _independent_38_7,
    "38.8": _independent_38_8,
    "38.9": _independent_38_9,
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
    course = next(c for c in CATALOG if c["id"] == "causal-inference-finance")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"38.{i}" for i in range(1, 10)]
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
