# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the bayesian-quant-finance lessons (36.1-36.9).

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


def _independent_36_1():
    import numpy as np
    from scipy import integrate, stats

    n = 80
    out = {
        "Posterior mean, uniform Beta(1,1), percent:": stats.beta(1, 1 + n).mean() * 100,
        "Posterior mean, Jeffreys Beta(0.5,0.5), percent:": stats.beta(0.5, 0.5 + n).mean() * 100,
        "Posterior mean, Beta(1,49), percent:": stats.beta(1, 49 + n).mean() * 100,
        "95% upper bound, uniform, percent:": stats.beta.ppf(0.95, 1, 1 + n) * 100,
        "95% upper bound, Beta(1,49), percent:": stats.beta.ppf(0.95, 1, 49 + n) * 100,
        "95% upper bound, Jeffreys, percent:": stats.beta.ppf(0.95, 0.5, 0.5 + n) * 100,
    }
    pred = stats.betabinom(80, 1, 81)
    out["Predictive P(0 defaults in next 80):"] = pred.pmf(0)
    out["Plug-in P(0 defaults) at the posterior mean:"] = stats.binom.pmf(0, 80, 1 / 82)
    out["Predictive variance of the count:"] = pred.var()
    out["Binomial variance at the posterior mean:"] = stats.binom.var(80, 1 / 82)
    out["Prior predictive P(0 of 80), uniform prior:"] = stats.betabinom(80, 1, 1).pmf(0)
    out["Prior predictive P(0 of 80), Beta(1,49):"] = stats.betabinom(80, 1, 49).pmf(0)

    prec = 1 / 0.5 ** 2 + 36 / 4.0 ** 2
    v = 1 / prec
    m = (0.2 / 0.25 + 36 * 1.0 / 16) * v
    out["Posterior mean of mu, percent:"] = m
    out["P(mu > 0), skeptical prior:"] = stats.norm.sf(0, m, np.sqrt(v))
    out["P(mu > 0), flat prior:"] = stats.norm.sf(0, 1.0, 4.0 / 6)
    out["Predictive sd of a 120-month sum, percent:"] = np.sqrt(120 * 16 + 120 ** 2 * v)

    rho = 0.2

    from scipy.special import ndtr, ndtri

    def clean(p):
        c = ndtri(p)
        f = lambda z: ndtr(-(c - np.sqrt(rho) * z) / np.sqrt(1 - rho)) ** n * np.exp(-0.5 * z * z) / np.sqrt(2 * np.pi)
        return integrate.quad(f, -10, 10, epsabs=1e-13, limit=200)[0]

    def summary(pmax):
        # Posterior on a fine grid in p itself (the worksheet grids the threshold c).
        p = np.linspace(0.0, pmax, 2001)
        lik = np.array([1.0] + [clean(x) for x in p[1:]])
        cum = integrate.cumulative_trapezoid(lik, p, initial=0.0)
        mean = integrate.trapezoid(p * lik, p) / cum[-1]
        return mean, np.interp(0.95, cum / cum[-1], p)

    out["P(0 of 80) at p = 10%, rho = 0.2, percent:"] = clean(0.10) * 100
    m25, b25 = summary(0.25)
    m10, b10 = summary(0.10)
    out["One-factor posterior mean, prior to 25%, percent:"] = m25 * 100
    out["One-factor 95% bound, prior to 25%, percent:"] = b25 * 100
    out["One-factor posterior mean, prior to 10%, percent:"] = m10 * 100
    out["One-factor 95% bound, prior to 10%, percent:"] = b10 * 100
    return out


