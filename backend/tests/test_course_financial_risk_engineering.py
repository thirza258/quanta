# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the financial-risk-engineering lessons (39.1-39.9).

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


def _independent_39_1():
    import numpy as np
    from scipy import integrate
    from scipy.stats import norm

    def ee(v, s, t):
        sd = s * np.sqrt(t)
        return v * norm.cdf(v / sd) + sd * norm.pdf(v / sd)

    z = norm.ppf(0.95)
    years = np.array([1.0, 2.0, 3.0])
    a1 = ee(2.0, 4.0, years)
    months = np.arange(1, 37) / 12.0
    integral = integrate.quad(lambda u: ee(2.0, 4.0, u), 1e-12, 3.0)[0] / 3.0
    effective = np.maximum.accumulate(ee(2.0, 4.0, months[:12])).mean()
    s_net = np.sqrt(np.array([4.0, 3.0]) @ np.array([[1.0, -0.6], [-0.6, 1.0]]) @ np.array([4.0, 3.0]))
    gross = a1 + ee(-1.5, 3.0, years)
    net = ee(0.5, s_net, years)
    amort = (3.0 - years) / 3.0 * a1
    return {
        "A1 EE year 1:": a1[0],
        "A1 EE year 2:": a1[1],
        "A1 EE year 3:": a1[2],
        "A1 PFE 95 year 3:": 2.0 + z * 4.0 * np.sqrt(3.0),
        "A1 EPE, annual grid:": a1.mean(),
        "A1 EPE, monthly grid:": ee(2.0, 4.0, months).mean(),
        "A1 EPE, time integral:": integral,
        "A1 effective EPE, first year monthly:": effective,
        "Net value volatility:": s_net,
        "Gross EE year 1 (no netting):": gross[0],
        "Net EE year 1:": net[0],
        "Netting benefit year 1 percent:": (gross[0] - net[0]) / gross[0] * 100,
        "Gross EPE, annual grid:": gross.mean(),
        "Net EPE, annual grid:": net.mean(),
        "Net PFE 95 year 1:": 0.5 + z * s_net,
        "A1 amortising EPE, annual grid:": amort.mean(),
    }


def _independent_39_2():
    import numpy as np
    from scipy.stats import norm

    def ee(v, s, t):
        sd = s * np.sqrt(t)
        return v * norm.cdf(v / sd) + sd * norm.pdf(v / sd)

    def adj(v, spread, steps, other=0.0):
        t = np.arange(1, 3 * steps + 1) / steps
        pd = 1 - np.exp(-spread / 0.6 * t)
        dpd = np.diff(np.concatenate([[0.0], pd]))
        return float(np.sum(0.6 * ee(v, 4.0, t) * dpd * np.exp(-0.03 * t) * np.exp(-other / 0.6 * t)))

    c100, m100 = adj(2.0, 0.01, 1), adj(2.0, 0.01, 12)
    d200, md200 = adj(-2.0, 0.02, 1), adj(-2.0, 0.02, 12)
    d600 = adj(-2.0, 0.06, 1)
    return {
        "Hazard rate at 100 bp:": 0.01 / 0.6,
        "CVA annual grid 100 bp:": c100,
        "CVA annual grid 300 bp:": adj(2.0, 0.03, 1),
        "CVA monthly grid 100 bp:": m100,
        "CVA monthly grid 300 bp:": adj(2.0, 0.03, 12),
        "CVA quarterly grid 100 bp:": adj(2.0, 0.01, 4),
        "CVA weekly grid 100 bp:": adj(2.0, 0.01, 52),
        "Annual above monthly, CVA 100 bp percent:": (c100 / m100 - 1) * 100,
        "ENE year 1:": ee(-2.0, 4.0, 1.0),
        "ENE year 3:": ee(-2.0, 4.0, 3.0),
        "DVA annual grid own 200 bp:": d200,
        "DVA monthly grid own 200 bp:": md200,
        "Annual above monthly, DVA percent:": (d200 / md200 - 1) * 100,
        "Bilateral charge CVA minus DVA:": c100 - d200,
        "CVA with Cedar survival weight:": adj(2.0, 0.01, 1, 0.02),
        "DVA with Alder survival weight:": adj(-2.0, 0.02, 1, 0.01),
        "DVA annual grid own 600 bp:": d600,
        "DVA gain from Cedar's own widening:": d600 - d200,
        "Bilateral charge at own 600 bp:": c100 - d600,
    }


