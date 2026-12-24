# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the advanced-time-series lessons (37.1-37.9).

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


def _independent_37_1():
    import numpy as np
    from scipy.stats import multivariate_normal, norm

    y = np.array([10.0, 10.6, np.nan, 12.1, 11.8])

    def joint(series, q, r, p0=4.0, upto=None):
        # Joint Gaussian conditioning: Cov(level_i, level_j) = p0 + q * (min(i, j) - 1).
        n = len(series)
        cov = np.array([[p0 + q * min(i, j) for j in range(n)] for i in range(n)])
        seen = [t for t in range(n) if not np.isnan(series[t]) and (upto is None or t <= upto)]
        syy = cov[np.ix_(seen, seen)] + r * np.eye(len(seen))
        say = cov[:, seen]
        mean = 10.0 + say @ np.linalg.solve(syy, series[seen] - 10.0)
        post = cov - say @ np.linalg.solve(syy, say.T)
        ll = multivariate_normal.logpdf(series[seen], 10.0 * np.ones(len(seen)), syy)
        return mean, post, ll

    out = {}
    for t in range(5):
        mean, post, _ = joint(y, 0.5, 1.0, upto=t)
        out[f"Month {t + 1} filtered level:"] = mean[t]
        out[f"Month {t + 1} filtered variance:"] = post[t, t]
    lls = [joint(y, 0.5, 1.0, upto=t)[2] for t in range(5)]
    out["Month 1 log-likelihood term:"] = lls[0]
    out["Month 4 log-likelihood term:"] = lls[3] - lls[2]
    mean, post, ll = joint(y, 0.5, 1.0)
    out["Log-likelihood:"] = ll
    for t in range(5):
        out[f"Month {t + 1} smoothed level:"] = mean[t]
        out[f"Month {t + 1} smoothed variance:"] = post[t, t]
    out["Month 1 smoothed minus filtered:"] = mean[0] - 10.0
    for t in range(1, 5):
        out[f"Lag-one smoothed covariance, month {t + 1}:"] = post[t, t - 1]

    def em(q, r):
        m, s, _ = joint(y, q, r)
        seen = ~np.isnan(y)
        r_new = np.mean((y[seen] - m[seen]) ** 2 + np.diag(s)[seen])
        q_new = np.mean([(m[t] - m[t - 1]) ** 2 + s[t, t] + s[t - 1, t - 1] - 2 * s[t, t - 1] for t in range(1, 5)])
        return q_new, r_new

    q1, r1 = em(0.5, 1.0)
    out["EM step, level variance q:"] = q1
    out["EM step, noise variance r:"] = r1
    out["Log-likelihood after one EM step:"] = joint(y, q1, r1)[2]
    first = norm.logpdf(10.0, 10.0, np.sqrt(1e6 + 1.0))
    out["Diffuse start, first term:"] = first
    out["Diffuse start, other terms:"] = joint(y, 0.5, 1.0, p0=1e6)[2] - first
    for g in [0.0, 0.25, 0.5, 1.0]:
        out[f"Log-likelihood at q = {g}, r = 1:"] = joint(y, g, 1.0)[2]
    from scipy.optimize import minimize_scalar
    best = minimize_scalar(lambda g: -joint(y, g, 1.0)[2], bounds=(0.0, 1.0), method="bounded", options={"xatol": 1e-10})
    out["Best q with r = 1:"] = best.x
    out["Log-likelihood at the best q:"] = -best.fun
    out["LR statistic against a constant level:"] = 2 * (-best.fun - joint(y, 0.0, 1.0)[2])
    q, r = 0.5, 1.0
    for _ in range(20):
        q, r = em(q, r)
    out["EM after 20 steps, q:"] = q
    out["EM after 20 steps, r:"] = r
    out["EM after 20 steps, log-likelihood:"] = joint(y, q, r)[2]
    # Boundary r = 0: the released months are exact; increments 0.6 (1 month), 1.5 (2 months), -0.3 (1 month).
    qb = (0.6 ** 2 + 1.5 ** 2 / 2 + 0.3 ** 2) / 3
    out["Boundary estimate of q (r = 0):"] = qb
    out["Log-likelihood at the boundary:"] = joint(y, qb, 0.0)[2]
    return out