def _independent_36_2():
    import numpy as np
    from scipy import integrate

    modulus = 2 ** 31

    def uniforms(seed, k):
        out = np.empty(k)
        s = seed
        for i in range(k):
            s = (1103515245 * s + 12345) % modulus
            out[i] = (s + 0.5) / modulus
        return out

    def run(logpdf, x0, step, seed, n):
        u = uniforms(seed, 3 * n).reshape(n, 3)
        z = np.sqrt(-2 * np.log(u[:, 0])) * np.cos(2 * np.pi * u[:, 1])
        xs = np.empty(n)
        x, acc = x0, 0
        for t in range(n):
            y = x + step * z[t]
            if np.log(u[t, 2]) < logpdf(y) - logpdf(x):
                x, acc = y, acc + 1
            xs[t] = x
        d = xs - xs.mean()
        r1 = (d[1:] * d[:-1]).sum() / (d * d).sum()
        ess = n * (1 - r1) / (1 + r1)
        return acc / n, xs.mean(), r1, ess, xs.std() / np.sqrt(ess), (xs > 0).mean()

    out = {}
    for s in [0.1, 2.4, 25.0]:
        a, m, r1, ess, mcse, _ = run(lambda x: -0.5 * x * x, 0.0, s, 777, 500)
        out[f"Acceptance, proposal sd {s}:"] = a
        out[f"Stationary acceptance (2/pi)atan(2/s), sd {s}:"] = 2 / np.pi * np.arctan(2 / s)
        out[f"Lag-1 autocorrelation, sd {s}:"] = r1
        out[f"AR(1) effective sample size, sd {s}:"] = ess
        out[f"MCSE of the mean, sd {s}:"] = mcse

    def two_mode(x):
        return np.log(np.exp(-2 * (x + 3) ** 2) + np.exp(-2 * (x - 3) ** 2) + 1e-300)

    for s in [0.5, 6.0]:
        a, m, r1, ess, mcse, pos = run(two_mode, 3.0, s, 12345, 500)
        out[f"Two-mode acceptance, sd {s}:"] = a
        out[f"Two-mode chain mean, sd {s}:"] = m
        out[f"Two-mode share above zero, sd {s}:"] = pos
        out[f"Two-mode naive MCSE, sd {s}:"] = mcse

    y = np.array([1.2, 0.4, -0.6, 2.1, 0.9, -1.1, 1.5, 0.2, -9.8, 1.8, 0.7, 1.1])
    n = len(y)
    u = uniforms(2024, 300 * 10).reshape(300, 10)
    mu, mus, sig2s = 0.0, [], []
    for it in range(300):
        sig2 = (16.0 + ((y - mu) ** 2).sum()) / (-2 * np.log(np.prod(u[it, :8])))
        prec = 0.01 + n / sig2
        mu = (y.sum() / sig2) / prec + np.sqrt(-2 * np.log(u[it, 8])) * np.cos(2 * np.pi * u[it, 9]) / np.sqrt(prec)
        mus.append(mu)
        sig2s.append(sig2)

    def mean_mcse(x):
        x = np.array(x[50:])
        d = x - x.mean()
        r1 = (d[1:] * d[:-1]).sum() / (d * d).sum()
        return x.mean(), x.std() / np.sqrt(len(x) * (1 - r1) / (1 + r1))

    out["Gibbs posterior mean of mu:"], out["Gibbs MCSE for mu:"] = mean_mcse(mus)
    out["Gibbs posterior mean of sigma^2:"], out["Gibbs MCSE for sigma^2:"] = mean_mcse(sig2s)

    resid = lambda m: 16.0 + ((y - m) ** 2).sum()
    log_dens = lambda m: -m * m / 200 - 8.0 * np.log(resid(m))
    peak = log_dens(y.mean())
    dens = lambda m: np.exp(log_dens(m) - peak)     # normalized near 1, so quad's tolerances are meaningful
    opts = dict(points=[y.mean()], limit=400, epsabs=0)
    z = integrate.quad(dens, -30, 30, **opts)[0]
    out["Quadrature posterior mean of mu:"] = integrate.quad(lambda m: m * dens(m), -30, 30, **opts)[0] / z
    out["Quadrature posterior mean of sigma^2:"] = integrate.quad(lambda m: resid(m) / 14 * dens(m), -30, 30, **opts)[0] / z
    out["Crash month's squared deviation:"] = (-9.8 - y.mean()) ** 2
    return out


