# Advanced Practical Laboratories

The Advanced Practical Laboratories are four connected labs for quantitative research: a financial data lab, a research workbench, a market simulator and a risk lab. They share one set of identifiers, one artifact store, one job queue and one migration history. The requirements are in [ADVANCED_LABS_PRD.md](ADVANCED_LABS_PRD.md). The requirement-by-requirement status is in [ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md). What is still partly done or missing is collected in [ADVANCED_LABS_REMAINING.md](ADVANCED_LABS_REMAINING.md).

This document is the index. It says what each lab does, where it lives, how the labs connect, which decisions shaped them, what landed when, how they are tested and what is still open. Each lab's own document has the detail.

The description matches main at `e28c3ad` (2026-12-11).

**Everything is simulated or synthetic.** The labs ship no licensed historical market data. Synthetic data is labelled as synthetic wherever it appears and is never presented as historical. User-supplied data is labelled as unverified. Simulated and hypothetical results are never presented as actual performance.

## The labs at a glance

| Lab                                                      | PRD               | Web                                      | API prefix                                                        | Detailed doc                                                                               |
| -------------------------------------------------------- | ----------------- | ---------------------------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| Financial Data Lab                                       | §8                | `/data-lab`                              | `/api/v1/data`                                                    | [DATA_LAB.md](DATA_LAB.md)                                                                 |
| Research Workbench, Research Registry and Model Registry | §6                | `/workbench`, `/research`, `/models`     | `/api/v1/research`, `/api/v1/research/workbench`                  | [RESEARCH_PLATFORM.md](RESEARCH_PLATFORM.md)                                               |
| Market Simulator                                         | §5                | `/simulator/markets`                     | `/api/v1/simulator/markets`                                       | [MARKET_SIMULATOR.md](MARKET_SIMULATOR.md), [ORDER_BOOK.md](ORDER_BOOK.md)                 |
| Risk Management Lab                                      | §7                | `/risk`                                  | `/api/v1/risk`                                                    | [RISK_LAB.md](RISK_LAB.md)                                                                 |
| Shared infrastructure                                    | §9, §10, §12, §16 | `/labs/exercises`, `/research/artifacts` | `/api/v1/contracts`, `/api/v1/labs`, `/api/v1/research/artifacts` | [LABS_OPERATIONS.md](LABS_OPERATIONS.md), [DATABASE_MIGRATIONS.md](DATABASE_MIGRATIONS.md) |

The sidebar's **Research platform** group lists the labs in the order of PRD §11.2: Curriculum, Trading Simulator, Financial Data Lab, Research Workbench, Risk Management Lab, Research Registry and Model Registry. Market Simulator sits under Trading Simulator, Artifact Explorer under Research Registry, and Lab exercises under Curriculum. The list is `nav` in `frontend/src/app/layout/navigation.ts`.

The desktop application has one **Labs** page (`desktop/src/ui/LabsPage.cpp`) with a tab per lab. It is read-only: `desktop/src/labs/LabsService.cpp` sends only `GET` requests, and each view links to the matching web page for any change.

## Financial Data Lab

Point-in-time security data, corporate actions, universes, quality rules, ingestion, versions and lineage.

- **What it does.** Loads a deterministic synthetic fixture or ingests user-supplied CSV, Parquet or REST data. Keeps raw bars untouched and computes adjusted views (split-adjusted, dividend-adjusted and total return) on read. Answers point-in-time queries for securities, tickers, universe members, sectors and fundamentals. Runs configurable quality rules. Versions every store, diffs any two versions, and restores an earlier version as a new one with an audit record. Materializes as-of universe snapshots that the research and risk labs read.
- **Web.** `/data-lab` (Catalog), `/data-lab/explorer`, `/data-lab/ingestion`, `/data-lab/versions`, `/data-lab/lineage`, `/data-lab/quality`, `/data-lab/actions` and `/data-lab/point-in-time`. The pages share the chosen dataset through `?dataset=`.
- **Desktop.** The Data lab tab: dataset overview, versions, quality results and a security's series.
- **API.** `/api/v1/data`: `datasets` and `datasets/fixtures`, `securities` and their `series`, `universes` and their `snapshots`, `observations`, `quality`, `actions`, `sectors`, `diff`, version delete and `restore`, `usage`, `ingest` and `ingest/rest`, and ingestion `jobs` with resume and dead letters.
- **Code.** `backend/quanta/domain/data/`, `backend/quanta/services/datasets.py`, `ingestion.py`, `adapters.py`, `dataset_diff.py`, `blob_store.py`, and `frontend/src/features/data/`.
- **Detail.** [DATA_LAB.md](DATA_LAB.md).

## Research Workbench, Research Registry and Model Registry

Experiments, runs, validation, hyperparameter studies, comparison, reproduction and models.

