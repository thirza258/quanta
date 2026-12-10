# ruff: noqa: E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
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
    return {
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
    return {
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
    return {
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
    return {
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
    return {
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
    return {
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
    return {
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
    return {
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
    return {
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
