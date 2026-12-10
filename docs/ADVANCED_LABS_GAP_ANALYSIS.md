# Advanced Practical Laboratories: repository audit and gap analysis

Status: audit only (PRD Step 1). Date: 2026-12-09. Scope: `docs/ADVANCED_LABS_PRD.md` against the code at commit `741daa9` plus the uncommitted course-authoring work in the tree (which this audit did not touch).

Conventions. Paths are relative to the repository root. `file:N` or `file:N-M` cites code or tests. Verdicts: **exists** (the requirement is met as written), **partial** (a usable base exists but the requirement is not met), **missing** (nothing in code). For a missing item the cited line is the place where the feature would have to live, or the closest code. Documentation was read for orientation only and is never cited as evidence. Code comments that cite "PRD 8.4" or "PRD 8.5" (for example `backend/quanta/services/market_data.py:1`) refer to the earlier Research Platform PRD, not this one.

## 1. Summary

- **Base to build on.** The Research Registry is real and tested. It has experiments, frozen run specifications, content-addressed `StrategyVersion` and `DatasetVersion` rows, reruns with an input-by-input reproduction verdict, a rolling or anchored walk-forward, deflated Sharpe and PBO, and a provenance block on every run (`backend/quanta/services/experiments.py:733-860`, `backend/quanta/domain/research/provenance.py:99-163`).
- **More base.** There is a deterministic C++17 paper-trading engine with Python differential tests (`backend/tests/test_engine_parity.py:1-10`). DuckDB, Polars, Redis and Postgres are already dependencies. Web and Qt clients both call the registry.
- **Biggest gaps, data.** There is no point-in-time storage, corporate-action handling, security master or universe history. No real data ships. Dataset versions keep only metadata, so an earlier historical version cannot be restored (`experiments.py:629-683`; `backend/tests/test_research_registry.py:785-793`).
- **Biggest gaps, research and execution.** There is no order book or matching engine: fills are bar-based with a volume-participation cap (`backend/engine/src/engine.cpp:821-832`). There is no risk lab beyond single-curve VaR/CVaR (`backend/quanta/domain/analytics.py:158-186`). There is no HPO beyond a ≤60-point grid, no nested walk-forward, embargo or purging, and no model registry, artifact store, comparison API, cancellation or out-of-process job worker.
- **Biggest risk 1: schema evolution.** The schema is `SQLModel.metadata.create_all` only (`backend/quanta/db/session.py:23-24`). A new column on an existing table breaks every query against existing databases. The test suite cannot see this, because each session builds a fresh SQLite file (`backend/tests/conftest.py:9-10`).
- **Biggest risk 2: digest stability.** The permutation-test seed hashes the full pydantic dump of the specification (`backend/quanta/domain/research/pipeline.py:53`), and the configuration fingerprint hashes most of it (`experiments.py:763-771`). Adding even an optional field to `ExperimentSpec` turns reruns of existing runs "different", in the worst case with no changed input named (§7 risk 2).
- **Biggest risk 3: isolation in deployment.** Deployment runs only the guided subset interpreter (`compose.yaml:39`). Docker mode cannot run under Compose, so ML, HPO and any full-Python lab code lack an isolation boundary until the user chooses one.
- **First milestone.** It is additive and decision-free (section 8).

## 2. Schema evolution

**How it works today.** `initialize()` calls `SQLModel.metadata.create_all(engine)` (`backend/quanta/db/session.py:23-24`). It runs at app start-up (`backend/quanta/main.py:26-29`). There is no Alembic, no migration directory and no `ALTER TABLE` anywhere in `backend/` (searched for `alembic|ALTER TABLE|add_column`). The database is SQLite by default (`session.py:10`) and Postgres 17 under Compose (`compose.yaml:25`, `compose.yaml:62-63`). Existing databases are real: the local `backend/storage/quanta.db` already holds all 14 tables, including `researchrun` with the 20 columns of `backend/quanta/db/models.py:83-105`.

**Consequence, stated plainly.** `create_all` creates missing tables and never alters an existing one. A new column added to an existing model will not reach existing databases. It also breaks them: SQLModel selects every mapped column, so every query on that table fails with "no such column" on an existing SQLite or Postgres database. The suite will stay green, because `backend/tests/conftest.py:9-10` points each test session at a new temporary SQLite file.

**Escape hatch already in use.** Most variable data lives in JSON columns, for example:

- `ResearchRun.spec`, `ResearchRun.provenance`, `ResearchRun.results` (`models.py:95-99`);
- `DatasetVersion.meta`, `DatasetVersion.quality` (`models.py:133-134`);
- `TradingRun.state` (`models.py:59`).

New keys inside these columns need no migration. They cannot be indexed or queried cheaply and portably across SQLite and Postgres (the columns are SQLAlchemy `JSON`, not `JSONB`).

**Options (a user decision).**

| Option | What it allows | Cost / risk |
| --- | --- | --- |
| A. Adopt Alembic | Any change: columns, indexes, constraints, data migrations; repeatable upgrade/downgrade | New dependency and a baseline revision stamped onto existing databases; SQLite needs batch mode for most `ALTER`s; every future model change needs a revision. Optuna (if chosen, §7) already requires `alembic>=1.5.0` and `sqlalchemy>=1.4.2` (PyPI metadata for Optuna 5.1.0), so the two decisions are linked. |
| B. Additive new tables only | Works with `create_all` as is; zero migration code | Existing tables are frozen; lineage that belongs on `ResearchRun`/`ResearchExperiment`/`DatasetVersion` goes into JSON keys or side tables (for example a link table for parent experiments); no new indexes on old tables. |
| C. Hand-rolled idempotent `ALTER TABLE … ADD COLUMN` at start-up | Small nullable column additions without a new dependency | Must be written for both SQLite and Postgres dialects, nullable or defaulted only, no renames or drops; the project maintains its own migration ledger and ordering. |

Whatever is chosen, every schema milestone needs one upgrade test. The test builds a database from the pre-change table definitions, calls `initialize()`, then exercises `GET /api/v1/research/experiments` and a full run.

## 3. Existing Research Registry against PRD §6.2.D, §6.2.F and §9

Model: `ResearchExperiment` (`models.py:68-80`) owns runs. A `ResearchRun` (`models.py:83-105`) freezes the specification and the strategy version at enqueue time (`experiments.py:533-542`), then gets `provenance` when it finishes (`experiments.py:772-796`).

### 3.1 Per-experiment fields (PRD §6.2.D, §9.2 example)

| PRD field | Verdict | Evidence | Note |
| --- | --- | --- | --- |
| Unique experiment ID | exists | `models.py:71`; UUID at `experiments.py:379` | Also a per-owner `number` (`experiments.py:370-376`). |
| Parent experiment ID | missing | `models.py:68-80` has no parent; only runs have `rerun_of` (`models.py:91`) | `rerun_of` links a rerun to its run, not experiment to experiment. |
| Strategy version | exists | `StrategyVersion` `models.py:108-121`; registered `experiments.py:458-494`; frozen into the run `experiments.py:536-541` | Content-addressed by SHA-256 of the source, numbered per owner and name. No standalone `Strategy` entity: the name is a string. |
| Dataset version | partial | Resolved at execution, not declared: `experiments.py:753-758`; recorded in `provenance.dataset` `experiments.py:778-789`; `DatasetSpec` has no version field `backend/quanta/domain/research/spec.py:170-178` | The experiment cannot pin a version. The run records which version it happened to read. The `DatasetVersion.id` row id itself is not recorded, only key, version and SHA. |
| Code revision / Git commit | partial | `provenance.git_commit` `provenance.py:78-96` | Returns `None` in the shipped image: the Dockerfile copies only `backend/quanta` (no `.git`, `backend/Dockerfile:24`) and Compose passes an empty default (`compose.yaml:41`). |
| Model configuration | missing | No model concept; strategy parameters only (`spec.py:107-117`) | |
| Feature configuration | missing | Features are fixed: `strategy_data(bars, window)` (`analytics.py:118`) | Only the moving-average window is configurable (`analytics.py:32`). |
| Execution configuration | partial | `CostSpec` capital, commission, slippage (`spec.py:154-157`) | No execution model, latency or impact; not shared with the simulator's `RunCreate` costs (`backend/quanta/domain/simulator_models.py:25-31`). |
| Evaluation configuration | exists | `ValidationSpec` (`spec.py:160-167`), frozen in `run.spec` | Selection metric is fixed to Sharpe (`backend/quanta/domain/research/validation.py:30-36`). |
| Random seed | exists | `results.seeds` (`pipeline.py:191-195`); seed derived from the spec digest (`pipeline.py:53`) | Synthetic data seed in `DatasetParams.seed` (`analytics.py:26`). |
| Environment metadata | partial | `provenance.ENVIRONMENT` = Python, implementation, NumPy, platform (`provenance.py:63-70`) | No lockfile hash, container image, CPU or hardware data. |
| Start / completion timestamps | exists | `created_at`, `started_at`, `finished_at`, `duration_ms` (`models.py:101-105`; set `experiments.py:742`, `822-823`) | |
| Output artifact references | missing | Results are one inline JSON document (`models.py:97`); the research note is generated on request (`experiments.py:877-884`) | No artifact table, store or checksum per output beyond `result_sha256` (`experiments.py:796`). |

