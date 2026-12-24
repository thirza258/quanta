# Capstone brief: Capstone: audit and reproduce a fictional published strategy

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

Write Cedar's audit report on a fictional strategy whose data you generate yourself.

**Start with the worksheet.** Suppose a realistic cost is 0.08% a month instead of 0.12%, and the six dropped months, rebuilt net of costs, read −0.9, 0.4, −0.6, 0.8, −0.7 and 0.5 percent. Recompute every step of the chain, the DSR at N = 1 and N = 40, and the linked 36-month figure, and say whether the verdict changes.

**Then run the project.** Generate the data with this script (NumPy 2.5.3 gave a SHA-256 for `ret` that begins `6a2b989ab8f44bee`; record yours, because a different NumPy version, build or machine may produce a different stream):

```python
import hashlib
import numpy as np

rng = np.random.default_rng(4343)
T, LIVE, N = 144, 24, 60                    # backtest months, live months, slots in the universe
rho, beta, vol = 0.9, 0.004, 0.08           # score persistence, score effect, idiosyncratic volatility
M = T + LIVE
score = np.empty((M, N))                    # score published at the end of month t (first release)
restated = np.full((M, N), np.nan)          # that score as restated, published in month t + 6 (5% of cells)
ret = np.empty((M, N))                      # return in month t on positions set at the end of month t - 1
sec = np.empty((M, N), dtype=int)           # security id in each slot during month t
delisted = np.zeros((M, N), dtype=bool)     # True in the month a security delists (return -0.60)
s = rng.standard_normal(N)
ids = np.arange(N)
next_id = N
for t in range(M):
    b = beta if t < T else 0.0              # the live months carry no true score effect
    r = b * s + vol * rng.standard_normal(N)
    out = rng.random(N) < 0.02 / (1.0 + np.exp(1.7 * s))   # about 1% a month; low scores delist more
    r = np.where(out, -0.60, r)
    ret[t], sec[t], delisted[t] = r, ids, out
    if t > 0:                               # restate 5% of last month's scores toward this month's surprise
        flip = rng.random(N) < 0.05
        restated[t - 1] = np.where(flip, score[t - 1] + 0.5 * (r - b * score[t - 1]) / vol, np.nan)
    s = rho * s + np.sqrt(1 - rho ** 2) * rng.standard_normal(N)
    s = np.where(out, rng.standard_normal(N), s)            # an entrant takes each delisted slot
    ids = ids.copy()
    ids[out] = np.arange(next_id, next_id + int(out.sum()))
    next_id += int(out.sum())
    score[t] = s
print(np.__version__, hashlib.sha256(ret.tobytes()).hexdigest()[:16])
np.savez("kestrel_hmq.npz", score=score, restated=restated, ret=ret, sec=sec, delisted=delisted)
```

The strategy holds, each month, the top fraction q of names ranked by the average of each security's last L published scores, equally weighted, with L in {1, 3, 6, 12} and q in {0.10, 0.15, …, 0.55}: 40 variants. The reference figures rest on five conventions. Turnover is the sum of the absolute changes in target weights, security by security, buys plus sells, with no adjustment for drift, and costs are 25 bp per unit of turnover. The first month of any evaluation pays for building the portfolio from cash. A security with fewer than L published scores, such as an entrant, averages the scores it has. Kestrel's variant and start month are chosen jointly, as the pair with the highest Sharpe ratio. The 24 live months are actual results (first-release scores, delisting returns kept and costs charged) and start from cash at month 144. Build Kestrel's version with all six planted switches: restated scores used as if known, delisting returns dropped (a held name that delists vanishes from that month's average), zero costs, the best of the 40 variants, the best start month among months 12, 15, …, 45, and the 24 live months linked to the backtest. Then build your own audit from a specification you write first. Optionally, register a single-asset analogue at `/research`, reproduce it and export its note. Score your report against this rubric; each criterion earns full marks only when its evidence is in the report or its appendix, and no mark depends on the verdict being favourable to the strategy.