def _independent_36_3():
    import numpy as np

    sd = 0.1

    def leapfrog_powers(eps, steps):
        a = eps * eps / sd ** 2
        step = np.array([[1 - a / 2, eps], [-eps / sd ** 2 * (1 - a / 4), 1 - a / 2]])
        start = np.array([0.1, 1.0])
        h = lambda v: v[0] ** 2 / (2 * sd ** 2) + v[1] ** 2 / 2
        states = [np.linalg.matrix_power(step, k) @ start for k in range(1, steps + 1)]
        errors = np.array([h(v) - h(start) for v in states])
        return states, errors

    out = {"Stability limit 2 x sd:": 2 * sd}
    for eps in [0.05, 0.1, 0.19]:
        states, errors = leapfrog_powers(eps, 20)
        out[f"Energy error after 20 steps, step {eps}:"] = errors[-1]
        out[f"Largest energy error on the path, step {eps}:"] = np.abs(errors).max()
        out[f"Acceptance probability, step {eps}:"] = min(1.0, np.exp(-errors[-1]))
    for eps in [0.21, 0.25]:
        states, errors = leapfrog_powers(eps, 20)
        out[f"log10 of the energy error after 20 steps, step {eps}:"] = np.log10(abs(errors[-1]))
    states, errors = leapfrog_powers(0.1, 20)
    out["Energy error after 1 step, step 0.1:"] = errors[0]
    out["Position after 6 steps, step 0.1:"] = states[5][0]
    out["Momentum after 6 steps, step 0.1:"] = states[5][1]
    out["Position after 20 steps, step 0.1:"] = states[19][0]
    out["Momentum after 20 steps, step 0.1:"] = states[19][1]

    modulus = 2 ** 31

    def draws(seed, n):
        s, u = seed, np.empty(3 * n)
        for i in range(3 * n):
            s = (1103515245 * s + 12345) % modulus
            u[i] = (s + 0.5) / modulus
        return u.reshape(n, 3)

    def metropolis(logpdf, x0, step, seed, n=500):
        u = draws(seed, n)
        z = np.sqrt(-2 * np.log(u[:, 0])) * np.cos(2 * np.pi * u[:, 1])
        xs, x = np.empty(n), x0
        for t in range(n):
            y = x + step * z[t]
            if np.log(u[t, 2]) < logpdf(y) - logpdf(x):
                x = y
            xs[t] = x
        return xs

    def gelman_rubin(seqs):
        seqs = np.array(seqs)
        n = seqs.shape[1]
        w = seqs.var(axis=1, ddof=1).mean()
        b = n * seqs.mean(axis=1).var(ddof=1)
        return np.sqrt(((n - 1) / n * w + b / n) / w)

    def both(chains):
        halves = [h for c in chains for h in (c[:250], c[250:])]
        return gelman_rubin(chains), gelman_rubin(halves), np.mean(chains)

    normal = [metropolis(lambda x: -0.5 * x * x, x0, 2.4, seed) for x0, seed in zip([-3.0, -1.0, 1.0, 3.0], [1, 2, 3, 4])]
    two_mode = lambda x: np.log(np.exp(-2 * (x + 3) ** 2) + np.exp(-2 * (x - 3) ** 2) + 1e-300)
    stuck = [metropolis(two_mode, 3.0, 0.5, seed) for seed in [1, 2, 3, 4]]
    mixed = [stuck[0], stuck[1], -stuck[2], -stuck[3]]
    for name, chains in [("N(0,1) target", normal), ("two-mode, all start at 3", stuck), ("two-mode, two start at -3", mixed)]:
        classic, split, pooled = both(chains)
        out[f"Classic R-hat, {name}:"] = classic
        out[f"Split R-hat (not rank-normalized), {name}:"] = split
        out[f"Pooled mean, {name}:"] = pooled
    return out