### 3.2 Reproducibility environment (PRD §6.2.F)

| Item | Verdict | Evidence | Note |
| --- | --- | --- | --- |
| Python version | exists | `provenance.py:65` | |
| Dependency lockfile | partial | `backend/requirements.lock` (59 pins) is installed by `backend/Dockerfile:19-20`, but its hash is not recorded in provenance (`provenance.py:63-70`) | Cheap to add in M1. |
| Container image / environment spec | missing | `provenance.py:63-70` | Only `runtime` (guided or docker) is recorded (`experiments.py:776`). |
| Native engine version | partial | `ENGINE` hashes the Python research sources listed in `provenance.py:27-40`; the C++ library ABI (`backend/engine/include/quanta_sim.h:20`) is not recorded | The research pipeline does not call the C++ engine today. The simulator does. |
| Hardware metadata | partial | `platform` = OS and machine (`provenance.py:68`) | |
| Random seeds | exists | `pipeline.py:191-195` | |
| Dataset checksums | exists | `provenance.dataset.sha256` and `version_sha256` (`experiments.py:784-785`) | |
| Configuration snapshot | exists | `run.spec` frozen (`experiments.py:533-542`); `config_sha256` (`experiments.py:763-771`, `791`) | |
| Git commit | partial | See §3.1 | |
| Recreate without latest dependencies | missing | Nothing captures or restores an environment | |

### 3.3 Reruns and reproducibility

| Capability | Verdict | Evidence |
| --- | --- | --- |
| Rerun a completed run from its frozen specification | exists | `POST /api/v1/research/runs/{id}/rerun` (`backend/quanta/api/routes/experiments.py:85-94`); `experiments.py:564-574`; test `test_research_registry.py:636` |
| Reproduction verdict (identical / equivalent / different) with the changed input named | exists | `provenance.compare` (`provenance.py:99-163`); tests `backend/tests/test_research_platform.py:1200`, `test_research_registry.py:740` |
| Multiple-testing context frozen for reruns | exists | `prior_trials` frozen (`experiments.py:511-516`); test `test_research_registry.py:699` |
| Rerun pinned to the original dataset version | missing | The rerun reads the current file. After a change it gets v2 and the verdict "different" (`test_research_registry.py:785-793`). The bytes of v1 are not kept (`experiments.py:631-635`, `666-683`). |
| Rerun pinned to the original engine or environment | missing | Differences are detected (`provenance.py:107-114`), not reproduced. |
| Recovery of an interrupted run | missing | A stale heartbeat marks the run `interrupted`, and the user must start again (`experiments.py:153-171`; test `test_research_registry.py:1018`). |
| Run immutability after completion | exists | `_finish` writes only while `running` (`experiments.py:724-725`). The experiment notebook stays editable without an audit trail (`experiments.py:420-421`). |

## 4. Requirement matrix

Sibling bullets with the same verdict and evidence are merged into one row.

### 4.1 Laboratory A: Institutional Market Simulator (§5.2)

Context. The simulator is a single-account bar-replay paper-trading engine. Its header says it is "a transcription of the Python engine it replaces" (`backend/engine/src/engine.hpp:1-7`). Fills are priced from the bar plus fixed slippage and half the spread (`engine.cpp:821-823`), capped by a share of bar volume (`engine.cpp:829-832`).

| Requirement | Verdict | Evidence | Note |
| --- | --- | --- | --- |
| A. Level 1: best bid/ask, spread, last | partial | `backend/quanta/services/simulator_tools.py:156-206` | Regenerated from an RNG each bar and labelled "Illustrative depth … not … a book any order queues in" (`simulator_tools.py:44-48`). |
| A. Level 2: aggregated depth; depth visualisation | partial | Same function, 8 levels; UI `frontend/src/features/simulator/components/MonitorPane.tsx:68-101` | Illustrative only; no resting orders. |
| A. Level 3: order-level visibility; queue position | missing | No book data structure in `backend/engine/src/` (searched `book|queue|priority`) | |
| A. Price-time priority, alternative priority | missing | Only ordering is "stops first" among the user's own orders (`engine.cpp:655-667`) | |
| A. Order lifecycle: submit, amend, cancel, partial and full fill | exists | Routes `backend/quanta/api/routes/simulator.py:125-165`; statuses `engine.cpp:23`, `901`; tests `backend/tests/test_simulator.py:101`, `233`, `1395` | Against bars, not counterparties. |
| A. Trade tape | partial | `simulator_tools.py:104` with "Illustrative prints" notice (`simulator_tools.py:39-43`) | The user's own fills are real engine output. |
| A. Market, limit, stop, stop-limit orders | exists | `simulator_models.py:51`; `engine.cpp:22` | Trailing stops and brackets also exist. |
| A. IOC, FOK, post-only, hidden, iceberg, pegged | missing | Order kinds `engine.cpp:22`; time in force DAY/GTC only (`simulator_models.py:64`) | |
| B. Price-time, pro-rata, auction, exchange-specific matching | missing | No matching engine; bar-fill model at `engine.cpp:821-832` | Needs a new component, not an extension. |
| B. Deterministic processing | exists | No global mutable state (`quanta_sim.h:6-8`); parity and worker-count tests (`test_engine_parity.py:1-10`) | |
| B. Partial execution | exists | Participation cap `engine.cpp:829-833`; `test_simulator.py:101` | |
| B. Multiple simultaneous participants | missing | One account per `TradingRun` (`models.py:55-60`); desks are "derived from the market, never causes of it" (`backend/quanta/services/simulator_crowd.py:10-13`) | |
| B. Order validation; rejection reasons | exists | `backend/quanta/domain/simulator.py:188-222`; reasons `engine.cpp:844-857` | |
| B. Tick-size and lot-size constraints | partial | Cent rounding (`engine.cpp:828`); 2 decimal places (`simulator_models.py:53`); whole shares (`simulator_models.py:52`) | Fixed, not configurable per instrument. |
| B. Trading-session rules | partial | DAY expiry at the session boundary (`engine.cpp:811-815`); NY calendar (`backend/engine/src/calendar.cpp`) | No sessions, phases or halts. |
| B. Execution reports | partial | Fills carry price, quantity, fee and reason (`backend/quanta/domain/simulator.py:142-175`) | No slippage or impact attribution per fill. |
| B. Event replay | partial | Engine request replay under sanitizers (`backend/engine/Makefile:41-51`, `backend/engine/tests/replay.cpp`); deterministic bar replay (`test_simulator.py:508`, `1909`) | No order-event log to replay. |
| C. Market makers; TWAP, VWAP, POV and IS agents; quant agents; retail flow | missing as agents | Seven fixed, non-causal "desks" (`simulator_crowd.py:44-58`) | Their prints never affect price or fills (`simulator_crowd.py:10-13`). |
| C. Configurable capital, inventory limits, frequency, risk, policies, parameters, information, delays | missing | `Desk` has only id, name, style (`simulator_crowd.py:44-47`) | |
| C. Randomness seeds; reproducible agent behaviour | partial | Run seed (`backend/quanta/services/simulator.py:155-159`) drives the derived desks | |
| D. Bid-ask spread cost; slippage | exists | `spread_bps/2 + slippage_bps` (`engine.cpp:821-823`; `simulator_models.py:29-30`) | Fixed bps. The research registry uses its own separate bps costs (`spec.py:154-157`). |
| D. Participation-rate constraint | exists | `engine.cpp:829-832`; `simulator_models.py:31` | |
| D. Execution delay / latency | partial | Orders fill "on the next eligible bar" (`engine.cpp:905`) | No configurable latency. |
| D. Temporary and permanent impact; depth consumption; adverse selection | missing | `engine.cpp:821-832` | |
| D. Almgren–Chriss, square-root impact, order-flow imbalance, volume-sensitive and liquidity-dependent cost | missing | Only an illustrative book imbalance number (`simulator_tools.py:204`) | |
| E. Opening, closing and call auctions; volatility interruptions; halts; price limits; circuit breakers | missing | Searched `auction|halt|circuit` | `backend/quanta/domain/broker.py:32-36` is an account drawdown kill switch, not an exchange rule. |
| E. Trading-session transitions | partial | Session boundary detection (`engine.cpp:669-673`) | |
| F. Inventory exposure, reservation price, skew, penalties, spread optimisation, inventory limits; Avellaneda–Stoikov | missing | No market-making agent | |
| F. Mark-to-market P&L | partial | For the user's account: `qs_mark_to_market` (`quanta_sim.h:91-96`) | |
| Matching in C++, Python orchestration (technical requirement) | partial | Pattern exists: ctypes binding with ABI check (`backend/quanta/engine/__init__.py:110-128`) | The equality check means the library and Python must ship together. |

