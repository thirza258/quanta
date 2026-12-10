# ruff: noqa: E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the deep-learning-finance lessons (32.1-32.9).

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


def _independent_32_1():
    import numpy as np

    x = np.array([0.8, -0.5])
    y = 0.25
    theta0 = np.array([0.4, -0.6, 0.3, 0.8, 0.1, -0.2, 0.7, -0.5, 0.05])

    def forward(t):
        W = t[:4].reshape(2, 2)
        h = np.tanh(W @ x + t[4:6])
        return h, float(t[6:8] @ h + t[8])

    def loss(t):
        return 0.5 * (forward(t)[1] - y) ** 2

    # Every gradient by central finite differences, not by the chain rule.
    eps = 1e-6
    grad = np.array([(loss(theta0 + eps * e) - loss(theta0 - eps * e)) / (2 * eps) for e in np.eye(9)])
    h, yhat = forward(theta0)
    after = loss(theta0 - 0.1 * grad)
    p = 1.0 / (1.0 + np.exp(-yhat))
    a_raw = 0.4 * 0.8 - 0.6 * 25 + 0.1
    return {
        "Hidden activation 1:": h[0],
        "Hidden activation 2:": h[1],
        "Prediction:": yhat,
        "Loss:": loss(theta0),
        "Gradient v1:": grad[6],
        "Gradient v2:": grad[7],
        "Gradient output bias:": grad[8],
        "Gradient w11:": grad[0],
        "Gradient w12:": grad[1],
        "Gradient w21:": grad[2],
        "Gradient w22:": grad[3],
        "Gradient b1:": grad[4],
        "Gradient b2:": grad[5],
        "Loss after one SGD step:": after,
        "First-order predicted loss change:": -0.1 * float(grad @ grad),
        "Probability of an up day:": p,
        "Cross-entropy loss:": -np.log(p),
        "Tanh slope, scaled input:": 1 - h[0] ** 2,
        "Unscaled pre-activation 1:": a_raw,
        "Noise-only expected in-sample R-squared percent:": 8 / 250 * 100,
    }


def _independent_32_2():
    import numpy as np
    from scipy.special import expit

    x = np.array([0.5, -1.0, 1.5, 0.2])
    # LSTM as matrix algebra: rows are the f, i, g, o blocks.
    Wx = np.array([0.5, 0.8, 1.0, 0.6])
    Uh = np.array([0.2, -0.3, 0.4, 0.1])
    def lstm(bias):
        h = c = 0.0
        fs = []
        for xt in x:
            pre = Wx * xt + Uh * h + np.array([bias, 0.0, 0.0, 0.2])
            f, i, o = expit(pre[0]), expit(pre[1]), expit(pre[3])
            g = np.tanh(pre[2])
            c = f * c + i * g
            h = o * np.tanh(c)
            fs.append(f)
        return h, c, float(np.prod(fs[1:]))

    h, c, fprod = lstm(3.0)
    flow = lstm(1.0)[2]
    # GRU in PyTorch's convention.
    hg = 0.0
    for xt in x:
        r = expit(0.7 * xt + 0.3 * hg)
        z = expit(-0.4 * xt + 0.5 * hg + 0.5)
        n = np.tanh(0.9 * xt + r * 0.6 * hg)
        hg = (1 - z) * n + z * hg
    # Plain RNN Jacobian product by finite differences on h1.
    def h4_from(h1):
        hh = h1
        for xt in x[1:]:
            hh = np.tanh(xt + 0.9 * hh)
        return hh
    h1 = np.tanh(x[0])
    eps = 1e-7
    rnn = (h4_from(h1 + eps) - h4_from(h1 - eps)) / (2 * eps)
    rets = np.array([0.4, -0.3, 0.6, -0.2, 0.1, 0.5, -0.4, 0.3, -2.1, 1.8, -2.5, 2.2])
    tr = rets[:8]
    return {
        "LSTM final hidden state:": h,
        "LSTM final cell state:": c,
        "GRU final hidden state:": hg,
        "Plain RNN dh4/dh1:": rnn,
        "LSTM direct cell path dc4/dc1:": fprod,
        "Plain RNN factor per step:": rnn ** (1 / 3),
        "LSTM forget factor per step:": fprod ** (1 / 3),
        "Plain RNN factor over 60 steps:": rnn ** 20,
        "LSTM forget factor over 60 steps:": fprod ** 20,
        "Forget bias 1.0, dc4/dc1:": flow,
        "Forget bias 1.0, factor per step:": flow ** (1 / 3),
        "Forget bias 1.0, factor over 60 steps:": flow ** 20,
        "LSTM layer parameters:": 4 * (8 * 3 + 8 * 8 + 2 * 8),
        "GRU layer parameters:": 3 * (8 * 3 + 8 * 8 + 2 * 8),
        "Day 9 z-score, training scaler:": (rets[8] - tr.mean()) / tr.std(),
        "Day 9 z-score, full-sample scaler:": (rets[8] - rets.mean()) / rets.std(),
        "Day 3 z-score, training scaler:": (rets[2] - tr.mean()) / tr.std(),
        "Day 3 z-score, full-sample scaler:": (rets[2] - rets.mean()) / rets.std(),
    }


