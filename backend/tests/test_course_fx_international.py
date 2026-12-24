# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the fx-international lessons (40.1-40.9).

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


def _independent_40_1():
    import numpy as np

    s_bid, s_ask, v_bid, v_ask = 16000.0, 16010.0, 1.5000, 1.5004
    tau = 90 / 360
    fwd = s_bid * (1 + 0.06 * tau) / (1 + 0.04 * tau)
    x_bid, x_ask = s_bid / v_ask, s_ask / v_bid
    n, k, x = 5e6, 16200.0, 16450.0
    n_swap = 1e7
    flows = np.array([-n_swap * s_bid, n_swap * fwd])   # client's rupiah: receive near (negative = inflow here), pay far
    ndf = n * (x - k) / x
    dndf = n * (x - k)
    net_cost = n * 16480.0 - dndf
    return {
        "3-month forward USD/IDR:": fwd,
        "Forward points:": fwd - s_bid,
        "Shortcut points:": s_bid * 0.02 * tau,
        "VLD/IDR bid:": x_bid,
        "VLD/IDR ask:": x_ask,
        "Cross spread bp:": (x_ask - x_bid) / np.mean([x_ask, x_bid]) * 1e4,
        "Swap far leg IDR:": flows[1],
        "Swap cost IDR:": flows.sum(),
        "USD interest at the forward, IDR:": n_swap * 0.04 * tau * fwd,
        "Sum of leg spreads bp:": ((s_ask - s_bid) / np.mean([s_ask, s_bid]) + (v_ask - v_bid) / np.mean([v_ask, v_bid])) * 1e4,
        "NDF settlement USD:": ndf,
        "DNDF settlement IDR:": dndf,
        "Booked at contract rate USD:": n * (x - k) / k,
        "Booking error USD:": n * (x - k) / k - ndf,
        "Net cost after DNDF IDR:": net_cost,
        "Effective rate:": net_cost / n,
        "Residual vs contract IDR:": net_cost - n * k,
    }


def _independent_40_2():
    import numpy as np
    from scipy import optimize

    s, f, ru, ro, tau = 1.6160, 1.6010, 0.04, 0.005, 0.25
    p_usd, p_orn = 1 / (1 + ru * tau), 1 / (1 + ro * tau)       # discount factors
    f_cip = s * p_usd / p_orn
    b = optimize.brentq(lambda x: s * (1 + (ro + x) * tau) / (1 + ru * tau) - f, -0.05, 0.05, xtol=1e-15)
    syn = ((s / f) / p_orn - 1) / tau
    legs = np.array([-1e8 / p_usd, 1e8 * s / p_orn / f])        # repay loan, receive forward dollars
    breakeven = optimize.brentq(lambda x: -x / p_usd / (1 + (ro + x) * tau) * 1 - 0.03 * 0.12, -0.05, 0.0, xtol=1e-15)
    return {
        "CIP forward:": f_cip,
        "Market minus CIP pips:": (f - f_cip) * 1e4,
        "Implied basis bp:": b * 1e4,
        "Synthetic dollar rate percent:": syn * 100,
        "Synthetic minus direct bp:": (syn - ru) * 1e4,
        "Dollars from forward sale:": legs[1],
        "Gross gain USD:": legs.sum(),
        "Gain at 4.30 percent USD:": legs[1] - 1e8 * (1 + 0.043 * tau),
        "Capital charge USD:": 1e8 * 0.03 * 0.12 * tau,
        "Gain after charge USD:": legs.sum() - 1e8 * 0.03 * 0.12 * tau,
        "All-in variant: gain plus saved interest USD:": legs.sum() + 3e6 * ru * tau,
        "Break-even basis bp:": breakeven * 1e4,
    }