### 4.2 Laboratory B: Quantitative Research Workbench (§6.2)

| Requirement | Verdict | Evidence | Note |
| --- | --- | --- | --- |
| A. Grid search | exists | `expand_grid` (`spec.py:195-200`); ≤3 parameters, ≤12 values, ≤60 configurations (`spec.py:14-16`) | |
| A. Random search, Bayesian optimisation, TPE, successive halving, Hyperband | missing | `spec.py:93-151` defines only an explicit grid | |
| A. Continuous ranges; integer ranges | partial | Values are explicit lists of int or float (`spec.py:95`) | No bounded ranges. |
| A. Categorical, conditional, log-scale parameters; custom constraints | missing | `spec.py:93-104` | |
| A. Record: parameter space; trial configurations; dataset version | exists | `run.spec` (`experiments.py:533-542`); `results.configurations` (`pipeline.py:202`); `provenance.dataset` (`experiments.py:778-789`) | |
| A. Record: search algorithm; evaluation metric | partial | Implicitly grid and Sharpe (`validation.py:30-36`) | Not stored as fields. |
| A. Record: objective values | exists | Per-configuration metrics in the surface (`pipeline.py:127-132`) | |
| A. Record: execution duration | partial | Run level only (`experiments.py:808`, `823`) | Not per trial. |
| A. Record: failed trials | missing | One failing configuration aborts the run (`pipeline.py:100-102`) | |
| A. Record: random seed | exists | `pipeline.py:191-195` | |
| A. Record: resource consumption | missing | `experiments.py:733-860` | |
| B. Expanding window; rolling window | exists | `anchored` flag (`spec.py:165`); `validation.folds` (`validation.py:96-104`); tests `test_research_platform.py:602-706` | |
| B. Nested walk-forward optimisation | partial | Single level: each fold picks the best in-sample Sharpe on its training window, then tests the next window (`validation.py:107-175`) | No inner validation windows. |
| B. Training, validation and test separation | partial | Train and test only (`validation.py:57-93`) | |
| B. Embargo periods; purging overlapping labels | missing | `validation.py:96-104` | Folds are contiguous. There are no labels yet, but ML needs both. |
| B. Time-aware cross-validation | partial | CSCV blocks inside PBO (`backend/quanta/domain/research/diagnostics.py:99-110`) | |
| B. Multiple-testing diagnostics | exists | Deflated Sharpe (`diagnostics.py:55`), PBO (`diagnostics.py:99`), cumulative trial count (`experiments.py:700-717`); tests `test_research_platform.py:452`, `538` | |
| B. No leakage from future observations | partial | Look-ahead truncation test (`diagnostics.py:221`; `pipeline.py:110`); negative `shift` refused (`backend/quanta/execution/native_worker.py:52-56`); tests `test_research_platform.py:887`, `902` | Valid only for causal signal functions computed once on the full history (`validation.py:3-7`), not for models fitted per fold. |
| C. Gaussian process, TPE, acquisition functions (EI, UCB, PI), multi-objective, early stopping | missing | No optimiser module | |
| C. Parallel trial execution | exists | Grid jobs run on a thread pool of sandbox processes (`experiments.py:58-60`, `613-626`) | |
| C. Search-space visualisation | partial | Parameter surface and stability (`backend/quanta/domain/research/robustness.py:66`); `frontend/src/features/research/components/experiment/ParameterSurface.tsx` | Grid heat map only. |
| C. Objectives: Sharpe | partial | Selection is fixed to Sharpe (`validation.py:30-36`) | |
| C. Objectives: Sortino, drawdown, error, turnover; operational constraints | missing | `validation.py:30-36` | The metrics exist (`backend/quanta/domain/research/metrics.py:23-36`) but cannot be chosen. |
| D. Lineage fields | see §3.1 | | |
| D. Comparison metrics: return, risk, drawdown, trading | partial | `metrics.HEADLINE` (`metrics.py:23-36`) | No drawdown duration or recovery. |
| D. Comparison metrics: execution | partial | Cost stress (`robustness.py:127`) | No fill ratio. |
| D. Comparison metrics: robustness | exists | Fold consistency (`validation.py:172-173`); stability (`robustness.py:34`); sensitivity (`robustness.py:127`) | |
| D. Comparison metrics: ML (accuracy, F1, AUC, calibration) | missing | | |
| D. Compare two or more experiments; strategy, model, dataset versions; execution assumptions | missing | No compare route (`backend/quanta/api/routes/experiments.py:23-112`); no compare UI in `frontend/src/features/research/pages/ResearchHome.tsx` | Strategy versions are listed only (`experiments.py:292-317`). The rerun comparison covers 2 runs of 1 experiment. |
| D. In-sample against out-of-sample | exists | `validation.train_test` and `walk_forward` (`validation.py:57-175`) | |
| E. Model registry: lifecycle stages, artifacts, signatures, version history, rollback, side-by-side | missing | No model table in `models.py` | |
| F. Reproducible environments | see §3.2 | | |
| §6.5 Failed or interrupted trials recoverable | missing | `pipeline.py:100-102`; `experiments.py:160-171` | |
| §6.5 Resource limits and cancellation for optimisation | partial | Limits exist (`spec.py:14-16`; `experiments.py:61`, `445-455`) | No cancellation. |

### 4.3 Laboratory C: Institutional Risk Management (§7.2)

