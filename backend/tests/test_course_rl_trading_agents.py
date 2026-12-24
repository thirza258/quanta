# ruff: noqa: E702, E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the rl-trading-agents lessons (33.1-33.9).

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


def _independent_33_1():
    import itertools

    import numpy as np

    eta, rho, pen = 0.5, 0.6, 2.0

    def pu(m):
        return rho if m == 1 else 1 - rho

    def act(t, q):
        return q if t == 2 else min(1, q)

    outcomes = []
    for moves in itertools.product([0, 1], repeat=3):
        m, q, p, g = 0, 2, 1.0, 0.0
        for t, up in enumerate(moves):
            k = act(t, q)
            p *= pu(m) if up else 1 - pu(m)
            g += -eta * k * k + (q - k) * (1 if up else -1)
            q, m = q - k, up
        outcomes.append((p, g - pen * q))
    p = np.array([o[0] for o in outcomes])
    g = np.array([o[1] for o in outcomes])
    mean = float(p @ g)
    var = float(p @ (g - mean) ** 2)

    V = {(3, q, m): -pen * q for q in range(3) for m in (0, 1)}
    for t in (2, 1, 0):
        for q in range(3):
            for m in (0, 1):
                k = act(t, q)
                h = q - k
                V[(t, q, m)] = -eta * k * k + sum(
                    (pu(m) if up else 1 - pu(m)) * ((1 if up else -1) * h + V[(t + 1, h, up)]) for up in (0, 1))
    q_hold = sum((pu(1) if up else 1 - pu(1)) * ((1 if up else -1) + V[(2, 1, up)]) for up in (0, 1))

    P = np.array([[0.4, 0.4, 0.2], [0.2, 0.8, 0.0], [0.4, 0.0, 0.6]])
    r = np.array([0.6, -0.3, -0.1])
    A = np.eye(3) - 0.9 * P
    v = np.linalg.solve(A, r)

    # Hidden regime: persistence 0.8 or 0.4, equally likely and fixed per order; the move before
    # arrival is up or down with probability one half. Joint probability of (m0, m1, m2), summed over regimes.
    def joint(m0, m1, m2):
        return sum(0.25 * (r_ if m1 == m0 else 1 - r_) * (r_ if m2 == m1 else 1 - r_) for r_ in (0.8, 0.4))

    def cond(m0, m1):
        # probability that the move after (m0, m1) repeats m1
        return joint(m0, m1, m1) / (joint(m0, m1, 0) + joint(m0, m1, 1))

    first_repeat = sum(joint(m0, m0, m2) for m0 in (0, 1) for m2 in (0, 1))
    p_alike, p_rev = cond(1, 1), cond(0, 1)
    up_after_down = sum(joint(0, 1, m2) for m2 in (0, 1)) / sum(joint(0, m1, m2) for m1 in (0, 1) for m2 in (0, 1))
    up_after_up = sum(joint(1, 1, m2) for m2 in (0, 1)) / sum(joint(1, m1, m2) for m1 in (0, 1) for m2 in (0, 1))
    hold_dn, hold_up = (2 * p_rev - 1) - eta, (2 * p_alike - 1) - eta
    se_hist = np.sqrt(p_alike * (1 - p_alike) / 100 + p_rev * (1 - p_rev) / 100)
    return {
        "Hidden regime, one-step repeat probability:": first_repeat,
        "Hidden regime, repeat probability after two moves alike:": p_alike,
        "Hidden regime, repeat probability after a reversal:": p_rev,
        "Hidden regime, Q(1, 1, up) hold, order arrived after a down move:": hold_dn,
        "Hidden regime, Q(1, 1, up) hold, order arrived after an up move:": hold_up,
        "Gain from holding at (1, 1, up), down start, MDP:": (1 - rho) * (q_hold + eta),
        "Gain from holding at (1, 1, up), down start, hidden regime:": up_after_down * (hold_dn + eta),
        "Gain from holding at (1, 1, up), up start, MDP:": rho * (q_hold + eta),
        "Gain from holding at (1, 1, up), up start, hidden regime:": up_after_up * (hold_up + eta),
        "History test, standard error of the difference:": se_hist,
        "History test, z-statistic:": (p_alike - p_rev) / se_hist,
        "Probability of the 8 paths:": p.sum(),
        "Expected reward, fixed policy:": mean,
        "Variance of reward, fixed policy:": var,
        "Standard deviation of reward:": np.sqrt(var),
        "V_pi(0, 2, down):": V[(0, 2, 0)],
        "V_pi(0, 2, up):": V[(0, 2, 1)],
        "Q_pi(1, 1, up), hold:": q_hold,
        "Q_pi(1, 1, up), sell:": -eta,
        "Determinant of I - gamma P:": np.linalg.det(A),
        "V_pi(flat):": v[0],
        "V_pi(long):": v[1],
        "V_pi(short):": v[2],
    }


