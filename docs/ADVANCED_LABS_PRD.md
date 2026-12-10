<!-- Pasted by the user on 2026-12-09. Edits: removed image links and image-gallery counters; replaced an unrendered mermaid diagram (§10.2) with a text summary of its boxes; restored the model-lifecycle stage numbers as list markers. All other text is verbatim. -->

# **PRD — Quanta Advanced Practical Laboratories**

PRODUCT REQUIREMENTS DOCUMENT · QUANTA · ADVANCED RESEARCH & SIMULATION INFRASTRUCTURE

**Project:** [Quanta](https://github.com/thirza258/quanta?utm_source=chatgpt.com)\
**Feature group:** Advanced Practical Laboratories\
**Priority:** High\
**Product category:** Computational Finance, Quantitative Research, Institutional Trading Simulation\
**Scope:** Four integrated laboratories\
**Target users:** Quantitative researchers, algorithmic traders, portfolio managers, financial engineers, data engineers, and advanced finance students.

# **1. Executive Summary**

Quanta should evolve beyond a conventional learning management system into a computational finance and quantitative research environment.

The Advanced Practical Laboratories initiative introduces four interconnected laboratories:

1. **Institutional Market Simulator** — Simulate realistic exchange mechanics, order books, competing market participants, and execution strategies.
2. **Quantitative Research Workbench** — Develop, optimize, compare, validate, and version quantitative strategies and machine learning models.
3. **Institutional Risk Management Lab** — Evaluate portfolio risk through stress testing, Monte Carlo simulations, factor analysis, liquidity risk, and counterparty exposure.
4. **Financial Data Engineering Lab** — Build reliable financial data pipelines with point-in-time correctness, corporate-action handling, data lineage, and historical reproducibility.

These laboratories should not behave like four disconnected applications. They should share a common computational infrastructure.

For example:

- Financial Data Engineering provides point-in-time datasets.
- Quantitative Research Workbench consumes those datasets to develop strategies.
- Institutional Market Simulator evaluates execution realism.
- Institutional Risk Management Lab evaluates portfolio and strategy risk.
- Research Registry stores experiment provenance, results, and reproducibility metadata.

**Target architecture**

**Financial Data Engineering Lab**

Market data · Corporate actions · Dataset versioning · Data lineage

**Quantitative Research Workbench**

Strategy development · HPO · Validation · Model registry

**Institutional Market Simulator**

Order books · Matching · Execution · Market impact

**Institutional Risk Management Lab**

Portfolio risk · Stress testing · Liquidity · Counterparty exposure

**Shared Quanta Infrastructure**

Research Registry · Experiment Tracking · Dataset Registry · Model Registry · Execution Engine

## **2. Product Vision**

Transform Quanta into an institutional-grade quantitative finance laboratory where users can conduct the complete quantitative investment research lifecycle.

The platform should support:

- Building and validating quantitative investment strategies.
- Simulating realistic market execution.
- Evaluating portfolio and financial risk.
- Processing institutional-quality financial datasets.
- Reproducing historical experiments.
- Comparing research outcomes using rigorous statistical methods.
- Connecting theoretical financial concepts with practical computational experiments.

**Core principle:** Every experiment must be reproducible, every dataset must have traceable provenance, and every performance result must account for realistic assumptions.

# **3. Objectives and Success Criteria**

| Objective                    | Success criteria                                                              |
| ---------------------------- | ----------------------------------------------------------------------------- |
| Realistic trading simulation | L2/L3 order-book simulation with deterministic matching and execution records |
| Research reproducibility     | Experiments can be recreated from versioned configurations and datasets       |
| Advanced model optimization  | Automated search with nested walk-forward evaluation                          |
| Institutional risk analysis  | Portfolio-level and position-level risk metrics with stress scenarios         |
| Reliable financial data      | Point-in-time data and corporate-action adjustments                           |
| Cross-laboratory integration | A single experiment can connect data, strategy, execution, and risk analysis  |
| Desktop integration          | Laboratories can be accessed through the native Quanta desktop client         |
| Educational integration      | Labs provide guided exercises, documentation, and practical assessments       |

## **4. Scope and Product Principles**

### **4.1 In scope**

- Four integrated laboratories.
- Shared experiment and dataset identifiers.
- Versioned configurations and research artifacts.
- Interactive visualizations.
- Python-based quantitative computation.
- Integration with the existing C++ simulation engine.
- Native desktop and web interfaces.
- Background computation and job management.
- Educational exercises and advanced practical projects.

### **4.2 Out of scope for the initial release**

- Live brokerage order execution.
- Custody of financial assets.
- Real-money trading.
- Exchange connectivity requiring production exchange credentials.
- Claims of regulatory certification.
- Unverified real-time institutional market data.

The platform should initially operate in research, historical replay, and simulation modes.

# **5. Laboratory A — Institutional Market Simulator**

## **5.1 Purpose**

Expand the existing Quanta trading simulator into a realistic electronic exchange simulation environment.

Users should be able to study how orders interact, how liquidity is formed, how execution algorithms behave, and how trading decisions influence market prices.

This laboratory should become one of Quanta's primary differentiators.

## **5.2 Functional requirements**

### **A. Multi-level order book**

Implement a complete order-book engine.

| Feature         | Description                                               |
| --------------- | --------------------------------------------------------- |
| Level 1         | Best bid, best ask, spread, and last traded price         |
| Level 2         | Aggregated price-level market depth                       |
| Level 3         | Individual order-level visibility                         |
| Order priority  | Price-time priority and configurable alternative priority |
| Order lifecycle | Submit, amend, cancel, partially fill, fully fill         |
| Queue position  | Track order priority within each price level              |
| Market depth    | Bid/ask depth visualization                               |
| Trade tape      | Chronological execution history                           |

Support order types:

- Market orders.
- Limit orders.
- Stop orders.
- Stop-limit orders.
- IOC (Immediate-or-Cancel).
- FOK (Fill-or-Kill).
- Post-only orders.
- Hidden and iceberg orders.
- Pegged orders, where supported by the selected exchange model.

### **B. Exchange matching engine**

Develop a configurable exchange matching framework.

Required matching algorithms:

1. Price-time priority.
2. Pro-rata allocation.
3. Auction-based matching.
4. Configurable exchange-specific matching rules.

The engine must support:

- Deterministic order processing.
- Partial execution.
- Multiple simultaneous participants.
- Order validation.
- Tick-size and lot-size constraints.
- Trading-session rules.
- Execution reports.
- Order rejection reasons.
- Event replay.

**Technical requirement:** Matching and order-book operations should be implemented in the existing native C++ engine where practical. Python should provide the research interface, configuration, and orchestration layer.

### **C. Competing market participants**

Create configurable simulated market participants.

**Market Makers**

Maintain bid/ask quotes, manage inventory, and control spread exposure.

**Institutional Execution Agents**

Execute large orders through TWAP, VWAP, POV, and implementation-shortfall strategies.

**Quantitative Trading Agents**

Use signals, statistical arbitrage, momentum, mean reversion, and other configurable strategies.

**Retail Participants**

Generate configurable market and limit-order flow with behavioral assumptions.

Participants should have configurable:

- Starting capital.
- Inventory limits.
- Order submission frequency.
- Risk tolerance.
- Execution policies.
- Strategy parameters.
- Information availability.
- Reaction delays.
- Randomness seeds.

All agent behavior must be configurable and reproducible.

### **D. Market impact modeling**

Implement execution and price-impact models.

Required models:

- Temporary market impact.
- Permanent market impact.
- Bid-ask spread costs.
- Slippage.
- Market depth consumption.
- Participation-rate constraints.
- Adverse selection.
- Execution delay and latency.

Advanced models:

- Almgren–Chriss execution framework.
- Square-root market impact model.
- Order-flow imbalance.
- Volume-sensitive impact.
- Liquidity-dependent execution cost.

### **E. Auctions and circuit breakers**

Support:

- Opening auctions.
- Closing auctions.
- Call auctions.
- Volatility interruptions.
- Trading halts.
- Price limits.
- Circuit breakers.
- Trading-session transitions.

Users should be able to compare continuous trading against auction-based price discovery.

### **F. Market-maker inventory management**

Implement inventory-aware market-making agents.

Include:

- Inventory exposure.
- Reservation price.
- Bid/ask skew.
- Inventory penalties.
- Spread optimization.
- Inventory risk limits.
- Mark-to-market profit and loss.

Advanced implementation can introduce the Avellaneda–Stoikov market-making model.

## **5.3 User interface**

The interface should contain:

| Panel               | Function                                          |
| ------------------- | ------------------------------------------------- |
| Price chart         | Candlesticks, volume, indicators, executed trades |
| Order book          | Bid/ask depth and individual order visibility     |
| Trade tape          | Real-time simulated executions                    |
| Order entry         | Submit and manage orders                          |
| Participant monitor | Inspect competing agents                          |
| Portfolio panel     | Cash, inventory, P&L, exposure                    |
| Execution analytics | Slippage, fill rate, market impact                |
| Simulation controls | Start, pause, resume, step, reset, replay         |

### **5.4 Advanced practical exercises**

1. Compare price-time priority against pro-rata allocation.
2. Analyze order-book imbalance and short-term price movement.
3. Measure execution cost for large orders.
4. Implement a TWAP execution algorithm.
5. Implement an inventory-aware market maker.
6. Compare continuous trading and call auctions.
7. Study liquidity depletion during simulated market stress.

### **5.5 Acceptance criteria**

- Level 1, Level 2, and Level 3 data structures work correctly.
- Matching engine passes deterministic unit and integration tests.
- Partial fills and cancellations are correctly handled.
- Multiple participants can interact within one simulation.
- Auction and circuit-breaker rules can be configured.
- Execution reports include slippage and transaction costs.
- Simulation state can be saved and replayed.
- Python and C++ reference implementations pass differential tests where applicable.

# **6. Laboratory B — Quantitative Research Workbench**

## **6.1 Purpose**

Expand the existing research registry into a comprehensive quantitative research and model experimentation platform.

Users should be able to manage the entire strategy development lifecycle:

1. Define a research hypothesis.
2. Select a dataset.
3. Configure a strategy or model.
4. Run experiments.
5. Optimize parameters.
6. Validate using robust evaluation methods.
7. Compare competing experiments.
8. Register successful models.
9. Reproduce previous results.

## **6.2 Functional requirements**

### **A. Automated hyperparameter optimization**

Introduce an extensible hyperparameter optimization framework.

Required search strategies:

- Grid Search.
- Random Search.
- Bayesian Optimization.
- Tree-structured Parzen Estimator (TPE).
- Successive Halving.
- Hyperband.

Parameters should support:

- Continuous values.
- Integer ranges.
- Categorical choices.
- Conditional parameters.
- Logarithmic search spaces.
- Custom parameter constraints.

Example:

```
search_space = {    "lookback": {        "type": "integer",        "low": 5,        "high": 120    },    "learning_rate": {        "type": "float",        "low": 0.00001,        "high": 0.1,        "log": True    },    "model": {        "type": "categorical",        "choices": ["xgboost", "lightgbm", "random_forest"]    }}
```

Every optimization run must record:

- Search algorithm.
- Parameter space.
- Evaluation metric.
- Dataset version.
- Trial configurations.
- Execution duration.
- Objective values.
- Failed trials.
- Random seed.
- Resource consumption.

### **B. Nested walk-forward validation**

This is a critical requirement for financial model evaluation.

Implement:

- Expanding-window validation.
- Rolling-window validation.
- Nested walk-forward optimization.
- Training, validation, and test separation.
- Embargo periods.
- Purging overlapping labels.
- Time-aware cross-validation.
- Multiple testing diagnostics.

The system must prevent information leakage from future observations into training or validation.

Recommended validation structure:

**Nested walk-forward validation**

**Outer loop**

Unseen out-of-sample performance evaluation

Training window

Outer test window

**Inner loop**

Hyperparameter selection without using the outer test window

Inner training windows

Inner validation windows

Best configuration selection

**Final evaluation**

Aggregate untouched outer test results and assess stability.

### **C. Bayesian optimization**

Provide a dedicated Bayesian optimization module.

Requirements:

- Gaussian Process optimization.
- TPE-based optimization.
- Acquisition functions.
- Expected Improvement.
- Upper Confidence Bound.
- Probability of Improvement.
- Multi-objective optimization.
- Parallel trial execution.
- Early stopping.
- Search-space visualization.

Allow optimization objectives such as:

- Maximize Sharpe ratio.
- Maximize Sortino ratio.
- Minimize maximum drawdown.
- Minimize prediction error.
- Maximize risk-adjusted return.
- Minimize turnover and transaction costs.

Support constraints so that optimization cannot produce attractive but operationally unrealistic results.

### **D. Experiment comparison and lineage**

Extend the existing research registry.

Each experiment should have:

- Unique experiment ID.
- Parent experiment ID.
- Strategy version.
- Dataset version.
- Code revision / Git commit.
- Model configuration.
- Feature configuration.
- Execution configuration.
- Evaluation configuration.
- Random seed.
- Environment metadata.
- Start and completion timestamps.
- Output artifact references.

Comparison interface should support:

| Category   | Metrics                                            |
| ---------- | -------------------------------------------------- |
| Return     | CAGR, total return, annualized return              |
| Risk       | Volatility, Sharpe, Sortino, Calmar                |
| Drawdown   | Maximum drawdown, duration, recovery               |
| Trading    | Win rate, turnover, profit factor                  |
| Execution  | Slippage, fill ratio, transaction costs            |
| ML         | Accuracy, precision, recall, F1, AUC, calibration  |
| Robustness | Fold consistency, parameter stability, sensitivity |

Users should be able to compare:

- Two or more experiments.
- Strategy versions.
- Model versions.
- Dataset versions.
- Different execution assumptions.
- In-sample and out-of-sample results.

### **E. Model registry and versioning**

Introduce a centralized model registry.

Model lifecycle:

1. **Development**

Model created during research.

2. **Validation**

Statistical and out-of-sample checks.

3. **Approved**

Meets defined quality and risk requirements.

4. **Staging**

Available for controlled simulation.

5. **Production-ready**

Approved for an explicitly configured deployment workflow.

6. **Archived**

Preserved for historical reproducibility.

Store:

- Model artifacts.
- Model architecture.
- Feature schema.
- Training configuration.
- Evaluation reports.
- Dataset references.
- Code revision.
- Dependencies.
- Model signatures.
- Version history.

Support model rollback and side-by-side evaluation.

### **F. Reproducible research environments**

Each experiment should declare its computational environment.

Include:

- Python version.
- Dependency lockfile.
- Container image or environment specification.
- Native engine version.
- Hardware metadata.
- Random seeds.
- Dataset checksums.
- Configuration snapshot.
- Git commit.

Allow users to recreate experiments without relying on the latest dependency versions.

### **6.3 User interface**

Required pages:

1. Research Overview.
2. Experiment Explorer.
3. Experiment Configuration.
4. Hyperparameter Optimization.
5. Walk-Forward Validation.
6. Experiment Comparison.
7. Model Registry.
8. Artifact Explorer.
9. Reproducibility Report.

### **6.4 Advanced practical exercises**

- Optimize a momentum strategy using Bayesian optimization.
- Compare grid search and TPE.
- Implement nested walk-forward validation.
- Detect overfitting in a strategy with many parameters.
- Compare model stability across market regimes.
- Reproduce an experiment from its stored metadata.
- Investigate how transaction costs affect strategy selection.

### **6.5 Acceptance criteria**

- Multiple optimization algorithms are supported.
- Nested walk-forward validation works without temporal leakage.
- Every experiment stores complete lineage metadata.
- Experiments can be compared across versions.
- Models can be registered and versioned.
- Experiment environments can be reconstructed.
- Failed and interrupted trials are recoverable.
- Optimization supports resource limits and cancellation.
- Results integrate with the existing Research Registry.

# **7. Laboratory C — Institutional Risk Management Lab**

## **7.1 Purpose**

Build a professional portfolio risk analysis environment.

The laboratory should allow users to evaluate the potential losses, risk exposures, liquidity constraints, and systemic vulnerabilities of investment portfolios and trading strategies.

It must support both historical and hypothetical scenario analysis.

## **7.2 Functional requirements**

### **A. Portfolio risk analytics**

Implement the following metrics:

| Category                  | Metrics                                       |
| ------------------------- | --------------------------------------------- |
| Return                    | Expected return, CAGR, total return           |
| Volatility                | Standard deviation, downside deviation        |
| Risk-adjusted performance | Sharpe, Sortino, Calmar                       |
| Drawdown                  | Maximum drawdown, recovery time               |
| Tail risk                 | VaR, Expected Shortfall                       |
| Exposure                  | Gross exposure, net exposure, leverage        |
| Concentration             | Asset, sector, industry, factor concentration |
| Liquidity                 | Days to liquidate, liquidity-adjusted losses  |

Support portfolio-level and asset-level analysis.

### **B. Portfolio stress testing**

Provide configurable stress scenarios.

Historical scenarios:

- Global Financial Crisis.
- European sovereign debt crisis.
- COVID-19 market shock.
- 2022 inflation and interest-rate shock.
- Other supported historical periods with validated data.

Hypothetical scenarios:

- Equity market decline.
- Sudden volatility expansion.
- Interest-rate shock.
- Credit spread widening.
- Currency depreciation.
- Liquidity deterioration.
- Commodity price shock.
- Correlation breakdown.

Users should be able to create custom scenarios and apply multiple shocks simultaneously.

Every scenario should record:

- Shock assumptions.
- Affected risk factors.
- Scenario source.
- Calculation methodology.
- Portfolio valuation assumptions.
- Resulting losses.
- Limitations.

### **C. Monte Carlo scenario generation**

Implement Monte Carlo simulation for portfolio risk estimation.

Initial supported models:

- Multivariate normal returns.
- Historical bootstrap.
- Block bootstrap.
- Multivariate Student's t distribution.

Advanced extensions:

- GARCH-based volatility simulation.
- Regime-switching models.
- Stochastic correlation models.
- Copula-based dependence modeling.
- Jump-diffusion processes.

Outputs:

- Simulated portfolio return distributions.
- Loss probability.
- VaR and Expected Shortfall.
- Drawdown distributions.
- Probability of breaching risk limits.
- Confidence intervals.

Provide simulation controls for:

- Number of simulations.
- Time horizon.
- Sampling method.
- Correlation assumptions.
- Random seed.
- Confidence level.

### **D. Factor exposure decomposition**

Support quantitative factor risk models.

Initial factor models:

- Market beta.
- Size.
- Value.
- Momentum.
- Quality.
- Low volatility.
- Profitability.
- Investment.

Allow additional custom factors.

Provide:

- Factor exposure.
- Factor contribution to portfolio risk.
- Factor return attribution.
- Factor covariance matrix.
- Residual risk.
- Rolling factor exposure.
- Factor concentration.

Use regression-based factor attribution and clearly distinguish estimated exposures from realized attribution.

### **E. Liquidity-adjusted VaR**

Traditional VaR does not fully represent the cost of liquidating illiquid positions.

Introduce liquidity-aware risk calculations.

Include:

- Bid-ask spread.
- Market depth.
- Average daily volume.
- Participation-rate constraints.
- Expected liquidation duration.
- Market impact.
- Transaction costs.
- Liquidity deterioration scenarios.

Calculate:

- Conventional VaR.
- Liquidity-adjusted VaR.
- Expected liquidation cost.
- Time-to-liquidate.
- Liquidation-adjusted portfolio loss.

Connect the calculations with the Institutional Market Simulator where order-book data is available.

### **F. Counterparty exposure**

Introduce counterparty credit risk analysis.

Include:

- Counterparty identification.
- Exposure by counterparty.
- Current exposure.
- Potential future exposure.
- Netting sets.
- Collateral assumptions.
- Wrong-way risk scenarios.
- Counterparty concentration.

Advanced extensions:

- Credit Valuation Adjustment (CVA).
- Funding Valuation Adjustment (FVA).
- Potential Future Exposure (PFE) profiles.
- Expected Exposure (EE).
- Expected Positive Exposure (EPE).

Clearly distinguish simplified educational models from production-grade valuation frameworks.

### **G. Scenario-based portfolio analysis**

Create a unified scenario engine that can evaluate portfolios under multiple market conditions.

Example:

```
scenario:
  name: "Severe Liquidity Shock"

  shocks:
    equity_market: -0.25
    volatility: 2.0
    interest_rates_bps: 150
    credit_spreads_bps: 300
    market_liquidity: -0.60

  constraints:
    max_participation_rate: 0.10
    liquidation_horizon_days: 5
```

The configuration is illustrative; the calculation engine must define the precise interpretation, units, and dependencies of each shock.

## **7.3 User interface**

Required dashboard components:

| Panel                 | Function                         |
| --------------------- | -------------------------------- |
| Portfolio overview    | Assets, allocation, exposures    |
| Risk summary          | VaR, ES, volatility, drawdown    |
| Factor analysis       | Factor exposure and contribution |
| Stress testing        | Scenario impact and losses       |
| Monte Carlo           | Return and loss distributions    |
| Liquidity analysis    | Liquidation cost and horizon     |
| Counterparty analysis | Exposure and concentration       |
| Risk reports          | Exportable research reports      |

### **7.4 Advanced practical exercises**

1. Compare historical VaR and parametric VaR.
2. Implement Monte Carlo portfolio simulation.
3. Evaluate a portfolio under a correlation breakdown.
4. Measure liquidity-adjusted losses.
5. Perform factor risk decomposition.
6. Analyze counterparty exposure under stress.
7. Construct a multi-factor portfolio stress scenario.

### **7.5 Acceptance criteria**

- Risk metrics are validated against reference calculations.
- Historical and hypothetical stress scenarios are supported.
- Monte Carlo results are reproducible through random seeds.
- Factor exposures and contributions can be inspected.
- Liquidity assumptions are explicitly recorded.
- Counterparty exposure supports netting and collateral assumptions.
- Scenario results can be compared.
- Reports preserve calculation methodology and input provenance.
- Risk calculations integrate with the Research Registry.

# **8. Laboratory D — Financial Data Engineering Lab**

## **8.1 Purpose**

Build a dedicated environment for financial data acquisition, validation, transformation, storage, and reproducibility.

This laboratory is essential because quantitative models are only as reliable as their underlying data.

The main priority is preventing common financial research errors, particularly:

- Look-ahead bias.
- Survivorship bias.
- Incorrect corporate-action adjustments.
- Missing historical constituents.
- Timestamp misalignment.
- Data leakage.
- Inconsistent revisions to historical datasets.

## **8.2 Functional requirements**

### **A. Point-in-time financial databases**

Implement point-in-time data storage.

Every financial observation should distinguish:

- Event time: when something occurred.
- Publication time: when the information became publicly available.
- Ingestion time: when Quanta received the information.
- Effective time: when the information became applicable.

This is critical for historical strategy research.

Example:

A company's quarterly financial report may describe the previous quarter but only become public several weeks later. A strategy must not access that report before its actual publication time.

Support:

- Point-in-time financial statements.
- Historical market data.
- Historical index constituents.
- Historical sector classifications.
- Earnings announcements.
- Corporate events.
- Revised financial data.

### **B. Corporate actions**

Implement corporate-action processing.

Supported events:

- Stock splits.
- Reverse splits.
- Cash dividends.
- Stock dividends.
- Rights issues.
- Mergers.
- Acquisitions.
- Delistings.
- Spin-offs.
- Symbol changes.

Provide configurable adjustment policies:

- Raw prices.
- Split-adjusted prices.
- Dividend-adjusted prices.
- Total-return series.

Store raw data separately from adjusted representations.

**Important:** Corporate-action processing must not silently overwrite original market data.

### **C. Survivorship-bias prevention**

Historical universes must include securities that no longer exist.

Support:

- Delisted securities.
- Historical index membership.
- Historical ticker changes.
- Bankruptcy and liquidation events.
- Historical sector classifications.
- Security identifiers independent of ticker symbols.

Users should be able to construct a historical investment universe as it existed at a particular point in time.

### **D. Market-data ingestion**

Create an extensible ingestion framework.

Supported data types:

- OHLCV.
- Tick data.
- Trades.
- Quotes.
- Order-book snapshots.
- Corporate actions.
- Financial statements.
- Economic indicators.
- Interest-rate data.
- FX data.
- Commodity data.

Support data source adapters for:

- Local CSV files.
- Parquet datasets.
- REST APIs.
- Database connections.
- Streaming interfaces.
- User-defined providers.

Do not hard-code dependence on one market-data provider.

### **E. Streaming data pipelines**

Introduce streaming infrastructure for simulated and historical market events.

Requirements:

- Event ingestion.
- Event timestamp normalization.
- Schema validation.
- Duplicate detection.
- Out-of-order event handling.
- Retry policies.
- Backpressure.
- Dead-letter handling.
- Consumer monitoring.

Streaming pipelines should integrate with the Institutional Market Simulator.

The initial version may prioritize simulated event streams and historical replay before external live data connections.

### **F. Data quality framework**

Build an automated data-quality engine.

Required validation:

| Validation                  | Purpose                                  |
| --------------------------- | ---------------------------------------- |
| Missing-value checks        | Identify incomplete records              |
| Duplicate detection         | Prevent duplicate observations           |
| Timestamp validation        | Detect invalid chronological ordering    |
| Price validation            | Identify impossible or suspicious values |
| Volume validation           | Detect anomalous volume records          |
| Corporate-action checks     | Detect inconsistent adjustment factors   |
| Schema validation           | Ensure consistent data structures        |
| Cross-source reconciliation | Compare overlapping data sources         |

Advanced checks:

- Outlier detection.
- Statistical distribution drift.
- Historical revision detection.
- Cross-asset consistency.
- Market-calendar validation.
- Trading-session validation.

Every quality check should produce an auditable result.

### **G. Data lineage and provenance**

Every dataset should have traceable lineage.

Store:

- Dataset ID.
- Dataset version.
- Source provider.
- Original source identifiers.
- Ingestion timestamp.
- Transformation steps.
- Schema version.
- Validation results.
- Adjustment methodology.
- Code revision.
- Content checksum.
- Parent dataset references.

Users should be able to inspect the full transformation history.

### **H. Historical dataset versioning**

Introduce immutable dataset snapshots.

Users should be able to:

- Create a dataset version.
- Compare dataset versions.
- Restore an earlier version.
- Inspect changed records.
- Identify modified source data.
- Reproduce an experiment using its original dataset version.

Prefer content-addressed storage and deduplication rather than copying entire datasets for every experiment.

## **8.3 User interface**

Required pages:

1. Data Catalog.
2. Dataset Explorer.
3. Data Ingestion Manager.
4. Pipeline Designer.
5. Data Quality Dashboard.
6. Corporate Actions Explorer.
7. Point-in-Time Database Explorer.
8. Data Lineage Viewer.
9. Dataset Version Manager.
10. Streaming Monitor.

### **8.4 Advanced practical exercises**

- Build a historical equity dataset with delisted securities.
- Reconstruct index constituents for a historical date.
- Detect look-ahead bias in a financial dataset.
- Implement split and dividend adjustments.
- Build an OHLCV ingestion pipeline.
- Detect duplicate and inconsistent market records.
- Reproduce a historical strategy using an older dataset version.
- Compare the results of raw-price and total-return backtests.

### **8.5 Acceptance criteria**

- Point-in-time queries respect publication and effective timestamps.
- Corporate actions preserve raw source data.
- Delisted securities can be included in historical universes.
- Data ingestion supports retry and failure recovery.
- Data-quality checks are configurable.
- Every dataset has versioned lineage metadata.
- Dataset snapshots are reproducible.
- Historical experiments can reference immutable dataset versions.
- Data pipelines integrate with the other three laboratories.

# **9. Cross-Laboratory Integration**

This is the most important architectural requirement.

The four laboratories must use shared contracts and identifiers rather than implementing their own disconnected data and experiment systems.

## **9.1 End-to-end workflow**

## **Quantitative research lifecycle**

1. **Acquire financial data**

   Financial Data Engineering ingests market and fundamental data.
2. **Create a versioned dataset**

   Data validation, point-in-time correctness, and lineage are recorded.
3. **Develop a strategy**

   Quantitative Research Workbench configures features, signals, and models.
4. **Optimize and validate**

   Bayesian optimization and nested walk-forward validation evaluate model robustness.
5. **Simulate execution**

   Institutional Market Simulator evaluates order execution and realistic transaction costs.
6. **Evaluate portfolio risk**

   Institutional Risk Lab analyzes exposures, stress scenarios, and liquidity.
7. **Register research results**

   Research Registry stores experiment lineage, model versions, and final reports.

## **9.2 Shared data contracts**

Define shared schemas for:

- Dataset.
- DatasetVersion.
- Strategy.
- StrategyVersion.
- Experiment.
- ExperimentRun.
- Model.
- ModelVersion.
- Simulation.
- Order.
- Execution.
- Portfolio.
- RiskReport.
- Scenario.
- Artifact.

Example experiment structure:

```
{
  "experiment_id": "exp_001",
  "strategy_id": "momentum_v1",
  "dataset_version_id": "dataset_2026_001",
  "model_version_id": "model_001",
  "execution_config_id": "execution_001",
  "risk_config_id": "risk_001",
  "code_revision": "git_commit_hash",
  "random_seed": 42,
  "environment_id": "env_001",
  "status": "completed"
}
```

This is an illustrative contract. The actual implementation should follow Quanta's existing schema conventions and use stable IDs.

## **9.3 Integration requirements**

- Every experiment must reference its dataset version.
- Every simulation must reference its execution configuration.
- Every risk report must reference its portfolio and scenario configuration.
- Every registered model must reference its training experiment.
- Every output artifact must have provenance metadata.
- Every laboratory must use shared authorization and project ownership rules.
- Existing Research Registry functionality should be extended, not duplicated.

# **10. Technical Architecture**

## **10.1 Architecture principles**

The laboratories should extend the existing Quanta architecture instead of introducing an unrelated infrastructure stack.

Recommended principles:

1. Preserve the existing FastAPI backend.
2. Reuse the existing C++17 simulation engine.
3. Reuse the existing research registry.
4. Keep Python as the primary research and scientific-computing interface.
5. Use DuckDB and Parquet for analytical data workloads where appropriate.
6. Use asynchronous background workers for expensive jobs.
7. Keep computation separate from the interactive frontend.
8. Maintain compatibility with the native desktop client.
9. Keep laboratory boundaries modular.
10. Avoid introducing unnecessary distributed services before workload requirements justify them.

## **10.2 Proposed architecture**

```text
Web UI / native desktop -> FastAPI (auth) -> labs (Data Engineering, Research Workbench,
Market Simulator, Risk Management) -> compute (Python runtime, C++17 matching engine,
optimization workers, risk engine) -> shared research infrastructure (Research, Model and
Dataset registries, artifact store) -> storage (relational DB, DuckDB, Parquet, job queue)
```

## **10.3 Technology recommendations**

| Component             | Recommendation                                                |
| --------------------- | ------------------------------------------------------------- |
| Backend API           | Existing FastAPI                                              |
| Native simulation     | Existing C++17 engine                                         |
| Research computation  | Python, NumPy, pandas, SciPy                                  |
| Financial time series | Polars / pandas                                               |
| Analytical storage    | DuckDB + Parquet                                              |
| Relational metadata   | Existing relational database                                  |
| Background jobs       | Existing Redis-based infrastructure, if available             |
| Optimization          | Optuna, with extensible optimizer adapters                    |
| ML models             | Existing ML stack; optional PyTorch and boosting libraries    |
| Visualization         | Existing Quanta frontend charting stack                       |
| Desktop               | Existing native Qt client                                     |
| Artifact storage      | Existing artifact infrastructure or compatible object storage |
| Testing               | pytest, C++ unit tests, integration and differential tests    |

These are integration recommendations, not a requirement to replace existing libraries. Conduct a dependency and architecture audit before adding alternatives.

## **10.4 Computation isolation**

Research code must not execute inside the API process.

Implement isolated execution workers with:

- CPU and memory limits.
- Job timeouts.
- Cancellation.
- Dependency isolation.
- Controlled filesystem access.
- Restricted network access.
- Execution logs.
- Output artifact validation.

Do not treat a Python virtual environment alone as a security boundary for untrusted code. Use stronger process or container isolation.

# **11. UI/UX Requirements**

The laboratories should look and feel like professional quantitative finance software, not a conventional online course platform.

## **11.1 Design direction**

Reference design principles from:

- MATLAB.
- Bloomberg Terminal.
- Refinitiv Workspace.
- QuantConnect.
- JupyterLab.
- Professional financial research workstations.

The objective is not to copy their interfaces but to adopt their information density, analytical workflows, and professional interaction patterns.

## **11.2 Navigation**

Recommended navigation:

**QUANTA**

Research Platform

&#x20;Curriculum

&#x20;Trading Simulator

&#x20;Financial Data Lab

&#x20;Research Workbench

&#x20;Risk Management Lab

&#x20;Research Registry

&#x20;Model Registry

## **11.3 UX requirements**

- Configurable analytical dashboards.
- Dockable and resizable panels.
- Multi-tab research sessions.
- Advanced filtering and sorting.
- Keyboard shortcuts.
- Contextual documentation.
- Interactive charts and data tables.
- Exportable reports.
- Persistent workspace layouts.
- Dark and light themes.
- Responsive web interface.
- Native desktop integration.

The desktop client should support advanced multi-panel workflows while the web interface should provide convenient access to the same core research objects.

# **12. Security, Reliability, and Governance**

These laboratories will process potentially expensive computations and user-supplied research code. Security and reproducibility must be first-class requirements.

## **12.1 Security**

- Role-based access control.
- Project-level resource ownership.
- Isolated computation workers.
- API rate limiting.
- Job quotas.
- Secure credential storage.
- Dataset access controls.
- Audit logs.
- Dependency vulnerability scanning.
- Input validation.
- Artifact access authorization.

## **12.2 Reliability**

- Worker health monitoring.
- Retry policies.
- Graceful worker shutdown.
- Job recovery.
- Computation timeouts.
- Idempotent job submission.
- Database transaction integrity.
- Artifact consistency checks.
- Persistent experiment metadata.
- Backup and recovery procedures.

## **12.3 Research integrity**

Quanta must clearly distinguish:

- Historical market data.
- Synthetic market data.
- Simulated execution.
- Estimated financial parameters.
- Hypothetical stress scenarios.
- Actual observed performance.
- In-sample results.
- Out-of-sample results.

Never present simulated returns as actual investment performance.

Every generated report should document its assumptions and limitations.

# **13. Implementation Roadmap**

The four laboratories should not be developed simultaneously as independent systems. Build shared foundations first, then integrate progressively.

**Phase 1 — Shared Research Infrastructure**

Critical

Foundation

- Audit existing Research Registry and architecture.
- Define shared schemas and identifiers.
- Introduce dataset and artifact versioning.
- Add experiment lineage.
- Implement execution-job lifecycle and isolation.
- Establish common APIs.

  Exit condition: all labs can use shared experiment and artifact infrastructure.

**Phase 2 — Financial Data Engineering Lab**

Data foundation

- Data catalog and ingestion adapters.
- Data-quality framework.
- Corporate-action processing.
- Point-in-time database support.
- Survivorship-bias-aware universe construction.
- Dataset snapshots and lineage viewer.

  Exit condition: reproducible, point-in-time datasets are available to research jobs.

**Phase 3 — Quantitative Research Workbench**

Research foundation

- Experiment comparison.
- Optimization framework.
- Nested walk-forward validation.
- Model registry.
- Reproducibility environment.
- Research reports.

  Exit condition: a user can optimize and reproduce a strategy experiment.

**Phase 4 — Institutional Market Simulator**

Execution realism

- L2/L3 order book.
- Matching algorithms.
- Multi-agent participants.
- Auction and circuit-breaker support.
- Market-impact modeling.
- Market-maker inventory management.

  Exit condition: research strategies can be tested under configurable execution conditions.

**Phase 5 — Institutional Risk Management Lab**

Risk analytics

- Portfolio risk metrics.
- Stress-testing framework.
- Monte Carlo engine.
- Factor decomposition.
- Liquidity-adjusted VaR.
- Counterparty exposure.

  Exit condition: experiments and simulations can produce integrated risk reports.

**Phase 6 — Unified Laboratory Experience**

Product integration

- Unified navigation.
- Cross-laboratory workflows.
- Desktop integration.
- Interactive analytical dashboards.
- Exportable reports.
- End-to-end testing and performance optimization.

  Exit condition: users can complete the full quantitative research lifecycle in Quanta.

## **13.1 Suggested prioritization**

| Priority | Deliverable                                                     |
| -------- | --------------------------------------------------------------- |
| P0       | Shared experiment, dataset, and artifact contracts              |
| P0       | Point-in-time data and dataset versioning                       |
| P0       | Nested walk-forward validation                                  |
| P0       | Experiment lineage and reproducibility                          |
| P1       | Hyperparameter optimization                                     |
| P1       | L2 order book and matching engine extensions                    |
| P1       | Portfolio stress testing and Monte Carlo                        |
| P1       | Corporate actions and survivorship-bias prevention              |
| P2       | L3 order book and multi-agent simulation                        |
| P2       | Liquidity-adjusted VaR and factor decomposition                 |
| P2       | Model registry and advanced optimization                        |
| P3       | Counterparty risk and advanced market-making                    |
| P3       | Advanced streaming infrastructure and broader desktop workflows |

# **14. Testing Strategy**

Testing must cover financial correctness, computational reproducibility, and system reliability.

| Testing layer          | Required coverage                                           |
| ---------------------- | ----------------------------------------------------------- |
| Unit testing           | Individual formulas, metrics, transformations               |
| Differential testing   | Python vs C++ engine outputs                                |
| Property-based testing | Order-book invariants, numerical constraints                |
| Integration testing    | Cross-laboratory workflows                                  |
| Financial validation   | Reference calculations and known benchmark cases            |
| Temporal validation    | Look-ahead and leakage prevention                           |
| Reproducibility        | Identical configuration and seed produce consistent results |
| Performance            | Large datasets and concurrent jobs                          |
| Security               | Worker isolation, permissions, and resource limits          |
| UI testing             | Core research and simulation workflows                      |

### **Critical financial invariants**

**Market simulator**

- An execution cannot exceed available order quantity.
- A fully filled order cannot execute again.
- Matching must follow the configured allocation rules.
- Cash and inventory updates must reconcile with executions.

**Research workbench**

- Outer test data must not influence inner hyperparameter selection.
- Experiment metadata must remain immutable after completion, except for audited annotations.
- Model artifacts must reference their exact training experiment and data version.

**Risk management**

- Portfolio weights and exposures must reconcile.
- VaR and Expected Shortfall calculations must follow documented sign conventions.
- Monte Carlo simulation must be reproducible for a fixed seed and configuration.

**Data engineering**

- Historical queries must respect availability timestamps.
- Raw source data must remain preserved.
- Dataset versions must be immutable.
- Corporate-action transformations must be traceable.

# **15. Key Performance Indicators**

These are proposed initial engineering targets. Benchmark them on the actual Quanta deployment environment before treating them as release guarantees.

| Area                       | Proposed target                                              |
| -------------------------- | ------------------------------------------------------------ |
| API responsiveness         | P95 below 300 ms for ordinary metadata requests              |
| Job submission             | P95 below 1 second                                           |
| Experiment reproducibility | 100% of completed experiments have complete required lineage |
| Dataset provenance         | 100% of registered datasets have source and version metadata |
| Validation integrity       | No known temporal leakage in approved validation workflows   |
| Simulator correctness      | All critical matching-engine invariants pass automated tests |
| Worker recovery            | Recoverable jobs resume or report explicit failure           |
| Risk calculations          | Benchmark agreement within defined numerical tolerances      |
| Desktop compatibility      | All core research objects accessible from the desktop client |

Performance targets for matching throughput, Monte Carlo simulations, and large-scale data ingestion should be established through workload-specific benchmarks.

# **16. Educational Integration**

The laboratories should also support Quanta's existing course curriculum.

Rather than creating four traditional courses, each laboratory should provide practical modules that can be attached to existing courses.

| Laboratory         | Related curriculum                                                     |
| ------------------ | ---------------------------------------------------------------------- |
| Market Simulator   | Algorithmic Trading, Market Microstructure, Quantitative Execution     |
| Research Workbench | Quantitative Investment Analysis, Financial ML, Econometrics           |
| Risk Management    | Portfolio Theory, Derivatives, Quantitative Risk Management            |
| Data Engineering   | Financial Data Analysis, Quantitative Research, Financial Econometrics |

Each laboratory should provide three operating modes:

1. **Guided Lab:** Step-by-step exercises with predefined datasets and instructions.
2. **Research Mode:** Free experimentation with configurable parameters and datasets.
3. **Challenge Mode:** Open-ended assignments evaluated against defined objectives and constraints.

Every exercise should include:

- Learning objectives.
- Prerequisite knowledge.
- Dataset requirements.
- Experiment instructions.
- Expected outputs.
- Evaluation criteria.
- Common failure modes.
- Further research references.

# **17. Definition of Done**

The initiative should be considered complete only when all of the following are satisfied:

- All four laboratories have functional interfaces.
- The existing Research Registry is reused and extended.
- Dataset and model versioning are operational.
- Financial data is point-in-time aware.
- The research workbench supports nested walk-forward validation.
- Hyperparameter optimization is integrated with experiment tracking.
- The simulator supports L2/L3 market mechanics according to the defined scope.
- Market impact and transaction costs are modeled.
- Risk analysis supports stress testing and Monte Carlo simulation.
- Cross-laboratory identifiers and contracts are implemented.
- Experiments can be reproduced from stored configurations.
- Desktop and web workflows are integrated.
- Security, reliability, and financial correctness tests pass.
- Practical exercises are available for each laboratory.
- Documentation explains assumptions, methodologies, and limitations.

# **18. Final Product Direction**

The most important design decision is to treat these laboratories as one integrated quantitative research system.

The Institutional Market Simulator should not merely simulate stock prices. It should simulate exchange mechanics.

The Quantitative Research Workbench should not merely execute notebooks. It should manage rigorous and reproducible research.

The Institutional Risk Management Lab should not merely display Sharpe ratios. It should quantify portfolio vulnerabilities under realistic scenarios.

The Financial Data Engineering Lab should not merely import CSV files. It should provide reliable, point-in-time financial data infrastructure.

**The intended outcome:** Quanta becomes an open-source computational finance research platform with an institutional trading simulator, reproducible quantitative experimentation, portfolio risk engineering, and financial data infrastructure.

The four laboratories should form a single research lifecycle rather than four isolated features.

## **Recommended implementation instruction for Codex / Claude Code**

Use this as the engineering handoff after placing the PRD in the repository:

# Engineering Execution Instructions — Advanced Practical Laboratories

Implement the Advanced Practical Laboratories initiative in the existing Quanta repository.

## Mandatory instructions

1. Read the existing `PRD.md`, `docs/ARCHITECTURE.md`, `docs/IMPLEMENTATION.md`, `docs/APPLIED_COURSES.md`, and relevant source code before modifying anything.
2. Audit the current implementation. Identify reusable services, schemas, APIs, frontend components, C++ engine capabilities, and research registry functionality.
3. Do not rebuild existing features that already satisfy the requirements.
4. Do not replace the existing technology stack without a documented technical justification.
5. Preserve backward compatibility with existing curriculum, trading simulator, research registry, and desktop client.
6. Implement shared infrastructure before building independent laboratory features.
7. Use test-first development for financial calculations, matching-engine behavior, temporal validation, and data transformations.
8. Validate financial formulas against independent reference calculations.
9. Ensure all computational jobs are isolated, cancellable, observable, and resource-limited.
10. Never use synthetic data as though it were historical market data.

## Execution workflow

### Step 1 — Repository audit

- Inspect the entire project structure.
- Map existing capabilities against this PRD.
- Identify missing features and implementation gaps.
- Identify architecture and schema conflicts.
- Produce a gap analysis before implementation.

### Step 2 — Architecture and design

- Define shared contracts and identifiers.
- Design database migrations.
- Define API contracts.
- Define background job workflows.
- Plan frontend and native desktop integration.
- Document security and computational isolation.

### Step 3 — Incremental implementation

Implement in the following order:

1. Shared research infrastructure.
2. Financial Data Engineering Lab.
3. Quantitative Research Workbench.
4. Institutional Market Simulator.
5. Institutional Risk Management Lab.
6. Unified UI/UX and desktop integration.

### Step 4 — Verification

- Run existing tests before and after modifications.
- Add unit, integration, property-based, and differential tests.
- Validate temporal leakage prevention.
- Benchmark computational workloads.
- Verify reproducibility.
- Test permissions and worker isolation.
- Update all technical documentation.

## Deliverables

- Architecture gap analysis.
- Implementation roadmap with tracked milestones.
- Database schema and migration files.
- Backend services and APIs.
- Frontend laboratory interfaces.
- C++ engine extensions where appropriate.
- Automated test suites.
- Benchmark reports.
- Technical documentation.
- Updated curriculum integration.
- Deployment and operational runbooks.

## Important execution constraint

Do not attempt to implement every laboratory in one large change. Deliver independently testable milestones. Keep the application operational after each milestone, and update the implementation documentation as functionality becomes available.

The objective is to extend Quanta into a coherent, reproducible, and technically rigorous quantitative finance research platform—not simply to add four dashboard pages.

**My strongest recommendation:** Start with Phase 1 and Phase 2. Point-in-time data, immutable dataset versions, experiment lineage, and reproducibility are foundational. Without them, even an advanced trading simulator or sophisticated ML optimizer can produce impressive but scientifically unreliable results.
