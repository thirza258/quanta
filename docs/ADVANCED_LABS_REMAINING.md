# Advanced labs: what is not yet done

This lists every requirement of the Advanced Practical Laboratories PRD ([ADVANCED_LABS_PRD.md](ADVANCED_LABS_PRD.md)) that is not fully implemented, taken from the audited status table in [ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md). That file holds the evidence (file and test references) for every row, done ones included; this one only collects the gaps so they can be planned.

Status of the 536 requirements: 486 done, 30 partly done, 8 missing and 12 deferred by a user decision. Regenerate this file whenever the status table changes.

## Missing (8)

Nothing of these exists yet.

| PRD section | Requirement | What is missing |
| --- | --- | --- |
| §8.2D Ingestion | Tick data | Schema is OHLCV only. |
| §8.2D Ingestion | Trades | Not ingested: the ingestion schema is daily OHLCV only. |
| §8.2D Ingestion | Quotes | Not ingested: the ingestion schema is daily OHLCV only. |
| §8.2D Ingestion | Order-book snapshots | Not ingested from outside; the simulator records its own L2 snapshots, which the risk lab can read. |
| §8.2D Ingestion | Financial statements | Ingestion writes no observations. |
| §8.2D Ingestion | Economic indicators | Not ingested: no schema for indicator series. |
| §8.2D Ingestion | Interest-rate data | Not ingested: no schema for rates or curves. |
| §8.2D Ingestion | Database connections | A network database needs stored credentials, which wait on the pending credentials and data-source decision. A local DuckDB or SQLite file adapter needs no decision (build-queue item 15). |

## Partly done (30)

Some of the requirement works; the note says what does not.