def _independent_32_3():
    import numpy as np

    x = np.array([0.3, -0.5, 0.8, 0.1, -0.9, 0.4, 1.2, -0.2])

    def tcn(series):
        # Layer 1 by np.convolve with left zero padding; layer 2 reads h[t] and h[t-2].
        pre = np.convolve(series, [0.6, -0.4])[: len(series)] + 0.1
        h = np.maximum(pre, 0.0)
        h_lag2 = np.concatenate([[0.0, 0.0], h[:-2]])
        return h, 0.5 * h + 0.7 * h_lag2 + series

    h, y = tcn(x)
    xp = x.copy()
    xp[3] = 1.1
    moved = np.abs(tcn(xp)[1] - y) > 1e-12
    xq = x.copy()
    xq[7] = 0.8
    early = int((np.abs(tcn(xq)[1] - y)[:7] > 1e-12).sum())
    out = {f"Day {t} TCN output:": y[t] for t in range(8)}
    out.update({f"Day {t} layer-1 output:": h[t] for t in range(8)})
    out.update({
        "Receptive field in days:": 1 + 1 * (1 + 2),
        "Outputs moved by a change on day 3:": int(moved.sum()),
        "Causal TCN, earlier outputs moved by day 7:": early,
        "Centred day 6 output before and after:": -0.4 * xq[5] + 0.6 * xq[6] + 0.3 * xq[7],
        "Layers for 252 days, one conv per layer, k = 2:": int(np.ceil(np.log2(252))),
        "Blocks for 252 days, two convs per block, k = 3:": int(np.ceil(np.log2((252 - 1) / 4 + 1))),
        "Receptive field reached, two convs per block:": 1 + 4 * (2 ** 6 - 1),
    })
    return out