def _independent_39_3():
    import numpy as np
    from scipy.stats import norm

    def ee(v, s, t):
        sd = s * np.sqrt(t)
        return v * norm.cdf(v / sd) + sd * norm.pdf(v / sd)

    def leg(v, s, spread, steps):
        t = np.arange(1, 3 * steps + 1) / steps
        return float(spread * np.sum(ee(v, s, t) * np.exp(-0.03 * t)) / steps)

    def credit(v, spread):
        t = np.array([1.0, 2.0, 3.0])
        pd = 1 - np.exp(-spread / 0.6 * t)
        return float(0.6 * np.sum(ee(v, 4.0, t) * np.diff(np.concatenate([[0.0], pd])) * np.exp(-0.03 * t)))

    fca, fba = leg(2, 4, 0.005, 1), leg(-2, 4, 0.005, 1)
    cva, dva = credit(2.0, 0.01), credit(-2.0, 0.02)
    return {
        "FCA annual grid 50 bp:": fca,
        "FBA annual grid 50 bp:": fba,
        "FVA annual grid 50 bp:": fba - fca,
        "FVA from today's value alone:": -0.005 * 2 * np.exp(-0.03 * np.arange(1, 4)).sum(),
        "FCA monthly grid 50 bp:": leg(2, 4, 0.005, 12),
        "FBA monthly grid 50 bp:": leg(-2, 4, 0.005, 12),
        "FVA monthly grid 50 bp:": leg(-2, 4, 0.005, 12) - leg(2, 4, 0.005, 12),
        "FCA at volatility 6:": leg(2, 6, 0.005, 1),
        "FVA at volatility 6:": leg(-2, 6, 0.005, 1) - leg(2, 6, 0.005, 1),
        "DVA annual grid own 200 bp:": dva,
        "FBA at a 200 bp funding spread:": leg(-2, 4, 0.02, 1),
        "DVA as a share of that FBA:": dva / leg(-2, 4, 0.02, 1),
        "Total with DVA and FBA both:": -cva + dva + fba - fca,
        "Total keeping DVA, dropping FBA:": -cva + dva - fca,
        "Total keeping FVA, dropping DVA:": -cva + fba - fca,
        "FVA with asymmetric spreads:": leg(-2, 4, 0.001, 1) - fca,
    }


def _independent_39_4():
    import numpy as np
    from scipy import integrate
    from scipy.stats import norm

    def call0(m, s):
        return m * norm.cdf(m / s) + s * norm.pdf(m / s)

    s_m = 4.0 * np.sqrt(10 / 252)
    im = norm.ppf(0.99) * s_m
    s_u = 4.0 * np.sqrt(1 - 10 / 252)
    low = integrate.quad(lambda u: call0(u, s_m) * norm.pdf(u / s_u) / s_u, -np.inf, 0.0)[0]
    ws = np.array([0.6, -0.36])
    rho = np.array([[1.0, 0.7], [0.7, 1.0]])
    return {
        "Value volatility over the MPOR:": s_m,
        "EE at year 1 without margin:": 4.0 * norm.pdf(0.0),
        "EE with two-way daily VM:": s_m * norm.pdf(0.0),
        "Reduction from VM percent:": (1 - np.sqrt(10 / 252)) * 100,
        "EE with one-way VM at year 1:": 0.5 * s_m * norm.pdf(0.0) + low,
        "IM at 99 percent over 10 days:": im,
        "EE after VM and IM:": call0(-im, s_m),
        "EE after IM, volatility doubled:": call0(-im, 2 * s_m),
        "Recalibrated IM:": 2 * im,
        "EE with a payment of 1, VM only:": call0(1.0, s_m),
        "EE with a payment of 1, VM and IM:": call0(1.0 - im, s_m),
        "Aggregated margin, correlation 0.7:": float(np.sqrt(ws @ rho @ ws)),
        "Aggregated margin, correlation 0:": float(np.sqrt(ws @ ws)),
    }