def _independent_36_4():
    import numpy as np
    from scipy import integrate, optimize

    def model(y, s):
        y, s = np.asarray(y, float), np.asarray(s, float)

        def pieces(t):
            w = 1 / (s ** 2 + t ** 2)
            v_mu = 1 / w.sum()
            mu_hat = (w * y).sum() * v_mu
            logp = 0.5 * np.log(v_mu) - 0.5 * np.log(s ** 2 + t ** 2).sum() - 0.5 * (w * (y - mu_hat) ** 2).sum()
            vj = 1 / (1 / s ** 2 + 1 / t ** 2)
            mean = vj * (y / s ** 2 + mu_hat / t ** 2)
            var = vj + (vj / t ** 2) ** 2 * v_mu
            return logp, mean, var

        return pieces

    def posterior(y, s, upper):
        pieces = model(y, s)
        top = max(pieces(t)[0] for t in np.linspace(1e-3, upper, 2001))   # normalize before integrating
        dens = lambda t: np.exp(pieces(t)[0] - top)
        q = lambda g, b=upper: integrate.quad(g, 0, b, limit=400, epsabs=0)[0]
        z = q(dens)
        e_tau = q(lambda t: t * dens(t)) / z
        below = q(dens, min(1.0, upper)) / z
        n = len(y)
        means = np.array([q(lambda t: pieces(t)[1][j] * dens(t)) / z for j in range(n)])
        second = np.array([q(lambda t: (pieces(t)[2][j] + pieces(t)[1][j] ** 2) * dens(t)) / z for j in range(n)])
        mode = optimize.minimize_scalar(lambda t: -pieces(t)[0], bounds=(1e-6, upper), method="bounded").x
        return e_tau, mode, below, means, np.sqrt(second - means ** 2), pieces

    y = [4.8, 3.1, 1.9, 0.6, -0.4, -1.6]
    s = [3.0, 1.5, 2.5, 1.0, 2.0, 3.0]
    e_tau, mode, below, means, sds, pieces = posterior(y, s, 10.0)
    names = ["Komodo", "Banyan", "Garuda", "Merapi", "Toba", "Rinjani"]
    out = {"Posterior mean of tau:": e_tau, "Grid mode of tau:": mode, "P(tau < 1):": below}
    for j, name in enumerate(names):
        out[f"{name} raw alpha {y[j]:.1f}, partially pooled mean:"] = means[j]
        out[f"{name} posterior sd:"] = sds[j]
    out["Plug-in at the grid mode, Komodo:"] = pieces(mode)[1][0]
    out["Plug-in at the posterior mean of tau, Banyan:"] = pieces(e_tau)[1][1]
    prec = 1 / np.array(s) ** 2
    pooled = (prec * np.array(y)).sum() / prec.sum()
    out["Complete pooling (precision-weighted mean):"] = pooled
    out["Shrinkage of Komodo, share of the gap closed:"] = (4.8 - means[0]) / (4.8 - pooled)
    y7, s7 = y + [-14.0], s + [0.5]
    e10, _, _, m10, _, _ = posterior(y7, s7, 10.0)
    e30, _, _, m30, _, _ = posterior(y7, s7, 30.0)
    out["With the outlier, posterior mean of tau, grid to 10:"] = e10
    for j, name in enumerate(names):
        out[f"With the outlier, {name} mean, grid to 10:"] = m10[j]
    out["With the outlier, posterior mean of tau, grid to 30:"] = e30
    out["With the outlier, Komodo mean, grid to 30:"] = m30[0]
    prec7 = 1 / np.array(s7) ** 2
    out["With the outlier, complete pooling:"] = (prec7 * np.array(y7)).sum() / prec7.sum()
    return out


