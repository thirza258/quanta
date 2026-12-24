# Capstone brief: Capstone: a forecasting competition with honest out-of-sample evaluation

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

Run a forecasting competition on your own computer with statsmodels and arch, using either vintages of a real macroeconomic series from the Philadelphia Fed real-time data set (cite the series, vintages and download date) or synthetic data with a published seed. Start with the worksheet: change the local level's signal-to-noise ratio from 0.5 to 2.0 and report the validation MSEs and forecast standard deviations, the estimated combination weight, and the holdout MSEs, CRPS values, combination MSEs and HLN statistic. Say whether the more adaptive local level changes any conclusion. Then build the full competition and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook, log or test output.

1. **Protocol first.** Target, vintage, horizon, estimation scheme, models, scores, combination rule, test and holdout are written down and dated before any model is fitted.
2. **Real-time information.** Each origin uses the vintage available on its date, or the report states plainly that revised data are used and what that may hide.
3. **Benchmarks and breadth.** A naive benchmark and at least three model classes (for example ARIMA, a state-space model and a factor or MIDAS model) are run through the same loop.
4. **Point and density scores.** MSE and a proper density score (CRPS or log score) are reported, with coverage at several levels or a PIT histogram.
5. **Valid tests.** Diebold–Mariano statistics use a HAC variance and the HLN correction, nested pairs use Clark–West, and an MCS is reported when more than two models compete.
6. **Combination.** Equal weights are the pre-registered default, and any estimated weights are scored on the holdout beside them.
7. **One look.** Every attempted model and setting is in the log, and the holdout is scored once, by a script that reads the frozen log.
8. **Failure analysis and reproducibility.** Losses are broken down by period with an explanation of the worst ones, and seeds, package versions and data vintages make the results reproducible from a clean environment.

## What a complete submission contains

With signal-to-noise ratio 2.0 only the local level changes. Its validation MSE becomes 0.0981 (random walk 0.0967, AR(1) 0.1562) and its forecast standard deviation 0.3131. The AR(1)–local-level error correlation falls to 0.9396 and the estimated weight on the AR(1) to −0.8401; in validation the combination scores 0.0828 against 0.1217 for equal weights. On the holdout the local level's MSE is 0.1164 and its CRPS 0.2045 (random walk 0.0950 and 0.1840, AR(1) 0.0798 and 0.1672), its 80% coverage drops to 2 of 4, the estimated combination scores 0.1792 and equal weights 0.0929, and the HLN statistic for the AR(1) against the local level is −1.2355. Some numbers improve and one worsens, but the conclusions that matter stay. The local level's holdout MSE falls from 0.1197 to 0.1164 and its CRPS from 0.2055 to 0.2045, and equal weights improve from 0.0979 to 0.0929, now ahead of the random walk's 0.0950; the local level's coverage, however, drops from 3 to 2 of 4. The single-model ranking is unchanged (AR(1), random walk, local level), no difference is significant, and the estimated weight still loses to equal weights. Because the ratio was changed after seeing the holdout, these gains are exactly the kind of result the protocol forbids a team to claim: a new ratio would have to be chosen on validation data and tested on a fresh holdout. A full-marks submission contains the dated protocol, a data folder with vintages and their sources, a forecast log written by the loop, a scoring script that reads only the log, tables of point and density scores with coverage, DM/HLN, Clark–West and MCS results, the equal-weight comparison, a by-period loss plot with notes on the worst periods, and an environment file. Worked check of criterion 5: for the AR(1) against the local level on the lesson's holdout, the squared-error differentials average −0.0399 with variance 0.000790, so DM = −0.0399/sqrt(0.000790/4) = −2.8352 and HLN = −2.8352 × sqrt(3/4) = −2.4554, below 3.1824 in absolute value. Worked check of criterion 6: the estimated weight of −1.4384 gives a holdout MSE of 0.2032 against 0.0979 for equal weights, so the pre-registered default wins.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