def _independent_37_2():
    import numpy as np

    A = np.array([[0.5, 0.1], [0.2, 0.4]])
    S = np.array([[1.0, 0.3], [0.3, 0.5]])
    P = np.linalg.cholesky(S)
    eig = np.sort(np.linalg.eigvals(A).real)[::-1]
    rate_first = [np.linalg.matrix_power(A, h) @ P[:, 0] for h in range(3)]
    R = np.linalg.cholesky(S[::-1, ::-1])[::-1, ::-1]     # inflation ordered first
    inf_first = [np.linalg.matrix_power(A, h) @ R[:, 0] for h in range(3)]
    th = (np.arange(720) + 0.5) * 2 * np.pi / 720
    b = P @ np.vstack([np.cos(th), np.sin(th)])
    keep = (b[0] > 0) & (b[1] < 0)
    one = (A @ b)[1][keep]
    boundary = np.arctan2(-P[1, 0], P[1, 1])                 # inflation impact = 0
    upper = P @ np.array([np.cos(boundary), np.sin(boundary)])
    return {
        "Eigenvalue 1 of A:": eig[0],
        "Eigenvalue 2 of A:": eig[1],
        "Cholesky p22 (rate first):": P[1, 1],
        "Rate first, inflation impact:": rate_first[0][1],
        "Rate first, rate after 1 month:": rate_first[1][0],
        "Rate first, inflation after 1 month:": rate_first[1][1],
        "Rate first, rate after 2 months:": rate_first[2][0],
        "Rate first, inflation after 2 months:": rate_first[2][1],
        "Inflation first, c22:": R[1, 1],
        "Inflation first, c12:": R[0, 1],
        "Determinant of A:": np.linalg.det(A),
        "Inflation first, rate impact:": inf_first[0][0],
        "Inflation first, rate after 1 month:": inf_first[1][0],
        "Inflation first, inflation after 1 month:": inf_first[1][1],
        "Inflation first, rate after 2 months:": inf_first[2][0],
        "Inflation first, inflation after 2 months:": inf_first[2][1],
        "Accepted rotations of 720:": int(keep.sum()),
        "Accepted share:": keep.mean(),
        "Grid inflation impact, lowest:": b[1][keep].min(),
        "Grid inflation impact, highest:": b[1][keep].max(),
        "Grid inflation after 1 month, lowest:": one.min(),
        "Grid inflation after 1 month, highest:": one.max(),
        "Exact accepted share of the circle:": (boundary + np.pi / 2) / (2 * np.pi),
        "Exact inflation impact, lower end:": -P[1, 1],
        "Exact inflation after 1 month, lower end:": (A @ np.array([0.0, -P[1, 1]]))[1],
        "Exact inflation after 1 month, upper end:": (A @ upper)[1],
        "c = 0.0, Psi1 upper-right entry:": 0.8,
        "c = 0.5, Psi2 sum of absolute entries:": np.abs(np.array([[0, 0.4], [0, 0]]) @ np.array([[0, 0.8], [0, 0]])).sum(),
    }