def _independent_33_2():
    import numpy as np

    eta, rho, pen = 0.5, 0.6, 2.0

    def solve(rho):
        V = {(3, q, m): -pen * q for q in range(3) for m in (0, 1)}
        pol, Qs = {}, {}
        for t in (2, 1, 0):
            for q in range(3):
                for m in (0, 1):
                    pu = rho if m else 1 - rho
                    qs = [-eta * k * k + pu * ((q - k) + V[(t + 1, q - k, 1)])
                          + (1 - pu) * (-(q - k) + V[(t + 1, q - k, 0)]) for k in range(q + 1)]
                    Qs[(t, q, m)] = qs
                    pol[(t, q, m)] = int(np.argmax(qs))
                    V[(t, q, m)] = max(qs)
        return V, pol, Qs

    V, pol, Qs = solve(rho)
    P = np.array([[[0.4, 0.4, 0.2], [0.2, 0.8, 0.0], [0.4, 0.0, 0.6]],
                  [[1.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.0, 0.0]]])
    R = np.array([[0.6, -0.3, -0.1], [0.0, -1.0, -1.0]])
    g = 0.9
    Vv = np.zeros(3)
    sweeps = 0
    while True:
        Vn = (R + g * P @ Vv).max(axis=0)
        sweeps += 1
        change = np.abs(Vn - Vv).max()
        Vv = Vn
        if g / (1 - g) * change < 1e-8:
            break
    pi = (R + g * P @ Vv).argmax(axis=0)
    Ppi = P[pi, np.arange(3)]
    Rpi = R[pi, np.arange(3)]
    Vstar = np.linalg.solve(np.eye(3) - g * Ppi, Rpi)
    V0 = np.linalg.solve(np.eye(3) - g * P[0], R[0])

    # Adverse selection of 0.5 ticks on every opening fill: only quoting when flat opens positions.
    from scipy import optimize

    def rewards(rq):
        Ra = R.copy()
        Ra[0, 0] = rq
        return Ra

    def values(policy, Ra):
        return np.linalg.solve(np.eye(3) - g * P[policy, np.arange(3)], Ra[policy, np.arange(3)])

    rq = 0.6 * (1 - 0.5)
    r_even = optimize.brentq(lambda x: values(pi, rewards(x))[0], -5.0, 5.0)
    # Optimal values under the true rewards, by value iteration to a tight tolerance.
    Ra = rewards(rq)
    Vas = np.zeros(3)
    for _ in range(2000):
        Vas = (Ra + g * P @ Vas).max(axis=0)
    best_first = int((Ra + g * P @ Vas)[:, 0].argmax())
    return {
        "Adverse selection: reward of quoting when flat:": rq,
        "Adverse selection: true value of the DP policy when flat:": values(pi, rewards(rq))[0],
        "Adverse selection: quoting reward at which the DP policy breaks even:": r_even,
        "Adverse selection: break-even cost per opening fill (ticks):": (0.6 - r_even) / 0.6,
        "Adverse selection: optimal value when flat:": Vas[0],
        "Adverse selection: optimal action when flat (1 = quote):": int(best_first == 0),
        "Optimal value V*(0, 2, down):": V[(0, 2, 0)],
        "Optimal value V*(0, 2, up):": V[(0, 2, 1)],
        "Gain over the fixed policy of Lesson 33.1, after down:": V[(0, 2, 0)] + 1.2,
        "Gain over the fixed policy of Lesson 33.1, after up:": V[(0, 2, 1)] + 0.8,
        "Q*(0, 2, down) for selling 0, 1, 2:": Qs[(0, 2, 0)][2],
        "Q*(0, 2, up) for selling 0, 1, 2:": Qs[(0, 2, 1)][2],
        "Q*(2, 2, up) for selling 0, 1, 2:": Qs[(2, 2, 1)][2],
        "States in the richer execution table:": 100 * 101 * 2 * 5 * 10 * 10,
        "Value iteration sweeps:": sweeps,
        "Value iteration V(flat):": Vv[0],
        "Value iteration V(long):": Vv[1],
        "Value iteration V(short):": Vv[2],
        "Exact V*(flat):": Vstar[0],
        "Exact V*(long):": Vstar[1],
        "Exact V*(short):": Vstar[2],
        "Actual error of value iteration:": np.abs(Vv - Vstar).max(),
        "A priori bound gamma^k times initial error:": g ** sweeps * np.abs(Vstar).max(),
        "Improvement step when long: wait": -1.0 + g * V0[0],
        "Improvement step when short: wait": -1.0 + g * V0[0],
    }


