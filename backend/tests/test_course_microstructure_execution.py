# ruff: noqa: E731, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the microstructure-execution lessons (29.1-29.9).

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


def _independent_29_1():
    events = [
        ("add", "B", 6000, 1500), ("add", "B", 5975, 2000), ("add", "S", 6025, 1200),
        ("add", "S", 6050, 2500), ("add", "B", 5950, 3000), ("add", "S", 6075, 1800),
        ("add", "B", 6000, 800), ("mkt", "B", None, 1700), ("cxl", "S", 6050, 1500),
        ("add", "S", 6040, 500), ("mkt", "S", None, 2000), ("add", "S", 6025, 600),
    ]
    bids, asks = {}, {}
    rejected = 0
    avg = {}
    mid7 = None
    last = None
    for n, (kind, side, price, qty) in enumerate(events, 1):
        if kind == "add":
            if price % 25 or qty % 100 or price < 5000:
                rejected += 1
                continue
            book = bids if side == "B" else asks
            book[price] = book.get(price, 0) + qty
        elif kind == "cxl":
            book = bids if side == "B" else asks
            book[price] -= qty
        else:
            book = asks if side == "B" else bids
            left, cash = qty, 0
            for p in sorted(book, reverse=(side == "S")):
                take = min(book[p], left)
                if take > 0:
                    book[p] -= take
                    left -= take
                    cash += take * p
                    last = p
            avg[n] = cash / qty
        bids = {p: q for p, q in bids.items() if q > 0}
        asks = {p: q for p, q in asks.items() if q > 0}
        if n == 7:
            mid7 = (max(bids) + min(asks)) / 2
    bb, ba = max(bids), min(asks)
    qb, qa = bids[bb], asks[ba]
    mid = (bb + ba) / 2
    db = sum(q for _, q in sorted(bids.items(), reverse=True)[:3])
    da = sum(q for _, q in sorted(asks.items())[:3])
    return {
        "Mid after event 7:": mid7,
        "Event 8 average price:": avg[8],
        "Event 11 average price:": avg[11],
        "Orders rejected:": rejected,
        "Best bid:": bb,
        "Best bid size:": qb,
        "Best ask:": ba,
        "Best ask size:": qa,
        "Spread (IDR):": ba - bb,
        "Spread (bps):": (ba - bb) / mid * 1e4,
        "Mid:": mid,
        "Last trade price:": last,
        "Bid depth, top 3 levels:": db,
        "Ask depth, top 3 levels:": da,
        "Depth imbalance, top 3 levels:": (db - da) / (db + da),
        "Top-of-book imbalance:": (qb - qa) / (qb + qa),
        "Microprice:": (ba * qb + bb * qa) / (qb + qa),
    }


def _independent_29_2():
    import numpy as np
    from scipy import integrate, stats

    N, q, A, mu, theta, c = 30, 5, 20, 1.0, 0.5, 1.0
    p1 = (mu + theta) / (mu + theta + c)
    p2 = mu / (mu + c)
    race = sum(stats.nbinom.pmf(j, N, p1) * stats.nbinom.cdf(A - 1 - j, q, p2) for j in range(A))
    H = A / c
    fixed = integrate.quad(
        lambda t: stats.gamma.pdf(t, N, scale=1 / (mu + theta)) * stats.poisson.sf(q - 1, mu * (H - t)),
        0, H, epsabs=1e-13)[0]
    per_order = float(np.sum(1.0 / (mu + np.arange(1, N + 1) * theta / N)))
    front_race = stats.nbinom.cdf(A - 1, q, p2)
    sizes = np.array([1800, 1200, 500])
    raw = 1000 * sizes / sizes.sum()
    lots = np.floor(raw / 100) * 100
    return {
        "Expected time to reach the front (s):": N / (mu + theta),
        "Expected time to fill, constant cancel rate (s):": N / (mu + theta) + q / mu,
        "Expected time to reach the front, per-order cancels (s):": per_order,
        "Expected time for the ask queue to empty (s):": H,
        "P(fill before the ask queue empties):": race,
        "P(fill within a fixed 20 s horizon):": fixed,
        "Front of queue, P(fill before the ask empties):": front_race,
        "FIFO fill for the desk's order:": 0,
        "Pro-rata raw share for the desk's order:": raw[2],
        "Pro-rata fill for the first order:": lots[0] + (1000 - lots.sum()),
        "Pro-rata fill for the desk's order:": lots[2],
    }