def _independent_39_5():
    import numpy as np
    from scipy import integrate
    from scipy.stats import norm

    def call0(m, s):
        return m * norm.cdf(m / s) + s * norm.pdf(m / s)

    pd = 1 - np.exp(-0.05)
    k = norm.ppf(pd)
    h = norm.pdf(k) / pd

    def mm(rho):
        return call0(2 + 4 * rho * h, 4 * np.sqrt(1 - rho**2 * h * (h + k)))

    def exact(rho):
        f = lambda z: call0(2 - 4 * rho * z, 4 * np.sqrt(1 - rho**2)) * norm.pdf(z)
        return integrate.quad(f, -np.inf, k)[0] / pd

    ee0 = call0(2.0, 4.0)
    df = np.exp(-0.03)
    return {
        "PD by year 1:": pd,
        "Inverse Mills ratio h:": h,
        "Conditional mean, rho 0.5:": 2 + 4 * 0.5 * h,
        "Conditional SD, rho 0.5:": 4 * np.sqrt(1 - 0.25 * h * (h + k)),
        "EE unconditional:": ee0,
        "EE given default, rho 0.5, moment-matched:": mm(0.5),
        "EE given default, rho 0.5, exact:": exact(0.5),
        "Wrong-way ratio, rho 0.5:": mm(0.5) / ee0,
        "EE given default, rho -0.5, moment-matched:": mm(-0.5),
        "EE given default, rho -0.5, exact:": exact(-0.5),
        "Perfect dependence bound:": 2 + 4 * h,
        "Mean of the worst 10 percent of exposures:": 2 + 4 * norm.pdf(norm.ppf(0.9)) / 0.1,
        "Year-1 CVA term, independent:": 0.6 * pd * ee0 * df,
        "Year-1 CVA term, rho 0.5:": 0.6 * pd * mm(0.5) * df,
        "Year-1 CVA term, worst case:": 0.6 * pd * (2 + 4 * h) * df,
    }


def _independent_39_6():
    import numpy as np

    l1, l2a, l2b = 60.0, 30.0 * 0.85, 20.0 * 0.5
    a15 = max(l2b - 15 / 85 * (l1 + l2a), l2b - 15 / 60 * l1, 0.0)
    a40 = max(l2a + l2b - a15 - 2 / 3 * l1, 0.0)
    stock = l1 + l2a + l2b - a15 - a40
    rates = np.array([0.05, 0.10, 1.00])
    balances = np.array([400.0, 300.0, 70.0])
    out = float(rates @ balances)
    net = out - min(50.0, 0.75 * out)
    cum = np.cumsum([25.0, 30.0, 20.0, 15.0, 10.0])
    first_breach = int(np.argmax(cum > stock))       # index of the first day the stock is exceeded
    return {
        "Stock of HQLA:": stock,
        "Level 2 share of the stock percent:": (l2a + l2b) / stock * 100,
        "Level 2B share of the stock percent:": l2b / stock * 100,
        "Total outflows:": out,
        "Net cash outflows:": net,
        "LCR percent:": stock / net * 100,
        "Survival horizon in days:": first_breach,
        "Shortfall on day 5:": cum[-1] - stock,
        "Forced sale, loss only:": 98.0 - 8.0 / 0.10,
        "Forced sale, loss and margin to 12.5 percent:": 98.0 - 8.0 / 0.125,
    }


def _independent_39_7():
    import numpy as np
    from scipy.stats import chi2

    def reverse(a, rho, loss):
        sig = np.array([[1.0, rho], [rho, 1.0]])
        q = a @ sig @ a
        return loss * (sig @ a) / q, loss / np.sqrt(q)

    def dist(s, rho):
        sig = np.array([[1.0, rho], [rho, 1.0]])
        return float(np.sqrt(s @ np.linalg.inv(sig) @ s))

    s, d = reverse(np.array([3.0, 2.0]), 0.5, 20.0)
    s_lin, d_lin = reverse(np.array([1.0, 1.0]), 0.5, 20.0)
    s_calm, d_calm = reverse(np.array([3.0, 2.0]), -0.5, 20.0)
    x = np.round(np.arange(-7.0, 7.0001, 0.01), 2)
    y = 20.0 - x - 0.8 * x**2
    grid = np.sqrt((x**2 - x * y + y**2) / 0.75)
    i = int(np.argmin(grid))
    j = int(np.argmin(np.where(x < 0, grid, np.inf)))
    return {
        "a' Sigma a:": float(np.array([3.0, 2.0]) @ np.array([[1.0, 0.5], [0.5, 1.0]]) @ np.array([3.0, 2.0])),
        "Breaking scenario x:": s[0],
        "Breaking scenario y:": s[1],
        "Mahalanobis distance:": d,
        "Chance, base-10 logarithm:": np.log10(chi2.sf(d**2, 2)),
        "Distance of (3, 3):": dist(np.array([3.0, 3.0]), 0.5),
        "Linearized distance:": d_lin,
        "True loss at the linearized scenario:": s_lin[0] + s_lin[1] + 0.8 * s_lin[0] ** 2,
        "Grid breaking scenario y:": y[i],
        "Grid distance:": grid[i],
        "Second minimum y:": y[j],
        "Second minimum distance:": grid[j],
        "Calm-correlation distance:": d_calm,
        "Calm-correlation chance, base-10 logarithm:": np.log10(chi2.sf(d_calm**2, 2)),
        "Calm scenario's distance under correlation 0.5:": dist(s_calm, 0.5),
    }


