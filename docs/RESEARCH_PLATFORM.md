# Research platform

The research platform turns a backtest into a registered experiment. A learner states a hypothesis, declares the data, the strategy and a parameter grid, and runs it. The run then tries to disprove its own result with out-of-sample validation, parameter and cost stress, benchmarks, overfitting statistics and a look-ahead test, and a research red team summarizes what survived. Every run is fingerprinted so it can be repeated and compared, and an experiment exports as a Markdown or HTML research note. The platform's motto is *Don't just backtest it. Try to break it.*

Every backtest goes through the same long/cash engine the Strategy lab and the courses use, `domain/analytics.py::backtest`; nothing in the platform re-implements execution. Strategy code runs only in the existing sandbox. Results describe simulated, educational experiments. A run grades how thoroughly a claim was tested, not whether to invest in it: **research quality is not investment quality.**

The registry at `/research` is separate from **Saved experiments** at `/experiments`, which keeps Strategy lab snapshots in workspace state.

The data lab ([DATA_LAB.md](DATA_LAB.md), milestone M4) adds a point-in-time security store with corporate actions, adjusted views, as-of universes and quality rules, on a labelled synthetic fixture. A run can read one member of an as-of universe from it ([M4 data lab](#m4-data-lab)).

The risk lab ([RISK_LAB.md](RISK_LAB.md), milestone M11) adds owner-scoped portfolios, VaR and ES by historical, parametric and seeded Monte Carlo methods, and hypothetical stress scenarios. Its results are simulated or hypothetical, and a portfolio can link a completed research run or be built from a data lab universe snapshot.

## The research loop

1. **Register.** Give a title and a hypothesis of 12 to 2,000 characters. The hypothesis is stamped with the time it was registered. It can be rewritten, and is re-stamped, until the first run completes; after that it is locked, so a claim cannot be refitted to its result. What was learned goes in the conclusion instead.
2. **Declare.** Choose the dataset, the strategy code and its parameter grid, costs, and validation settings (see [Experiment specification](#experiment-specification)).
3. **Run.** A background job runs every configuration and tries to break the result (see [What a run does](#what-a-run-does)).
4. **Read the red team.** Twelve checks each pass, warn, fail or are skipped, add up to a research-risk level, and name the lesson that teaches them.
5. **Document.** Record a conclusion, the limitations and a decision: `trust`, `reject` or `inconclusive`.
6. **Reproduce.** Rerun the current run's frozen specification. The platform compares the fingerprints of both runs and their outputs.
7. **Export.** Download the research note as Markdown or standalone HTML.

The frontend has three routes. **Research Registry** in the sidebar's Research platform group opens the first.

| Route | Purpose |
| --- | --- |
| `/research` | The owner's experiments, most recently updated first, with lifecycle status, research risk and headline metrics |
| `/research/new` | Register an experiment: hypothesis, dataset, strategy code or a template, parameter grid, costs and validation settings. `?edit=<id>` reopens an existing experiment's specification; **Edit specification** on the experiment page links there. |
| `/research/:experimentId` | One experiment, in sections: Overview, Validation, Robustness, Red team, Notebook and Provenance. It shows an active run's progress, **Reproduce** reruns the current run, and the research note exports as Markdown or HTML. |

**Validate in research** carries a strategy from the Strategy lab into `/research/new`, with its code, dataset configuration and title. The link appears in the Strategy lab sandbox and on each saved experiment.

`frontend/src/features/research/model/registry.ts` holds the typed contract for the API those pages use.

## What a run does

The work happens in this order.

1. **Admission.** Starting a run (creating an experiment with `run: true`, `POST …/runs`, or a rerun) passes the `research` rate limit, the owner's one-active-run check and the queue cap. Both checks read the job table, so they hold across processes (see [M3 jobs and workers](#m3-jobs-and-workers)).
2. **Versioning.** The strategy source is registered as a strategy version. The prior-trial count is taken from the owner's earlier completed runs of the same strategy name, or copied from the original run for a rerun. The run is stored as `queued` with a frozen copy of the specification, together with its job, and the request returns 202. A worker claims the job and runs steps 3 to 10.
3. **Data** (stage `data`). The market-data provider describes and loads the bars. The bars are hashed, and the dataset version is registered or reused.
4. **Strategies** (stage `strategies`). The base configuration runs first, on its own. If it fails, the run fails with the sandbox's message. If the grid declares parameters but the code declares `strategy(data)`, the run fails with: `strategy(data) ignores the parameter grid. Declare strategy(data, params) and read values such as params["fast"].` The remaining jobs then run in parallel, in this order:
   - the base configuration on histories cut short, for the look-ahead test;
   - every other configuration on the full history;
   - the base configuration on each alternative synthetic path.

   An error in another configuration is a failed trial: the run continues without it (see below). An error on an alternative path fails the run. An error on a shortened history counts as a look-ahead failure instead.

   A **failed configuration** keeps its place in the grid, with no signals and no metrics. It still counts as a trial in the deflated Sharpe ratio (with an undefined Sharpe ratio). It is never selected by the train/test split or by walk-forward, it is left out of the probability of backtest overfitting, and its point on the parameter surface has null metrics. The results then carry `failed_configurations`, a list of `{index, params, error}`. The key is present only when a configuration failed, so the results of every other run, and the digests of stored runs, are unchanged.
5. **Headline.** The look-ahead comparison runs first. Then the base configuration is backtested, with buy-and-hold and a trend baseline beside it.
6. **Validation** (stage `validation`). The train/test split runs, then walk-forward selection unless it is switched off, then [nested walk-forward](#nested-walk-forward-m6) when the specification sets it.
7. **Robustness** (stage `robustness`). This stage covers the parameter surface and stability score, transaction-cost stress, and alternative market paths.
8. **Diagnostics** (stage `diagnostics`). This stage covers the trial count, the deflated Sharpe ratio, the probability of backtest overfitting, the random-timing test and profit concentration.
9. **Red team** (stage `red team`). The checks and the research-risk level are computed.
10. **Storage.** The run stores its results, provenance, summary and duration. A rerun also stores its comparison with the original run. The status becomes `completed`, and the process writes one structured log line.

Progress is reported as completed steps out of a total. The total is the number of configurations, plus the number of look-ahead cut points, plus the number of alternative paths, plus 4 (one step each for validation, robustness, diagnostics and the red team). The defaults give 12 + 3 + 5 + 4 = 24 steps.

Everything after the sandbox calls is deterministic. The same specification and the same data give the same results, byte for byte.

A run stores:

- its results as one JSON document. This includes every configuration's metrics, the headline equity curve and the stitched walk-forward curve, each downsampled to at most 600 points that always include the first and last bar. It also keeps the first 1,000 trades with the total trade count, and the base configuration's printed output, cut to 4,000 characters;
- its provenance;
- a summary of research risk, validity, the configuration count and five metrics (CAGR, Sharpe, maximum drawdown, turnover, total return).

Per-bar signals and daily return series are not stored. A rerun recomputes them.

## Writing strategies

A strategy is a Python function named `strategy`:

```python
def strategy(data, params):
    # Trend rule: hold while the fast average is above the slow one.
    fast = sma(data["close"], params["fast"])
    slow = sma(data["close"], params["slow"])
    return fast > slow
```

- **Signature.** Declare either `strategy(data)` or `strategy(data, params)`; any other number of arguments is refused. With a parameter grid, the function must accept `params`. In the Strategy lab sandbox, which has no grid, `params` is an empty dictionary.
- **Return value.** Return one Boolean (or 0/1) per bar, or a single Boolean for every bar. `True` means long and `False` means cash. Fractional weights, shorts and multiple assets are outside this backtester.
- **Timing.** A signal computed at a bar's close acts at the next bar's open, so using the current close is legitimate.
- **`data`.** These series are available: `open`, `high`, `low`, `close`, `volume`, `returns`, `sma_50` and `sma_200`.
  - `returns` is the close-to-close return, with 0 on the first bar.
  - `sma_50` is the trailing mean over the dataset's `window` setting, which defaults to 50.
  - `sma_200` is the 200-bar trailing mean.
  - Both averages use the partial-window warm-up described below.
- **`params`.** This is a dictionary with one number per grid parameter, for example `params["fast"]`. Parameter values must be finite numbers.
- **Runtimes.** In the guided runtime (the default), `data` maps names to numeric series, and the documented Python subset applies (see the [README](../README.md#python-execution)). In the optional Docker runtime, `data` is a pandas DataFrame, the helpers return pandas Series, and `np` and `pd` are predefined.

### Trailing-window helpers

Both runtimes provide eight helpers. Each reads only the current and earlier bars. On the first bars, before a full window exists, each uses the observations available so far. This partial-window warm-up matches the `sma_50` and `sma_200` columns. The window `n` must be a whole number from 1 to 10,000; `shift` also accepts 0.

| Helper | Value at bar *i* | First bars (fewer than *n* earlier values) |
| --- | --- | --- |
| `sma(series, n)` | Mean of the last *n* values | Mean of every value so far |
| `ema(series, n)` | `α·x[i] + (1 − α)·ema[i − 1]`, with `α = 2 / (n + 1)` | Seeded with the first value |
| `highest(series, n)` | Highest of the last *n* values | Highest so far |
| `lowest(series, n)` | Lowest of the last *n* values | Lowest so far |
| `change(series, n)` | `x[i] / x[i − n] − 1` | Measured from the first value, so 0 on the first bar |
| `shift(series, n)` | `x[i − n]`, the value *n* bars ago | The first value, repeated |
| `stdev(series, n)` | Population standard deviation of the last *n* values | Over the values so far; 0 on the first bar |
| `zscore(series, n)` | `(x − sma) / stdev` over the last *n* values, or 0 when that deviation is at most 1e-12 | Over the values so far, so 0 on the first bar |

A negative `shift` is refused, because it would read bars that have not happened yet. The guided message is `shift() only looks back: a negative lag would read bars that have not happened yet.` `change` refuses an earlier value of zero in both runtimes (`change() divides by an earlier value of zero.`). The helpers make a rule causal only if the rest of the code is causal too. A statistic computed over the whole series, such as its mean or maximum, still sees the future. The [look-ahead test](#look-ahead-truncation-test) exists to catch that.

### Templates

The options endpoint returns four templates. The first is also the default specification, named "Trend rule".

| Template | Rule | Grid | Base |
| --- | --- | --- | --- |
| `trend` · Moving-average crossover | `sma(close, fast) > sma(close, slow)` | fast ∈ {10, 20, 30, 50} × slow ∈ {100, 150, 200} (12) | fast 20, slow 150 |
| `momentum` · Time-series momentum | `change(close, lookback) > threshold` | lookback ∈ {21, 63, 126, 189, 252} × threshold ∈ {0, 0.02, 0.05} (15) | lookback 126, threshold 0 |
| `reversion` · Z-score mean reversion | `zscore(close, window) < −entry` | window ∈ {10, 20, 40, 60} × entry ∈ {0.5, 1, 1.5, 2} (16) | window 20, entry 1 |
| `channel` · Donchian channel midline | `close > (highest(high, lookback) + lowest(low, lookback)) / 2` | lookback ∈ {20, 40, 60, 100, 150} (5) | lookback 60 |

### Declared features

An experiment may declare feature columns in `spec.features` (`backend/quanta/domain/features.py`). Each is `{name, kind, window, source}`: `kind` is one of `sma`, `ema`, `momentum`, `volatility`, `zscore`, `rsi` or `lag`, `source` is `close` (the default), `volume` or `returns`, and `window` is 1 to 504 bars. Quanta computes each column from the bars and adds it to the `data` the strategy receives, beside the standard columns, so `data["mom_20"]` reads it. At most 16 features; names are lower-case identifiers that must not reuse a standard column.

Every feature is causal: its value at bar t uses bars 0 to t only. Before a window fills it uses the bars it has, or a stated neutral value (0 for momentum, volatility and z-score, 50 for RSI, the first value for a lag); it never reads ahead. `test_features.py` checks every kind against an independent pandas calculation and checks causality by dropping later bars.

The declaration is part of the configuration: it is in `config_sha256` and the execution configuration id, so two runs that saw different features are different configurations. Unset, it is left out of the specification and of the digest, so every stored specification keeps its fingerprint. The composer keeps a declared list when an experiment is edited; declaring new features is done in the API body for now.

## Experiment specification

An experiment's specification has four parts. The API validates every field.

| Part | Field | Default | Bounds and rules |
| --- | --- | --- | --- |
| Dataset | `kind` | `synthetic` | `synthetic` or `historical`; historical requires `params.symbol` |
| | `params` | GBM, μ 8%, σ 20%, 3 years, seed 42, window 50 | The sandbox's dataset parameters: models `gbm`, `merton`, `heston`, `regime`; the five named scenarios; years 1–30; seed 0–2³²−1; window 2–252 |
| Strategy | `name` | `Trend rule` | 1–80 characters; strategy versions and the trial history are kept per name |
| | `code` | The trend template | 1–20,000 characters |
| | `parameters` | fast {10, 20, 30, 50}, slow {100, 150, 200} | At most 3 parameters, each named `^[a-z][a-z0-9_]{0,23}$`. Each has 1–12 distinct finite values within ±1,000,000. The grid is capped at 60 configurations. An empty list gives one configuration. |
| | `base` | fast 20, slow 150 | Must name grid parameters and use one of their values. A parameter left out takes its middle value, at index ⌊count/2⌋. Sending `parameters` without `base` gives every parameter its middle value; the `fast` 20 / `slow` 150 default applies only when neither is sent. |
| Costs | `capital` | 100,000 | 100 to 1e9 |
| | `commission_bps` | 5 | 0–500, per fill |
| | `slippage_bps` | 3 | 0–500, per fill |
| Validation | `split` | 0.7 | 0.5–0.9; the in-sample share of the train/test split |
| | `walk_forward` | `true` | |
| | `train_bars` | 252 | 126–5,040 |
| | `test_bars` | 126 | 63–2,520 |
| | `anchored` | `false` | Rolling or anchored training windows |
| | `permutations` | 200 | 0–500; random re-timings, where 0 switches the test off |
| | `seed_paths` | 5 | 0–10; alternative synthetic paths, where 0 switches them off |
| | `nested` | absent | Opt-in [nested walk-forward](#nested-walk-forward-m6). Absent or `null` switches it off, and is then left out of the stored specification. An object turns it on; its fields are below. |
| | `nested.inner_train_bars` | 126 | 42–2,520 |
| | `nested.inner_validation_bars` | 63 | 21–1,260 |
| | `nested.inner_anchored` | `false` | Rolling or anchored inner training windows |
| | `nested.embargo_bars` | 5 | 0–63; must be shorter than `inner_train_bars` |
| | `nested.label_horizon_bars` | 0 | 0–63; must be shorter than `inner_train_bars` |

The grid expands in row-major order: the last parameter varies fastest. Synthetic data uses the sandbox generators on a weekday calendar starting 2 January 2020, with 252 bars per year; a 3-year dataset has 756 bars. Historical data is the **first** `years × 252` bars of the imported Parquet file, ordered by time. It is not the most recent stretch.

Market data goes through one provider interface, so a strategy never knows where its bars came from:

- `MarketDataProvider` in `services/market_data.py` declares `kind`, `symbols()`, `describe(params)` and `bars(params)`.
- `SyntheticProvider` generates bars from their parameters.
- `ParquetProvider` reads imported files through DuckDB.

Imported history is never replaced with generated data.

## Execution and metrics

The backtester is long or cash.

- **Entries.** A buy commits all cash at the next open: `shares = cash / (open × (1 + slippage) × (1 + commission))`.
- **Exits.** A sell exits at `open × (1 − slippage)` less commission.
- **End of data.** The last position is marked to the final close and is not liquidated.
- **Full-history backtests** start in cash.
- **Buy-and-hold** starts invested at the first open and pays its entry costs.
- **Windows** cut from a longer history pass `prior_signal`, the signal from the close before the window. This is a keyword-only argument of `analytics.backtest`, and its default keeps the old behaviour. With it, the window's first open acts as the uncut backtest would have.

Metrics come from `analytics.summarize`, extended in `domain/research/metrics.py`.

**Return conventions.** Daily returns include the starting capital as the first point. There are 252 periods a year. Sharpe and Sortino are measured in excess of a 3% annual risk-free rate, which is `1.03^(1/252) − 1` per day. Undefined values are `null`.

| Metric | Definition |
| --- | --- |
| Total return, CAGR | Final equity against starting capital; CAGR over `bars / 252` years |
| Sharpe, Sortino | Annualized excess return over the standard deviation, or over the downside deviation |
| Maximum drawdown, Calmar | Largest fall from a running peak that includes the starting capital; CAGR divided by that drawdown |
| Volatility | Sample standard deviation of daily returns × √252 |
| Turnover | Notional traded (buys and sells) ÷ average equity ÷ years, in times per year |
| Win rate, profit factor | Over closed round trips |
| Exposure | Share of bars that hold a position, decided by the previous close's signal |
| Trades, round trips | Fills, and closed positions |

Each run compares four rows: the strategy, **Buy & hold (same asset)**, a **trend baseline (close > 200-day average)** built from the `sma_200` column, and **Cash at 3%**. Cash has a 3% CAGR, zero volatility and an undefined Sharpe, because Sharpe is already measured in excess of cash: cash is the zero line.

## Validation

Signals are computed once per configuration on the full history and then cut into windows. This is equivalent to re-running the strategy on each window only if the strategy is causal, which the look-ahead test checks. A run that fails it is marked invalid. Every window starts with fresh capital and acts at its first open on the signal from the close before it.

The *selection rule* is the same everywhere. The configuration with the highest in-sample Sharpe wins. An undefined Sharpe never wins, and ties go to the configuration that comes first in the grid.

### Train/test split

The cut is `round(n × split)`. The split needs at least 126 in-sample and 63 out-of-sample bars; otherwise it is skipped with a reason. Every configuration is evaluated in sample, and the selected configuration and the base configuration are then evaluated on the holdout. Both are reported with their in-sample and out-of-sample metrics and their decay. The default 70/30 split of 756 bars cuts at bar 529.

*Why:* an untouched holdout shows whether the configuration chosen on the past still works on later data.

### Walk-forward

- **Test windows.** The first test window starts at bar `train_bars`. The windows are consecutive and do not overlap. Each is `test_bars` long, except that the last may be shorter, but never shorter than 63 bars.
- **Training windows.** A rolling fold trains on the `train_bars` bars before its test window. An anchored fold trains on every bar from the start.
- **Fold count.** A run makes at most 40 folds. The test is skipped unless there are at least two, which needs `train_bars + test_bars + 63` bars.
- **Untested bars.** Bars after the fortieth fold are not tested, and neither is a final remainder shorter than 63 bars.
- **Default.** The defaults (252 training bars, 126 test bars, rolling) make four folds on 756 bars, with test windows starting at bars 252, 378, 504 and 630.

In each fold the selection rule picks a configuration on the training window, and that configuration is evaluated on the test window, with the base configuration beside it.

The **stitched out-of-sample account** is one continuous account across all the test windows, starting from fresh capital. On each bar its position comes from the configuration chosen for that bar's fold, evaluated at the previous close, when the choice was already known.

The aggregate reports:

- the mean training Sharpe of the chosen configurations;
- the stitched account's metrics and its equity curve;
- the base configuration evaluated continuously over the same span;
- the decay;
- the number of folds with a positive out-of-sample Sharpe;
- how many distinct configurations were chosen;
- `untested_tail_bars`: bars after the last full test window, fewer than 63, which no fold tests.

*Why:* repeating selection and testing through time makes a single lucky holdout less persuasive. The stitched account is what a researcher who re-selected on that schedule would have earned.

### Nested walk-forward (M6)

Nested walk-forward is off by default. Setting `validation.nested` turns it on (gap analysis milestone M6; PRD §6.2 B). Its result is stored in `results.validation.nested`, beside the single-level walk-forward, which is still computed exactly as before. The code is in `domain/research/nested.py`.

**Method.**

1. **Outer loop.** The outer folds are the walk-forward folds: the same `train_bars`, `test_bars` and `anchored` settings, and the same test windows (`validation.folds`). The mode is skipped when walk-forward is switched off, or when there are fewer than two outer folds.
2. **Gap.** Each outer training window loses its last `g = max(k, h)` bars, where `k` is `embargo_bars` and `h` is `label_horizon_bars`. The test windows do not move.
3. **Inner loop.** The kept training samples `[a, e)` are split again by walk-forward:
   - The first validation window starts `inner_train_bars` after `a`.
   - The windows are consecutive and `inner_validation_bars` long. The last one may be shorter, but not shorter than 21 bars.
   - Each inner training window is the `inner_train_bars` bars before its validation window (rolling), or every sample from `a` (anchored). The same gap of `g` bars is carved from its end.
   - At most 12 inner folds are kept: the latest ones, closest to the outer test window.
   - If an outer training window cannot hold an inner fold, the whole mode is skipped. The skip reason states the training-window length it needs: `inner_train_bars + 21 + g`.
4. **Selection.**
   - Each configuration scores the mean of its Sharpe ratios on the inner validation windows.
   - By convention, a window where the Sharpe ratio is undefined scores 0. An undefined Sharpe means the equity never moved: the configuration held cash, which earns nothing in this engine. Without the convention, one window in which every configuration sat in cash would leave no configuration with a score.
   - The convention has a bias. Held cash falls short of the 3% risk-free rate, so its true excess return is negative. Scoring it 0 therefore favours sitting a window out over trading it at a slightly negative excess Sharpe.
   - A configuration undefined on every window has no score.
   - The highest score wins. A configuration with no score never wins, a failed configuration is never chosen, and ties go to the configuration that comes first in the grid.
5. **Outer test.** The chosen configuration is evaluated once on the untouched outer test window, with the base configuration beside it. The stitched out-of-sample account chains the outer test windows exactly as walk-forward does.

**Fold layout.** Every split is four consecutive half-open ranges of bar indices: `train | purged | embargo | evaluate`. Here `c` is the first bar of the evaluation window, which is the outer test window or an inner validation window.

```text
train    [s, c − g)        samples a strategy may learn from (g = max(k, h))
purged   [c − g, c − k)    samples whose label window [t, t + h] reaches the evaluation window; empty when h ≤ k
embargo  [c − k, c)        k bars used by neither side
evaluate [c, d)            the outer test window, or an inner validation window
```

- **Embargo.** The `k` bars between each training window and the window after it, in both loops. They are neither trained on nor evaluated.
- **Purging.** Sample `t` has the label window `[t, t + h]`. It is purged when `t + h ≥ c`, so its label would reach the evaluation window, and it is not already embargoed. A kept sample's label therefore always ends before `c`. When `h ≤ k`, every such sample is already inside the embargo and nothing is purged.

**Worked example.** Take 756 bars with the default walk-forward settings (252 training and 126 test bars, rolling), and set `k = 5` and `h = 10`, so `g = 10`.

- **Outer folds.** The test windows start at bars 252, 378, 504 and 630. The first outer fold has train `[0, 242)`, purged `[242, 247)`, embargo `[247, 252)` and test `[252, 378)`.
- **Inner folds of the first outer fold.** The inner validation windows are `[126, 189)` and `[189, 242)`, the second cut at 242.
  - The first inner fold has train `[0, 116)`, purged `[116, 121)` and embargo `[121, 126)`.
  - The second has train `[63, 179)`, purged `[179, 184)` and embargo `[184, 189)`.

With the enabled defaults (`k = 5`, `h = 0`), every outer fold of the default experiment holds two inner folds.

**Output.** `results.validation.nested` mirrors the walk-forward result, and adds the fields below.

- **Per outer fold**, beside the walk-forward fold fields:
  - `bars`: the outer split's index ranges (`train`, `purged`, `embargo`, `test`);
  - `inner`: each inner split's ranges (`train`, `purged`, `embargo`, `validation`);
  - `inner_validation_sharpes`: every configuration's inner score, in grid order;
  - `inner_validation_sharpe`: the chosen configuration's inner score.

  `train` and `in_sample_sharpe` cover the kept training samples `[a, e)` only.
- **Settings echo.** `inner` echoes the inner settings: `mode`, `train_bars`, `validation_bars`, `embargo_bars` and `label_horizon_bars`.
- **Aggregate.** The walk-forward aggregate fields are computed from the outer folds only. They are joined by `mean_inner_validation_sharpe` and by `inner_validation_decay`, which is the decay from that mean to the stitched out-of-sample Sharpe.
- **Stability.**
  - `choices`: how many outer folds chose each configuration, most frequent first;
  - `modal_share`: the most frequent configuration's share of the outer folds;
  - `out_of_sample_sharpe`: the minimum, median, maximum, mean and sample standard deviation of the outer test Sharpe ratios.

**In and out of sample.**

- **In sample.** The inner validation scores and the in-sample Sharpe are in sample with respect to the outer fold: they chose the configuration. They are named `inner_validation_*` and `in_sample_*`, and the report and the web view label them in sample.
- **Out of sample.** Only the outer test windows, the per-fold `out_of_sample_*` fields and the stitched account are out of sample.

**Reduction.** With one configuration and no embargo or purge (`k = h = 0`), the result reduces to walk-forward: the same folds, aggregate and equity curve (`test_nested_validation.py`).

**Multiple testing.**

- **Trial count.** Nested mode evaluates the same grid. The trial keys hash the code, the data and the parameters, not the validation settings. So the mode adds no trials, and the trial count in the deflated Sharpe ratio is unchanged.
- **Unchanged diagnostics.** The deflated Sharpe ratio and the PBO are computed on the full history, exactly as without the mode, and do not depend on its layout.
- **Not deflated.** The nested out-of-sample figures are free of in-run selection bias, because the choice never saw the outer test window. They are still not deflated for the trials across runs.
- **Random-timing seed.** A nested specification has its own `config_sha256` and random-timing seed, because both hash the specification. Its random-timing output therefore differs from the same specification without the mode.

**Leakage guarantees (tested).**

- Perturbing an outer test window, or every bar from it to the end, never changes that fold's or an earlier fold's training: layout, inner scores, choice and in-sample Sharpe.
- Perturbing bars inside an outer embargo or purge gap never changes training. As a control, perturbing the training samples does change it.
- For random settings, no training range of either loop meets a gap or a later window.

**Limits.**

- **Nothing is fitted yet.** Signals are computed once on the full history, so an inner training window carries no information: it only positions its validation window. Purging only shortens training, by `max(0, h − k)` bars. The layout (`nested.Fold`) is the per-fold contract that fitted strategies (milestone M7) will use: fit on `train`, predict `evaluate`.
- **Labels of fitted models.** For a fitted strategy, a kept sample's label may read bars inside the purge or embargo gap, but never the evaluation window.
- **Red team and quality score.** They still judge the single-level walk-forward; neither reads the nested result yet.
- **Unvalidated bars.** At most 12 inner folds are kept per outer fold. A remainder shorter than 21 bars at the end of an outer training window is not validated. The outer folds keep the walk-forward limits: at most 40 folds, and an untested tail.
- **Cost.** The inner loop backtests every configuration on every inner validation window: up to 60 × 12 × 40 window backtests.
- **Engine fingerprint.** Adding `nested.py` to the engine fingerprint changes `engine.sha256`. A rerun of a run stored before M6 therefore lists "Research engine" as a changed input. Its verdict still comes from the result digest, and default results are byte-identical.

### Decay

```text
decay = 1 − out-of-sample Sharpe / in-sample Sharpe        (defined only when the in-sample Sharpe is positive)
```

A decay of 0 loses nothing, 0.5 loses half the Sharpe, and a value above 1 means the out-of-sample Sharpe was negative. A negative decay means it improved. Walk-forward decay compares the stitched account with the mean training Sharpe of the chosen configurations.

## Robustness

### Parameter surface and stability

Every configuration is backtested on the full history. The surface reports:

- each configuration's metrics;
- the best, median and worst configurations by Sharpe, where an undefined Sharpe ranks last;
- the base configuration's rank;
- the share of all configurations with a positive Sharpe;
- the minimum, median, maximum and standard deviation of the defined Sharpe ratios;
- for each parameter, the mean Sharpe at each of its values and the spread between the highest and lowest mean, with the largest spread first.

The **stability score** asks how much of a configuration's Sharpe its neighbours keep. A neighbour is a grid point one step away along exactly one parameter.

```text
kept(j) = clip(Sharpe(j) / Sharpe(centre), 0, 1)        an undefined neighbour Sharpe counts as 0
score   = round(100 × median over neighbours of kept(j))
class   = robust if score ≥ 70, sensitive if score ≥ 40, fragile otherwise
```

Two cases get no score:

- The class is `untested` when the grid has one configuration.
- The class is `no-edge` when the centre's Sharpe is undefined or not positive.

The clip has two effects. A better neighbour cannot make the centre more robust than a plateau would, and a losing neighbour counts as keeping nothing. The score is computed for the base configuration, which the red team uses, and for the best configuration.

*Why:* an edge on a sharp peak of the grid is more likely to be fitted noise than an edge on a plateau.

### Transaction-cost stress

The base configuration is backtested at one-way costs of 0, 2, 5, 10, 15, 20, 30, 40, 50, 75 and 100 bps per fill. Each level sets commission plus slippage to that total, split in the proportion the experiment configured, or in equal halves when both are zero. Every level reports Sharpe, CAGR, total return and final equity.

The **break-even cost** is the one-way cost at which Sharpe reaches zero. Because Sharpe is measured in excess of the 3% rate, this is where the rule stops beating cash.

- **Method.** It is found by 24 bisection steps between 0 and 1,000 bps and rounded to 0.01 bps.
- **Margin.** It is reported with its margin, the break-even cost divided by the assumed cost. The default assumed cost is 5 + 3 = 8 bps.
- **No break-even.** There is none when the rule never trades or has no positive Sharpe even at zero cost. If Sharpe is still positive at 1,000 bps, the result is `break_even_above: 1000` instead.

*Why:* many edges vanish under realistic friction. The break-even cost says how much friction the claim can bear.

### Alternative market paths

This test applies to synthetic data only. The base configuration runs on `seed_paths` other draws of the same generator, with seeds `(seed + k) mod 2³²` for `k = 1 … seed_paths`. The default seed 42 gives paths 43 to 47. On each path the strategy's Sharpe is compared with buy-and-hold's.

The test reports:

- the share of paths where the strategy's Sharpe is higher, where an undefined Sharpe counts as −∞;
- whether the original path beat buy-and-hold;
- the mean and standard deviation of the strategy's Sharpe across paths;
- the share of paths with a positive Sharpe;
- the original Sharpe's z-score against the paths.

Historical data has a single path, so the test is skipped and walk-forward carries the evidence.

*Why:* a rule that only works on one seed is describing that seed, not the market model.

## Diagnostics

### Deflated Sharpe ratio

The method follows Bailey & López de Prado (2014), "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality", *Journal of Portfolio Management* 40(5).

```text
SR   = (mean(r) − rf) / sd(r)            daily Sharpe of the reported (base) configuration; sd is the sample deviation
V    = sample variance of the daily Sharpe ratios of the run's configurations (undefined ones left out)
SR0  = √V · [ (1 − γ) · Φ⁻¹(1 − 1/N) + γ · Φ⁻¹(1 − 1/(N·e)) ]          γ = 0.5772156649… (Euler–Mascheroni)
z(k) = (SR − k) · √(T − 1) / √(1 − g3·SR + (g4 − 1)/4 · SR²)
DSR  = Φ(z(SR0))                         PSR = Φ(z(0))
```

The symbols are:

- `N` is every configuration tried for this strategy: this run's grid plus the frozen prior-trial count from earlier completed runs of the same strategy name. Undefined ones count toward `N` but not toward `V`.
- `V` comes from this run's grid only, because earlier runs' Sharpe ratios are not kept per configuration; it stands in for the spread of every trial.
- `T` is the number of daily returns.
- `g3` and `g4` are the skewness and the kurtosis (not excess, so a normal distribution has 3) of the reported strategy's daily returns, as population moments.
- `Φ` is the standard normal distribution function.

Conventions:

- **Units.** All quantities are daily. The reported `sharpe`, `expected_max_sharpe` and `trial_sharpe_std` are multiplied by √252 for display.
- **Edge cases.** `SR0` is 0 when `N < 2` or `V` is 0, and DSR then equals PSR. The DSR is undefined when the returns do not vary, when `T < 3`, or when the term under the square root is not positive.

Iterating on a strategy therefore raises the bar: each earlier run's configurations increase `N` and the expected best Sharpe from luck (see [Trial history](#trial-history)).

*Why:* the best of many tries looks good by chance. DSR is the probability that the true Sharpe exceeds what the luckiest of `N` skill-less tries would show, allowing for skewed and fat-tailed returns.

### Probability of backtest overfitting

This uses combinatorially symmetric cross-validation (CSCV), following Bailey, Borwein, López de Prado & Zhu (2017), "The Probability of Backtest Overfitting", *Journal of Computational Finance* 20(4).

```text
R       T × N matrix of daily returns minus rf, one column per configuration, on the full history
S       16 blocks if T ≥ 336, 12 if T ≥ 252, 8 if T ≥ 168; rows cut into S contiguous, near-equal blocks
for each of the C(S, S/2) choices of S/2 blocks as in-sample (the other half is out-of-sample):
    n*  = configuration with the highest in-sample Sharpe (first on ties; a zero-variance column ranks last)
    r   = (configurations with a lower out-of-sample Sharpe than n*)
          + ((configurations with an equal one, n* included) + 1) / 2
    ω   = r / (N + 1)
    λ   = ln(ω / (1 − ω))
PBO     = share of splits with λ ≤ 0, that is, where the in-sample winner ranks at or below the out-of-sample median
```

- **Sharpe in a split.** Within a split, Sharpe is the mean over the sample standard deviation of the pooled daily excess returns.
- **Block choice.** The block count keeps every block at least a month (21 observations) long. 16 blocks give 12,870 splits, 12 give 924, and 8 give 70.
- **When it is skipped.** The test needs at least four configurations and 168 observations.
- **Other outputs.** It also reports the median logit, the share of splits where the winner's out-of-sample Sharpe is below the risk-free rate, and the annualized median in-sample and out-of-sample Sharpe of the winners.

*Why:* PBO estimates how often picking the best configuration of the grid picks one that is below median on data it has not seen.

### Random-timing test

```text
K       = min(permutations, T − 1) distinct shifts s, drawn without replacement from 1 … T − 1
null(s) = Sharpe of the base signal series rotated circularly by s bars, backtested with the same costs
p       = (1 + number of shifts with null(s) ≥ actual Sharpe) / (1 + K)
```

A circular shift keeps the rule's exposure and its holding periods, apart from the wrap-around point, but removes its timing.

- **Seed.** The draw is seeded with the first 32 bits of the SHA-256 of the canonical experiment specification, which the run records as `seeds.random_timing`. The same specification therefore draws the same shifts.
- **Other outputs.** The test also reports the percentile of the actual Sharpe, the median of the null distribution, and its 5th and 95th percentiles.
- **When it is skipped.** It is skipped when `permutations` is 0, when the rule is always invested or always in cash, or when its Sharpe is undefined.

*Why:* a rule invested 60% of the time earns the market's drift 60% of the time whatever its timing. The test separates timing skill from exposure.

### Profit concentration

The equity curve is split into calendar years, and the first year starts from the starting capital. The test reports the best year's share of net profit and the number of losing years. It needs at least three calendar years and a net profit.

*Why:* a profit made in one year reflects one regime, not a repeatable pattern.

### Look-ahead truncation test

The cut points are the distinct values of `⌊n/3⌋`, `⌊n/2⌋` and `⌊3n/4⌋` that are at least 2; for 756 bars they are 252, 378 and 567.

1. For each cut `k`, the base configuration runs again on the first `k` bars. Every data column, including `sma_50`, `sma_200` and `returns`, is recomputed from those bars alone.
2. A causal rule must reproduce its first `k` signals exactly.
3. If any signal differs, the test fails and reports the first date that changed. An error on the shorter history also fails the test, because a rule that cannot run on a shorter history cannot be shown to be causal.

A failure has several effects:

- It marks the run's results invalid (`valid: false`).
- It makes the red team's look-ahead check fail, so the research risk is HIGH.
- It scores 0 for the bias component of research quality.
- It puts a warning above the research note's results.

For example, a rule that returns `data["close"] > np.mean(data["close"])` (after `import numpy as np`) fails, because the full-sample mean changes when later bars are removed.

The test has limits:

- It checks the base configuration only, at three points.
- A dependence on later bars that changes no Boolean signal before those points goes unnoticed.
- It cannot detect choices a researcher made after seeing the data. The hypothesis lock, the deflated Sharpe ratio and PBO address that.

*Why:* a rule that sees the future produces results that could never have been traded.

### Data integrity

Seven checks run on the bars the run used.

| Check | Rule | Status on failure |
| --- | --- | --- |
| `duplicates` | No duplicate timestamps | warn |
| `ordering` | No timestamp earlier than the one before it (a repeat counts only as a duplicate) | warn |
| `prices` | No zero or negative open, high, low or close | warn |
| `ohlc` | Low ≤ min(open, close) and high ≥ max(open, close) | warn |
| `volume` | Volume above zero on every bar | warn |
| `gaps` | No calendar gap over five days between consecutive bars | warn |
| `extreme` | No close-to-close move beyond ±25% (check splits and data errors) | info |

Each warning counts as an integrity issue; `info` does not. The dataset version stores the same checks, computed on the full imported file or the generated bars.

*Why:* bad bars create trades that never happened.

## Research red team

`domain/research/redteam.py` always produces twelve checks, in a fixed order. Each check has:

- a status: `pass`, `warn`, `fail` or `skip`;
- a severity, `medium` or `high`, on warnings only;
- a plain-language finding with its evidence;
- the id of the lesson that teaches the idea. Lessons open at `/learn/<id>`.

| Check | Passes when | Warns when (severity) | Fails or is skipped when | Lesson |
| --- | --- | --- | --- | --- |
| `lookahead` | Every truncated rerun reproduces its earlier signals | — | **Fails** on any changed signal or an error on a shorter history (no severity) | 2.27 Backtesting and simulation without hindsight |
| `oos` | Walk-forward completed with a stitched out-of-sample Sharpe above 0 and a decay of at most 0.5 (or undefined) | Out-of-sample Sharpe ≤ 0 or undefined: **high** if the mean in-sample Sharpe is positive, otherwise medium. Decay above 0.5: medium. No holdout possible at all: **high** ("Not validated out of sample") | — | 4.22 Walk-forward model selection and nested validation |
| `split` (replaces `oos` when walk-forward is off or skipped but the split ran) | The best in-sample configuration has a holdout Sharpe above 0 | Otherwise: medium | — | 4.29 Chronological validation and untouched evaluation |
| `multiple_testing` | DSR ≥ 0.95 | DSR < 0.95: **high** if DSR < 0.5, otherwise medium | Skipped when DSR is undefined | 4.30 Multiple testing, uncertainty and honest inference |
| `overfitting` | PBO ≤ 0.2 | PBO > 0.2: **high** if PBO ≥ 0.5, otherwise medium | Skipped with fewer than 4 configurations or 168 observations | 4.30 |
| `parameters` | Stability class `robust` (score ≥ 70) | `sensitive` (40–69): medium; `fragile` (below 40): **high**; `untested` (one configuration): medium | Skipped when `no-edge` (base Sharpe ≤ 0 or undefined) | 14.8 Robustness in the sandbox: costs, seeds and scenarios |
| `costs` | Break-even ≥ max(2 × assumed cost, 10 bps), or Sharpe still positive at 1,000 bps | Break-even ≤ assumed cost: **high**; break-even < max(2 × assumed, 10 bps): medium | Skipped when the rule never trades or has no positive Sharpe at zero cost | 14.8 |
| `sample` | At least 30 closed round trips and at least 3 years (`bars / 252`) | Otherwise: **high** with fewer than 10 round trips, otherwise medium | — | 10.10 Selection bias and uncertainty around a chosen algorithm |
| `concentration` | The best year contributes at most 50% of net profit | Above 50%: **high** above 80%, otherwise medium | Skipped with fewer than 3 calendar years or no net profit | 12.10 Honest backtests: search, selection and reporting |
| `benchmark` | Sharpe above 0 (beats cash) and strictly above the buy-and-hold and trend-baseline Sharpe ratios; an undefined baseline counts as beaten | Any baseline not beaten (a tie is not beaten): **high** if cash is not beaten, otherwise medium | — | 4.6 Benchmarks, null models and controlled comparisons |
| `timing` | Random-timing p ≤ 0.05 | p > 0.05: **high** if p > 0.5, otherwise medium | Skipped when switched off, when the signal never changes, or when Sharpe is undefined | 4.6 |
| `seeds` | Beats buy-and-hold on at least 60% of the alternative paths, with a positive mean Sharpe | Otherwise: **high** if it beat buy-and-hold on the original path but on fewer than 40% of the others, otherwise medium | Skipped for historical data or when `seed_paths` is 0 | 14.8 |
| `data` | No data-integrity warning | Any warning: medium | — | 12.11 The data you are allowed to use |

When walk-forward completed, the red team judges out-of-sample evidence by walk-forward alone. The train/test split is still reported, but no check reads it.

### Research risk

The checks add up to one level:

- **HIGH** when any check fails, when at least two warnings are high severity, or when there are at least five warnings;
- **MEDIUM** when there is at least one warning;
- **LOW** otherwise.

Skipped checks do not count. The summary also reports the number of checks that passed, warned, were high severity, failed and were skipped.

### Research quality

The research-quality score, 0 to 100, grades the process: how thoroughly the claim was tested and recorded. It does not grade the result, so a carefully documented losing strategy can score well. In the note's own words: *Research quality is not investment quality. This note describes a simulated, educational experiment; it is not investment advice.*

| Component | Weight | Score |
| --- | --- | --- |
| Reproducibility | 15 | 100 if a rerun of the current run was identical, 85 if equivalent, otherwise 50 (a `different` rerun scores the same as no rerun) |
| Out-of-sample validation | 20 | 100 with walk-forward over at least 3 folds, 80 with 2 folds, 50 with the holdout split only, 0 with neither |
| Cost testing | 10 | 100 when the cost levels were computed, which every completed run does |
| Robustness | 15 | 100 with at least 9 configurations, 60 with at least 3, 30 with 2, 0 with 1; plus 20 (capped at 100) when the alternative-path test completed |
| Bias controls | 15 | 100 if the look-ahead test passed, otherwise 0; minus 20 per data-integrity issue, at most 40 |
| Sample size | 10 | `50 × (min(1, round trips / 30) + min(1, years / 5))` |
| Documentation | 15 | Hypothesis 40 (always present) + conclusion 30 + limitations 20 + decision 10 |

Each component is clipped to 0–100 and rounded. The score is the weighted mean, rounded. It is computed whenever the experiment is read, from the current run, the current write-up and the latest rerun of the current run, so it is not frozen with a run.

**Example.** Measured on this checkout (macOS arm64, Python 3.14.4, NumPy 2.5.3), the default experiment is the trend template on the default synthetic market (seed 42, three years). It reports **HIGH** research risk: 2 checks pass, 7 warn (5 of them high), and 3 are skipped. Its walk-forward stitched Sharpe is −0.46. With only its hypothesis written, it scores 78 for research quality, because the process was thorough even though the strategy is not worth trading.

## Lifecycle

The *current run* is the experiment's most recent completed run of kind `run`. Reruns never become current, and a later run that fails does not replace it. The experiment's status follows from its runs and its write-up. The first matching row applies.

| Status | When |
| --- | --- |
| `RUNNING` | A run or rerun is queued or running |
| `CONFIGURED` | There is no run yet |
| `FAILED` | There is no current run, and the latest run failed or was interrupted |
| `REPRODUCIBLE` | Documented, and a completed rerun of the current run was identical or equivalent |
| `DOCUMENTED` | Conclusion, limitations and decision are all recorded for an experiment with a current run |
| `PASSED` | The current run's research risk is LOW |
| `WARNINGS` | The current run's research risk is MEDIUM or HIGH |

The experiment's lifecycle also lists five steps, each done or not: **Hypothesis registered**, **Backtested**, **Red-teamed**, **Documented** and **Reproduced**. A run's own status is `queued`, `running`, `completed`, `failed` or `interrupted`. Its stage is one of:

- `queued`, then `data`;
- the pipeline stages `strategies`, `validation`, `robustness`, `diagnostics` and `red team`;
- finally `completed`, `failed`, or `cancelled` (with status `failed`) when its owner cancelled it.

A cancelled run therefore counts as failed in the lifecycle. Its job's state, `cancelled`, is what tells the two apart.

Once a run has completed, the hypothesis is locked: `PATCH` with a different hypothesis returns 409. The title and the specification stay editable. `spec_changed` is true when the experiment's current specification differs from the one its current run used. Starting a run uses the current specification; a rerun uses the frozen one.

**Finished runs and audited edits (labs item 13, PRD §14).**

- A run that is completed, failed or interrupted cannot change. The ORM refuses any update to its row (`db/models.py`, `ImmutableRow`). New results are new runs, reruns or reproductions; links to simulations, models and artifacts are separate rows.
- The guard does not stop raw SQL. Migrations are the only code that writes runs that way.
- After an experiment's first completed run, each `PATCH` that changes its title, specification, strategy version or notebook writes one `experimentedit` row (revision `0012`). The row is numbered per experiment and holds the changed fields, their values before and after, and the run current then. A specification is recorded by its SHA-256.
- Edits before the first result are a draft and are not recorded. A save that changes nothing records nothing. Two edits at the same moment: the later one gets 409.
- Edit rows are never updated. They are deleted with their experiment.
- The experiment detail carries `edits: {count, items}` with the latest 50. `GET /experiments/{experiment_id}/edits` returns all of them, newest first. The notebook section of the experiment page shows them as the edit history.

## Provenance and reproduction

### Fingerprints

Each run records SHA-256 digests. A digest of a structure is taken over canonical JSON: sorted keys, compact separators, UTF-8, and NaN or infinity refused.

| Field | Covers |
| --- | --- |
| `dataset.sha256` | The exact bars the run used (time and OHLCV), after the years limit |
| `dataset.version_sha256` | The dataset version's content. For synthetic data this is the same bars digest. For an import it is the bytes of the whole Parquet file. |
| `strategy.sha256` | The strategy source text (UTF-8), the same digest as its strategy version |
| `config_sha256` | The dataset kind and parameters, the grid and base, costs and validation settings. It excludes the strategy name and code, which `strategy.sha256` covers. |
| `engine.sha256` | Thirteen source files, read in this order: `domain/analytics.py`, `domain/research/{__init__, diagnostics, metrics, nested, pipeline, redteam, robustness, spec, validation}.py`, `execution/native_worker.py`, `execution/runner.py`, `execution/sandbox_worker.py`. Each file is hashed as its path, then its bytes, each followed by a NUL. |
| `environment.sha256` | The Python version and implementation, the NumPy version, and the operating system and machine. Only these four: the lineage facts recorded beside them are not covered (see [Lineage and artifacts](#lineage-and-artifacts-m1)). |
| `result_sha256` | The whole results document |

The engine and environment digests are computed once, when the process that executes runs (the API in embedded mode, the worker in external mode) loads the research modules, so they describe the code that produced the result. The provenance also records:

- the engine name and version (`quanta-research` 1.0.0);
- the API version (`quanta.__version__`, currently 0.1.0);
- the sandbox runtime (`QUANTA_SANDBOX`: `guided` unless set to `docker`);
- the seeds: the dataset seed, the random-timing seed and the alternative-path seeds;
- the configuration count;
- the dataset key, label, source, version, bar count and date range;
- the strategy version reference.

The **git commit** comes from `QUANTA_GIT_COMMIT` when that variable is set, cut to 64 characters. Otherwise the API runs `git rev-parse HEAD` in the checkout (with a 2-second timeout) when a `.git` directory exists. When neither works, the note shows "not recorded". The Docker build context excludes `.git`, so the image bakes the commit in from its `QUANTA_GIT_COMMIT` build argument, which Compose passes from the shell or `.env` that builds it ([LABS_OPERATIONS.md](LABS_OPERATIONS.md#image-and-commit)). An image built without it records no commit.

### Versions

A **strategy version** is content-addressed per owner and strategy name. Queuing a run with new source text registers the next version number (1, 2, …). Running the same text again, in any experiment, reuses its version, and editing code without running it creates no version. Since build-queue item 4 every version belongs to a **strategy** (one per owner and name) and records its signature; experiments and runs reference versions by id ([Shared contracts and stable ids](#shared-contracts-and-stable-ids)).

A **dataset version** is content-addressed per dataset key:

- `synthetic:<first 16 hex characters of the settings digest>` for generated data. The settings exclude `symbol` and `window`.
- `historical:<SYMBOL>` for an import.

A new version is registered only when the same key's content changes. For an import, that means the Parquet file's bytes. The version stores the dataset's label, source, settings, bar count, date range, retrieval time (the file's modification time for imports) and integrity checks. Dataset versions are global, not owned. The options endpoint lists every registered version of each import.

### Trial history

When a run is queued, the platform counts the **distinct configurations** the owner tried in earlier **completed runs of the same strategy name** and in the **complete or failed trials of the owner's studies of that name** ([M7](#m7-hyperparameter-studies-and-comparison)), across all experiments, leaving out the ones this run repeats. This count is the run's *prior trials*. A configuration is identified by the strategy source's SHA-256, the dataset specification (kind and generator or import settings) and its parameter values, so:

- running an unchanged specification again adds no trials, and its result digest matches the earlier run's;
- a code change, a new parameter value or different data adds the configurations it introduces;
- restoring earlier code or settings adds nothing for the configurations already tried;
- costs and validation settings are not part of a configuration's identity;
- reruns, failed runs and interrupted runs do not count;
- a study trial counts once it is complete or failed, whatever became of its study; pruned and cancelled trials do not count. A trial is keyed like a run configuration, so a grid study over a grid that was already run adds nothing;
- renaming the strategy starts a new count;
- deleting an experiment deletes its runs, so they stop counting.

The run reports `trials.run`, its own grid size, and `trials.strategy_configurations`, which is prior trials plus the run's own grid. The deflated Sharpe ratio uses `trials.strategy_configurations` as `N`, and the multiple-testing finding splits it into this run and earlier runs.

The count is history, not specification, so it is frozen with the run (`spec.prior_trials`, also recorded as `provenance.prior_trials` and compared as the input "Earlier trials counted"), and a rerun copies the original's count instead of recounting. The count appears in the results, and so in `result_sha256`. If it were recounted, every run completed in between would change the rerun's output, and a reproduction would be judged different for reasons that have nothing to do with the computation.

### Rerun verdicts

`POST /runs/{run_id}/rerun` re-executes the frozen specification of a completed run on the current data. A rerun of a rerun resolves to its original. When it completes, the rerun is compared with the original. `POST /runs/{run_id}/reproduce` does the same on the dataset version the original read, and is compared the same way (see [M2 reproduce and fork](#m2-reproduce-and-fork)).

The comparison lists seven inputs, each marked the same or different:

- the dataset digest;
- the strategy digest;
- the configuration digest;
- the engine digest;
- the environment digest;
- the sandbox runtime;
- the frozen count of earlier trials (a rerun copies it, so it differs only for runs stored before it was recorded).

The git commit and API version are recorded but not compared.

| Verdict | Rule |
| --- | --- |
| `identical` | The two `result_sha256` digests are equal |
| `equivalent` | The digests differ, at least one headline metric differs, both values of every differing metric are numbers, and the largest relative difference, `abs(a − b) / max(abs(a), abs(b), 1e-12)`, is at most 1e-9 |
| `different` | Anything else. This includes a metric that is defined on one side and undefined (`null`) on the other, and outputs that differ only outside the headline metrics, which give an empty list of metric differences. |

The comparison returns up to 20 metric differences and names the inputs that changed, which is usually the explanation for a `different` verdict.

## Research note

`GET /experiments/{experiment_id}/report?format=markdown|html` exports the experiment with its current run. It returns 409 until a run has completed. The note's sections, in order, are:

1. Hypothesis, with its registration date.
2. Method: dataset and version, strategy and version with its base configuration, grid, execution and costs, validation settings, and stress settings.
3. Results: the four-row comparison table, under a warning when the look-ahead test failed.
4. Out-of-sample validation.
5. Robustness.
6. Research red team, with the overall research risk.
7. Conclusion and decision.
8. Limitations: the learner's own text, then every warning and failure finding, then a caveat about the data source.
9. Provenance: a fingerprint table.

The Markdown note also tabulates the holdout split, the grid summary and the break-even cost, and it ends with the rerun verdict when a rerun exists.

The HTML page is standalone:

- It contains no script, no external request, and inline styles only.
- It draws two SVG charts: the strategy's equity against buy-and-hold, and Sharpe by one-way cost.
- It has print styles, so the browser's print dialog saves it as a PDF.

Both formats end with the disclaimer quoted under [Research quality](#research-quality). The files are named `quanta-experiment-<number>.md` and `.html`.

## Lineage and artifacts (M1)

Milestone M1 of the Advanced Practical Laboratories (`docs/ADVANCED_LABS_GAP_ANALYSIS.md` §8) records more about each run. It does not change how runs are fingerprinted or compared. It adds one table and no column to an existing table, so a database created before it starts unchanged.

**Schema migrations (M1b).** The schema is versioned with Alembic. Start-up applies pending revisions. A database created before migrations is adopted: it gains the tables it lacks, `artifact` among them, and is stamped at the baseline revision. From now on, every model change needs a revision. See [`docs/DATABASE_MIGRATIONS.md`](DATABASE_MIGRATIONS.md).

**Retained dataset bytes.** When a run reads an imported dataset, the file's bytes are copied to `STORAGE/datasets/<first two hex characters>/<sha256>`, keyed by the version's existing SHA-256.

- The bytes are hashed again before they are kept, so a file that changed between reads is never stored under the wrong version.
- A version registered before M1 is backfilled the next time a run reads it, if the file still hashes to that version.
- `services/experiments.py::load_version(version)` returns a version's bytes and verifies them on every read. Bytes that no longer match raise `ContentMismatch`. A version whose bytes were never kept raises `ContentNotRetained` ("content not retained").
- Generated datasets keep no bytes. `load_version` regenerates them from the version's settings, as the canonical JSON that the SHA-256 covers, and verifies that digest the same way.
- Keeping bytes is best-effort: a storage error is logged and never fails a run.

**Artifacts.** The `Artifact` table holds one row per output:

- each completed run or rerun: its results document, `kind` `run_results`, whose `sha256` is the run's `result_sha256`. The document stays inline on the run (`storage_ref` `researchrun:<id>#results`).
- each distinct research note exported from an experiment: `kind` `research_note`. Repeated downloads of the same note add nothing. The note's bytes are not kept (`storage_ref` is null), so its digest is a receipt: it proves which note left the registry, and from which run.

Each row records the owner, size, media type, producer (`research_run` or `research_experiment`, with its id) and a lineage summary. Failed and interrupted runs register nothing. Deleting an experiment deletes its runs' and its notes' artifacts in the same transaction. The table has no foreign key and a named unique constraint. The baseline migration (`0001`) creates it as it is.

**Lineage keys.** Each new run's provenance also records:

| Key | Value |
| --- | --- |
| `dataset.version_id` | The `DatasetVersion` row id |
| `environment.lockfile_sha256` | SHA-256 of `backend/requirements.lock`, or of `requirements.lock` at the project root, where the API image copies it |
| `environment.engine_abi` | The ABI reported by the loaded C++ engine library |
| `environment.engine_lib_sha256` | SHA-256 of the engine library file (`QUANTA_ENGINE_LIB` when set) |
| `environment.image` | `QUANTA_IMAGE`, when set |
| `environment.cpu_count` | The host's logical CPU count (`os.cpu_count()`), not a container's CPU limit |
| `code_revision_source` | `env` (from `QUANTA_GIT_COMMIT`), `git` (from the checkout) or `unknown` (the commit is null) |
| `hardware` | Since item 13: `cpu_model` (from `/proc/cpuinfo`, `sysctl` on macOS, or `platform.processor()`), `cpu_count`, `memory_bytes` (physical memory) and `memory_limit_bytes` (a cgroup memory limit, or null) |
| `packages` | Since item 13: the installed Python distributions as `name==version`, sorted by name, with their `count` and a `sha256` over the list |

`hardware` and `packages` sit at the top level of the provenance, outside `environment`. So they are not part of the environment snapshot that `environment_id` hashes, and a run stored before them keeps its id. `GET /environment` reports the current process's `hardware`, and its `packages` by `count` and `sha256` only: the full `name==version` list stays in owner-scoped run provenance, so the live endpoint does not hand out every installed version. With `?run_id=` (one of the caller's runs; another owner's is a 404) it adds `package_changes`, the packages added, removed or changed since that run, or null when the run recorded none. The Reproducibility Report compares both and lists the changes. A model version registered from a run copies both into its `environment`.

These keys are recorded but never compared:

- `environment.sha256` still covers only the four facts listed under [Fingerprints](#fingerprints).
- The rerun comparison reads none of the new keys, so a rerun of a run stored before M1 keeps its verdict.
- Runs stored before M1 lack the keys. Readers must treat a missing key as "not recorded".
- The engine facts are read once per process, on the first run. A fact that cannot be read is null.

**Limits.**

- The keys appear in `GET /runs/{run_id}` under `provenance`, and on the run's Reproducibility Report. The artifacts are served by the Artifact Explorer ([M14b](#m14b-reproducibility-in-the-web)).
- A rerun still reads the current file. Reproducing a run from its retained bytes is a separate action since M2 (`POST /runs/{run_id}/reproduce`).
- Bytes are kept only for imports that a run reads after M1. A version whose file changed before that run cannot be backfilled.
- Retained bytes are never deleted. They are shared across experiments, as dataset versions are global.
- Compose bakes `QUANTA_IMAGE` (default `quanta-backend:local`) and `QUANTA_GIT_COMMIT` into the image as build arguments. `scripts/build-images.sh` sets both from the checkout ([LABS_OPERATIONS.md](LABS_OPERATIONS.md#image-and-commit)); a plain `docker compose build` leaves the commit empty. The lockfile digest has not been tested inside the API image.

**Point in time.** `quanta.domain.data.pit.as_of(records, key, at)` returns the latest revision of a fact that was knowable at instant `at`, or null.

- A record is visible when it is published at or before `at`, and also in effect by then when it has an effective time.
- A restatement replaces the original only from its own publication.
- At the same publication instant, the later ingestion wins. A record whose ingestion time is unknown loses to one whose ingestion time is known.
- Two different records that tie on every time are refused.
- Times must carry a time zone.

It is a pure function, with no storage and no API yet.

## M3 jobs and workers

Milestone M3 (`docs/ADVANCED_LABS_GAP_ANALYSIS.md` §8) moves research runs onto a job table that a worker polls. There is no message broker: Redis still serves only the rate limiter. It adds one table, `researchjob` (revision `0002`), and no column to an existing table. Runs registered before it have no job and behave as before.

### The job record

Each run gets one job when it is enqueued.

| Field | Meaning |
| --- | --- |
| `state` | `queued`, `running`, `cancelling`, `cancelled`, `failed` or `completed` |
| `attempts` | Claims so far. A release on shutdown gives its attempt back |
| `deadline_at` | When the current attempt must stop: claim time plus `QUANTA_RUN_DEADLINE` |
| `lease_until`, `worker_id`, `heartbeat_at` | The lease of the worker holding the job, and its last renewal |
| `idempotency_key` | The client's `Idempotency-Key`; unique per owner |
| `error` | Why the job did not complete |
| `usage` | Resource use, written when the job ends (below) |
| `active_owner` | The owner while the job is queued, running or cancelling, otherwise null; unique |
| `created_at`, `started_at`, `finished_at` | ISO-8601 UTC |

A worker writes the job's final state in the same transaction as the run's final state. Every write by a worker is fenced: it applies only while the job still records that worker and that attempt. A worker whose lease ran out therefore cannot overwrite a run that another worker has taken over.

**Admission** is read from this table, so it holds across API processes. The queue cap (`QUANTA_RESEARCH_QUEUE`, default 8) counts active jobs across all processes. One active run per owner is enforced by the unique constraint on `active_owner`. A second active job for the same owner fails to insert, and the request gets 409.

**Usage** has these keys:

- `wall_seconds`;
- `cpu_seconds`, the sum of `orchestration_cpu_seconds` (the CPU time of the thread that ran the pipeline) and `sandbox_cpu_seconds` (the CPU time of the sandbox processes reaped meanwhile);
- `sandbox_processes`;
- `peak_rss_mb` and `sandbox_peak_rss_mb`, high-water marks of the worker process and of its largest sandbox process so far;
- `shared`, true when another job ran in the same worker at the same time.

The operating system reports child-process usage per process, not per job, so when `shared` is true the sandbox figures include other jobs. The CPU and memory keys are omitted where the `resource` module is missing (Windows).

### Modes

`QUANTA_WORKER` chooses where runs execute:

- **`embedded`** (the default, used for local development and the tests). The API process hosts the worker. Enqueueing a run submits "claim this job and run it" to the API's two-thread `quanta-research` pool. A control thread also polls every `QUANTA_WORKER_POLL` seconds for expired leases and for queued jobs that nobody in the process has taken, such as jobs left by a restart.
- **`external`** (Compose). The API only enqueues: no registry run executes in the API process. `python -m quanta.execution.worker` claims and runs the jobs. Other computation still runs in the API: the Strategy lab's one-off executions (`POST /api/v1/sandbox/execute`, `services/research.py`, which start sandbox subprocesses from the API), the analytics endpoints and the simulator engine.

The two modes share the claim, the orchestration (`services.experiments._execute`), the lease, cancellation, deadlines and recovery. They differ only in how a job reaches the worker. The external worker polls for the oldest queued job. The embedded API hands it the job it has just enqueued.

### Running the worker

From `backend/`, against the API's database (`DATABASE_URL`, `QUANTA_STORAGE`, `QUANTA_DATA_DIR` and `QUANTA_SANDBOX` must match the API's):

```bash
QUANTA_WORKER=external .venv/bin/uvicorn quanta.main:app        # the API, enqueue only
.venv/bin/python -m quanta.execution.worker                     # the worker
.venv/bin/python -m quanta.execution.worker --once              # run what is queued, then exit
.venv/bin/python -m quanta.execution.worker --concurrency 4     # jobs at once (default 2)
```

The worker applies pending migrations at start, under the migration lock, so it can start before or after the API. It writes one JSON line when it starts and one when it stops, and each run still writes its `research_run` line, now with `job_id` and `attempt`.

Several workers may poll one database. A claim is atomic. On Postgres it selects the oldest queued row with `FOR UPDATE SKIP LOCKED`. On SQLite, which has no row locks, the claim is an `UPDATE … WHERE state = 'queued'`, and only the worker whose update changed a row has the job.

Compose runs one `worker` service. It uses the API image with `working_dir: /app/backend`, a read-only root, 1 GB of memory, 2 CPUs and 96 pids. It has no ports and is on the backend network only. It mounts the API's storage and data volumes. It shares the API's research settings through `x-research-env`, because provenance records the runtime and commit of the process that executes a run. Its health check fails when the file in `QUANTA_WORKER_HEALTH_FILE`, touched on every poll, is more than 60 seconds old. Scale it with `docker compose up -d --scale worker=2`.

### Cancellation

`POST /api/v1/research/runs/{run_id}/cancel` (owner only; 202):

- **A queued job** is cancelled at once. The run becomes `failed` with stage `cancelled` and the error "Cancelled by its owner before it started."
- **A running job** becomes `cancelling`, and the response says so. Within about a second (`CONTROL_SECONDS`), the worker's control thread notices. The job then starts no further sandbox process, the sandbox processes it is running are killed (SIGKILL), and the pipeline stops at its next progress report. The job ends `cancelled`, and the run ends `failed` with stage `cancelled`.
- **An ended job**, or a repeated request, is left as it is. The response is the run as it stands.

A run that completes before the worker notices the request completes normally: cancellation is best-effort. The validation, robustness and diagnostics stages report progress only between steps. Within a step, such as a long random-timing test, a stop takes effect only when the step ends.

### Deadlines

Each attempt has `QUANTA_RUN_DEADLINE` seconds (default 900) from its claim; a guest's attempt has the smaller of that and `QUANTA_GUEST_RUN_DEADLINE` (default 600). When the deadline passes, the job is stopped as for a cancellation. The run fails with "The run exceeded its 900-second deadline and was stopped." and the job fails with the same error. The per-process sandbox limits (2 seconds for guided, 15 for Docker) still apply inside that budget.

### Leases and recovery

- **Renewal.** A worker holds each claimed job under a lease of `QUANTA_JOB_LEASE` seconds (default 30) and renews it every third of that. Each renewal also refreshes the run's heartbeat. A long silent stage is therefore no longer reported interrupted while its worker lives.
- **Recovery.** Any worker that polls (the external worker on every poll, the embedded one every `QUANTA_WORKER_POLL` seconds) recovers jobs whose lease has expired:
  - with attempts left (`QUANTA_JOB_ATTEMPTS`, default 2), the job and its run return to `queued`, and the run starts again from the beginning (a study resumes from its stored trials instead: [Recovery](#recovery-retries-and-diagnostics-m14));
  - out of attempts, the job fails and the run is reported `interrupted`, with the same message as before;
  - a job being cancelled is cancelled.
- **A stale worker.** A worker that comes back after losing its lease finds at its next check that it no longer holds the job. It stops, and writes nothing.
- **No worker at all.** If no worker runs (an external worker that is down), readers still apply the heartbeat rule: a run is reported `interrupted` after 90 seconds without a heartbeat while running, or 600 seconds while queued, and its job fails with it.

### Shutdown

On SIGTERM or SIGINT the worker stops claiming. It gives its running jobs `QUANTA_WORKER_GRACE` seconds (default 20) to finish. Then it releases the rest: their sandbox processes are killed, and each job returns to `queued` with its attempt given back, as does its run, for any worker to take. A job still computing outside a sandbox call after a further 5 seconds is released in the database by the stopping worker itself. Its thread can no longer write, but the process only exits when that thread reaches the end of its current pipeline step, because Python waits for pool threads at exit. Compose's `stop_grace_period` (30 seconds) ends the wait with SIGKILL; the job is already released by then. A worker killed outright (SIGKILL, out of memory) before releasing is recovered through its expired leases.

The embedded worker does not release on shutdown. Its jobs are recovered from their leases by the next process to poll.

### Idempotent submission

`POST /experiments` (with `run: true`), `POST /experiments/{id}/runs`, `POST /runs/{id}/rerun` and `POST /runs/{id}/reproduce` (M2) accept an optional `Idempotency-Key` header: 1 to 200 printable ASCII characters, with no spaces.

- Repeating a key returns the run, and its job, that the first request started, whatever state it has reached since. A repeated create returns the same experiment.
- Two identical requests sent at once register one run.
- The same key on a different request (another experiment, another original, a run instead of a rerun, or a rerun instead of a reproduction) returns 409.
- Keys are scoped to the owner and kept as long as the run.

### Settings

| Variable | Default | Meaning |
| --- | --- | --- |
| `QUANTA_WORKER` | `embedded` | `embedded` or `external` |
| `QUANTA_RUN_DEADLINE` | 900 | Seconds per attempt |
| `QUANTA_GUEST_RUN_DEADLINE` | 600 | Seconds per attempt for a guest (the smaller of the two applies) |
| `QUANTA_JOB_LEASE` | 30 | Lease length in seconds; renewed every third |
| `QUANTA_JOB_ATTEMPTS` | 2 | Claims before an expired lease fails the job |
| `QUANTA_WORKER_POLL` | 1 | Seconds between polls |
| `QUANTA_WORKER_CONCURRENCY` | 2 | Jobs per external worker |
| `QUANTA_WORKER_GRACE` | 20 | Seconds a stopping worker waits before it releases its jobs |
| `QUANTA_WORKER_HEALTH_FILE` | unset | File the worker touches on every poll |
| `QUANTA_RESEARCH_QUEUE` | 8 | Active jobs across all processes before starts get 503 |

### Limits that remain

- **Isolation.** In external mode a registry run's orchestration (pipeline, metrics, diagnostics) runs in the worker container, not the API. Strategy code still runs in guided subprocesses of the worker, under the same limits as before. Under Compose the worker has no Docker runtime either, so full scientific Python has no stronger isolation boundary yet (gap analysis open question 4).
- **Other computation in the API.** The Strategy lab's `POST /api/v1/sandbox/execute`, the analytics endpoints and the simulator still compute in the API process. M3 moved registry runs only.
- **Retries.** A retry starts the run again from the beginning. There is no checkpoint, and a recovered run repeats its sandbox calls. Studies are the exception since M14: they resume from their stored trials.
- **Cancellation inside a step.** A stop waits for the current pipeline step to end, as described above.
- **Usage accuracy.** With several jobs in one worker, the sandbox CPU and memory figures are process-wide (`shared`).
- **Embedded shutdown.** The embedded worker relies on lease recovery, not release, when the API stops.
- **Rate limit on replays.** The `research` rate limit is checked before the idempotency key. A replayed request spends the budget like a new one.
- **Pre-M3 runs.** A run that was queued or running when M3 was deployed has no job. It is never executed, and readers report it interrupted.
- **Postgres.** The claim with `SKIP LOCKED` and the constraints were tested on SQLite only. The migration tests run on Postgres when `QUANTA_TEST_POSTGRES_URL` is set; the worker tests do not.
- **Statuses.** The run status keeps its five values. A cancelled run is `failed` with stage `cancelled`; the job state is the authoritative record. The frontend shows no cancel button yet.

## M2 reproduce and fork

Milestone M2 (`docs/ADVANCED_LABS_GAP_ANALYSIS.md` §8) adds pinned reproduction and lineage between experiments. Following the gap analysis's recommendation on open question 5, a rerun keeps its meaning: it runs on the current data and reports what changed. Reproducing with the original dataset is a separate action. M2 adds one table, `experimentlink` (revision `0003`), and no column to an existing table. `ExperimentSpec` and the fingerprint inputs are unchanged.

### Reproduce

`POST /api/v1/research/runs/{run_id}/reproduce` (owner only; 202) queues a run of kind `reproduce`. It shares the job path, the `research` rate limit, the one-active-run rule, the queue cap and the `Idempotency-Key` handling with a rerun. It differs from a rerun only in where its bars come from.

- **Original.** As with a rerun, a reproduction of a rerun or of a reproduction resolves to the original run. `rerun_of` names it. The original must have completed; otherwise the request gets 409.
- **The pin.** The request resolves the dataset version the original read: by `provenance.dataset.version_id`, or, for a run stored before M1, by `provenance.dataset.key` and `version_sha256`, which identify the version too. It freezes `{id, key, version, sha256, kind}` as `spec.dataset_version`, beside `prior_trials` and the strategy reference. The pin sits outside `spec.experiment`, so `config_sha256` and the random-timing seed are computed exactly as for the original (gap analysis §7, risk 2).
- **The bars.** The worker never reads the current file, and registers no dataset version.
  - For an import, it calls `load_version`, which verifies the retained bytes against the version's SHA-256. It writes them to a private temporary file and reads them with the same DuckDB query as a normal run, limited to the specification's years. The import's current file may have changed or been deleted.
  - Generated data is regenerated from the version's settings and verified against its SHA-256, as `load_version` does.
- **Provenance.** The provenance names the pinned version (`dataset.version`, `version_id`, `version_sha256`) and adds `dataset.pinned: true`. `compare` does not read that key.
- **Verdict.** The run copies the original's earlier-trial count and is compared with the original by the same `compare` as a rerun. On data that has changed since, a reproduction is therefore `identical` where a rerun is `different` with "Dataset" changed.

**When it is refused.** The request checks an import's retained bytes before it registers anything, and gets 409, with no run registered, when they cannot be used:

- **Bytes never retained** (a version registered before M1). The request first keeps them from the current file, if that file still hashes to the version, as any run that reads the file does (M1's backfill). Otherwise: "Dataset version historical:SYM v1: content not retained. It was registered before Quanta kept dataset bytes, and its file has changed since, so this run cannot be reproduced with its original data. Rerun it to use the current data instead."
- **Bytes that no longer verify.** Refused at once, even when the file still holds the version: corrupt bytes are never replaced silently by a reproduction. "… the stored bytes do not match its SHA-256, so this run cannot be reproduced with its original data. A run that reads the file keeps them again while the file still holds this version; otherwise, rerun it to use the current data." A run or rerun repairs them that way (M1 replaces a kept copy that no longer verifies).

The worker verifies the bytes again when it runs, because they can change after the request. A run whose bytes are gone or corrupt by then fails with the same reason, and registers no artifact.

**Lifecycle.** The experiment's `reproduction`, and with it the "Reproduced" step and the reproducibility score, is the verdict of the latest completed rerun or reproduction of the current run. A reproduction on changed data can therefore mark an experiment reproducible; a later rerun that finds the data changed takes that away again. Reproductions do not count toward `run_count` or the trial history, as reruns do not.

### Fork

`POST /api/v1/research/experiments/{experiment_id}/fork` (owner only; 201) copies the experiment's specification, as stored, into a new experiment. It also records an `ExperimentLink` with `relation` `fork`.

- The fork takes the parent's title with " (fork)" appended, cut to fit 120 characters, and the parent's hypothesis. An optional body `{title, hypothesis}` replaces either, with the same limits as creating an experiment. The hypothesis is registered at the time of the fork.
- The fork has no runs and an empty write-up. It starts no run, so it spends no run budget. It counts toward the 200-experiment limit, which returns 409.
- The experiment detail carries `parent`, `{id, number, title, relation}` or null, and `children`, a list of the same shape ordered by number. Only the owner's existing experiments are shown.
- Deleting an experiment deletes its links, as parent and as child, in the same transaction. Its forks remain, and their `parent` becomes null.
- The table has no foreign key, like `artifact` and `researchjob`. Its primary key (child_id, relation) allows one parent per relation.

### Limits

- **Pre-M1 imports.** An import whose bytes were not retained, and whose file has changed since, cannot be reproduced. Only a rerun on the current data is possible.
- **Engine and environment.** A reproduction pins the data, not the code. A run stored under another research engine or environment reports those inputs changed, as a rerun does (gap analysis §7, risk 3).
- **Temporary copy.** The worker writes the retained bytes to the system temporary directory (`TMPDIR`; a 64 MB tmpfs under Compose) while it reads them. A larger import needs a larger tmpfs.
- **Frontend.** Since M14b the experiment page has Reproduce (pinned), Re-run on current data, Fork and Cancel buttons ([M14b](#m14b-reproducibility-in-the-web)). Its contract types the run `kind` as `run | rerun | reproduce | study` (since M7).

## M14b reproducibility in the web

Build-queue item 1 of `docs/ADVANCED_LABS_STATUS.md` puts M2's reproduction, M3's cancellation and M1's artifacts in the web app. It adds no table, column or migration.

**Experiment page.**

- **Reproduce** (header) and **Reproduce on pinned data** (Provenance section) call `POST /runs/{run_id}/reproduce`: the run is replayed on the dataset version it read.
- **Re-run on current data** calls `POST /runs/{run_id}/rerun`, as the old Reproduce button did.
- The verdict names the kind of copy that produced it and lists the changed inputs, or says that none changed.
- **Fork** calls `POST /experiments/{experiment_id}/fork` and opens the new experiment. The header shows "Forked from" and the forks.
- **Cancel run**, on the progress panel of a queued or running run, calls `POST /runs/{run_id}/cancel`. It reads "Cancelling…" until the poll sees the run end. No confirmation is asked: a cancelled run can be started again.

**Reproducibility Report** (`/research/runs/:runId/report`). For one run it shows:

- the Python version and implementation, NumPy, the lockfile digest, the image, the platform, the CPU count and the environment fingerprint;
- the engine ABI and library digest, and the research engine and its source digest;
- the git commit, the API version and the sandbox runtime;
- the dataset version, its checksums and whether the data was pinned;
- the seeds;
- the configuration digest, with the frozen specification as JSON;
- the run's reproductions and its artifacts.

The environment, engine and code facts are compared with `GET /environment`, and each is marked Same, Changed or Not compared. A fact is not compared when the run did not record it (a run stored before M1) or it cannot be read now. "Export JSON" saves the report, the recorded provenance, the specification, the current environment and the drift as `quanta-run-<n>-reproducibility-report.json`.

**Artifact Explorer** (`/research/artifacts`, under Research Registry in the sidebar). It lists the owner's artifacts of nine kinds: run results, research notes, validation reports, risk reports, market simulations, model deletion records, simulated executions, model approval records and stream pipeline runs ([DATA_LAB.md](DATA_LAB.md#streaming-pipelines)). A market simulation's and a stream run's stored document download as JSON, checked against the row's SHA-256. Ingestion jobs keep their state in the artifact table, but they are job records, so they are not listed. The list filters by kind and run, held in the address bar as `?kind=…&run=…`. Filtered by run, the list is the run's lineage (`artifacts.linked_to_run`): what the run produced, and the research notes, validation reports and risk reports whose provenance names it. The report page's Artifacts panel shows the same lineage, so a risk report linked to a run appears there. Selecting an artifact shows its SHA-256, size, storage, producer links and provenance.

A download is served only where the bytes are kept:

- a run's results, as the canonical JSON of the stored results;
- a model version's validation report;
- a risk report, as the canonical JSON of its configuration, results and methodology;
- a market simulation's content-addressed file.

The bytes are digested again on every download and served only when they match the artifact's SHA-256. A research note and a deletion record are receipts, so their download is refused.

**Limits.**

- Drift compares the run with the API process. In external mode the worker that ran it may differ; Compose builds both from one image.
- The explorer filters in the API process, not in SQL, and returns at most 500 artifacts per request (200 by default).
- The export is built in the browser; no report file is registered as an artifact.

## Shared contracts and stable ids

Build-queue item 4 of `docs/ADVANCED_LABS_STATUS.md` (PRD §9.2, §9.3). Migration `0010` adds the tables and columns and backfills them ([DATABASE_MIGRATIONS.md](DATABASE_MIGRATIONS.md)).

**Strategies** (`services/strategies.py`).

- A `Strategy` is a name per owner. Its `StrategyVersion`s are the content-addressed sources described in [Versions](#versions); each now has `strategy_id` and `signature`.
- The signature is read from the source's syntax tree; the source is never run. It records the entry function (`strategy`), its arguments, the parameter names the code reads as `params["x"]` or `params.get("x")`, the output (`signal`) and whether the source parsed.
- Strategies and versions are written once: an update raises `ImmutableRow`, as model stage events do.
- A run references the version it froze (`strategy_version_id`, also in `spec.strategy.id`). An experiment references the registered version of its specification's code, or null after an edit no run has registered yet: editing still registers nothing.
- `POST /experiments` and `PATCH /experiments/{id}` accept an optional `strategy_version_id`. The version's name and code then replace the specification's; the rest of the specification is the request's. Another owner's version returns 404.
- Migration `0010` gives every existing experiment the version of its stored code. Code that no run had registered (an edited, unrun experiment) is registered then, as the name's next number; this is the one case where a version exists without a run.

**Stable ids of a run** (`contracts/ids.py`).

- `execution_config_id` is the SHA-256 of the run's canonical execution configuration: the document `config_sha256` covers (dataset settings, grid and base, costs, validation), plus a study's frozen settings for a study run. It equals `provenance.config_sha256` for a run that is not a study. It is set when the run is queued.
- `environment_id` is the SHA-256 of the environment snapshot the run recorded: the provenance keys `quanta_version`, `engine`, `environment`, `runtime`, `git_commit` and `code_revision_source`, which are the keys of `GET /environment` other than `worker`. It is set when the run completes. `GET /environment` returns the id a run made by that process would record.
- Both are digests of canonical JSON (sorted keys, compact separators, NaN refused), so identical inputs give identical ids in any process. Migration `0010` keeps frozen copies of both digests, held equal to these by a test.
- The migration fills `execution_config_id` for every run whose stored specification it can read. It fills `environment_id` only for runs whose provenance recorded an environment. Queued, failed, cancelled and interrupted runs keep a null `environment_id`, and so does any later run that ends without provenance.

**Shared contracts** (`backend/quanta/contracts/`).

- `schemas.py` defines Pydantic `Order`, `Execution` and `Simulation` (version 1; frozen; unknown fields refused). Prices and fees are decimals in currency units; `price × price_scale` gives back a source's integer price. Times are on the source's own clock, named by `clock`.
- `adapters.py` holds pure functions from each source's records: the C++ book's L3 orders and `FILL` reports (two executions per fill, taker and maker), the market simulator's tape (two executions per trade) and scripted user's blotter, and paper trading's orders and fills. A status, side or type a source does not define raises. No source changes its behaviour or stored format.
- The contracts are exposed read-only under `/api/v1/contracts`, with `Cache-Control: no-store`:
  - `GET /simulations/market/{simulation_id}?offset&limit`: a stored market simulation as a `Simulation`, the user's orders, and one page of executions.
  - `GET /simulations/paper/{run_id}?offset&limit`: a paper-trading run with its orders and one page of fills.
  - Another owner's simulation or run returns 404 through the source service's own check. `limit` is 1 to 5,000 (500 by default).
- `tests/test_contracts.py` holds each adapter to real output: a live book, a market simulation sending every order type, and a paper-trading run through the API. Volumes and fees reconcile with the sources' own accounts.

**Limits.** The book is not stored, so its contracts are only available to code holding a `Book`. Paper trading records only the learner's side of a fill. The market simulator keeps the agents' orders as per-agent summaries, so only the scripted user's orders become `Order`s.

## M4 data lab

Milestone M4 is documented in [DATA_LAB.md](DATA_LAB.md): the storage model and why it splits rows from Parquet, the timestamp semantics, the adjustment formulas, the quality rules, the API under `/api/v1/data` and the limits. Its tables come from revision `0004`; no existing table changes. For the registry, it changes three things:

- **Run on the store.** `POST /experiments/{experiment_id}/runs` takes an optional body `{"store": {dataset_id, universe, as_of, view, security_id}}`. The request materializes the as-of universe snapshot (or reuses it) and pins it in `spec.dataset_version` with the member, as a reproduction pins its version. The specification is untouched, so `config_sha256` equals that of the same specification on any data. The pipeline sees the run as single-path: no alternative synthetic paths are generated from the unread dataset section, and the random-timing seed is therefore the store run's own ([DATA_LAB.md](DATA_LAB.md#research-runs-on-an-as-of-universe)). Without a body the request is unchanged.
- **Provenance.** A store run's `provenance.dataset` has `kind: "universe_snapshot"`, the snapshot's key, version id and digest, a label that says it is synthetic, `synthetic: true`, and `store` (store dataset, universe, instant, view, security, snapshot dataset). `compare` does not read the new keys.
- **Reruns, reproductions and trials.** A rerun repeats the store request and a reproduction reads the pinned snapshot's bytes; both report `identical` on an unchanged store. A store run's trial keys use the snapshot digest and the security instead of the specification's dataset, so a run on other data is a new trial. Every other run's keys are unchanged.

## M7 hyperparameter studies and comparison

Milestone M7 (`docs/ADVANCED_LABS_GAP_ANALYSIS.md` §8; PRD §6.2 A, C and D) adds hyperparameter studies and a comparison of runs. It adds one table, `researchtrial` (revision `0006`), and no column to an existing table. `ExperimentSpec`, the fingerprint inputs and every stored digest are unchanged. The code is in `domain/research/hpo/` (search space, optimizers, the study) and `services/studies.py` and `services/comparison.py`.

### Method

A study searches the parameters of the experiment's strategy for the best value of one objective, using only data before the test window.

- **Selection windows.** The experiment's `validation.split` gives the cut, as for the train/test split. The test window `[cut, n)` is never shown to the search: the sandbox receives the bars before it, so a trial cannot read it even by mistake.
  - **Holdout** (the default without `validation.nested`): the validation window is `[0, cut)`. A trial is scored on `steps` expanding prefixes of it (default 4, each at least 21 bars). The last prefix is the whole window and gives the trial's value; the earlier ones are its intermediate values, which pruning reads.
  - **Nested** (the default when the experiment sets `validation.nested`; M6): the outer split is `nested.split(0, cut, n, …)`, so the purge and embargo before the test window are dropped too. The steps are M6's inner folds, and the value is their mean, with an undefined Sharpe or Sortino counted as 0, as M6 scores a configuration. A single outer split is used: the study selects once, not once per outer walk-forward fold.
- **The best trial.** The best complete, feasible trial with a defined value wins; ties go to the lower trial number. It is then run once on the full history, and its metrics on the test window are reported as `best.out_of_sample` beside its validation metrics (`best.selection`) and the Sharpe decay. `best.causal` is false when the strategy's signals before the cut changed once the test window was visible: a look-ahead.
- **Objectives.** `sharpe`, `sortino`, `max_drawdown` (maximized; it is 0 or negative) and `cost_adjusted_return` (the CAGR with commission and slippage multiplied by `cost_multiplier`, 1–10) are maximized; `turnover`, `prediction_error` and `transaction_costs` (both M18A, [below](#objectives-prediction-error-and-transaction-costs)) are minimized. Every objective works with every algorithm, and as one of NSGA-II's objectives.
- **Result constraints.** `result_constraints: [{metric, min, max}]` on any headline metric reject operationally unrealistic trials, such as `{"metric": "turnover", "max": 12}`. A trial that breaks one is complete but infeasible: it is recorded with its violations and is never the best. TPE is told the violation amounts and learns to avoid that region.
- **Only built-in strategy types.** A trial runs the experiment's own strategy code, with its parameters, in the configured sandbox, one sandbox process per trial and step set. No user-supplied training code runs; a per-fold fit/predict contract for models is not built.

### Search space

`search_space` maps a parameter name (`^[a-z][a-z0-9_]{0,23}$`, at most 8) to its definition. Omitted, the experiment's grid becomes a categorical space in the grid's order.

| Type | Fields | Notes |
| --- | --- | --- |
| `integer` (or `int`) | `low`, `high`, `step` (optional), `log` | Whole-number bounds |
| `float` | `low`, `high`, `step` or `log` | `log` needs `low` above 0 and no `step` |
| `categorical` | `choices` (1–32, distinct) | Numbers, strings or booleans |

A parameter may carry `condition: {"parameter": "model", "equals": "tree"}` (or `"in": [...]`): it is sampled only when that earlier, non-float parameter has one of the given values, and is absent from the trial's parameters otherwise. `constraints` (at most 8) are comparisons of numeric parameters and numbers with `+ - * /`, such as `fast < slow` or `fast * 3 < slow`; they are parsed with Python's `ast`, never evaluated as code. A sampled configuration that breaks one is not a trial: it is counted as `rejected_samples` and sampled again, up to 1,000 times in a row. Errors return 422 with the reason, for example "`low` must be below `high`." The PRD §6.2 A example parses.

The guided sandbox passes only numbers to a strategy, so a categorical parameter with string choices gets 422 under the guided runtime; encode the choices as numbers.

### Algorithms

| `algorithm` | Engine | Behaviour |
| --- | --- | --- |
| `grid` | Quanta | Every point in row-major order, as `expand_grid` orders the experiment grid. Each parameter needs `choices` or a `step`. On the experiment's grid in holdout mode it selects exactly the configuration the train/test split selects. |
| `random` | Quanta | NumPy `default_rng(seed)`; log-uniform for `log` parameters |
| `successive_halving` | Quanta | Samples `max_trials` configurations, scores them all at `halving.min_steps` steps, keeps the best `1/halving.reduction_factor` and prunes the rest, then multiplies the steps by the factor until the survivors have used all of them |
| `tpe` | Optuna `TPESampler(seed)` | Tree-structured Parzen estimator, no pruning |
| `hyperband` | Optuna `RandomSampler(seed)` with `HyperbandPruner(min_resource, max_resource=steps, reduction_factor)` | Prunes at the intermediate steps |
| `nsga2` | Optuna `NSGAIISampler(seed, population_size)` | Two or three `objectives` at once (M14); no pruning |
| `gp` | scikit-learn `GaussianProcessRegressor` inside an Optuna sampler | Gaussian-process Bayesian optimization with Expected Improvement, the Upper Confidence Bound or the Probability of Improvement (M15A, [below](#gaussian-process-bayesian-optimization-m15a)); one objective; no pruning |

Optuna's own `GPSampler` needs PyTorch, which is not a Quanta dependency, so `gp` is Quanta's sampler on scikit-learn. Optuna (`optuna>=5.1,<6`, pinned 5.1.0) runs behind Quanta's `Optimizer` interface with `InMemoryStorage`, so it needs no database of its own; its study name is fixed, because Hyperband derives its brackets from the name.

### Execution

`POST /experiments/{experiment_id}/studies` queues a run of kind `study` with its own job. It shares the M3 path: the `research` rate limit, one active run per owner, the queue cap, `Idempotency-Key`, cancellation, the run deadline, leases and recovery. The study's settings, with defaults applied and the search space spelled out, are frozen as `run.spec["study"]`, beside `spec.experiment` and never inside it.

- **Limits.** `max_trials` (1–200, default 30) and `max_wall_seconds` (5–3,600, default 600) bound the search; the run deadline still applies. A study stopped by its wall budget completes with `stopped: "max_wall_seconds"`, and its unfinished trials are recorded as cancelled.
- **Cancellation.** Cancelling the run stops it before the next trial starts and kills a running sandbox process. Trials that had not finished are recorded as `cancelled` with "The study stopped before this trial finished."; the run ends as cancelled, like any run.
- **Failed trials.** A trial whose strategy raises is retried (below). If it still fails, it is recorded as `failed` with its error, listed in `results.failed_trials` with its `tries`, and excluded from the best.
- **Recovery.** A retried attempt (after a lost lease, or a worker that shut down) resumes from the trials an earlier attempt stored ([Recovery](#recovery-retries-and-diagnostics-m14)). Every trial write is fenced by the job this attempt holds.
- **Provenance.** The run's provenance has the experiment's `config_sha256`, dataset and engine, as any run, plus `study: {study_sha256, engine_sha256, optimizer}`. `engine_sha256` covers the research engine and the `hpo` modules. `seeds` is `{"study": seed}`.
- **What a study is not.** It is never the experiment's current run, does not count toward `run_count`, and is not rerun or reproduced: both return 409 ("A study is not rerun. Start another study with the same settings and seed: it repeats the same trial sequence."). Deleting the experiment deletes its trials.

### Storage

`researchtrial` has one row per trial: `run_id`, `experiment_id`, `owner`, `number` (0-based, the order the optimizer proposed it), `attempt`, `params` and `params_sha256`, `status` (`complete`, `failed`, `pruned` or `cancelled`; since M14 also `running` while it runs, read as `interrupted` once its study has ended without it), `value`, `intermediate`, the validation `metrics`, `feasible` and `violations`, `error`, `seed`, `wall_seconds`, `cpu_seconds` (the worker thread plus the trial's sandbox processes) and `sandbox_cpu_seconds` (from `os.wait4` on each process, so parallel trials are measured apart), and `created_at`. Revision `0008` (M14) adds three nullable JSON columns: `objective_values` (one value per objective; `value` is the first), `signals` (the selection-window signals, bit-packed, which a resumed study replays) and `history` (failed tries and interruptions). The API never returns `signals`. (run_id, number) is unique; there is no foreign key. `params_sha256` and the run id are the links the model registry (M8) needs from a model to the trial that chose it.

The run's results record the algorithm, the optimizer and its version, the objective and direction, the search space, the constraints, the seed, the limits, the selection windows, the dataset span, the counts by status, the failed trials, the best trial, the best value after each trial, the parameter importance and `trial_sequence_sha256`, a digest of (number, params digest, status, value) per trial. Timings are kept out of the results, so the same study gives the same `result_sha256`.

**Parameter importance** uses Optuna's `PedAnovaImportanceEvaluator`, which needs only NumPy, over the complete, feasible trials (at least 4). fANOVA and mean-decrease-impurity use scikit-learn. Quanta depends on scikit-learn since M15A, but importance keeps PED-ANOVA, so the results of earlier studies do not change. Parameters that are not active in every counted trial are listed as `excluded`.

### Reproducibility

The same seed and settings on the same data give the same trial sequence and the same results, for every algorithm. This holds through the worker too: trials run in parallel on the sandbox pool, but each batch is proposed before any of it runs and is reported back in trial-number order.

- **TPE, Hyperband and NSGA-II with `parallelism` above 1** ask that many trials before telling any result. The sequence is still reproducible for a fixed `parallelism`, but it differs from the sequential one, and TPE learns from fewer results per proposal. `parallelism` is part of the frozen settings.
- **The wall budget** is not reproducible: where it stops depends on the machine and its load. A study that stopped on `max_wall_seconds` says so in `stopped`.
- **Pruning** saves backtests, not sandbox calls: a trial's signals are computed once for its whole validation window, and only the scoring of later steps is skipped.
- **A resumed study** gives the same results, byte for byte, as an uninterrupted one with the same seed: the replay tells the optimizer exactly what a fresh run would tell it. What the attempt recovered is in the provenance (`study.recovery`), not the results, so `result_sha256` is the same.
- **A retry that recovers** leaves the trial sequence unchanged: the optimizer sees only the trial's last outcome.

### Comparison

`GET /compare?runs=a,b&experiments=c,d` compares 2 to 8 distinct completed runs; an experiment stands for its current run. Another owner's ids return 404, an experiment without a completed run 409, too few or too many runs 422. Every number is read from the stored results, so it equals what `GET /runs/{run_id}` shows.

- **Items.** For each run: the experiment and its parent, the run kind and number, the strategy version, the dataset version, `config_sha256` and `result_sha256`, costs, validation settings, base parameters and, for a study, its algorithm, objective, seed and best parameters.
- **Scoped categories** (return, risk, drawdown, trading, and since M18A transaction costs and directional prediction): each metric in four scopes, labelled by sample: `full` (the base configuration over the whole history), `in_sample` (the selected configuration on the data it was selected on: the train/test split's in-sample window, or a study's validation window), `out_of_sample` (the same configuration on the test window) and `walk_forward` (the stitched walk-forward account). A study has no `full` or `walk_forward` figures.
- **Run-level categories.** Execution: commission, slippage and the break-even cost from the cost stress. Robustness: the share of positive out-of-sample walk-forward folds, the parameter-stability score, the deflated Sharpe ratio and the probability of backtest overfitting. A study shows its own deflated Sharpe ratio and probability of backtest overfitting over its trials (M14).
- **Not shown,** and listed in `unavailable`: before M18A, drawdown duration and recovery, slippage paid and fill ratio, and ML metrics. M18A measures them ([below](#m18a-comparison-measures-objectives-and-approval-thresholds)); what remains in `unavailable` is AUC and calibration while no compared run has a score or a probability, and realized slippage and fill ratio while no compared run has a linked simulation.
- **Notes** (M18A). Each metric carries `notes`, one record per column (`{scope: reason}`, or `{run: reason}` for a run-level metric), saying why a value is null: not applicable, not recorded (a run stored before the measure), not simulated, not measured, not recovered, or undefined.

The web app has a comparison page at `/research/compare`, reached by choosing experiments in the registry, runs in the Research Workbench's Comparisons tab, or from a study. Since M18A the page can swap any run for another completed run, of any experiment, dataset version or strategy version; its header says whether the strategy or dataset versions differ, and each missing value shows a short label numbered to its reason below the table. The experiment page has an Optimization section to start a study and read its trials, the best-so-far curve, the parameter importance and the best trial in and out of sample.

### Recovery, retries and diagnostics (M14)

Build-queue items 3 and 7 of `docs/ADVANCED_LABS_STATUS.md` (PRD §6.5, §6.2 B and C, §6.3).

**Resume.** Each trial is written `running` when it starts and rewritten when it ends. When a study's job is re-queued, the next attempt reads the stored rows:

- `complete`, `failed` and `pruned` rows are replayed. The optimizer runs again from the same seed. When it proposes trial *k* with the stored parameters (`params_sha256`), the stored signals (or the stored error) stand in for the sandbox call, and the row is not written again. The intermediate values, metrics and objective values are recomputed from the signals, so the optimizer is told what a fresh run would tell it: TPE's and NSGA-II's random state, Hyperband's brackets and successive halving's rungs follow the same path. Nothing is injected into Optuna.
- `running` and `cancelled` rows were interrupted: their worker died, or shut down and released the job. Those trials run again, under the same number, and their `history` gains `{"attempt": a, "outcome": "interrupted"}`.
- If a proposal differs from the stored row (the code or a library changed between attempts), the rows from that number on are deleted and the search continues afresh from there (`diverged_at`).
- A row stored before revision `0008` has no signals: that trial runs again.

The run's provenance records `study.recovery`: `{attempt, replayed, interrupted, diverged_at}`. The web shows it on the study.

**Retries.** A failed sandbox call (the strategy raised, the process was killed or timed out) runs again under the same trial number, before the optimizer sees the outcome, up to `retries` times: 0 to 3, default 1. Each failed try is kept in the trial's `history`, and `results.failed_trials[].tries` counts them. A strategy that raises for some parameters raises again, so a deterministic error costs one more sandbox call per retry. A replayed failed trial is not retried again.

**Diagnostics over the study.** `results.diagnostics` holds two multiple-testing checks, on the selection window only (the search never saw the test window):

- `deflated_sharpe`: the deflated Sharpe ratio (see [Deflated Sharpe ratio](#deflated-sharpe-ratio)) of the best trial's daily returns. `N` is `trials.total`: the distinct configurations that completed or failed in the study (`trials.study`; a configuration proposed twice counts once) plus `prior_trials` frozen with the run (`trials.prior`). `V` is the variance of the per-period Sharpe ratios of the complete configurations. Pruned and cancelled trials do not count.
- `pbo`: the probability of backtest overfitting by CSCV over the complete configurations' daily returns (see [Probability of backtest overfitting](#probability-of-backtest-overfitting)).

The comparison page and a model version registered from the study read them.

**Several objectives.** `algorithm: "nsga2"` with `objectives` (two or three distinct objectives; `objective` is the first) runs Optuna's NSGA-II. Directions come from the objectives table, never from the request: "minimize drawdown" is `max_drawdown`, maximized because it is at most 0. `population_size` (4 to 100) defaults to a fifth of `max_trials`, from 4 to 50, so the search has about five generations; the first is random. It is frozen with the settings. Result constraints reach NSGA-II as constrained domination (`Trial.set_constraint`): a feasible trial beats an infeasible one.

- Each complete trial stores `objective_values`. There is no best trial (`results.best` is null). `results.objectives` lists the objectives with their directions, and `results.pareto_front` the trials on the Pareto front: complete, feasible, every objective defined, and no other such trial at least as good on all objectives and better on one. A configuration proposed twice is one point, its earliest trial.
- Each front trial, up to 16, the best first by the first objective, runs once on the full history. Its `out_of_sample` metrics, `decay`, look-ahead check (`causal`) and its own deflated Sharpe ratio are stored with it.
- A model version from such a study must name `trial_number` (422 otherwise), and the trial must be on the front (409 otherwise). Its validation report carries that trial's test-window result and `pareto_front: {size, evaluated}`.
- Every front trial was run on the test window, so choosing among them by their test results would select on the test window. The web shows the front's validation values only; the test-window result appears in the registered version's report.
- Parameter importance and the best-so-far curve use the first objective.

**The web.** The study form sets the wall-time budget, parallel trials, retries and the objectives of an NSGA-II study, within the bounds above (a guest gets at most 50 trials and 600 seconds; the server answers 422 beyond that). A study shows its recovery, the two diagnostics, a Pareto scatter with the front's table, the best-so-far curve, and one plot per parameter of the objective against the parameter's value.

### Gaussian-process Bayesian optimization (M15A)

PRD §6.2 A and C. `algorithm: "gp"` fits a Gaussian process to the trials told so far, and proposes each next trial where an acquisition function is highest. On 2026-12-10 the user decided to add scikit-learn for it: `scikit-learn>=1.10,<2`, pinned at 1.10.0 with its new dependencies joblib 1.6.0 and threadpoolctl 3.8.0. PyTorch is still not a dependency.

The code is `domain/research/hpo/gp.py`. `GaussianProcessSampler` is an Optuna sampler, which the Optuna adapter asks and tells as it does TPE. Parallel asks, parameter and result constraints, retries, resume and failed trials therefore take the same path as for the other algorithms.

| Setting | Values | Default |
| --- | --- | --- |
| `acquisition` | `ei`, `ucb` or `pi` | `ei` |
| `xi` (for `ei` and `pi`) | 0 to 1, in standard deviations of the observed values | 0.01 |
| `kappa` (for `ucb`) | 0 to 10 | 1.96 |
| `startup_trials` | 2 to 100 | A third of `max_trials`, from 2 to 10 |

- These settings apply to `gp` only; another algorithm gets 422.
- `kappa` with `ei` or `pi`, or `xi` with `ucb`, gets 422.
- `gp` with `objectives` gets 422, because it searches one objective. Use `nsga2` for several.
- The frozen settings hold the acquisition, its own parameter and `startup_trials`, with defaults applied. Studies of other algorithms freeze nothing new, so their digests do not move.
- `results.limits.gp` and the run summary (`summary.study.acquisition`) repeat the settings.
- `results.optimizer` is `{"engine": "scikit-learn", "version": "1.10.0 (optuna 5.1.0)"}`. Both versions are recorded, because a change in either can change the proposals.

**Method.**

1. **Startup.** The first proposals are random, from Optuna's `RandomSampler(seed)`, as TPE starts. The model takes over once `startup_trials` trials have completed with a value and at least one of them is feasible.
2. **Inputs.** Each configuration is a point of [0, 1]^d.
   - An integer or a float takes one coordinate: (x − low) / (high − low), or the same on log x for a log-scale parameter.
   - A categorical parameter takes one coordinate per choice (one-hot). A parameter with one possible value takes none.
   - An inactive conditional parameter sits at 0.5 (numbers) or has every one-hot coordinate at 0 (choices).
3. **Targets.** A minimized objective is multiplied by −1, so the model always maximizes. Targets are then standardized to mean 0 and standard deviation 1.
   - A complete trial that breaks a result constraint is told the worst value observed, so the search moves away from it. So is a failed trial: its strategy raised, or its objective is undefined.
   - A sample that broke a parameter constraint was never a trial, and is left out.
4. **Kernel.** k(x, x′) = σ² · Matérn₅/₂(r) + σₙ² · δ(x, x′), where r² = Σ_d (x_d − x′_d)² / ℓ_d² and Matérn₅/₂(r) = (1 + √5 r + 5r²/3) · exp(−√5 r) (Rasmussen and Williams 2006, §4.2; Snoek, Larochelle and Adams 2012, [arXiv:1206.2944](https://arxiv.org/abs/1206.2944)).
   - Each coordinate has its own length scale ℓ_d (automatic relevance determination).
   - The bounds are σ² in [0.01, 100], ℓ_d in [0.01, 100] and σₙ² in [10⁻⁶, 1].
   - The hyperparameters maximise the log marginal likelihood by L-BFGS-B, from the default start and two seeded random starts.
   - Predictions use the latent function: the white noise is not part of the predictive standard deviation.
5. **Pending trials.** With `parallelism` above 1, trials asked but not yet told are added to the model at its own predicted mean, keeping the fitted hyperparameters. This is the "kriging believer" (Ginsbourger, Le Riche and Carraro 2010, *Kriging is well-suited to parallelize optimization*). It shrinks the uncertainty at those points, so the next ask of the batch looks elsewhere.
6. **Proposal.**
   - 1,000 configurations are drawn from the search space with a NumPy generator seeded by (seed, trial number). Those that break a parameter constraint, or repeat a configuration already tried, are dropped.
   - The 3 with the highest acquisition are refined by L-BFGS-B over their numeric coordinates, for at most 30 iterations. A numeric parameter that a condition depends on is not moved.
   - Each refined point is rounded back onto its parameters' own values (the step grid, whole numbers, the log scale). It is kept if it is untried, meets the constraints and scores higher.
   - The highest score wins, and ties go to the earlier candidate. When no candidate is left, the trial is random.

**Acquisition functions.** They are written for maximization, on the standardized targets. m(x) is the predicted mean and s(x) the latent standard deviation. f* is the best feasible value observed, z = (m − f* − ξ) / s, and Φ and φ are the standard normal distribution and density.

| `acquisition` | Value | Where s = 0 | Source |
| --- | --- | --- | --- |
| `ei` | (m − f* − ξ) Φ(z) + s φ(z) | max(m − f* − ξ, 0) | Jones, Schonlau and Welch (1998), *J. Global Optimization* 13, 455–492, [doi:10.1023/A:1008306431147](https://doi.org/10.1023/A:1008306431147). ξ as in Brochu, Cora and de Freitas (2010), [arXiv:1012.2599](https://arxiv.org/abs/1012.2599) |
| `pi` | Φ(z) | 1 if m − f* − ξ > 0, else 0 | Kushner (1964), *J. Basic Engineering* 86(1), 97–106, [doi:10.1115/1.3653121](https://doi.org/10.1115/1.3653121) |
| `ucb` | m + κ s | m | Srinivas, Krause, Kakade and Seeger (2010), ICML, [arXiv:0912.3995](https://arxiv.org/abs/0912.3995). κ is constant here; their regret bound needs a growing schedule |

`backend/tests/test_gaussian_process.py` checks each function against values computed by hand.

**Reproducibility.**

- Every random draw comes from the seed and the trial number (the candidates), or from the seed and the number of observations (the hyperparameter restarts). None comes from a shared stream.
- BLAS runs on one thread while a proposal is computed. A process-wide lock covers this, because the thread limit is process-wide.
- The same seed and the same trial history therefore give the same proposal. A resumed study gives the same results, byte for byte, as an uninterrupted one. The M14 resume tests cover `gp`, through the domain and through the worker after a lease expiry.
- As with TPE, another `parallelism` gives another sequence.

**Cost.** Each proposal fits the GP to every observation, which is O(n³) for n ≤ 200, and scores 1,000 candidates. This time counts toward `max_wall_seconds`. On a laptop, a 200-trial study spent about 40 seconds in proposals, about 0.2 seconds each on average, with 8 float parameters or with the 7-parameter mixed space of the tests. A 20-trial study of 2 parameters spends well under a second.

**The web.** The study form offers "Bayesian (Gaussian process)", with the acquisition function, xi or kappa, and the startup trials (blank for the default). A study's summary line shows its acquisition settings.

**Limits.**

- One objective only.
- An inactive conditional parameter is encoded at the middle of its range, so the kernel sees it there. The numeric parents of a condition are not refined by L-BFGS-B; they keep their candidate value.
- Integer, step and categorical values come from the candidates or from rounding the continuous optimum. Rounding can move a point off the acquisition's maximum.
- Each one-hot coordinate has its own length scale. A space with many choices therefore has many hyperparameters, and fits more slowly.
- Failed and infeasible trials are told the worst value observed. There is no separate model of feasibility.
- Once the model proposes, candidates that break a parameter constraint are dropped before scoring and are not counted. `rejected_samples` therefore counts only the rejections of random proposals (startup, or a trial with no candidate left), unlike TPE and random search, which count every rejected sample.
- There is no pruning.
- Proposals can differ between builds of scikit-learn, SciPy, NumPy or BLAS. A study resumed on another build diverges at the first different proposal and runs the rest afresh (M14).

### Limits

- No per-fold fit/predict contract for models: a study tunes the parameters of the experiment's signal rule only.
- Nested mode selects once on a single outer split; it does not re-optimize per outer walk-forward fold.
- String categorical choices are refused under the guided runtime.
- Since M8, the complete and failed trials of a study count toward the earlier-trial count of later runs ([Trial history](#trial-history)). A run completed before a study keeps the count it froze, and its probability of backtest overfitting covers its own grid only: other runs' return series are not kept.
- A study's `N` adds its own configurations to the frozen `prior_trials`. A configuration tried in an earlier run or study and tried again here counts twice, so the deflated Sharpe ratio errs on the strict side. The same study run twice by one owner therefore has a stricter `N` the second time.
- `max_wall_seconds` applies per attempt: a resumed attempt's wall clock starts again. The run deadline is per attempt too.
- A resumed study matches an uninterrupted one only while the code and Optuna's version are unchanged; otherwise it diverges at the first different proposal and runs the rest afresh.
- NSGA-II does not prune, and its parameter importance reads the first objective only.

## M8 model registry

Milestone M8 (`docs/ADVANCED_LABS_GAP_ANALYSIS.md` §8; PRD §6.2 E, §9.3 and §14) adds a registry of versioned models. It adds three tables, `model`, `modelversion` and `modelstageevent` (revision `0007`), and no column to an existing table. `ExperimentSpec`, the fingerprint inputs and every stored digest are unchanged. The code is in `services/model_registry.py` and `api/routes/model_registry.py`.

**Staging and Production-ready are labels only.** Quanta runs research and simulations. It has no live deployment, broker connection or real-money trading (PRD §4.2), so a Production-ready model is not deployed anywhere. The web pages and every model response (`notice`) say so.

### What a model is

A *model* is a name, unique per owner, that groups numbered *versions*. A version is a configuration of the experiment's built-in strategy with fixed parameters, never user-supplied training code. It is registered from the completed run that trained it:

- **An experiment run.** The configuration is `selected` (the train/test split's in-sample choice, the default when the split ran) or `base`. Asking for `selected` when the split was skipped returns 409.
- **An M7 study.** The version takes the parameters of one complete trial, exactly as the strategy received them: the best trial by default, or `trial_number`. A failed, pruned or cancelled trial returns 409; a missing trial 404.

The run must be completed and belong to the owner: another owner's run returns 404, and a queued, running, failed or cancelled run 409. A version can be registered as the first version of a new model (`POST /models`) or as the next version of an existing one.

### What a version stores

| Field | Content |
| --- | --- |
| `experiment_id`, `run_id` | The training experiment and run (PRD §9.3). Both are required. |
| `trial_id`, `trial_number` | The study trial, for a version registered from a study |
| `dataset_version_id` | The dataset version the run read; the report adds its key, version, SHA-256, label, source and synthetic flag |
| `parameters`, `selection` | The fixed parameters, and `selected`, `base` or `trial` |
| `strategy_schema` | `kind: "signal_rule"`, the strategy name, version and SHA-256, the parameter grid and base, the study's search space, the dataset specification and the costs |
| `signature` | The input (daily OHLCV bars of one asset, and the derived features), the parameter types, and the output (one long-or-cash signal per bar, traded at the next open). Since M18A each feature names its window, `sma_{window}`, beside the column that holds it ([Feature schema](#feature-schema)) |
| `code_revision`, `environment` | The commit recorded in the run's provenance, and its environment (lockfile hash, engine ABI and the rest), engine, runtime and Quanta version |
| `evaluation`, `evaluation_sha256` | The validation report, frozen at registration, and its digest |
| `artifacts` | References to the run's artifacts, plus a `validation_report` artifact produced by the version (`producer_kind` `model_version`) |
| `synthetic` | True when the dataset is synthetic. The web pages label such a version "Synthetic data". |

Rows are immutable. Only a version's `stage` (with `holds`, below) and a model's `description` change; a `before_update` listener in `db/models.py` refuses any other update (`ImmutableRow`). Stage events are never updated. A model can be deleted with its versions and events (M13, [Deletion](#deletion)); no single version or event is deleted alone.

### Validation report

The report is built from the run's stored results when the version is registered, and is never recomputed:

- **Out-of-sample result.** For a run, the preferred source is nested walk-forward (M6) when it completed, then walk-forward, then the train/test split. For a `selected` version these are the selected or re-selected configurations' results; for a `base` version, the base configuration's results on the same test windows. Every completed source is kept in `sources`, with its bars, span and metrics. For a study, only the best trial was run on the test window, so only the best trial has an out-of-sample result (`study_test_window`). Another trial's report says why it has none.
- **Look-ahead test.** The run's truncation test. For a study's best trial, the study's check that its signals before the test window did not change once the window was visible; other trials have none (`passed: null`), which does not block approval but leaves them without an out-of-sample result anyway.
- **Trials.** `run` (the run's own configurations), `prior_trials` (the run's frozen earlier-trial count), `deflation_n` (the `N` its deflated Sharpe ratio used), and `at_registration`: the distinct configurations of the strategy name tried so far in runs, in study trials, and in all. `undercounted` is true when more were tried than the deflated Sharpe ratio counted; the version page then warns that the ratio understates the multiple-testing penalty.
- Also the in-sample result and the dataset. For a run, the deflated Sharpe ratio, PBO and research risk; for a study trial, its feasibility and constraint violations.

### Lifecycle

```
Development -> Validation -> Approved -> Staging -> Production-ready
```

| From | Allowed to |
| --- | --- |
| Development | Validation, Archived |
| Validation | Development, Approved, Archived |
| Approved | Validation, Staging, Archived |
| Staging | Approved, Production-ready, Archived |
| Production-ready | Approved, Archived |
| Archived | Development (a restore) |

- **Every change is audited.** Registration, each transition, each demotion and each rollback writes a `ModelStageEvent` row with `from_stage`, `to_stage`, `kind` (`register`, `transition`, `demotion`, `rollback` or `restore`), the actor, the reason and the time. Events are numbered per model.
- **Refusals.** A transition outside the table returns 409 and names the allowed stages; so does a move into the stage the version is in. `expected_stage` makes a transition conditional: when the version moved meanwhile, 409.
- **Approval gate.** Promotion to Approved needs the report's out-of-sample result with at least 126 bars (about six months of daily bars), and a look-ahead test that did not fail. `QUANTA_MODEL_MIN_OOS_BARS` sets the minimum and is read on every check. Since M18A it also checks risk thresholds: the out-of-sample maximum drawdown, the deflated Sharpe ratio and the probability of backtest overfitting ([Approval thresholds](#approval-thresholds)). A refused promotion returns 409 with the reasons, and every version view carries `approval: {ready, reasons, checks, records}`. A study trial's infeasibility is shown in the report but does not block approval.
- **Single holders.** Staging and Production-ready hold at most one version per model. Promoting another version into one demotes its holder to Approved, with its own `demotion` event. A unique constraint on `(model_id, holds)` enforces it; a concurrent promotion that loses returns 409.
- **Archived is terminal**, except for a restore to Development, which is audited as `restore`. A restored version passes the approval gate again.

### Rollback

`POST /models/{model_id}/rollback` with `{stage, reason}` re-promotes the previous holder of Staging or Production-ready: the most recent version other than the current holder that entered the stage. The current holder, if any, is demoted to Approved (`demotion`), and the previous holder moves into the stage (`rollback`, with the request's reason). The previous holder must be Approved, or for Production-ready also in Staging; an archived or unapproved one returns 409, and so does a stage with no earlier holder. A rollback does not re-run the approval gate: the restored version passed it to reach the stage. The model view lists the target of each stage's rollback in `rollback`.

### Comparison

`GET /models/{model_id}/compare?versions=1,2` compares 2 to 8 versions with the M7 comparison (`services/comparison.py::table`). Each column is a version's own configuration, read from its training run: the selected or base arm of a run, or for a study the best trial's in-sample and test-window results. A study trial other than the best has in-sample figures only. The web page at `/models/:modelId/compare?versions=…` adds a table of each version's stage, configuration, training run, dataset version, strategy version and validation report.

### Experiments that back a version

Deleting an experiment whose runs trained a registered version returns 409 and names the versions. The registry keeps every version's training run, so the experiment can no longer be deleted.

### Quotas

Per owner, an account keeps 50 models of 50 versions each, and a guest 5 models of 10 versions each. Beyond a quota, registration returns 409; deleting a model frees room. Model registration is not rate-limited, as it starts no run.

### Deletion

`DELETE /models/{model_id}` (M13, 204) deletes a model with its versions, its stage events and its versions' `validation_report` artifacts. It is refused with 409 while a version is in Staging or Production-ready, naming the version and its stage: move it to Approved or Archived first. Another owner's model is a 404.

The stage events go with the model, so the deletion leaves a receipt: an M1 `Artifact` of kind `model_deletion`, producer kind `model` and producer id the model id, with no stored file. Its `provenance` holds the name, description, creation and deletion times, the actor, the number of events, and each version's number, stage, experiment, run and evaluation digest; its `sha256` is the digest of that record. Receipts are never deleted.

Once the model is gone, the experiments that trained its versions can be deleted again, and its name can be registered again. The runs and their artifacts are untouched. See [LABS_OPERATIONS.md](LABS_OPERATIONS.md#deletion).

### Web pages

- `/models` lists the owner's models with the latest version's stage, the stage holders and a synthetic-data badge. The sidebar entry is **Model Registry**, in the Research platform group.
- `/models/:modelId` shows the lifecycle, the holders with their rollback, every version with its lineage (experiment, run, study trial, dataset version, strategy version, code revision, environment and artifacts), its validation report and its allowed moves, and the stage history.
- **Register as a model version** is on the experiment page, in the Provenance section for the current run and in the Optimization section for a completed study.
- A desktop read-only view is planned for M13; `GET /models` and `GET /models/{model_id}` carry everything it needs.

### Limits

- No live deployment, serving or scheduled retraining: a model is a registered configuration for research and simulation.
- A version's deflated Sharpe ratio is not recomputed when trials are added later; the report flags it as `undercounted`. PBO cannot include study trials, whose return series are not stored.
- A study trial other than the best has no out-of-sample result, so it cannot be approved until its parameters are run as an experiment.
- An experiment that backs a version cannot be deleted until the model is deleted. A single version cannot be deleted; archive it.

## M18A comparison measures, objectives and approval thresholds

Labs M18A (PRD §6.2 C, D and E; `docs/ADVANCED_LABS_STATUS.md` build-queue item 10) measures what the M7 comparison listed as unavailable, adds two study objectives, adds risk thresholds to the model approval gate, and names the SMA window in a model version's feature schema. It adds no table, no column and no migration, and no dependency: scikit-learn was already installed. The code is in `domain/research/evaluation.py`, `services/comparison.py`, `services/executions.py` and `services/model_registry.py`; `tests/test_research_m18a.py` pins every definition against hand-computed values.

### Per-window measures

A run's stored metric dictionaries come from a 600-point equity curve and each window's summary, so they cannot give drawdown durations, costs paid or prediction scores. A run now measures them on the full daily series of each window while it still has its signals, and stores them in `results.evaluation`: `full` (the base configuration on the whole history), `selected` and `base`, each with `in_sample`, `out_of_sample` and `walk_forward` (the stitched walk-forward folds). A study stores them for its best trial, in `best.evaluation` (`in_sample` is the validation window, `out_of_sample` the test window).

- **Drawdown duration and time to recovery.** The risk lab's definition (`domain/risk/performance.py::drawdown`), on the window's daily returns: the duration counts bars from the maximum drawdown's peak to the first bar whose wealth regains the peak within `RECOVERY_TOLERANCE` (1e-9); the time to recovery counts bars from its trough to that bar. Both are null when the window ends below the peak, and the note says how many bars it has been under water.
- **Transaction costs.** Commission plus slippage paid on the window's fills; slippage paid on a fill is its quantity times the distance between its price and the bar's open. Shown in bps of average equity a year (the initial capital and each close, over bars / 252 years) and in bps of traded notional.
- **Directional prediction (ML).** A rule is not a fitted classifier, so its signal is read as one: the position at the close of bar t (long = 1, cash = 0) predicts whether the next close-to-close return, close[t + 1] / close[t] − 1, is positive; a zero return is "not up". Only pairs whose two closes are both in the window count, so the last in-sample label never reads the first test bar. Accuracy, precision, recall and F1 of "up" come from scikit-learn (`zero_division` gives null, with the reason).
- **AUC and calibration.** AUC (`roc_auc_score`) needs a continuous score, and calibration (the Brier score and a five-bin reliability table) a probability. The sandbox accepts long/cash signals only, so both are "not applicable" for every strategy today, with that reason; `evaluation.classification` computes them when given a score or a probability, and the tests pin both.

**Runs stored before M18A.** A run freezes `spec.evaluation` (the measures' version) beside `spec.experiment`, so `config_sha256` is unchanged. A rerun or reproduction measures what its original measured: a run stored before M18A has no flag, so its copies add no `results.evaluation` and still reproduce `identical`. Its comparison cells say "Not recorded", and a new run of the experiment measures them.

### Simulated execution

The research backtest fills every order at the next open with fixed costs, so a run has no realized slippage or fill ratio of its own. `POST /runs/{run_id}/executions` with `{"simulation_id"}` links a stored market simulation (M10) to a completed run as its execution. The owner asserts that the simulation's parent orders (TWAP, VWAP, POV or implementation shortfall agents) stand for the run's trades; nothing is inferred.

- The link is an M1 `Artifact` of kind `simulated_execution`: a receipt with no stored bytes, produced by the simulation, whose provenance names the run and freezes the figures measured when it was linked. Linking the same pair again returns the same link. The run's latest link is the one compared, and deleting the run's experiment deletes its links.
- **Realized slippage** is the parent orders' slippage in bps against the arrival mid, weighted by the quantity each filled. **Fill ratio** is the quantity filled over the quantity asked for. Both are simulated.
- A run with no link shows "Not simulated"; a linked simulation with no parent order shows "Not measured".
- Returns 404 for another owner's or an unknown run or simulation, 409 for a run that has not completed, and 410 when the simulation's stored result is missing.

### Objectives: prediction error and transaction costs

- **`prediction_error`** (minimized) is the directional error rate: the share of a window's pairs whose signal missed the next return's sign, 1 − accuracy. The mean squared error between a signal-implied expected return and the realized return was rejected: a long/cash signal states a direction, not a magnitude, so any expected return given to it would be invented.
- **`transaction_costs`** (minimized) is the commission and slippage paid, in bps of average equity a year. The PRD asks for costs in bps of traded notional, but with fixed commission and slippage rates that ratio is the same for every trial (about `commission_bps + slippage_bps`), so it cannot rank them. Costs a year rank trials by how much they trade. The comparison shows both.
- Both are validated by `StudySpec` like the other objectives, and work for every algorithm and as NSGA-II objectives (TPE, GP and NSGA-II are tested). They are objectives only: `result_constraints` still bound headline metrics.

### Approval thresholds

Promotion to Approved also checks three risk thresholds, read from the environment on every check:

| Variable | Default | Check |
| --- | --- | --- |
| `QUANTA_MODEL_MAX_DRAWDOWN` | 0.25 | The out-of-sample maximum drawdown is at most 25% |
| `QUANTA_MODEL_MIN_DSR` | 0.95 | The deflated Sharpe ratio is at least 0.95, the red team's threshold |
| `QUANTA_MODEL_MAX_PBO` | 0.2 | The probability of backtest overfitting is at most 0.2, the red team's threshold |

- A report without the figure fails the check, with the reason. A threshold at its loosest value (1 for drawdown and PBO, 0 for the DSR) switches the check off. An invalid value falls back to the default.
- Each check (`approval.checks`: id, label, status `pass`, `fail` or `off`, value, threshold and reason) is shown on the version's page, with each failure's reason.
- An approval writes a receipt: an `Artifact` of kind `model_approval`, produced by the version, recording the thresholds and every check's value. `approval.records` lists them, newest first.
- The gate applies to new transitions only. A version approved earlier stays approved when the gate tightens, and promotion past Approved, rollback and demotion are not gated. Its page says when today's gate would refuse it.

### Feature schema

`analytics.strategy_data` names the trailing SMA column `sma_50` whatever the dataset's `window`, and strategies read it by that name. A version registered since M18A derives its feature schema from the run's frozen specification: `signature.input.derived` names `sma_{window}`, and `signature.input.features` lists each feature's name, the column that holds it, its window and its definition. A version registered earlier stored `sma_50` whatever the window; it is read unchanged, with `features` inferred from its strategy schema's window, `features_inferred: true`, and a `features_note`.

### Output artifacts

`GET /runs/{run_id}`, and the experiment's `current` run, carry `artifacts`: the run's output artifacts as the Artifact Explorer lists them (its results document, and the validation reports, risk reports and simulated executions that name it). The experiment page lists them in its Provenance section, each linked to `/research/artifacts?run=…&artifact=…`.

## M15B Research Workbench hub

On 2026-12-10 the user decided that the sidebar's **Research Workbench**, which opened the strategy sandbox at `/lab`, becomes a hub across every experiment. It adds no table, column or migration.

**Routes.** `/workbench` is the hub, in the Research platform group of the sidebar (PRD §11.2 keeps its seven entries). Each tab is a path below it, so it can be linked, and its name is the last crumb of the breadcrumb and the browser tab title.

| Tab | Path | Shows |
| --- | --- | --- |
| Overview | `/workbench` | Counts of experiments, runs, studies, walk-forward results (and how many are nested), models and artifacts; the newest runs; and a link to each of PRD §6.3's nine pages |
| Studies | `/workbench/studies` | Every study: algorithm (with a gp study's acquisition, `xi` or `kappa`, and startup trials), objectives, status, trials, the best value, the best trial's out-of-sample Sharpe ratio, DSR and PBO |
| Walk-Forward | `/workbench/walk-forward` | Completed runs that asked for a single or nested walk-forward, filterable by mode: folds, mean in-sample Sharpe, out-of-sample Sharpe, return and drawdown, decay and positive folds; or the reason it was skipped |
| Comparisons | `/workbench/comparisons` | Completed runs of any experiment and kind, with a check box each; 2 to 8 chosen open `/research/compare?runs=…` |
| Models | `/workbench/models` | The model registry's list: versions, latest stage, Staging and Production-ready holders, synthetic flag |
| Artifacts | `/workbench/artifacts` | Counts per kind and the five newest artifacts, linked into the Artifact Explorer |
| Sandbox | `/workbench/sandbox` | The strategy sandbox, valuation, factor, paper-trading and AMM tools that were `/lab` |

`/lab` redirects to `/workbench/sandbox` and keeps its query and hash, so `/lab?tool=valuation` and `/lab?experiment=…` from lessons and saved experiments still open the right tool. The sitemap lists `/workbench`.

**Labels.** A row on generated data carries **Simulated data**; imported data reads **Historical data**. A study's best value is measured on its selection window, which is in sample to the study; the best trial's out-of-sample Sharpe ratio is on the test window the search never saw. DSR and PBO are over the study's own trials on the selection window. Walk-forward columns say in-sample or out-of-sample (OOS).

**Links.** A study opens its experiment's Optimization section with that study shown (`/research/{experiment_id}?study={run_id}#optimization`), and the experiment page scrolls to a section named in the address's hash. A walk-forward row of the experiment's current run opens its Validation section. Any other completed run opens its Reproducibility Report, because the experiment page shows only the current run's results.

**API.** Four owner-scoped, read-only `GET`s under `/api/v1/research/workbench` (`services/workbench.py`) return what a tab shows in one request, rather than one per experiment.

- The lists are newest first, take `offset` (0 or more) and `limit` (1 to 100, default 20), and return `total`, `offset` and `limit`.
- A row is lean: the run, its experiment's number and title, its strategy, its dataset (`kind`, `label`, `synthetic`), status, progress, the five summary metrics and its timestamps; no specification, provenance or results.
- Results are read only for the rows of the page returned.
- A run is listed only when its experiment belongs to the same owner, and a run whose worker vanished reads `interrupted`, as in `GET /experiments`.
- The walk-forward list filters on the frozen specification in the API process, because JSON paths differ between SQLite and Postgres.

**Limits.**

- The Comparisons tab keeps its choice while paging, but not across a reload.
- The overview reads every run's specification to count walk-forward results; the experiment list (`GET /experiments`) already reads as much.

## Data model

Eleven SQLModel tables are created by the start-up migrations, alongside the existing tables. The data lab adds eight more, described in [DATA_LAB.md](DATA_LAB.md#tables). Timestamps are ISO-8601 UTC strings.

| Table | Fields | Notes |
| --- | --- | --- |
| `ResearchExperiment` | `id`, `owner`, `number`, `title`, `hypothesis`, `hypothesis_registered_at`, `spec` (JSON), `notebook` (JSON: conclusion, limitations, decision), `created_at`, `updated_at`, `strategy_version_id` | Numbered per owner; at most 200 per owner. `strategy_version_id` (item 4) is indexed and may be null |
| `ResearchRun` | `id`, `experiment_id` (foreign key), `owner`, `number`, `kind` (`run`, `rerun`, `reproduce` or `study`), `rerun_of`, `status`, `stage`, `progress` (JSON), `spec` (JSON: the frozen specification, `prior_trials`, the strategy version reference, for a reproduction the pinned `dataset_version`, and for a study its frozen `study` settings), `provenance` (JSON), `results` (JSON), `summary` (JSON), `reproduction` (JSON, reruns and reproductions only), `error`, `created_at`, `started_at`, `finished_at`, `heartbeat_at` (Unix seconds), `duration_ms`, `strategy_version_id`, `execution_config_id`, `environment_id` | Numbered per experiment. List queries skip `results`. The three ids (item 4) are indexed and may be null. |
| `Strategy` | `id`, `owner`, `name`, `created_at` | Item 4; unique on (owner, name); `owner` indexed; no foreign key; never changes |
| `StrategyVersion` | `id`, `owner`, `name`, `version`, `sha256`, `code`, `created_at`, `strategy_id`, `signature` (JSON) | Unique on (owner, name, sha256); `strategy_id` indexed; never changes |
| `DatasetVersion` | `id`, `key`, `version`, `sha256`, `kind`, `meta` (JSON), `quality` (JSON), `created_at` | Unique on (key, sha256); global. An import's bytes are kept outside the database, under `STORAGE/datasets/`. |
| `Artifact` | `id`, `owner`, `kind`, `sha256`, `size`, `media_type`, `storage_ref`, `producer_kind`, `producer_id`, `provenance` (JSON), `created_at` | Unique on (producer_kind, producer_id, kind, sha256); no foreign key |
| `ResearchJob` | `id`, `run_id`, `owner`, `active_owner`, `state`, `attempts`, `deadline_at`, `lease_until`, `worker_id`, `heartbeat_at` (Unix seconds), `idempotency_key`, `error`, `usage` (JSON), `created_at`, `started_at`, `finished_at` | One per run (unique `run_id`); unique on (owner, idempotency_key) and on `active_owner`; no foreign key |
| `ExperimentLink` | `child_id`, `relation`, `parent_id`, `created_at` | Primary key (child_id, relation): one parent per relation; `parent_id` indexed; no foreign key. `relation` is `fork` |
| `Model` | `id`, `owner`, `name`, `description`, `created_at` | [M8](#m8-model-registry); unique on (owner, name); `owner` indexed; no foreign key |
| `ModelVersion` | `id`, `model_id`, `owner`, `version`, `stage`, `holds`, `note`, `selection`, `experiment_id`, `run_id`, `trial_id`, `trial_number`, `dataset_version_id`, `parameters` (JSON), `strategy_schema` (JSON), `signature` (JSON), `code_revision` (JSON), `environment` (JSON), `evaluation` (JSON), `evaluation_sha256`, `artifacts` (JSON), `synthetic`, `created_at` | Unique on (model_id, version) and on (model_id, holds); `owner`, `experiment_id` and `run_id` indexed; no foreign key. Only `stage` and `holds` change. |
| `ModelStageEvent` | `id`, `model_id`, `number`, `owner`, `version_id`, `version`, `kind`, `from_stage`, `to_stage`, `actor`, `reason`, `created_at` | Unique on (model_id, number); `version_id` indexed; no foreign key; never changes |
| `ResearchTrial` | `id`, `run_id`, `experiment_id`, `owner`, `number`, `attempt`, `params` (JSON), `params_sha256`, `status`, `value`, `intermediate` (JSON), `metrics` (JSON), `feasible`, `violations` (JSON), `error`, `seed`, `wall_seconds`, `cpu_seconds`, `sandbox_cpu_seconds`, `created_at` | One per study trial ([M7](#m7-hyperparameter-studies-and-comparison)); unique on (run_id, number); `experiment_id` and `params_sha256` indexed; no foreign key |

Deleting an experiment deletes its runs, their jobs, trials and artifacts, the artifacts of its exported notes, and its links as parent and as child. Its forks remain, without a parent. Strategy and dataset versions, and retained dataset bytes, remain. An experiment whose runs trained a registered model version cannot be deleted (409) until that model is deleted.

## HTTP API

All paths start with `/api/v1/research`. Interactive schemas are at `/docs` on the API.

**Ownership.** Experiments, runs and models belong to the signed-in account or, for a guest, to the signed `quanta_trading_guest` cookie the simulator already uses. The cookie is issued when absent and is valid for 30 days. An experiment, run or model that belongs to someone else returns 404.

**Rate limit.** Requests that start work share the `research` budget of 6 per 60 seconds. The budget is keyed by account, or by client IP for guests, and an exceeded budget returns 429 with `Retry-After: 60`. With Redis configured, an unavailable limiter returns 503. The work-starting requests are creating an experiment with `run: true`, starting a run, rerunning, reproducing and starting a study. Forking starts no run and is not limited.

**Strategy versions and ids.** Experiment summaries and details carry `strategy_version_id`; details also carry `strategy_id`, and each `strategy_versions` entry its `id`. Every run view carries `strategy_version_id`, `execution_config_id` and `environment_id`, each possibly null ([Shared contracts and stable ids](#shared-contracts-and-stable-ids)).

**Jobs.** Every run view (in `runs`, `active_run`, `current`, `GET /runs/{run_id}` and the responses that start or cancel a run) carries `job`: `{id, state, attempts, deadline_at, heartbeat_at, error, usage, created_at, started_at, finished_at}`, or null for a run registered before M3. The five work-starting requests accept an `Idempotency-Key` header ([Idempotent submission](#idempotent-submission)).

| Method | Path | Success | Purpose and errors |
| --- | --- | --- | --- |
| GET | `/options` | 200 | Default specification, limits, synthetic models and scenarios, imported symbols with their dataset versions, the helper list and the templates |
| GET | `/experiments` | 200 | The owner's experiments, most recently updated first, with status, research risk, five metrics and run count |
| POST | `/experiments` | 201 | Register `{title, hypothesis, spec, run, strategy_version_id}`. `run` defaults to `true`, which queues the first run. The optional `strategy_version_id` takes the name and code of one of the owner's strategy versions (404 for another owner's). Returns 409 at 200 experiments; with `run: true`, also 409 while another run is active, 503 when the queue is full, and 429. A refused request registers nothing. |
| GET | `/experiments/{experiment_id}` | 200 | Detail: specification, write-up, lifecycle, research quality, strategy versions, runs, the active run, the full current run, the reproduction, and the lineage (`parent`, `children`) |
| GET | `/experiments/{experiment_id}/edits` | 200 | The audited edits made after the experiment's first result, newest first (item 13) |
| PATCH | `/experiments/{experiment_id}` | 200 | Update `title`, `hypothesis`, `spec`, `strategy_version_id` (as for `POST`) and `notebook` (`conclusion` and `limitations` up to 8,000 characters; `decision` is `trust`, `reject`, `inconclusive` or empty). Returns 409 when changing a locked hypothesis |
| DELETE | `/experiments/{experiment_id}` | 200 | Delete the experiment and its runs. Returns 409 while a run is queued or running, and when its runs trained a registered model version |
| POST | `/experiments/{experiment_id}/runs` | 202 | Queue a run of the current specification. The optional body `{"store": {…}}` runs it on one member of an as-of universe from the data lab ([M4](#m4-data-lab)); 422 when the security is not a member then, 404 for another owner's dataset. Returns 409 with an active run, 503 when the queue is full, and 429 |
| GET | `/runs/{run_id}` | 200 | One run with its frozen specification, provenance and results, and its output `artifacts` (M18A) |
| POST | `/runs/{run_id}/executions` | 201 | Link a stored market simulation `{simulation_id}` to a completed run as its execution ([M18A](#simulated-execution)). Returns the existing link when repeated; 404 for another owner's run or simulation, 409 for a run that has not completed, 410 when the simulation's result is missing |
| POST | `/runs/{run_id}/rerun` | 202 | Run a completed run again on the current data. Returns 409 when it has not completed or another run is active, 503 when the queue is full, and 429 |
| POST | `/runs/{run_id}/reproduce` | 202 | Run a completed run again on the dataset version it read ([M2](#m2-reproduce-and-fork)). Returns 409 when it has not completed, another run is active, or the version's bytes cannot be read back and verified; 503 when the queue is full, and 429 |
| POST | `/experiments/{experiment_id}/fork` | 201 | Copy the experiment's specification into a new experiment linked to it. Optional body `{title, hypothesis}`. Returns 409 at 200 experiments |
| POST | `/runs/{run_id}/cancel` | 202 | Cancel a queued or running run ([Cancellation](#cancellation)). Idempotent: an ended run is returned as it is |
| GET | `/artifacts?kind=…&run_id=…&experiment_id=…&limit=…` | 200 | The owner's artifacts, newest first, with counts per kind and the runs to filter by ([M14b](#m14b-reproducibility-in-the-web)). `run_id` gives the run's lineage, risk reports linked to it included. Returns 422 for an unknown kind or a limit outside 1 to 500 |
| GET | `/artifacts/{artifact_id}` | 200 | One artifact with its provenance and links to its experiment, run or model. Another owner's artifact returns 404 |
| GET | `/artifacts/{artifact_id}/download` | 200 | The artifact's bytes, verified against its SHA-256, as an attachment with `X-Content-SHA256`. Returns 404 for another owner's artifact, and 409 for a receipt, bytes that are gone or bytes that no longer verify |
| GET | `/environment` | 200 | The environment, engine, runtime, commit and hardware this API process would record, in the shape of a run's provenance, with the `environment_id` a run would record. Packages by count and digest. Owner-scoped since item 13: `?run_id=` adds `package_changes` against one of the caller's runs (404 for another owner's) |
| GET | `/strategies` | 200 | The owner's strategies, oldest first, each with its version count and latest version ([item 4](#shared-contracts-and-stable-ids)) |
| GET | `/strategies/{strategy_id}` | 200 | One strategy and its versions (id, number, SHA-256, signature, created), without code. Another owner's returns 404 |
| GET | `/strategy-versions/{version_id}` | 200 | One version with its code and signature, its strategy, the experiments that reference it and its run count. Another owner's returns 404 |
| GET | `/experiments/{experiment_id}/report?format=markdown` or `html` | 200 | Download the research note. Returns 409 before the first completed run |
| POST | `/experiments/{experiment_id}/studies` | 202 | Queue a hyperparameter study of the current specification ([M7](#m7-hyperparameter-studies-and-comparison)). Returns 422 for an invalid search space, constraint or algorithm, 409 with an active run, 503 when the queue is full, and 429 |
| GET | `/runs/{run_id}/trials` | 200 | A study run with its frozen settings and every trial recorded so far, in trial order. Returns 404 for a run that is not a study |
| GET | `/workbench` | 200 | The Research Workbench overview ([M15B](#m15b-research-workbench-hub)): counts of experiments, runs, studies, walk-forward results, nested ones, active runs, models and artifacts, and the 8 newest runs |
| GET | `/workbench/studies?offset=…&limit=…` | 200 | Every study, newest first: frozen settings (a gp study's acquisition included), status, trial counts, the best trial with its out-of-sample Sharpe ratio, DSR and PBO. Returns 422 for an offset below 0 or a limit outside 1 to 100 |
| GET | `/workbench/walk-forward?mode=…&offset=…&limit=…` | 200 | Completed runs that asked for a walk-forward (`mode` `single` or `nested` narrows it), newest first, with each one's out-of-sample aggregate or the reason it was skipped, and whether it is its experiment's current run |
| GET | `/workbench/runs?status=…&offset=…&limit=…` | 200 | Runs of every kind, newest first, optionally of one status, to choose for a comparison; each with the dataset version it read (M18A) |
| GET | `/compare?runs=…&experiments=…` | 200 | Compare 2 to 8 completed runs; an experiment stands for its current run. Returns 422 for fewer than 2 or more than 8, 409 for an experiment without a completed run or an unfinished run |
| GET | `/models` | 200 | The owner's models ([M8](#m8-model-registry)), newest first, each with its version count, latest version, stage holders and synthetic flag; plus `limits` (quotas, the approval minimum and, since M18A, the risk thresholds) |
| POST | `/models` | 201 | Register `{name, description, version: {run_id, trial_number, configuration, note}}`: a model and its first version. Returns 404 for another owner's run, 409 for a run that has not completed, a trial that is not complete, a duplicate name or a full quota, and 422 for `configuration` on a study or `trial_number` on a run |
| GET | `/models/{model_id}` | 200 | The model: versions with lineage, report, allowed moves and approval checks and records; holders; rollback targets; history, newest first; the gate's thresholds and the notice |
| PATCH | `/models/{model_id}` | 200 | Update `description`, the one annotation |
| POST | `/models/{model_id}/versions` | 201 | Register the next version from `{run_id, trial_number, configuration, note}`. Errors as for `POST /models`, without the name |
| GET | `/models/{model_id}/versions/{version}` | 200 | One version with its history |
| POST | `/models/{model_id}/versions/{version}/transitions` | 200 | Move a version: `{to, reason, expected_stage}`. Returns 409 for a move the lifecycle does not allow, a refused approval, or a version that moved meanwhile |
| POST | `/models/{model_id}/rollback` | 200 | `{stage, reason}`: re-promote the previous holder of `staging` or `production_ready`. Returns 409 when there is none or it is no longer approved |
| GET | `/models/{model_id}/history` | 200 | Every stage event, newest first |
| GET | `/models/{model_id}/compare?versions=1,2` | 200 | Compare 2 to 8 versions. Returns 422 for fewer, more or repeated versions, and 404 for a missing version |
| DELETE | `/models/{model_id}` | 204 | Delete the model, its versions and events ([Deletion](#deletion)). Returns 409 while a version is in Staging or Production-ready |

Invalid bodies return 422. The existing request guards still apply to writes: an unlisted `Origin` returns 403, and a body over 1,500,000 bytes returns 413. Every response under `/api/v1/research` carries `Cache-Control: no-store`.

A report is sent as an attachment, with `Content-Type: text/markdown; charset=utf-8` or `text/html; charset=utf-8`. It carries `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; img-src data:`.

## Operations

| Setting | Value |
| --- | --- |
| Runs executing at once | 2 per embedded API process (the `quanta-research` thread pool), or `QUANTA_WORKER_CONCURRENCY` per external worker |
| Sandbox threads | `QUANTA_RESEARCH_WORKERS`, which defaults to the smaller of 4 and the CPU count (2 if the CPU count is unknown), with a minimum of 1. Compose sets 2. The threads are shared by every run in the process that executes them. |
| Queue cap | `QUANTA_RESEARCH_QUEUE` (8) jobs queued, running or cancelling across all processes; the next request gets 503 "The research queue is full. Try again in a minute." |
| Active runs per owner | 1, enforced by the job table; another start gets 409 |
| Run deadline | `QUANTA_RUN_DEADLINE` (900) seconds per attempt |
| Stale running run | No heartbeat for 90 seconds: reported `interrupted` (a live worker renews it) |
| Stale queued run | Queued for 600 seconds: reported `interrupted` |

Each strategy job is one sandbox subprocess under the same limits as the Strategy lab. A guided job has a 2-second process deadline, and an optional Docker job has a 15-second outer limit. A run makes one job per configuration, cut point and alternative path, 20 jobs with the defaults.

**Heartbeats and interrupted runs.** Status, stage, progress and a heartbeat are stored in the database, so any request can follow a run.

- **When heartbeats are written.** Progress writes refresh the heartbeat as each sandbox job finishes, at most once every 0.4 seconds within a stage, and at every stage change.
- **How staleness is applied.** It is applied lazily: any request that reads runs (listing, opening an experiment or a run, starting a run) marks stale runs `interrupted`, with the message "The server stopped before this run finished. Start it again." That is how a restart shows up, including a development `--reload`.
- **Long stages.** The validation, robustness and diagnostics stages write no intermediate progress. Since M3 the worker's lease renewal refreshes the heartbeat every 10 seconds, so a long stage is not reported interrupted while its worker lives. If a reader does declare a run interrupted, the worker discards its result instead of overwriting the `interrupted` status, because the owner may already have started another run.

**Logging.** Each run writes one JSON line to standard error through the `quanta.research` logger, which does not propagate to the root logger. Its fields are:

- `event` (`research_run`), `run_id`, `job_id`, `attempt`, `experiment_id`, `kind`;
- `strategy_version` and `dataset_version` (`key@vN`);
- `status`, which is `completed`; `failed` for a strategy, validation or arithmetic error, whose message is stored; `error` for an unexpected exception, whose traceback is logged while the run stores a generic message; `cancelled`, `deadline`, `released` or `lost` when the worker stopped the job; or `skipped` when the run was no longer queued when its job was claimed;
- `risk`, `configurations`, `engine_version`, `result_sha256`, `verdict`, `error`, `duration_ms` and `workers`.

**Several processes.** Since M3 the queue and the admission state are in the job table, so several API processes and several workers share one queue, one cap and the one-active-run rule. Version numbers stay unique because the tables also constrain `(owner, name, version)` and `(key, version)`: a process that loses the race retries with the next number. The version-numbering lock is still per process; it only reduces those retries.

## Security

- **Isolation.** Strategy code runs only in the configured sandbox, never in the API process. That is the guided interpreter in a fresh `python -I` subprocess, or the optional Docker worker; see the [README](../README.md#python-execution) for their limits. Each configuration, cut point and alternative path is a separate job. Code is limited to 20,000 characters.
- **Ownership.** Every experiment and run query is filtered by owner, and another owner's identifiers return 404. Guest experiments stay with the guest cookie and are not carried into an account on sign-in.
- **Load.** The `research` rate limit, the per-owner active-run rule, the queue cap, the run deadline and the 200-experiment limit bound the work one client can start.
- **Headers.** Research responses carry `Cache-Control: no-store`, in addition to the `X-Content-Type-Options: nosniff` and `Referrer-Policy: same-origin` headers on every API response.
- **HTML export.** Every learner-entered string, and every finding, label and fingerprint, is escaped with `html.escape`, including the title, hypothesis and write-up. Only server-generated numbers and fixed status values, such as the risk level, are inserted unescaped. The page has no script and makes no network request. Its Content-Security-Policy protects the response when a browser renders it; a downloaded file opened later does not carry the header.
- **Markdown export.** The Markdown note inserts the title, hypothesis, conclusion and limitations as written, without escaping. Open it in a viewer that does not run embedded HTML.
- **Errors.** Error messages from the learner's own code are shown to the learner. Unexpected failures store a generic message, and the traceback goes only to the server log.

## PRD mapping

The Quanta Research Platform PRD is a separate document from [PRD.md](../PRD.md) and is not in this repository. The table maps the items of its MVP scope (§19), as given for this implementation, to the code. Paths are relative to `backend/quanta/` unless they start with `frontend/`.

| MVP item | Implemented in |
| --- | --- |
| Reproducible experiments with provenance | `services/experiments.py` (experiments, runs, ownership, queue, lifecycle); `domain/research/provenance.py`; `ResearchExperiment` and `ResearchRun` |
| Dataset versions | `DatasetVersion`; `services/experiments.py::_dataset_version`; `services/market_data.py` (provider interface, cited in code as PRD 8.4) |
| Strategy versions | `StrategyVersion`; `services/experiments.py::_strategy_version` |
| Rerun and reproduce | `POST /runs/{run_id}/rerun` (current data) and `POST /runs/{run_id}/reproduce` (the original dataset version); `provenance.compare`; frozen prior-trial count |
| Train/test split | `domain/research/validation.py::train_test` |
| Walk-forward validation | `validation.folds` and `validation.walk_forward`, rolling or anchored, with a stitched out-of-sample account |
| Nested walk-forward with embargo and purging (M6) | `domain/research/nested.py`; opt-in `validation.nested` |
| Hyperparameter studies and experiment comparison (M7) | `domain/research/hpo/` (space, optimizers, study); `services/studies.py`; `services/comparison.py`; `ResearchTrial`; `frontend/src/features/research/pages/Compare.tsx` and `components/experiment/OptimizationSection.tsx` |
| Model registry (M8) | `services/model_registry.py`; `api/routes/model_registry.py`; `Model`, `ModelVersion`, `ModelStageEvent`; `frontend/src/features/research/pages/ModelRegistry.tsx`, `ModelDetail.tsx` and `ModelCompare.tsx` |
| Benchmark comparison | Benchmark rows in `domain/research/pipeline.py`; comparison metrics in `metrics.HEADLINE` (cited in code as PRD 8.5); the `benchmark` red-team check |
| Parameter sweeps | Grid and limits in `domain/research/spec.py`; `robustness.surface` and `robustness.stability` |
| Transaction-cost stress | `robustness.cost_stress` |
| Overfitting diagnostics | `diagnostics.deflated_sharpe`, `diagnostics.probability_of_overfitting`, `diagnostics.random_timing`, `diagnostics.concentration`; `robustness.seed_dispersion` |
| Look-ahead check | `diagnostics.cut_points` and `diagnostics.lookahead`; causal helpers and the refusal of negative `shift` in `execution/sandbox_worker.py` and `execution/native_worker.py` |
| Research Red Team | `domain/research/redteam.py::checks` and `risk` |
| Research-quality score | `redteam.quality` |
| Structured research note with Markdown/HTML export | `domain/research/report.py`; `GET /experiments/{experiment_id}/report` |
| Registry interface | Routes in `frontend/src/app/App.tsx`; pages in `frontend/src/features/research/pages/`; contract in `frontend/src/features/research/model/registry.ts` |

### Not implemented

These Phase 2 and Phase 3 items are outside this release:

- **Point-in-time universes on real data.** The data lab ([DATA_LAB.md](DATA_LAB.md)) has as-of universes, availability timestamps and delisted securities, but only on its synthetic fixture. Imports still carry one `time` column and no constituent list, and a run reads one member of a universe, not the universe as a portfolio.
- **Corporate actions on imports.** The data lab applies splits, reverse splits, stock and cash dividends on read, without touching raw records, but only to its own store. Imported prices are still used as supplied, with no split or dividend audit; the ±25% integrity flag is only a hint. Mergers, spin-offs and rights issues are deferred.
- **Counterfactual replay.** It is not implemented. The nearest tool is the alternative-path test on synthetic data.
- **Behavioural trading analytics.** The registry does not analyse a learner's own trading, for example simulator journals.
- **Research copilot.** No AI assistant is connected to the registry. The course assistant is separate.
- **Richer event-driven strategy API.** Strategies remain vectorized long/cash signal functions, with no order callbacks, sizing, shorts or intrabar events.
- **PDF beyond browser print.** The HTML note prints to PDF in the browser. The server generates no PDF.
- **Normalized metric and trade tables.** Results are one JSON document per run, with at most 1,000 trades kept.
- **Distributed queue.** Runs use a database-polled job table and `python -m quanta.execution.worker` (M3), with no external broker.
- **Guest-to-account migration.** Guest experiments are not copied into an account on registration or sign-in.
- **Multi-asset portfolios.** One asset per experiment.
- **Paper and live trading.** A research result is not connected to the simulator, a broker or live orders.