- **What it does.** The Research Registry keeps experiments with locked hypotheses and runs each one in the background over a parameter grid, with train/test, walk-forward and nested walk-forward validation, benchmarks, cost stress and overfitting diagnostics. Studies search parameters with grid, random, successive halving, Optuna TPE, Hyperband, NSGA-II for two or three objectives, or Gaussian-process Bayesian optimization; they resume after interruption and report study-wide DSR and PBO. Runs can be rerun on current data, reproduced on their pinned dataset version, forked and cancelled. The Model Registry versions configurations of built-in strategies with an audited lifecycle and rollback. The Research Workbench is a hub across experiments, with the older strategy sandbox as one tab.
- **Web.**
  - Workbench: `/workbench` (Overview), `/workbench/studies`, `/workbench/walk-forward`, `/workbench/comparisons`, `/workbench/models`, `/workbench/artifacts` and `/workbench/sandbox`. `/lab` redirects to `/workbench/sandbox` and keeps its query and hash.
  - Registry: `/research`, `/research/new`, `/research/:experimentId`, `/research/compare`, `/research/artifacts` (Artifact Explorer) and `/research/runs/:runId/report` (Reproducibility Report).
  - Models: `/models`, `/models/:modelId` and `/models/:modelId/compare`.
- **Desktop.** The Research tab (experiments, runs, studies and their trials) and the Model registry tab (overview, versions and stage history).
- **API.** `/api/v1/research`: `experiments` (with `runs`, `studies`, `fork` and `report`), `runs` (with `rerun`, `reproduce`, `cancel` and `trials`), `compare`, `options`, `strategies` and `strategy-versions`, `artifacts` and `environment`, and `models` (with `versions`, `transitions`, `rollback`, `history` and `compare`). `/api/v1/research/workbench`: the hub's overview, `studies`, `walk-forward` and `runs`.
- **Code.** `backend/quanta/services/experiments.py`, `studies.py`, `model_registry.py`, `workbench.py`, `strategies.py`, `jobs.py`, `backend/quanta/domain/research/`, and `frontend/src/features/research/`.
- **Detail.** [RESEARCH_PLATFORM.md](RESEARCH_PLATFORM.md).

## Market Simulator

Seeded participants trading on a limit order book, with sessions, auctions, fees, impact and replay.

- **What it does.** Runs seeded, causal agents (market makers, institutional execution agents, signal traders and retail flow) and an optional scripted user around one order book. Models trading sessions, call auctions, price bands, volatility interruptions, halts and a circuit breaker. Supports every order type of the book, including primary and midpoint pegs, and a fee schedule. Reports execution cost, impact and participation measured on the simulated book. Stores each run as a content-addressed artifact, rebuilds the L3 view from the stored book log, and replays a stored configuration to prove it gives the same digests.
- **Order book.** A C++17 limit order book and matching engine in `backend/engine/` (`orderbook.cpp`, C interface `qs_book_*` in `include/quanta_sim.h`), with price-time and pro-rata matching, L1, L2 and L3 views, amend and cancel, and an event log for replay. `backend/quanta/engine/orderbook.py` wraps it for Python. It is separate from the paper-trading engine.
- **Web.** `/simulator/markets` lists runs and holds the run form. `/simulator/markets/:simulationId` replays a stored run: price chart, L2 ladder, candles and volume, L3 queues, the scripted user's orders, the tape, participant P&L and the session timeline. The paper-trading terminal at `/simulator` is a separate tool.
- **Desktop.** The Market simulations tab: summary, analytics and the trade tape.
- **API.** `/api/v1/simulator/markets`: `defaults`, create and list, one simulation, `tape`, `snapshots`, `l3`, `analytics`, `replay` and delete.
- **Code.** `backend/quanta/domain/marketsim/`, `backend/quanta/services/market_sim.py`, `frontend/src/features/marketsim/`.
- **Detail.** [MARKET_SIMULATOR.md](MARKET_SIMULATOR.md) and [ORDER_BOOK.md](ORDER_BOOK.md).

## Risk Management Lab

Portfolio risk, VaR and ES, Monte Carlo, hypothetical stress, factors, liquidity and counterparty exposure.