def _independent_37_3():
    import numpy as np

    lam = np.array([1.0, 0.8, 0.6])
    s2 = np.array([0.5, 0.6, 0.8])
    x = np.array([-1.2, -0.9, 0.1])
    f0, p0 = 0.7 * 0.5, 0.49 * 0.4 + 0.51

    def posterior(sel, loads=lam, data=x):
        # Precision form: posterior mean and variance after the releases in sel.
        prec = 1 / p0 + sum(loads[i] ** 2 / s2[i] for i in sel)
        num = f0 / p0 + sum(loads[i] * data[i] / s2[i] for i in sel)
        return num / prec, 1 / prec

    post = [posterior(list(range(j))) for j in range(4)]       # after 0, 1, 2, 3 releases
    out = {"Unconditional factor variance:": 0.51 / (1 - 0.49), "Prior nowcast:": f0, "Prior variance:": p0}
    names = ["Activity index", "Cement sales", "Motorbike sales"]
    for i in range(3):
        m_prev, v_prev = post[i]
        out[f"Arrival order, {names[i]} surprise:"] = x[i] - lam[i] * m_prev
        out[f"Arrival order, {names[i]} gain:"] = lam[i] * v_prev / (lam[i] ** 2 * v_prev + s2[i])
        out[f"Arrival order, {names[i]} impact:"] = post[i + 1][0] - m_prev
        out[f"Arrival order, nowcast after {names[i]}:"] = post[i + 1][0]
        out[f"Arrival order, variance after {names[i]}:"] = post[i + 1][1]
    out["Total revision from the prior:"] = post[3][0] - f0
    out["Batch nowcast:"] = post[3][0]
    out["Batch variance:"] = post[3][1]
    rev_sets = [[2], [2, 1], [2, 1, 0]]
    prev = f0
    for sel in rev_sets:
        m = posterior(sel)[0]
        out[f"Reverse order, {names[sel[-1]]} impact:"] = m - prev
        prev = m
    flip = np.array([1.0, -0.8, 0.6])
    out["Nowcast after cement, model loading:"] = posterior([0, 1])[0]
    out["Nowcast after cement, true loading:"] = posterior([0, 1], loads=flip)[0]
    out["Gap between the two nowcasts:"] = posterior([0, 1], loads=flip)[0] - posterior([0, 1])[0]
    out["Posterior standard deviation after cement:"] = np.sqrt(posterior([0, 1])[1])
    out["Revised-vintage nowcast:"] = posterior([0, 1, 2], data=np.array([-1.2, -0.4, 0.1]))[0]
    return out