| Requirement | Verdict | Evidence | Note |
| --- | --- | --- | --- |
| A. Return, CAGR, total return; volatility; Sharpe, Sortino, Calmar; max drawdown | partial | `analytics.summarize` (`analytics.py:141-190`); `metrics.evaluate` (`metrics.py:47-77`) | One strategy curve on one asset, not a portfolio. |
| A. Expected return (portfolio) | partial | Long-only minimum-variance optimiser (`backend/quanta/domain/econometrics.py:113-143`) | In-sample, ad hoc input. |
| A. Downside deviation; recovery time | missing | Downside is computed but not reported (`analytics.py:153`) | |
| A. VaR, Expected Shortfall | partial | Historical 95% on one curve (`analytics.py:157-159`, `185-186`) | Single confidence level; not in `HEADLINE`; sign convention not documented in code. |
| A. Gross, net exposure; leverage | partial | Simulator account only: gross via `qs_mark_to_market` (`quanta_sim.h:91-96`); margin rules (`backend/quanta/domain/simulator_margin.py:23-27`) | |
| A. Asset, sector, industry, factor concentration | missing | `diagnostics.concentration` measures profit by year (`diagnostics.py:200`) | Fictional sectors exist only in the simulator universe. |
| A. Days to liquidate; liquidity-adjusted loss | missing | | |
| A. Portfolio-level and asset-level analysis | missing | One dataset per experiment (`spec.py:170-185`) | |
| B. Historical scenarios: GFC, euro debt, COVID, 2022 | missing | Synthetic generator presets named "1929-inspired" and "2008-inspired" (`analytics.py:53-60`; labels `backend/quanta/services/market_data.py:26-33`) | Not historical data; must not be reused as historical stress. |
| B. Hypothetical shocks; custom and multi-shock scenarios; scenario records | missing | | Only cost stress exists (`robustness.py:127`). |
| C. Multivariate normal, historical bootstrap, block bootstrap, Student t | missing | `analytics.generate` is univariate (`analytics.py:48-117`) | `random_timing` permutes signal timing (`diagnostics.py:166`); it is not portfolio Monte Carlo. |
| C. Regime-switching; jump-diffusion | partial | Univariate price generators `regime` and `merton` (`analytics.py:14`, `56`, `65-66`) | |
| C. GARCH, stochastic correlation, copulas | missing | Heston is stochastic volatility, not correlation (`analytics.py:59-60`) | |
| C. Return and loss distributions, breach probability, intervals; controls (n, horizon, method, seed, confidence) | partial | Up to 10 alternative seeded paths (`spec.py:167`; `pipeline.py:56-61`; `robustness.py:176`) | |
| D. Market, size, value, momentum, profitability, investment exposures | partial | CAPM, FF3, Carhart, FF5 OLS with Newey–West errors (`econometrics.py:22-64`) | Uses uploaded rows or synthetic data with planted betas (`econometrics.py:43-46`, `102-104`). |
| D. Quality, low volatility; custom factors | missing | Fixed factor sets (`econometrics.py:23-28`) | |
| D. Risk contribution, return attribution, factor covariance, rolling exposure, factor concentration | missing | | Residuals and R² only (`econometrics.py:52`, `65-66`). |
| E. Liquidity-adjusted VaR and its inputs | missing | The only building block is the engine participation cap (`engine.cpp:829-832`) | |
| F. Counterparty exposure, PFE, netting, collateral, wrong-way risk, CVA, FVA, EE, EPE | missing | | |
| G. Unified scenario engine | missing | | |

### 4.4 Laboratory D: Financial Data Engineering (§8.2)

| Requirement | Verdict | Evidence | Note |
| --- | --- | --- | --- |
| A. Event, publication, ingestion and effective times | missing | Imported rows carry one `time` column (`backend/scripts/import_data.py:25-29`; `backend/quanta/services/data_store.py:25-29`) | Prototypes on fictional data: `available_filing` (`content/projects/strategy-lab/strategy_lab.py:118-129`); quarter gating by cursor (`backend/quanta/services/simulator.py:726`). |
| A. PIT statements, earnings, corporate events, revised data | missing | Fundamentals are invented (`backend/quanta/services/simulator_fundamentals.py:1-4`) | |
| A. Historical market data | partial | One-symbol daily OHLCV Parquet read through DuckDB (`data_store.py:19-35`) | |
| A. Historical index constituents and sector classifications | missing | | |
| B. Splits, dividends, rights, mergers, spin-offs, delistings, symbol changes; adjustment policies; raw and adjusted kept separate | missing | The import expects pre-adjusted data (`import_data.py:3`); a ±25% move is only flagged (`diagnostics.py:267-271`, `326`) | |
| B. Do not silently overwrite raw data | partial | The import refuses to replace an existing symbol (`import_data.py:48-49`) | Nothing stops a file being replaced on disk; the registry then sees a new version (`test_research_registry.py:785-793`). |
| C. Delisted securities, index membership, ticker history, bankruptcies, security id independent of ticker | missing | Identity is the file name: `historical:{symbol}` (`market_data.py:89`; `data_store.py:15`, `24`) | |
| D. OHLCV ingestion | partial | Command-line CSV to Parquet (`import_data.py:1-53`) | No API, retries or recovery. |
| D. Tick, trades, quotes, book snapshots, CA, statements, macro, rates, FX, commodities | missing | | |
| D. Local CSV and Parquet adapters | partial | `ParquetProvider` (`market_data.py:73-101`); CSV only via the import script | |
| D. REST, database, streaming, user-defined adapters | partial | Extension point exists: `MarketDataProvider` protocol (`market_data.py:36-43`) | No REST, database or streaming adapter. |
| D. No hard-coded provider | exists | No vendor fetcher anywhere (searched yfinance, stooq, alpha vantage, polygon, tiingo, quandl, WRDS, CRSP, Compustat) | |
| E. Streaming ingestion, normalisation, validation, dedupe, ordering, retry, backpressure, dead letters, monitoring | missing | | |
| F. Duplicate, timestamp, price, OHLC checks | exists | `diagnostics.data_quality` (`diagnostics.py:246-329`); import checks (`import_data.py:30-42`); test `test_research_platform.py:923` | |
| F. Missing values; volume validation | partial | Missing or zero volume only (`diagnostics.py:258`) | |
| F. Corporate-action checks | partial | Hint only (`diagnostics.py:267-271`) | |
| F. Schema validation | partial | At import only (`import_data.py:26-27`) | |
| F. Cross-source reconciliation; drift; cross-asset; session validation | missing | | |
| F. Outliers; market-calendar validation; revision detection | partial | Extreme moves (`diagnostics.py:267`); gaps over 5 days (`diagnostics.py:259-266`); a new version on changed bytes (`experiments.py:637-663`) | No diff. |
| F. Configurable checks; auditable result | partial | Results stored on `DatasetVersion.quality` (`models.py:134`) and in each run (`pipeline.py:200`) | Thresholds are fixed. |
| G. Dataset id; version; content checksum; validation results | exists | `models.py:124-135`; `experiments.py:666-683` | `DatasetVersion` has no owner, so it is global. |
| G. Source provider; ingestion timestamp | partial | `meta.source` is free text; `meta.retrieved` is the file mtime (`experiments.py:675`, `680`) | |
| G. Original source ids, transformation steps, schema version, adjustment method, code revision, parent datasets | missing | `experiments.py:666-683` | |
| G. Inspect transformation history | missing | Versions are only listed (`experiments.py:105-116`) | |
| H. Create a version | exists | Implicitly, on first use of changed content (`experiments.py:629-663`); test `test_research_registry.py:754` | |
| H. Compare versions; restore; inspect changed records | missing | Bytes are not retained (`experiments.py:631-635`) | |
| H. Identify modified source | partial | The rerun verdict names "Dataset" (`provenance.py:104`) | |
| H. Reproduce with the original dataset version | missing | `test_research_registry.py:785-793` | |
| H. Content-addressed storage and dedup | partial | The simulator keeps full bars keyed by SHA-256 in `TradingDataset` (`models.py:63-65`; `simulator.py:176-178`) | Simulator only: a second, separate dataset store (§7). |

### 4.5 Cross-laboratory contracts and integration (§9.2, §9.3)

| Requirement | Verdict | Evidence | Note |
| --- | --- | --- | --- |
| Experiment; ExperimentRun; StrategyVersion; DatasetVersion | exists | `models.py:68-135` | |
| Dataset; Strategy (parent entities) | missing | Keys and names are strings (`models.py:117`, `129`) | |
| Model; ModelVersion | missing | | |
| Simulation; Order; Execution; Portfolio | partial | `TradingRun.state` JSON (`models.py:55-60`); `OrderCreate` (`simulator_models.py:48-66`) | Not shared with research. |
| RiskReport; Scenario; Artifact | missing | | |
| Every experiment references its dataset version | partial | Run provenance only (`experiments.py:778-789`) | |
| Every simulation references its execution configuration | exists | The run config stores costs and participation (`simulator.py:132`; `simulator_models.py:25-31`) | |
| Every risk report references portfolio and scenario | missing | | |
| Every model references its training experiment | missing | | |
| Every artifact has provenance | missing | The report embeds a fingerprint table (`backend/quanta/domain/research/report.py:105-131`), but no artifact record exists | |
| Shared authorisation and project ownership | partial | Owner = user id or signed guest cookie (`backend/quanta/api/dependencies.py:18-53`); every query filtered by owner (`experiments.py:325-329`); test `test_research_registry.py:1084` | No roles, projects or sharing. |
| Extend the registry; do not duplicate | partial | Two dataset stores already (`TradingDataset` against `DatasetVersion`) | |