- **What it does.** Builds owner-scoped portfolios from entered positions, the synthetic fixture or a data-lab universe snapshot. A report computes performance measures, VaR and ES by four analytic methods and by seeded Monte Carlo (normal, bootstrap, block bootstrap, Student t, and fitted GARCH, regime-switching, jump-diffusion and copula models), and the losses of a hypothetical scenario. Optional sections add factor risk, liquidity-adjusted VaR (optionally from a stored market simulation's book), and counterparty exposure with a simplified CVA and FVA. Historical stress scenarios are refused until validated historical data exists. Reports are registered as artifacts and can link a research run.
- **Web.** `/risk` (Portfolio), `/risk/summary`, `/risk/factors`, `/risk/stress`, `/risk/monte-carlo`, `/risk/liquidity`, `/risk/counterparty` and `/risk/reports`. `?portfolio=` and `?report=` keep the selection across tabs.
- **Desktop.** The Risk tab: summary, VaR and ES, the scenario and the methodology.
- **API.** `/api/v1/risk`: `portfolios` (with `fixture` and `from-snapshot`), `scenario-templates`, `scenarios`, `reports` (with `compare`) and `runs`.
- **Code.** `backend/quanta/domain/risk/`, `backend/quanta/services/risk.py`, `frontend/src/features/risk/`.
- **Detail.** [RISK_LAB.md](RISK_LAB.md).

## Shared infrastructure

- **Migrations.** Alembic owns the schema. The API and the worker apply pending revisions at start, under a lock, and adopt databases made before migrations. The labs added revisions `0001` to `0013` in `backend/quanta/db/migrations/versions/`. See [DATABASE_MIGRATIONS.md](DATABASE_MIGRATIONS.md).
- **Job queue.** Research runs and studies are rows of `researchjob`. The API runs them itself (`QUANTA_WORKER=embedded`, the default), or separate workers poll the database for them (`QUANTA_WORKER=external` and `python -m quanta.execution.worker`). Jobs are leased, recovered when a worker dies, cancellable (`POST /api/v1/research/runs/{run_id}/cancel`), deadline-limited and idempotent through an `Idempotency-Key` header. Market simulations, risk reports and ingestion are rows of `labjob`, served by the same worker with their own claims, threads and per-kind deadlines and caps, so they never block a research run. They are cancellable (`POST /api/v1/labs/jobs/{id}/cancel`) and listed at `GET /api/v1/labs/jobs` ([LABS_OPERATIONS.md](LABS_OPERATIONS.md#lab-jobs)).
- **Artifacts and blobs.** The `artifact` table records every output with its SHA-256, producer and provenance. Bytes live on the local storage volume (`QUANTA_STORAGE`) behind `backend/quanta/services/blob_store.py`, are content-addressed and are verified on read.
- **Shared contracts.** `backend/quanta/contracts/` (see [below](#shared-contracts-and-identifiers)).
- **Finished runs and audited edits.** A completed, failed or interrupted run cannot change: the ORM refuses any update to its row. After an experiment's first result, each change to its title, specification or notebook is kept as a numbered `experimentedit` row with the values before and after (revision `0012`), shown as the edit history on the experiment page. Runs also record their hardware (CPU model, memory, container memory limit) and installed packages outside the hashed environment snapshot. See [RESEARCH_PLATFORM.md](RESEARCH_PLATFORM.md#lifecycle).
- **Quotas and deletion.** Every lab is owner-scoped. Every lab has count caps, guests get smaller ones, and one byte quota covers dataset blobs, staged ingestion files and stored simulations. Delete routes exist for datasets, versions, jobs, experiments, models, simulations, portfolios, scenarios and reports. See [LABS_OPERATIONS.md](LABS_OPERATIONS.md#caps-and-quotas).
- **Practical exercises.** `content/labs/exercises.json` holds 29 exercises across the four labs in guided, research and challenge modes. The web lists them at `/labs/exercises` and shows one at `/labs/exercises/:exerciseId`. `GET /api/v1/labs/exercises`, `/api/v1/labs/exercises/{exercise_id}` and `/api/v1/labs/exercises/schema` serve them read-only.
- **Operations.** Environment variables, the worker, backups, caps and known limits are in [LABS_OPERATIONS.md](LABS_OPERATIONS.md).
- **Layouts.** Lab pages with panes side by side (the Pipeline designer, the Data Lab explorer, the simulation workspace) have a handle between them: drag it, or focus it and use the arrow keys (Shift for bigger steps, Home to reset). The Workbench overview's panels collapse and move up or down. Each page's layout is kept in this browser's `localStorage` under `quanta.labLayout.<page>`, and a Reset layout button appears once it differs from the default. Below 1024 px (1100 px for the simulation workspace) the panes stack and the handles are hidden. Code: `frontend/src/features/labs/layout/`.
- **Pinned pages and shortcuts.** Pin page, in each lab's header, keeps the page in a strip of up to eight links shown above every lab page (`quanta.labPins` in this browser). The shortcuts below work on lab pages: the lab areas are `/data-lab`, `/risk`, `/workbench`, `/simulator/markets`, `/labs`, `/research` and `/models`. Code: `frontend/src/features/labs/session/`.

  | Keys | Does |
  | --- | --- |
  | `[` and `]` | Previous and next tab of the lab (Data Lab, Risk Lab, Workbench) |
  | `?` | The list of shortcuts, where single-key shortcuts can be turned off |
  | Ctrl or ⌘ + K | Search Quanta (every page) |
  | Ctrl or ⌘ + Enter | Run the pipeline, in the Pipeline designer |
  | ← and → on a pane handle | Resize side-by-side panes (Shift for bigger steps) |
  | Home on a pane handle | Return the panes to their default widths |

  Single keys do nothing while focus is in a text field or a dialog is open.
- **Filters and exports.** The Data Lab catalogue, stream runs, dead letters and stored simulations have a filter box. Every word must match; `status:failed` looks only in one column (named by its header without spaces), and `events>1000` compares a column's numbers. The filter is kept in the URL (`?q=`, `?runs=`, `?dead=`). CSV export takes the rows the filter shows. A stored simulation and a stream run download as their JSON, verified against the SHA-256 on the way out.

## The research lifecycle

PRD §9.1 describes seven steps. The table maps each one to the pages and endpoints that implement it. API paths are relative to the lab's prefix above unless written in full. The last column says how the step connects to the next. Several connections are by reference only: they record lineage, but one lab does not feed its output into the next as input.

| Step                          | Web                                                                                             | API                                                                                                                                                                                                                                                                                       | Connection to the next step                                                                                                                                                                        |
| ----------------------------- | ----------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Acquire financial data     | `/data-lab` (load a fixture), `/data-lab/ingestion`                                             | `POST /api/v1/data/datasets/fixtures`, `POST /api/v1/data/ingest`, `POST /api/v1/data/ingest/rest`, `GET /api/v1/data/jobs/{job_id}`                                                                                                                                                      | Every load or ingestion registers a dataset version. Only synthetic fixtures and user-supplied files exist; there is no licensed historical source.                                                |
| 2. Create a versioned dataset | `/data-lab/versions`, `/data-lab/quality`, `/data-lab/lineage`, `/data-lab/point-in-time`       | `GET /api/v1/data/datasets/{dataset_id}`, `POST /api/v1/data/datasets/{dataset_id}/quality`, `GET /api/v1/data/datasets/{dataset_id}/diff`, `POST /api/v1/data/datasets/{dataset_id}/universes/{universe}/snapshots`, `POST /api/v1/data/datasets/{dataset_id}/versions/{number}/restore` | The Point in time page starts a research run on a member of an as-of universe. A run records the dataset version it read.                                                                          |
| 3. Develop a strategy         | `/research/new`, `/workbench/sandbox`                                                           | `POST /api/v1/research/experiments` (optional `strategy_version_id`), `GET /api/v1/research/strategies`, `GET /api/v1/research/strategy-versions/{version_id}`                                                                                                                            | An experiment references a strategy version. A strategy is Python source that returns a long-or-cash signal and runs in the sandbox.                                                               |
| 4. Optimize and validate      | `/research/:experimentId`, `/workbench/studies`, `/workbench/walk-forward`, `/research/compare` | `POST /api/v1/research/experiments/{experiment_id}/runs`, `POST /api/v1/research/experiments/{experiment_id}/studies`, `GET /api/v1/research/runs/{run_id}/trials`, `GET /api/v1/research/compare`                                                                                        | A completed run, or one trial of a completed study, can be registered as a model version (step 7). A completed run can be linked to a risk report (step 6).                                        |
| 5. Simulate execution         | `/simulator/markets`, `/simulator/markets/:simulationId`                                        | `POST /api/v1/simulator/markets`, `GET /api/v1/simulator/markets/{simulation_id}/analytics`, `POST /api/v1/simulator/markets/{simulation_id}/replay`, `GET /api/v1/contracts/simulations/market/{simulation_id}`                                                                          | The simulator runs its own seeded agents and a scripted user. It does not take a research strategy or model as input. A risk report can read a stored simulation's book for its liquidity section. |
| 6. Evaluate portfolio risk    | `/risk`, `/risk/stress`, `/risk/liquidity`, `/risk/reports`                                     | `POST /api/v1/risk/portfolios/from-snapshot`, `POST /api/v1/risk/scenarios`, `POST /api/v1/risk/reports` (optional `run_id` and `config.liquidity.simulation`)                                                                                                                            | A portfolio built from a snapshot records the dataset and version. A linked research run is lineage only: runs store no positions, so none are derived from them.                                  |
| 7. Register research results  | `/models`, `/models/:modelId`, `/research/artifacts`, `/research/runs/:runId/report`            | `POST /api/v1/research/models`, `POST /api/v1/research/models/{model_id}/versions`, `POST /api/v1/research/models/{model_id}/versions/{version}/transitions`, `GET /api/v1/research/artifacts`, `GET /api/v1/research/experiments/{experiment_id}/report`                                 | A model version references its training experiment, run, dataset version and, for a study, its trial. Staging and Production-ready are labels only: nothing is deployed.                           |

## Shared contracts and identifiers

PRD §9.2 asks for shared schemas and stable ids. This is how the labs meet it.

- **`quanta.contracts`** (`backend/quanta/contracts/`).
  - `schemas.py` defines `Order`, `Execution` and `Simulation` (version 1, frozen, unknown fields refused).
  - `adapters.py` holds pure functions that map each source's own records to those contracts: the C++ book's L3 orders and fill reports, the market simulator's tape and scripted user's blotter, and paper trading's orders and fills. No source changes its behaviour or stored format.
  - `ids.py` computes a research run's stable ids.
  - `GET /api/v1/contracts/simulations/market/{simulation_id}` and `GET /api/v1/contracts/simulations/paper/{run_id}` serve them read-only.
- **Strategies.** A `Strategy` is a name per owner. Its `StrategyVersion`s are content-addressed sources with a `signature` read from the syntax tree, never by running the code. Both are written once. Experiments and runs reference a version by `strategy_version_id`.
- **`execution_config_id`.** The SHA-256 of a run's canonical execution configuration: dataset settings, grid and base, costs and validation, plus a study's frozen settings for a study run. It is set when the run is queued. For a run that is not a study it equals `provenance.config_sha256`.
- **`environment_id`.** The SHA-256 of the environment the run recorded: Quanta version, engine, environment, runtime, git commit and its source. It is set when the run completes and stays null for runs that recorded none. `GET /api/v1/research/environment` reports what the current process would record.
- **Artifacts.** One `artifact` row per output, with owner, kind, SHA-256, size, media type, storage reference, producer and provenance. Producers include research run results, research notes, model validation reports and deletion receipts, market simulations, ingestion jobs and risk reports. `GET /api/v1/research/artifacts`, `GET /api/v1/research/artifacts/{artifact_id}` and `GET /api/v1/research/artifacts/{artifact_id}/download` are owner-scoped; the Artifact Explorer shows them.
- **Dataset versions.** Every dataset version, whether a research import or a data-lab store or snapshot, is a `datasetversion` row, content-addressed by SHA-256 and numbered per key. A new upload or a restore adds a version; history is never rewritten. A research run records the version it read in its provenance, and a reproduction pins it in its specification. Model versions and snapshot-based portfolios store the version id.

The contracts have limits. The order book is not stored, so its contracts exist only for code holding a live book. The market simulator keeps agents' orders as summaries, so only the scripted user's orders become `Order`s. `risk_config_id` from the PRD's example is not implemented; a risk report stores its full configuration and its `config_sha256` in its own row.

## Decisions

The user made these decisions while the labs were built. [ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md) records them, and the requirements they defer are marked "Deferred by decision" there.

| #   | Decision                                                      | What it means in the code                                                                                                                                                                                                                                                    |
| --- | ------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Synthetic data first, labelled, never presented as historical | The labs ship deterministic synthetic fixtures only. Every synthetic dataset, portfolio and response carries `synthetic: true` and a label. User-supplied data is labelled unverified. Historical stress scenarios are refused.                                              |
| 2   | Alembic for migrations                                        | Revisions `0001`–`0013`, applied at start-up under a lock, with legacy adoption and a drift test.                                                                                                                                                                            |
| 3   | A database-polled worker, with no new queue dependency        | The `researchjob` table and `python -m quanta.execution.worker`, with leases, recovery, deadlines, cancellation and idempotent submission.                                                                                                                                   |
| 4   | Optuna behind Quanta's own optimizer interface                | Optuna (`optuna>=5.1,<6`) supplies TPE, Hyperband and NSGA-II with in-memory storage, so it needs no database of its own. Grid, random and successive halving are Quanta's own.                                                                                              |
| 5   | Desktop read-only                                             | The desktop Labs page lists and opens lab objects with `GET` requests only. Every workflow stays on the web.                                                                                                                                                                 |
| 6   | Per-owner ownership, with limited guests                      | Every lab object belongs to one account or one guest cookie. There are no projects or roles. Guests get smaller caps, a 600 s research-run deadline (`QUANTA_GUEST_RUN_DEADLINE`) and no REST ingestion.                                                                     |
| 7   | A local storage volume, capped                                | Blobs and results live on `QUANTA_STORAGE`. Retained bytes are capped at 1 GiB per account and 64 MiB per guest by default. The `BlobStore` interface leaves room for object storage later.                                                                                  |
| 8   | A workbench hub                                               | `/workbench` gathers studies, walk-forward results, comparisons, models and artifacts across experiments. The strategy sandbox is its Sandbox tab, and `/lab` redirects there.                                                                                               |
| 9   | scikit-learn for Gaussian-process optimization and ML metrics | The `gp` study algorithm uses scikit-learn's `GaussianProcessRegressor` with Expected Improvement, Upper Confidence Bound or Probability of Improvement. Optuna's own GP sampler would need PyTorch, which is not a dependency. The ML comparison metrics are not built yet. |
| 10  | Primary and midpoint pegs                                     | The C++ book re-prices both peg types on every book change, with an optional offset and limit cap. See [ORDER_BOOK.md](ORDER_BOOK.md#pegged-orders).                                                                                                                         |
| 11  | Batch runs and replay instead of live sessions                | A simulation runs to completion in one request. The web replays the stored tape with step, play and jump controls in place of the PRD's start, pause and resume.                                                                                                             |

## Milestone history

Labs commits on main from the PRD onward, oldest first. Milestones M1–M13 follow the plan in [ADVANCED_LABS_GAP_ANALYSIS.md](ADVANCED_LABS_GAP_ANALYSIS.md) §8. Item numbers after M13 refer to the build queue in [ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md#build-queue). The three course commits of the same days are listed in [ADVANCED_QUANT_COURSES.md](ADVANCED_QUANT_COURSES.md#integration-history).

| Commit    | Date       | Milestone   | What landed                                                                                                              | Migration      |
| --------- | ---------- | ----------- | ------------------------------------------------------------------------------------------------------------------------ | -------------- |
| `742f854` | 2026-12-10 | Plan        | The PRD and its gap analysis                                                                                             |                |
| `57e7613` | 2026-12-10 | M1, M1b, M3 | Artifact table and run lineage; Alembic with a baseline revision; the `researchjob` queue and the database-polled worker | `0001`, `0002` |
| `bc7b632` | 2026-12-10 | M2          | Reproduce a run on its original dataset version; fork experiments                                                        | `0003`         |
| `9534a42` | 2026-12-10 | M4          | Point-in-time security store, corporate actions, universes and quality rules on a synthetic fixture                      | `0004`         |
| `f65b5c8` | 2026-12-10 | M6          | Nested walk-forward validation with embargo and purging                                                                  |                |
| `442b267` | 2026-12-10 | M9          | C++ limit order book and matching engine                                                                                 |                |
| `df9e642` | 2026-12-10 | M11         | Risk lab: portfolios, VaR and ES, Monte Carlo and hypothetical stress                                                    | `0005`         |
| `4503880` | 2026-12-10 | M12         | Factor decomposition, liquidity-adjusted VaR and counterparty exposure                                                   |                |
| `adf4984` | 2026-12-10 | M7          | Hyperparameter studies with Optuna, and experiment comparison                                                            | `0006`         |
| `e8d68e6` | 2026-12-10 | M10         | Market simulator: participants, auctions, impact and market making                                                       |                |
| `90998a1` | 2026-12-10 | M5          | Ingestion adapters, version diff, storage quotas and the Data Lab pages                                                  |                |
| `b8bfdb5` | 2026-12-10 | M8          | Model registry with an audited lifecycle and rollback                                                                    | `0007`         |
| `1f1bda0` | 2026-12-10 | M13         | Delete endpoints, consistent quotas, the 29 practical exercises and the operations runbook                               |                |
| `28279d0` | 2026-12-10 | M13         | A shorter deadline for guest research runs                                                                               |                |
| `b429beb` | 2026-12-10 | M13         | Web pages for the risk lab and the market simulator; unified lab navigation                                              |                |
| `bcc5ee2` | 2026-12-10 | M13         | Desktop read-only views of the labs' objects                                                                             |                |
| `c5310bf` | 2026-12-10 | Testing     | The backend suite runs on Postgres; stack dumps when a test hangs                                                        |                |
| `7b1ae38` | 2026-12-10 | Audit       | The requirement-by-requirement status against the PRD                                                                    |                |
| `0d7903d` | 2026-12-10 | Item 9      | CI for the engine, backend and frontend, and dependency audits                                                           |                |
| `b6d1f22` | 2026-12-10 | Item 9      | Web pages for the practical exercises                                                                                    |                |
| `affb677` | 2026-12-10 | Item 6      | Reference-tested risk metrics; reports as run-linked artifacts; LVaR from a simulated book                               |                |
| `2e31459` | 2026-12-10 | Items 3, 7  | Resumable studies, study-wide DSR and PBO, multi-objective search                                                        | `0008`         |
| `6e48eb9` | 2026-12-10 | Items 2, 8  | Ingested data reaches the other labs; rights issues, mergers, spin-offs and point-in-time sectors                        | `0009`         |
| `12e0ddd` | 2026-12-11 | Item 1      | Pinned reproduce, fork and cancel in the web; Artifact Explorer; Reproducibility Report                                  |                |
| `b1d1126` | 2026-12-11 | Item 7      | Gaussian-process Bayesian optimization with EI, UCB and PI                                                               |                |
| `b099b10` | 2026-12-11 | Item 5      | Market simulator fees, every order type, primary and midpoint pegs, the L3 view and candles                              |                |
| `cf56ae4` | 2026-12-11 | Audit       | Finished build-queue items and the 2026-12-10 decisions recorded in the status doc                                       |                |
| `55746ee` | 2026-12-11 | Item 12     | The Research Workbench hub                                                                                               |                |
| `ee6acc1` | 2026-12-11 | Item 10     | GARCH, regime-switching, jump-diffusion and copula Monte Carlo; simplified FVA                                           |                |
| `e28c3ad` | 2026-12-11 | Item 4      | Strategies; shared `Order`, `Execution` and `Simulation` contracts; stable run ids; audited dataset restore              | `0010`         |
| `9ed8796` | 2026-12-11 | Item 10     | Order-flow imbalance, mark-outs and adverse-selection metrics in the market simulator                                    |                |
| `d037d2a` | 2026-12-11 | Fix         | Inline formulas in lessons 2.3, 2.34, 2.39, 3.27, 3.34, 3.37 and 14.9 that rendered as dollar amounts                    |                |
| `0242cb4` | 2026-12-11 | Item 10     | Comparison measures, directional ML metrics, cost and prediction-error objectives, approval thresholds                   |                |
| `22efb6b` | 2026-12-11 | Item 9      | Market simulations, risk reports and ingestion as cancellable lab jobs with deadlines and their own slots                | `0011`         |
| `48b49bb` | 2026-12-11 | Item 10     | Opt-in data-quality rules: outliers, drift, revisions, cross-asset, calendar, session, schema; saved rule configs | |
| `f469123` | 2026-12-11 | Item 10     | Quality rule editor and drift panel on the Quality page | |
| `1b53c0d` | 2026-12-11 | Item 11     | Stream pipelines: simulated, replayed and hand-written sources; schema, time, dedup, watermark and retry stages with backpressure and dead letters; dataset and simulator sinks; runs as lab jobs | |
| `86c7c16` | 2026-12-11 | Item 11     | Pipeline Designer and Streaming Monitor pages in the Data Lab | |
| `b8fa1f3` | 2026-12-11 | Item 11     | Lab layouts: resizable splits, collapsible and reorderable Workbench overview panels, layouts kept per page | |
| `c1bcbbc` | 2026-12-11 | Item 11     | Pinned lab pages and lab keyboard shortcuts | |
| `fd58f41` | 2026-12-11 | Item 11     | Table filters kept in the URL; JSON downloads of simulations and stream runs | |
| `41c7765` | 2026-12-11 | Item 13     | Finished runs refuse changes; audited experiment edits after the first result; hardware and installed packages in run provenance and the Reproducibility Report | `0012` |
| `86dc42a` | 2026-12-11 | Item 13     | `GET /environment` owner-scoped; packages by count and digest, differences computed per owned run | |
| `6d668a2` | 2026-12-11 | Item 14, 17 | DCC-GARCH stochastic correlation; scenario drives the Monte Carlo and counterparty sections; liquidation commission; industry concentration; declared feature columns; halving and cost multiplier in the study form | |
| `9c6db65` | 2026-12-14 | Item 14     | Self-trade prevention in the C++ book (cancel newest, oldest or both; engine ABI 4) and in call phases; four illustrative exchange profiles | |
| `6e1ce7f` | 2026-12-14 | Item 17     | Backup tool (`python -m quanta.ops.backup` create, verify, restore) with a restore test; `scripts/build-images.sh` records the commit and tags the image | |
| `94499e3` | 2026-12-14 | Security    | Backup restore confined to its target folder: normal-form member names only, no symlinks, files opened with `O_NOFOLLOW` | |
| `348a184` | 2026-12-14 | Item 15     | One table of an uploaded SQLite file ingested through the file adapters | |
| `279ed9f` | 2026-12-14 | Security    | Native DuckDB files refused; SQLite reads checked against the `main` schema's own tables | |
| `ade0ffb` | 2026-12-14 | Item 15     | Trades, quotes, book snapshots, economic indicators and interest rates as store layers, read by events or as of an instant; layer files kept, counted and backed up like bars | |
| `5e54bc7` | 2026-12-14 | Item 15     | FX rates and commodity prices as point-in-time store layers; negative futures settlements kept and counted | |
| `95a6030` | 2026-12-14 | Item 17     | SMA, EMA, Bollinger and session VWAP overlays on the simulator's candles, each from its bar and earlier bars only | |
| `e6fa0b1` | 2026-12-14 | Item 17     | An explicit liquidity-dependent cost: a parent order's sweep of the arrival book and the session's walk-cost curve by size (analytics 3) | |
| `e3ca96c` | 2026-12-14 | Item 17     | Cross-source reconciliation: a store version's bars against another source's, matched by ticker and session, with price and volume tolerances, kept as a quality result | |
| `069a71e` | 2026-12-14 | Item 17     | A general audit log of lab write requests (revision 0013, `GET /api/v1/labs/audit`); a dataset's detail lists only the store's own quality checks | |

## Verification

- **Unit tests.** Each lab has backend tests in `backend/tests/`, for example `test_data_lab.py`, `test_data_ingestion.py`, `test_dataset_restore.py`, `test_nested_validation.py`, `test_optimization.py`, `test_study_recovery.py`, `test_model_registry.py`, `test_reproduce.py`, `test_workbench.py`, `test_strategies.py`, `test_market_sim.py`, `test_market_sim_orders.py`, `test_risk_lab.py` to `test_risk_lab_m17.py`, `test_contracts.py`, `test_research_jobs.py` and `test_labs_operations.py`. Each web feature has Vitest tests beside its model and client code in `frontend/src/features/`.
- **Reference tests.** Results are compared with hand-computed values. Examples: Avellaneda–Stoikov quotes and the TWAP, VWAP, POV and Almgren–Chriss schedules (`test_market_models.py`); call auctions on hand-computed books (`test_market_auction.py`); performance measures, VaR and ES, and FVA (`test_risk_lab_m14.py`, `test_risk_lab.py`, `test_risk_lab_m17.py`).
- **Differential tests.** The C++ order book is checked against an independent Python implementation of the same rules, `backend/tests/reference/orderbook.py`, with property and replay tests in `backend/tests/test_orderbook.py` and C++ tests in `backend/engine/tests/test_orderbook.cpp` (`make -C backend/engine test`). The market simulator's tests also check the book against the reference after every book event of a simulation, under both matching rules. The contract adapters are tested against real output from each source.
- **Invariants.** The PRD §14 invariants have named tests: quantity conservation and reconciliation in the simulator, outer-test isolation in nested validation, seeded Monte Carlo reproducibility, availability timestamps in point-in-time queries, and immutable dataset versions. [ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md#14-critical-invariants) lists them.
- **Exercises.** `backend/tests/test_lab_exercises.py` checks that every exercise names real lessons, endpoints, pages and doc citations, and runs at least one guided exercise per lab end to end.
- **Postgres.** `QUANTA_TEST_DATABASE_URL` points the whole backend suite at another database, and `QUANTA_TEST_POSTGRES_URL` adds the Postgres migration tests (`backend/tests/test_migrations.py`).
- **CI.** `.github/workflows/ci.yml` runs on every push to main and every pull request:
  - the C++ engine build and tests, ruff and the backend suite on SQLite;
  - the backend suite and the migration tests on Postgres 17;
  - the frontend type check, unit tests and production build;
  - `pip-audit --strict` on `backend/requirements.lock` and `npm audit --omit=dev --audit-level=high`.

  `.github/workflows/desktop-ci.yml` builds the desktop application and runs its tests, including `desktop/tests/unit/test_labs.cpp`, on Linux x64, Windows x64, macOS arm64 and macOS x64.

- **End-to-end.** Playwright specs in `frontend/e2e/`, including `labs.spec.ts`, run against a running app. They are not part of CI. Chromium runs every spec, including the visual comparisons. Firefox and WebKit run only the four behaviour specs: responsive, accessibility, sidebar and simulator.

## Requirement status

[ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md) rates every PRD requirement with code or test evidence. The re-audit of 2026-12-11 against `1572103` counts 536 requirements: 508 done, 16 partial, 0 missing and 12 deferred by a decision. The nine missing are stochastic correlation in the Monte Carlo engine, ingestion of data other than daily bars and corporate actions (ticks, trades, quotes, order-book snapshots, financial statements, economic indicators, interest rates), and database-connection adapters.

## Known limitations

### Needs a user decision

These come from the "Needs a user decision" section of [ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md#needs-a-user-decision).

- **Historical stress scenarios and real data** (PRD §7.2B, §7.5, §8.2A). The GFC, euro crisis, COVID-19 and 2022 scenarios need validated historical data and a licence. This revisits decision 1.
- **Environment reconstruction and full-Python isolation** (§6.2F, §6.5, §12.1). Rebuilding an experiment's environment without the latest dependencies needs a container runtime and an image store for lab jobs.
- **Data-source credentials** (§12.1). A secrets store is needed only once authenticated data providers are allowed, which follows decision 1.
- **Projects and roles, desktop write workflows and object storage.** Decisions 6, 5 and 7 defer these. They change only if those decisions change.

### Other limits

- **No licensed historical data.** Every dataset the labs ship is synthetic. Users can upload their own data, which is labelled as unverified.
- **No container-based environment reconstruction.** A reproduction pins the dataset version and records the environment, but does not rebuild the environment it ran in.
- **Firefox and WebKit are only partly exercised.** They run four behaviour specs; the labs spec and the visual comparisons run on Chromium only.
- **The Docker build is untested locally.** The labs changed the backend image and Compose (a worker service, build arguments for the image and commit), but the image was not built and run locally for these milestones.
- **Open build-queue items.** Free-form panel docking, and collapsible, reorderable panels on dashboards other than the Workbench overview. [ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md#build-queue) tracks them.
- **Some delete routes have no button.** Simulations, portfolios, scenarios and risk reports can be deleted through the API only.