def _independent_40_3():
    import numpy as np
    from scipy import stats

    fx = np.array([0.012, -0.018, 0.021, 0.006, -0.011, 0.015, 0.019, -0.008, 0.009, 0.014, 0.004, -0.09])
    x = fx + 0.055 / 12
    calm, full = x[:11], x
    ann = lambda r: (12 * r.mean(), np.sqrt(12) * r.std(ddof=1))
    cm, cv = ann(calm)
    fm, fv = ann(full)
    wealth = np.cumprod(1 + full)
    dd = (wealth / np.maximum.accumulate(wealth) - 1).min()
    fit = stats.linregress([-0.02, -0.01, 0, 0.01, 0.02, 0.03], [0.022, -0.004, 0.010, -0.013, -0.006, -0.021])
    z = (full[11] - calm.mean()) / calm.std(ddof=1)
    var99 = stats.norm.ppf(0.99) * calm.std(ddof=1) - calm.mean()
    return {
        "Monthly carry percent:": 0.055 / 12 * 100,
        "Calm over full volatility:": calm.std(ddof=1) / full.std(ddof=1),
        "Calm annual mean percent:": cm * 100,
        "Calm annual volatility percent:": cv * 100,
        "Calm Sharpe ratio:": cm / cv,
        "Calm compounded return percent:": (np.prod(1 + calm) - 1) * 100,
        "Full annual mean percent:": fm * 100,
        "Full annual volatility percent:": fv * 100,
        "Full Sharpe ratio:": fm / fv,
        "Full skewness g1:": stats.skew(full),
        "Full compounded return percent:": (wealth[-1] - 1) * 100,
        "Full max drawdown percent:": -dd * 100,
        "Crash z-score vs calm months:": z,
        "Calm 99 percent VaR percent:": var99 * 100,
        "Fama slope:": fit.slope,
        "Slope standard error:": fit.stderr,
        "t against slope 1:": (fit.slope - 1) / fit.stderr,
    }


def _independent_40_4():
    import numpy as np
    from scipy import stats

    q = 16000 * 100 / 1_200_000
    x = np.log(q)
    rho = 0.985
    hl = np.log(0.5) / np.log(rho)
    k = np.arange(1, 13)
    path = x * rho ** k                                 # expected deviation month by month
    closure = x - path[-1]
    ds = -closure + 0.01
    ratio = closure / 0.08
    se = np.sqrt((1 - rho ** 2) / 360)
    return {
        "Real exchange rate q:": q,
        "Log real gap:": x,
        "Half-life months:": hl,
        "Half-life years:": hl / 12,
        "Expected one-year correction:": closure,
        "Expected log change in USD/IDR:": ds,
        "Spot implied by the expected log change:": 16000 * np.exp(ds),
        "PPP rate IDR per USD:": 1_200_000 / 100,
        "Correction over volatility:": ratio,
        "Probability of an adverse move:": stats.norm.cdf(-ratio),
        "AR(1) twelve-month forecast sd:": 0.08 / np.sqrt(12) * np.sqrt(np.sum(rho ** (2 * np.arange(12)))),
        "Probability of an adverse move, AR(1) sd:": stats.norm.cdf(-closure / (0.08 / np.sqrt(12) * np.sqrt(np.sum(rho ** (2 * np.arange(12)))))),
        "Half-life at 0.995, months:": np.log(0.5) / np.log(0.995),
        "One-year correction at 0.995:": x * (1 - 0.995 ** 12),
        "Expected DF t-statistic:": (rho - 1) / se,
        "Months needed to reach -2.86:": (2.86 / (1 - rho)) ** 2 * (1 - rho ** 2),
    }