def _independent_36_5():
    import numpy as np
    from scipy import integrate, stats

    ols = np.array([3.0, 1.2, 0.8, -0.5, 0.3, -2.5])
    lam = 1.0

    def laplace_mean(y):
        wp = np.exp(-lam * y) * stats.norm.cdf(y - lam)
        wm = np.exp(lam * y) * stats.norm.cdf(-y - lam)
        return y - lam * (wp - wm) / (wp + wm)

    def horseshoe(y, tau):
        v = lambda u: 1 + tau ** 2 * np.tan(u) ** 2
        dens = lambda u: stats.norm.pdf(y, 0, np.sqrt(v(u)))
        z = integrate.quad(dens, 0, np.pi / 2, limit=200)[0]
        keep = integrate.quad(lambda u: dens(u) * (1 - 1 / v(u)), 0, np.pi / 2, limit=200)[0] / z
        return keep * y, keep, np.log(z / (np.pi / 2))

    out = {}
    lasso = np.sign(ols) * np.maximum(np.abs(ols) - lam, 0)
    for j, y in enumerate(ols):
        out[f"Ridge posterior mean (tau = 1), OLS {y}:"] = 0.5 * y
        out[f"Lasso MAP (lambda = 1), OLS {y}:"] = lasso[j]
        out[f"Laplace posterior mean (lambda = 1), OLS {y}:"] = laplace_mean(y)
        out[f"Horseshoe posterior mean (tau = 1), OLS {y}:"] = horseshoe(y, 1.0)[0]
        out[f"Horseshoe posterior mean (tau = 0.3), OLS {y}:"] = horseshoe(y, 0.3)[0]
    out["Ridge posterior sd (tau = 1):"] = np.sqrt(0.5)
    out["Horseshoe share kept, OLS 3.0 (tau = 1):"] = horseshoe(3.0, 1.0)[1]
    out["Horseshoe share kept, OLS 0.3 (tau = 1):"] = horseshoe(0.3, 1.0)[1]
    out["Horseshoe share kept, OLS 0.8 (tau = 0.3):"] = horseshoe(0.8, 0.3)[1]
    out["Large signal y = 6, Laplace mean:"] = laplace_mean(6.0)
    out["Large signal y = 6, horseshoe tau = 1:"] = horseshoe(6.0, 1.0)[0]
    out["Large signal y = 6, horseshoe tau = 0.3:"] = horseshoe(6.0, 0.3)[0]
    out["Log marginal likelihood, tau = 1:"] = sum(horseshoe(y, 1.0)[2] for y in ols)
    out["Log marginal likelihood, tau = 0.3:"] = sum(horseshoe(y, 0.3)[2] for y in ols)
    return out


def _independent_36_6():
    import numpy as np
    from scipy import integrate, stats

    y = np.array([1.2, 0.4, -0.6, 2.1, 0.9, -1.1, 1.5, 0.2, -9.8, 1.8, 0.7, 1.1])

    def posterior(data, sig):
        v = 1 / (1 / 100 + len(data) / sig ** 2)
        return v * data.sum() / sig ** 2, v

    def metrics(sig):
        m, v = posterior(y, sig)
        # lppd and p_WAIC by quadrature over mu, without the closed forms
        grid = np.linspace(m - 12 * np.sqrt(v), m + 12 * np.sqrt(v), 4001)
        w = stats.norm.pdf(grid, m, np.sqrt(v))
        w = w / integrate.trapezoid(w, grid)
        ll = stats.norm.logpdf(y[:, None], grid[None, :], sig)
        lppd_i = np.log(integrate.trapezoid(np.exp(ll) * w, grid, axis=1))
        e1 = integrate.trapezoid(ll * w, grid, axis=1)
        e2 = integrate.trapezoid(ll ** 2 * w, grid, axis=1)
        pw_i = e2 - e1 ** 2
        loo_i = []
        for i in range(len(y)):
            mi, vi = posterior(np.delete(y, i), sig)
            loo_i.append(stats.norm.logpdf(y[i], mi, np.sqrt(sig ** 2 + vi)))
        loo_i = np.array(loo_i)
        tail = lambda mu: (1 - stats.norm.sf((y.min() - mu) / sig) ** 12) * stats.norm.pdf(mu, m, np.sqrt(v))
        ppc = integrate.quad(tail, m - 12 * np.sqrt(v), m + 12 * np.sqrt(v), epsabs=0, limit=200)[0]
        return m, v, lppd_i, pw_i, loo_i, ppc

    out = {}
    pointwise = {}
    for sig in [2.0, 4.0]:
        m, v, lppd_i, pw_i, loo_i, ppc = metrics(sig)
        pointwise[sig] = loo_i
        out[f"sigma {sig}: posterior mean of mu:"] = m
        out[f"sigma {sig}: posterior variance of mu:"] = v
        out[f"sigma {sig}: lppd:"] = lppd_i.sum()
        out[f"sigma {sig}: p_WAIC:"] = pw_i.sum()
        out[f"sigma {sig}: elpd_WAIC:"] = lppd_i.sum() - pw_i.sum()
        out[f"sigma {sig}: exact elpd_LOO:"] = loo_i.sum()
        out[f"sigma {sig}: crash month p_WAIC term:"] = pw_i[8]
        out[f"sigma {sig}: crash month LOO term:"] = loo_i[8]
        out[f"sigma {sig}: PPC P(min <= -9.8):"] = ppc
    d = pointwise[4.0] - pointwise[2.0]
    out["LOO difference, sigma 4 minus sigma 2:"] = d.sum()
    out["Standard error of the difference:"] = np.sqrt(len(d) * d.var())
    out["Standard error with an n - 1 divisor:"] = np.sqrt(len(d) * d.var(ddof=1))
    out["Crash month's share of the difference:"] = d[8]
    out["Other eleven months' share:"] = d.sum() - d[8]
    return out