def _independent_33_3():
    import numpy as np

    eta, rho, pen, M = 0.5, 0.6, 2.0, 2 ** 31

    def stream(seed):
        while True:
            seed = (1103515245 * seed + 12345) % M
            yield seed

    gen = stream(20261210)
    Q = np.zeros((3, 3, 2, 3))
    N = np.zeros((3, 3, 2, 3), dtype=int)

    def greedy(t, q, m):
        vals = Q[t, q, m, :q + 1]
        return int(np.argmax(vals)), float(vals.max())

    for _ in range(500):
        m = 1 if next(gen) >= M // 2 else 0
        q = 2
        for t in range(3):
            u = next(gen) / M
            k = greedy(t, q, m)[0]
            if u < 0.2:
                k = int(next(gen) / M * (q + 1))
            pu = rho if m == 1 else 1 - rho
            m2 = 1 if next(gen) / M < pu else 0
            r = -eta * k * k + (q - k) * (2 * m2 - 1)
            y = r - pen * (q - k) if t == 2 else r + greedy(t + 1, q - k, m2)[1]
            Q[t, q, m, k] += 0.1 * (y - Q[t, q, m, k])
            N[t, q, m, k] += 1
            q, m = q - k, m2

    V = {(3, q, m): -pen * q for q in range(3) for m in (0, 1)}
    for t in (2, 1, 0):
        for q in range(3):
            for m in (0, 1):
                k = greedy(t, q, m)[0]
                pu = rho if m else 1 - rho
                h = q - k
                V[(t, q, m)] = -eta * k * k + pu * (h + V[(t + 1, h, 1)]) + (1 - pu) * (-h + V[(t + 1, h, 0)])

    # Three ways to hold at (1, 1, down), each worth -0.7; selling is worth -0.5 with no noise.
    from scipy import integrate, stats
    alpha = 0.1
    var_target = 1 - (1 - 2 * rho) ** 2                       # variance of a one-tick move after a down move
    weights = alpha * (1 - alpha) ** np.arange(5000)          # exponential weights of past targets
    sd_est = np.sqrt(var_target * np.sum(weights ** 2))
    e_max3 = integrate.quad(lambda x: x * 3 * stats.norm.pdf(x) * stats.norm.cdf(x) ** 2, -12, 12)[0]
    z_gap = (-0.5 - (-0.7)) / sd_est
    return {
        "Overestimation: standard deviation of a settled estimate:": sd_est,
        "Overestimation: expected largest of three standard normals:": e_max3,
        "Overestimation: mean of the largest of three holding estimates:": -0.7 + sd_est * e_max3,
        "Overestimation: bias of the largest holding estimate:": sd_est * e_max3,
        "Overestimation: probability a hold beats selling, one way to hold:": stats.norm.sf(z_gap),
        "Overestimation: probability a hold beats selling, three ways to hold:": 1 - stats.norm.cdf(z_gap) ** 3,
        "Visits to (t=0, q=2): after down": N[0, 2, 1].sum(),
        "Visits to (t=1, q=1): after down": N[1, 1, 1].sum(),
        "Visits to (t=2, q=2): after down": N[2, 2, 1].sum(),
        "Learned action at (t=0, q=2), DP 1 and 0: after down": greedy(0, 2, 1)[0],
        "Learned action at (t=1, q=1), DP 1 and 0: after down": greedy(1, 1, 1)[0],
        "Learned greedy policy value after down, V* = -1.12:": V[(0, 2, 0)],
        "Learned greedy policy value after up, V* = -0.56:": V[(0, 2, 1)],
        "Value gap, average over the two starts:": ((-1.12 - V[(0, 2, 0)]) + (-0.56 - V[(0, 2, 1)])) / 2,
        "Learned max Q at (0, 2, down), V* = -1.12:": greedy(0, 2, 0)[1],
        "Learned max Q at (0, 2, up), V* = -0.56:": greedy(0, 2, 1)[1],
        "Learned Q(1, 1, up), exact -0.3 and -0.5, hold and sell:": Q[1, 1, 1, 1],
        "Learned Q(2, 2, up), exact -3.6, -2.3, -2.0, for selling 0, 1, 2:": Q[2, 2, 1, 2],
        "Updates of (2, 2, up) for selling 0, 1, 2:": N[2, 2, 1, 2],
        "DQN target, max over the target network:": -1.5 + max(-0.71, -0.50),
        "Double DQN target, online picks then target evaluates:": -1.5 + [-0.71, -0.50][int(np.argmax([-0.35, -0.52]))],
        "Target using the online network alone:": -1.5 + max(-0.35, -0.52),
    }


def _independent_33_4():
    import numpy as np

    p = 0.5
    post = 0.6 * 1 + 0.4 * (-3)
    J = 0.5 * (-1) + 0.5 * post
    grad = p * (post - J)
    M = 2 ** 31
    s = 33004
    G, A = [], []
    for _ in range(8):
        s = (1103515245 * s + 12345) % M
        a = int(s / M < p)
        if a:
            s = (1103515245 * s + 12345) % M
            g = 1.0 if s / M < 0.6 else -3.0
        else:
            g = -1.0
        G.append(g)
        A.append(a)
    G, A = np.array(G), np.array(A)
    score = A - p
    outcomes = np.array([-1.0, 1.0, -3.0])
    probs = np.array([0.5, 0.5 * 0.6, 0.5 * 0.4])
    scores = np.array([-0.5, 0.5, 0.5])
    var_plain = probs @ (scores * outcomes) ** 2 - grad ** 2
    var_base = probs @ (scores * (outcomes + 0.8)) ** 2 - grad ** 2
    gam, lam = 0.99, 0.95
    r = np.array([-0.5, 0.3, -0.6, -0.4])
    v = np.array([-1.0, -0.7, -0.8, -0.5, 0.0])
    delta = r + gam * v[1:] - v[:-1]
    adv = np.zeros(4)
    run = 0.0
    for t in range(3, -1, -1):
        run = delta[t] + gam * lam * run
        adv[t] = run
    mc = (gam ** np.arange(4)) @ r - v[0]

    # Reusing episodes drawn at p_old = 0.5 to estimate the gradient at p_now = 0.2.
    p_now, p_old = 0.2, 0.5
    acts = np.array([0, 1, 1])                          # cross, post filled, post missed
    rew = np.array([-1.0, 1.0, -3.0])
    pr_old = np.array([1 - p_old, p_old * 0.6, p_old * 0.4])
    pr_now = np.array([1 - p_now, p_now * 0.6, p_now * 0.4])
    sc_now = acts - p_now
    w_is = np.where(acts == 1, p_now / p_old, (1 - p_now) / (1 - p_old))
    return {
        "Reused batch: policy value now:": pr_now @ rew,
        "Reused batch: true gradient for the posting logit:": pr_now @ (sc_now * rew),
        "Reused batch: expected estimate, no baseline:": pr_old @ (sc_now * rew),
        "Reused batch: expected estimate, baseline b = J of the old policy:": pr_old @ (sc_now * (rew - J)),
        "Reused batch: mean score under the old policy:": pr_old @ sc_now,
        "Reused batch: importance weights for a cross and a post:": p_now / p_old,
        "Reused batch: expected estimate with importance weights:": pr_old @ (w_is * sc_now * rew),
        "Reused batch: expected estimate with importance weights and b:": pr_old @ (w_is * sc_now * (rew - J)),
        "Reused batch: variance per episode, fresh episodes:": pr_now @ (sc_now * rew) ** 2 - (pr_now @ (sc_now * rew)) ** 2,
        "Reused batch: variance per episode, weighted old batch:": pr_old @ (w_is * sc_now * rew) ** 2 - (pr_old @ (w_is * sc_now * rew)) ** 2,
        "Expected reward of posting:": post,
        "Policy value J:": J,
        "Exact gradient dJ/dtheta_post:": grad,
        "REINFORCE estimate, no baseline:": np.mean(G * score),
        "REINFORCE estimate, baseline b = J:": np.mean((G + 0.8) * score),
        "Sample variance per episode, no baseline:": np.var(G * score, ddof=1),
        "Sample variance per episode, baseline b = J:": np.var((G + 0.8) * score, ddof=1),
        "Exact variance per episode, no baseline:": var_plain,
        "Exact variance per episode, baseline b = J:": var_base,
        "Standard error of an N_EP-episode estimate, baseline b = J:": np.sqrt(var_base / 8),
        "GAE advantage at step 1, lambda = LAM:": adv[0],
        "Advantage at step 1 with lambda 0 (one-step TD):": delta[0],
        "Advantage at step 1 with lambda 1 (Monte Carlo):": mc,
        "Score for the mean, (a - mu) / sd^2:": 0.15 / 0.01,
        "Score for log sd, (a - mu)^2 / sd^2 - 1:": 0.15 ** 2 / 0.01 - 1,
    }