def _independent_37_4():
    import numpy as np
    from scipy.special import digamma
    from scipy.stats import norm

    phi, sig = 0.95, 0.3
    y = np.array([0.4, -0.9, 1.1, -6.0, 2.0])
    v0 = sig ** 2 / (1 - phi ** 2)
    mean_log_chi2 = digamma(0.5) + np.log(2.0)      # -1.2704
    rq = np.pi ** 2 / 2
    out = {"Stationary variance of h:": v0, "Kurtosis of returns implied by SV:": 3 * np.exp(v0)}
    k1 = v0 / (v0 + rq)
    assert abs(mean_log_chi2 + 1.2704) < 1e-4      # the lesson's rounded constant
    z4 = np.log(36.0) + 1.2704
    out["QML single step at the crash, z:"] = z4
    out["QML single step gain:"] = k1
    out["QML single step filtered h:"] = k1 * z4
    out["QML single step filtered variance:"] = v0 * rq / (v0 + rq)
    a, p = 0.0, v0
    for t, yt in enumerate(y, 1):
        k = p / (p + rq)
        af = a + k * (np.log(yt ** 2) + 1.2704 - a)
        out[f"QML date {t} filtered h:"] = af
        a, p = phi * af, phi ** 2 * p * (1 - k) + sig ** 2
    # Particle filter, vectorized, with the same literal quantile list and systematic resampling.
    zq = np.array([-2.0537, -1.5548, -1.2816, -1.0803, -0.9154, -0.7722, -0.6433, -0.5244, -0.4125,
                   -0.3055, -0.2019, -0.1004, 0.0, 0.1004, 0.2019, 0.3055, 0.4125, 0.5244, 0.6433,
                   0.7722, 0.9154, 1.0803, 1.2816, 1.5548, 2.0537])
    n = 50
    j = np.arange(n)
    h = np.sqrt(v0) * zq[j % 25]
    ll = 0.0
    for t in range(1, 6):
        h = phi * h + sig * zq[(7 * j + 11 * t) % 25]
        w = norm.pdf(y[t - 1], 0.0, np.exp(h / 2))
        ll += np.log(w.mean())
        wn = w / w.sum()
        out[f"Particle date {t} filtered h:"] = wn @ h
        out[f"Particle date {t} ESS:"] = 1 / (wn @ wn)
        if t == 4:
            out["Particle crash-date largest weight:"] = wn.max()
            out["Particle crash-date log-likelihood increment:"] = np.log(w.mean())
        counts = np.diff(np.concatenate([[0], np.floor(n * np.cumsum(wn) + 0.5).astype(int)]))
        h = np.repeat(h, counts)
    out["Particle log-likelihood:"] = ll
    out["Particle crash-date volatility multiple:"] = np.exp(out["Particle date 4 filtered h:"] / 2)
    # Grid benchmark by matrix algebra.
    g = np.linspace(-4.0, 5.0, 31)
    trans = norm.pdf(g[:, None], phi * g[None, :], sig)
    trans /= trans.sum(axis=0, keepdims=True)
    post = norm.pdf(g, 0.0, np.sqrt(v0))
    post /= post.sum()
    gll = 0.0
    for t, yt in enumerate(y, 1):
        pred = trans @ post
        joint = pred * norm.pdf(yt, 0.0, np.exp(g / 2))
        gll += np.log(joint.sum())
        if t == 4:
            out["Grid crash-date log-likelihood increment:"] = np.log(joint.sum())
        post = joint / joint.sum()
        out[f"Grid date {t} filtered h:"] = post @ g
    out["Grid log-likelihood:"] = gll
    out["Grid crash-date volatility multiple:"] = np.exp(out["Grid date 4 filtered h:"] / 2)
    out["QML single-step volatility multiple:"] = np.exp(k1 * z4 / 2)
    out["Particle miss against the grid on the crash date:"] = out["Grid date 4 filtered h:"] - out["Particle date 4 filtered h:"]
    out["Largest particle-grid gap, days 1 to 3:"] = max(abs(out[f"Particle date {t} filtered h:"] - out[f"Grid date {t} filtered h:"]) for t in (1, 2, 3))
    gaps = [out[f"QML date {t} filtered h:"] - out[f"Grid date {t} filtered h:"] for t in (1, 2, 3)]
    out["QML minus grid, smallest on days 1 to 3:"] = min(gaps)
    out["QML minus grid, largest on days 1 to 3:"] = max(gaps)
    out["Particle miss against the grid on day 5:"] = out["Grid date 5 filtered h:"] - out["Particle date 5 filtered h:"]
    zt = np.log(1e-6) + 1.2704
    out["Log of the squared tiny return:"] = np.log(1e-6)
    out["QML z for the tiny return:"] = zt
    out["QML filtered h after the tiny return:"] = k1 * zt
    out["Implied volatility multiple:"] = np.exp(k1 * zt / 2)
    return out


def _independent_37_5():
    import numpy as np

    r = np.array([0.3, -0.2, 0.4, 0.1, -0.5, 0.2, 0.6, -0.1, -0.3, 0.2, 0.1, -0.4])
    n = r.size
    price = np.concatenate([[0.0], np.cumsum(r)])
    rv = float(r @ r)
    rq = n / 3 * float(np.sum(r ** 4))
    sub = [float(np.sum(np.diff(price[k::2]) ** 2)) for k in range(2)]
    nbar = (n - 2 + 1) / 2
    tsrv = np.mean(sub) - nbar / n * rv
    beta = np.array([0.40, 0.35, 0.20])
    weights = np.concatenate([[beta[0]], np.zeros(21)]) + beta[1] / 5 * (np.arange(22) < 5) + beta[2] / 22
    from scipy.optimize import minimize_scalar
    mse = lambda m: (2 * m * 0.0025) ** 2 + 2 * 1.0 / m      # bias squared plus sampling variance
    nstar = minimize_scalar(mse, bounds=(1, 1000), method="bounded", options={"xatol": 1e-10}).x
    return {
        "Realized variance:": rv,
        "Realized quarticity:": rq,
        "Standard error of RV:": np.sqrt(2 * rq / n),
        "Sum of adjacent products:": float(r[1:] @ r[:-1]),
        "Subgrid RV from the first price:": sub[0],
        "Subgrid RV from the second price:": sub[1],
        "Average subgrid RV:": np.mean(sub),
        "Implied noise variance:": rv / (2 * n),
        "Two-scale RV:": tsrv,
        "Two-scale RV, small-sample adjusted:": tsrv / (1 - nbar / n),
        "HAR forecast:": 0.05 + beta @ np.array([2.5, 1.6, 1.1]),
        "Unconditional mean RV:": 0.05 / (1 - beta.sum()),
        "AR(22) weight on lag 1:": weights[0],
        "AR(22) weight on lags 2 to 5:": weights[1],
        "AR(22) weight on lags 6 to 22:": weights[21],
        "Sum of AR(22) weights:": weights.sum(),
        "Expected RV with 390 returns:": 1 + 2 * 390 * 0.0025,
        "Expected RV with 23400 returns:": 1 + 2 * 23400 * 0.0025,
        "Optimal sparse count:": nstar,
        "Minutes between returns at the optimum:": 390 / nstar,
    }


