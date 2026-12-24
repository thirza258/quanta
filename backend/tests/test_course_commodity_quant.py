# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the commodity-quant lessons (41.1-41.9).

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


def _independent_41_1():
    import numpy as np
    from scipy.optimize import brentq

    S, r, u, y = 80.0, 0.05, 0.03, 0.04
    T = np.array([1 / 12, 0.25, 0.5, 1.0])
    curve = S * np.exp((r + u - y) * T)
    full = S * np.exp((r + u) * T)
    profit = 86.0 - S * np.exp((r + u) * 0.5)
    u_star = brentq(lambda s: S * np.exp((r + s) * 0.5) - 86.0, 0.0, 1.0, xtol=1e-14)
    y_star = brentq(lambda c: S * np.exp((r + u - c) * 0.5) - 80.5, -1.0, 1.0, xtol=1e-14)
    pv_fees = 0.20 * np.exp(-r * np.arange(6) / 12).sum()
    tight = S * np.exp((r + 0.20) * 0.5)
    return {
        "Futures 1m:": curve[0],
        "Futures 3m:": curve[1],
        "Futures 6m:": curve[2],
        "Futures 12m:": curve[3],
        "Full carry 6m:": full[2],
        "Full carry 12m:": full[3],
        "Profit at delivery per barrel:": profit,
        "Profit in present value per barrel:": profit * np.exp(-r * 0.5),
        "Breakeven storage rate percent:": u_star * 100,
        "Idle holder gain at delivery:": full[2] - 80.5,
        "Refiner gain at delivery:": curve[2] - 80.5,
        "Threshold convenience yield percent:": y_star * 100,
        "Present value of six monthly fees:": pv_fees,
        "Cash-fee full-carry bound 6m:": (S + pv_fees) * np.exp(r * 0.5),
        "Trade result at delivery per barrel:": 86.0 - tight,
        "Trade result on 500,000 barrels (USD million):": (86.0 - tight) * 0.5,
    }