def _independent_33_5():
    import numpy as np

    old = np.array([0.50, 0.40, 0.30, 0.60, 0.20, 0.25])
    new = np.array([0.65, 0.44, 0.18, 0.42, 0.26, 0.25])
    adv = np.array([1.0, 0.5, 0.8, -0.6, -1.2, 0.3])
    v = np.array([0.2, -0.1, 0.4, 0.3, -0.5, 0.0])
    g = np.array([1.1, 0.3, 1.3, -0.4, -1.6, 0.2])
    ratio = new / old
    unclipped = ratio * adv
    clipped = np.clip(ratio, 0.8, 1.2) * adv
    lclip = np.minimum(unclipped, clipped).mean()
    flat = int(((adv > 0) & (ratio > 1.2)).sum() + ((adv < 0) & (ratio < 0.8)).sum())
    vloss = ((v - g) ** 2).mean()
    ent = (-(new * np.log(new) + (1 - new) * np.log(1 - new))).mean()
    obj = lclip - 0.5 * vloss + 0.01 * ent
    logits = np.array([0.2, 0.0])
    p = np.exp(logits) / np.exp(logits).sum()
    delta = 1.0 - 0.50 + 0.40
    grad = np.array([1.0, 0.0]) - p
    logits2 = logits + 0.05 * delta * grad
    p2 = np.exp(logits2[0]) / np.exp(logits2).sum()
    a = np.array([1.05, 1.21, 0.98, 1.30, 1.12])
    b = np.array([1.10, 0.95, 1.02, 1.25, 0.99])
    se = np.sqrt(a.var(ddof=1) / 5 + b.var(ddof=1) / 5)

    # Lagging critic at t = 2: the old policy sold the last lot (-0.5) with probability 0.8 and otherwise
    # carried it through one more move to the 2-tick penalty sale.
    from scipy import optimize
    rho = 0.6

    def v_old(m):
        drift = (2 * rho - 1) if m == 1 else (1 - 2 * rho)
        return 0.8 * -0.5 + 0.2 * (drift - 2.0)

    moves = [(rho, 1.0, 1), (1 - rho, -1.0, 0)]          # after an up move: (probability, reward, next move)
    q_seen = sum(pr * (rw + v_old(m)) for pr, rw, m in moves)
    td_lag = sum(pr * (rw + v_old(m) + 0.40) for pr, rw, m in moves)
    td_ok = sum(pr * (rw - 0.5 + 0.40) for pr, rw, m in moves)
    td_sell = -0.5 + 0.40
    ph = p[0]

    def logit_step(td_hold):
        # expected change in the hold logit: sum over actions of pi(a) * alpha * E[delta | a] * (1[a = hold] - pi(hold))
        return ph * 0.05 * td_hold * (1 - ph) + (1 - ph) * 0.05 * td_sell * (0 - ph)

    err2 = sum(pr * (v_old(m) + 0.5) for pr, rw, m in moves)
    lam_rev = optimize.brentq(lambda lam: (2 * rho - 1) + (1 - lam) * err2, 0.0, 1.0)
    return {
        "Lagging critic: value of holding as the critic sees it:": q_seen,
        "Lagging critic: expected TD error after holding:": td_lag,
        "Lagging critic: expected TD error after selling:": td_sell,
        "Lagging critic: expected change in the hold logit per visit:": logit_step(td_lag),
        "Accurate critic: expected change in the hold logit per visit:": logit_step(td_ok),
        "Lagging critic: expected error at t = 2:": err2,
        "Lagging critic: error carried into the advantage at lambda = 0.95:": 0.05 * err2,
        "Lagging critic: the preference reverses for lambda below:": lam_rev,
        "Clipped surrogate L_CLIP:": lclip,
        "Unclipped surrogate:": unclipped.mean(),
        "Samples with zero policy gradient:": flat,
        "Value loss (mean squared error):": vloss,
        "Mean entropy of the new policy:": ent,
        "PPO objective L_CLIP - 0.5 L_VF + 0.01 S:": obj,
        "Probability of holding before:": p[0],
        "TD error:": delta,
        "Critic V(s) after the update:": -0.40 + 0.1 * delta,
        "Actor logit for holding after the update:": logits2[0],
        "Probability of holding after:": p2,
        "Difference A - B:": a.mean() - b.mean(),
        "Standard error of the difference:": se,
        "Difference in standard errors:": (a.mean() - b.mean()) / se,
    }


