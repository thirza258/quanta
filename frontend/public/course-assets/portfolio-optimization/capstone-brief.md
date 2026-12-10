# Capstone brief: Capstone: a constrained, cost-aware multi-asset optimizer

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

Build the rebalancing engine in Python on your own computer (numpy, scipy and cvxpy), on returns data you cite with source and dates or on synthetic data from a generator you document with its seed. Start with the worksheet: change the research view to "CB beats SBN by 1.5%" and lower the CB cap to 9.0%. Report the posterior excess returns and spread, the uncapped and capped weights, the cap's multiplier and the first-order cost of the now one-point buffer, the volatility and risk shares, the turnover, and the drift that would lift CB to 10% of NAV. Then build the full engine and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook or test output.

1. **Data and timing.** Every series records its source, frequency and dates, and an automated check shows that each rebalance uses only data dated on or before its rebalancing date.
2. **Risk model.** The covariance is shrunk, the target and intensity are stated and justified (the Ledoit–Wolf formula, or a cross-validated choice), and the condition number before and after shrinkage is reported.
3. **Views.** With no views and no binding bounds, a unit test shows that the optimizer returns the reference weights. Each view records its date, portfolio, expected return and confidence, and the posterior is reported beside the equilibrium.
4. **Constraints and certificates.** Long-only, budget, the single-issuer cap with a stated buffer, and the turnover term are all enforced. Every solution is certified by its KKT conditions to within 1e-6, and the multiplier of each binding constraint is reported with its first-order cost.
5. **Costs.** The cost model and its calibration are stated, the rebalance is cost-aware, and turnover and costs per rebalance are reported, with the backtest rerun at half and double the costs.
6. **Walk-forward evaluation.** The engine, 1/N and long-only minimum variance run on the same dates with the same costs. Sharpe ratio, certainty-equivalent return, turnover and maximum drawdown are reported with bootstrap confidence intervals for the differences.
7. **Compliance monitoring.** The issuer weight is checked daily on drifted weights, the number of days above 10% is reported with and without the buffer, and a written rule says what the fund does when the buffer is crossed.
8. **Tests and README.** Tests cover the reference-weight check, the projection (sum and bounds), the KKT certificate and the timing check, and pass from a clean checkout. The README states the limitations, says how the project treats government securities and other holdings under the single-issuer limit and which rule text supports that treatment, says that the regulatory limit must be checked against the consolidated current rules, and says that nothing in the project is investment advice.

## What a complete submission contains

With the view at 1.5%, the posterior excess returns are 4.8023%, 0.5888%, 1.4194% and 1.3902%, and the CB–SBN spread is 0.8014%, again halfway between equilibrium (0.1029%) and the view. Without a cap the optimizer holds 43.69%, 30.94%, 8.43% and 16.94%, so the stronger view pushes CB further over the limit. With the 9.0% cap the weights are 45.48%, 35.15%, 10.36% and 9.00%. The cap's multiplier rises to 0.006961, so the one-point buffer costs about 0.006961 × 0.01, or 0.70 basis points of objective a year, to first order. The volatility is 10.6209%, the risk shares are 80.78%, 10.11%, 6.03% and 3.08%, and turnover from the current 45/35/10.2/9.8 is 1.60%. With CB flat, the other sleeves would have to fall by 10.99% to lift it to 10% of NAV, or CB would have to outperform the fund by 11.11%: twice the room the 9.5% cap left. A stronger view raised the multiplier, so the buffer's cost grows exactly when the view leans hardest on the capped asset. A full-marks submission contains a data file with provenance, a notebook with the weights, multipliers, risk shares, costs and walk-forward results for all three strategies with confidence intervals, the daily compliance log with its breach counts, a test suite that runs green, and a README with the limitations. Worked check of criterion 4 for the variant: the three uncapped sleeves share one gradient, and CB's gradient exceeds it by the multiplier, 0.006961 ≥ 0, so the solution is optimal for the stated problem.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