| PRD section | Requirement | What is missing |
| --- | --- | --- |
| §5.2B Matching engine | Configurable exchange-specific rules | Tick, lot, matching, bands and breaker are configurable. No named exchange profiles. No self-trade prevention. |
| §5.2B Matching engine | Matching in the C++ engine | Continuous matching is C++. Call-auction uncross is Python (`marketsim/auction.py`). |
| §5.2C Competing participants | Quantitative agents | Momentum and mean reversion. No statistical arbitrage (one instrument). No external signal input. |
| §5.2C Competing participants | Risk tolerance | Only the A–S maker (`gamma`) and IS agent (`risk_aversion`) have one. |
| §5.2D Market impact | Liquidity-dependent cost | Cost emerges from book depth. No explicit model or metric. |
| §5.2E Auctions and circuit breakers | Compare continuous vs auction price discovery | One run shows both venues. No side-by-side view of two simulations. |
| §5.3 Panels | Price chart | Mid line with trades, and OHLC candles with volume from the tape. No indicator overlays. |
| §6.2E Model registry | Staging | A label. No simulator loads a staging model. |
| §6.2F Reproducible environments | Container image | The image sets `QUANTA_IMAGE` and takes `QUANTA_GIT_COMMIT` at build time; the commit is empty unless the build passes it. |
| §6.2F Reproducible environments | Recreate without latest dependencies | Reproduce pins the data only and reports environment drift. |
| §6.5 Acceptance | Complete lineage metadata | Artifact references are served; runs carry stable configuration (features included) and environment IDs. The commit is empty unless the image build passes `QUANTA_GIT_COMMIT`. |
| §6.5 Acceptance | Environments reconstructed | Recorded, not rebuildable. Rebuilding needs a container runtime: a user decision is pending. |
| §8.2A Point-in-time data | Ingestion time | Optional per observation, action and membership row. Bars have no per-row ingestion time; only the version's `created_at`. |
| §8.2D Ingestion | FX data | Daily OHLCV with a free-text asset class. No FX schema. |
| §8.2D Ingestion | Commodity data | Same as FX. |
| §8.2D Ingestion | Streaming interfaces | Stream pipelines read simulated, replayed and hand-written events and can write a dataset version ([DATA_LAB.md](DATA_LAB.md#streaming-pipelines)). No adapter for an external live stream: PRD §4.2 puts unverified real-time data out of scope, and §8.2E lets the first version stop at simulated streams and replay. |
| §8.2D Ingestion | User-defined providers | Extensible in code. Users cannot register a provider. |
| §8.2F Data quality | Cross-source reconciliation | Manual diff. No tolerance, rule or stored result. |
| §11.3 UX requirements | Configurable analytical dashboards | The Workbench overview's panels collapse and move up or down, and the order and collapsed panels are kept. The trading terminal splits its chart windows. No free-form drag-and-drop docking, and other lab dashboards have a fixed order. |
| §11.3 UX requirements | Dockable and resizable panels | Side-by-side panes resize by drag or arrow keys (Home resets) on the Pipeline designer, the Data Lab explorer and the simulation workspace; they stack below 1024 or 1100 px. Panels collapse on the Workbench overview. Nothing docks into another place. |
| §12.1 Security | Isolated computation workers | With `QUANTA_WORKER=external`, research runs and lab jobs (simulations, risk reports, ingestion) run in the worker process, not the API. Research code runs in a sandboxed subprocess with CPU, memory and file limits and the network flag. Lab jobs run configuration, not user code, in worker threads. Container isolation waits on the pending container-runtime decision. |
| §12.1 Security | Secure credential storage | No store for data-source credentials. The REST adapter takes a URL only (`services/adapters.py:99-101`). |
| §12.1 Security | Audit logs | Model stage changes, experiment edits after the first result and dataset restores. No general audit log of lab writes or reads. |
| §12.2 Reliability | Backup and recovery procedures | A manual procedure. No script and no restore test. |
| §16 Educational integration | Practical modules attachable to courses | Exercises name prerequisite lessons and related courses. No course or lesson page links to them. |
| §16 Educational integration | Market Simulator ↔ trading, microstructure, execution courses | Metadata only. |
| §16 Educational integration | Research Workbench ↔ QIA, financial ML, econometrics | Metadata only. |
| §16 Educational integration | Risk ↔ portfolio theory, derivatives, QRM | Metadata only. |
| §16 Educational integration | Data Engineering ↔ data analysis, research, econometrics | Metadata only. |
| §16 Educational integration | Challenge Mode | Shown on the web with criteria the learner ticks. No automatic evaluation of a submission. |

## Deferred by a user decision (12)

Left out on purpose. Each waits on a decision recorded in [ADVANCED_LABS.md](ADVANCED_LABS.md), or on one still open.

| PRD section | Requirement | What is missing |
| --- | --- | --- |
| §5.3 Panels | Order entry | Decision 11 keeps batch runs with replay. The learner's orders are a script of timed submits, amends and cancels run with the simulation, not live entry. |
| §5.3 Panels | Simulation controls | Decision 11: play, pause, step and seek over a stored run, and a server re-run check. No live session to start, pause or reset. |
| §7.2B Stress testing | Global Financial Crisis | No real historical data. Historical scenarios are refused. |
| §7.2B Stress testing | European sovereign debt crisis | Same. |
| §7.2B Stress testing | COVID-19 shock | Same. |
| §7.2B Stress testing | 2022 inflation and rates | Same. |
| §7.2B Stress testing | Other validated periods | Same. |
| §7.5 Acceptance | Historical and hypothetical stress | Hypothetical is done. Historical waits on real data. |
| §9.3 Integration requirements | Shared authorization and project ownership | Per-owner ownership, no projects or roles. |
| §11.3 UX requirements | Desktop advanced multi-panel workflows | Desktop is read-only views only. |
| §12.1 Security | Role-based access control | Per-owner ownership, no roles. |
| §12.1 Security | Project-level resource ownership | Per-owner ownership, no projects. |

## Decisions still open

- **Licensed historical market data, and from which vendor.** Gates the historical stress scenarios, real point-in-time datasets and a credentials store for data sources.
- **A container runtime for lab jobs.** Gates rebuilding an old experiment's environment (rather than only recording it) and container isolation of research code.