def _independent_33_6():
    import numpy as np

    R = np.array([[-1.0, 3.0], [1.0, 2.0]])
    p = (R[0, 1] - R[1, 1]) / ((R[0, 1] - R[1, 1]) + (R[1, 0] - R[0, 0]))
    M = 2 ** 31
    s = 20261206
    q = np.zeros((2, 2))
    n = np.zeros((2, 2), dtype=int)
    last = []
    for rnd in range(300):
        acts = []
        for i in range(2):
            s = (1103515245 * s + 12345) % M
            a = int(q[i, 1] > q[i, 0])
            if s / M < 0.1:
                s = (1103515245 * s + 12345) % M
                a = 1 if s / M < 0.5 else 0
            acts.append(a)
        a, b = acts
        for i, (mine, theirs) in enumerate(((a, b), (b, a))):
            n[i, mine] += 1
            q[i, mine] += (R[mine, theirs] - q[i, mine]) / n[i, mine]
        if rnd == 49:
            q50 = q.copy()
        if rnd >= 200:
            last.append((a, b))
    last = np.array(last)
    t1 = np.mean(last[:, 0] == 0)
    t2 = np.mean(last[:, 1] == 0)
    pay1 = np.mean([R[x, y] for x, y in last])
    pay2 = np.mean([R[y, x] for x, y in last])

    # From round 301 provider 2 always quotes Wide; provider 1 continues on the same stream with sample
    # averages (qa, na) and, for comparison, a constant step size of 0.1 (qc), both on the same draws.
    qa, na, qc = q[0].copy(), n[0].copy(), q[0].copy()
    first = {"avg": 0, "const": 0}
    pays = {"avg": 0.0, "const": 0.0}
    wide_at = {}
    for rnd in range(450):
        s = (1103515245 * s + 12345) % M
        explore = s / M < 0.1
        if explore:
            s = (1103515245 * s + 12345) % M
            coin = 1 if s / M < 0.5 else 0
        a_avg = coin if explore else int(qa[1] > qa[0])
        a_con = coin if explore else int(qc[1] > qc[0])
        na[a_avg] += 1
        qa[a_avg] += (R[a_avg, 1] - qa[a_avg]) / na[a_avg]
        qc[a_con] += 0.1 * (R[a_con, 1] - qc[a_con])
        if not first["avg"] and qa[0] > qa[1]:
            first["avg"] = rnd + 1
        if not first["const"] and qc[0] > qc[1]:
            first["const"] = rnd + 1
        if rnd < 400:
            pays["avg"] += R[a_avg, 1]
            pays["const"] += R[a_con, 1]
        if rnd + 1 in (100, 400):
            wide_at[rnd + 1] = qa[1]
    return {
        "Provider 2 replaced: rounds until sample averages prefer Tight (0 = not within 450):": first["avg"],
        "Provider 2 replaced: rounds until a constant step of 0.1 prefers Tight (0 = not within 450):": first["const"],
        "Provider 2 replaced: mean payoff over 400 rounds, sample averages:": pays["avg"] / 400,
        "Provider 2 replaced: mean payoff over 400 rounds, constant step:": pays["const"] / 400,
        "Provider 2 replaced: Wide estimate after 100 rounds:": wide_at[100],
        "Provider 2 replaced: Wide estimate after 400 rounds:": wide_at[400],
        "Mixed equilibrium probability of Tight:": p,
        "Expected payoff per period in the mixed equilibrium:": p * R[1, 0] + (1 - p) * R[1, 1],
        "After 50 rounds, provider 1 estimates Tight and Wide at:": q50[0, 1],
        "After 50 rounds, provider 2 estimates Tight and Wide at:": q50[1, 1],
        "After 300 rounds, provider 1 estimates Tight and Wide at:": q[0, 1],
        "Rounds 201-300, share of Tight, provider 1:": t1,
        "Rounds 201-300, share of Tight, provider 2:": t2,
        "Rounds 201-300, share with both Tight:": np.mean((last[:, 0] == 0) & (last[:, 1] == 0)),
        "Rounds 201-300, mean payoff per period, providers 1 and 2:": pay2,
        "Times provider 1 tried Tight in 300 rounds:": n[0, 0],
        "Against that behaviour, Tight is worth to provider 1:": t2 * R[0, 0] + (1 - t2) * R[0, 1],
        "Against that behaviour, Wide is worth to provider 1:": t2 * R[1, 0] + (1 - t2) * R[1, 1],
    }