def _independent_37_6():
    import numpy as np
    from scipy.stats import beta as beta_dist

    def weights(t1, t2, k=6):
        grid = np.arange(1, k + 1) / (k + 1)
        dens = beta_dist.pdf(grid, t1, t2)
        return dens / dens.sum()

    x = np.array([-0.8, -1.0, -0.6, 0.1, 0.6, 1.3, 0.7, -0.7, -1.1, 0.1, 0.5, -0.8, 0.3, 0.1, -0.4, 0.2, 0.6, 0.9])
    windows = np.array([x[e - 6:e][::-1] for e in [6, 9, 12, 15, 18]])
    g = np.array([2.1, 0.1, 0.5, 0.7, 2.0])
    latest = np.array([0.9, 0.6, 0.2, -0.4, 0.1, 0.3])
    out = {}
    w3 = weights(1, 3)
    for k in range(6):
        out[f"Weight on month {k + 1}, theta2 = 3:"] = w3[k]
    out["Weighted indicator:"] = latest @ w3
    out["Nowcast with beta weights:"] = 1.0 + 1.5 * (latest @ w3)
    out["Nowcast with flat weights:"] = 1.0 + 1.5 * latest.mean()
    out["Effect of timing on the nowcast:"] = 1.5 * (latest @ w3 - latest.mean())
    fits = {}
    for t2 in [1, 2, 3, 4, 6, 8]:
        design = np.column_stack([np.ones(5), windows @ weights(1, t2)])
        coef, *_ = np.linalg.lstsq(design, g, rcond=None)
        fits[t2] = (coef, float(np.sum((g - design @ coef) ** 2)))
        out[f"SSR at theta2 = {t2}:"] = fits[t2][1]
    best = min(fits, key=lambda t: fits[t][1])
    (a, b), ssr = fits[best]
    out["Best theta2 on the grid:"] = best
    out["Intercept a:"] = a
    out["Slope b:"] = b
    wb = weights(1, best)
    for k in range(6):
        out[f"Weight on month {k + 1}, best theta2:"] = wb[k]
    fitted = a + b * (windows[4] @ wb)
    out["Fitted value, last quarter:"] = fitted
    out["Flat-weight SSR relative to the best:"] = fits[1][1] / ssr
    from scipy.stats import f as f_dist
    for t2 in [1, 2, 3, 6, 8]:
        out[f"F statistic against the best, theta2 = {t2}:"] = (fits[t2][1] - ssr) / (ssr / 2)
    out["Critical value, F(1, 2) at 5%:"] = f_dist.ppf(0.95, 1, 2)
    leak = a + b * (np.array([-1.5, 0.9, 0.6, 0.2, -0.4, 0.1]) @ wb)
    out["Nowcast with the leaked month:"] = leak
    out["Change caused by the leak:"] = leak - fitted
    return out