def _independent_32_4():
    import numpy as np
    from scipy.special import softmax

    X = np.array([[0.5, -0.2], [-1.0, 0.4], [0.8, 0.9], [0.3, -0.6]])
    WQ = np.array([[0.6, -0.2], [0.3, 0.8]])
    WK = np.array([[0.5, 0.4], [-0.3, 0.7]])
    WV = np.array([[1.0, 0.2], [-0.5, 0.6]])

    def attn(Xm, causal):
        S = (Xm @ WQ) @ (Xm @ WK).T / np.sqrt(2)
        if causal:
            S = np.where(np.triu(np.ones((4, 4)), 1) > 0, -np.inf, S)
        A = softmax(S, axis=1)
        return A, A @ (Xm @ WV)

    A, O = attn(X, False)
    Ac, Oc = attn(X, True)
    pos = np.arange(4)
    pe = np.stack([np.sin(pos), np.cos(pos)], axis=1)
    perm = [2, 0, 1, 3]
    Op = attn(X + pe, False)[1]
    Ops = attn(X[perm] + pe, False)[1]
    n_patch = (336 - 16) // 8 + 1
    return {
        "Day 2 unmasked weights:": A[1, 3],
        "Day 2 unmasked output:": O[1, 1],
        "Day 2 unmasked weight on days 3 and 4:": A[1, 2] + A[1, 3],
        "Day 2 causal weights:": Ac[1, 3],
        "Day 3 causal weights:": Ac[2, 3],
        "Day 3 causal output:": Oc[2, 1],
        "Day 4 causal row sum:": Ac[3].sum(),
        "Day 4 causal output:": Oc[3, 1],
        "Day 4 output, shuffled order, no encoding:": attn(X[perm], False)[1][3, 1],
        "Day 4 output, original order, with encoding:": Op[3, 1],
        "Day 4 output, shuffled order, with encoding:": Ops[3, 1],
        "Patch tokens, length 16, stride 8:": n_patch,
        "Reduction factor:": 336 ** 2 / n_patch ** 2,
        "Patch tokens with PatchTST end padding:": (336 + 8 - 16) // 8 + 1,
        "Reduction factor with end padding:": 336 ** 2 / ((336 + 8 - 16) // 8 + 1) ** 2,
    }


def _independent_32_5():
    import numpy as np
    from scipy.special import expit, softmax

    a = np.array([0.5, -1.2, 0.8])
    W2 = np.array([[0.4, 0.1, -0.3], [-0.2, 0.5, 0.2], [0.3, -0.4, 0.6]])
    W1 = np.array([[0.5, -0.2, 0.1], [0.3, 0.4, -0.5], [-0.1, 0.2, 0.6]])
    W4 = np.array([[0.6, 0.0, 0.2], [-0.3, 0.5, 0.0], [0.1, 0.1, 0.4]])
    W5 = np.array([[0.7, 0.1, 0.0], [0.0, 0.8, -0.2], [0.2, 0.0, 0.5]])
    pre = W2 @ a + np.array([0.2, -0.1, 0.3]) + np.array([0.0, 0.1, -0.1])
    eta2 = np.where(pre > 0, pre, np.expm1(pre))
    eta1 = W1 @ eta2
    g = expit(W4 @ eta1)
    s = a + g * (W5 @ eta1)

    def layer_norm(v):
        return (v - v.mean()) / np.sqrt(v.var() + 1e-5)

    out = layer_norm(s)
    w = softmax([1.2, -0.3, 0.4])
    y = np.array([0.4, -1.1, 0.2, 1.6, -0.3, -2.0, 0.7, 0.1])
    med = np.array([0.1, 0.0, 0.1, 0.2, 0.0, -0.1, 0.1, 0.0])
    half = np.array([1.0, 1.0, 1.4, 1.4, 1.2, 1.6, 1.6, 1.2])

    def pinball(q, f):
        e = y - f
        return np.mean(np.maximum(q * e, (q - 1) * e))

    def total(k):
        return pinball(0.1, med - k * half) + pinball(0.5, med) + pinball(0.9, med + k * half)

    lo, hi = med - half, med + half
    return {
        "ELU layer eta2:": eta2[2],
        "Linear layer eta1:": eta1[2],
        "GLU gates:": g[2],
        "Residual sum:": s[2],
        "Residual mean and sd:": s.std(),
        "GRN output after LayerNorm:": out[2],
        "Closed-gate limit, LayerNorm of the input:": layer_norm(a)[2],
        "Selection weights:": w[2],
        "Selected combination:": w @ np.array([0.9, -0.4, 0.2]),
        "Mean pinball loss q=0.1:": pinball(0.1, lo),
        "Mean pinball loss q=0.5:": pinball(0.5, med),
        "Mean pinball loss q=0.9:": pinball(0.9, hi),
        "Total pinball loss per day:": total(1.0),
        "Days inside the 10-90 interval:": int(((y >= lo) & (y <= hi)).sum()),
        "Narrow forecast, total pinball loss per day:": total(0.5),
        "Coverage standard error at 80 percent, 8 days:": np.sqrt(0.16 / 8),
    }


def _independent_32_6():
    import numpy as np
    from scipy.special import softmax

    def nce(sims, tau=0.1):
        p = softmax(np.array(sims) / tau)
        return -np.log(p[0]), p

    clean, pc = nce([0.8, 0.3, 0.1, -0.2])
    adj, pa = nce([0.8, 0.78, 0.1, -0.2])
    excl, _ = nce([0.8, 0.1, -0.2])
    E = np.array([[0.9, 0.2], [-0.6, 0.3], [0.7, 0.5], [-0.2, -0.4], [0.4, -0.1], [0.1, 0.6],
                  [0.8, 0.0], [-0.8, -0.2], [0.3, 0.4], [-0.1, -0.5], [0.6, -0.3], [-0.4, 0.2]])
    lab = np.array([1, 0, 1, 0, 1, 0, 1, 0, 0, 1, 1, 0])
    tr, te = slice(0, 8), slice(8, 12)
    m1 = E[tr][lab[tr] == 1].mean(axis=0)
    m0 = E[tr][lab[tr] == 0].mean(axis=0)
    # Nearest-centroid rule by distances, not by the linear form.
    d1 = ((E - m1) ** 2).sum(axis=1)
    d0 = ((E - m0) ** 2).sum(axis=1)
    pred = (d1 < d0).astype(int)
    acc = (pred[te] == lab[te]).mean()
    return {
        "InfoNCE loss, clean negatives:": clean,
        "Probability on the positive:": pc[0],
        "Gradient on the positive similarity:": (pc[0] - 1) / 0.1,
        "Gradient on the first negative:": pc[1] / 0.1,
        "Mutual-information bound log(N) - loss, clean:": np.log(4) - clean,
        "InfoNCE loss, adjacent-day negative:": adj,
        "Gradient on the adjacent-day negative:": pa[1] / 0.1,
        "Mutual-information bound, adjacent-day negative:": np.log(4) - adj,
        "InfoNCE loss, neighbour excluded:": excl,
        "Up-day centroid:": m1[1],
        "Down-day centroid:": m0[1],
        "Training accuracy:": (pred[tr] == lab[tr]).mean(),
        "Test accuracy:": acc,
        "Test accuracy standard error:": np.sqrt(acc * (1 - acc) / 4),
    }


def _independent_32_7():
    import numpy as np
    from scipy.stats import beta

    mu = np.array([0.20, 0.05, 0.30, -0.10, 0.15])
    var = np.array([1.10, 0.90, 1.30, 1.00, 1.20])
    epi = mu.var()                 # population variance, divisor M
    total = var.mean() + epi
    # MC dropout by enumerating masks as a 4 x 2 matrix.
    a = np.array([0.7 * 0.616909, 0.5 * 0.345214])
    masks = np.array([[0, 0], [1, 0], [0, 1], [1, 1]]) * 2.0
    outs = 0.05 + masks @ a
    cal = np.array([0.42, 1.35, 0.18, 0.77, 2.10, 0.95, 0.31, 1.62, 0.58, 1.08])
    k = int(np.ceil(11 * 0.8))
    qhat = np.sort(cal)[k - 1]
    test = np.array([0.35, 0.90, 1.70, 0.55, 2.40, 1.10, 0.20, 1.95, 0.80, 1.30])
    se = np.sqrt(0.16 / 10)
    cov = beta(k, 11 - k)          # coverage given the calibration set
    e_binvar = cov.expect(lambda c: c * (1 - c)) / 10
    tot_sd = np.sqrt(e_binvar + cov.var())
    return {
        "Mixture mean:": mu.mean(),
        "Epistemic variance (spread of member means):": epi,
        "Total predictive variance:": total,
        "Epistemic share percent:": epi / total * 100,
        "Total predictive sd:": np.sqrt(total),
        "MC-dropout mean:": outs.mean(),
        "MC-dropout variance:": outs.var(),
        "Conformal rank k:": k,
        "Conformal quantile q-hat:": qhat,
        "Exact coverage k/(n+1) percent:": k / 11 * 100,
        "Naive rule coverage percent:": 8 / 11 * 100,
        "Test days covered:": int((test <= qhat).sum()),
        "Coverage gap in standard errors:": ((test <= qhat).mean() - 0.8) / se,
        "Days covered after a volatility rise:": int((1.5 * test <= qhat).sum()),
        "Gap after the rise in standard errors:": ((1.5 * test <= qhat).mean() - 0.8) / se,
        "Calibration-set coverage sd, Beta(k, n+1-k):": cov.std(),
        "Coverage sd over 10 days, both sources:": tot_sd,
        "Gap after the rise, both sources:": ((1.5 * test <= qhat).mean() - cov.mean()) / tot_sd,
    }


def _independent_32_8():
    import numpy as np
    from scipy.special import expit

    zc = np.array([2.4, -1.8, 1.2, 3.0, -0.6, 0.9, -2.5, 1.8, 0.3, -1.2, 2.1, -0.2])
    yc = np.array([1, 1, 0, 1, 1, 0, 0, 0, 1, 0, 1, 0])
    zt = np.array([1.5, -2.2, 2.8, 0.4, -0.9, 1.1, -1.6, 2.0])
    yt = np.array([1, 0, 0, 1, 0, 1, 1, 0])

    def ece(z, y, T):
        p = expit(z / T)
        b = np.digitize(p, [1 / 3, 2 / 3])
        return sum(abs(y[b == k].mean() - p[b == k].mean()) * (b == k).mean() for k in range(3) if (b == k).any())

    def nll(z, y, T):
        p = expit(z / T)
        return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))

    grid = 0.5 + 0.05 * np.arange(91)
    T = grid[np.argmin([nll(zc, yc, t) for t in grid])]
    p1 = expit(2.4 / T)
    high = expit(zc) >= 2 / 3
    conf = np.maximum(expit(zc), 1 - expit(zc))
    bt = np.digitize(conf, [1 / 3, 2 / 3])
    return {
        "High bin mean probability and frequency:": yc[high].mean(),
        "ECE before scaling, calibration fold:": ece(zc, yc, 1.0),
        "NLL before scaling, calibration fold:": nll(zc, yc, 1.0),
        "Top-label ECE, calibration fold:": sum(abs(((zc > 0) == (yc == 1))[bt == k].mean() - conf[bt == k].mean()) * (bt == k).mean() for k in range(3) if (bt == k).any()),
        "Fitted temperature:": T,
        "NLL after scaling, calibration fold:": nll(zc, yc, T),
        "ECE after scaling, calibration fold (in-sample):": ece(zc, yc, T),
        "Test ECE before scaling:": ece(zt, yt, 1.0),
        "Test ECE after scaling:": ece(zt, yt, T),
        "Test NLL before and after:": nll(zt, yt, T),
        "Test Brier before and after:": np.mean((expit(zt / T) - yt) ** 2),
        "Test accuracy (unchanged by scaling):": np.mean((zt > 0) == yt),
        "Day 1 probability raw and scaled:": p1,
        "Day 1 even-money Kelly fraction raw and scaled:": 2 * p1 - 1,
    }