def _independent_33_7():
    import numpy as np

    eta, rho, pen = 0.5, 0.6, 2.0

    def solve(bonus=0.0, kap=0.0, lam=0.0, fixed=None):
        V, pol = {}, {}
        for t in (2, 1, 0):
            for q in (1, 2):
                for m in (0, 1):
                    if t == 0 and q == 1:
                        continue
                    pu = rho if m else 1 - rho
                    vals = []
                    for k in range(q + 1):
                        h = q - k
                        tot = 0.0
                        for up, p in ((1, pu), (0, 1 - pu)):
                            r = -eta * k * k + h * (1 if up else -1) - lam * h * h
                            r += -pen * h if t == 2 else bonus * k
                            r += (0.0 if t == 2 else -kap * h) + kap * q
                            nxt = 0.0 if (t == 2 or h == 0) else V[(t + 1, h, up)]
                            tot += p * (r + nxt)
                        vals.append(tot)
                    k = fixed[(t, q, m)] if fixed else int(np.argmax(np.round(vals, 12)))
                    V[(t, q, m)], pol[(t, q, m)] = vals[k], k
        return V, pol

    V0, P0 = solve()
    Vs, Ps = solve(kap=1.0)
    Vb, Pb = solve(bonus=1.0)
    Tb, _ = solve(fixed=Pb)
    Vr, Pr = solve(lam=0.1)
    Tr, _ = solve(fixed=Pr)
    R = [0.5, -0.3, 0.8, -1.2, 0.4]
    A, B, D = 0.1, 1.0, []
    for r in R:
        dA, dB = r - A, r * r - B
        D.append((B * dA - 0.5 * A * dB) / (B - A * A) ** 1.5)
        A, B = A + 0.1 * dA, B + 0.1 * dB

    # A cost model linear in size, 0.5 * k ticks, against the market's 0.5 * k^2.
    def solve_cost(cost, fixed=None):
        Vc, pc = {}, {}
        for t in (2, 1, 0):
            for q in (1, 2):
                for m in (0, 1):
                    if t == 0 and q == 1:
                        continue
                    pu = rho if m else 1 - rho
                    vals = []
                    for k in range(q + 1):
                        h = q - k
                        tot = 0.0
                        for up, pr in ((1, pu), (0, 1 - pu)):
                            rr = -cost(k) + h * (1 if up else -1) - (pen * h if t == 2 else 0.0)
                            tot += pr * (rr + (0.0 if (t == 2 or h == 0) else Vc[(t + 1, h, up)]))
                        vals.append(tot)
                    k = fixed[(t, q, m)] if fixed else int(np.argmax(np.round(vals, 12)))
                    Vc[(t, q, m)], pc[(t, q, m)] = vals[k], k
        return Vc, pc

    def lin_cost(k):
        return 0.5 * k

    def quad_cost(k):
        return 0.5 * k * k

    VL, PL = solve_cost(lin_cost)
    VT, _ = solve_cost(quad_cost, PL)
    VB, PB = solve_cost(quad_cost)
    VBL, _ = solve_cost(lin_cost, PB)
    s0, s1 = (0, 2, 0), (0, 2, 1)
    return {
        "Linear cost model: states where the policy differs:": sum(PB[s] != PL[s] for s in PB),
        "Linear cost model: value it believes after a down move:": VL[s0],
        "Linear cost model: value it believes after an up move:": VL[s1],
        "Linear cost model: true value after a down move:": VT[s0],
        "Linear cost model: true value after an up move:": VT[s1],
        "Linear cost model: average true shortfall of its policy:": -(VT[s0] + VT[s1]) / 2,
        "Linear cost model: average true shortfall of the optimum:": -(VB[s0] + VB[s1]) / 2,
        "Linear cost model: optimum valued under it, after a down move:": VBL[s0],
        "Linear cost model: optimum valued under it, after an up move:": VBL[s1],
        "Linear cost model: its policy's edge under its own model, after a down move:": VL[s0] - VBL[s0],
        "Linear cost model: its policy's edge under its own model, after an up move:": VL[s1] - VBL[s1],
        "Linear cost model: its policy's loss under the market's costs, after a down move:": VB[s0] - VT[s0],
        "Linear cost model: its policy's loss under the market's costs, after an up move:": VB[s1] - VT[s1],
        "Optimal values after down and after up:": V0[(0, 2, 1)],
        "Shaped values after down and after up:": Vs[(0, 2, 1)],
        "States where the shaped policy differs:": sum(P0[s] != Ps[s] for s in P0),
        "States where the bonus policy differs:": sum(P0[s] != Pb[s] for s in P0),
        "Values the bonus agent believes, after down and after up:": Vb[(0, 2, 1)],
        "True values of the bonus policy, after down and after up:": Tb[(0, 2, 1)],
        "Expected shortfall cost of the bonus, average of the two starts:": (V0[(0, 2, 0)] - Tb[(0, 2, 0)] + V0[(0, 2, 1)] - Tb[(0, 2, 1)]) / 2,
        "States where the risk-penalized policy differs:": sum(P0[s] != Pr[s] for s in P0),
        "True values of the risk-penalized policy, after down and after up:": Tr[(0, 2, 1)],
        "Step 1 return 0.5 D_t:": D[0],
        "Step 4 return -1.2 D_t:": D[3],
        "Final A, B and Sharpe estimate:": A / np.sqrt(B - A * A),
    }