def _independent_29_3():
    import numpy as np

    d = np.array([-1, 1, 1, -1, -1, -1, 1, -1, 1, 1, 1, -1, 1, 1, -1, -1, -1, 1, 1, 1], dtype=float)
    p = np.array([6000, 6025, 6025, 5975, 5975, 5950, 5975, 5950, 5975, 5950,
                  5975, 5950, 5975, 5975, 5950, 5950, 5925, 5975, 5975, 6000], dtype=float)
    m = np.array([6012.5, 6012.5, 6012.5, 6000, 5987.5, 5975, 5962.5, 5962.5, 5950, 5937.5,
                  5950, 5962.5, 5950, 5962.5, 5962.5, 5962.5, 5950, 5962.5, 5962.5, 5975])
    H = 5
    eff = 2 * d * (p - m)
    real = 2 * d[:-H] * (p[:-H] - m[H:])
    imp = 2 * d[:-H] * (m[H:] - m[:-H])
    dp = np.diff(p)
    cov = np.cov(dp[1:], dp[:-1], bias=True)[0, 1]
    X = np.column_stack([np.diff(d), d[1:]])
    c, z = np.linalg.lstsq(X, dp, rcond=None)[0]
    return {
        "Average effective spread (IDR):": eff.mean(),
        "Average effective spread (bps):": (eff / m * 1e4).mean(),
        "Average effective spread, first 15 (IDR):": eff[:-H].mean(),
        "Average realized spread (IDR):": real.mean(),
        "Average price impact (IDR):": imp.mean(),
        "Impact share of effective spread:": imp.sum() / eff[:-H].sum(),
        "Roll autocovariance:": cov,
        "Roll half-spread (IDR):": np.sqrt(-cov),
        "Roll spread (IDR):": 2 * np.sqrt(-cov),
        "GH transitory half-spread c:": c,
        "GH adverse-selection component z:": z,
        "GH effective half-spread c+z:": c + z,
        "GH implied spread (IDR):": 2 * (c + z),
        "GH adverse-selection share:": z / (c + z),
    }


def _independent_29_4():
    import numpy as np

    sv, su = 120.0, 400000.0
    lam = sv / (2 * su)
    R = np.array([1.2, -0.8, 2.5, -1.6, 0.4, -3.1, 0.9, -0.5, 1.8, -1.1]) / 100
    V = np.array([42, 35, 60, 48, 30, 75, 38, 33, 52, 41], dtype=float)
    ill = np.abs(R) / V * 1e4
    imp2 = 0.7 * 0.02 * np.sqrt(0.02)
    imp8 = 0.7 * 0.02 * np.sqrt(0.08)
    snaps = [(6000, 50, 6025, 40), (6000, 65, 6025, 40), (6000, 65, 6025, 25),
             (6025, 10, 6050, 25), (6000, 70, 6050, 30)]
    ofi_sum = 0
    for (pb0, qb0, pa0, qa0), (pb, qb, pa, qa) in zip(snaps[:-1], snaps[1:]):
        ofi_sum += qb * (pb >= pb0) - qb0 * (pb <= pb0) - qa * (pa <= pa0) + qa0 * (pa >= pa0)
    x = np.array([120, -80, 40, 200, -150, 60, -20, -170], dtype=float)
    y = np.array([12.5, -12.5, 0, 25, -12.5, 12.5, 0, -25])
    slope, intercept = np.polyfit(x, y, 1)
    r2 = np.corrcoef(x, y)[0, 1] ** 2
    return {
        "Kyle lambda (IDR per share):": lam,
        "Market depth 1/lambda (shares per IDR):": 1 / lam,
        "Insider trading intensity beta (shares per IDR):": su / sv,
        "Insider expected profit (IDR):": 0.5 * sv * su,
        "Posterior sd of value (IDR):": np.sqrt(sv ** 2 / 2),
        "Kyle impact of 100,000 shares (IDR):": lam * 1e5,
        "Kyle impact of 400,000 shares (IDR):": lam * 4e5,
        "Amihud lowest day (bps per IDR bn):": ill.min(),
        "Amihud highest day (bps per IDR bn):": ill.max(),
        "Amihud ILLIQ (bps per IDR bn):": ill.mean(),
        "Interval OFI (lots):": ofi_sum,
        "OFI slope (IDR per lot):": slope,
        "OFI intercept (IDR):": intercept,
        "OFI R-squared:": r2,
    }


