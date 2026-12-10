# Capstone brief: Capstone: a yield-curve construction and bond valuation platform

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

Build the platform in Python on your own computer (numpy and scipy, optionally QuantLib), with a quotes file of your own construction or public par yields cited with source and date. Start by changing the worksheet's 10-year quote from 4.90% to 5.00%. Recompute the discount factors, the 10-year bond's price, the portfolio's analytic and bump DV01s and the key-rate DV01s, and the NS grid, and say what a single quote change did to your choice of $\lambda$. Then build the full platform and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook or test output.

1. **Conventions.** Every input records instrument, coupon frequency, compounding, day count, settlement and source; every printed rate states its compounding.
2. **Exact bootstrap.** All inputs reprice within 1e-8 per 100 of face, checked by an automated test for at least two interpolation methods.
3. **Forward sanity.** Forwards on a fine grid are all positive, and the largest jump at a node is reported and explained.
4. **Parametric fit.** NS (and optionally NSS) is fitted with a grid over the decay parameter, the RMSE profile is shown, and the residual at every input is reported in basis points.
5. **Pricing.** Bond prices on both curves agree with QuantLib or a hand calculation to 1e-6 per 100, and the differences between curves are reported in cents per 100.
6. **Risk.** Analytic and bump-and-reprice DV01s agree to within the size of the cubic term; key-rate DV01s sum to the parallel DV01; the par-quote DV01 is reported and the difference explained.
7. **Scenarios.** Parallel ±100bp, a twist and a curvature move are reported by full repricing beside their first-order estimates.
8. **Tests and README.** A test suite covering criteria 2, 3, 5 and 6 passes from a clean checkout, and the README states the limitations: a single curve, no credit or optionality, no bid–ask, the interpolation and extrapolation choices, and the timing of the quotes.

## What a complete submission contains

With the 10-year quote at 5.00%, the 1- to 7-year discount factors are unchanged, and the 8-, 9- and 10-year factors become 0.681241, 0.643166 and 0.607218. The 7- to 10-year annual forwards rise from 5.5087% to 5.9201%, a jump of about 47bp at the 7-year node. The 10-year bond is worth 92.1444, and the portfolio USD 25,589,014.88. The analytic DV01 is USD 11,562.6029 and the bump DV01 USD 11,562.6037. The key-rate DV01s are USD 2,469.65, 5,718.74 and 3,374.22, summing to USD 11,562.60; the 5-year key moves slightly because its tent covers the 8- and 9-year cash flows. The NS grid changes shape: the RMSE is now lowest at λ = 0.7 (2.568bp) on a flat valley from 0.5 to 0.8, and λ = 1.3 gives 3.389bp. One quote moved the chosen λ from 1.3 to 0.7 and raised the best-fit RMSE from 0.568bp to 2.568bp. A decay parameter chosen once and frozen is therefore a model assumption to monitor, not a constant. A full-marks submission contains a quotes file with provenance, a README listing the conventions and limitations, a test suite that runs green, a notebook with the curves, forwards, residuals, RMSE profile, prices on both curves, the DV01 and key-rate tables and the scenario results, and a short paragraph explaining each difference between estimates. Worked check of criterion 2 for the variant: the 10-year par condition is 5.00 × (sum of the ten discount factors) + 100 × d(10) = 5.00 × 7.855639 + 100 × 0.607218 = 39.278196 + 60.721804 = 100.000000. The unrounded residual is about 3e-14 per 100, far inside the 1e-8 tolerance. Worked check of criterion 6: the bump DV01 exceeds the analytic DV01 by USD 0.0008, which equals the cubic term Σ t³ CF d(t) h³/6 with h = 1bp. The difference is the approximation error the theory predicts, not a coding error.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