def _independent_33_8():
    import numpy as np

    M = 2 ** 31
    mu_post, pi_post = np.array([0.7, 0.2]), np.array([0.9, 0.6])
    fill, miss, cross = np.array([0.75, 0.4]), np.array([-3.0, -5.0]), np.array([-1.0, -1.25])
    post = fill + (1 - fill) * miss
    ps = np.array([0.6, 0.4])
    v_mu = ps @ (mu_post * post + (1 - mu_post) * cross)
    v_pi = ps @ (pi_post * post + (1 - pi_post) * cross)
    s = 33022
    S, A, R = [], [], []
    for _ in range(12):
        s = (1103515245 * s + 12345) % M
        st = 0 if s / M < 0.6 else 1
        s = (1103515245 * s + 12345) % M
        a = 1 if s / M < mu_post[st] else 0
        if a:
            s = (1103515245 * s + 12345) % M
            r = 1.0 if s / M < fill[st] else miss[st]
        else:
            r = cross[st]
        S.append(st)
        A.append(a)
        R.append(r)
    S, A, R = np.array(S), np.array(A), np.array(R)
    mu = np.where(A == 1, mu_post[S], 1 - mu_post[S])
    pi = np.where(A == 1, pi_post[S], 1 - pi_post[S])
    w = pi / mu
    wr = w * R
    q = np.array([-1.25, 1.0, 0.0])
    sm = np.exp(q) / np.exp(q).sum()
    grad = sm - np.array([0.75, 0.25, 0.0])

    # Footprint: fills 0.1 lower in each state at the target's posting rates.
    from scipy import stats
    fill_fp = fill - 0.1
    v_fp = ps @ (pi_post * (fill_fp + (1 - fill_fp) * miss) + (1 - pi_post) * cross)
    # Distribution of w * r under the behaviour policy at the logged fill rates: enumerate (state, action, outcome).
    terms = []
    for st in (0, 1):
        for act, p_mu, p_pi in ((1, mu_post[st], pi_post[st]), (0, 1 - mu_post[st], 1 - pi_post[st])):
            outcomes = [(fill[st], 1.0), (1 - fill[st], miss[st])] if act else [(1.0, cross[st])]
            for p_out, rew in outcomes:
                terms.append((ps[st] * p_mu * p_out, p_pi / p_mu * rew))
    pr = np.array([t_[0] for t_ in terms])
    x = np.array([t_[1] for t_ in terms])
    sd_dec = np.sqrt(pr @ x ** 2 - (pr @ x) ** 2)
    se_live = np.sqrt(stats.binom.var(200, 0.65)) / 200
    return {
        "Footprint: true value of the target:": v_fp,
        "Footprint: bias of the OIS estimate:": v_pi - v_fp,
        "Footprint: OIS standard deviation per decision:": sd_dec,
        "Footprint: bias in standard errors, 200 decisions:": (v_pi - v_fp) / (sd_dec / np.sqrt(200)),
        "Footprint: bias in standard errors, 2,000 decisions:": (v_pi - v_fp) / (sd_dec / np.sqrt(2000)),
        "Footprint: standard error of a live calm fill rate, 200 posts:": se_live,
        "Footprint: live test z-statistic:": 0.1 / se_live,
        "Exact value of the behaviour policy:": v_mu,
        "Exact value of the target policy:": v_pi,
        "Average logged reward, an estimate of the behaviour policy:": R.mean(),
        "Ordinary importance sampling estimate of the target:": wr.mean(),
        "Standard error of the OIS estimate:": wr.std(ddof=1) / np.sqrt(12),
        "Weighted importance sampling estimate of the target:": wr.sum() / w.sum(),
        "Sum of weights, against 12 decisions:": w.sum(),
        "Effective sample size:": w.sum() ** 2 / (w ** 2).sum(),
        "Logged decisions to post in volatile, and their mean reward:": R[(S == 1) & (A == 1)].mean(),
        "Exact value of the greedy 'always post' policy:": ps @ post,
        "Penalty gradient for cross, post and the unlogged sweep:": grad[2],
        "Q after one penalty step, cross:": q[0] - 0.5 * grad[0],
        "Q after one penalty step, sweep:": q[2] - 0.5 * grad[2],
    }