def _independent_37_7():
    import numpy as np
    import statsmodels.api as sm
    from scipy import stats

    ea = np.array([0.5, -1.2, 0.8, 0.3, -0.6, 1.5, -0.9, 0.4, 1.1, -0.7, 0.2, -1.3])
    eb = np.array([0.9, -1.0, 1.4, 0.1, -1.1, 1.6, -1.5, 0.2, 1.3, -1.2, 0.6, -1.4])
    n = 12
    d = ea ** 2 - eb ** 2
    dm = sm.OLS(d, np.ones(n)).fit(cov_type="HAC", cov_kwds={"maxlags": 0}).tvalues[0]
    hln = dm * np.sqrt((n - 1) / n)
    m = np.array([[ea @ ea, ea @ eb], [ea @ eb, eb @ eb]]) / n
    # Minimize the combined MSE numerically as a different route to the weight.
    from scipy.optimize import minimize_scalar
    w = minimize_scalar(lambda v: np.mean((v * ea + (1 - v) * eb) ** 2), bounds=(-10, 10), method="bounded", options={"xatol": 1e-12}).x
    ha = np.array([1.4, -0.3, 0.9, -1.6, 0.5, 0.8])
    hb = np.array([0.6, -0.5, 0.4, -0.9, 0.9, 0.3])
    dc = d - d.mean()
    g0 = dc @ dc / n
    g1 = dc[1:] @ dc[:-1] / n
    loss = np.array([[0.25, 1.44, 0.64, 0.09, 0.36, 2.25, 0.81, 0.16],
                     [0.40, 1.00, 0.81, 0.04, 0.49, 1.96, 0.64, 0.25],
                     [0.90, 2.10, 1.60, 0.50, 0.20, 3.10, 1.50, 0.70]]).T
    rows = ["01234567", "23456701", "45450167", "12561256", "34703470",
            "56127034", "67672345", "01014523", "56565656", "34347070"]
    boot = np.array([[int(c) for c in r] for r in rows])

    def round_stats(models):
        lm = loss[:, models]
        dbar = lm.mean(0) - lm.mean()
        dstar = np.array([lm[b].mean(0) - lm[b].mean() for b in boot])
        se = np.sqrt(((dstar - dbar) ** 2).mean(0))
        t = dbar / se
        p = np.mean(((dstar - dbar) / se).max(1) >= t.max())
        return t, t.max(), p

    t1, tmax1, p1 = round_stats([0, 1, 2])
    t2, tmax2, p2 = round_stats([0, 1])
    return {
        "MSE of A:": m[0, 0],
        "MSE of B:": m[1, 1],
        "Mean loss differential:": d.mean(),
        "DM statistic, h = 1:": dm,
        "HLN-corrected statistic:": hln,
        "p-value from t with 11 df:": 2 * stats.t.sf(abs(hln), n - 1),
        "Error correlation:": m[0, 1] / np.sqrt(m[0, 0] * m[1, 1]),
        "Combination weight on A:": w,
        "Combination weight on B:": 1 - w,
        "Mean product of errors:": m[0, 1],
        "In-sample MSE, estimated weight:": np.mean((w * ea + (1 - w) * eb) ** 2),
        "In-sample MSE, equal weights:": np.mean((0.5 * ea + 0.5 * eb) ** 2),
        "Round 1, model 1 t statistic:": t1[0],
        "Round 1, model 3 t statistic:": t1[2],
        "Round 1, T max:": tmax1,
        "Round 1, p-value:": p1,
        "Round 2, model 1 t statistic:": t2[0],
        "Round 2, p-value:": p2,
        "Holdout MSE, estimated weight:": np.mean((w * ha + (1 - w) * hb) ** 2),
        "Holdout MSE, equal weights:": np.mean((0.5 * ha + 0.5 * hb) ** 2),
        "Holdout MSE, B alone:": np.mean(hb ** 2),
        "Lag-1 autocovariance of the differential:": g1,
        "Long-run variance, rectangular kernel:": g0 + 2 * g1,
        "Long-run variance, Bartlett kernel:": g0 + g1,
        "DM statistic, h = 2, Bartlett:": sm.OLS(d, np.ones(n)).fit(cov_type="HAC", cov_kwds={"maxlags": 1}).tvalues[0],
    }