def _independent_36_7():
    import numpy as np

    sigma = np.array([[0.0025, 0.0006], [0.0006, 0.0016]])
    mu_hat = np.array([0.012, 0.004])
    gamma, t = 3.0, 24
    plug = np.linalg.solve(sigma, mu_hat) / gamma

    def informative(mu0, k0):
        post = (k0 * np.asarray(mu0) + t * mu_hat) / (k0 + t)
        return post, np.linalg.solve(sigma * (1 + 1 / (k0 + t)), post) / gamma

    post, w_inf = informative([0.006, 0.005], 60)
    post_bad, w_bad = informative([0.005, 0.010], 60)
    u_star = mu_hat @ np.linalg.solve(sigma, mu_hat) / (2 * gamma)

    modulus = 2 ** 31
    s = 36
    u = np.empty(4000)
    for i in range(4000):
        s = (1103515245 * s + 12345) % modulus
        u[i] = (s + 0.5) / modulus
    u = u.reshape(2000, 2)
    radius = np.sqrt(-2 * np.log(u[:, 0]))
    z = np.column_stack([radius * np.cos(2 * np.pi * u[:, 1]), radius * np.sin(2 * np.pi * u[:, 1])])
    chol = np.linalg.cholesky(sigma / t)
    means = mu_hat + z @ chol.T
    w = np.linalg.solve(sigma, means.T).T / gamma
    ce = w @ mu_hat - 0.5 * gamma * np.einsum("ij,jk,ik->i", w, sigma, w)

    diff = mu_hat - np.array([0.005, 0.010])
    dist = diff @ np.linalg.solve(sigma * (1 / 60 + 1 / t), diff)
    return {
        "Plug-in weight, fund 1:": plug[0],
        "Plug-in weight, fund 2:": plug[1],
        "Plug-in total risky weight:": plug.sum(),
        "Diffuse-prior predictive weight, fund 1:": plug[0] * t / (t + 1),
        "Posterior mean, fund 1, percent:": post[0] * 100,
        "Informative-prior weight, fund 1:": w_inf[0],
        "Informative-prior weight, fund 2:": w_inf[1],
        "Certainty equivalent of the true optimum, percent per month:": u_star * 100,
        "Expected CE of the plug-in rule, percent per month:": (u_star - 2 / (2 * gamma * t)) * 100,
        "Simulated CE of the plug-in rule, 2,000 draws, percent:": ce.mean() * 100,
        "Monte Carlo standard error, percent:": ce.std() / np.sqrt(2000) * 100,
        "Wrong-prior posterior mean, fund 2, percent:": post_bad[1] * 100,
        "Wrong-prior weight, fund 1:": w_bad[0],
        "Wrong-prior weight, fund 2:": w_bad[1],
        "Prior-data squared Mahalanobis distance (chi-square, 2 df):": dist,
        "Prior predictive tail probability:": np.exp(-dist / 2),
    }