### 4.6 Computation isolation (§10.4)

Summary rows only; detail in section 6.

| Requirement | Verdict | Evidence |
| --- | --- | --- |
| CPU and memory limits | partial | See section 6. |
| Job timeouts | partial | Per job only. |
| Cancellation | missing | No route in `backend/quanta/api/routes/experiments.py:23-112`. |
| Dependency isolation | partial | The Docker worker reuses the API image (`backend/Dockerfile.sandbox:1-4`). |
| Filesystem control | partial | Guided interpreter is capability-free; Docker is read-only. |
| Network restriction | partial | Docker `--network none`; guided has no OS-level restriction. |
| Execution logs | partial | One JSON line per run (`experiments.py:860`); strategy stdout capped (`pipeline.py:211`). |
| Output artifact validation | partial | Signal shape and type checks (`backend/quanta/execution/runner.py:81-87`). |

### 4.7 §13.1 priority table

| Priority | Deliverable | Verdict | Basis |
| --- | --- | --- | --- |
| P0 | Shared experiment, dataset, artifact contracts | partial | Experiment, run and version tables exist; no artifact, dataset or strategy parents (§4.5). |
| P0 | Point-in-time data and dataset versioning | partial | Versioning metadata only; no PIT (§4.4 A, H). |
| P0 | Nested walk-forward validation | partial | Single-level walk-forward; no embargo or purging (§4.2 B). |
| P0 | Experiment lineage and reproducibility | partial | Strong fingerprints and reruns; no pinned data, parent, artifacts or environment capture (§3). |
| P1 | Hyperparameter optimisation | partial | Grid ≤60 only. |
| P1 | L2 order book and matching | missing | Illustrative L2 only. |
| P1 | Stress testing and Monte Carlo | missing | Cost stress and synthetic paths only. |
| P1 | Corporate actions and survivorship | missing | |
| P2 | L3 and multi-agent simulation | missing | |
| P2 | Liquidity-adjusted VaR; factor decomposition | missing; partial | Regression exposures only. |
| P2 | Model registry; advanced optimisation | missing | |
| P3 | Counterparty risk; advanced market making | missing | |
| P3 | Streaming; broader desktop workflows | missing; partial | The desktop client has registry and simulator pages (`desktop/src/api/ApiEndpoints.h:33-93`; `desktop/src/ui/ResearchPage.cpp:118`; `desktop/src/ui/SimulatorPage.cpp:253`), with no book or tape and no lab pages. |

UI coverage (PRD §5.3, §6.3, §7.3, §8.3). Web routes are `frontend/src/app/App.tsx:78-87`.

- **Existing pages.** Research overview and explorer (`ResearchHome.tsx:68`), configuration (`frontend/src/features/research/pages/NewExperiment.tsx`), walk-forward (`frontend/src/features/research/components/experiment/ValidationSection.tsx`), reproducibility (`frontend/src/features/research/components/experiment/ProvenanceSection.tsx:117`), and a factor regression page (`frontend/src/features/research/components/FactorLab.tsx`).
- **Simulator panels.** The simulator has price chart, order entry, portfolio and illustrative monitor panels (`frontend/src/features/simulator/components/`).
- **Missing.** HPO, comparison, model registry, artifact explorer, every data-lab page, every risk-lab page, a participant monitor with real agents, and execution analytics with impact.

## 5. Data sources

**Real historical data in the repository: none.**

- `DATA_DIR` defaults to `backend/data` (`backend/quanta/core/config.py:9`), which does not exist in the checkout.
- The catalogue is whatever `*.parquet` files a user imports (`data_store.py:8-16`). Compose mounts an empty `market_data` volume there (`compose.yaml:43`, `46`).
- The only ingestion path is `backend/scripts/import_data.py`. It reads a user-supplied CSV and asks for "properly adjusted, licensed data" (`import_data.py:3`).
- No code fetches from any vendor (searched as in §4.4 D).
- No licence is attached to any market dataset, because none ships.

**Bundled files that look like data but are not market data.**

| Path | Content | Status |
| --- | --- | --- |
| `content/projects/strategy-lab/prices.csv`, `fundamentals.csv` | Three fictional tickers; fundamentals carry `period_end` and `available` | Declared synthetic (`strategy_lab.py:1`). The project README (lines 114-115) says it is original Quanta material and that no third-party market dataset is bundled. |
| `content/projects/algorithm-evaluation/*.example.csv` | Example equity curve and timing rows | Teaching examples. |
| `content/templates/*.csv` | Small-business transaction templates | Unrelated to markets. |

**Synthetic generators (clearly labelled in code).**

- `analytics.generate`: GBM, Merton, Heston and regime models, plus named presets "inspired by" historical episodes (`analytics.py:48-117`; labels `market_data.py:20-33`).
- The simulator's fictional universe and minute bars from the C++ generator (`quanta_sim.h:44-57`), with invented fundamentals and news (`simulator_fundamentals.py:1-4`).
- Synthetic factor observations with planted betas (`econometrics.py:43-46`, `102-104`).
- The test fixture that writes seeded synthetic prices as "imported" Parquet (`test_research_registry.py:152-174`). It exercises the import path only.

**Point-in-time fundamentals, delisted securities, corporate actions, historical index constituents: none exist anywhere in code or data.** The nearest code is two availability-gating prototypes on fictional data (`strategy_lab.py:118-129`; `simulator.py:726`).

**Open question for the user (not decided here).** Data Lab exercises such as delisted universes, constituent reconstruction and total-return backtests (PRD §8.4) need data the repository does not have. Should Quanta:

- bundle a licensed dataset (which source, and does its licence allow redistribution in an open-source repository?);
- support only user-supplied data under the user's own licence; or
- ship clearly labelled synthetic fixtures for every exercise and support real data through adapters?

Until this is decided, milestones can be built and tested on synthetic fixtures labelled as synthetic, as PRD §12.3 requires.

## 6. Computation isolation (PRD §10.4, §12)

**What runs where.**

- **Orchestration runs inside the API process.** The pipeline, metrics, walk-forward, PBO and permutation tests run in an in-process thread pool (`JOBS`, 2 threads; `experiments.py:59`).
- **Strategy code runs in a subprocess.** Each strategy evaluation is a separate subprocess, fanned out on a second thread pool (`SANDBOX`, `QUANTA_RESEARCH_WORKERS`, 2 under Compose; `experiments.py:58-60`; `compose.yaml:40`).
- **Admission state lives in memory.** It is held in process memory: a queue cap of 8 (`experiments.py:61`, `505-508`) and one active run per owner under a lock (`experiments.py:70-71`, `445-455`).
- **Redis serves the rate limiter only.** The limit of 6 run starts a minute (`backend/quanta/api/routes/experiments.py:18-20`) is counted in Redis when `REDIS_URL` is set, as it is under Compose (`compose.yaml:26`), and in process memory otherwise (`backend/quanta/core/limits.py:13-38`). Redis is used for nothing else.

**Guided runtime (the deployed mode, `compose.yaml:39`).**

- **Interpreter.** A capability-free interpreter for a Python subset. It never calls `eval` or `exec` and has no imports, file or network built-ins (`backend/quanta/execution/sandbox_worker.py:1-5`, `84-100`).
- **Process.** It runs as `python -I` with a cleared environment (`runner.py:51-56`, `68-72`).
- **Limits.**
  - Subprocess wall clock: 2 s (`runner.py:67`).
  - `RLIMIT_CPU`: 2 s (`sandbox_worker.py:610`).
  - Interpreter deadline: 1.75 s, and an operation budget of 750,000 (`sandbox_worker.py:17-18`, `55`).
  - `RLIMIT_NOFILE`: 32 (`sandbox_worker.py:613`).
  - `RLIMIT_AS` 256 MB on Linux only (`sandbox_worker.py:611-612`), so macOS development has no memory cap.
