# Capstone brief: Capstone: a chronological, purged deep-learning research pipeline

This brief accompanies the final lesson of the course. The capstone is self-assessed: build it on your own computer, check it against the rubric, and keep your notebook with the evidence for each criterion.

## The assignment

**Part 1: the worksheet.** Set `phi = 0.0`, so the synthetic returns carry no signal, and keep the seed and everything else. Report the up-label share, each fold's model and base-rate log loss, test accuracy and fitted weight, the mean gain over the base rate with its standard error, and the pooled accuracy with its standard error. Explain what the result shows about fitting a model to noise, and why the pipeline's verdict is the right one.

**Part 2: the project.** Build the pipeline in PyTorch on your own computer, on a daily panel of at least 20 assets whose source and dates you cite, or on a synthetic panel from a generator you document with its seed. Predict a label with a stated horizon, such as the sign of the next 5-day return. Score your project against this rubric. Each criterion earns full marks only when its evidence is in your notebook, test output or README.

1. **Point-in-time data.** Every feature carries the time it became available, the universe on each date includes assets that later disappeared, and an automated test shows that each sample uses only data available at its feature date.
2. **Splits.** An expanding or rolling walk-forward purges every training and validation sample whose window reaches the next block; any inner purged k-fold adds a stated embargo; all assets of one date fall on the same side of every split. A test with an unusually long label passes.
3. **Fitting inside the fold.** Scalers, imputers, any pretrained encoder, the calibrator and the conformal quantile are refit in each fold on earlier data, and a test fails if any of them sees a test date.
4. **Model zoo against baselines.** An MLP, a GRU or LSTM, a TCN and a small transformer are compared with the base rate or zero forecast, a linear or ridge model and a gradient-boosted tree, on identical folds and features. Early stopping and hyperparameters use validation blocks only, and a trial ledger lists every configuration tried.
5. **Uncertainty.** An ensemble of at least five seeds reports aleatoric and epistemic variance, and split-conformal intervals report coverage by test block and by volatility regime, with standard errors.
6. **Calibration.** A temperature or Platt calibrator is fitted on a calibration block in each fold, and test-block reliability tables with counts, ECE, log loss and Brier score are reported before and after.
7. **Repeatability.** Seeds and library versions are recorded, every headline number is rerun over at least three seeds with its spread, and a saved model with its preprocessing reproduces the evaluated predictions.
8. **Cost-aware evaluation.** Positions follow a stated rule from the probabilities, net-of-cost returns use a stated cost model and turnover, and per-fold gains over each baseline are reported with standard errors and an explicit list of limitations.

## What a complete submission contains

With φ = 0 the up-label share is 0.4286. Fold 1 (14 training samples) fits weight −0.4742; its model log loss is 0.7213 against a base-rate 0.6931, accuracy 0.5000. Fold 2 (18 samples) fits −0.2128 and scores 0.7050 against 0.6994, accuracy 0.5000. Fold 3 (22 samples) fits −0.0829 and scores 0.8461 against 0.7885, accuracy 0.0000. The mean gain over the base rate is −0.0305 with a standard error of 0.0151, and pooled accuracy is 4 of 12, 0.3333, with a standard error of 0.1361. The model loses to the base rate in every fold: with 14 to 22 samples and no signal, the fitted weight describes noise, and the nonzero weight adds loss out of sample. The weight shrinks toward zero as the training window grows, which is what a spurious fit looks like. The gain is about two standard errors below zero, but three folds and overlapping labels make that standard error rough, so the defensible conclusion is that the model shows no evidence of skill, not that it is reliably harmful. The pipeline reached this verdict because the purge, the training budget fixed in advance and the baseline were honest; choosing the number of training steps or the seed by test-fold score could have produced a positive gain from the same noise. A full-marks project contains a data file with availability timestamps, a split manifest with purge and embargo lengths and the passing long-label test, per-fold tables for every model and baseline with standard errors, the trial ledger, ensemble and conformal results by block and regime, calibration tables, seed spreads, a saved model that reproduces its predictions, net-of-cost results, and a README that states what the evidence does not show.

## Ground rules

- Use fictional data or public data that you cite with its source and retrieval date.
- Report what you measured, on what data, and what you did not test.
- Nothing in this brief is investment advice, and no result here is a performance claim.