def _independent_41_2():
    import numpy as np

    S, r, u = 80.0, 0.05, 0.03
    x = np.array([20.0, 25.0, 30.0, 35.0, 40.0, 45.0])
    y = np.array([0.13, 0.09, 0.06, 0.035, 0.02, 0.01])
    X = np.column_stack([np.ones_like(x), x])
    (b0, b1), *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - (b0 + b1 * x)
    (a0, a1), *_ = np.linalg.lstsq(X, np.log(y), rcond=None)
    ssr_log = float(((y - np.exp(a0 + a1 * x)) ** 2).sum())
    r2 = 1 - (resid ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return {
        "Implied y at quote 76 percent:": (r + u - np.log(76 / S)) * 100,
        "Implied y at quote 92 percent:": (r + u - np.log(92 / S)) * 100,
        "Full carry 12m:": S * np.exp(r + u),
        "Smallest storage cost for quote 92 percent:": (np.log(92 / S) - r) * 100,
        "Slope per day:": b1,
        "Intercept:": b0,
        "Residual at 20 days:": resid[0],
        "Residual at 40 days:": resid[4],
        "Residual at 45 days:": resid[5],
        "R squared:": r2,
        "Sum of squared residuals, linear:": (resid ** 2).sum(),
        "Log-linear scale:": np.exp(a0),
        "Log-linear decay per day:": -a1,
        "Sum of squared residuals, log-linear:": ssr_log,
        "Implied y at quote 76 with 6 percent storage:": (r + 0.06 - np.log(76 / S)) * 100,
        "Shift in 3-month implied y for a 1 percent spot error, points:": np.log(1.01) / 0.25 * 100,
        "Linear prediction at 60 days percent:": (b0 + b1 * 60) * 100,
        "Log-linear prediction at 60 days percent:": np.exp(a0 + a1 * 60) * 100,
    }


def _independent_41_3():
    import numpy as np

    c, r = 0.01, 0.05
    month = np.full(12, 80.0 / 80.8 - 1.0)
    gross = np.prod(1 + month)
    roll = -np.sum(np.log(np.full(12, 1.0 + c)))
    rf = np.expm1(r / 12)
    monthly_reset = np.prod(1 + month + rf)
    cont = np.expm1(roll + r)
    back = np.prod(np.full(12, 1.0 + c))
    return {
        "One-month futures return percent:": month[0] * 100,
        "Twelve-month futures price return percent:": (gross - 1) * 100,
        "Log roll term percent:": roll * 100,
        "Barrels in the first contract:": 1e7 / 80.8,
        "Barrels in the thirteenth contract:": 1e7 * gross / 80.8,
        "Monthly collateral return percent:": rf * 100,
        "Total, monthly reset percent:": (monthly_reset - 1) * 100,
        "Total, continuous reset percent:": cont * 100,
        "Shortcut sum percent:": (gross - 1 + r) * 100,
        "Log interaction term, points:": (np.log(monthly_reset) - (roll + r)) * 100,
        "Twelve-month return in backwardation percent:": (back - 1) * 100,
        "Return, spot up 20 percent:": (1.2 * gross - 1) * 100,
        "Log return, spot up 20 percent:": (np.log(1.2) + roll) * 100,
        "Return, backwardation and spot down 20 percent:": (0.8 * back - 1) * 100,
    }


def _independent_41_4():
    import numpy as np
    from scipy import integrate, stats

    def exchange_by_conditioning(F1, F2, s1, s2, rho, T, r):
        # Condition on the driver of F1; the conditional payoff is a Black put on F2 with strike F1(T).
        def integrand(z):
            a = F1 * np.exp(-0.5 * s1 * s1 * T + s1 * np.sqrt(T) * z)
            sc = s2 * np.sqrt(T) * np.sqrt(1 - rho * rho)
            m = F2 * np.exp(-0.5 * s2 * s2 * T + s2 * np.sqrt(T) * rho * z + 0.5 * sc * sc)
            d1 = (np.log(m / a) + 0.5 * sc * sc) / sc
            put = a * stats.norm.cdf(-(d1 - sc)) - m * stats.norm.cdf(-d1)
            return put * stats.norm.pdf(z)
        return np.exp(-r * T) * integrate.quad(integrand, -12, 12, epsabs=1e-12, epsrel=1e-12)[0]

    f1 = 80 * np.exp(0.04 / 12)
    f2 = 80 * np.exp(0.08 / 12)
    hi = exchange_by_conditioning(100.0, 80.0, 0.30, 0.35, 0.8, 0.5, 0.05)
    lo = exchange_by_conditioning(100.0, 80.0, 0.30, 0.35, 0.3, 0.5, 0.05)
    intrinsic = np.exp(-0.025) * 20
    return {
        "Calendar spread near minus far:": f1 - f2,
        "Widest contango with 3 percent storage:": f1 - f1 * np.exp(0.08 / 12),
        "Widest contango with 20 percent storage:": f1 - f1 * np.exp(0.25 / 12),
        "3-2-1 crack per barrel:": (2 * 2.40 * 42 + 2.60 * 42 - 3 * 80) / 3,
        "Spread volatility, rho 0.8, percent:": np.sqrt(0.09 + 0.1225 - 2 * 0.8 * 0.105) * 100,
        "Exchange option, rho 0.8:": hi,
        "Exchange option, rho 0.3:": lo,
        "Spread volatility, rho 0.3, percent:": np.sqrt(0.09 + 0.1225 - 2 * 0.3 * 0.105) * 100,
        "Time value, rho 0.8:": hi - intrinsic,
        "Time value, rho 0.3:": lo - intrinsic,
        "Long-spread result (USD million):": 50 * 1000 * (-51.30) / 1e6,
    }


def _independent_41_5():
    import numpy as np
    from scipy import stats

    eps = np.array([0.06, -0.03, 0.08, -0.05, 0.01, -0.07, 0.04, 0.02, -0.06, 0.05, -0.02, -0.04,
                    0.03, 0.07, -0.08, 0.00, 0.05, -0.01, -0.03, 0.06, -0.05, 0.02, -0.04, 0.01])
    t = np.arange(24)
    w = 2 * np.pi * t / 12
    y = 3 + 0.6 * np.cos(w) + 0.2 * np.sin(w) + eps
    X = np.column_stack([np.ones(24), np.cos(w), np.sin(w)])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    ssr = float(resid @ resid)
    cov = ssr / 21 * np.linalg.inv(X.T @ X)
    D = np.zeros((24, 12))
    D[t, t % 12] = 1.0
    gamma, *_ = np.linalg.lstsq(D, y, rcond=None)
    ssr_d = float(((y - D @ gamma) ** 2).sum())
    s = np.sqrt(ssr / 21)
    jan = beta[0] + beta[1]
    jul = beta[0] - beta[1]
    return {
        "Estimated level:": beta[0],
        "Estimated cosine coefficient:": beta[1],
        "Estimated sine coefficient:": beta[2],
        "Fitted amplitude:": np.hypot(beta[1], beta[2]),
        "Residual sum of squares, harmonic:": ssr,
        "Standard error of level:": np.sqrt(cov[0, 0]),
        "Standard error of each harmonic coefficient:": np.sqrt(cov[1, 1]),
        "January forecast:": jan,
        "Standard error of the fitted January value:": np.sqrt(np.array([1, 1, 0]) @ cov @ np.array([1, 1, 0])),
        "Standard error of a January forecast:": np.sqrt(ssr / 21 + np.array([1, 1, 0]) @ cov @ np.array([1, 1, 0])),
        "Error in forecast standard errors:": (2.60 - jan) / np.sqrt(ssr / 21 + np.array([1, 1, 0]) @ cov @ np.array([1, 1, 0])),
        "Residual sum of squares, dummies:": ssr_d,
        "January dummy estimate:": gamma[0],
        "F statistic, harmonic against dummies:": ((ssr - ssr_d) / 9) / (ssr_d / 12),
        "5 percent critical value of F(9, 12), from tables:": stats.f.ppf(0.95, 9, 12),
        "Full-carry January price from July:": jul * np.exp(0.04),
        "Lag-1 residual autocorrelation:": float(resid[1:] @ resid[:-1] / ssr),
        "Warm-January forecast error:": 2.60 - jan,
        "Error in residual standard deviations:": (2.60 - jan) / s,
    }


def _independent_41_6():
    import numpy as np
    from scipy import integrate, stats

    S = 80.0
    k1, a1, s = 1.2, np.log(75.0), 0.35
    d0, k, ah, s1, s2, rho, r = 0.01, 1.5, 0.06, 0.35, 0.40, 0.6, 0.05

    def one(T):
        mean = np.exp(-k1 * T) * np.log(S) + (1 - np.exp(-k1 * T)) * a1
        var = integrate.quad(lambda u: (s * np.exp(-k1 * (T - u))) ** 2, 0, T)[0]
        return np.exp(mean + 0.5 * var)

    def two(T):
        # Expectation of S_T by numerical integration of the variance of ln S_T.
        Bf = lambda tau: (1 - np.exp(-k * tau)) / k
        mean = np.log(S) + (r - 0.5 * s1 * s1) * T - (ah * T + (d0 - ah) * Bf(T))
        var = integrate.quad(lambda u: s1 ** 2 + (s2 * Bf(T - u)) ** 2 - 2 * rho * s1 * s2 * Bf(T - u), 0, T)[0]
        return np.exp(mean + 0.5 * var)

    def vol2(T):
        b = (1 - np.exp(-k * T)) / k
        return np.sqrt(s1 ** 2 + (s2 * b) ** 2 - 2 * rho * s1 * s2 * b)

    z = stats.norm.ppf(0.95)
    v1 = z * s * np.exp(-k1 * 3) * one(3.0) * 1e6 / np.sqrt(252)
    v2 = z * vol2(3.0) * two(3.0) * 1e6 / np.sqrt(252)
    return {
        "One-factor futures 3m:": one(0.25),
        "One-factor futures 1y:": one(1.0),
        "One-factor futures 3y:": one(3.0),
        "Two-factor futures 3m:": two(0.25),
        "Two-factor futures 1y:": two(1.0),
        "Two-factor futures 3y:": two(3.0),
        "One-factor volatility 3y percent:": s * np.exp(-k1 * 3) * 100,
        "Two-factor volatility 1y percent:": vol2(1.0) * 100,
        "Two-factor volatility 3y percent:": vol2(3.0) * 100,
        "Two-factor long-maturity limit percent:": vol2(60.0) * 100,
        "95 percent normal quantile used:": z,
        "One-year price gap between models percent:": (two(1.0) / one(1.0) - 1) * 100,
        "Permanent share of a spot move percent:": (1 - rho * s2 / (k * s1)) * 100,
        "One-day 95 percent VaR, two factors (USD):": v2,
    }


def _independent_41_7():
    import numpy as np
    from scipy import integrate, stats

    def payoff_value(F, K, T, r, sn, kind):
        # Integrate the payoff against the normal density of F_T = F + sn * sqrt(T) * z.
        s = sn * np.sqrt(T)
        f = (lambda z: max(F + s * z - K, 0.0)) if kind == "call" else (lambda z: max(K - F - s * z, 0.0))
        kink = (K - F) / s
        val = integrate.quad(lambda z: f(z) * stats.norm.pdf(z), -12, kink, epsabs=1e-13)[0]
        val += integrate.quad(lambda z: f(z) * stats.norm.pdf(z), kink, 12, epsabs=1e-13)[0]
        return np.exp(-r * T) * val

    def black_value(F, K, T, r, vol):
        # Integrate the call payoff against the lognormal density of F_T.
        s = vol * np.sqrt(T)
        kink = (np.log(K / F) + 0.5 * s * s) / s
        val = integrate.quad(lambda z: (F * np.exp(-0.5 * s * s + s * z) - K) * stats.norm.pdf(z), kink, 12, epsabs=1e-13)[0]
        return np.exp(-r * T) * val

    T, r = 0.25, 0.05
    c_neg = payoff_value(-5.0, 0.0, T, r, 12.0, "call")
    p_neg = payoff_value(-5.0, 0.0, T, r, 12.0, "put")
    b1 = black_value(1.0, 1.0, T, r, 0.60)
    n1 = payoff_value(1.0, 1.0, T, r, 12.0, "call")
    return {
        "Black call, F = K = 20:": black_value(20.0, 20.0, T, r, 0.60),
        "Bachelier call, F = K = 20:": payoff_value(20.0, 20.0, T, r, 12.0, "call"),
        "Black call delta at the money:": np.exp(-r * T) * stats.norm.cdf(0.15),
        "Bachelier call, F = -5, K = 0:": c_neg,
        "Bachelier put, F = -5, K = 0:": p_neg,
        "Call minus put:": c_neg - p_neg,
        "Bachelier call delta, F = -5:": np.exp(-r * T) * stats.norm.cdf(-5.0 / 6.0),
        "Bachelier probability of F below zero percent:": stats.norm.cdf(-20.0 / 6.0) * 100,
        "Black call, F = K = 1:": b1,
        "Bachelier call, F = K = 1:": n1,
        "Bachelier over Black at F = 1:": n1 / b1,
    }


def _independent_41_8():
    import numpy as np

    w = np.array([0.5, 0.3, 0.2])
    s = np.array([0.06, 0.02, 0.02])
    b = np.array([-0.10, -0.04, -0.09])
    R = (1 + s) * (1 + b) - 1
    front = np.array([80.0, 80.5, 81.0, 81.5, 82.0])
    nxt = np.array([81.0, 81.4, 82.2, 82.3, 83.2])
    D = np.array([-2, -2, -1, -1, 1, 1, 2, 2], dtype=float)
    u = np.tile([0.5, -0.5], 4)
    e = np.array([0.3, 0.3, -0.3, -0.3, -0.3, -0.3, 0.3, 0.3])
    I = D + u
    y = 2 * D + e
    short = np.linalg.lstsq(np.column_stack([np.ones(8), I]), y, rcond=None)[0]
    long = np.linalg.lstsq(np.column_stack([np.ones(8), I, D]), y, rcond=None)[0]
    return {
        "Futures return percent, crude:": R[0] * 100,
        "Futures return percent, grain:": R[2] * 100,
        "Index excess return percent:": w @ R * 100,
        "Cross term percent:": w @ (s * b) * 100,
        "Total return percent:": (w @ R + 0.05) * 100,
        "Index-level shortcut percent:": ((1 + w @ s) * (1 + w @ b) - 1 + 0.05) * 100,
        "Average roll spread:": (nxt - front).mean(),
        "Next-month barrels per 1,000, five-day roll:": (200 * front / nxt).sum(),
        "Next-month barrels per 1,000, day 5:": 1000 * front[-1] / nxt[-1],
        "Short-regression flow slope:": short[1],
        "Correlation of flows and returns:": np.corrcoef(I, y)[0, 1],
        "Long-regression flow coefficient:": abs(long[1]),
        "Long-regression demand coefficient:": long[2],
    }


def _independent_41_9():
    import numpy as np
    from scipy import integrate, stats

    S, r, u = 80.0, 0.05, 0.03
    T = np.array([0.25, 0.5, 1.0])
    F = np.array([81.5, 82.4, 82.0])
    y = r + u - np.log(F / S) / T
    yf = np.diff(y * T) / np.diff(T)
    c = np.linalg.lstsq(T[:, None], np.log(F / S), rcond=None)[0][0]
    m_ret = 1.05 ** (1 / 12) / 1.01 - 1
    reset = np.prod(np.full(12, 1 + m_ret + np.expm1(r / 12)))

    def bach_put(Fv, K, sn, Tm=0.25):
        s = sn * np.sqrt(Tm)
        val = integrate.quad(lambda z: max(K - Fv - s * z, 0.0) * stats.norm.pdf(z), -12, (K - Fv) / s, epsabs=1e-13)[0]
        return np.exp(-r * Tm) * val

    def black_put(Fv, K, vol, Tm=0.25):
        d1 = (np.log(Fv / K) + 0.5 * vol * vol * Tm) / (vol * np.sqrt(Tm))
        return np.exp(-r * Tm) * (K * stats.norm.cdf(-(d1 - vol * np.sqrt(Tm))) - Fv * stats.norm.cdf(-d1))

    return {
        "Implied y 3m percent:": y[0] * 100,
        "Implied y 6m percent:": y[1] * 100,
        "Implied y 12m percent:": y[2] * 100,
        "Forward y 3m-6m percent:": yf[0] * 100,
        "Forward y 6m-12m percent:": yf[1] * 100,
        "Best constant y percent:": (r + u - c) * 100,
        "Quote minus best constant fit 6m:": F[1] - S * np.exp(c * 0.5),
        "Futures price return, simple percent:": (1.05 / 1.01 ** 12 - 1) * 100,
        "Total return, simple percent:": np.expm1(np.log(1.05) - 12 * np.log(1.01) + r) * 100,
        "Total return, monthly reset percent:": (reset - 1) * 100,
        "Long-spread result (USD million):": 100 * 1000 * (-51.30) / 1e6,
        "Black put, F = 1, K = 20:": black_put(1.0, 20.0, 0.60),
        "Bachelier put, F = 1, K = 20:": bach_put(1.0, 20.0, 12.0),
        "Bachelier put, F = 1, K = 0:": bach_put(1.0, 0.0, 12.0),
        "Bachelier put, F = -5, K = 20:": bach_put(-5.0, 20.0, 12.0),
    }


EXPECTED = {
    "41.1": _independent_41_1,
    "41.2": _independent_41_2,
    "41.3": _independent_41_3,
    "41.4": _independent_41_4,
    "41.5": _independent_41_5,
    "41.6": _independent_41_6,
    "41.7": _independent_41_7,
    "41.8": _independent_41_8,
    "41.9": _independent_41_9,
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
    course = next(c for c in CATALOG if c["id"] == "commodity-quant")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"41.{i}" for i in range(1, 10)]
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
