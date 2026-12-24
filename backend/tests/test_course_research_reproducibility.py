# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the research-reproducibility lessons (43.1-43.9).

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


def _independent_43_1():
    import numpy as np
    from scipy import stats

    prior_odds = 4.0
    out = {}
    for t in (2.0, 3.0):
        mbf = float(np.exp(-t ** 2 / 2))
        odds = prior_odds * mbf
        k = f"{t:.0f}"
        out[f"Minimum Bayes factor at t = {k}:"] = mbf
        out[f"Posterior odds of the null at least, t = {k}:"] = odds
        out[f"Lower bound on P(null | data) at t = {k}:"] = odds / (1 + odds)
        out[f"Two-sided p-value at t = {k}:"] = float(2 * stats.norm.sf(t))
    out["Bound over p-value at t = 2:"] = (4 * np.exp(-2) / (1 + 4 * np.exp(-2))) / (2 * stats.norm.sf(2.0))
    target = 0.05 / 0.95
    hurdle = float(np.sqrt(-2 * np.log(target / prior_odds)))
    out["Largest MBF allowed:"] = target / prior_odds
    out["t-statistic hurdle:"] = hurdle
    out["Two-sided p-value at the hurdle:"] = float(2 * stats.norm.sf(hurdle))
    annual = np.array([-4.0, 2.0, 16.0, 11.0, 14.0, 9.0])
    for s in range(3):
        x = annual[s:]
        out[f"Start {2008 + s} mean percent:"] = float(x.mean())
        out[f"Start {2008 + s} standard deviation percent:"] = float(x.std(ddof=1))
        out[f"Start {2008 + s} ratio:"] = float(x.mean() / x.std(ddof=1))
    return out