- **What it does not restrict.** No OS-level filesystem or network restriction. The process inherits the API container's user and its networks (`compose.yaml:52-61`).

**Docker runtime (optional).**

- **Isolation flags.** `--network none`, 256 MB memory and swap, 1 CPU, 32 pids, read-only root, `noexec` tmpfs, all capabilities dropped, `no-new-privileges`, user 65534, 15 s outer timeout, forced `docker rm` (`runner.py:21-50`, `67`, `93-98`).
- **Inside the container.** The worker allows imports from a scientific allowlist only (`native_worker.py:17-23`), with AST checks (`native_worker.py:95-108`) and a 2 s `SIGALRM` (`native_worker.py:140-141`). Its docstring states that the container is the security boundary (`native_worker.py:1-4`).
- **Dependency isolation.** None in practice: the sandbox image is the API image (`backend/Dockerfile.sandbox:1-4`).
- **Not usable under Compose.** The API container is read-only, has no Docker socket, and Compose fixes `QUANTA_SANDBOX: guided` (`compose.yaml:39`, `52`). In the shipped deployment, full scientific Python, and therefore any ML, Optuna or user-written lab code, has no isolation boundary.

**Gap against §10.4 and §12.2.**

| Item | Current state |
| --- | --- |
| Cancellation | None for runs or jobs. |
| Run-level timeout | None. A run is declared `interrupted` after 90 s without a heartbeat (`experiments.py:63`, `153-157`), but its worker keeps computing and then discards its result (`experiments.py:719-725`). |
| Worker outside the API process | Strategy code: yes. Orchestration and heavy diagnostics: no. |
| Job recovery | None (§3.3). |
| Idempotent submission | Partial: the per-owner lock, plus the rollback of a refused create (`experiments.py:393-401`). There are no client-supplied idempotency keys. |
| Worker health and graceful shutdown | None beyond heartbeats. |
| Quotas | Per-owner experiment cap of 200 (`experiments.py:62`, `359-367`); rate limits. |
| Audit logs | None beyond the per-run log line. |
| Multi-process | Admission state is per process (`experiments.py:67-71`). |

The labs' Monte Carlo, HPO and data-ingestion jobs exceed the 2 s per-job budget by design. They need a worker tier with its own limits.

## 7. Conflicts and risks

1. **`create_all`-only schema** (section 2). Any milestone that adds a column to `ResearchRun`, `ResearchExperiment`, `DatasetVersion` or `TradingRun` breaks existing databases, unless the user first picks a migration option.
2. **Fingerprint and seed stability.** Two values hash pydantic dumps of the specification, and the dumps include defaulted and `None` fields (`ExperimentSpec().model_dump(mode="json")` contains `dataset.params.symbol: None`):
   - **`config_sha256`** covers `dataset`, `strategy.parameters`, `strategy.base`, `costs` and `validation` (`experiments.py:763-771`). A new field in any of those parts, even an optional one, makes every rerun of a stored run report "Configuration" changed and the verdict "different".
   - **`code_seed`**, the permutation-test seed, covers the whole `ExperimentSpec` dump (`pipeline.py:53`). A new field anywhere in the spec, including at the top level or elsewhere in `StrategySpec`, changes the random-timing output and so `result_sha256`. The headline metrics stay equal, so the verdict is "different" with no input named (`provenance.py:123-155`). That is the worst case, because nothing explains the difference.
   - **The trial keys** (`experiments.py:686-697`) are not affected. They re-validate every stored spec through `ExperimentSpec.model_validate` (`experiments.py:692`), so old and new specs gain the same defaults and hash consistently.

   Mitigation: keep new inputs outside `ExperimentSpec`, for example next to `prior_trials` and `strategy` in `run.spec` (`experiments.py:533-542`), or use a serializer that omits unset new fields. Add a golden test that a stored pre-change spec still yields the same `config_sha256` and `code_seed`.
3. **Engine fingerprint.** Every file in `ENGINE_SOURCES` (`provenance.py:27-40`) is hashed. Changing `validation.py` (for nested walk-forward, for example) makes every old run's rerun report "Research engine" changed. Old code cannot be re-executed, so "reproduce bit-for-bit" across releases is impossible without environment capture. New modules that affect results must be added to that list.
4. **`provenance.compare` uses hard key lookups** (`provenance.py:104-114`). A new required provenance key breaks comparison against runs stored before it existed. New keys must be read with defaults.
5. **Duplicate dataset stores.** The simulator stores content-addressed bars in `TradingDataset` (`models.py:63-65`; `simulator.py:176-178`). The registry stores metadata-only `DatasetVersion`. PRD §9.3 forbids a third store. Pick one, extend it, and keep the old one readable for stored runs.
6. **No dataset ownership.** `DatasetVersion` has no owner (`models.py:124-135`). User uploads and PRD §12.1 dataset access control need an owner. Adding one is a column change (risk 1) or a new table.
7. **Strategy contract.** A strategy returns one Boolean long/cash signal per bar for one asset (`runner.py:81-87`). It is computed once on the full history and relies on causality (`validation.py:3-7`). That contract cannot express:
   - models fitted per fold (needed for ML and purging);
   - multi-asset portfolios (needed for the risk lab);
   - order-based execution algorithms such as TWAP (needed for the simulator).

   A second, versioned contract is needed alongside the current one, which the curriculum and tests depend on.
8. **Order book is a new component.** The C++ engine reproduces the old Python engine rule for rule (`engine.hpp:4-7`). Stored simulator runs replay through it (`test_simulator.py:508`). A matching engine has to be a separate module and API, behind an ABI-version bump (`backend/quanta/engine/__init__.py:122`). Making the existing crowd causal would change replays of stored runs. Any new market model must therefore be versioned per run.
9. **Budgets.** The configuration cap of 60 (`spec.py:16`), the 2 s job limit (`runner.py:67`), one active run per owner, and a queue of 8 are incompatible with HPO and Monte Carlo. Raising them in place affects the existing registry's load guarantees.
10. **Missing dependencies.**
    - Not in `backend/requirements.txt`:
      - Optuna (and with it Alembic);
      - scikit-learn and any boosting or PyTorch library;
      - `hypothesis`, for the property-based tests PRD §14 asks for;
      - any job-queue library.
    - Present but unused by backend code: Polars (in `requirements.txt:10`, used only in the sandbox allowlist, `native_worker.py:17`).
    - Present and used: DuckDB, for Parquet reads (`data_store.py:3`, `25`).
    - The API image is Python 3.14 (`backend/Dockerfile:4`, `12`). Check wheel availability for any ML library before choosing one.
11. **Authorisation model.** Owners are user ids or 30-day guest cookies (`dependencies.py:18-53`), with no roles or projects. The PRD's RBAC, project ownership, sharing and dataset ACLs are new. Guests owning datasets or models is a product decision.
12. **Research-integrity labels.** The "1929-inspired" and "2008-inspired" synthetic presets (`market_data.py:26-33`) sit close to the PRD's historical stress scenarios. Keep them labelled synthetic, and never list them as historical scenarios (PRD §12.3).
13. **Rerun semantics.** The current test asserts that a rerun reads current data and reports the change (`test_research_registry.py:785-793`). Pinning reruns to the original version changes that behaviour. Pinning should be an additional action, unless the user decides otherwise.
14. **Concurrent work in the tree.** Uncommitted course-authoring changes (`content/authoring/*`, including new `advanced_quant_*.py` files) belong to another session. The PRD §16 curriculum hooks touch the same area and need coordination.

## 8. Proposed milestones

All milestones follow PRD §13 phase order. Each must keep `backend/tests` and the engine's C++ tests passing. Each must leave the registry's existing behaviour and stored runs intact; the digest golden test (risk 2) guards that. Each must add the upgrade test from section 2 when it adds a table.

