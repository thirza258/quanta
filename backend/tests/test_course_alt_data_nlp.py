# ruff: noqa: E731, E741, F841 - reference computations are copied verbatim from the reviewed drafts
"""Independent recomputation of the alt-data-nlp lessons (34.1-34.9).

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


def _independent_34_1():
    import numpy as np

    df = np.array([120, 90, 30, 150, 100, 12], dtype=float)
    idf = np.log(200.0 / df)
    sign = np.array([1, 1, 1, -1, -1, -1], dtype=float)
    docs = {"A": (np.array([4, 3, 0, 3, 2, 0.0]), 500), "B": (np.array([3, 2, 0, 0, 1, 2.0]), 400),
            "C": (np.array([0, 1, 2, 3, 1, 0.0]), 300)}
    out = {
        "LM net tone percent:": (2 - 3) / 40 * 100,
        "General-list net tone percent:": (2 - 6) / 40 * 100,
        "LM polarity:": -1 / 5,
        "General-list polarity:": -4 / 8,
        "Uncertainty share percent:": 3 / 40 * 100,
        "IDF of impairment:": idf[5],
        "Net tone after negation percent:": (3 - 4) / 60 * 100,
    }
    for k, (c, w) in docs.items():
        out[f"Doc {k} net tone percent:"] = float(sign @ c) / w * 100
        out[f"Doc {k} tf-idf tone percent:"] = float((sign * idf) @ c) / w * 100
    score = np.array([-0.12, -0.08, -0.02, 0.05, -0.10, 0.00, -0.06, 0.03, -0.15, -0.04])
    label = np.array([1, 1, 1, 0, 0, 0, 1, 0, 1, 1])
    pred = score < -0.05
    tp = int(np.sum(pred & (label == 1)))
    fp = int(np.sum(pred & (label == 0)))
    fn = int(np.sum(~pred & (label == 1)))
    prec, rec = tp / (tp + fp), tp / (tp + fn)
    out["Threshold -5% precision:"] = prec
    out["Threshold -5% recall:"] = rec
    out["Threshold -5% F1:"] = 2 * prec * rec / (prec + rec)
    out["Threshold -5% SE of precision:"] = np.sqrt(prec * (1 - prec) / (tp + fp))
    out["Flag-everything baseline F1:"] = 2 * 0.6 * 1.0 / 1.6
    return out


def _independent_34_2():
    import numpy as np

    def tone(p, n, w):
        return (p - n) / w * 100

    allp = np.array([-0.85, 0.40, -0.30, 0.25, -0.95, 0.10, -0.45, 0.55, -0.20, -0.70, 0.35, -0.60])
    peers = allp[:7]
    d_qa = tone(32, 64, 3200) - tone(45, 36, 3000)
    sd = peers.std(ddof=1)
    rel = 1 / np.sqrt(2 * (len(peers) - 1))
    e1, e2 = 4 / 20, 9 / 18
    se = np.sqrt(e1 * (1 - e1) / 20 + e2 * (1 - e2) / 18)
    return {
        "Q1 presentation tone percent:": tone(60, 24, 2400),
        "Q2 Q&A tone percent:": tone(32, 64, 3200),
        "Change in Q&A tone, points:": d_qa,
        "Q1 tone gap, points:": tone(33, 20, 1900) - tone(12, 16, 1100),
        "Q2 analyst tone percent:": tone(8, 30, 1200),
        "Q2 tone gap, points:": tone(24, 34, 2000) - tone(8, 30, 1200),
        "SE of the change, points:": se * 100,
        "Change over its SE:": (e2 - e1) / se,
        "Peer sample SD, points:": sd,
        "Peer z-score:": (d_qa - peers.mean()) / sd,
        "z if the SD is one SE higher:": (d_qa - peers.mean()) / (sd * (1 + rel)),
        "z if the SD is one SE lower:": (d_qa - peers.mean()) / (sd * (1 - rel)),
        "Look-ahead z with all 12 peers:": (d_qa - allp.mean()) / allp.std(ddof=1),
        "Peers available at the decision time:": 7.0,
        "Close-to-close return percent:": (46.80 / 50.00 - 1) * 100,
        "Return from transcript availability percent:": (46.80 / 47.00 - 1) * 100,
    }


def _independent_34_3():
    import numpy as np

    a = np.array([12, 8, 0, 3, 2, 4, 6, 5], dtype=float)
    b = np.array([10, 8, 6, 3, 5, 9, 6, 5], dtype=float)
    cos = a @ b / (np.linalg.norm(a) * np.linalg.norm(b))
    jac = np.sum((a > 0) & (b > 0)) / np.sum((a > 0) | (b > 0))
    s = 2 * 31 / (40 + 46)
    return {
        "Dot product:": float(a @ b),
        "Norm of last year:": np.linalg.norm(a),
        "Norm of this year:": np.linalg.norm(b),
        "Cosine similarity:": cos,
        "Jaccard similarity:": jac,
        "Sentence similarity S:": s,
        "Changed-sentence share:": 1 - s,
        "Decision A, latest annual revenue:": 760.0,
        "Decision A, FY2023 revenue by filing date alone:": 812.0,
        "Decision B, FY2023 revenue:": 812.0,
        "Decision C, FY2023 revenue:": 798.5,
        "Growth known on decision B percent:": (812.0 / 760.0 - 1) * 100,
        "Growth from today's data percent:": (798.5 / 760.0 - 1) * 100,
        "Look-ahead error, points:": (798.5 / 760.0 - 812.0 / 760.0) * 100,
        "Amendment change in level percent:": (798.5 / 812.0 - 1) * 100,
    }


def _independent_34_4():
    import numpy as np

    E = np.array([[0.6, 0.5, 0.1], [1.5, 0.6, 0.6], [0.1, 0.2, 0.9], [0.3, 0.8, 0.2]])
    q = np.array([0.7, 0.6, 0.1])
    n = np.linalg.norm(E, axis=1)
    C = (E @ E.T) / np.outer(n, n)
    cq = E @ q / (n * np.linalg.norm(q))
    months = np.arange(2019 * 12 + 1, 2023 * 12 + 13)
    return {
        "Cosine e1-e2:": C[0, 1],
        "Cosine e1-e3:": C[0, 2],
        "Cosine e1-e4:": C[0, 3],
        "Cosine e2-e3:": C[1, 2],
        "Cosine e2-e4:": C[1, 3],
        "Cosine e3-e4:": C[2, 3],
        "Query norm:": np.linalg.norm(q),
        "Top match by dot product: e": float(np.argmax(E @ q) + 1),
        "Top match by cosine: e": float(np.argmax(cq) + 1),
        "Cosine to top dot-product match:": cq[1],
        "Cosine to top cosine match:": cq[0],
        "Chunks needed:": float(np.ceil((3000 - 250) / 225) + 1),
        "Overlap, model A percent:": np.mean(months <= 2024 * 12 + 6) * 100,
        "Overlap, model B percent:": np.mean(months <= 2018 * 12 + 12) * 100,
        "Overlap, model C percent:": np.mean(months <= 2021 * 12 + 6) * 100,
    }


def _independent_34_5():
    import numpy as np

    W = np.array([[1.5, -0.5, 0.8], [-0.4, 1.8, 0.3], [0.0, 0.0, 0.0]])
    b = np.array([-1.0, -1.2, 0.5])
    X = np.array([[3, 0, 1], [0, 2, 0], [0, 0, 0], [1, 1, 1], [0, 0, 1], [1, 1, 0]], dtype=float)
    y = np.array([0, 1, 2, 1, 2, 0])
    Z = X @ W.T + b
    P = np.exp(Z - Z.max(axis=1, keepdims=True))
    P /= P.sum(axis=1, keepdims=True)
    pred = P.argmax(axis=1)
    cm = np.zeros((3, 3))
    np.add.at(cm, (y, pred), 1)
    tp = np.diag(cm)
    prec = tp / cm.sum(axis=0)
    rec = tp / cm.sum(axis=1)
    f1 = 2 * prec * rec / (prec + rec)
    return {
        "H1 probabilities:": P[0, 2],
        "H4 probabilities:": P[3, 2],
        "H6 probabilities:": P[5, 2],
        "Top probabilities:": P[5].max(),
        "F1 earnings:": f1[0],
        "F1 deal:": f1[1],
        "F1 other:": f1[2],
        "Macro-F1:": f1.mean(),
        "Accuracy:": np.mean(pred == y),
    }


def _independent_34_6():
    import numpy as np

    m = np.array([0.95, 0.98, 0.85])
    u = np.array([0.01, 0.20, 0.10])
    ag = np.log2(m / u)
    dis = np.log2((1 - m) / (1 - u))
    G = {"P1": [1, 1, 1], "P2": [1, 1, 0], "P3": [0, 1, 1], "P4": [0, 0, 1]}
    out = {"Name Jaccard P3:": 2 / 3, "Name Jaccard P4:": 1 / 3}
    for k, g in G.items():
        g = np.array(g, dtype=bool)
        w = float(np.where(g, ag, dis).sum())
        odds = (0.02 / 0.98) * 2 ** w
        out[f"{k} weight:"] = w
        out[f"{k} posterior match probability:"] = odds / (1 + odds)
    A = np.zeros((5, 5))
    A[2, 0], A[2, 1], A[3, 2], A[3, 1], A[4, 3], A[4, 2] = 0.4, 0.2, 0.5, 0.1, 0.3, 0.2
    total = sum(np.linalg.matrix_power(A, k) for k in (1, 2, 3))
    e1 = total @ np.array([-0.3, 0, 0, 0, 0])
    e2 = total @ np.array([0, -0.2, 0, 0, 0])
    A24 = A.copy()
    A24[3, 1] = 0.0
    total24 = sum(np.linalg.matrix_power(A24, k) for k in (1, 2, 3))
    e3 = total24 @ np.array([0, -0.2, 0, 0, 0])
    out["S1 shock, full graph total D percent:"] = e1[3] * 100
    out["S1 shock, full graph total C percent:"] = e1[4] * 100
    out["S2 shock, full graph total D percent:"] = e2[3] * 100
    out["S2 shock, full graph total C percent:"] = e2[4] * 100
    out["S2 shock, graph as of 2024 total D percent:"] = e3[3] * 100
    out["S2 shock, graph as of 2024 total C percent:"] = e3[4] * 100
    return out


def _independent_34_7():
    import numpy as np
    from scipy import stats

    rev = np.array([1000, 1020, 1050, 1040, 1070, 1100, 1090, 1130.0])
    same = np.array([400, 406, 421, 414, 431, 438, 440, 449.0])
    raw = same + np.array([0, 0, 0, 0, 80, 85, 86, 90.0])
    gr = rev[1:] / rev[:-1] - 1
    out = {}
    for name, x in (("Same-store", same[1:] / same[:-1] - 1), ("Raw", raw[1:] / raw[:-1] - 1)):
        fit = stats.linregress(x, gr)
        out[f"{name} correlation:"] = fit.rvalue
        out[f"{name} slope:"] = fit.slope
        out[f"{name} slope SE:"] = fit.stderr
    out["Quarter 5 raw car growth percent:"] = (raw[4] / raw[3] - 1) * 100
    out["Composite growth, poor official data percent:"] = 0.5 * 5.0 + 0.5 * 2.0
    out["Composite error SD, poor official data:"] = np.sqrt(1 / (1 / 9 + 1 / 9))
    out["Composite growth, good official data percent:"] = 0.9 * 5.0 + 0.1 * 2.0
    out["Composite error SD, good official data:"] = np.sqrt(1 / (1 + 1 / 9))
    cust = np.array([1.2, -0.8, 2.1, 0.4, -1.5, 0.9, -0.3, 1.8, -1.1, 0.6, 0.2])
    supp = np.array([0.3, 0.9, -0.2, 0.4, -0.5, -0.6, 0.8, 0.3, -0.1, 0.2, -0.7])
    r = np.corrcoef(cust[:-1], supp[1:])[0, 1]
    se = np.sqrt((1 - r * r) / 8)
    out["Lead-lag correlation:"] = r
    out["Lead-lag SE:"] = se
    out["Lead-lag t:"] = r / se
    return out


def _independent_34_8():
    import numpy as np

    pre = np.array([0.12, -0.04, 0.09, 0.15, 0.02, 0.07, -0.06, 0.11, 0.08, 0.01, 0.13, 0.04])
    post = np.array([0.03, -0.08, 0.10, -0.02, 0.05, 0.12, -0.10, 0.04, 0.01, -0.03, 0.09, 0.03])
    se = np.sqrt(pre.var(ddof=1) / 12 + post.var(ddof=1) / 12)
    lags = np.array([3, 4, 3, 5, 4, 12, 3, 4, 6, 4])
    scores = np.array([2, 2, 1, 2, 0, 1, 2, 1])
    return {
        "Backfilled share of first-year rows percent:": 30.0,
        "Sharpe ratio, as first seen:": 0.35,
        "Sharpe ratio, backfilled history:": 0.80,
        "Approximate SE of each Sharpe ratio:": 1 / np.sqrt(5),
        "Share of apparent Sharpe from backfill percent:": (0.80 - 0.35) / 0.80 * 100,
        "Mean IC before:": pre.mean(),
        "SD of IC before:": pre.std(ddof=1),
        "Mean IC after:": post.mean(),
        "SD of IC after:": post.std(ddof=1),
        "SE of decay:": se,
        "t of decay:": (pre.mean() - post.mean()) / se,
        "Deliveries used too early, 4-day embargo:": float(np.sum(lags > 4)),
        "Deliveries used too early, 6-day embargo:": float(np.sum(lags > 6)),
        "Checklist percent:": scores.sum() / 16 * 100,
    }


def _independent_34_9():
    import numpy as np

    mkt = np.array([0.0, 0.2, -0.4, 0.5, 0.1, -0.3, 0.6, 0.0])
    ret = np.array([[0.0, 0.3, 2.6, 1.1, 0.0, -0.2, 0.5, 0.1],
                    [0.0, 0.1, -0.3, 0.4, -3.8, -0.9, 0.7, 0.2],
                    [0.0, 0.4, -0.2, 0.6, 0.3, -2.1, -0.4, 0.3],
                    [0.0, 0.0, -0.5, 0.3, 0.9, 1.7, 0.8, -0.1]])
    ab = ret - mkt
    day0 = np.array([2, 4, 5, 5])
    naive = np.array([2, 3, 5, 4])
    sign = np.array([1, -1, -1, 1])
    idx = np.arange(4)
    car = ab[idx, day0] + ab[idx, day0 + 1]
    signed = sign * car
    sig = sign * ab[idx, day0 + 1]
    sig_n = sign * ab[idx, naive + 1]
    signed_n = sign * (ab[idx, naive] + ab[idx, naive + 1])
    se = signed.std(ddof=1) / 2
    return {
        "E1 two-day CAR percent:": car[0],
        "E2 two-day CAR percent:": car[1],
        "E3 two-day CAR percent:": car[2],
        "E4 two-day CAR percent:": car[3],
        "Mean signed CAR percent:": signed.mean(),
        "SD of signed CAR:": signed.std(ddof=1),
        "SE of mean signed CAR:": se,
        "t of mean signed CAR:": signed.mean() / se,
        "Mean signed CAR, publication-date join percent:": signed_n.mean(),
        "Mean signal return percent:": sig.mean(),
        "SE of mean signal return:": sig.std(ddof=1) / 2,
        "Mean signal return, publication-date join percent:": sig_n.mean(),
    }


EXPECTED = {
    "34.1": _independent_34_1,
    "34.2": _independent_34_2,
    "34.3": _independent_34_3,
    "34.4": _independent_34_4,
    "34.5": _independent_34_5,
    "34.6": _independent_34_6,
    "34.7": _independent_34_7,
    "34.8": _independent_34_8,
    "34.9": _independent_34_9,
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
    course = next(c for c in CATALOG if c["id"] == "alt-data-nlp")
    ids = [m["id"] for m in course["modules"]]
    assert ids == [f"34.{i}" for i in range(1, 10)]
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
