# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the portfolio-optimization lessons (31.1-31.9).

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


def _independent_31_1():
    import numpy as np

    mu = np.array([0.09, 0.06, 0.04])
    sd = np.array([0.20, 0.07, 0.15])
    R = np.array([[1.0, 0.1, 0.2], [0.1, 1.0, 0.3], [0.2, 0.3, 1.0]])
    S = np.outer(sd, sd) * R
    rf = 0.03
    one = np.ones(3)
    Si = np.linalg.inv(S)
    A = one @ Si @ mu
    B = mu @ Si @ mu
    C = one @ Si @ one
    D = B * C - A * A
    gmv = Si @ one / C
    tan = Si @ (mu - rf) / (one @ Si @ (mu - rf))
    mt = tan @ mu
    vt = np.sqrt(tan @ S @ tan)
    m = 0.07
    g = (B * Si @ one - A * Si @ mu) / D
    h = (C * Si @ mu - A * Si @ one) / D
    w7 = g + h * m
    mu2 = mu + np.array([0.01, 0.0, 0.0])
    tan2 = Si @ (mu2 - rf) / (one @ Si @ (mu2 - rf))
    ev = np.linalg.eigvalsh(S)
    mbar = np.trace(S) / 3
    H = 0.7 * S + 0.3 * mbar * np.eye(3)
    evh = np.linalg.eigvalsh(H)
    gmv_h = np.linalg.solve(H, one)
    gmv_h = gmv_h / gmv_h.sum()
    tan_h = np.linalg.solve(H, mu - rf)
    tan_h = tan_h / tan_h.sum()
    Rc = 0.7 * R + 0.3 * np.full((3, 3), 0.2)
    np.fill_diagonal(Rc, 1.0)
    gmv_c = np.linalg.solve(np.outer(sd, sd) * Rc, one)
    gmv_c = gmv_c / gmv_c.sum()
    # Failure case: the equity-gold correlation estimated at 0.9; the matrix of Step 1 is the truth.
    Rn = R.copy()
    Rn[0, 2] = Rn[2, 0] = 0.9
    Sn = np.outer(sd, sd) * Rn
    evn = np.linalg.eigvalsh(Sn)
    xn = np.linalg.solve(Sn, mu - rf)
    tn = xn / xn.sum()
    xb = np.linalg.solve(Sn, mu + np.array([0.01, 0.0, 0.0]) - rf)
    tb = xb / xb.sum()
    exn = tn @ mu - rf
    return {
        "Near-singular condition number:": evn[-1] / evn[0],
        "Near-singular A - C rf:": xn.sum(),
        "Near-singular tangency equity weight percent:": tn[0] * 100,
        "Near-singular tangency bond weight percent:": tn[1] * 100,
        "Near-singular tangency gold weight percent:": tn[2] * 100,
        "Near-singular gross exposure:": np.abs(tn).sum(),
        "Near-singular equity weight change after the bump, points:": (tb[0] - tn[0]) * 100,
        "Near-singular gold weight change after the bump, points:": (tb[2] - tn[2]) * 100,
        "Near-singular planned volatility percent:": np.sqrt(tn @ Sn @ tn) * 100,
        "Near-singular realized volatility percent:": np.sqrt(tn @ S @ tn) * 100,
        "Near-singular planned Sharpe ratio:": exn / np.sqrt(tn @ Sn @ tn),
        "Near-singular realized Sharpe ratio:": exn / np.sqrt(tn @ S @ tn),
        "Determinant of Sigma:": float(np.linalg.det(S)),
        "Inverse entry bond-bond:": Si[1, 1],
        "Inverse entry bond-gold:": Si[1, 2],
        "A:": A,
        "B:": B,
        "C:": C,
        "D:": D,
        "GMV equity weight percent:": gmv[0] * 100,
        "GMV bond weight percent:": gmv[1] * 100,
        "GMV mean percent:": A / C * 100,
        "GMV volatility percent:": np.sqrt(1 / C) * 100,
        "Tangency gold weight percent:": tan[2] * 100,
        "Tangency mean percent:": mt * 100,
        "Tangency volatility percent:": vt * 100,
        "Tangency Sharpe ratio:": (mt - rf) / vt,
        "Frontier equity weight at 7 percent:": w7[0] * 100,
        "Frontier volatility at 7 percent:": np.sqrt(w7 @ S @ w7) * 100,
        "Two-fund weight on tangency:": (m - A / C) / (mt - A / C),
        "Volatility with cash at 7 percent:": (m - rf) / (mt - rf) * vt * 100,
        "Change in equity weight, points:": (tan2[0] - tan[0]) * 100,
        "Change in bond weight, points:": (tan2[1] - tan[1]) * 100,
        "Smallest eigenvalue of Sigma:": ev[0],
        "Condition number of Sigma:": ev[-1] / ev[0],
        "Shrunk bond volatility percent:": np.sqrt(H[1, 1]) * 100,
        "Shrunk smallest eigenvalue:": evh[0],
        "Shrunk condition number:": evh[-1] / evh[0],
        "Shrunk GMV bond weight percent:": gmv_h[1] * 100,
        "Shrunk tangency equity weight percent:": tan_h[0] * 100,
        "Correlation-shrunk GMV bond weight percent:": gmv_c[1] * 100,
    }