### Phase 1: shared infrastructure

**M1: Lineage and artifact foundations (P0; no user decision needed).** Additive only: no new column on any existing table, no change to `ExperimentSpec`, no new dependency. Test-first.

- **Scope.**
  1. *Content retention for dataset versions.* When a historical `DatasetVersion` is registered, copy the source bytes into a content-addressed store `STORAGE/datasets/<sha256[:2]>/<sha256>`. The path derives from the existing `sha256`, so there is no schema change.
     - Hash the copied bytes and compare them with the version SHA before keeping them. The file is read twice (`describe`, then `full`; `experiments.py:754`, `647`), so it can change between reads.
     - Backfill: when an existing pre-M1 version is found (`experiments.py:644-645`) and the file on disk still hashes to its `sha256`, store the bytes then.
     - Add `load_version(version)`, which verifies the checksum on read. Versions whose bytes were never retained report "content not retained".
     - Synthetic versions need no bytes: they regenerate from `meta.settings`.
  2. *A new `Artifact` table* (create-all-safe): `id, owner, kind, sha256, size, media_type, storage_ref, producer_kind, producer_id, provenance JSON, created_at`. Register one artifact per completed run, for its results document (reusing `result_sha256`), and one per exported research note. Experiment deletion (`experiments.py:429-439`) must remove its artifacts too.
  3. *Lineage keys inside the existing `ResearchRun.provenance` JSON* (`experiments.py:772-796`):
     - `dataset.version_id` (the `DatasetVersion.id`);
     - `environment.lockfile_sha256` (`backend/requirements.lock`);
     - `environment.engine_abi` and `environment.engine_lib_sha256` (the C++ library);
     - `environment.image` (from an env var, if set);
     - `environment.cpu_count`;
     - `code_revision_source` (`env`, `git` or `unknown`).

     These keys are not added to `ENVIRONMENT["sha256"]` or to the `compare` inputs, so old reruns keep their verdicts. The UI and desktop show them as "not recorded" on old runs.

     For the code revision to be recorded in deployments, `compose.yaml:41` must stop passing an empty `QUANTA_GIT_COMMIT` that overrides the image. The image build also needs an `ARG` that sets it. This is a small change with no decision needed.
  4. *One point-in-time primitive.* `backend/quanta/domain/data/pit.py`, a pure function. It takes records carrying `event_time`, `published_at`, `ingested_at` and `effective_at` (the last two optional), and returns, for a key and an instant, the latest revision with `published_at <= at` (and `effective_at <= at` when present). Ties are broken by `ingested_at`. No storage and no API yet.
- **Files.**
  - Change: `backend/quanta/services/experiments.py` (`_dataset_version`, `_execute`), `backend/quanta/domain/research/provenance.py`, `backend/quanta/db/models.py` (new table only).
  - Add: `backend/quanta/services/artifacts.py`, `backend/quanta/domain/data/__init__.py`, `backend/quanta/domain/data/pit.py`.
  - Display only, optional: `frontend/src/features/research/model/registry.ts` and `ProvenanceSection.tsx`.
- **Tests.**
  - Add `backend/tests/test_lineage.py` with seven tests:
    1. A retained version round-trips byte for byte.
    2. A tampered blob is refused.
    3. A completed run has an artifact whose `sha256` equals `result_sha256`.
    4. The new provenance keys are present.
    5. A rerun of a run stored without them still gives `identical`.
    6. A pre-M1 version whose file is unchanged is backfilled on next use.
    7. Deleting an experiment removes its artifacts, extending `test_research_registry.py:1188`.
  - Add `backend/tests/test_pit.py`:
    - publication after `at` is never returned;
    - a revision replaces the original only after its own publication;
    - effective time is respected;
    - ordering is deterministic;
    - a property-style loop over seeded random record sets checks that no returned record has `published_at > at`.
  - Add the section 2 upgrade test: build a database from the current tables, add M1, call `initialize()`, list experiments, complete a run.
  - Add the digest golden test: the default spec's `config_sha256` and `code_seed` equal values captured before M1.
- **Exit check.**
  - Existing `test_research_registry.py` and `test_research_platform.py` pass unchanged, including the "changed file breaks reproduction" test at line 754.
  - The new tests pass.
  - `make -C backend/engine test` passes.
  - A database created before M1 starts and serves the registry.

**M2: Pinned reproduction and experiment lineage (P0).**

- **Scope.**
  - Add a "reproduce with original dataset" action, `POST /api/v1/research/runs/{id}/reproduce`. It reads the retained bytes from M1 and refuses runs registered before M1. The existing rerun stays as is.
  - Add an `ExperimentLink(child_id, parent_id, relation)` table and a "fork experiment" action.
  - Add `parent` to the experiment detail.
  - Add a dataset version pin kept outside `ExperimentSpec` (risk 2).
- **Files.** `backend/quanta/services/experiments.py`, `backend/quanta/api/routes/experiments.py`, `backend/quanta/db/models.py` (new table), `frontend/src/features/research/`, optionally `desktop/src/api/ApiEndpoints.h`.
- **Tests.**
  - Change the file, then reproduce: the verdict is `identical` and the dataset version equals 1.
  - Forking keeps the parent.
  - Another owner's parent returns 404.
- **Exit check.** PRD §6.4 "reproduce an experiment from its stored metadata" passes on historical data that has since changed.
- **Decision first.** Rerun semantics (open question 5).

**M3: Job lifecycle and isolation (P0, PRD Phase 1).**

- **Scope.**
  - Add a job record table (`queued`, `running`, `cancelling`, `cancelled`, `failed`, `completed`; deadline; attempts; idempotency key; resource usage).
  - Add `POST /runs/{id}/cancel`, which stops further sandbox jobs and kills running subprocesses.
  - Add a run-level deadline.
  - Run the orchestration in a separate worker process, outside the API process.
  - Tolerate failed configurations: record each as a failed trial instead of aborting.
- **Files.** `backend/quanta/services/experiments.py`, `backend/quanta/execution/runner.py`, a new `backend/quanta/execution/worker.py`, `compose.yaml`, `backend/quanta/db/models.py` (new table).
- **Tests.**
  - Cancel mid-run.
  - Hit the deadline.
  - A duplicate submission with the same idempotency key returns the same job.
  - A failed configuration is recorded while the run completes.
  - The existing interrupted-run test (`test_research_registry.py:1018`) still holds.
- **Exit check.** No research computation runs in the API process. Cancellation and timeouts are visible through the API.
- **Decisions first.**
  - Queue technology: Redis is already deployed (`compose.yaml:78-79`). The options are a new library such as RQ, arq or Celery, or a database-polled worker with no new dependency.
  - Whether deployments get a container runtime for full-Python jobs (open question 4).

### Phase 2: Financial Data Engineering

**M4: Point-in-time store, security master, corporate actions and universes on labelled synthetic fixtures (P0/P1).**

- **Scope.** All new tables or DuckDB/Parquet files:
  - `Security` (stable id) and `SymbolHistory`;
  - PIT observation storage with the four timestamps, using the M1 primitive;
  - raw `CorporateAction` records;
  - adjustment views (raw, split-adjusted, dividend-adjusted, total return) computed on read, never written over raw data;
  - `UniverseMembership` with as-of queries;
  - configurable quality rules with stored, auditable results;
  - `Dataset` parent entity, owner and lineage (source, transformation steps, schema version, parents).
- **Files.**
  - Add: `backend/quanta/domain/data/` (`corporate_actions.py`, `universe.py`, `quality.py`), `backend/quanta/services/datasets.py`, `backend/quanta/api/routes/datasets.py`.
  - Change: `backend/quanta/services/market_data.py`.
- **Tests.**
  - A synthetic fixture with a split, a dividend, a delisting and a ticker change shows:
    - raw bytes unchanged after adjustment;
    - the total-return series against a hand-computed reference;
    - a delisted security in the as-of universe before its delisting date, and absent after it;
    - no record visible before publication.
  - Plus the upgrade and digest tests.