def _independent_29_5():
    import numpy as np

    X, N, T, S0, sigma, eps, eta, gamma = 1e6, 5, 5.0, 6000.0, 120.0, 12.5, 1e-4, 1e-5
    tau = T / N
    eta_t = eta - 0.5 * gamma * tau

    def solve(lam):
        # First-order conditions (x_{j-1} - 2x_j + x_{j+1})/tau^2 = kt2 x_j, x_0 = X, x_N = 0.
        kt2 = lam * sigma ** 2 / eta_t
        A = np.zeros((N - 1, N - 1))
        b = np.zeros(N - 1)
        for j in range(N - 1):
            A[j, j] = -2 - kt2 * tau ** 2
            if j > 0:
                A[j, j - 1] = 1
            if j < N - 2:
                A[j, j + 1] = 1
        b[0] = -X
        x = np.concatenate([[X], np.linalg.solve(A, b), [0.0]])
        n = -np.diff(x)
        E = 0.5 * gamma * X ** 2 + eps * np.abs(n).sum() + eta_t / tau * (n ** 2).sum()
        V = sigma ** 2 * tau * (x[1:] ** 2).sum()
        return x, n, E, V

    lam = 1e-9
    x, n, E, V = solve(lam)
    kappa = np.arccosh(1 + lam * sigma ** 2 * tau ** 2 / (2 * eta_t)) / tau
    x_tw, n_tw, E_tw, V_tw = solve(0.0)
    x_tiny = solve(1e-13)[0]
    x_hi, n_hi, E_hi, V_hi = solve(1e-8)
    return {
        "Corrected temporary coefficient eta tilde:": eta_t,
        "Holding after day 1 :": x[1],
        "Holding after day 2 :": x[2],
        "Holding after day 3 :": x[3],
        "Holding after day 4 :": x[4],
        "Sell on day 1 :": n[0],
        "Sell on day 5 :": n[4],
        "kappa per day:": kappa,
        "Half-life 1/kappa (days):": 1 / kappa,
        "Temporary cost (IDR million):": eta_t * (n ** 2).sum() / 1e6,
        "Optimal expected cost (IDR million):": E / 1e6,
        "Optimal expected cost (bps):": E / (X * S0) * 1e4,
        "Optimal cost SD (IDR million):": np.sqrt(V) / 1e6,
        "Optimal objective E + lambda V (IDR million):": (E + lam * V) / 1e6,
        "TWAP expected cost (IDR million):": E_tw / 1e6,
        "TWAP cost SD (IDR million):": np.sqrt(V_tw) / 1e6,
        "TWAP objective E + lambda V (IDR million):": (E_tw + lam * V_tw) / 1e6,
        "Largest holding gap to TWAP at lambda 1e-13 (shares):": np.abs(x_tiny - x_tw).max(),
        "Expected cost at lambda 1e-8 (IDR million):": E_hi / 1e6,
        "Cost SD at lambda 1e-8 (IDR million):": np.sqrt(V_hi) / 1e6,
        "Day-1 sale at lambda 1e-8:": n_hi[0],
        "Immediate sale expected cost (IDR million):": (eps * X + eta * X ** 2 / tau) / 1e6,
    }


