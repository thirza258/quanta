# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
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

    def market_sell(levels, size):
        left, cash = size, 0
        for p in sorted(levels, reverse=True):          # best bid first
            take = min(levels[p], left)
            cash += take * p
            left -= take
        return size - left, cash

    plan_q, plan_cash = market_sell(bids, 5000)
    stressed = {p: (q if p == bb else 0.4 * q) for p, q in bids.items()}   # deeper levels keep 40%
    st_q, st_cash = market_sell(stressed, 5000)
    sb = sum(q for _, q in sorted(stressed.items(), reverse=True)[:3])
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
        "Planned 5,000-share sell, average price:": plan_cash / plan_q,
        "Planned sell, discount to the mid (IDR):": mid - plan_cash / plan_q,
        "Planned sell, discount to the mid (bps):": (mid - plan_cash / plan_q) / mid * 1e4,
        "Stressed bid size at 5,975:": stressed[5975],
        "Stressed bid size at 5,950:": stressed[5950],
        "Stressed depth imbalance, top 3 levels:": (sb - da) / (sb + da),
        "Stressed sell, shares filled:": st_q,
        "Stressed sell, average price:": st_cash / st_q,
        "Stressed sell, shares left unfilled:": 5000 - st_q,
        "Stressed sell, unfilled share of the order (%):": (5000 - st_q) / 5000 * 100,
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

    from functools import lru_cache

    def race_dp(th):
        # Probability that the desk's q lots fill before the A ask lots go, by recursion over
        # the next event; th is the cancel rate ahead of the order (no negative-binomial sums).
        @lru_cache(maxsize=None)
        def win(ahead, mine, ask):
            if mine == 0:
                return 1.0
            if ask == 0:
                return 0.0
            bid_rate = mu + (th if ahead > 0 else 0.0)
            p_bid = bid_rate / (bid_rate + c)
            nxt = win(ahead - 1, mine, ask) if ahead > 0 else win(0, mine - 1, ask)
            return p_bid * nxt + (1 - p_bid) * win(ahead, mine, ask - 1)
        return win(N, q, A)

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
        "No cancels ahead, p1:": mu / (mu + c),
        "No cancels ahead, expected time to fill (s):": N / mu + q / mu,
        "No cancels ahead, P(fill before the ask empties):": race_dp(0.0),
        "Half the cancels ahead, expected time to fill (s):": N / (mu + theta / 2) + q / mu,
        "Half the cancels ahead, P(fill before the ask empties):": race_dp(theta / 2),
        "Lots ahead after 10 s, model:": N - (mu + theta) * 10,
        "Lots ahead after 10 s, no cancels ahead:": N - mu * 10,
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
    tick = d.copy()                                 # tick test for trades 2-20; trade 1 keeps its sign
    for t in range(1, len(p)):
        move = np.sign(p[t] - p[t - 1])
        tick[t] = move if move != 0 else tick[t - 1]
    eff_tick = 2 * tick * (p - m)
    imp_tick = 2 * tick[:-H] * (m[H:] - m[:-H])
    ct, zt = np.linalg.lstsq(np.column_stack([np.diff(tick), tick[1:]]), dp, rcond=None)[0]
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
        "Tick-test signs that differ from the quote rule:": int((tick != d).sum()),
        "Tick test: average effective spread (IDR):": eff_tick.mean(),
        "Tick test: lowest single-trade effective spread (IDR):": eff_tick.min(),
        "Tick test: impact share of effective spread:": imp_tick.sum() / eff_tick[:-H].sum(),
        "Tick test: GH transitory half-spread c:": ct,
        "Tick test: GH effective half-spread c+z:": ct + zt,
        "Tick test: GH adverse-selection share:": zt / (ct + zt),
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
    Y_steep = imp2 / 0.02 ** 0.75            # exponent-0.75 curve refitted to agree at 2% of ADV
    steep8, steep1 = Y_steep * 0.08 ** 0.75, Y_steep * 0.01 ** 0.75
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
        "Exponent 0.75, impact at 8% ADV (bps):": steep8 * 1e4,
        "Exponent 0.75, impact at 8% ADV (IDR per share):": steep8 * 6000,
        "Exponent 0.75, total cost at 8% ADV (IDR million):": 0.08 * 5e6 * steep8 * 6000 / 1e6,
        "Square-root cost as a share of exponent-0.75 cost:": imp8 / steep8,
        "Impact at 1% ADV, square root (bps):": 0.7 * 0.02 * np.sqrt(0.01) * 1e4,
        "Impact at 1% ADV, exponent 0.75 (bps):": steep1 * 1e4,
        "Gap at 1% ADV between the two curves (bps):": (0.7 * 0.02 * np.sqrt(0.01) - steep1) * 1e4,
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

    def sqrt_cost(trades):
        # Same spread and permanent terms; temporary cost 20 * sqrt(n / 200,000) IDR per share.
        return (0.5 * gamma * X ** 2 - 0.5 * gamma * (trades ** 2).sum() + eps * np.abs(trades).sum()
                + (trades * 20 * np.sqrt(trades / tau / 2e5)).sum())

    sq_chosen = sqrt_cost(n)
    grid = []
    for ls in np.arange(1, 201) * 1e-10:            # schedules generated by the linear model's FOCs
        g_x, g_n, _, g_V = solve(ls)
        grid.append((sqrt_cost(g_n) + lam * g_V, ls, g_x, g_n))
    best_obj, best_ls, best_x, best_n = min(grid, key=lambda g: g[0])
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
        "Day-1 temporary impact per share, linear (IDR):": eta * n[0] / tau,
        "Day-1 temporary impact per share, square root (IDR):": 20 * np.sqrt(n[0] / tau / 2e5),
        "Day-5 temporary impact per share, linear (IDR):": eta * n[4] / tau,
        "Day-5 temporary impact per share, square root (IDR):": 20 * np.sqrt(n[4] / tau / 2e5),
        "Square-root impact, chosen schedule expected cost (IDR million):": sq_chosen / 1e6,
        "Square-root impact, chosen schedule objective (IDR million):": (sq_chosen + lam * V) / 1e6,
        "Square-root impact, best schedule's generating lambda (x 1e-9):": best_ls * 1e9,
        "Square-root impact, best schedule day-1 sale:": best_n[0],
        "Square-root impact, best schedule expected cost (IDR million):": sqrt_cost(best_n) / 1e6,
        "Square-root impact, best schedule cost SD (IDR million):": np.sqrt(sigma ** 2 * tau * (best_x[1:] ** 2).sum()) / 1e6,
        "Square-root impact, best schedule objective (IDR million):": best_obj / 1e6,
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
    V2 = V.copy()
    V2[5] = 50000.0                                  # thin close: a third of the usual last-interval volume
    vwap2 = P @ V2 / V2.sum()
    out["Thin close, market VWAP:"] = vwap2
    for name, q in [("TWAP", np.full(6, X / 6)), ("VWAP", X * fc)]:
        avg2 = q @ (P + k * q / V2) / q.sum()
        out["Thin close, " + name + " average price:"] = avg2
        out["Thin close, " + name + " slippage vs VWAP (bps):"] = (avg2 - vwap2) / vwap2 * 1e4
    q6 = X * fc[5]
    out["VWAP schedule participation in the last interval, as planned:"] = q6 / (V[5] + q6)
    out["Thin close, VWAP schedule participation in the last interval:"] = q6 / (V2[5] + q6)
    out["VWAP schedule impact in the last interval, as planned (IDR per share):"] = k * q6 / V[5]
    out["Thin close, VWAP schedule impact in the last interval (IDR per share):"] = k * q6 / V2[5]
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

    def gm_quotes(prior_high, informed):
        pb = np.array([informed + (1 - informed) / 2, (1 - informed) / 2])
        prior = np.array([prior_high, 1 - prior_high])
        post_buy = prior * pb / (prior * pb).sum()
        post_sell = prior * (1 - pb) / (prior * (1 - pb)).sum()
        return post_buy @ vals, post_sell @ vals, post_buy[0]

    a_news, b_news, th_news = gm_quotes(th, 0.6)     # informed share doubled around the announcement
    a_news_next = gm_quotes(th_news, 0.6)[0]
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
        "News window, P(buy | V_H):": 0.6 + 0.4 / 2,
        "News window, competitive ask:": a_news,
        "News window, competitive bid:": b_news,
        "News window, competitive spread:": a_news - b_news,
        "News window, expected loss per share at the old quotes:": a_news - a0,
        "News window, loss (bps of 6,000):": (a_news - a0) / 6000 * 1e4,
        "News window, expected value after a buy:": th_news * VH + (1 - th_news) * VL,
        "News window, ask after a buy:": a_news_next,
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
    alloc = np.array([a, b, c], dtype=float)
    filled = np.minimum(np.maximum(xi - Q[:, None], 0), alloc[:, None])    # venue x scenario
    left = (alloc[:, None] - filled).sum(axis=0)                            # unfilled by scenario
    pen_cond = (pr * np.array([0.04, 0.02, 0.02]) * left).sum()
    total_cond = m - earn + pen_cond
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
        "Unfilled passive shares, low-outflow scenario:": left[0],
        "Unfilled passive shares, other two scenarios:": left[1:].sum(),
        "Penalty if the low scenario costs USD 0.04 (USD):": pen_cond,
        "Split's expected cost with that penalty (USD):": total_cond,
        "Saving against greedy with that penalty (percent):": (1 - total_cond / greedy) * 100,
        "Low-scenario penalty that ties the greedy route (USD):": (greedy - m + earn - 0.02 * (pr[1:] * left[1:]).sum()) / (pr[0] * left[0]),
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

    def replay(reset_on_reduce):
        # reset_on_reduce=True models the faulty engine: a reduction sends the order to the back
        # of its price level, as a cancel-and-replace would, while keeping its id.
        book = {1: {}, -1: {}}              # side -> price -> deque of [order id, qty]
        where = {}
        trades, rejected, h = [], 0, 0
        accepted = cancelled = reduced = discarded = 0
        my_q = my_cost = 0
        mids = {}
        queue_before_23 = []

        def bests():
            bids = [p for p, d in book[1].items() if any(o[1] > 0 for o in d)]
            asks = [p for p, d in book[-1].items() if any(o[1] > 0 for o in d)]
            return (max(bids) if bids else 0), (min(asks) if asks else 10**9)

        for e, (k, s, px, q) in enumerate(zip(kinds, sides, prices, qtys)):
            if e == 22:
                queue_before_23 = [(o[0], o[1]) for o in book[1].get(6000, []) if o[1] > 0]
            if k in (1, 3):
                side, p = where[refs[e]]
                target = next(o for o in book[side][p] if o[0] == refs[e])
                new = 0 if k == 1 else min(target[1], q)
                if k == 1:
                    cancelled += target[1]
                else:
                    reduced += target[1] - new
                target[1] = new
                if k == 3 and reset_on_reduce:
                    book[side][p].remove(target)
                    book[side][p].append(target)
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
        resting = sum(o[1] for s in (1, -1) for d in book[s].values() for o in d)
        return {"trades": trades, "rejected": rejected, "h": h, "hb": hb, "bb": bb, "ba": ba,
                "mids": mids, "my_q": my_q, "my_cost": my_cost, "queue": queue_before_23,
                "residual": accepted - 2 * sum(t[1] for t in trades) - cancelled - reduced - discarded - resting}

    def fill_of(queue, size, slot):
        # FIFO fill of a market sell against the 6,000 queue; order k has id (slot) k - 1.
        for oid, qty in queue:
            take = min(qty, size)
            if oid == slot:
                return take
            size -= take
        return 0

    run_ok = replay(False)
    run_bad = replay(True)
    trades, rejected, h, hb = run_ok["trades"], run_ok["rejected"], run_ok["h"], run_ok["hb"]
    bb, ba, mids, my_q, my_cost = run_ok["bb"], run_ok["ba"], run_ok["mids"], run_ok["my_q"], run_ok["my_cost"]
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
        "Conservation residual:": run_ok["residual"],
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
        "Trade log checksum re-hashed in IDX order:": h,
        "Trade log checksum if a reduction loses priority:": run_bad["h"],
        "Order 2 fill from a 900-share sell, IDX rule:": fill_of(run_ok["queue"], 900, 1),
        "Order 2 fill from a 900-share sell, priority lost:": fill_of(run_bad["queue"], 900, 1),
        "Order 6 fill from a 900-share sell, IDX rule:": fill_of(run_ok["queue"], 900, 5),
        "Order 6 fill from a 900-share sell, priority lost:": fill_of(run_bad["queue"], 900, 5),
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