def _independent_37_8():
    import numpy as np
    from scipy import integrate, stats

    y = np.array([0.3, -0.5, 0.8, -4.0, 0.1])

    def crps_integral(v, s):
        f = lambda x: (stats.norm.cdf(x, 0.0, s) - (x >= v)) ** 2
        return integrate.quad(f, -60, v, limit=200)[0] + integrate.quad(f, v, 60, limit=200)[0]

    out = {"CRPS, sd 1.0, outcome 0.3:": crps_integral(0.3, 1.0)}
    for s in [0.6, 1.0, 2.5]:
        c = np.array([crps_integral(v, s) for v in y])
        ls = -stats.norm.logpdf(y, 0.0, s)
        u = stats.norm.cdf(y, 0.0, s)
        keep = np.arange(5) != 3
        out[f"Mean CRPS, sd {s}:"] = c.mean()
        out[f"Mean log score, sd {s}:"] = ls.mean()
        out[f"CRPS on the tail day, sd {s}:"] = c[3]
        out[f"Log score on the tail day, sd {s}:"] = ls[3]
        out[f"80% interval width, sd {s}:"] = 2 * 1.2816 * s
        out[f"80% coverage, sd {s}:"] = int(np.sum(np.abs(y) <= stats.norm.ppf(0.9) * s))
        out[f"Mean CRPS without the tail day, sd {s}:"] = c[keep].mean()
        out[f"Mean log score without the tail day, sd {s}:"] = ls[keep].mean()
        for t in range(5):
            out[f"PIT, sd {s}, day {t + 1}:"] = u[t]
        out[f"KS distance, sd {s}:"] = stats.kstest(u, "uniform").statistic
    out["KS 5% critical value, five observations:"] = stats.kstwo.ppf(0.95, 5)
    gap = (stats.norm.logpdf(y, 0.0, 2.5) - stats.norm.logpdf(y, 0.0, 0.6)) / 5
    out["Log-score gap, sd 0.6 minus sd 2.5:"] = gap.sum()
    out["Tail day's part of the gap:"] = gap[3]
    out["Other days' part of the gap:"] = gap.sum() - gap[3]
    return out