def _independent_29_6():
    import numpy as np

    X = 60000.0
    V = np.array([90000, 70000, 50000, 60000, 80000, 150000], dtype=float)
    P = np.array([6010, 6030, 6045, 6040, 6060, 6075], dtype=float)
    fc = np.array([0.20, 0.15, 0.12, 0.13, 0.15, 0.25])
    P_d, P_a, P_end, k, fee = 5990.0, 6000.0, 6090.0, 150.0, 0.001
    vwap = P @ V / V.sum()
    pov = np.floor(0.1 / 0.9 * V / 100) * 100
    pov = np.minimum(pov, np.maximum(X - np.concatenate([[0], np.cumsum(pov)[:-1]]), 0))
    out = {"Market VWAP excluding own trades:": vwap}
    for name, q in [("TWAP", np.full(6, X / 6)), ("VWAP", X * fc), ("POV", pov)]:
        pf = P + k * q / V
        ex = q.sum()
        traded = q @ pf
        avg = traded / ex
        parts = np.array([ex * (P_a - P_d), traded - ex * P_a, (X - ex) * (P_end - P_d), fee * traded])
        out[name + " average price:"] = avg
        out[name + " slippage vs arrival (bps):"] = (avg - P_a) / P_a * 1e4
        out[name + " slippage vs VWAP (bps):"] = (avg - vwap) / vwap * 1e4
        out[name + " unfilled shares:"] = X - ex
        out[name + " highest participation:"] = (q / (V + q)).max()
        out[name + " implementation shortfall (bps):"] = parts.sum() / (X * P_d) * 1e4
        if name == "TWAP":
            incl = (P @ V + traded) / (V.sum() + ex)
            out["VWAP including TWAP's own fills:"] = incl
            out["TWAP slippage vs VWAP incl. own fills (bps):"] = (avg - incl) / incl * 1e4
        if name == "POV":
            out["POV delay cost (IDR):"] = parts[0]
            out["POV execution cost (IDR):"] = parts[1]
            out["POV opportunity cost (IDR):"] = parts[2]
            out["POV fees (IDR):"] = parts[3]
            out["POV total shortfall (IDR):"] = parts.sum()
            out["Paper minus real profit (IDR):"] = X * (P_end - P_d) - (ex * P_end - traded - parts[3])
    return out


def _independent_29_7():
    import numpy as np

    VH, VL, th, mu = 6100.0, 5900.0, 0.5, 0.3
    p_buy = np.array([mu + (1 - mu) / 2, (1 - mu) / 2])     # P(buy | V_H), P(buy | V_L)
    vals = np.array([VH, VL])

    def quotes(prior_high):
        prior = np.array([prior_high, 1 - prior_high])
        post_buy = prior * p_buy / (prior * p_buy).sum()
        post_sell = prior * (1 - p_buy) / (prior * (1 - p_buy)).sum()
        return post_buy @ vals, post_sell @ vals, post_buy[0]

    a0, b0, th1 = quotes(th)
    a1, b1, _ = quotes(th1)
    s, q, g, sig, tl, k = 6000.0, 2000.0, 1e-5, 30.0, 2.0, 0.04
    r = s - q * g * sig ** 2 * tl
    sp = g * sig ** 2 * tl + 2 / g * np.log1p(g / k)
    side = np.array([1, -1, 1, -1, 1, -1])
    size = np.array([500, 300, 800, 400, 200, 600], dtype=float)
    p = np.array([5975, 6000, 5975, 6025, 5950, 6000], dtype=float)
    m0 = np.array([5987.5, 5987.5, 5987.5, 6012.5, 5962.5, 5987.5])
    m1 = np.array([5975, 5987.5, 5962.5, 6012.5, 5962.5, 6012.5])
    m5 = np.array([5962.5, 5987.5, 5950, 6025, 5975, 6025])
    w = size / size.sum()
    mk5 = side * (m5 - p)
    return {
        "GM ask:": a0,
        "GM bid:": b0,
        "GM spread:": a0 - b0,
        "Posterior P(V_H) after a buy:": th1,
        "GM ask after a buy:": a1,
        "GM bid after a buy:": b1,
        "GM spread after a buy:": a1 - b1,
        "PIN:": 0.4 * 50 / (0.4 * 50 + 80),
        "AS reservation price:": r,
        "AS total spread:": sp,
        "AS bid:": r - sp / 2,
        "AS ask:": r + sp / 2,
        "Size-weighted spread captured at the fill:": w @ (side * (m0 - p)),
        "Size-weighted markout at +1s:": w @ (side * (m1 - p)),
        "Size-weighted markout at +5s:": w @ mk5,
        "Markout at +5s (bps of 6,000):": w @ mk5 / 6000 * 1e4,
        "Worst +5s markout per share:": mk5.min(),
    }