def _independent_31_2():
    import numpy as np
    from scipy import optimize

    sd = np.array([0.20, 0.07, 0.15])
    R = np.array([[1.0, 0.1, 0.2], [0.1, 1.0, 0.3], [0.2, 0.3, 1.0]])
    S = np.outer(sd, sd) * R
    wm = np.array([0.50, 0.35, 0.15])
    delta = 2.5
    tau = 0.05
    pi = delta * S @ wm
    var_m = wm @ S @ wm
    P = np.array([[1.0, 0.0, -1.0]])
    Q = np.array([0.03])

    def post(t, om):
        Om = np.array([[om]])
        M = np.linalg.inv(t * S) + P.T @ np.linalg.inv(Om) @ P
        rhs = np.linalg.inv(t * S) @ pi + P.T @ np.linalg.inv(Om) @ Q
        return np.linalg.solve(M, rhs)

    psp = float((P @ S @ P.T)[0, 0])
    er = post(tau, tau * psp)
    er_b = post(0.025, 0.025 * psp)
    w = np.linalg.solve(delta * S, er)
    w75 = np.linalg.solve(delta * S, post(tau, tau * psp / 3))
    w_post = np.linalg.solve(delta * (1 + tau) * S, pi)
    one = np.ones(3)
    d_opt = 3.5
    cons = {"type": "eq", "fun": lambda x: x.sum() - 1}
    res = optimize.minimize(lambda x: -(pi @ x - 0.5 * d_opt * x @ S @ x), wm, constraints=[cons],
                            method="SLSQP", options={"ftol": 1e-15, "maxiter": 500})
    S2 = S.copy()
    S2[1, 2] = S2[2, 1] = 0.8 * 0.07 * 0.15
    g = np.linalg.solve(S2, one)
    g = g / g.sum()
    res2 = optimize.minimize(lambda x: 0.5 * x @ S2 @ x, one / 3, constraints=[cons], bounds=[(0, None)] * 3,
                             method="SLSQP", options={"ftol": 1e-16, "maxiter": 500})
    wc = res2.x
    Sw = S2 @ wc
    lam = Sw[2] - 0.5 * (Sw[0] + Sw[1])
    St = S2.copy()
    St[2, :] -= lam
    St[:, 2] -= lam

    # Failure case: Q = -0.02 on the same P, at 90 and 50 percent confidence (precision form).
    def post_q(t, om, q):
        M = np.linalg.inv(t * S) + P.T @ P / om
        return np.linalg.solve(M, np.linalg.inv(t * S) @ pi + P.T[:, 0] * q / om)

    ppi = float((P @ pi)[0])
    fc = {}
    for c in (0.9, 0.5):
        om = tau * psp * (1 - c) / c
        wq = np.linalg.solve(delta * S, post_q(tau, om, -0.02))
        t = wq[0] - wm[0]
        loss = 0.5 * delta * t * t * psp
        fc[c] = (wq, np.sqrt(om), loss, t * (-0.02 - ppi) - loss)
    return {
        "Contrary view disagreement percent:": (-0.02 - ppi) * 100,
        "Confidence 90 equity weight percent:": fc[0.9][0][0] * 100,
        "Confidence 90 gold weight percent:": fc[0.9][0][2] * 100,
        "Confidence 50 equity weight percent:": fc[0.5][0][0] * 100,
        "Confidence 50 gold weight percent:": fc[0.5][0][2] * 100,
        "Confidence 90 sqrt(Omega) percent:": fc[0.9][1] * 100,
        "Confidence 50 sqrt(Omega) percent:": fc[0.5][1] * 100,
        "Confidence 90 loss if equilibrium is right, points:": fc[0.9][2] * 100,
        "Confidence 50 loss if equilibrium is right, points:": fc[0.5][2] * 100,
        "Confidence 90 gain if the view is right, points:": fc[0.9][3] * 100,
        "Confidence 50 gain if the view is right, points:": fc[0.5][3] * 100,
        "Extra gain from 90 percent if the view is right, points:": (fc[0.9][3] - fc[0.5][3]) * 100,
        "Extra loss from 90 percent if equilibrium is right, points:": (fc[0.9][2] - fc[0.5][2]) * 100,
        "Sd of a one-year realized spread percent:": np.sqrt(psp) * 100,
        "Implied excess return equity percent:": pi[0] * 100,
        "Implied excess return bond percent:": pi[1] * 100,
        "Implied excess return gold percent:": pi[2] * 100,
        "Market volatility percent:": np.sqrt(var_m) * 100,
        "Market Sharpe ratio:": wm @ pi / np.sqrt(var_m),
        "Disagreement Q - P pi percent:": (Q[0] - (P @ pi)[0]) * 100,
        "Posterior equity percent:": er[0] * 100,
        "Posterior bond percent:": er[1] * 100,
        "Posterior gold percent:": er[2] * 100,
        "Posterior equity with tau 0.025 percent:": er_b[0] * 100,
        "Posterior equity weight percent:": w[0] * 100,
        "Posterior gold weight percent:": w[2] * 100,
        "Equity weight at 75 percent confidence:": w75[0] * 100,
        "No-view equity weight with posterior covariance:": w_post[0] * 100,
        "Budget equity weight with delta 3.5 percent:": res.x[0] * 100,
        "Unconstrained GMV gold weight percent:": g[2] * 100,
        "Long-only GMV equity weight percent:": wc[0] * 100,
        "Gold multiplier:": lam,
        "Adjusted bond-gold correlation:": St[1, 2] / np.sqrt(St[1, 1] * St[2, 2]),
        "Adjusted gold volatility percent:": np.sqrt(St[2, 2]) * 100,
    }


