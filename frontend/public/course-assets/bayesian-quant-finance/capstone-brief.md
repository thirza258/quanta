# Capstone brief: Capstone: a Bayesian research report on a fund universe

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

Build the Bayesian fund report on your own computer with PyMC (or Stan) and ArviZ, for a fund panel whose returns you cite with source and dates, or for a synthetic panel from a generator you document with its seed. Start with the worksheet: Komodo's record lengthens to nine years, so its standard error falls to 2.0, and its revised alpha estimate is 3.6. Recompute the posterior mean of τ and P(τ < 1), the six pooled alphas with standard deviations and probabilities of a positive alpha, the capped predictive allocation, the posterior predictive probability that a replicated Komodo estimate is at least 3.6, and the half-Cauchy sensitivity row; say what changed and why. Then build the full report and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook or output.

1. **Question, data and evidence.** The question, the funds, the factor model behind each alpha, the data sources and dates, and the evidence type (historical, synthetic or calibrated) are stated.
2. **Priors.** Each prior is justified, and a prior predictive check shows that the implied spread of true alphas is plausible for the fund category.
3. **Computation.** Rank-normalized R-hat, bulk-ESS, tail-ESS and the divergence count are reported for every parameter block, with the parameterization and the seeds.
4. **Pooling.** Partial pooling is compared with no pooling and complete pooling for every fund, and the funds that move most are explained by their standard errors.
5. **Posterior predictive checks.** At least one check targets a tail statistic, such as the most extreme fund or a candidate member, and its tail probability is reported.
6. **Model comparison.** PSIS-LOO, or a chronological equivalent for time-ordered data, is reported with the Pareto k̂ values and the standard error of every difference.
7. **Sensitivity.** Results under at least two priors on τ are shown, and every decision that changes (a ranking, a sign, a weight at its cap) is named.
8. **Failure analysis and reproducibility.** A failure section shows one way the model breaks with numbers, seeds and library versions are recorded, and no claim of skill goes beyond the posterior.

## What a complete submission contains

With Komodo at 3.6 ± 2.0 the posterior mean of τ falls slightly to 1.59 and P(τ < 1) rises to 0.406, because the cross-section is now less dispersed. The pooled alphas are Komodo 2.10 (sd 1.43), Banyan 2.09 (1.22), Garuda 1.50 (1.46), Merapi 0.94 (0.88), Toba 0.77 (1.38) and Rinjani 0.71 (1.71), and the probabilities of a positive alpha are 0.955, 0.973, 0.874, 0.858, 0.750 and 0.729. Komodo's pooled alpha barely moves, because its lower estimate is offset by a precision that lets it keep more of that estimate, but its posterior sd falls from 1.83 to 1.43 and its probability of a positive alpha rises from 0.921 to 0.955. With the full predictive covariance the capped weights are 5.25, 10.00 (Banyan, 19.29 without the cap), 5.14, 9.15, 3.92 and 1.58 percent of NAV, a total of 35.03. The predictive probability that a replicated Komodo estimate is at least 3.6 is 0.265, so the model reproduces it. Under the half-Cauchy(0, 1) prior, τ has posterior mean 0.81 and Komodo and Banyan are pooled to 1.70 and 1.73: the leaders' order still depends on the prior. A full-marks submission contains a data file with provenance, a notebook with the prior predictive check, the diagnostics table, the three pooling regimes side by side, the predictive checks, the LOO table with k̂ values, the two-prior comparison with the changed decisions named, the allocation with its caps and assumptions, and a failure section such as the mislabelled-member rerun. It records seeds and versions and states that pooled alphas describe past performance under a model and are not investment advice.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