def _independent_29_8():
    import itertools

    import numpy as np

    X, h, mid = 10000, 0.005, 50.005
    reb = np.array([0.0020, 0.0015, -0.0005])
    Q = np.array([6000.0, 3000.0, 1500.0])
    xi = np.array([[3000, 8000, 14000], [2000, 5000, 9000], [1000, 3000, 5000]], dtype=float)
    pr = np.array([0.3, 0.4, 0.3])
    # Displayed asks as (price, size, take fee); rank by price + fee.
    levels = sorted([(50.01, 3000, 0.0030), (50.01, 2500, 0.0025), (50.01, 2000, 0.0010),
                     (50.02, 4000, 0.0030), (50.02, 3000, 0.0025), (50.02, 1000, 0.0010)],
                    key=lambda z: z[0] + z[2])

    def mkt(m):
        cost, left = 0.0, m
        for p, s, f in levels:
            t = min(s, left)
            cost += t * (p + f - mid)
            left -= t
        return cost

    def parts(alloc, lam_u):
        alloc = np.asarray(alloc, dtype=float)
        fills = (np.minimum(np.maximum(xi - Q[:, None], 0), alloc[:, None]) * pr).sum(axis=1)
        earn = ((h + reb) * fills).sum()
        pen = lam_u * (alloc - fills).sum()
        m = mkt(X - alloc.sum())
        return m - earn + pen, m, earn, pen, fills.sum()

    def brute(lam_u):                       # exhaustive search on a 500-share grid
        best = None
        for a, b, c in itertools.product(range(0, X + 1, 500), repeat=3):
            if a + b + c <= X:
                cost = parts((a, b, c), lam_u)[0]
                if best is None or cost < best[0] - 1e-12:
                    best = (cost, a, b, c)
        return best

    cost, a, b, c = brute(0.02)
    _, m, earn, pen, fsum = parts((a, b, c), 0.02)
    excess = (np.maximum(xi - Q[:, None], 0) * pr).sum(axis=1)
    prop = []
    for L in range(500, X + 1, 500):
        lb = np.floor(L * excess[1] / excess.sum() / 100) * 100
        lc = np.floor(L * excess[2] / excess.sum() / 100) * 100
        prop.append((parts((L - lb - lc, lb, lc), 0.02)[0], L))
    greedy = mkt(X)
    p_first = (np.maximum(xi - Q[:, None], 0) >= 100) @ pr
    return {
        "Greedy all-marketable cost (USD):": greedy,
        "Greedy cost (bps of mid value):": greedy / (X * mid) * 1e4,
        "Marginal cost of the first passive share on A (USD):": 0.02 - (h + reb[0] + 0.02) * p_first[0],
        "Marginal cost of the first passive share on C (USD):": 0.02 - (h + reb[2] + 0.02) * p_first[2],
        "Passive on A:": a,
        "Passive on B:": b,
        "Passive on C:": c,
        "Marketable shares:": X - a - b - c,
        "Marketable cost at the optimum (USD):": m,
        "Expected passive fills (shares):": fsum,
        "Expected spread and rebates earned (USD):": earn,
        "Expected shortfall penalty (USD):": pen,
        "Optimal expected cost (USD):": cost,
        "Saving against greedy (percent):": (1 - cost / greedy) * 100,
        "Best proportional passive total:": min(prop)[1],
        "Best proportional split cost (USD):": min(prop)[0],
        "Expected cost at penalty 0.01 (USD):": brute(0.01)[0],
        "Expected cost at penalty 0.04 (USD):": brute(0.04)[0],
    }