def _independent_36_8():
    import numpy as np
    from scipy import stats

    def dlm(y, delta):
        m, c, n, s = 0.0, 1.0, 1.0, 1.0
        scores = []
        for obs in y:
            r = c / delta
            q = r + s
            scores.append(stats.t.logpdf(obs, df=n, loc=m, scale=np.sqrt(q)))
            e = obs - m
            a = r / q
            s_new = s + s / (n + 1) * (e * e / q - 1)
            m, c, n, s = m + a * e, s_new / s * (r - a * a * q), n + 1, s_new
        return np.array(scores), m, s, c

    brk = [0.5, 0.8, 0.2, 0.6, 0.4, 3.1, 2.7, 3.3, 2.9, 3.2]
    calm = [0.5, 0.8, 0.2, 0.6, 0.4, 0.9, 0.3, 0.7, 0.5, 0.6]
    out = {"First predictive (Cauchy) scale, discount 1.0:": stats.cauchy.ppf(0.75, 0, np.sqrt(2.0))}
    full, early = [], []
    for d in [1.0, 0.9, 0.7]:
        scores, m, s, c = dlm(brk, d)
        full.append(scores.sum())
        early.append(scores[:5].sum())
        out[f"Break series, discount {d}: cumulative log predictive:"] = scores.sum()
        out[f"Break series, discount {d}: log predictive of the jump month:"] = scores[5]
        out[f"Break series, discount {d}: final level estimate:"] = m
        out[f"Break series, discount {d}: final variance estimate S:"] = s
        out[f"Break series, discount {d}: next-month predictive scale:"] = np.sqrt(c / d + s)

    def probs(totals):
        w = np.exp(np.array(totals) - max(totals))
        return w / w.sum()

    p5, p10 = probs(early), probs(full)
    for k, d in enumerate([1.0, 0.9, 0.7]):
        out[f"After five months, P(discount {d}):"] = p5[k]
        out[f"After ten months, P(discount {d}):"] = p10[k]
    calm_totals = [dlm(calm, d)[0].sum() for d in [1.0, 0.9, 0.7]]
    for k, d in enumerate([1.0, 0.9, 0.7]):
        out[f"Calm series, discount {d}: cumulative log predictive:"] = calm_totals[k]
    pc = probs(calm_totals)
    out["Calm series, P(discount 1.0):"] = pc[0]
    out["Calm series, P(discount 0.7):"] = pc[2]
    return out