1. **Pre-analysis plan.** Dated and fingerprinted before any result, fixing the hypothesis, universe, start rule, metric, trial family, decision rule and stop rule.
2. **Reproduction.** Kestrel's pipeline reproduces its headline from the generated data, with the NumPy version, seed, data digest and environment recorded and the reproduction verdict stated.
3. **Six defects, each with its effect.** Restatement, delistings, costs, variant selection, start date and linking are each found and quantified, cumulatively in a stated order and one at a time.
4. **Trial count and deflation.** The 40 trials are disclosed, the DSR is reported at N = 1 and N = 40 with the trial spread, and Holm or Romano–Wolf is applied across the variants.
5. **Point-in-time and delisting checks.** First-release and restated scores are compared, every delisting return is kept, and the timing of each input is checked against the decision date.
6. **Presentation.** Theoretical and live results appear separately, costs are shown with their basis, and the report makes no claim of compliance with any standard.
7. **What would change the verdict.** The report states the evidence that would move it to `trust` or `inconclusive`, including how many live years a powered test would need, and lists its limitations.
8. **Rerunnable.** A second person or a clean environment reruns the plan, script and lockfile and obtains the same digests and figures.

## What a complete submission contains

Worksheet variant: the chain is 1.82 claimed, 1.62 after (b), 0.89 after (c), 0.68 after costs of 0.08% (an effect of −0.21) and 0.54 with the six dropped months (−0.14), on a rebuilt mean of 0.1853% a month with skewness −0.578 and kurtosis 2.292. The DSR is 0.787 at N = 1 and 0.203 at N = 40; the live record is still −1.02, and the linked 36-month figure 0.36. The verdict does not change: the claim as stated does not survive, and deflation for 40 trials leaves no support. Project, reference implementation (NumPy 2.5.3, data digest beginning 6a2b989ab8f44bee): Kestrel's pipeline picks L = 1, q = 0.15 and a start at month 45, for an annualized Sharpe ratio of 1.43. Removing the defects cumulatively gives 1.12 with first-release scores, 1.02 with delisting returns kept, 0.85 with costs and 0.66 with the start fixed at month 12. One at a time from the corrected 0.66: restated scores alone give 0.96, dropped delisting returns 0.82, zero costs 0.84 and the late start 0.85, while Kestrel's chosen variant gives 0.66 against 0.38 for the variant a plan fixed in advance (L = 6, q = 0.20). Linking behaves differently: Kestrel's linked record, 1.35, sits slightly below its backtest's 1.43, but it presents 24 live months whose true score effect is zero inside a 1.35 record; on their own, starting from cash at month 144, those months show 0.97 (0.98 if the backtest portfolio is carried into them), by luck, since the generator gives the score no effect then. Across the 40 honest variants the Sharpe ratios run from −0.53 to 0.67 with a spread of 0.32. The chosen variant's DSR falls from 0.98 at N = 1 to 0.45 at N = 40, and Holm over the 40 variants gives the best one (t = 2.22, a normal two-sided p-value of 0.026; Student's t with 131 degrees of freedom gives 0.028) an adjusted p-value of 1.00. How robust the design is, measured on seeds 4344 to 4363 with each switch applied alone to the corrected result: restated scores flattered in 19 of 20 (seed 4361 reverses, by −0.022); missing delisting returns in 19 (seed 4348 ties, because no held name delisted); zero costs in all 20; the late start in 14 (seeds 4346, 4350, 4351, 4352 and 4357 tie because Kestrel's best start was month 12, and seed 4359 reverses); the variant choice in 11 (seeds 4344, 4345, 4346, 4351, 4355, 4357, 4358, 4361 and 4363 reverse); and linking raised the live record in all 20. Your figures will differ in detail, so report what your data show. Verdict: reject the claim as stated, and call the underlying effect inconclusive. The generator does contain a modest true effect in the backtest months, which an honest 132-month audit cannot establish at the 0.95 bar once the 40 trials are counted: that is the difference between rejecting a claim and finding no effect. A full-marks report contains the dated plan with its digest, the reproduction with versions and digests, a table of every correction cumulative and one at a time, the DSR at both trial counts with Holm or Romano–Wolf results, the point-in-time and delisting checks, separate theoretical and live tables with costs, a section on what would change the verdict with a power calculation (for a true Sharpe ratio of 0.66 about 18 years of live data for 80% power), the limitations, and a note that a second person reran it.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