def _independent_43_2():
    import numpy as np
    from scipy import stats

    m = 2147483647

    def poly_hash(values):
        h = 0
        for v in values:
            h = (h * 257 + v + 1) % m
        return h

    def birthday(n):
        return 1 - np.exp(-n * (n - 1) / 2 / m)

    a = (0.1 + 0.2) + 0.3
    b = (0.3 + 0.2) + 0.1
    r = np.array([1.20, -0.40, 0.85, 2.10, -1.30, 0.55, 0.95, -0.20, 1.60, 0.30, -0.75, 1.10])
    t_stat = r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))

    def bootstrap(mult, inc, seed, reps):
        state, hits = seed, 0
        for _ in range(reps):
            idx = []
            for _ in range(len(r)):
                state = (mult * state + inc) % 2147483648
                idx.append(state * len(r) // 2147483648)
            if r[idx].mean() - r.mean() >= r.mean():
                hits += 1
        return (1 + hits) / (reps + 1)

    gamma = 0.5772156649015329

    def expected_max(n):
        return (1 - gamma) * stats.norm.ppf(1 - 1 / n) + gamma * stats.norm.ppf(1 - 1 / (n * np.e))

    return {
        "Toy hash, base configuration:": poly_hash([0, 20, 12, 201001, 60]),
        "Toy hash, lookback changed to 6:": poly_hash([0, 20, 6, 201001, 60]),
        "Toy hash, two fields swapped:": poly_hash([20, 0, 12, 201001, 60]),
        "Collision chance per million, 40 configurations:": birthday(40) * 1e6,
        "Collision chance, 100,000 configurations:": birthday(100000),
        "Relative gap in units of 1e-16:": abs(a - b) / max(abs(a), abs(b)) * 1e16,
        "Mean monthly return percent:": r.mean(),
        "t-statistic:": t_stat,
        "Normal one-sided p-value:": stats.norm.sf(t_stat),
        "z with the plug-in variance:": r.mean() / (r.std(ddof=0) / np.sqrt(len(r))),
        "Normal one-sided p-value, plug-in variance:": stats.norm.sf(r.mean() / (r.std(ddof=0) / np.sqrt(len(r)))),
        "Student t one-sided p-value, 11 degrees of freedom:": stats.t.sf(t_stat, 11),
        "Bootstrap p, generator A, seed 4343:": bootstrap(1103515245, 12345, 4343, 200),
        "Bootstrap p, generator A, seed 4344:": bootstrap(1103515245, 12345, 4344, 200),
        "Bootstrap p, generator B, seed 4343:": bootstrap(1664525, 1013904223, 4343, 200),
        "Monte Carlo standard error at p = 0.05:": np.sqrt(0.05 * 0.95 / 200),
        "Expected best of 44, trial sd units:": expected_max(44),
        "Expected best of 4, trial sd units:": expected_max(4),
    }


def _independent_43_3():
    import numpy as np
    from scipy import integrate, optimize, stats
    from statsmodels.stats.multitest import multipletests

    t = np.array([3.1, 2.4, 2.0, 0.7])
    p = 2 * stats.norm.sf(np.abs(t))
    holm = multipletests(p, method="holm")[1]
    bh = multipletests(p, method="fdr_bh")[1]
    tstar = np.array([
        [0.2, 0.7, 0.0, -0.3], [-2.0, -0.7, -1.1, -1.0], [-0.8, 0.3, 0.4, -0.1], [-0.6, -0.6, -1.0, -0.6],
        [-0.6, 0.0, -0.5, -0.5], [1.5, 0.6, -0.2, 0.8], [-2.1, -1.3, -0.7, -1.1], [0.0, -1.5, -0.2, -0.2],
        [-1.2, 0.5, -1.1, -1.5], [-1.8, -1.2, -1.0, -0.9], [-0.3, -0.8, 0.1, -0.9], [-1.2, 0.2, -0.3, -0.1],
        [0.6, 0.0, -0.1, 0.6], [-0.6, -0.2, -0.4, -1.1], [1.0, -0.2, 0.4, 0.4], [1.3, 0.1, 0.2, 0.4],
        [0.2, 0.7, 0.6, 0.5], [1.0, 2.2, 0.5, 1.1], [0.8, 0.6, 1.5, 0.6], [-1.0, -0.1, -2.3, -1.3]])
    order = np.argsort(-np.abs(t))
    counts = np.zeros(4)
    rw = np.zeros(4)
    running = 0.0
    for step, k in enumerate(order):
        maxes = np.abs(tstar[:, order[step:]]).max(axis=1)
        counts[k] = np.sum(maxes >= abs(t[k]))
        running = max(running, (1 + counts[k]) / 21)
        rw[k] = running
    corr = np.corrcoef(tstar.T)[np.triu_indices(4, 1)].mean()

    def crit(rho, k):
        def cdf(c):
            f = lambda w: stats.norm.pdf(w) * (stats.norm.cdf((c - np.sqrt(rho) * w) / np.sqrt(1 - rho))
                                               - stats.norm.cdf((-c - np.sqrt(rho) * w) / np.sqrt(1 - rho))) ** k
            return integrate.quad(f, -10, 10, limit=200)[0]
        return optimize.brentq(lambda c: cdf(c) - 0.95, 1.5, 4.0)

    out = {}
    for i in range(4):
        out[f"Variant {i + 1} t = {t[i]:.1f}, two-sided p:"] = p[i]
        out[f"Variant {i + 1} Holm adjusted p:"] = holm[i]
        out[f"Variant {i + 1} BH adjusted p:"] = bh[i]
        out[f"Variant {i + 1} bootstrap exceedances:"] = counts[i]
        out[f"Variant {i + 1} Romano-Wolf adjusted p:"] = rw[i]
    out["Average pairwise correlation of the variants:"] = corr
    out["Critical value, independent, 4 variants:"] = stats.norm.ppf((1 + 0.95 ** 0.25) / 2)
    out["Critical value, Bonferroni and Holm first step, 4 variants:"] = stats.norm.ppf(1 - 0.05 / 8)
    out["Critical value, correlation as estimated, 4 variants:"] = crit(corr, 4)
    out["Critical value, Bonferroni and Holm first step, 40 trials:"] = stats.norm.ppf(1 - 0.05 / 80)
    out["Critical value, correlation 0.9, 40 trials:"] = crit(0.9, 40)
    out["t-statistic implied by Sharpe 1.8 over 12 years:"] = 1.8 * np.sqrt(12)
    out["Top variant, Holm over 40 trials:"] = min(1.0, 40 * p[0])
    pt = 2 * stats.t.sf(np.abs(t), 35)
    holm_t = multipletests(pt, method="holm")[1]
    bh_t = multipletests(pt, method="fdr_bh")[1]
    for i in range(4):
        out[f"Variant {i + 1} t(35) two-sided p:"] = pt[i]
        out[f"Variant {i + 1} Holm adjusted p, t(35):"] = holm_t[i]
        out[f"Variant {i + 1} BH adjusted p, t(35):"] = bh_t[i]
    return out


def _independent_43_4():
    from itertools import combinations
    from math import comb

    import numpy as np
    from scipy import stats

    gamma = np.euler_gamma
    sr = 1.8 / np.sqrt(12)
    factor = np.sqrt(1 + 0.5 * sr + 5 / 4 * sr ** 2)

    def sr0(n, sd_annual):
        if n < 2:
            return 0.0
        sd = sd_annual / np.sqrt(12)
        return sd * ((1 - gamma) * stats.norm.ppf(1 - 1 / n) + gamma * stats.norm.ppf(1 - 1 / (n * np.e)))

    def dsr(n, sd_annual, f=factor):
        z = (sr - sr0(n, sd_annual)) * np.sqrt(143) / f
        return stats.norm.cdf(z), z

    last_pass = max(n for n in range(2, 300) if dsr(n, 0.5)[0] >= 0.95)
    blocks = np.array([[0.020, 0.018, -0.004, -0.006], [0.008, 0.009, 0.007, 0.008], [-0.003, 0.0, 0.012, 0.011]])
    logits = []
    for ins in combinations(range(4), 2):
        outs = [j for j in range(4) if j not in ins]
        winner = int(np.argmax(blocks[:, list(ins)].mean(axis=1)))
        oos = blocks[:, outs].mean(axis=1)
        rank = np.sum(oos < oos[winner]) + (np.sum(oos == oos[winner]) + 1) / 2
        omega = rank / 4
        logits.append(np.log(omega / (1 - omega)))
    out = {
        "Monthly Sharpe ratio:": sr,
        "Non-normality factor:": factor,
        "z-statistic against zero:": dsr(1, 0.5)[1],
        "Monthly trial Sharpe sd:": 0.5 / np.sqrt(12),
        "DSR, N = 40, normal returns:": dsr(40, 0.5, np.sqrt(1 + 0.5 * sr ** 2))[0],
        "Largest N with DSR at least 0.95:": last_pass,
        "DSR at that N:": dsr(last_pass, 0.5)[0],
        "DSR one trial later:": dsr(last_pass + 1, 0.5)[0],
        "PBO:": np.mean(np.array(logits) <= 1e-12),
        "CPCV splits, 6 groups, 2 test:": comb(6, 2),
        "CPCV paths, 6 groups, 2 test:": comb(6, 2) * 2 // 6,
    }
    for n in (8, 40, 200):
        out[f"Expected best annual Sharpe of {n} noise trials:"] = sr0(n, 0.5) * np.sqrt(12)
        out[f"z-statistic, N = {n}:"] = dsr(n, 0.5)[1]
        out[f"DSR, N = {n}:"] = dsr(n, 0.5)[0]
    for i, lam in enumerate(logits, 1):
        out[f"Split {i} logit:"] = lam
    for sd in (0.1, 1.0):
        out[f"Trial sd {sd:.1f}: expected best annual Sharpe:"] = sr0(40, sd) * np.sqrt(12)
        out[f"Trial sd {sd:.1f}: DSR, N = 40:"] = dsr(40, sd)[0]
    return out


def _independent_43_5():
    import numpy as np
    from scipy import stats

    dev = np.array([1.20, -0.40, 0.85, 2.10, -1.30, 0.55, 0.95, -0.20, 1.60, 0.30, -0.75, 1.10])
    val = np.array([1.20, -0.55, 0.83, 2.10, -1.75, 0.55, 0.91, -0.20, 1.38, 0.30, -1.20, 1.08])
    d = np.round((dev - val) * 100, 6)
    nonzero = d[d != 0]
    sharpe = lambda x: x.mean() / x.std(ddof=1) * np.sqrt(12)
    return {
        "Developer mean monthly return percent:": dev.mean(),
        "Validator mean monthly return percent:": val.mean(),
        "Mean difference, bp a month:": d.mean(),
        "Mean difference, percent a year:": d.mean() * 12 / 100,
        "Largest monthly difference, bp:": d.max(),
        "Developer annualized Sharpe ratio:": sharpe(dev),
        "Validator annualized Sharpe ratio:": sharpe(val),
        "Months that differ at all:": len(nonzero),
        "Months where the developer is higher:": int((nonzero > 0).sum()),
        "Two-sided sign-test p-value:": stats.binomtest(int((nonzero > 0).sum()), n=len(nonzero), p=0.5).pvalue,
        "Materiality score:": 3 + 2,
        "Months above 10 bp:": int((np.abs(d) > 10).sum()),
        "Months above 25 bp:": int((np.abs(d) > 25).sum()),
        "Months above 50 bp:": int((np.abs(d) > 50).sum()),
        "Reused file: months above 10 bp:": 0,
    }


def _independent_43_6():
    import numpy as np

    ret = {"P": 8.0, "Q": 5.0, "R": 2.0, "S": -60.0, "T": 9.0}

    def pick(values, exclude=()):
        names = [k for k in values if k not in exclude]
        top = sorted(names, key=lambda k: -values[k])[:2]
        return float(np.mean([ret[k] for k in top]))

    pit = {"P": 6.0, "Q": 9.0, "R": 7.0, "S": 8.0, "T": 5.0}
    overwritten = dict(pit, P=11.0)
    period_end = dict(pit, T=12.0)
    a = pick(pit)
    b = pick(pit, exclude=("S",))
    c = pick(overwritten, exclude=("S",))
    d = pick(period_end)
    return {
        "Point in time, full universe: holds Q and S, return percent:": a,
        "Point in time, survivors only: holds Q and R, return percent:": b,
        "Overwritten file, survivors only: holds P and Q, return percent:": c,
        "Restatement effect, points:": c - b,
        "Survivorship effect, points:": b - a,
        "Total overstatement, points:": c - a,
        "T's first-quarter figure: days from quarter end to publication:": (np.datetime64("2021-05-10") - np.datetime64("2021-03-31")).astype(int),
        "T's first-quarter figure: days published after the decision:": (np.datetime64("2021-05-10") - np.datetime64("2021-04-30")).astype(int),
        "Period-end stamps, full universe: holds T and Q, return percent:": d,
        "Overstatement from the stamps, points:": d - a,
        "Period-end stamps with restatements, full universe: holds T and P, return percent:": pick(dict(pit, T=12.0, P=11.0)),
        "Overstatement with restatements kept, points:": pick(dict(pit, T=12.0, P=11.0)) - a,
    }


def _independent_43_7():
    import numpy as np
    from scipy import stats

    claimed = np.array([2.12, 0.82, -0.88, 1.62, 0.52, 1.92, -1.28, 1.22, 0.62, 1.72, -0.68, 1.42,
                        0.32, 1.52, -1.48, 1.82, 0.42, 1.02, -1.08, 1.32, 0.22, 1.12, -1.18, 0.92])
    cost = 0.48 * 0.25
    m, sd = claimed.mean(), claimed.std(ddof=1)
    et = 0.5 * np.sqrt(5)
    z = stats.norm.ppf(0.975)
    power = stats.norm.sf(z - et) + stats.norm.cdf(-z - et)
    return {
        "Group-weighted mean percent:": (3.0 - 6.0) / 2,
        "Period-weighted mean percent:": np.average([3.0, -6.0], weights=[16, 2]),
        "Premium out of sample, percent a month:": 0.60 * 0.74,
        "Premium after publication, percent a month:": 0.60 * 0.42,
        "Cost drag, percent a year:": cost * 12,
        "Claimed mean, percent a month:": m,
        "Net mean, percent a month:": m - cost,
        "Claimed annualized Sharpe ratio:": m / sd * np.sqrt(12),
        "Net annualized Sharpe ratio:": (m - cost) / sd * np.sqrt(12),
        "Share of the claimed mean lost to costs percent:": cost / m * 100,
        "Expected t-statistic:": et,
        "Power of a two-sided 5% test:": power,
        "Share of honest replications that fail:": 1 - power,
        "Years for 80% power:": ((z + stats.norm.ppf(0.80)) / 0.5) ** 2,
        "Expected t-statistic at the claimed 1.8:": 1.8 * np.sqrt(5),
        "Power at the claimed 1.8:": stats.norm.sf(z - 1.8 * np.sqrt(5)) + stats.norm.cdf(-z - 1.8 * np.sqrt(5)),
    }


def _independent_43_8():
    import numpy as np
    from scipy import stats

    gross = np.array([0.04, -0.03, 0.02, 0.05])
    g = np.prod(1 + gross)
    n = np.prod(1 + gross - 0.0025)
    linked = (1.15 ** 3 * 1.02 ** 2) ** (1 / 5) - 1
    z = (0.02 - 0.15) / (0.10 / np.sqrt(2))
    return {
        "Sum of gross monthly returns percent:": gross.sum() * 100,
        "Linked gross return percent:": (g - 1) * 100,
        "Linked net return percent:": (n - 1) * 100,
        "Fee drag over four months, points:": (g - n) * 100,
        "Backtest cumulative, 3 years, percent:": (1.15 ** 3 - 1) * 100,
        "Live cumulative, 2 years, percent:": (1.02 ** 2 - 1) * 100,
        "Linked cumulative, 5 years, percent:": (1.15 ** 3 * 1.02 ** 2 - 1) * 100,
        "Linked annualized return percent:": linked * 100,
        "Live versus backtest z-statistic:": z,
        "One-sided probability of a live record this weak:": stats.norm.cdf(z),
    }


def _independent_43_9():
    import numpy as np
    from scipy import stats

    claimed = np.array([2.12, 0.82, -0.88, 1.62, 0.52, 1.92, -1.28, 1.22, 0.62, 1.72, -0.68, 1.42,
                        0.32, 1.52, -1.48, 1.82, 0.42, 1.02, -1.08, 1.32, 0.22, 1.12, -1.18, 0.92])
    sharpe = lambda x: x.mean() / x.std(ddof=1) * np.sqrt(12)
    b = claimed - np.where(np.arange(24) % 3 == 0, 0.20, 0.0)
    c = b - np.bincount([3, 10, 14, 20], weights=[1.0, 1.2, 1.0, 1.3], minlength=24)
    d = c - 0.12
    e = np.concatenate([[-1.4, 0.2, -0.9, 0.6, -1.1, 0.3], d])
    live = np.array([0.4, -1.3, 0.2, -0.7, 0.6, -0.5])
    sr = e.mean() / e.std(ddof=1)
    g3, g4 = stats.skew(e), stats.kurtosis(e, fisher=False)
    gamma = np.euler_gamma

    def dsr(n):
        sr0 = 0.0 if n < 2 else 0.5 / np.sqrt(12) * ((1 - gamma) * stats.norm.ppf(1 - 1 / n)
                                                       + gamma * stats.norm.ppf(1 - 1 / (n * np.e)))
        return stats.norm.cdf((sr - sr0) * np.sqrt(len(e) - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))

    def claim_dsr(n):
        cr = claimed.mean() / claimed.std(ddof=1)
        h3, h4 = stats.skew(claimed), stats.kurtosis(claimed, fisher=False)
        sr0 = 0.0 if n < 2 else 0.5 / np.sqrt(12) * ((1 - gamma) * stats.norm.ppf(1 - 1 / n)
                                                       + gamma * stats.norm.ppf(1 - 1 / (n * np.e)))
        return stats.norm.cdf((cr - sr0) * np.sqrt(len(claimed) - 1) / np.sqrt(1 - h3 * cr + (h4 - 1) / 4 * cr ** 2))

    return {
        "Claimed: annualized Sharpe ratio": sharpe(claimed),
        "(b) point-in-time scores: annualized Sharpe ratio": sharpe(b),
        "(c) delisting returns: annualized Sharpe ratio": sharpe(c),
        "(d) trading costs: annualized Sharpe ratio": sharpe(d),
        "(e) with the six dropped months, 30 months: annualized Sharpe ratio": sharpe(e),
        "Rebuilt monthly mean percent:": e.mean(),
        "Rebuilt skewness:": g3,
        "Rebuilt kurtosis:": g4,
        "(a) DSR with N = 1:": dsr(1),
        "(a) DSR with N = 40:": dsr(40),
        "(f) live 6 months: annualized Sharpe ratio": sharpe(live),
        "(f) backtest and live linked, 36 months: annualized Sharpe ratio": sharpe(np.concatenate([e, live])),
        "Undo (b) alone: annualized Sharpe ratio": sharpe(np.concatenate([[-1.4, 0.2, -0.9, 0.6, -1.1, 0.3], claimed - np.bincount([3, 10, 14, 20], weights=[1.0, 1.2, 1.0, 1.3], minlength=24) - 0.12])),
        "Undo (c) alone: annualized Sharpe ratio": sharpe(np.concatenate([[-1.4, 0.2, -0.9, 0.6, -1.1, 0.3], b - 0.12])),
        "Undo (d) alone: annualized Sharpe ratio": sharpe(np.concatenate([np.array([-1.4, 0.2, -0.9, 0.6, -1.1, 0.3]) + 0.12, c])),
        "Undo (e) alone, 24 months: annualized Sharpe ratio": sharpe(d),
        "(a) Claimed extract skewness:": stats.skew(claimed),
        "(a) Claimed extract kurtosis:": stats.kurtosis(claimed, fisher=False),
        "(a) Claimed extract PSR:": claim_dsr(1),
        "(a) Claimed extract DSR with N = 40:": claim_dsr(40),
        "(a) DSR with N = 10:": dsr(10),
        "(a) DSR with N = 100:": dsr(100),
    }


EXPECTED = {
    "43.1": _independent_43_1,
    "43.2": _independent_43_2,
    "43.3": _independent_43_3,
    "43.4": _independent_43_4,
    "43.5": _independent_43_5,
    "43.6": _independent_43_6,
    "43.7": _independent_43_7,
    "43.8": _independent_43_8,
    "43.9": _independent_43_9,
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
    course = next(c for c in CATALOG if c["id"] == "research-reproducibility")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"43.{i}" for i in range(1, 10)]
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