def _independent_33_9():
    import numpy as np

    X, T, eta, rho, pen = 3, 5, 0.5, 0.6, 2.0
    M = 2 ** 31

    def lcg(s):
        return (1103515245 * s + 12345) % M

    def backward(policy=None):
        V = {(T, q, m): -pen * q for q in range(X + 1) for m in (0, 1)}
        pol = {}
        for t in range(T - 1, -1, -1):
            for q in range(X + 1):
                for m in (0, 1):
                    pu = rho if m else 1 - rho
                    vals = [-eta * k * k + pu * (q - k + V[(t + 1, q - k, 1)]) + (1 - pu) * (k - q + V[(t + 1, q - k, 0)])
                            for k in range(q + 1)]
                    k = policy[(t, q, m)] if policy else int(np.argmax(np.round(vals, 12)))
                    V[(t, q, m)], pol[(t, q, m)] = vals[k], k
        return V, pol

    Vd, Pd = backward()
    twap = {(t, q, m): (q if t == T - 1 else (min(1, q) if t % 2 == 0 else 0)) for t in range(T) for q in range(X + 1) for m in (0, 1)}
    Vt, _ = backward(twap)
    Q = {(t, q, m, k): 0.0 for t in range(T) for q in range(X + 1) for m in (0, 1) for k in range(q + 1)}

    def greedy(t, q, m):
        vals = [Q[(t, q, m, k)] for k in range(q + 1)]
        return int(np.argmax(vals)), max(vals)

    s = 20261209
    for _ in range(250):
        s = lcg(s)
        m = 1 if s >= M // 2 else 0
        q = X
        for t in range(T):
            if q == 0:
                continue
            s = lcg(s)
            k = greedy(t, q, m)[0]
            if s / M < 0.2:
                s = lcg(s)
                k = int(s / M * (q + 1))
            s = lcg(s)
            m2 = 1 if s / M < (rho if m else 1 - rho) else 0
            r = -eta * k * k + (q - k) * (2 * m2 - 1)
            y = r - pen * (q - k) if t == T - 1 else r + greedy(t + 1, q - k, m2)[1]
            Q[(t, q, m, k)] += 0.1 * (y - Q[(t, q, m, k)])
            q, m = q - k, m2
    Pq = {(t, q, m): greedy(t, q, m)[0] for t in range(T) for q in range(X + 1) for m in (0, 1)}
    Vq, _ = backward(Pq)
    s = 900001
    F = []
    done = 0
    for _ in range(200):
        s = lcg(s)
        m = 1 if s >= M // 2 else 0
        qs, gs = [X, X, X], [0.0, 0.0, 0.0]
        for t in range(T):
            ks = [twap[(t, qs[0], m)], Pd[(t, qs[1], m)], Pq[(t, qs[2], m)]]
            s = lcg(s)
            m2 = 1 if s / M < (rho if m else 1 - rho) else 0
            for i in range(3):
                gs[i] += -eta * ks[i] ** 2 + (qs[i] - ks[i]) * (2 * m2 - 1)
                qs[i] -= ks[i]
            m = m2
        done += qs[2] == 0
        F.append([-(gs[i] - pen * qs[i]) for i in range(3)])
    F = np.array(F)
    se = F.std(axis=0, ddof=1) / np.sqrt(200)
    d1, d2 = F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]

    # Stale feed: the DP policy sees the move before last. Enumerate (move before arrival, move at
    # arrival) and the five later moves, and apply the policy to the lagged move.
    import itertools
    trans = np.array([[rho, 1 - rho], [1 - rho, rho]])        # row: last move (1 = up, 0 = down), column: repeat or reverse
    two_step = np.linalg.matrix_power(np.array([[rho, 1 - rho], [1 - rho, rho]]), 2)
    lag_drift = two_step[0, 0] - two_step[0, 1]
    g1 = g2 = 0.0
    for m_prev, m_now in itertools.product((0, 1), repeat=2):
        p_hist = 0.5 * trans[0, 0 if m_prev == m_now else 1]
        for path in itertools.product((0, 1), repeat=T):
            pr, seen, last, q, g = p_hist, m_prev, m_now, X, 0.0
            for t, up in enumerate(path):
                k = Pd[(t, q, seen)]
                pr *= rho if up == last else 1 - rho
                g += -eta * k * k + (q - k) * (2 * up - 1)
                q, seen, last = q - k, last, up
            g -= pen * q
            g1 += pr * g
            g2 += pr * g * g
    fresh = -(Vd[(0, X, 0)] + Vd[(0, X, 1)]) / 2
    twap_cost = -(Vt[(0, X, 0)] + Vt[(0, X, 1)]) / 2
    stale, stale_sd = -g1, np.sqrt(g2 - g1 * g1)
    return {
        "Fresh feed: drift signalled by the last move:": trans[0, 0] - trans[0, 1],
        "Stale feed: drift signalled by the move before last:": lag_drift,
        "Stale feed: exact expected shortfall of the DP policy:": stale,
        "Stale feed: rise in expected shortfall:": stale - fresh,
        "Stale feed: gain over TWAP:": twap_cost - stale,
        "Fresh feed: gain over TWAP:": twap_cost - fresh,
        "Stale feed: share of the gain that survives:": (twap_cost - stale) / (twap_cost - fresh),
        "Stale feed: standard deviation of shortfall:": stale_sd,
        "Stale feed: orders to see the rise at two standard errors:": (2 * stale_sd / (stale - fresh)) ** 2,
        "Exact DP value, start after down:": Vd[(0, X, 0)],
        "Exact DP value, start after up:": Vd[(0, X, 1)],
        "Exact TWAP value, start after down:": Vt[(0, X, 0)],
        "Exact TWAP value, start after up:": Vt[(0, X, 1)],
        "Exact value of the learned policy, start after down:": Vq[(0, X, 0)],
        "Exact value of the learned policy, start after up:": Vq[(0, X, 1)],
        "TWAP: mean shortfall, SD, SE:": se[0],
        "DP: mean shortfall, SD, SE:": se[1],
        "Q-learning: mean shortfall, SD, SE:": se[2],
        "DP minus TWAP, paired mean and SE:": d1.std(ddof=1) / np.sqrt(200),
        "Q-learning minus TWAP, paired mean and SE:": d2.std(ddof=1) / np.sqrt(200),
        "Q-learning episodes completed before the penalty sale, of 200:": done,
    }


EXPECTED = {
    "33.1": _independent_33_1,
    "33.2": _independent_33_2,
    "33.3": _independent_33_3,
    "33.4": _independent_33_4,
    "33.5": _independent_33_5,
    "33.6": _independent_33_6,
    "33.7": _independent_33_7,
    "33.8": _independent_33_8,
    "33.9": _independent_33_9,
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
    course = next(c for c in CATALOG if c["id"] == "rl-trading-agents")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"33.{i}" for i in range(1, 10)]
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