def _independent_40_5():
    import numpy as np
    from scipy import optimize, stats

    N = stats.norm.cdf
    S, rd, rf, T = 16000.0, 0.06, 0.04, 0.5

    def d12(k, v):
        d1 = (np.log(S / k) + (rd - rf + v * v / 2) * T) / (v * np.sqrt(T))
        return d1, d1 - v * np.sqrt(T)

    def call(k, v):
        d1, d2 = d12(k, v)
        return S * np.exp(-rf * T) * N(d1) - k * np.exp(-rd * T) * N(d2)

    d1, d2 = d12(16000.0, 0.10)
    c = call(16000.0, 0.10)
    put = c - (S * np.exp(-rf * T) - 16000.0 * np.exp(-rd * T))
    F = S * np.exp((rd - rf) * T)
    deltas = {
        "spot": lambda k: np.exp(-rf * T) * N(d12(k, 0.115)[0]),
        "fwd": lambda k: N(d12(k, 0.115)[0]),
        "pa": lambda k: k / S * np.exp(-rd * T) * N(d12(k, 0.115)[1]),
    }
    ks = {name: optimize.brentq(lambda k: f(k) - 0.25, 16000.0, 25000.0, xtol=1e-10) for name, f in deltas.items()}
    kp_fwd = optimize.brentq(lambda k: N(-d12(k, 0.095)[0]) - 0.25, 8000.0, 16000.0, xtol=1e-10)
    kp_spot = optimize.brentq(lambda k: np.exp(-rf * T) * N(-d12(k, 0.095)[0]) - 0.25, 8000.0, 16000.0, xtol=1e-10)
    kp_pa = optimize.brentq(lambda k: k / S * np.exp(-rd * T) * N(-d12(k, 0.095)[1]) - 0.25, 8000.0, 16000.0, xtol=1e-10)
    return {
        "Call premium IDR per USD:": c,
        "Premium on USD 10 million, USD thousand:": c * 1e7 / S / 1e3,
        "Premium gap on USD 10 million, IDR million:": (call(ks["pa"], 0.115) - call(ks["fwd"], 0.115)) * 10,
        "Put premium IDR per USD:": put,
        "Spot delta:": np.exp(-rf * T) * N(d1),
        "Forward delta:": N(d1),
        "Premium-adjusted spot delta:": np.exp(-rd * T) * N(d2),
        "Premium-adjusted forward delta:": 16000.0 / F * N(d2),
        "DNS strike, unadjusted:": F * np.exp(0.005 * T),
        "DNS strike, premium-adjusted:": F * np.exp(-0.005 * T),
        "25-delta call vol percent:": (0.10 + 0.005 + 0.01) * 100,
        "25-delta put vol percent:": (0.10 + 0.005 - 0.01) * 100,
        "Put strike, forward delta:": kp_fwd,
        "Forward minus premium-adjusted call strike:": ks["fwd"] - ks["pa"],
        "Call strike, spot delta:": ks["spot"],
        "Put strike, spot delta:": kp_spot,
        "Call strike, forward delta:": ks["fwd"],
        "Call strike, premium-adjusted:": ks["pa"],
        "Put strike, premium-adjusted:": kp_pa,
        "Premium gap IDR per USD:": call(ks["pa"], 0.115) - call(ks["fwd"], 0.115),
        "Spot minus premium-adjusted call strike:": ks["spot"] - ks["pa"],
        "Value gap, premium-adjusted vs spot strike, IDR per USD:": call(ks["pa"], 0.115) - call(ks["spot"], 0.115),
        "Call struck at 18400 with 3 percent volatility:": max(0.0, call(18400.0, 0.03)),
        "Value of a 2 percent chance of a 20 percent devaluation:": 0.02 * 800.0 * np.exp(-rd * T),
    }


def _independent_40_6():
    import numpy as np

    p0, n, lam = 16000.0, 200e6, 8.0 / 1e8
    q = np.full(5, n / 5)
    fills = p0 + lam * np.cumsum(q)
    avg = fills.mean()
    fix_one = fills[-1]
    slope = np.linalg.lstsq((q / 1e8)[:, None], np.diff(np.concatenate([[p0], fills])), rcond=None)[0][0]
    return {
        "Average fill:": avg,
        "One-print fix:": fix_one,
        "Dealer gain, pre-hedge IDR:": n * (fix_one - avg),
        "Client cost over pre-trade, pre-hedge IDR:": n * (fix_one - p0),
        "Impact component IDR:": n * (avg - p0),
        "Window-average fix:": avg,
        "Client cost over pre-trade, in-window IDR:": n * (avg - p0),
        "Single-print fill and fix:": p0 + lam * n,
        "Estimated impact per USD 100 million:": slope,
    }


def _independent_40_7():
    import numpy as np

    sa, ss = 0.16, 0.08

    def vol(h, rho):
        w = np.array([1.0, 1.0 - h])                       # weights on asset and currency returns
        cov = np.array([[sa**2, rho * sa * ss], [rho * sa * ss, ss**2]])
        return float(np.sqrt(w @ cov @ w))

    h_star = 1 - 0.3 * sa / ss
    fp = 1.06 / 1.04 - 1
    return {
        "Minimum-variance hedge ratio:": h_star,
        "Volatility unhedged percent:": vol(0.0, -0.3) * 100,
        "Volatility at h* percent:": vol(h_star, -0.3) * 100,
        "Volatility fully hedged percent:": vol(1.0, -0.3) * 100,
        "One-year forward:": 16000 * (1 + fp),
        "Forward premium percent:": fp * 100,
        "Premium on the portfolio at h* percent:": h_star * fp * 100,
        "Hedge cash call IDR:": h_star * 1e7 * 1500,
        "Hedge ratio if rho = +0.3:": 1 + 0.3 * sa / ss,
        "Volatility at h = 0.4 if rho = +0.3 percent:": vol(0.4, 0.3) * 100,
        "Volatility unhedged if rho = +0.3 percent:": vol(0.0, 0.3) * 100,
    }