def _independent_36_9():
    import numpy as np
    from scipy import integrate, optimize, stats

    omega = np.array([6.0, 3.0, 5.0, 3.0, 4.0, 6.0])

    def fit(y, s, prior):
        y, s = np.asarray(y, float), np.asarray(s, float)

        def pieces(t):
            w = 1 / (s ** 2 + t ** 2)
            v_mu = 1 / w.sum()
            mu_hat = (w * y).sum() * v_mu
            logp = (0.5 * np.log(v_mu) - 0.5 * np.log(s ** 2 + t ** 2).sum()
                    - 0.5 * (w * (y - mu_hat) ** 2).sum() + np.log(prior(t)))
            vj = 1 / (1 / s ** 2 + 1 / t ** 2)
            mean = vj * (y / s ** 2 + mu_hat / t ** 2)
            c = vj / t ** 2
            return logp, mean, np.diag(vj) + np.outer(c, c) * v_mu, mu_hat, v_mu

        top = max(pieces(t)[0] for t in np.linspace(1e-3, 10, 2001))   # normalize before integrating
        dens = lambda t: np.exp(pieces(t)[0] - top)
        z = integrate.quad(dens, 0, 10, limit=400, epsabs=0)[0]
        avg = lambda g: integrate.quad_vec(lambda t: g(t) * dens(t), 0, 10, epsabs=0, epsrel=1e-10)[0] / z
        mean = avg(lambda t: pieces(t)[1])
        second = avg(lambda t: pieces(t)[2] + np.outer(pieces(t)[1], pieces(t)[1]))
        cov = second - np.outer(mean, mean)
        p_pos = avg(lambda t: stats.norm.cdf(pieces(t)[1] / np.sqrt(np.diag(pieces(t)[2]))))
        return dict(tau=avg(lambda t: t), below=integrate.quad(dens, 0, 1, epsabs=0)[0] / z, mean=mean,
                    cov=cov, p=p_pos, avg=avg, pieces=pieces)

    def capped(mean, cov, cap=0.10):
        big = np.diag(omega ** 2) + cov[:6, :6]
        res = optimize.minimize(lambda w: -(w @ mean[:6] - 0.5 * w @ big @ w), np.zeros(6),
                                jac=lambda w: -(mean[:6] - big @ w), bounds=[(0.0, cap)] * 6,
                                method="L-BFGS-B", options={"ftol": 1e-15, "gtol": 1e-12})
        return res.x

    y = [4.8, 3.1, 1.9, 0.6, -0.4, -1.6]
    s = [3.0, 1.5, 2.5, 1.0, 2.0, 3.0]
    r = fit(y, s, lambda t: 1.0)
    sd = np.sqrt(np.diag(r["cov"]))
    corr = r["cov"] / np.outer(sd, sd)
    wq = capped(r["mean"], r["cov"])
    wsep = np.clip(r["mean"] / (omega ** 2 + sd ** 2), 0.0, 0.10)
    wplug = np.clip(np.array(y) / omega ** 2, 0.0, 0.10)
    free = np.linalg.solve(np.diag(omega ** 2) + r["cov"], r["mean"])   # all positive, so no bound binds
    names = ["Komodo", "Banyan", "Garuda", "Merapi", "Toba", "Rinjani"]
    out = {"Posterior mean of tau:": r["tau"], "P(tau < 1):": r["below"],
           "Posterior correlation, Komodo and Banyan alphas:": corr[0, 1],
           "Posterior correlation, Komodo and Rinjani alphas:": corr[0, 5]}
    for j, name in enumerate(names):
        out[f"{name} pooled alpha:"] = r["mean"][j]
        out[f"{name} posterior sd:"] = sd[j]
        out[f"{name} P(alpha > 0):"] = r["p"][j]
        out[f"{name} weight, predictive, percent of NAV:"] = wq[j] * 100
        out[f"{name} weight, separable approximation, percent:"] = wsep[j] * 100
        out[f"{name} weight, plug-in, percent of NAV:"] = wplug[j] * 100
    out["Banyan weight without the cap, percent:"] = free[1] * 100
    out["Komodo weight with no cap at gamma = 3 on decimal returns, percent:"] = free[0] * 100 / 0.03
    out["Total in the six funds, predictive, percent:"] = wq.sum() * 100
    out["Total in the six funds, separable approximation, percent:"] = wsep.sum() * 100
    pieces = r["pieces"]
    out["PPC: P(replicated Komodo estimate >= 4.8):"] = r["avg"](
        lambda t: stats.norm.sf(4.8, pieces(t)[1][0], np.sqrt(pieces(t)[2][0, 0] + 9.0)))
    out["PPC: P(replicated Rinjani estimate <= -1.6):"] = r["avg"](
        lambda t: stats.norm.cdf(-1.6, pieces(t)[1][5], np.sqrt(pieces(t)[2][5, 5] + 9.0)))
    out["New member check: P(estimate <= -14 | six funds):"] = r["avg"](
        lambda t: stats.norm.cdf(-14.0, pieces(t)[3], np.sqrt(pieces(t)[4] + t * t + 0.25)))
    hc = fit(y, s, lambda t: 1 / (1 + t * t))
    out["Half-Cauchy prior: posterior mean of tau:"] = hc["tau"]
    out["Half-Cauchy prior: Komodo pooled alpha:"] = hc["mean"][0]
    out["Half-Cauchy prior: Banyan pooled alpha:"] = hc["mean"][1]
    f = fit(y + [-14.0], s + [0.5], lambda t: 1.0)
    wf = capped(f["mean"], f["cov"])
    out["With the outlier: posterior mean of tau:"] = f["tau"]
    out["With the outlier: Komodo pooled alpha:"] = f["mean"][0]
    out["With the outlier: Komodo weight, percent:"] = wf[0] * 100
    out["With the outlier: Merapi weight, percent:"] = wf[3] * 100
    out["With the outlier: total in the six funds, percent:"] = wf.sum() * 100
    return out


EXPECTED = {
    "36.1": _independent_36_1,
    "36.2": _independent_36_2,
    "36.3": _independent_36_3,
    "36.4": _independent_36_4,
    "36.5": _independent_36_5,
    "36.6": _independent_36_6,
    "36.7": _independent_36_7,
    "36.8": _independent_36_8,
    "36.9": _independent_36_9,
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
    course = next(c for c in CATALOG if c["id"] == "bayesian-quant-finance")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"36.{i}" for i in range(1, 10)]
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
