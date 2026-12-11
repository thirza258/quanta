"""Two-sample statistics for distribution drift: Kolmogorov–Smirnov and PSI.

- `ks_statistic(a, b)` is the two-sample Kolmogorov–Smirnov statistic
  D = sup_x |F_a(x) - F_b(x)| of the two empirical distribution functions. It equals
  `scipy.stats.ks_2samp(a, b).statistic` (tested).
- `ks_critical(alpha, n, m)` is the large-sample rejection bound
  c(alpha) * sqrt((n + m) / (n * m)) with c(alpha) = sqrt(-ln(alpha / 2) / 2): D above it
  rejects "same distribution" at level alpha. The bound is deterministic, so a stored
  result does not depend on which p-value method a SciPy release picks.
- `psi(reference, recent, buckets)` is the population stability index
  sum_j (p_j - q_j) * ln(p_j / q_j), where q_j is the reference share and p_j the recent
  share in bucket j. The buckets are the reference sample's quantiles (deciles by
  default), with repeated edges merged, so integer volumes with ties still give valid
  buckets. A share of zero makes the index infinite, so the index is computed on
  smoothed shares (count + 1/2) / (n + k/2) for k buckets (`PSI_SMOOTHING`); the
  table reports the raw shares. A bucket empty in both samples is left out, so
  samples with the same shares have an index of 0.
- `psi_critical(alpha, k, n, m)` is the index's no-drift bound
  chi2_{1-alpha, k-1} * (1/n + 1/m). With no drift, n * m / (n + m) times the index is
  close to chi-squared with k - 1 degrees of freedom, so the index alone grows as the
  samples shrink: about 0.17 on average for 250 reference and 60 recent values, already
  above the conventional 0.1. The drift rule flags an index only above both the
  conventional threshold and this bound. A simulation of 20,000 no-drift pairs of
  lognormal samples (250 and 60, 1,000 and 250 values, 10 buckets) found 0.8% to 0.9%
  above the bound at alpha 0.01 and 0.12% to 0.14% at alpha 0.001.

docs/DATA_LAB.md gives the thresholds the drift rule uses and their sources.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

PSI_SMOOTHING = 0.5


def _sample(values) -> np.ndarray:
    array = np.sort(np.asarray(list(values), dtype=float))
    if not len(array):
        raise ValueError("a sample needs at least one value.")
    return array


def ks_statistic(a, b) -> float:
    """D = sup |F_a - F_b| over the pooled values (where the supremum is reached)."""
    x, y = _sample(a), _sample(b)
    grid = np.concatenate([x, y])
    fx = np.searchsorted(x, grid, side="right") / len(x)
    fy = np.searchsorted(y, grid, side="right") / len(y)
    return float(np.max(np.abs(fx - fy)))


def ks_coefficient(alpha: float) -> float:
    """c(alpha) = sqrt(-ln(alpha / 2) / 2): 1.358 at 0.05, 1.628 at 0.01, 1.949 at 0.001."""
    return math.sqrt(-math.log(alpha / 2) / 2)


def ks_critical(alpha: float, n: int, m: int) -> float:
    return ks_coefficient(alpha) * math.sqrt((n + m) / (n * m))


def psi_table(reference, recent, buckets: int = 10) -> dict:
    """The PSI with its buckets: `edges` (inner bucket bounds; bucket j holds values in
    (edges[j-1], edges[j]]), the raw `reference` and `recent` shares, the number of
    buckets `k` after merging repeated edges, and `psi` on the smoothed shares."""
    ref, rec = _sample(reference), _sample(recent)
    edges = np.unique(np.quantile(ref, np.arange(1, buckets) / buckets))
    count = len(edges) + 1
    cq = np.bincount(np.searchsorted(edges, ref, side="left"), minlength=count)
    cp = np.bincount(np.searchsorted(edges, rec, side="left"), minlength=count)
    # A bucket empty in both samples says nothing; smoothing it would make identical
    # distributions differ. The index sums over the k buckets either sample uses.
    used = (cq + cp) > 0
    k = int(used.sum())
    qs = (cq[used] + PSI_SMOOTHING) / (len(ref) + PSI_SMOOTHING * k)
    ps = (cp[used] + PSI_SMOOTHING) / (len(rec) + PSI_SMOOTHING * k)
    value = float(np.sum((ps - qs) * np.log(ps / qs)))
    return {
        "psi": value,
        "k": k,
        "edges": [float(e) for e in edges],
        "reference": [float(v) for v in cq / len(ref)],
        "recent": [float(v) for v in cp / len(rec)],
    }


def psi(reference, recent, buckets: int = 10) -> float:
    return psi_table(reference, recent, buckets)["psi"]


def psi_critical(alpha: float, k: int, n: int, m: int) -> float:
    """The no-drift bound chi2_{1-alpha, k-1} * (1/n + 1/m); 0 with a single bucket."""
    if k < 2:
        return 0.0
    return float(stats.chi2.ppf(1 - alpha, k - 1)) * (1 / n + 1 / m)


def histogram(reference, recent, bins: int = 20) -> dict:
    """Both samples' shares over common, equal-width bins (for the drift view)."""
    ref, rec = _sample(reference), _sample(recent)
    edges = np.histogram_bin_edges(np.concatenate([ref, rec]), bins=bins)
    q, _ = np.histogram(ref, bins=edges)
    p, _ = np.histogram(rec, bins=edges)
    return {
        "edges": [float(e) for e in edges],
        "reference": [float(v) for v in q / len(ref)],
        "recent": [float(v) for v in p / len(rec)],
    }
