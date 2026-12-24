# Capstone brief: Capstone: an FX hedging and carry research report

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

Capstone project brief. Start with the worksheet: change the stressed correlation from +0.3 to +0.1 and the roll cost from 3 to 5 basis points a month. Recompute the best grid hedge ratio under each correlation, the volatility of h = 0.4 under the stressed correlation, and the carry overlay's full-year and calm-window Sharpe ratios after costs, and say how each change moves the recommendation.

Then, on your own computer, write a reproducible FX hedging and carry research report for a home currency and a foreign asset of your choice (for example, a rupiah investor holding US equities). Use data you cite, with dates and vintages, or a documented synthetic generator with its seed. Build hedged and unhedged returns with forwards, measure the cross-currency basis for at least one pair, test a carry rule out of sample with costs, stress a devaluation or a correlation reversal, and write the report for a reader who did not build it. Self-assess it against this rubric; each criterion earns full marks only when its evidence is in your report or its code.

1. **Conventions and data.** Every rate is stated as BASE/QUOTE with value dates, day counts and settlement currency, and every data source is cited with its dates, or the generator is documented with its seed.
2. **Forward and basis arithmetic.** At least one forward, one implied basis and one synthetic rate reproduce by hand from the stated inputs, with the sign convention named.
3. **Hedge ratio.** The ratio is estimated with a stated window and frequency, shown with a confidence band or rolling range, and recomputed under a reversed correlation, with the volatility at each.
4. **Carry results.** Mean, sample volatility, Sharpe ratio, g1 skewness, maximum drawdown and the worst month are reported excluding and including that month, in sample and out of sample.
5. **Costs.** Bid/ask or roll costs are applied to every hedge and carry trade, and their effect on each headline figure is shown.
6. **Liquidity.** The cash or margin a hedge demands under a stated currency shock is computed and compared with available liquidity.
7. **Failure scenario.** At least one named scenario (a correlation reversal, a crash month or a devaluation) is worked with numbers, and its effect on the recommendation is stated.
8. **Evidence and claims.** Every figure is labelled theoretical, calibrated, synthetic or historical, and the report makes no claim that the hedge or the overlay will earn money.

## What a complete submission contains

Worksheet variant: with the stressed correlation at +0.1 the minimum-variance ratio is 1 + 0.1 × 2 = 1.2, so the best grid choice is still the full hedge at 16.00%, while h = 0.4 shows 17.16% instead of 18.03%; under −0.3 the best grid ratio stays 0.4 at 15.26%. A milder stress narrows the penalty for h = 0.4 but does not change its direction. A roll cost of 5 basis points a month (0.60% a year) lowers the full-year Sharpe ratio to 0.21 and the calm-window ratio to 2.65, so the overlay's case rests even more on the calm months. A full-marks report built on the worksheet's inputs would then include the following. (1) Conventions: USD/ORN as francs per dollar and USD/IDR as rupiah per dollar, simple ACT/360 money-market rates, 90-day and 360-day tenors, synthetic data labelled as such. (2) Basis: parity forward 1.6020 against a market forward of 1.6010, basis −25.00 basis points under the Du–Tepper–Verdelhan sign, synthetic dollar rate 4.2523%, and ORN 100,000 less on a USD 100 million forward sale than parity suggests. (3) Hedge ratio: minimum variance at h = 0.4 with 15.26% volatility under a correlation of −0.3; under +0.3 the best capped choice is h = 1 at 16.00%, while h = 0.4 shows 18.03%, so the recommendation is a range with a correlation trigger, not a point. (4) Carry: 12.37% mean, 4.45% volatility and a Sharpe ratio of 2.78 over eleven calm months against 2.80%, 10.47% and 0.27 over twelve, g1 skewness −2.21, drawdown 8.54%, compounded return 11.85% against 2.30%. (5) Costs: a roll cost of 3 basis points a month lowers the full-year mean to 2.44% and the Sharpe ratio to 0.23, and the calm-window ratio to 2.70. (6) Liquidity: a 1,500-rupiah jump calls for IDR 6,000,000,000 at h = 0.4 and IDR 15,000,000,000 at a full hedge, to be compared with the fund's cash. (7) Failure: the correlation reversal and the crash month, each with the numbers above. (8) Evidence: all worksheet figures are synthetic; a report on real data would label its historical inputs and cite them, and state that none of the results predicts profits.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