def _independent_40_8():
    from scipy import optimize, stats

    r0, mu, alpha, a0 = 30.0, 1.0, 6.0, 100.0
    a1, d0 = alpha * a0, a0 - r0
    shadow = lambda t: (d0 + mu * t) / a0 + a1 * mu / a0**2
    t_attack = optimize.brentq(lambda t: shadow(t) - 1.0, 0.0, 30.0)   # shadow rate reaches the peg
    var99 = stats.norm.ppf(0.99) * 0.001
    loss = 1 - 1 / 1.2
    return {
        "Naive exhaustion month:": r0 / mu,
        "Devaluation in daily standard deviations:": 0.20 / 0.001,
        "Attack month:": t_attack,
        "Reserves taken in the final attack:": a0 * 1.0 - (d0 + mu * t_attack),
        "Interest jump per month, points:": mu / a0 * 100,
        "Rate six months after the attack:": shadow(t_attack + 6),
        "Attack month if credit growth doubles:": r0 / 2.0 - alpha,
        "99 percent one-day VaR percent:": var99 * 100,
        "VaR on USD 50 million:": var99 * 5e7,
        "Fall in the dinar's dollar value percent:": loss * 100,
        "Devaluation loss USD:": loss * 5e7,
        "Loss over VaR:": loss / var99,
    }


def _independent_40_9():
    import numpy as np
    from scipy import stats

    s, f, ru, ro, tau = 1.6160, 1.6010, 0.04, 0.005, 0.25
    f_cip = s * (1 + ro * tau) / (1 + ru * tau)
    fx = np.array([0.012, -0.018, 0.021, 0.006, -0.011, 0.015, 0.019, -0.008, 0.009, 0.014, 0.004, -0.09])
    x = fx + 0.055 / 12
    sr = lambda r, c=0.0: 12 * (r.mean() - c) / (np.sqrt(12) * r.std(ddof=1))
    wealth = np.cumprod(1 + x)
    sa, sv = 0.16, 0.08
    hs = np.linspace(0.0, 1.0, 11)
    grid = lambda rho: np.sqrt(sa**2 + (1 - hs) ** 2 * sv**2 + 2 * (1 - hs) * rho * sa * sv)
    neg = grid(-0.3)
    return {
        "CIP forward:": f_cip,
        "Implied basis bp:": (((f / s) * (1 + ru * tau) - 1) / tau - ro) * 1e4,
        "Parity overstatement on USD 100 million, ORN:": (f_cip - f) * 1e8,
        "Calm Sharpe ratio:": sr(x[:11]),
        "Full Sharpe ratio:": sr(x),
        "Full skewness g1:": stats.skew(x),
        "Full max drawdown percent:": -(wealth / np.maximum.accumulate(wealth) - 1).min() * 100,
        "Full mean after costs percent:": (x.mean() - 0.0003) * 1200,
        "Full Sharpe after costs:": sr(x, 0.0003),
        "Best grid h, rho -0.3:": hs[neg.argmin()],
        "Best grid volatility, rho -0.3 percent:": neg.min() * 100,
        "Volatility of h = 0.4 if rho = +0.3 percent:": grid(0.3)[4] * 100,
        "Cash call at h = 0.4, IDR:": 0.4 * 1e7 * 1500,
    }


EXPECTED = {
    "40.1": _independent_40_1,
    "40.2": _independent_40_2,
    "40.3": _independent_40_3,
    "40.4": _independent_40_4,
    "40.5": _independent_40_5,
    "40.6": _independent_40_6,
    "40.7": _independent_40_7,
    "40.8": _independent_40_8,
    "40.9": _independent_40_9,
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
    course = next(c for c in CATALOG if c["id"] == "fx-international")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"40.{i}" for i in range(1, 10)]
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