def _independent_39_8():
    import numpy as np
    from scipy.stats import chi2, norm

    def ee(v, s, t):
        sd = s * np.sqrt(t)
        return v * norm.cdf(v / sd) + sd * norm.pdf(v / sd)

    def cva(s):
        t = np.array([1.0, 2.0, 3.0])
        pd = 1 - np.exp(-0.01 / 0.6 * t)
        return float(0.6 * np.sum(ee(2.0, s, t) * np.diff(np.concatenate([[0.0], pd])) * np.exp(-0.03 * t)))

    seq, state = [], 39
    for _ in range(400):
        state = (1103515245 * state + 12345) % 2147483648
        seq.append((state + 0.5) / 2147483648)
    u = np.array(seq).reshape(200, 2)
    z = np.sqrt(-2 * np.log(u[:, 0])) * np.cos(2 * np.pi * u[:, 1])
    exp_draws = np.maximum(2.0 + 4.0 * z, 0.0)
    se = exp_draws.std(ddof=1) / np.sqrt(200)
    closed = ee(2.0, 4.0, 1.0)
    n, x, p = 250, 27, 0.05
    lr = -2 * ((n - x) * np.log(1 - p) + x * np.log(p)) + 2 * ((n - x) * np.log(1 - x / n) + x * np.log(x / n))
    ratio = norm.ppf(0.95) / norm.ppf(1 - x / n)
    return {
        "EE year 1, closed form:": closed,
        "EE year 1, 200-draw simulation:": exp_draws.mean(),
        "Simulation standard error:": se,
        "Gap in standard errors:": (exp_draws.mean() - closed) / se,
        "EE year 1 at volatility 3:": ee(2.0, 3.0, 1.0),
        "EE year 1 at volatility 5:": ee(2.0, 5.0, 1.0),
        "CVA at volatility 3:": cva(3.0),
        "CVA at volatility 5:": cva(5.0),
        "Kupiec statistic:": lr,
        "Kupiec p-value:": chi2.sf(lr, 1),
        "Binomial z-score:": (x - n * p) / np.sqrt(n * p * (1 - p)),
        "Implied volatility understatement factor:": ratio,
        "EE year 1 with scaled volatility:": ee(2.0, 4.0 * ratio, 1.0),
        "CVA with scaled volatility:": cva(4.0 * ratio),
    }


