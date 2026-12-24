# Capstone brief: Capstone: a factor-neutral stat-arb book with honest validation

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

Build a factor-neutral stat-arb book on your own computer in Python, with numpy, statsmodels and scikit-learn, using synthetic data generated from a stated seed or market data you are permitted to use, cited with source and dates. Start with the worksheet: change M3's s-score from 0.3 to −1.3, so that it passes the threshold as a long signal, and recompute the weights, the daily and cumulative P&L gross and net of costs, the stop day and the day-5 attribution. Say what moved and why the loss barely changed. Then build the full pipeline (selection, signals, neutral construction, costs and borrow, a capacity estimate and walk-forward evaluation) and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook or test output. No mark depends on profit.

1. **Point-in-time universe.** The universe, dates and data source are stated, and every input is what was known on its date, with no survivorship or look-ahead.
2. **Counted search.** Every configuration tried (lookbacks, thresholds, factor sets, tests) is listed, and a multiple-testing adjustment over that count is reported (Lesson 42.8).
3. **Past data only.** Selection, hedge weights, loadings and thresholds are estimated only on data before each trading date, in a walk-forward loop whose windows are stated (Lessons 4.22 and 5.41).
4. **Exposures over time.** Dollar and factor exposures are reported at every rebalance and between rebalances, with drift shown (Lesson 42.4).
5. **Costs and capacity.** Results are net of spread, impact and borrow, with a capacity estimate (A* and the break-even size) and a stress with doubled costs and a borrow spike (Lesson 42.5).
6. **Break scenario.** At least one injected break, a mean shift or a hedge change, is run, and the monitor's alarm, the stop's result and its overshoot are reported (Lesson 42.6).
7. **Failure and limits.** One specific failure of the book is shown with numbers, and the limitations of the model, the data, the cost assumptions and the tests not run are listed.
8. **Reproducible.** A rerun from a clean environment with the stated seed and package versions reproduces every reported number.

## What a complete submission contains

With M3's s-score at −1.3 the signal is (1.8, −1.6, 1.4, −1.5, 1.3). The coefficients become (−3.6000, 4.0000, −0.3000), and M3's fitted signal is 0.0000, so its whole signal of 1.3 is residual. Scaled to a gross of 100, w = (14.06, −14.06, 15.63, −35.94, 20.31), with zero exposures and a short gross of 50.00, so borrow is still 0.015 a day. The daily P&L per 100 gross is 0.373, 0.289, −0.147, −0.788 and −1.092; cumulative gross P&L is 0.373, 0.663, 0.516, −0.272 and −1.364; net of the 0.10 entry cost and borrow it is 0.258, 0.533, 0.371, −0.432 and −1.539. The stop still fires on day 5 and overshoots to −1.539 before exit costs. On day 5 the factor part is 0.000000 and the residual part is −1.092; position by position, the M2 short loses 0.431, the B1 long 0.267, the B2 short 0.197, the M1 long 0.156 and the M3 long 0.041. Weight moved from M1 (27.18 to 15.63) to M3 (10.68 to 20.31), yet the loss barely changed (−1.364 against −1.424 gross), because days 4 and 5 reversed the residuals of almost every name at once: the break is in the spreads, and the construction only redistributes it. A full-marks submission contains a seeded data generator or a cited data source with dates, a configuration ledger with the multiple-testing adjustment, a walk-forward loop whose estimation windows end before each trading date, an exposure table over time, gross, net and stressed results with A* and the break-even size, a break scenario with the alarm, stop and overshoot, a failure analysis, and a README that reproduces every number from a clean environment. Worked check of criterion 4: at entry B'w = 0 to six decimals, but after four days without rebalancing the worked example's book carries a dollar exposure of −0.277 and a beta exposure of −0.290 per 100 gross, which the report must show and then either rebalance or accept. Worked check of criterion 6: the stop watches net cumulative P&L at each close; in the worked example it fires on day 5 at −1.599, 0.599 beyond its level, because a stop checked at closes cannot exit at its own level after a large move.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
