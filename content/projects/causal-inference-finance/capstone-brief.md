# Capstone brief: Capstone: a causal study of a fictional policy shock

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

Start with a data correction: stock A's month-6 spread was mis-keyed and is 10.3 bps, not 8.3. Recompute the unit-level changes, the DiD, the event path, the placebo, the standard error, the t-statistic and its p-value with 2 degrees of freedom, the robustness value, the six randomization DiDs and both randomization p-values, and say what one cell did to the conclusion. Then, on your own computer, write a causal study of a fictional policy shock, with data you generate (state the seed) or data you cite with source and date, and score it against this rubric. Each criterion earns full marks only when its evidence is in your report or your code.

1. **Estimand and graph before estimation.** The estimand (ATE, ATT, LATE or a local effect) and its population are stated, and the DAG and adjustment set are shown, in a plan dated before any outcome was examined.
2. **Design and assumptions.** The design follows from how treatment was assigned, and every identifying assumption is listed with a concrete way it could fail in your setting and the evidence for or against it.
3. **Main estimate with honest uncertainty.** The estimate has standard errors clustered at the level of assignment, the number of clusters is reported, and a randomization p-value with its floor is given when clusters are few.
4. **Falsification.** At least two placebo tests (outcome, date or pre-trend) are reported with estimates, uncertainty and power, including any that failed.
5. **Sensitivity or bounds.** A robustness value benchmarked against observed covariates, Lee bounds for differential attrition, or a parallel-trends breakdown value is reported, and the conclusion is stated as the violation it survives.
6. **Alternative estimator.** At least one alternative baseline, estimator or design is reported beside the main one, and any gap is explained rather than averaged away.
7. **Reproducibility.** One command regenerates every number from the raw data or the stated seed; data provenance is recorded; package versions are pinned.
8. **Scope of conclusions.** Conclusions are limited to the identified population and period, say what the design cannot rule out, and contain no investment advice.

## What a complete submission contains

With stock A's month-6 spread at 10.3 bps, A's post-period mean is 9.95 and its change is −0.85 bps; B, C and D are unchanged at −2.05, 1.375 and 1.55. The DiD becomes (−0.85 − 2.05)/2 − (1.375 + 1.55)/2 = −2.9125 bps. The event path is 0.1, 0.0, 0.35, 0.0 and −2.8 bps through month 5 and now −2.8 bps in month 6. The placebo is still 0.125 bps, because the pre-period did not change. The treated changes now differ by 1.2 bps, so their sample variance is 0.72 and the standard error is √(0.72/2 + 0.0153/2) = 0.6064 bps; t = −4.803, with a two-sided p-value of 0.0407 from Student's t with 2 degrees of freedom, and the robustness value is 0.926. The six randomization DiDs are −2.9125, 0.5125, 0.6875, −0.6875, −0.5125 and 2.9125 bps; the observed value is still the most negative, so the one-sided p-value stays 1/6 = 0.1667 and the two-sided 1/3 = 0.3333. One cell moved the estimate by 0.5 bps and the t-statistic from −25.7 to −4.8, and pushed the t-based p-value from 0.0015 to 0.0407, while the randomization p-value did not move at all: it sat at the design's floor both times. A full-marks study contains a dated plan with the estimand and DAG, a design section that names each assumption and its threat, the main estimate with clustered standard errors and the cluster count, randomization inference with its floor, two or more placebos with power, a sensitivity analysis, an alternative estimator with the gap explained, a repository that regenerates every number from a seed, and a conclusion limited to the identified population. Worked check of criterion 3 for the variant: with four clusters, a t-based p-value of 0.0407 would pass at 5% while the exact randomization p-value of 0.1667 cannot, so the report must present both and explain that the second is the one the design can support, and only as a benchmark unless the treated stocks were drawn at random.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