def _independent_39_9():
    import numpy as np
    from scipy.stats import norm, truncnorm

    t = np.array([1.0, 2.0, 3.0])
    df = np.exp(-0.03 * t)

    def ee(v, s, times):
        sd = s * np.sqrt(times)
        return v * norm.cdf(v / sd) + sd * norm.pdf(v / sd)

    def credit(e, spread, times):
        pd = 1 - np.exp(-spread / 0.6 * times)
        return float(0.6 * np.sum(e * np.diff(np.concatenate([[0.0], pd])) * np.exp(-0.03 * times)))

    s_c = float(np.sqrt(np.array([5.0, 2.5]) @ np.array([[1.0, 0.3], [0.3, 1.0]]) @ np.array([5.0, 2.5])))
    book = [(0.5, np.sqrt(10.6), 0.01), (2.0, 4.0, 0.03), (0.8, s_c, 0.015)]

    def totals(volx, ds):
        cva = sum(credit(ee(v, s * volx, t), sp + ds, t) for v, s, sp in book)
        dva = sum(credit(ee(-v, s * volx, t), 0.02, t) for v, s, sp in book)
        fca = sum(0.005 * float(ee(v, s * volx, t) @ df) for v, s, sp in book)
        fba = sum(0.005 * float(ee(-v, s * volx, t) @ df) for v, s, sp in book)
        return cva, dva, fca, fba

    b = totals(1.0, 0.0)
    s = totals(1.5, 0.02)
    tm = np.arange(1, 37) / 12.0
    monthly = sum(credit(ee(v, sg, tm), sp, tm) for v, sg, sp in book)

    pd = 1 - np.exp(-0.05 * t)
    k = norm.ppf(pd)
    dpd = np.diff(np.concatenate([[0.0], pd]))

    def birch(rho):
        out, lo = 0.0, -np.inf
        for i in range(3):
            mz, vz = truncnorm.stats(lo, k[i], moments="mv")
            scale = 4.0 * np.sqrt(t[i])
            m = 2.0 - scale * rho * mz
            sd = scale * np.sqrt(rho**2 * vz + 1 - rho**2)
            out += 0.6 * (m * norm.cdf(m / sd) + sd * norm.pdf(m / sd)) * dpd[i] * df[i]
            lo = k[i]
        return float(out)

    top = norm.ppf(1 - dpd)
    bound = float(np.sum(0.6 * (2.0 + 4.0 * np.sqrt(t) * norm.pdf(top) / dpd) * dpd * df))

    seq, state = [], 39
    for _ in range(400):
        state = (1103515245 * state + 12345) % 2147483648
        seq.append((state + 0.5) / 2147483648)
    u = np.array(seq).reshape(200, 2)
    draws = np.maximum(0.8 + s_c * np.sqrt(-2 * np.log(u[:, 0])) * np.cos(2 * np.pi * u[:, 1]), 0.0)
    closed = float(ee(0.8, s_c, np.array([1.0]))[0])
    gap = (draws.mean() - closed) / (draws.std(ddof=1) / np.sqrt(200))

    s_hedge = np.sqrt(10.6 + 16.0 + 38.75)
    im0 = norm.ppf(0.99) * s_hedge * np.sqrt(10 / 252)
    call = 0.5 * im0 + 1.5 * im0
    return {
        "Base total CVA:": b[0],
        "Base total DVA:": b[1],
        "Base total FVA:": b[3] - b[2],
        "Base adjustment, DVA convention:": -b[0] + b[1] - b[2],
        "Base adjustment, FVA convention:": -b[0] + b[3] - b[2],
        "Stress total CVA:": s[0],
        "Stress total DVA:": s[1],
        "Stress total FVA:": s[3] - s[2],
        "Stress loss, DVA convention:": (-b[0] + b[1] - b[2]) - (-s[0] + s[1] - s[2]),
        "Benchmark gap in standard errors:": gap,
        "Monthly-grid total CVA:": monthly,
        "Birch CVA, rho -0.5:": birch(-0.5),
        "Birch CVA, rho 0.5:": birch(0.5),
        "Birch CVA, rho 1:": birch(1.0),
        "Birch CVA, per-date bound:": bound,
        "Forward stress distance:": float(np.sqrt(np.array([4.0, 4.0]) @ np.linalg.inv(np.array([[1.0, 0.5], [0.5, 1.0]])) @ np.array([4.0, 4.0]))),
        "Breaking distance:": 20.0 / np.sqrt(19.0),
        "IM stressed:": 1.5 * im0,
        "Margin call, IM increase plus stressed 99% ten-day VM:": call,
        "Shortfall by day 10:": call - 5.0,
    }


EXPECTED = {
    "39.1": _independent_39_1,
    "39.2": _independent_39_2,
    "39.3": _independent_39_3,
    "39.4": _independent_39_4,
    "39.5": _independent_39_5,
    "39.6": _independent_39_6,
    "39.7": _independent_39_7,
    "39.8": _independent_39_8,
    "39.9": _independent_39_9,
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
    course = next(c for c in CATALOG if c["id"] == "financial-risk-engineering")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"39.{i}" for i in range(1, 10)]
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