def _independent_37_9():
    import numpy as np
    from scipy import stats

    y = np.array([0.5, 0.9, 0.7, 1.1, 1.4, 1.0, 0.8, 1.2, 1.5, 1.3, 0.9, 0.6, 0.8, 1.1])

    def ar_forecast(n_obs):
        design = np.column_stack([np.ones(n_obs - 1), y[: n_obs - 1]])
        coef, *_ = np.linalg.lstsq(design, y[1:n_obs], rcond=None)
        return coef, coef[0] + coef[1] * y[n_obs - 1]

    def ll_forecast(n_obs, ratio=0.5, kappa=1e7):
        # Gaussian conditioning with a near-diffuse prior: Cov(level_i, level_j) = kappa + q (min(i, j)).
        idx = np.arange(n_obs)
        cov = kappa + ratio * np.minimum.outer(idx, idx)
        syy = cov + np.eye(n_obs)
        return cov[-1] @ np.linalg.solve(syy, y[:n_obs])   # prior mean 0; kappa makes it irrelevant

    def errs(n_obs):
        return np.array([y[n_obs] - y[n_obs - 1], y[n_obs] - ar_forecast(n_obs)[1], y[n_obs] - ll_forecast(n_obs)])

    ev = np.array([errs(t) for t in range(4, 10)])
    eh = np.array([errs(t) for t in range(10, 14)])
    sd = np.sqrt((ev ** 2).mean(0))
    m = ev[:, 1:].T @ ev[:, 1:] / 6
    w = (m[1, 1] - m[0, 1]) / (m[0, 0] + m[1, 1] - 2 * m[0, 1])

    def crps(e, s):
        z = e / s
        return s * (z * (2 * stats.norm.cdf(z) - 1) + 2 * stats.norm.pdf(z) - 1 / np.sqrt(np.pi))

    def hln(e1, e2):
        d = e1 ** 2 - e2 ** 2
        n = d.size
        return d.mean() / np.sqrt(d.var() / n) * np.sqrt((n - 1) / n)

    coef10, f11 = ar_forecast(10)
    ea = np.array([0.5, -1.2, 0.8, 0.3, -0.6, 1.5, -0.9, 0.4, 1.1, -0.7, 0.2, -1.3])
    eb = np.array([0.9, -1.0, 1.4, 0.1, -1.1, 1.6, -1.5, 0.2, 1.3, -1.2, 0.6, -1.4])
    w7 = np.linalg.lstsq((ea - eb)[:, None], -eb, rcond=None)[0][0]     # regression form of the MSE-optimal weight
    ha = np.array([1.4, -0.3, 0.9, -1.6, 0.5, 0.8])
    hb = np.array([0.6, -0.5, 0.4, -0.9, 0.9, 0.3])
    return {
        "AR(1) slope at origin 4:": ar_forecast(4)[0][1],
        "Validation MSE, random walk:": (ev[:, 0] ** 2).mean(),
        "Validation MSE, AR(1):": (ev[:, 1] ** 2).mean(),
        "Validation MSE, local level:": (ev[:, 2] ** 2).mean(),
        "Forecast sd, local level:": sd[2],
        "Validation error correlation, AR(1) and local level:": m[0, 1] / np.sqrt(m[0, 0] * m[1, 1]),
        "Estimated weight on AR(1):": w,
        "Validation MSE, estimated combination:": ((w * ev[:, 1] + (1 - w) * ev[:, 2]) ** 2).mean(),
        "Validation MSE, equal weights:": ((ev[:, 1] + ev[:, 2]) ** 2 / 4).mean(),
        "Validation HLN statistic, AR(1) vs local level:": hln(ev[:, 1], ev[:, 2]),
        "Critical value, t with 5 df:": stats.t.ppf(0.975, 5),
        "AR(1) intercept at origin 10:": coef10[0],
        "AR(1) slope at origin 10:": coef10[1],
        "AR(1) forecast of point 11:": f11,
        "Holdout MSE, random walk:": (eh[:, 0] ** 2).mean(),
        "Holdout MSE, AR(1):": (eh[:, 1] ** 2).mean(),
        "Holdout MSE, local level:": (eh[:, 2] ** 2).mean(),
        "Holdout CRPS, random walk:": crps(eh[:, 0], sd[0]).mean(),
        "Holdout CRPS, AR(1):": crps(eh[:, 1], sd[1]).mean(),
        "Holdout CRPS, local level:": crps(eh[:, 2], sd[2]).mean(),
        "Holdout 80% coverage, local level:": int(np.sum(np.abs(eh[:, 2]) <= stats.norm.ppf(0.9) * sd[2])),
        "Holdout MSE, estimated combination:": ((w * eh[:, 1] + (1 - w) * eh[:, 2]) ** 2).mean(),
        "Holdout MSE, equal weights:": ((eh[:, 1] + eh[:, 2]) ** 2 / 4).mean(),
        "Holdout HLN statistic, AR(1) vs local level:": hln(eh[:, 1], eh[:, 2]),
        "Critical value, t with 3 df:": stats.t.ppf(0.975, 3),
        "Lesson 37.7 weight:": w7,
        "Lesson 37.7 holdout MSE, estimated weight:": ((w7 * ha + (1 - w7) * hb) ** 2).mean(),
        "Lesson 37.7 holdout MSE, equal weights:": ((ha + hb) ** 2 / 4).mean(),
    }


EXPECTED = {
    "37.1": _independent_37_1,
    "37.2": _independent_37_2,
    "37.3": _independent_37_3,
    "37.4": _independent_37_4,
    "37.5": _independent_37_5,
    "37.6": _independent_37_6,
    "37.7": _independent_37_7,
    "37.8": _independent_37_8,
    "37.9": _independent_37_9,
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
    course = next(c for c in CATALOG if c["id"] == "advanced-time-series")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"37.{i}" for i in range(1, 10)]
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