- **Exit check.** A research run can consume an as-of universe dataset version from the store, and its provenance names it.
- **Decisions first.**
  - Data source and licence (open question 1). M4 can be built on synthetic fixtures without it, but not shipped with real data.
  - The migration option, if any existing table must change. The design above avoids that.

**M5: Ingestion adapters, catalogue, version diff and lineage viewer (P1).**

- **Scope.**
  - Adapter interface extending `MarketDataProvider` (`market_data.py:36-43`) for CSV, Parquet and REST, with retry and resumable ingestion.
  - Dataset version compare and changed-record diff.
  - Web pages: Data Catalog, Dataset Explorer, Version Manager, Lineage Viewer, Quality Dashboard.
  - Unify `TradingDataset` reads behind the dataset store (risk 5).
- **Tests.**
  - Retry after an injected failure.
  - Diff of two versions.
  - The simulator still opens runs stored with `TradingDataset`.
- **Exit check.** The PRD §8.5 acceptance items, except streaming.
- **Decision first.** Desktop scope (open question 6).

### Phase 3: Quantitative Research Workbench

**M6: Nested walk-forward with embargo and purging (P0).**

- **Scope.**
  - A new opt-in validation mode: an outer loop over walk-forward folds, an inner loop selecting on inner validation windows inside the outer training window, an embargo of k bars, and label-horizon purging (ready for the per-fold contract in M7).
  - The setting is stored outside the digest-relevant spec, or with an omit-when-unset serializer (risk 2).
  - The new module is added to `ENGINE_SOURCES`.
- **Files.** `backend/quanta/domain/research/validation.py` (or a new `nested.py`), `pipeline.py`, `spec.py`, `ValidationSection.tsx`.
- **Tests.**
  - Leakage property: perturbing outer-test bars never changes the inner selection.
  - Embargo gaps are present.
  - With one configuration the result reduces to the single-level walk-forward.
  - Default runs are byte-identical to before.
- **Exit check.** PRD §6.5 "nested walk-forward without temporal leakage".

**M7: Experiment comparison, HPO framework and a second strategy contract (P1/P2).**

- **Scope.**
  - Comparison API and UI across experiments, versions and in-sample against out-of-sample.
  - Search-space schema: integer, float, log, categorical, conditional, constraints.
  - Random search and successive halving in-house first.
  - An optimiser adapter interface, with an Optuna adapter only if approved.
  - A trial table recording failures, duration and resources.
  - A per-fold `fit/predict` strategy contract, run only in the M3 worker tier.
- **Tests.**
  - The same seed gives the same trial sequence.
  - Grid search reproduces the current grid results.
  - A failed trial is recorded.
  - Cancellation mid-search works.
- **Exit check.** A user can optimise and reproduce a strategy (PRD Phase 3 exit).
- **Decisions first.** New dependencies (open question 3); container runtime (open question 4) for user ML code.

**M8: Model registry (P2).**

- **Scope.** `Model` and `ModelVersion` tables with lifecycle stages, links to the training experiment run, dataset version and artifacts, signature, and rollback.
- **Tests.**
  - A model cannot be registered without a training run.
  - Stage transitions are audited.
  - Rollback works.
- **Depends on.** M1, M3, M7.

### Phase 4: Institutional Market Simulator

**M9: C++ limit order book and matching (P1/P2).**

- **Scope.**
  - A new engine module with its own C ABI functions (new `QS_ABI_VERSION`).
  - Order book with L1, L2 and L3 views and queue position.
  - Price-time priority, then pro-rata.
  - Order types: market, limit, IOC, FOK and post-only, then iceberg, hidden and pegged.
  - Configurable tick and lot sizes.
  - A deterministic event log with replay.
  - A Python reference implementation for differential tests, following the `backend/tests/reference/` pattern.
  - The existing paper-trading engine and stored runs are unchanged.
- **Tests.**
  - C++ unit tests.
  - Python and C++ differential tests.
  - Property tests for the §14 invariants: no execution beyond available quantity; no refill of a filled order; cash and inventory reconcile.
- **Exit check.** PRD §5.5 items 1-3, 7 and 8.

**M10: Agents, impact, auctions and market making (P2/P3).**

- **Scope.**
  - Causal, configurable participants (market makers, TWAP/VWAP/POV/IS agents, retail flow), all seeded.
  - Temporary and permanent impact models, square-root and Almgren–Chriss.
  - Call auctions, halts and price limits.
  - Avellaneda–Stoikov market making.
  - A new market-model version per simulation (risk 8).
- **Tests.**
  - Reproducibility per seed.
  - Auction clearing price against hand-computed books.
  - Inventory P&L reconciles.

### Phase 5: Institutional Risk Management

**M11: Risk core (P1).**

- **Scope.**
  - `Portfolio`, `Scenario` and `RiskReport` tables, linked to experiment runs and simulations.
  - Portfolio and position metrics: VaR and ES (historical, parametric, Monte Carlo) with a documented sign convention.
  - Monte Carlo: multivariate normal, historical and block bootstrap, Student t; seeded.
  - Hypothetical multi-shock scenarios with recorded assumptions.
  - Historical scenarios only on validated data after open question 1.
- **Tests.**
  - Reference values against independent calculations (SciPy closed forms; hand-computed small portfolios).
  - Seed reproducibility.
  - Weights and exposures reconcile.

**M12: Factor decomposition, liquidity-adjusted VaR, counterparty (P2/P3).**

- **Scope.**
  - Extend `econometrics.factor_model` (`econometrics.py:22-105`) with risk contribution, factor covariance, rolling exposure and custom factors.
  - LVaR from participation and impact, using the M9/M10 book where available.
  - Simplified, labelled counterparty exposure with netting and collateral.

### Phase 6: Unified experience

**M13: Navigation, desktop, end-to-end.**

- **Scope.**
  - Lab navigation (`frontend/src/app/layout/navigation.ts`).
  - Desktop pages per the open question 6 decision.
  - Cross-lab end-to-end tests.
  - Benchmarks for the PRD §15 KPIs.

**Milestones that need a user decision first.**

| Milestone | Decision needed |
| --- | --- |
| M1 | None. |
| M2 | Rerun semantics (open question 5). |
| M3 | Queue technology; container runtime (open question 4). |
| M4 | Real data only (open question 1), plus the migration option if an existing table must change. |
| M5 | Desktop scope (open question 6). |
| M6 | None. |
| M7 | Dependencies (open question 3); runtime (open question 4). |
| M8–M10 | None beyond those already listed. |
| M11 | Historical scenarios only (open question 1). |
| M13 | Desktop scope (open question 6). |

## 9. Open questions for the user

1. **Data source and licence.** Bundle a licensed historical dataset (which one, and may it be redistributed with an open-source repository), accept only user-supplied data under the user's licence, or ship labelled synthetic fixtures for every exercise plus adapters? This covers point-in-time fundamentals, delistings, corporate actions and constituents.
2. **Schema migration tool.** Alembic, additive-new-tables-only, or hand-rolled idempotent `ALTER`s (section 2)? Choosing Optuna brings Alembic in as a dependency anyway.
3. **New dependencies.** Approve any of:
   - Optuna (with Alembic and SQLAlchemy constraints);
   - scikit-learn and boosting or deep-learning libraries (Python 3.14 wheel availability to be checked);
   - `hypothesis` for property tests;
   - a job-queue library over the existing Redis.
4. **Isolation for full Python.** Should deployments provide a container runtime for lab jobs that run user code with scientific or ML libraries, as PRD §10.4 requires? The alternative is to keep the guided interpreter only and restrict the labs to built-in, parameterised strategy and model types.
5. **Rerun semantics.** Keep today's "rerun on current data, report what changed" as the default and add "reproduce with original dataset" (recommended), or make reruns pin the original dataset?
6. **Desktop scope.** Which labs must the Qt client support in the first release? Read-only views of research objects, full lab workflows, or web only until Phase 6?
7. **Ownership model.** Introduce projects, roles and sharing (PRD §12.1)? May guest users own datasets, models and long-running jobs?
8. **Artifact and dataset storage.** Is the local `api_storage` volume (`compose.yaml:45`) acceptable for retained dataset bytes and artifacts, and with what size budget? Or should storage be object-storage compatible from the start?