def _independent_31_3():
    import numpy as np
    from scipy import optimize
    from scipy.cluster.hierarchy import leaves_list, linkage
    from scipy.spatial.distance import pdist, squareform

    sd = np.array([0.20, 0.07, 0.15])
    R = np.array([[1.0, 0.1, 0.2], [0.1, 1.0, 0.3], [0.2, 0.3, 1.0]])
    S = np.outer(sd, sd) * R
    mu = np.array([0.09, 0.06, 0.04])
    rf = 0.03
    iv = (1 / sd) / (1 / sd).sum()
    sh_iv = iv * (S @ iv) / (iv @ S @ iv)
    res = optimize.minimize(lambda y: 0.5 * y @ S @ y - np.log(y).sum() / 3, np.ones(3), method="L-BFGS-B",
                            bounds=[(1e-9, None)] * 3, options={"ftol": 1e-16, "gtol": 1e-14, "maxiter": 10000})
    erc = res.x / res.x.sum()
    v_erc = erc @ S @ erc
    eq = np.ones(3) / 3
    w64 = np.array([0.6, 0.4, 0.0])
    vol64 = np.sqrt(w64 @ S @ w64)
    lev = vol64 / np.sqrt(v_erc)
    sd4 = np.array([0.20, 0.07, 0.15, 0.05])
    R4 = np.array([[1.0, 0.1, 0.2, -0.2], [0.1, 1.0, 0.3, 0.5], [0.2, 0.3, 1.0, 0.25], [-0.2, 0.5, 0.25, 1.0]])
    S4 = np.outer(sd4, sd4) * R4
    d = np.sqrt(0.5 * (1 - R4))
    link = linkage(pdist(d), "single")
    order = list(leaves_list(link))
    w = np.ones(4)
    clusters = [order]
    alphas = []
    while clusters:
        clusters = [c[i:j] for c in clusters for i, j in ((0, len(c) // 2), (len(c) // 2, len(c))) if len(c) > 1]
        for k in range(0, len(clusters), 2):
            vs = []
            for c in (clusters[k], clusters[k + 1]):
                sub = S4[np.ix_(c, c)]
                ivp = 1 / np.diag(sub)
                ivp = ivp / ivp.sum()
                vs.append(ivp @ sub @ ivp)
            al = 1 - vs[0] / (vs[0] + vs[1])
            alphas.append(al)
            w[clusters[k]] *= al
            w[clusters[k + 1]] *= 1 - al
    ivp4 = (1 / np.diag(S4)) / (1 / np.diag(S4)).sum()
    assert order == [0, 2, 1, 3]

    # Failure case: the SBN-gold correlation raised to 0.49 and 0.50, tree and weights from scipy.
    def hrp_w(Rx):
        Sx = np.outer(sd4, sd4) * Rx
        lk = linkage(pdist(np.sqrt(0.5 * (1 - Rx))), "single")
        od = list(leaves_list(lk))
        wx = np.ones(4)
        cl = [od]
        while cl:
            cl = [c[i:j] for c in cl for i, j in ((0, len(c) // 2), (len(c) // 2, len(c))) if len(c) > 1]
            for k in range(0, len(cl), 2):
                vs = []
                for c in (cl[k], cl[k + 1]):
                    sub = Sx[np.ix_(c, c)]
                    iv_ = 1 / np.diag(sub)
                    iv_ = iv_ / iv_.sum()
                    vs.append(iv_ @ sub @ iv_)
                al = 1 - vs[0] / (vs[0] + vs[1])
                wx[cl[k]] *= al
                wx[cl[k + 1]] *= 1 - al
        return wx, od, lk

    def with_sg(val):
        Rx = R4.copy()
        Rx[1, 2] = Rx[2, 1] = val
        return Rx

    def dsq(val):
        return squareform(pdist(np.sqrt(0.5 * (1 - with_sg(val)))))

    w49, od49, _ = hrp_w(with_sg(0.49))
    w50, od50, lk50 = hrp_w(with_sg(0.50))
    assert od49 == [0, 2, 1, 3] and od50 == [0, 3, 1, 2]
    flip = optimize.brentq(lambda x: dsq(x)[1, 2] - dsq(x)[1, 3], 0.3, 0.6, xtol=1e-12)
    d0 = squareform(pdist(d))
    return {
        "SBN-gold 0.49, d-tilde SBN-gold:": dsq(0.49)[1, 2],
        "SBN-gold 0.49, d-tilde SBN-UST:": dsq(0.49)[1, 3],
        "SBN-gold 0.50, d-tilde SBN-gold:": dsq(0.50)[1, 2],
        "SBN-gold 0.50, d-tilde SBN-UST:": dsq(0.50)[1, 3],
        "SBN-gold correlation at which the first merge flips:": flip,
        "SBN-gold 0.50, UST to the SBN-gold cluster:": lk50[1, 2],
        "SBN-gold 0.50, equities to the other three:": lk50[2, 2],
        "SBN-gold 0.49, HRP UST weight percent:": w49[3] * 100,
        "SBN-gold 0.49, HRP SBN weight percent:": w49[1] * 100,
        "SBN-gold 0.50, HRP equity weight percent:": w50[0] * 100,
        "SBN-gold 0.50, HRP UST weight percent:": w50[3] * 100,
        "SBN-gold 0.50, HRP SBN weight percent:": w50[1] * 100,
        "SBN-gold 0.50, HRP gold weight percent:": w50[2] * 100,
        "Change in UST weight from the flip, points:": (w50[3] - w49[3]) * 100,
        "Gap between the first merge and SBN-gold at the Step 5 inputs:": d0[1, 2] - d0[1, 3],
        "Inverse-vol equity risk share percent:": sh_iv[0] * 100,
        "Inverse-vol gold risk share percent:": sh_iv[2] * 100,
        "Inverse-vol volatility percent:": np.sqrt(iv @ S @ iv) * 100,
        "ERC equity weight percent:": erc[0] * 100,
        "ERC bond weight percent:": erc[1] * 100,
        "ERC gold weight percent:": erc[2] * 100,
        "ERC volatility percent:": np.sqrt(v_erc) * 100,
        "ERC equity beta:": (S @ erc)[0] / v_erc,
        "Equal-weight volatility percent:": np.sqrt(eq @ S @ eq) * 100,
        "Equal-weight equity risk share percent:": eq[0] * (S @ eq)[0] / (eq @ S @ eq) * 100,
        "ERC expected return percent:": erc @ mu * 100,
        "60/40 volatility percent:": vol64 * 100,
        "Leverage to match 60/40 volatility:": lev,
        "Levered ERC expected return percent:": (rf + lev * (erc @ mu - rf)) * 100,
        "Correlation distance equity-UST:": d[0, 3],
        "First merge distance:": link[0, 2],
        "Second merge distance:": link[1, 2],
        "Third merge distance:": link[2, 2],
        "Top split alpha:": alphas[0],
        "HRP equity weight percent:": w[0] * 100,
        "HRP SBN weight percent:": w[1] * 100,
        "HRP gold weight percent:": w[2] * 100,
        "HRP UST weight percent:": w[3] * 100,
        "HRP volatility percent:": np.sqrt(w @ S4 @ w) * 100,
        "Inverse-variance UST weight percent:": ivp4[3] * 100,
    }


def _independent_31_4():
    import numpy as np
    from scipy import optimize

    sd = np.array([0.20, 0.07, 0.15])
    R = np.array([[1.0, 0.1, 0.2], [0.1, 1.0, 0.3], [0.2, 0.3, 1.0]])
    S = np.outer(sd, sd) * R
    one = np.ones(3)

    def stats(w, cov=S, vol=sd):
        v = np.sqrt(w @ cov @ w)
        p = w * (cov @ w) / v ** 2
        return v, w @ vol / v, 1 / (w ** 2).sum(), 1 / (p ** 2).sum(), (cov @ w) / (vol * v)

    gmv = np.linalg.solve(S, one)
    gmv = gmv / gmv.sum()
    # Maximum diversification found numerically, not from the closed form.
    res = optimize.minimize(lambda w: -(w @ sd) / np.sqrt(w @ S @ w), one / 3, method="SLSQP",
                            constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}], bounds=[(0, 1)] * 3,
                            options={"ftol": 1e-15, "maxiter": 1000})
    mdp = res.x
    g = stats(gmv)
    m = stats(mdp)
    e = stats(one / 3)
    sd4 = np.array([0.20, 0.07, 0.15, 0.05])
    R4 = np.array([[1.0, 0.1, 0.2, -0.2], [0.1, 1.0, 0.3, 0.5], [0.2, 0.3, 1.0, 0.25], [-0.2, 0.5, 0.25, 1.0]])
    S4 = np.outer(sd4, sd4) * R4
    g4 = np.linalg.solve(S4, np.ones(4))
    g4 = g4 / g4.sum()
    lo = optimize.minimize(lambda w: w @ S4 @ w, np.ones(4) / 4, method="SLSQP",
                           constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}], bounds=[(0, None)] * 4,
                           options={"ftol": 1e-16, "maxiter": 1000})
    w4 = lo.x
    m4 = S4 @ w4

    # Failure case: the bond's true volatility is vb; the weights stay those estimated with 7%.
    def true_cov(vb):
        s = np.array([0.20, vb, 0.15])
        return np.outer(s, s) * R

    xr = np.linalg.solve(R, one)
    mdp_cf = (xr / sd) / (xr / sd).sum()
    eqw = one / 3
    St = true_cov(0.14)
    gt = np.linalg.solve(St, one)
    gt = gt / gt.sum()

    def cross(other):
        return optimize.brentq(lambda vb: gmv @ true_cov(vb) @ gmv - other @ true_cov(vb) @ other, 0.07, 0.2, xtol=1e-12)

    return {
        "Bond vol 14%, GMV volatility percent:": np.sqrt(gmv @ St @ gmv) * 100,
        "Bond vol 14%, MDP volatility percent:": np.sqrt(mdp_cf @ St @ mdp_cf) * 100,
        "Bond vol 14%, 1/N volatility percent:": np.sqrt(eqw @ St @ eqw) * 100,
        "Bond vol 14%, re-optimized GMV bond weight percent:": gt[1] * 100,
        "Bond vol 14%, re-optimized GMV volatility percent:": np.sqrt(gt @ St @ gt) * 100,
        "Bond volatility at which the GMV matches the MDP percent:": cross(mdp_cf) * 100,
        "Bond volatility at which the GMV matches 1/N percent:": cross(eqw) * 100,
        "GMV volatility percent:": g[0] * 100,
        "GMV diversification ratio:": g[1],
        "GMV effective number of positions:": g[2],
        "GMV effective number of risk contributors:": g[3],
        "MDP volatility percent:": m[0] * 100,
        "MDP diversification ratio:": m[1],
        "MDP effective number of positions:": m[2],
        "MDP effective number of risk contributors:": m[3],
        "One over MDP diversification ratio:": m[4][0],
        "MDP smallest weight percent:": mdp.min() * 100,
        "1/N volatility percent:": e[0] * 100,
        "1/N diversification ratio:": e[1],
        "1/N effective number of risk contributors:": e[3],
        "Four-asset GMV gold weight percent:": g4[2] * 100,
        "Long-only GMV UST weight percent:": w4[3] * 100,
        "Marginal variance of gold:": m4[2],
        "Gold multiplier (must be >= 0):": m4[2] - m4[0],
        "Long-only GMV volatility percent:": np.sqrt(w4 @ S4 @ w4) * 100,
        "Long-only GMV effective number of positions:": 1 / (w4 ** 2).sum(),
        "Months for N/T = theta^2 with N = 25:": 25 / (0.25 / 12),
    }


def _independent_31_5():
    import numpy as np
    from scipy import optimize, stats

    r = 0.03
    mu, s = 0.09, 0.20

    def g1(f, m):
        return r + f * (m - r) - 0.5 * f * f * s * s

    # Kelly fraction by numerical maximization of g, not the closed form.
    kelly = optimize.minimize_scalar(lambda f: -g1(f, mu), bounds=(0, 10), method="bounded",
                                     options={"xatol": 1e-12}).x
    theta = (mu - r) / s
    p = {c: stats.norm.cdf(-(1 - c / 2) * theta * np.sqrt(10)) for c in (0.5, 1.0)}
    true_k = optimize.minimize_scalar(lambda f: -g1(f, 0.07), bounds=(0, 10), method="bounded",
                                      options={"xatol": 1e-12}).x
    sd = np.array([0.20, 0.07, 0.15])
    R = np.array([[1.0, 0.1, 0.2], [0.1, 1.0, 0.3], [0.2, 0.3, 1.0]])
    S = np.outer(sd, sd) * R
    m3 = np.array([0.09, 0.06, 0.04])

    def g3(f, m):
        return r + f @ (m - r) - 0.5 * f @ S @ f

    res = optimize.minimize(lambda f: -g3(f, m3), np.zeros(3), method="BFGS", options={"gtol": 1e-12})
    fk = res.x
    fe = np.linalg.solve(S, m3 + 0.02 - r)

    # Failure case: the bond's true volatility is vb; the fractions stay those sized on 7%.
    def true_cov(vb):
        s = np.array([0.20, vb, 0.15])
        return np.outer(s, s) * R

    def g_true(f, vb):
        return r + f @ (m3 - r) - 0.5 * f @ true_cov(vb) @ f

    ft = np.linalg.solve(true_cov(0.105), m3 - r)
    be = optimize.brentq(lambda vb: g_true(fk, vb) - r, 0.07, 0.2, xtol=1e-12)
    return {
        "Bond vol 10.5%, true growth of full Kelly percent:": g_true(fk, 0.105) * 100,
        "Bond vol 10.5%, true growth of half Kelly percent:": g_true(0.5 * fk, 0.105) * 100,
        "Bond vol 10.5%, true Kelly bond fraction percent:": ft[1] * 100,
        "Bond vol 10.5%, true optimal growth percent:": g_true(ft, 0.105) * 100,
        "Bond volatility at which full Kelly grows at the riskless rate percent:": be * 100,
        "Kelly fraction:": kelly,
        "Multiple 0.5 of Kelly: growth percent:": g1(0.5 * kelly, mu) * 100,
        "Multiple 1.0 of Kelly: growth percent:": g1(kelly, mu) * 100,
        "Multiple 2.0 of Kelly: growth percent:": g1(2 * kelly, mu) * 100,
        "Multiple 0.5 of Kelly: P(trail cash after 10 years):": p[0.5],
        "Multiple 1.0 of Kelly: P(trail cash after 10 years):": p[1.0],
        "True growth, full Kelly sized on 9 percent:": g1(kelly, 0.07) * 100,
        "True growth, half Kelly sized on 9 percent:": g1(0.5 * kelly, 0.07) * 100,
        "True Kelly fraction:": true_k,
        "Kelly bond fraction percent:": fk[1] * 100,
        "Kelly net exposure (sum of fractions):": fk.sum(),
        "Kelly gross exposure (sum of absolute fractions):": np.abs(fk).sum(),
        "Squared tangency Sharpe ratio:": (m3 - r) @ np.linalg.solve(S, m3 - r),
        "Kelly growth percent:": g3(fk, m3) * 100,
        "Half-Kelly growth percent:": g3(0.5 * fk, m3) * 100,
        "Kelly net exposure on inflated means:": fe.sum(),
        "True growth, full Kelly on inflated means:": g3(fe, m3) * 100,
        "True growth, half Kelly on inflated means:": g3(0.5 * fe, m3) * 100,
    }


def _independent_31_6():
    import numpy as np
    from scipy import optimize

    mu, s2, gam, lam, rho, x0 = 0.06 / 12, 0.04 / 12, 4.0, 10.0, 0.0025, 0.60
    G, L = gam * s2, lam * s2
    aim = mu / G
    # Trade rate from the stationary Riccati equation, solved with a root finder, not the closed form.
    A = optimize.brentq(lambda A: A - L * (1 - rho) * (G + A) / (L + (1 - rho) * (G + A)), 1e-12, 1.0)
    k = A / L
    a = k * lam

    def value(rate, T=20000):
        x = np.empty(T + 1)
        x[0] = x0
        for t in range(T):
            x[t + 1] = x[t] + rate * (aim - x[t])
        xn, dx = x[1:], np.diff(x)
        disc = (1 - rho) ** np.arange(T)
        return np.sum(disc * ((1 - rho) * (mu * xn - G / 2 * xn ** 2) - L / 2 * dx ** 2))

    v0 = value(0.0)
    vg = value(k)
    vm = value(gam / (gam + lam))
    vf = value(1.0)
    w0 = np.array([0.60, 0.30, 0.10])
    tgt = np.array([0.201717, 0.552773, 0.245511])
    w1 = w0 + k * (tgt - w0)

    def band_opt(start):
        f = lambda x: -(0.06 * x - 2 * 0.04 * x * x - 0.005 * abs(x - start))
        return optimize.minimize_scalar(f, bounds=(0, 1), method="bounded", options={"xatol": 1e-10}).x

    # Failure case: a signal of 0.5% a month that halves monthly, starting from x = aim.
    n = 240
    dsc = (1 - rho) ** np.arange(n)
    m_t = mu + 0.005 * 0.5 ** np.arange(n)

    def objective(x):
        prev = np.concatenate(([aim], x[:-1]))
        return np.sum(dsc * ((1 - rho) * (m_t * x - G / 2 * x ** 2) - L / 2 * (x - prev) ** 2))

    def follow(rate):
        x = np.empty(n)
        cur = aim
        for t in range(n):
            cur = cur + rate * (m_t[t] / G - cur)
            x[t] = cur
        return x

    # Optimal plan: the first-order conditions of the concave quadratic objective, a tridiagonal system.
    H = np.zeros((n, n))
    b = dsc * (1 - rho) * m_t
    for t in range(n):
        H[t, t] += dsc[t] * ((1 - rho) * G + L)
        if t + 1 < n:
            H[t, t] += dsc[t + 1] * L
            H[t, t + 1] -= dsc[t + 1] * L
            H[t + 1, t] -= dsc[t + 1] * L
    b[0] += L * aim
    x_opt = np.linalg.solve(H, b)
    base = objective(np.full(n, aim))
    g_ch = objective(follow(1.0)) - base
    g_dy = objective(follow(k)) - base
    g_my = objective(follow(gam / (gam + lam))) - base
    g_op = objective(x_opt) - base
    return {
        "Signal case, gain bp, trading to each month's Markowitz weight:": g_ch * 1e4,
        "Signal case, gain bp, dynamic rate toward each month's Markowitz weight:": g_dy * 1e4,
        "Signal case, gain bp, one-period rate toward each month's Markowitz weight:": g_my * 1e4,
        "Signal case, gain bp, optimal rule for the decaying signal:": g_op * 1e4,
        "Signal case, first-month weight, dynamic rate:": follow(k)[0],
        "Signal case, first-month weight, optimal rule:": x_opt[0],
        "Signal case, share of the attainable gain lost by the dynamic rate percent:": (1 - g_dy / g_op) * 100,
        "Aim (Markowitz) weight:": aim,
        "Garleanu-Pedersen a:": a,
        "Dynamic trade rate a/lambda:": k,
        "Myopic trade rate gamma/(gamma+lambda):": gam / (gam + lam),
        "Half-life in months, dynamic:": np.log(0.5) / np.log(1 - k),
        "Gain over never trading, bp, dynamic rate:": (vg - v0) * 1e4,
        "Gain over never trading, bp, myopic rate:": (vm - v0) * 1e4,
        "Gain over never trading, bp, trade at once:": (vf - v0) * 1e4,
        "Shortfall of trading at once versus dynamic, bp:": (vg - vf) * 1e4,
        "Dynamic weight after 3 months:": aim + (x0 - aim) * (1 - k) ** 3,
        "First-month cost, bp of wealth, dynamic:": L / 2 * (k * (aim - x0)) ** 2 * 1e4,
        "Three-asset first-month turnover percent:": np.abs(w1 - w0).sum() * 100,
        "Three-asset full-rebalance turnover percent:": np.abs(tgt - w0).sum() * 100,
        "Grid optimum from 0.25:": band_opt(0.25),
        "Grid optimum from 0.38:": band_opt(0.38),
        "Grid optimum from 0.60:": band_opt(0.60),
    }


def _independent_31_7():
    import numpy as np
    from scipy import optimize, stats

    mu = np.array([0.09, 0.06])
    sd = np.array([0.20, 0.07])
    S = np.outer(sd, sd) * np.array([[1.0, 0.1], [0.1, 1.0]])
    T = 5.0

    def w_of(x):
        return np.array([x, 1 - x])

    def obj(x, g, k, Sm):
        w = w_of(x)
        return w @ mu - k * np.sqrt(w @ Sm @ w) - g / 2 * w @ S @ w

    def box(x, g):
        w = w_of(x)
        return w @ mu - np.abs(w) @ (sd / np.sqrt(T)) - g / 2 * w @ S @ w

    def best(f):
        return optimize.minimize_scalar(lambda x: -f(x), bounds=(-0.2, 0.6), method="bounded",
                                        options={"xatol": 1e-10}).x

    wn = best(lambda x: obj(x, 4.0, 0.0, S / T))
    wr = best(lambda x: obj(x, 4.0, 1.0, S / T))
    sp = np.sqrt(w_of(wr) @ S @ w_of(wr))
    k95 = np.sqrt(stats.chi2.ppf(0.95, 2))

    # Failure case: the true bond mean is two standard errors below its estimate.
    mu_true = mu - np.array([0.0, 2 * sd[1] / np.sqrt(T)])
    e = mu - mu_true

    def score(x):
        w = w_of(x)
        return w @ mu_true, w @ mu_true - 2.0 * w @ S @ w

    return {
        "Joint confidence level of the kappa = 1 ellipsoid percent:": stats.chi2.cdf(1.0, 2) * 100,
        "Probability the true means lie outside the kappa = 1 ellipsoid:": stats.chi2.sf(1.0, 2),
        "Probability a fixed portfolio's true mean is below its worst case:": stats.norm.sf(1.0),
        "Bond-miss true bond mean percent:": mu_true[1] * 100,
        "Bond-miss Mahalanobis distance:": np.sqrt(e @ np.linalg.solve(S / T, e)),
        "Bond-miss true mean, robust weights percent:": score(wr)[0] * 100,
        "Bond-miss true mean, nominal weights percent:": score(wn)[0] * 100,
        "Bond-miss objective, robust weights percent:": score(wr)[1] * 100,
        "Bond-miss objective, nominal weights percent:": score(wn)[1] * 100,
        "Standard error of equity mean percent:": 20 / np.sqrt(5),
        "GMV equity weight percent:": (0.0049 - 0.0014) / 0.0421 * 100,
        "Nominal equity weight percent, gamma 4:": wn * 100,
        "Robust equity weight percent, gamma 4:": wr * 100,
        "Robust portfolio volatility percent:": sp * 100,
        "Effective risk aversion:": 4.0 + 1.0 / (np.sqrt(T) * sp),
        "Worst-case portfolio mean percent:": (w_of(wr) @ mu - sp / np.sqrt(T)) * 100,
        "Nominal objective at nominal weights percent:": obj(wn, 4.0, 0.0, S / T) * 100,
        "Robust objective at robust weights percent:": obj(wr, 4.0, 1.0, S / T) * 100,
        "Robust objective at nominal weights percent:": obj(wn, 4.0, 1.0, S / T) * 100,
        "Nominal and robust equity percent, gamma 2:": best(lambda x: obj(x, 2.0, 1.0, S / T)) * 100,
        "Nominal and robust equity percent, gamma 8:": best(lambda x: obj(x, 8.0, 1.0, S / T)) * 100,
        "Kappa for a 95% ellipsoid, two assets:": k95,
        "Robust equity weight percent, 95% ellipsoid:": best(lambda x: obj(x, 4.0, k95, S / T)) * 100,
        "Robust equity weight percent, diagonal Sigma_mu:": best(lambda x: obj(x, 4.0, 1.0, np.diag(np.diag(S)) / T)) * 100,
        "Robust equity weight percent, one-standard-error box:": abs(best(lambda x: box(x, 4.0))) * 100,
    }


def _independent_31_8():
    import numpy as np
    from scipy import optimize, stats

    r, up, dn = 0.03, 0.29, -0.11

    def eu(x, w, g):
        a = w * (1 + r + x * (up - r))
        b = w * (1 + r + x * (dn - r))
        return 0.5 * (a ** (1 - g) + b ** (1 - g)) / (1 - g)

    def best(w, g):
        res = optimize.minimize_scalar(lambda x: -eu(x, w, g), bounds=(0, 2), method="bounded",
                                       options={"xatol": 1e-12})
        return res.x, -res.fun

    def v1(x1):
        wu = 1 + r + x1 * (up - r)
        wd = 1 + r + x1 * (dn - r)
        return 0.5 * best(wu, 4)[1] + 0.5 * best(wd, 4)[1]

    x1 = optimize.minimize_scalar(lambda x: -v1(x), bounds=(0, 2), method="bounded", options={"xatol": 1e-10}).x
    wu = 1 + r + x1 * (up - r)
    xu, vu = best(wu, 4)
    sd = np.array([0.20, 0.07, 0.15])
    R = np.array([[1.0, 0.1, 0.2], [0.1, 1.0, 0.3], [0.2, 0.3, 1.0]])
    f = np.linalg.solve(np.outer(sd, sd) * R, np.array([0.06, 0.03, 0.01])) / 4
    p = lambda T: stats.norm.cdf(-(1 - 0.125) * 0.3 * np.sqrt(T))

    # Failure case: mean-reverting tree, P(up | up) = 0.4, P(up | down) = 0.6, gamma = 4.
    # Solved numerically: the three fractions maximize two-year expected utility jointly.
    R2 = np.array([up, dn])

    def eu2(z):
        x1_, xa_, xb_ = z
        total = 0.0
        for i, p_up in ((0, 0.4), (1, 0.6)):
            w1 = 1 + r + x1_ * (R2[i] - r)
            x2 = xa_ if i == 0 else xb_
            w2 = w1 * (1 + r + x2 * (R2 - r))
            total += 0.5 * (p_up * w2[0] ** -3 + (1 - p_up) * w2[1] ** -3) / -3
        return total

    zopt = optimize.minimize(lambda z: -eu2(z), np.array([0.4, 0.2, 0.6]), method="Nelder-Mead",
                             options={"xatol": 1e-12, "fatol": 1e-16, "maxiter": 20000}).x
    x_iid = best(1.0, 4)[0]

    def ce(z):
        return (-3 * eu2(z)) ** (-1 / 3)

    return {
        "Mean reversion, second-year fraction after an up year:": zopt[1],
        "Mean reversion, second-year fraction after a down year:": zopt[2],
        "Mean reversion, first-year fraction:": zopt[0],
        "Mean reversion, hedging demand:": zopt[0] - x_iid,
        "Mean reversion, two-year CE wealth, optimal policy:": ce(zopt),
        "Mean reversion, two-year CE wealth, constant one-period fraction:": ce([x_iid] * 3),
        "Mean reversion, loss of the constant fraction, points:": (ce(zopt) - ce([x_iid] * 3)) * 100,
        "Mean reversion, loss left after adapting only in year two, points:": (ce(zopt) - ce([x_iid, zopt[1], zopt[2]])) * 100,
        "Mean reversion, first-order autocorrelation of annual returns:": (lambda c: c[0, 1] / np.sqrt(c[0, 0] * c[1, 1]))(
            np.cov(np.array([up, up, dn, dn]), np.array([up, dn, up, dn]), aweights=np.array([0.2, 0.3, 0.3, 0.2]))),
        "Standard error of an autocorrelation from 50 independent annual returns:": 1 / np.sqrt(50),
        "Gamma 2 Merton fraction:": 0.06 / (2 * 0.04),
        "Gamma 8 Merton fraction:": 0.06 / (8 * 0.04),
        "Gamma 4 certainty-equivalent rate percent:": (0.03 + 0.09 / 8) * 100,
        "Gamma 4 three-asset risky total:": f.sum(),
        "Gamma 2 one-period binomial fraction:": best(1.0, 2)[0],
        "Gamma 4 one-period binomial fraction:": best(1.0, 4)[0],
        "Gamma 8 one-period binomial fraction:": best(1.0, 8)[0],
        "Two-period first-period fraction:": x1,
        "Second-period fraction after up:": xu,
        "Second-period fraction after down:": best(1 + r + x1 * (dn - r), 4)[0],
        "Scaled value V2(W) * W^3 after up and down:": vu * wu ** 3,
        "Horizon 1 years: P(trail cash) at fraction 0.375:": p(1),
        "Horizon 25 years: P(trail cash) at fraction 0.375:": p(25),
        "Horizon 25 years: sd of excess log wealth:": 0.375 * 0.2 * 5,
        "Fraction 0.375 trade after +29%, share of wealth:": 0.375 * (0.375 - 1) * (0.29 - 0.03),
        "Fraction 1.5 trade after -11%, share of wealth:": 1.5 * 0.5 * (-0.11 - 0.03),
    }


def _independent_31_9():
    import numpy as np

    sd = np.array([0.20, 0.07, 0.15, 0.08])
    R = np.array([[1, 0.1, 0.2, 0.3], [0.1, 1, 0.3, 0.6], [0.2, 0.3, 1, 0.1], [0.3, 0.6, 0.1, 1.0]])
    rbar = R[np.triu_indices(4, 1)].mean()
    Rs = 0.7 * R + 0.3 * (np.full((4, 4), rbar) + (1 - rbar) * np.eye(4))
    S = np.outer(sd, sd) * Rs
    w0 = np.array([0.45, 0.35, 0.102, 0.098])
    pi = 2.5 * S @ np.array([0.40, 0.40, 0.10, 0.10])
    P = np.array([0.0, -1.0, 0.0, 1.0])
    mu = pi + 0.05 * S @ P * (0.01 - P @ pi) / (2 * 0.05 * P @ S @ P)
    H = 2.5 * S + 0.05 * np.eye(4)
    b = mu + 0.05 * w0

    # Exact KKT solve for a given set of fixed (capped) assets, instead of projected gradient.
    def kkt(fixed):
        free = [i for i in range(4) if i not in fixed]
        w = np.zeros(4)
        for i, val in fixed.items():
            w[i] = val
        n = len(free)
        K = np.zeros((n + 1, n + 1))
        K[:n, :n] = H[np.ix_(free, free)]
        K[:n, n] = 1.0
        K[n, :n] = 1.0
        rhs = np.append(b[free] - H[np.ix_(free, list(fixed))] @ np.array(list(fixed.values())) if fixed else b[free],
                        1.0 - sum(fixed.values()))
        sol = np.linalg.solve(K, rhs)
        w[free] = sol[:n]
        return w

    wu = kkt({})
    wc = kkt({3: 0.095})
    g = b - H @ wc
    s = S @ wc
    var = wc @ s

    # Failure case: gamma = 3.5 in the optimizer, delta = 2.5 in pi. Bordered KKT systems, solved directly.
    H3 = 3.5 * S + 0.05 * np.eye(4)
    K = np.zeros((4, 4))
    K[:3, :3] = H3[:3, :3]
    K[:3, 3] = 1.0
    K[3, :3] = 1.0
    sol = np.linalg.solve(K, np.append(b[:3] - H3[:3, 3] * 0.095, 1 - 0.095))
    w35 = np.append(sol[:3], 0.095)
    g35 = b - H3 @ w35
    # Unit test: maximize pi'w - 3.5/2 w'Sw subject to the budget only (no views, no penalty, no cap).
    K2 = np.zeros((5, 5))
    K2[:4, :4] = 3.5 * S
    K2[:4, 4] = 1.0
    K2[4, :4] = 1.0
    wt = np.linalg.solve(K2, np.append(pi, 1.0))[:4]
    gmv = np.linalg.solve(S, np.ones(4))
    gmv = gmv / gmv.sum()
    return {
        "Gamma 3.5 capped equity weight percent:": w35[0] * 100,
        "Gamma 3.5 capped SBN weight percent:": w35[1] * 100,
        "Gamma 3.5 capped gold weight percent:": w35[2] * 100,
        "Gamma 3.5 equity gradient:": g35[0],
        "Gamma 3.5 cap multiplier:": g35[3] - g35[0],
        "Four-asset GMV CB weight percent:": gmv[3] * 100,
        "No-view unit test at gamma 3.5, equity weight percent:": wt[0] * 100,
        "No-view unit test at gamma 3.5, CB weight percent:": wt[3] * 100,
        "Average correlation:": rbar,
        "Posterior CB-SBN spread percent:": (mu[3] - mu[1]) * 100,
        "Largest eigenvalue of the shrunk covariance:": np.linalg.eigvalsh(S).max(),
        "Uncapped CB weight percent:": wu[3] * 100,
        "Capped equity weight percent:": wc[0] * 100,
        "Gradients of uncapped assets:": g[2],
        "Cap multiplier:": g[3] - g[0],
        "Portfolio volatility percent:": np.sqrt(var) * 100,
        "Equity risk share percent:": wc[0] * s[0] / var * 100,
        "Turnover percent:": np.abs(wc - w0).sum() * 100,
        "Smallest weight percent:": wc.min() * 100,
        "Fall in other assets that lifts CB to 10 percent:": (1 - (0.095 / 0.10 - 0.095) / 0.905) * 100,
        "CB outperformance of the fund that lifts CB to 10 percent:": (0.10 / 0.095 - 1) * 100,
    }


EXPECTED = {
    "31.1": _independent_31_1,
    "31.2": _independent_31_2,
    "31.3": _independent_31_3,
    "31.4": _independent_31_4,
    "31.5": _independent_31_5,
    "31.6": _independent_31_6,
    "31.7": _independent_31_7,
    "31.8": _independent_31_8,
    "31.9": _independent_31_9,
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
    course = next(c for c in CATALOG if c["id"] == "portfolio-optimization")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"31.{i}" for i in range(1, 10)]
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