def _independent_32_9():
    from math import cos, log, pi, sqrt

    import numpy as np

    state = 20261210
    vals = []
    prev = 0.0
    for t in range(30):
        state = (1103515245 * state + 12345) % 2147483648
        u1 = (state + 0.5) / 2147483648
        state = (1103515245 * state + 12345) % 2147483648
        u2 = (state + 0.5) / 2147483648
        prev = 0.3 * prev + sqrt(-2 * log(u1)) * cos(2 * pi * u2)
        vals.append(prev)
    r = np.array(vals)
    y = (r[1:29] + r[2:30] > 0).astype(float)

    def fold(s):
        ntr = s - 2
        x = r[:ntr]
        m, sd = x.mean(), x.std()
        z = (x - m) / sd
        yt = y[:ntr]
        base = yt.mean()
        w = b = 0.0
        for _ in range(100):
            e = 1 / (1 + np.exp(-(w * z + b))) - yt
            w, b = w - 0.5 * (e * z).mean(), b - 0.5 * e.mean()
        p = 1 / (1 + np.exp(-(w * (r[s:s + 4] - m) / sd + b)))
        yy = y[s:s + 4]
        ll = -(yy * np.log(p) + (1 - yy) * np.log(1 - p)).mean()
        llb = -(yy * np.log(base) + (1 - yy) * np.log(1 - base)).mean()
        return ntr, sd, w, b, ll, llb, ((p > 0.5) == (yy == 1)).sum()

    F = [fold(s) for s in (16, 20, 24)]
    g = np.array([f[5] - f[4] for f in F])
    acc = sum(f[6] for f in F) / 12
    kept = len([i for i in range(28) if not (5 <= i <= 17)])
    return {
        "Synthetic returns, days 0-4 (percent):": r[4],
        "Up-label share, 28 samples:": y.mean(),
        "Fold 1 training samples after purge:": F[0][0],
        "Fold 1 train-only scaler mean and sd:": F[0][1],
        "Fold 1 weight and bias:": F[0][3],
        "Fold 1 model log loss:": F[0][4],
        "Fold 1 base-rate log loss:": F[0][5],
        "Fold 3 model log loss:": F[2][4],
        "Fold 3 base-rate log loss:": F[2][5],
        "Mean log-loss gain over the base rate:": g.mean(),
        "Standard error of the mean gain:": g.std(ddof=1) / np.sqrt(3),
        "Pooled test accuracy, 12 days:": acc,
        "Pooled accuracy standard error:": np.sqrt(acc * (1 - acc) / 12),
        "Full-sample scaler mean and sd (leaky):": r[:28].std(),
        "Purged k-fold, block 2 training samples kept:": kept,
    }


EXPECTED = {
    "32.1": _independent_32_1,
    "32.2": _independent_32_2,
    "32.3": _independent_32_3,
    "32.4": _independent_32_4,
    "32.5": _independent_32_5,
    "32.6": _independent_32_6,
    "32.7": _independent_32_7,
    "32.8": _independent_32_8,
    "32.9": _independent_32_9,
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
    course = next(c for c in CATALOG if c["id"] == "deep-learning-finance")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"32.{i}" for i in range(1, 10)]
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