def _independent_29_9():
    from collections import deque

    kinds = [0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 1, 0, 2, 3, 0, 2, 0, 0, 0, 0, 0, 2, 2, 0]
    sides = [-1, 1, -1, 1, -1, 1, -1, 1, 1, -1, 0, -1, -1, 0, 1, 1, -1, -1, 1, 1, 1, 1, -1, -1]
    prices = [6025, 6000, 6050, 5975, 6025, 6000, 6030, 6025, 0, 6075, 0, 6050,
              0, 0, 6000, 0, 6100, 6075, 5950, 5925, 5900, 0, 0, 6050]
    qtys = [1000, 1500, 2000, 2000, 800, 500, 300, 2000, 1000, 1500, 0, 600,
            700, 600, 400, 1000, 2000, 300, 1000, 500, 300, 1000, 1500, 500]
    refs = {10: 2, 13: 1}
    mine = {8, 15, 21}
    book = {1: {}, -1: {}}              # side -> price -> deque of [order id, qty]
    where = {}
    trades, rejected, h = [], 0, 0
    accepted = cancelled = reduced = discarded = 0
    my_q = my_cost = 0
    mids = {}

    def bests():
        bids = [p for p, d in book[1].items() if any(o[1] > 0 for o in d)]
        asks = [p for p, d in book[-1].items() if any(o[1] > 0 for o in d)]
        return (max(bids) if bids else 0), (min(asks) if asks else 10**9)

    for e, (k, s, px, q) in enumerate(zip(kinds, sides, prices, qtys)):
        if k in (1, 3):
            side, p = where[refs[e]]
            for o in book[side][p]:
                if o[0] == refs[e]:
                    new = 0 if k == 1 else min(o[1], q)
                    if k == 1:
                        cancelled += o[1]
                    else:
                        reduced += o[1] - new
                    o[1] = new
        elif q % 100 or (k == 0 and ((px - 5900) % 25 or not 5900 <= px <= 6125)):
            rejected += 1
        else:
            accepted += q
            rem = q
            opp = book[-s]
            while rem > 0:
                live = sorted(p for p, d in opp.items() if any(o[1] > 0 for o in d)
                              and (k == 2 or (p <= px if s == 1 else p >= px)))
                if not live:
                    break
                p = live[0] if s == 1 else live[-1]
                o = next(o for o in opp[p] if o[1] > 0)
                t = min(rem, o[1])
                o[1] -= t
                rem -= t
                trades.append((p, t, o[0], e))
                h = (h * 1009 + p + 7 * t + 13 * o[0] + 17 * e) % 1000000007
                if e in mine:
                    my_q += t
                    my_cost += t * p
            if k == 2:
                discarded += rem
            if k == 0 and rem > 0:
                nlev = sum(1 for d in book[s].values() if any(o[1] > 0 for o in d))
                has = any(o[1] > 0 for o in book[s].get(px, []))
                if not has and nlev >= 4:
                    rejected += 1
                    accepted -= rem
                else:
                    book[s].setdefault(px, deque()).append([e, rem])
                    where[e] = (s, px)
        bb, ba = bests()
        mids[e] = (bb + ba) / 2
    hb = 0
    rest = sorted((o[0], s, p, o[1]) for s in (1, -1) for p, d in book[s].items() for o in d if o[1] > 0)
    for oid, s, p, qq in rest:
        hb = (hb * 1009 + p + 7 * qq + 13 * oid + 17 * (s + 2)) % 1000000007
    bb, ba = bests()
    p_dec, p_arr = mids[3], mids[7]
    X = 3000
    paper = X * p_dec
    delay = my_q * (p_arr - p_dec)
    execution = my_cost - my_q * p_arr
    fees = 0.001 * my_cost
    total = delay + execution + (X - my_q) * ((bb + ba) / 2 - p_dec) + fees
    return {
        "Trades:": len(trades),
        "Volume traded:": sum(t[1] for t in trades),
        "Orders rejected:": rejected,
        "Conservation residual:": accepted - 2 * sum(t[1] for t in trades) - cancelled - reduced - discarded
        - sum(o[1] for s in (1, -1) for d in book[s].values() for o in d),
        "Trade log checksum:": h,
        "Final book checksum:": hb,
        "Final best bid:": bb,
        "Final best ask:": ba,
        "Decision mid:": p_dec,
        "Arrival mid:": p_arr,
        "TWAP shares bought:": my_q,
        "TWAP average price:": my_cost / my_q,
        "IS delay (IDR):": delay,
        "IS execution (IDR):": execution,
        "IS fees (IDR):": fees,
        "IS total (IDR):": total,
        "IS total (bps):": total / paper * 1e4,
    }


EXPECTED = {
    "29.1": _independent_29_1,
    "29.2": _independent_29_2,
    "29.3": _independent_29_3,
    "29.4": _independent_29_4,
    "29.5": _independent_29_5,
    "29.6": _independent_29_6,
    "29.7": _independent_29_7,
    "29.8": _independent_29_8,
    "29.9": _independent_29_9,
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
    course = next(c for c in CATALOG if c["id"] == "microstructure-execution")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"29.{i}" for i in range(1, 10)]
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
