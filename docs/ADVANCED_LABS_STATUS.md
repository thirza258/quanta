# Advanced labs: requirement status

Date: 2026-12-11. Re-audited against `1572103` (main). The first audit was on `bcc5ee2` (2026-12-10); milestones since then updated their own rows, and this pass checked every row still marked Partial or Missing against code and tests.

Source of truth: `docs/ADVANCED_LABS_PRD.md`. Scope: §5.2–5.5, §6.2–6.5, §7.2–7.5, §8.2–8.5, §9.2–9.3, §11.2–11.3, §12, §14 critical invariants, §16 and §17.

## Method

- One row per PRD bullet. A row of a table inside the PRD counts as one bullet. The counts rely on this rule.
- Evidence is code or a test, found by grep and read. Documentation is never evidence, except for the §17 documentation row and the §12.2 backup row, where the document is the deliverable.
- Status:
  - **Done**: met as written.
  - **Partial**: a usable part exists. The note says what is missing.
  - **Missing**: nothing in code.
  - **Deferred by decision**: a recorded user decision covers it.
- Recorded user decisions, numbered as in [ADVANCED_LABS.md](ADVANCED_LABS.md#decisions):
  1. data is labelled synthetic first, with no real historical data source;
  2. Alembic owns schema migrations;
  3. a database-polled worker runs lab jobs;
  4. Optuna runs behind Quanta's own optimizer interface;
  5. the desktop has read-only views only;
  6. per-owner ownership, with no projects or roles;
  7. storage is a local capped volume;
  8. the Research Workbench is a hub page (`/workbench`);
  9. Gaussian-process optimisation and ML metrics use scikit-learn;
  10. the exchange model supports primary and midpoint pegs;
  11. simulations stay batch runs with replay: no live, interactive session.
- `docs/ADVANCED_LABS_GAP_ANALYSIS.md` was written before milestones M1–M13. This file replaces its verdicts.
- Tests run for this audit:
  - backend suite: 2256 passed, 7 skipped, at `1b53c0d` (no backend change since);
  - Vitest: 601 passed, and Chromium Playwright (labs, accessibility, responsive, visual, simulator): 170 passed, at `fd58f41`;
  - CI runs the engine, backend (SQLite and Postgres 17), frontend and a dependency audit on every push.

  Firefox, WebKit, the desktop client and Docker Compose were not run for this audit.
- Paths:
  - `api/`, `services/`, `domain/`, `db/`, `execution/` and `core/` are under `backend/quanta/`;
  - `engine/` is `backend/engine/`;
  - `models.py` is `backend/quanta/db/models.py`;
  - any other bare file name is unique in the repository;
  - each lab section names its own short paths.

## Summary

| Section | Done | Partial | Missing | Deferred | Rows |
| --- | --- | --- | --- | --- | --- |
| §5 Market Simulator | 88 | 1 | 0 | 2 | 91 |
| §6 Research Workbench | 116 | 2 | 0 | 0 | 118 |
| §7 Risk Lab | 102 | 0 | 0 | 6 | 108 |
| §8 Data Engineering | 113 | 3 | 0 | 0 | 116 |
| §9 Integration | 22 | 0 | 0 | 1 | 23 |
| §11 UI/UX | 11 | 2 | 0 | 1 | 14 |
| §12 Security, reliability, integrity | 24 | 2 | 0 | 2 | 28 |
| §14 Invariants | 14 | 0 | 0 | 0 | 14 |
| §16 Education | 9 | 0 | 0 | 0 | 9 |
| §17 Definition of Done | 15 | 0 | 0 | 0 | 15 |
| **Total** | **514** | **10** | **0** | **12** | **536** |

Findings of the first audit (`bcc5ee2`), and what became of them:

- The nav item "Research Workbench" (`/lab`) opened the older strategy sandbox. Fixed: `/workbench` is a hub, and `/lab` redirects to its Sandbox tab.
- The web "Reproduce" button called `/rerun` on current data. Fixed: it calls `/reproduce` on the pinned version, and the page can fork and cancel (`ExperimentDetail.tsx:187-237`).
- No page showed the 29 lab exercises. Fixed: `/labs/exercises`.
- The market-sim agents used only market, limit and IOC orders, and the web showed L2 only. Fixed: every order type, pegs, and an L3 view with queue positions.
- Ingested datasets could not reach the research or risk labs. Fixed: ingested stores get a universe (`test_a_store_run_and_a_risk_portfolio_read_ingested_data`).
- No CI ran the backend or frontend tests. Fixed: `.github/workflows/ci.yml`.

## §5 Market Simulator

Short paths: `marketsim/` is `backend/quanta/domain/marketsim/`. `WorkspacePage.tsx` and `model/book.ts` are under `frontend/src/features/marketsim/`. C++ tests are in `engine/tests/test_orderbook.cpp`; Python tests are in `backend/tests/`.

### §5.2A Multi-level order book

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Level 1: best bid/ask, spread, last | Done | `engine/src/orderbook.cpp:500` (`Book::top`); C++ test `views()` (`test_orderbook.cpp:209`) | Web ladder shows best levels and last (`WorkspacePage.tsx:944-1001`). |
| Level 2: aggregated depth | Done | `engine/src/orderbook.cpp:521` (`Book::depth`); web `WorkspacePage.tsx:515-518` | Stored simulations keep L2 snapshots. |
| Level 3: order-level visibility | Done | `marketsim/l3.py`; `WorkspacePage.tsx:573-583` (L3 panel); `test_the_l3_view_rebuilt_from_the_log_is_the_book_at_each_snapshot`; `test_the_l3_view_keeps_hidden_quantity_private`; `labs.spec.ts` ("a scripted user order rests in the book and shows in the L3 queue") | Rebuilt from the stored event log at the replay cursor; hidden quantity stays private. |
| Price-time and alternative priority | Done | `engine/src/orderbook.cpp:294-332`; `marketsim/config.py:190`; C++ tests `price_time()` (`test_orderbook.cpp:261`), `pro_rata()` (`:629`) | Pro-rata is the alternative. |
| Lifecycle: submit, amend, cancel, partial, full fill | Done | `engine/src/orderbook.cpp:128` submit, `:186` amend, `:215` cancel; C++ test `amend_and_cancel()` (`test_orderbook.cpp:460`) | Simulation agents submit and cancel only; none amends (`marketsim/agents.py:28-40`). |
| Queue position | Done | `test_l3_queue_positions_follow_price_time_priority`; `WorkspacePage.tsx:573-583` | Shown per order in the L3 queues and for the user's own orders. |
| Market depth visualisation | Done | `WorkspacePage.tsx:944` (`Ladder`); `model/book.ts:52` | Depth, imbalance. |
| Trade tape | Done | `api/routes/market_sim.py:61`; `WorkspacePage.tsx:1012` | Replayed to the cursor. |
| Market orders | Done | `engine/include/quanta_sim.h:134`; `marketsim/agents.py:375` | |
| Limit orders | Done | `engine/include/quanta_sim.h:135`; `marketsim/agents.py:186` | |
| Stop orders | Done | `marketsim/config.py:49-70` (`ORDER_TYPES`); `test_every_order_type_reaches_the_book_and_its_invariants_hold`; `test_stops_and_pegs_leave_when_continuous_trading_stops` | Agents and the scripted user participant submit every order type (market model 2). |
| Stop-limit orders | Done | `marketsim/config.py:49-70` (`ORDER_TYPES`); `test_every_order_type_reaches_the_book_and_its_invariants_hold`; `test_stops_and_pegs_leave_when_continuous_trading_stops` | Agents and the scripted user participant submit every order type (market model 2). |
| IOC | Done | `engine/include/quanta_sim.h:136`; `marketsim/agents.py:20`; `marketsim/simulation.py:382` | |
| FOK | Done | `marketsim/config.py:49-70` (`ORDER_TYPES`); `test_every_order_type_reaches_the_book_and_its_invariants_hold`; `test_stops_and_pegs_leave_when_continuous_trading_stops` | Agents and the scripted user participant submit every order type (market model 2). |
| Post-only | Done | `marketsim/config.py:49-70` (`ORDER_TYPES`); `test_every_order_type_reaches_the_book_and_its_invariants_hold`; `test_stops_and_pegs_leave_when_continuous_trading_stops` | Agents and the scripted user participant submit every order type (market model 2). |
| Hidden and iceberg | Done | `marketsim/config.py:49-70` (`ORDER_TYPES`); `test_every_order_type_reaches_the_book_and_its_invariants_hold`; `test_stops_and_pegs_leave_when_continuous_trading_stops` | Agents and the scripted user participant submit every order type (market model 2). |
| Pegged orders | Done | `marketsim/config.py:59-60`; `test_pegged_orders_keep_their_cap_never_display_and_reprice_deterministically`; `test_a_primary_peg_follows_the_reference_and_loses_priority_when_repriced` | Primary and midpoint pegs with an offset and limit cap, repriced in the C++ engine (decision 10). |

### §5.2B Matching engine

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Price-time priority | Done | `engine/src/orderbook.cpp:294`; C++ test `price_time()` (`test_orderbook.cpp:261`) | |
| Pro-rata allocation | Done | `engine/src/orderbook.cpp:310-332`; `test_pro_rata_differs_from_price_time_on_the_same_stream` | |
| Auction-based matching | Done | `engine/src/auction.cpp` (`qs_auction_uncross`), `marketsim/auction.py` (`uncross`, `reference_uncross`); `test_random_books_agree_with_the_literal_rules_and_leave_no_cross`, `test_the_engine_uncross_is_the_python_reference_on_random_books` | Uncross runs in C++; the Python version is the differential reference. |
| Configurable exchange-specific rules | Done | `marketsim/config.py:307-326` (`Market`, `self_trade_prevention`), `:352-436` (`EXCHANGE_PROFILES`, `apply_profile`); `engine/src/orderbook.cpp:292`, `:361`, `:386`; `marketsim/simulation.py:573`; `tests/test_orderbook.py:295`, `tests/test_market_sim_venue.py` | Tick, lot, matching, bands, breaker and fees are configurable. Self-trade prevention (cancel newest, oldest or both) runs in the C++ book, matched by the Python reference, and in call phases as orders arrive ([ORDER_BOOK.md](ORDER_BOOK.md#self-trade-prevention)). Four named profiles fill the venue fields; they are illustrative archetypes, not real venues' rules. |
| Deterministic processing | Done | `test_each_seed_gives_identical_tapes_and_analytics` (`backend/tests/test_market_sim.py:122`) | |
| Partial execution | Done | `engine/src/orderbook.cpp:356` (`fill`); Ledger checks `backend/tests/test_orderbook.py:326-331` | |
| Multiple simultaneous participants | Done | `marketsim/simulation.py`; `test_cash_and_inventory_reconcile_with_the_tape_for_every_participant` | |
| Order validation | Done | `engine/src/orderbook.cpp:99` (`validate_submit`); C++ test `rejections()` (`test_orderbook.cpp:153`) | |
| Tick-size and lot-size constraints | Done | `marketsim/config.py:188-189`; reasons `engine/include/quanta_sim.h:162-164` | |
| Trading-session rules | Done | `marketsim/config.py:217` (`Session`); `test_the_session_runs_pre_open_auction_continuous_closing_auction_closed` | |
| Execution reports | Done | `engine/include/quanta_sim.h:145-151`, `:218` (`qs_book_report`) | |
| Order rejection reasons | Done | `engine/include/quanta_sim.h:156-177`; `marketsim/config.py:32` (`Code`) | |
| Event replay | Done | `engine/src/orderbook.cpp:588-605`; `test_a_book_rebuilt_from_its_log_is_identical`; `POST /{id}/replay` `api/routes/market_sim.py:93` | |
| Matching in the C++ engine | Done | `engine/src/orderbook.cpp:273`, `engine/src/auction.cpp` | Continuous matching and the call-auction uncross are C++ (ABI 5); Python configures and orchestrates. `engine/tests/test_auction.cpp`; differential tests in `test_market_auction.py` and the pinned digests of `test_streaming_market.py`. |

### §5.2C Competing participants

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Market makers | Done | `marketsim/agents.py:162-221` | Symmetric and Avellaneda–Stoikov. |
| Execution agents: TWAP, VWAP, POV, IS | Done | `marketsim/agents.py:293-345`; `test_execution_agents_work_their_schedules` | |
| Quantitative agents | Partial | `marketsim/agents.py` (`Momentum`, `MeanReversion`, `Target`) | Momentum, mean reversion, and external signals through the `signal` agent (a schedule of target positions, or a registered model's positions). No statistical arbitrage: the simulator has one instrument. |
| Retail participants | Done | `marketsim/agents.py:408`; `marketsim/config.py:157` | |
| Starting capital | Done | `marketsim/config.py:68` | |
| Inventory limits | Done | `marketsim/config.py:69` | |
| Order submission frequency | Done | `marketsim/config.py:70-71` | Fixed or Poisson arrivals. |
| Risk tolerance | Done | `marketsim/config.py` (`AgentBase.max_loss`), `marketsim/agents.py` (`Agent.act`); `test_market_sim_signal.py` | Every kind: an optional loss limit as a fraction of capital; past it the agent cancels and only reduces its position. Plus the A–S `gamma` and IS `risk_aversion`. |
| Execution policies | Done | `marketsim/config.py:75` | Passive or aggressive. |
| Strategy parameters | Done | `marketsim/config.py:80-170` | |
| Information availability | Done | `marketsim/config.py:72`; `test_agents_see_only_the_past` | Trades, L1 or L2. |
| Reaction delays | Done | `marketsim/config.py:73-74` | Data and reaction delay. |
| Randomness seeds | Done | `marketsim/config.py:77`, `:261` | |
| Configurable and reproducible | Done | `test_a_stored_configuration_replays_bit_for_bit` | |

### §5.2D Market impact

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Temporary impact | Done | `marketsim/analytics.py:113`; `marketsim/config.py:137` | Measured per parent order; `eta` in the IS agent. |
| Permanent impact | Done | `marketsim/analytics.py:112` | |
| Bid-ask spread costs | Done | `marketsim/analytics.py:111` | |
| Slippage | Done | `marketsim/analytics.py:106` | Against arrival mid. |
| Depth consumption | Done | `engine/src/orderbook.cpp:273` (`run`); `marketsim/analytics.py:114` | Aggressors walk the book. |
| Participation-rate constraints | Done | `marketsim/config.py:125-128` (POV); `marketsim/analytics.py:112` | |
| Adverse selection | Done | `marketsim/microstructure.py:284` (`analyse`); `test_mark_outs_and_the_spread_decomposition_on_a_known_mid_path`; `test_effective_equals_realized_plus_impact_for_every_participant`; `microstructure.tsx:290` | Mark-outs at event horizons and the effective = realized + impact spread decomposition per participant. |
| Execution delay and latency | Done | `marketsim/config.py:73-74` | |
| Almgren–Chriss | Done | `marketsim/models.py:129-196`; `test_almgren_chriss_holdings_equal_the_closed_form` | |
| Square-root impact | Done | `marketsim/models.py:198-213`; `test_square_root_reference_curve` | Reference curve beside measured impact (`WorkspacePage.tsx:718`). |
| Order-flow imbalance | Done | `marketsim/microstructure.py:77` (`event_ofi`), `:135` (`ofi_bars`); `test_event_ofi_matches_the_hand_computed_contributions`; `test_the_regression_recovers_a_known_slope`; `microstructure.tsx:98` | Event OFI, OFI per bar regressed on the mid change, and the imbalance-to-next-move table. |
| Volume-sensitive impact | Done | `marketsim/models.py:198` | Square-root cost takes volume. |
| Liquidity-dependent cost | Done | `marketsim/liquidity.py`, `analytics.py` (`execution`, `market`) | The book walk of displayed depth: a parent order's sweep cost at arrival, saved vs sweep, size to depth, and the session's cost curve by size with coverage. Tests: `test_market_sim_liquidity.py`. |

### §5.2E Auctions and circuit breakers

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Opening auctions | Done | `marketsim/simulation.py:174` | |
| Closing auctions | Done | `marketsim/simulation.py:558-561` | |
| Call auctions | Done | `marketsim/config.py:207`; `test_on_demand_auctions_and_halts` | |
| Volatility interruptions | Done | `marketsim/simulation.py:375`; `test_a_trade_outside_the_dynamic_band_interrupts_into_a_volatility_auction` | |
| Trading halts | Done | `marketsim/simulation.py:571`; `test_on_demand_auctions_and_halts` | |
| Price limits | Done | `marketsim/simulation.py:344`; `test_static_price_bands_refuse_limit_orders_outside_them` | |
| Circuit breakers | Done | `marketsim/simulation.py:519`; `test_the_circuit_breaker_halts_once_then_reopens_by_auction` | |
| Session transitions | Done | `marketsim/simulation.py:532` (`_enter`) | |
| Compare continuous vs auction price discovery | Done | `marketsim/analytics.py` (`volume_by_venue`); `marketsim/pages/ComparePage.tsx` at `/simulator/markets/compare`; `model/compare.test.ts` | One run shows both venues; two runs compare side by side: market figures, each call auction, and the configuration differences. |

### §5.2F Market-maker inventory

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Inventory exposure | Done | `marketsim/agents.py:174-177` | |
| Reservation price | Done | `marketsim/models.py:31` | |
| Bid/ask skew | Done | `marketsim/models.py:43-69` | Quotes skew around the reservation price. |
| Inventory penalties | Done | `marketsim/models.py:33` | `gamma` term. |
| Spread optimisation | Done | `marketsim/models.py:36`; `test_reservation_price_and_spread_equal_the_closed_form` | |
| Inventory risk limits | Done | `marketsim/agents.py:174-177`; `marketsim/config.py:69` | |
| Mark-to-market P&L | Done | `marketsim/simulation.py:726-741` | |
| Avellaneda–Stoikov | Done | `marketsim/agents.py:199`; `test_the_avellaneda_stoikov_agent_quotes_the_closed_form` | |

### §5.3 Panels

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Price chart | Done | `WorkspacePage.tsx:540` (mid and trades), `:564` (`Candles`); `components/charts.tsx` (`CandleChart` overlays); `model/indicators.ts` | Mid line with trades; OHLC candles with volume from the tape; SMA, EMA, Bollinger and session VWAP overlays, each using only its bar and earlier ones. Tests: `indicators.test.ts`; e2e "a scripted user order rests in the book and shows in the L3 queue". |
| Order book | Done | `WorkspacePage.tsx:555` (L2), `:573` (L3 queues) | L2 depth and L3 individual orders. |
| Trade tape | Done | `WorkspacePage.tsx:521-524` | |
| Order entry | Deferred by decision | `marketsim/config.py:394` (`UserParticipant`); `test_the_scripted_user_submits_amends_and_cancels`; `test_the_scripted_user_is_refused_by_tick_lot_band_and_session_rules` | Decision 11 keeps batch runs with replay. The learner's orders are a script of timed submits, amends and cancels run with the simulation, not live entry. |
| Participant monitor | Done | `WorkspacePage.tsx:527`, `:601` | |
| Portfolio panel | Done | `WorkspacePage.tsx:586` (Your orders), `:612` (Participants), `:663`, `:675`; `test_fees_reconcile_cash_and_inventory_with_the_tape` | Cash, inventory, P&L and fees for every participant, including the scripted user. |
| Execution analytics | Done | `WorkspacePage.tsx:661` | Slippage, fill rate, impact. |
| Simulation controls | Deferred by decision | `WorkspacePage.tsx:403-490` (replay controls); `test_a_stored_configuration_replays_bit_for_bit` | Decision 11: play, pause, step and seek over a stored run, and a server re-run check. No live session to start, pause or reset. |

### §5.5 Acceptance

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| L1, L2, L3 structures correct | Done | C++ test `views()` (`test_orderbook.cpp:209`); `test_the_engine_and_the_reference_agree_after_every_event`; `test_the_l3_view_rebuilt_from_the_log_is_the_book_at_each_snapshot` |  |
| Deterministic unit and integration tests | Done | `engine/tests/test_orderbook.cpp`; `backend/tests/test_market_sim.py:122` | |
| Partial fills and cancellations | Done | C++ test `amend_and_cancel()` (`test_orderbook.cpp:460`); Ledger `backend/tests/test_orderbook.py:287-332` | |
| Multiple participants in one simulation | Done | `test_cash_and_inventory_reconcile_with_the_tape_for_every_participant` | |
| Auction and circuit-breaker rules configurable | Done | `marketsim/config.py:193-224` | |
| Execution reports include slippage and costs | Done | `marketsim/config.py:278` (`Fees`); `test_every_report_is_labelled_simulated_and_decomposes_cost`; `test_fees_reconcile_cash_and_inventory_with_the_tape` | Slippage, spread, impact, and maker/taker fees per fill and per order. |
| State saved and replayed | Done | `test_a_stored_configuration_replays_bit_for_bit`; `test_the_api_runs_stores_pages_and_replays_a_simulation` | |
| Python vs C++ differential tests | Done | `test_the_engine_and_the_reference_agree_after_every_event` (`backend/tests/test_orderbook.py:241`) | Independent Python oracle `backend/tests/reference/orderbook.py`. |

## §6 Research Workbench

Short paths: `gp.py`, `optimizers.py`, `space.py`, `study.py` are in `backend/quanta/domain/research/hpo/`. `nested.py`, `validation.py`, `diagnostics.py`, `pipeline.py`, `provenance.py`, `spec.py` are in `backend/quanta/domain/research/`. `experiments.py`, `studies.py`, `comparison.py`, `model_registry.py`, `artifacts.py`, `jobs.py` are in `backend/quanta/services/`. `test_optimization.py`, `test_nested_validation.py`, `test_model_registry.py`, `test_reproduce.py`, `test_lineage.py` are in `backend/tests/`. Components are in `frontend/src/features/research/components/experiment/`.

### §6.2A Hyperparameter optimization

Optuna 5.1 runs behind Quanta's `Optimizer` interface (`optimizers.py:46`), per decision 4.

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Grid search | Done | `optimizers.py:74`; `test_a_grid_study_reproduces_the_registry_grid_selection` | In-house. |
| Random search | Done | `optimizers.py:92` | In-house, seeded. |
| Bayesian optimization | Done | `optimizers.py:218` (TPE); `optimizers.py:230`, `:314` and `gp.py:285` (GP, labs M15A) | TPE, and a Gaussian process on scikit-learn (user decision 2026-12-10). |
| TPE | Done | `optimizers.py:207-211`; `test_tpe_learns_beyond_random_search_on_a_smooth_objective` | |
| Successive halving | Done | `optimizers.py:113`; `test_optimization.py:395` | |
| Hyperband | Done | `optimizers.py:212-220`; `test_optimization.py:408` | |
| Continuous parameters | Done | `space.py:90` | |
| Integer ranges | Done | `space.py:90`, `:124-132` | |
| Categorical choices | Done | `space.py:102-111`; `test_the_prd_example_search_space_parses` | The default guided runtime refuses string choices (`studies.py:102-113`), so the PRD example cannot run there. |
| Conditional parameters | Done | `space.py:65`, `:242`; `test_optimization.py:441` | |
| Log search spaces | Done | `space.py:94`, `:131-137` | |
| Custom parameter constraints | Done | `space.py:343`; `test_parameter_constraints_are_enforced` | Parsed AST, never `eval`. |
| Record: search algorithm | Done | `study.py:627-629` | With optimizer engine and version. |
| Record: parameter space | Done | `study.py:636`; `studies.py:99` | |
| Record: evaluation metric | Done | `study.py:630-635` | |
| Record: dataset version | Done | `experiments.py:1479-1491` | |
| Record: trial configurations | Done | `backend/quanta/db/models.py:166` (`ResearchTrial`) | |
| Record: execution duration | Done | `models.py:125`, `:199` | Run and per trial. |
| Record: objective values | Done | `models.py:191-192` | Final and intermediate. |
| Record: failed trials | Done | `study.py:655`; `test_optimization.py:376`, `:770` | |
| Record: random seed | Done | `study.py:639`; `models.py:198` | |
| Record: resource consumption | Done | `study.py:546-555`; `backend/quanta/execution/control.py:146` | Wall, CPU, sandbox CPU per trial; peak RSS per job. |

### §6.2B Nested walk-forward validation

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Expanding window | Done | `validation.py:113`; `spec.py:166` | Called "anchored". |
| Rolling window | Done | `validation.py:107-115` | |
| Nested walk-forward optimization | Done | `nested.py:136`; `pipeline.py:132` | Inner loop searches the grid (≤ 60 configs). A study in nested mode uses one outer test window, not a search per fold (`study.py:252-279`). |
| Train/validation/test separation | Done | `nested.py:48`, `:65`; `study.py:222`, `:609` | |
| Embargo periods | Done | `nested.py:65-74`; `spec.py:168` | |
| Purging overlapping labels | Done | `nested.py:65`; `test_nested_validation.py:200` | |
| Time-aware cross-validation | Done | `validation.py:107`; `nested.py:86` | |
| Multiple-testing diagnostics | Done | `diagnostics.py:55` (DSR), `:99` (PBO); `test_the_deflated_sharpe_and_pbo_are_computed_over_the_study_trials`; `test_failed_trials_count_toward_n_and_repeated_configurations_once` | Grid runs and studies. Skipped with a stated reason when there are too few trials (`test_diagnostics_are_skipped_with_a_reason_when_trials_are_too_few`). |
| No information leakage | Done | `test_selection_never_reads_the_test_window`; `test_perturbing_outer_test_bars_never_changes_an_inner_selection` | |
| Outer loop out-of-sample evaluation | Done | `nested.py:77`, `:176` | |
| Inner loop excludes the outer test window | Done | `nested.py:165-172`; `test_nested_validation.py:375` | |
| Final aggregate and stability | Done | `nested.py:237-255` | |

### §6.2C Bayesian optimization

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Gaussian process | Done | `gp.py:214` (Matern 5/2 with ARD plus white noise), `:285` (the sampler); `study.py:85`, `:200`; `test_gaussian_process.py:148` (`test_each_acquisition_beats_random_search_on_a_smooth_objective`), `test_study_recovery.py` (`gp` resumes byte-identically) | Labs M15A: scikit-learn 1.10, not PyTorch. One objective (`gp` with `objectives` gets 422). |
| TPE | Done | `optimizers.py:210` | |
| Acquisition functions | Done | `study.py:200-221`, `:257`; `OptimizationSection.tsx:311`, `:610`; `test_gaussian_process.py:93` | `acquisition`: `ei`, `ucb` or `pi`, with `xi` or `kappa`; frozen and shown on the study. |
| Expected Improvement | Done | `gp.py:108`; `test_expected_improvement_matches_hand_computed_values` | Jones, Schonlau and Welch (1998); `xi` in standard deviations. |
| Upper Confidence Bound | Done | `gp.py:127`; `test_upper_confidence_bound_matches_hand_computed_values` | Srinivas et al. (2010), with a constant `kappa`. |
| Probability of Improvement | Done | `gp.py:118`; `test_probability_of_improvement_matches_hand_computed_values` | Kushner (1964). |
| Multi-objective | Done | `test_nsga2_searches_two_objectives_reproducibly_and_its_front_is_non_dominated`; `test_a_multi_objective_study_stores_its_front_tested_once_each`; `test_a_multi_objective_study_through_the_api_and_its_registration` | NSGA-II over two objectives; the non-dominated front is stored and each member tested out of sample once. |
| Parallel trials | Done | `studies.py:180-181`; `study.py:152`; `test_optimization.py:359` | `parallelism` is API only. |
| Early stopping | Done | `optimizers.py:113`, `:271`; `test_optimization.py:395`, `:408` | Successive halving and Hyperband prune. TPE does not. |
| Search-space visualisation | Done | `OptimizationSection.tsx:1122` (`ParameterPlots`), best-so-far and importance | Objective by parameter value for every searched parameter, best objective after each trial, and parameter importance. The earlier note predated `ParameterPlots` (`2e31459`). |
| Objectives list | Done | `test_the_new_objectives_measure_a_window_as_the_comparison_does`; `test_tpe_gp_and_nsga2_studies_search_the_new_objectives`; `test_costs_per_traded_notional_cannot_rank_trials_but_costs_per_year_can` | Sharpe, Sortino, drawdown, turnover, cost-adjusted CAGR, prediction (directional) error and transaction costs in bps of equity per year. |
| Constraints against unrealistic results | Done | `study.py:96`; `test_optimization.py:488`; `OptimizationSection.tsx:229` | Infeasible trials are never best. |

### §6.2D Experiment lineage and comparison

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Unique experiment ID | Done | `models.py:72` | |
| Parent experiment ID | Done | `models.py:84`; `experiments.py:388`; `test_reproduce.py:382` | Fork is API only. No fork button. |
| Strategy version | Done | `models.py:317`; `experiments.py:756-761` | |
| Dataset version | Done | `experiments.py:1484-1487` | Normal runs read current data and record its version. |
| Code revision | Done | `provenance.py:82`; `experiments.py:1477` | Empty under Compose unless `QUANTA_GIT_COMMIT` is set. |
| Model configuration | Done | `spec.py:107` | |
| Feature configuration | Done | `features.py:59`, `:156`; `spec.py:221`; `contracts/ids.py` `configuration`; `test_features.py` | Declared feature columns (sma, ema, momentum, volatility, z-score, RSI, lag on close, volume or returns), causal, in `config_sha256` when set. Declared through the API; the composer keeps a declared list but has no editor for new ones. |
| Execution configuration | Done | `spec.py:154` | |
| Evaluation configuration | Done | `spec.py:182` | |
| Random seed | Done | `experiments.py:1502` | |
| Environment metadata | Done | `experiments.py:1475`; `provenance.py:66`, `:137` | |
| Start and completion timestamps | Done | `models.py:122-123` | |
| Output artifact references | Done | `test_the_run_detail_returns_its_output_artifact_references`; `research/artifacts` routes (`api/routes/artifacts.py:42`) | The run detail returns its artifacts; the Artifact Explorer lists and downloads them. |
| Compare: return | Done | `comparison.py:40-47` | |
| Compare: risk | Done | `comparison.py:48-57` | |
| Compare: drawdown | Done | `test_drawdown_duration_and_recovery_match_hand_computed_values`; `test_the_comparison_shows_drawdown_duration_costs_and_ml_with_their_reasons` | Maximum drawdown, duration and recovery; an unrecovered drawdown counts its bars underwater. |
| Compare: trading | Done | `comparison.py:59-69` | |
| Compare: execution | Done | `test_costs_paid_match_hand_computed_commission_and_slippage`; `test_a_linked_simulation_gives_realized_slippage_and_fill_ratio` | Costs paid, and realized slippage and fill ratio from a linked market simulation. |
| Compare: ML | Done | `test_auc_ranks_a_continuous_score`; `test_auc_and_calibration_are_not_applicable_to_long_cash_signals`; `labs.spec.ts` ("the workbench compares runs of two experiments with their prediction metrics…") | Accuracy, precision, recall, F1, AUC and calibration in and out of sample, each marked not applicable with its reason where a signal has no score. |
| Compare: robustness | Done | `comparison.py:154-163` | None for studies. |
| Two or more experiments | Done | `backend/quanta/api/routes/experiments.py:177`; `comparison.py:207` | 2 to 8. |
| Strategy versions | Done | `test_runs_offered_for_comparison_can_be_compared_across_experiments`; `/workbench/comparisons` | The Workbench comparison picks any runs, of any experiment or strategy version. |
| Model versions | Done | `model_registry.py:1057`; `test_model_registry.py:507` | |
| Dataset versions | Done | `comparison.py:184-190`; `workbench/ComparisonsPanel.tsx:138-141` | The Workbench comparison shows each run's dataset version and its synthetic or unverified label, so runs on different versions compare side by side. |
| Execution assumptions | Done | `comparison.py:120-121`, `:193` | |
| In-sample vs out-of-sample | Done | `comparison.py:32-37`, `:95` | |

### §6.2E Model registry

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Development | Done | `model_registry.py:788`, `:801` | |
| Validation | Done | `model_registry.py:74-77`, `:550` | Frozen report at registration. |
| Approved | Done | `test_the_gate_passes_a_version_within_every_threshold`; `test_each_threshold_refuses_with_its_own_reason`; `test_approval_records_its_thresholds_and_an_earlier_approval_stands` | OOS bars, look-ahead, and configurable risk thresholds (max drawdown 25%, DSR ≥ 0.95, PBO ≤ 0.2 by default), recorded with the approval. |
| Staging | Done | `services/model_signals.py`; `POST /api/v1/simulator/markets/signal-agent`; `test_market_sim_signal.py` | A Staging or Production-ready version runs in the market simulator as a `signal` agent replaying its positions; other stages are refused (409). Still no live deployment (PRD §4.2). |
| Production-ready | Done | `model_registry.py:79-83` | A label by design; PRD §4.2 excludes deployment. |
| Archived | Done | `model_registry.py:82` | |
| Store: artifacts | Done | `models.py:268`; `model_registry.py:782-789` | References only; rules have no binary. |
| Store: architecture | Done | `model_registry.py:677-685` | |
| Store: feature schema | Done | `model_registry.py:462` (`signature_view`) | New versions store their features with the SMA window; earlier versions show inferred features, marked as inferred. |
| Store: training configuration | Done | `model_registry.py:676-685` | |
| Store: evaluation reports | Done | `model_registry.py:701-702`; `artifacts.py:190` | |
| Store: dataset references | Done | `models.py:260`; `model_registry.py:653-661` | |
| Store: code revision | Done | `model_registry.py:691-694` | |
| Store: dependencies | Done | `model_registry.py:1007-1008`; `provenance.py:232` (`packages`); `test_a_run_records_hardware_and_packages_beside_the_environment` | The lockfile digest, Python and NumPy versions, and since item 13 the installed packages as `name==version` with their digest, copied from the training run. Versions registered from runs stored before item 13 show none. |
| Store: signatures | Done | `model_registry.py:686-690` | |
| Store: version history | Done | `models.py:273`; `backend/quanta/api/routes/model_registry.py:101` | Audited, immutable. |
| Rollback | Done | `model_registry.py:982`; `test_model_registry.py:385` | |
| Side-by-side evaluation | Done | `model_registry.py:1057`; route `/models/:modelId/compare` | |

### §6.2F Reproducible environments

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Python version | Done | `provenance.py:68` | |
| Dependency lockfile | Done | `backend/requirements.lock`; `provenance.py:148`; `test_lineage.py:261` | Digest only. Not shown in the UI. |
| Container image | Done | `backend/Dockerfile:42-45`; `scripts/build-images.sh`; `tests/test_build_images.py`; `test_the_environment_reads_the_image_and_commit_variables` | The image records `QUANTA_IMAGE` and `QUANTA_GIT_COMMIT`. The build script passes the checkout's commit and tags the image with it, refuses uncommitted changes, and marks an allowed dirty build `-dirty`. A plain `docker compose build` still records no commit. |
| Native engine version | Done | `provenance.py:120-133`, `:149-150` | ABI and library SHA. |
| Hardware metadata | Done | `provenance.py:217` (`hardware`); `test_a_run_records_hardware_and_packages_beside_the_environment`; `test_the_current_environment_reports_hardware_and_packages`; `reproducibility.test.ts` | OS, architecture, logical CPUs, CPU model, physical memory and a container memory limit, recorded beside the environment snapshot and compared on the Reproducibility Report. |
| Random seeds | Done | `experiments.py:1502` | |
| Dataset checksums | Done | `experiments.py:1486-1487` | |
| Configuration snapshot | Done | `experiments.py:753-764`, `:1501` | |
| Git commit | Done | `provenance.py:82` | Empty under Compose by default. |
| Recreate without latest dependencies | Partial | `experiments.py:874`; `provenance.py:156` | Reproduce pins the data only and reports environment drift. |

### §6.3 Pages

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Research Overview | Done | `workbench/OverviewPanel.tsx`; `test_the_overview_counts_every_experiment_and_lists_the_newest_runs` | `/workbench`: counts of experiments, runs, studies, walk-forward results, models and artifacts, and the newest runs. |
| Experiment Explorer | Done | `App.tsx:100`, `:104`; `ResearchHome.tsx:73` | |
| Experiment Configuration | Done | `App.tsx:101` (`NewExperiment`) | |
| Hyperparameter Optimization | Done | `/workbench/studies` (`StudiesPanel.tsx`); `OptimizationSection.tsx:471`, `:512` | A Workbench tab across experiments; studies start from the experiment page. The form sets parallelism, wall time, retries, GP settings, halving rate and first rung (halving, Hyperband) and the cost multiplier (cost-adjusted return). |
| Walk-Forward Validation | Done | `/workbench/walk-forward` (`WalkForwardPanel.tsx`); `test_walk_forward_lists_completed_runs_with_their_out_of_sample_aggregate` | A Workbench tab across experiments. |
| Experiment Comparison | Done | `App.tsx:102` | |
| Model Registry | Done | `App.tsx:107-110` | |
| Artifact Explorer | Done | `/research/artifacts` (`ArtifactExplorer.tsx`); `api/routes/artifacts.py`; `test_artifact_explorer.py` | Lists every output with its SHA-256 and provenance; downloads verify against the SHA-256. |
| Reproducibility Report | Done | `/research/runs/:runId/report` (`ReproducibilityReport.tsx`) | One page per completed run. |

### §6.5 Acceptance

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Multiple optimization algorithms | Done | `study.py:85` | Seven, GP included (labs M15A). |
| Nested WFV without leakage | Done | `test_nested_validation.py:333`, `:375`; `test_optimization.py:604` | |
| Complete lineage metadata | Done | §6.2D; `test_the_run_detail_returns_its_output_artifact_references`; `contracts/ids.py`; `scripts/build-images.sh` | Artifact references are served; runs carry stable configuration (features included) and environment IDs. Images built with the build script record their commit; a checkout records `git rev-parse HEAD`. |
| Compare across versions | Done | `comparison.py:207`; `test_runs_offered_for_comparison_can_be_compared_across_experiments`; `/workbench/comparisons`; `ModelCompare.tsx` | Runs of any experiment or strategy version, and model versions side by side. |
| Models registered and versioned | Done | `model_registry.py:805`, `:841`; `test_model_registry.py:139` | |
| Environments reconstructed | Partial | `provenance.py:137` | Recorded, not rebuildable. Rebuilding needs a container runtime: a user decision is pending. |
| Failed and interrupted trials recoverable | Done | `test_a_failed_trial_is_retried_once_by_default_and_recovers`; `test_a_study_whose_lease_expires_resumes_from_its_stored_trials`; `test_a_released_study_reruns_its_cancelled_trials_on_resume`; `test_a_resumed_study_replays_its_stored_trials_and_matches_a_fresh_run` | Failed trials retry up to a cap; an interrupted study resumes from its stored trials and matches a fresh run. |
| Resource limits and cancellation | Done | `study.py:147-148`; `studies.py:55-56`; `jobs.py:44`; `test_optimization.py:510`, `:525` | No cancel button in the web UI. |
| Integrates with the Research Registry | Done | `studies.py:114-116`; `test_optimization.py:693` | A study is a `ResearchRun` of kind `study`. |

## §7 Risk Lab

Short paths: `performance.py`, `tail.py`, `portfolio.py`, `montecarlo.py`, `scenarios.py`, `factors.py`, `liquidity.py`, `counterparty.py`, `report.py` are in `backend/quanta/domain/risk/`. `econometrics.py` is `backend/quanta/domain/econometrics.py`. Pages are in `frontend/src/features/risk/pages/`. Tests are in `backend/tests/test_risk_lab.py` and `test_risk_lab_m12.py`.

### §7.2A Portfolio analytics

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Return: expected, CAGR, total | Done | `performance.py:77-80` | CAGR and total return are tested only against the function they call (`test_performance_reuses_analytics_summarize`). |
| Volatility: std dev, downside deviation | Done | `performance.py:81-82` | |
| Sharpe, Sortino, Calmar | Done | `performance.py:83-85` | No independent check. |
| Max drawdown, recovery time | Done | `performance.py:25`; `test_drawdown_and_recovery_by_hand` | |
| VaR, ES | Done | `tail.py:70`, `:110`, `:120`, `:159`; `test_normal_var_and_es_match_scipy` | Historical, normal, Cornish-Fisher, Student t, Monte Carlo. |
| Gross, net exposure, leverage | Done | `portfolio.py:263`, `:280-284`; `test_weights_and_exposures_reconcile_by_hand` | |
| Concentration: asset, sector, industry, factor | Done | `portfolio.py:77`, `:218`; `test_risk_dcc.py:116`; factor HHI in the factor section | HHI and effective number by position, asset class, sector, industry and currency; factor concentration in the factor section. `industry` is stored only when given, so old portfolio digests hold. |
| Days to liquidate, liquidity-adjusted loss | Done | `liquidity.py:134`, `:425` | |
| Portfolio and asset level | Done | `report.py:153`, `:189`, `:241`; `factors.py:292`; `scenarios.py:236` | |

### §7.2B Stress testing

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Global Financial Crisis | Deferred by decision | `scenarios.py:49`, `:170`; `test_a_historical_scenario_is_refused_by_the_api` | No real historical data. Historical scenarios are refused. |
| European sovereign debt crisis | Deferred by decision | `scenarios.py:170` | Same. |
| COVID-19 shock | Deferred by decision | `scenarios.py:170` | Same. |
| 2022 inflation and rates | Deferred by decision | `scenarios.py:170` | Same. |
| Other validated periods | Deferred by decision | `scenarios.py:170` | Same. |
| Equity decline | Done | `scenarios.py:337`, `:223` | Beta × shock. |
| Volatility expansion | Done | `scenarios.py:342`, `:298`; `test_volatility_and_correlation_shocks_feed_only_the_stressed_var` | Stressed VaR only; no options to reprice. |
| Interest-rate shock | Done | `scenarios.py:347` | Parallel shift only. |
| Credit spread widening | Done | `scenarios.py:352` | |
| Currency depreciation | Done | `scenarios.py:357` | |
| Liquidity deterioration | Done | `scenarios.py:362`; `liquidity.py:438` | Needs a liquidity section in the report. |
| Commodity shock | Done | `scenarios.py:368` | |
| Correlation breakdown | Done | `scenarios.py:373`, `:287` | One correlation for all pairs, stressed VaR only. |
| Custom scenarios, several shocks at once | Done | `scenarios.py:84`, `:137`; `StressPage.tsx:139`; `test_scenario_pnl_matches_hand_computed_sensitivities` | |
| Each scenario records the 7 fields | Done | `scenarios.py:175`, `:277`, `:281`; `report.py:300-316` | Assumptions, factors, source, methodology, valuation, losses, limitations. |

### §7.2C Monte Carlo

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Multivariate normal | Done | `montecarlo.py:144`; `test_monte_carlo_normal_agrees_with_the_parametric_normal` | |
| Historical bootstrap | Done | `montecarlo.py:150`; `test_the_bootstrap_draws_only_historical_rows` | |
| Block bootstrap | Done | `montecarlo.py:134`; `test_the_block_bootstrap_draws_consecutive_rows` | Block length is API only. |
| Multivariate Student t | Done | `montecarlo.py:146`; `test_the_student_t_model_keeps_the_sample_covariance` | |
| GARCH | Done | `risk/montecarlo.py:64` (`FITTED_MODELS`); `test_garch_recovers_known_parameters`; `test_garch_respects_the_stationarity_constraint`; `labs.spec.ts` ("the risk lab fits a GARCH Monte Carlo…") | Fitted to the portfolio's history; the fit is recorded in the report's methodology. |
| Regime switching | Done | `risk/montecarlo.py:64` (`FITTED_MODELS`); `test_regime_switching_recovers_known_parameters`; `test_regime_paths_follow_the_transition_matrix` | Fitted to the portfolio's history; the fit is recorded in the report's methodology. |
| Stochastic correlation | Done | `mcmodels.py:415`, `:455`; `test_risk_dcc.py:41-101` | DCC-GARCH (`dcc_garch`, Engle 2002): each path carries its own Q_t, so the simulated correlation changes along the path. Parameter recovery from a simulated DCC process; correlation override sets the long-run target. |
| Copulas | Done | `risk/montecarlo.py:64` (`FITTED_MODELS`); `test_copula_kendalls_tau_is_two_over_pi_arcsin_rho`; `test_t_copula_recovers_its_degrees_of_freedom_and_correlation` | Fitted to the portfolio's history; the fit is recorded in the report's methodology. |
| Jump diffusion | Done | `risk/montecarlo.py:64` (`FITTED_MODELS`); `test_jump_diffusion_matches_its_closed_form_moments`; `test_the_threshold_estimator_recovers_known_jumps` | Fitted to the portfolio's history; the fit is recorded in the report's methodology. |
| Return distributions | Done | `montecarlo.py:251`; `MonteCarloPage.tsx:105` | |
| Loss probability | Done | `montecarlo.py:245` | |
| VaR and ES | Done | `montecarlo.py:176` | |
| Drawdown distributions | Done | `montecarlo.py:254` | Mean and quantiles; no histogram. |
| Probability of breaching limits | Done | `montecarlo.py:258`; `report.py:75` | Loss and drawdown limits. |
| Confidence intervals | Done | `montecarlo.py:215` | Bootstrap intervals on VaR and ES. |
| Number of simulations | Done | `montecarlo.py:61` | 100 to 20 000. |
| Time horizon | Done | `report.py:90` | |
| Sampling method | Done | `montecarlo.py:60`; `frontend/src/features/risk/components/ReportComposer.tsx` | |
| Correlation assumptions | Done | `montecarlo.py:67` (`CORRELATED_MODELS`); `ReportComposer.tsx:160`; `test_the_correlation_override_reaches_the_advanced_models`; `test_the_correlation_setting_is_validated_and_stated` | Historical correlation or an equicorrelation override for every covariance-based model, set in the report form, validated and stated in the report. |
| Random seed | Done | `report.py:97`; `test_every_monte_carlo_model_is_reproducible_for_a_seed` | |
| Confidence level | Done | `report.py:87` | |

### §7.2D Factors

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Market beta | Done | `factors.py:50` | Synthetic factor series (decision 1). |
| Size | Done | `factors.py:51` | Synthetic. |
| Value | Done | `factors.py:52` | Synthetic. |
| Momentum | Done | `factors.py:53` | Synthetic. |
| Quality | Done | `factors.py:54` | Synthetic. |
| Low volatility | Done | `factors.py:55` | Synthetic. |
| Profitability | Done | `factors.py:56` | Synthetic. |
| Investment | Done | `factors.py:57` | Synthetic. |
| Custom factors | Done | `factors.py:109`, `:121`; `test_custom_factors_are_used_and_checked` | API only. The UI sends `factors: {}`. |
| Factor exposure | Done | `factors.py:269`; `test_planted_exposures_are_recovered_from_the_synthetic_factors` | OLS, Newey-West errors. |
| Contribution to risk | Done | `econometrics.py:213`; `test_factor_contributions_sum_to_the_total_variance_and_volatility` | |
| Return attribution | Done | `factors.py:282`; `test_position_exposures_reconcile_and_attribution_rebuilds_the_returns` | |
| Factor covariance | Done | `econometrics.py:195` | In the JSON. Not shown on `FactorsPage`. |
| Residual risk | Done | `econometrics.py:214` | |
| Rolling exposure | Done | `factors.py:168`; `test_rolling_exposures_match_a_direct_regression_on_the_last_window` | |
| Factor concentration | Done | `econometrics.py:222`; `FactorsPage.tsx:72` | |
| Estimated vs realized kept apart | Done | `factors.py:269-282`; `FactorsPage.tsx:124`, `:154` | |

### §7.2E Liquidity-adjusted VaR

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Bid-ask spread | Done | `liquidity.py:104`, `:149` | Bangia spread cost. |
| Market depth | Done | `liquidity.py:76`, `:169`; `test_a_book_snapshot_replaces_the_parametric_cost_and_falls_back_when_shallow` | API only: owner pastes a book snapshot. |
| Average daily volume | Done | `liquidity.py:103` | |
| Participation-rate constraints | Done | `liquidity.py:119`, `:454` | |
| Expected liquidation duration | Done | `liquidity.py:134`, `:202` | |
| Market impact | Done | `liquidity.py:141`; `test_days_to_liquidate_and_square_root_impact_match_their_formulas` | Uncalibrated coefficient. |
| Transaction costs | Done | `liquidity.py:162`, `:485`; `test_risk_dcc.py:105` | Half-spread, square-root impact and an optional `commission_bps` on |MV| per assessed position. Unset commission is left out of the stored configuration. |
| Liquidity deterioration scenarios | Done | `liquidity.py:438`; `test_liquidity_deterioration_through_the_scenario_constraints` | |
| Conventional VaR | Done | `report.py:401`; `liquidity.py:490` | |
| Liquidity-adjusted VaR | Done | `liquidity.py:384`; `test_bangia_lvar_on_a_small_portfolio_by_hand` | |
| Expected liquidation cost | Done | `liquidity.py:355` | |
| Time to liquidate | Done | `liquidity.py:134`, `:357` | |
| Liquidation-adjusted loss | Done | `liquidity.py:425`; `test_liquidation_period_var_by_hand` | |
| Use Market Simulator order-book data | Done | `test_lvar_takes_depth_and_spreads_from_a_stored_simulation`; `test_a_simulated_book_needs_volume_and_an_owned_simulation` | A report can take depth and spreads from one of the owner's stored simulations. |

### §7.2F Counterparty

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Counterparty identification | Done | `counterparty.py:75` | |
| Exposure by counterparty | Done | `counterparty.py:423-430` | |
| Current exposure | Done | `counterparty.py:223`; `test_netting_and_collateral_reduce_exposure_by_hand` | |
| Potential future exposure | Done | `counterparty.py:284` | |
| Netting sets | Done | `counterparty.py:106` | |
| Collateral assumptions | Done | `counterparty.py:96`, `:207`; `test_collateral_with_a_margin_lag_in_the_simulation_by_hand` | One-way CSA terms. |
| Wrong-way risk scenarios | Done | `counterparty.py:124`; `test_wrong_way_scenario_and_concentration` | A scenario bound, not a dependence model. |
| Counterparty concentration | Done | `counterparty.py:472` | |
| CVA | Done | `counterparty.py:252`; `test_cva_matches_the_hand_summed_formula_over_three_periods` | Unilateral, flat hazard. |
| FVA | Done | `test_fva_matches_a_hand_computed_case`; `test_expected_negative_exposure_matches_its_closed_form`; `test_fva_reaches_the_report_and_its_headline` | A simplified FVA from expected positive and negative exposure and a funding spread, shown beside CVA and labelled educational. |
| PFE profiles | Done | `counterparty.py:365` | |
| EE | Done | `counterparty.py:289`; `test_expected_exposure_matches_its_closed_form` | |
| EPE | Done | `counterparty.py:360` | |
| Educational vs production labelled | Done | `counterparty.py:52`, `:456` | |

### §7.2G Unified scenario engine

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| One engine, defined units and dependencies | Done | `scenarios.py:84`, `:378`; `report.py:497`; `counterparty.py:630`, `:709`; `test_risk_dcc.py:174-210` | One scenario drives repricing, stressed VaR, liquidity, the Monte Carlo (volatility scaling, correlation override, instant shock) and the counterparty section (spreads, volatility, factor correlation, discount rate). Units are fixed per shock; dependencies are recorded and, by stated rule, never derived. Several conditions are evaluated as several reports and compared. |

### §7.3 Panels

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Portfolio overview | Done | `PortfolioPage.tsx:469`, `:510`, `:602` | |
| Risk summary | Done | `SummaryPage.tsx:53`, `:133` | |
| Factor analysis | Done | `FactorsPage.tsx:85`, `:124`, `:154` | No covariance view. |
| Stress testing | Done | `StressPage.tsx:139`, `:371`, `:432`, `:463` | |
| Monte Carlo | Done | `MonteCarloPage.tsx:105`, `:120`, `:142`; `frontend/e2e/labs.spec.ts:6` | |
| Liquidity analysis | Done | `LiquidityPage.tsx:216`, `:252`, `:290` | Fixture inputs only from the UI. |
| Counterparty analysis | Done | `CounterpartyPage.tsx:47`, `:128`, `:155` | Fixture only from the UI. |
| Risk reports, exportable | Done | `ReportsPage.tsx:246`, `:256`; `frontend/src/features/risk/model/export.ts` | JSON and printable HTML. The HTML omits factor, liquidity and counterparty figures. |

### §7.5 Acceptance

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Metrics validated against references | Done | `test_historical_var_and_es_on_ten_points_by_hand`; `test_normal_var_and_es_match_scipy`; `test_bangia_lvar_on_a_small_portfolio_by_hand`; `test_performance_matches_independent_reference_values`; `test_the_reference_values_hold_in_a_stored_report` |  |
| Historical and hypothetical stress | Deferred by decision | `scenarios.py:170` (refusal); `scenarios.py:335` (9 templates) | Hypothetical is done. Historical waits on real data. |
| Monte Carlo reproducible by seed | Done | `test_every_monte_carlo_model_is_reproducible_for_a_seed`; `test_a_report_end_to_end` | |
| Factor exposures and contributions inspectable | Done | `FactorsPage.tsx:85`, `:124`; `test_the_factor_decomposition_through_the_http_route` | |
| Liquidity assumptions recorded | Done | `liquidity.py:564-578`; `test_an_m12_report_end_to_end` | |
| Netting and collateral | Done | `counterparty.py:96`, `:106` | |
| Scenario results comparable | Done | `backend/quanta/services/risk.py:596`, `:647`; `backend/quanta/api/routes/risk.py:163`; `ReportsPage.tsx:58` | 2 to 5 reports. |
| Methodology and input provenance kept | Done | `backend/quanta/services/risk.py:490`, `:503`; `models.py:578` | |
| Integrates with the Research Registry | Done | `test_a_report_is_an_artifact_with_its_provenance`; `test_a_report_links_a_completed_run_and_joins_its_lineage`; `test_a_risk_report_linked_to_a_run_joins_its_lineage` | Reports are artifacts with provenance and join a linked run's lineage. |

## §8 Data Engineering

Short paths: `pit.py`, `ingest.py`, `quality.py`, `universe.py`, `corporate_actions.py`, `fixtures.py`, `timeline.py` are in `backend/quanta/domain/data/`. `datasets.py`, `ingestion.py`, `adapters.py`, `dataset_diff.py`, `blob_store.py`, `market_data.py`, `experiments.py`, `risk.py`, `market_sim.py` are in `backend/quanta/services/`. `models.py` is `backend/quanta/db/models.py`. Tests are in `backend/tests/`. Pages are in `frontend/src/features/data/pages/`.

### §8.2A Point-in-time data

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Event time | Done | `pit.py:44`; `models.py:482` | |
| Publication time | Done | `pit.py:56`; `test_a_record_published_after_the_instant_is_never_returned` (`test_pit.py:33`) | |
| Ingestion time | Done | `pit.py:46`; `models.py:462`, `:484`, `:499`; `datasets.py` (`RECEIPT_TYPES`, `bar_ingestion_times`); `test_data_ingestion.py::test_each_ingested_bar_keeps_the_time_it_was_first_received` | Optional per observation, action and membership row. Ingested bars keep theirs in a receipts file beside the bars, outside every digest; a bar repeated unchanged keeps its first receipt; bars without receipts count as received at their version's creation (`ingestion_time: version`). |
| Effective time | Done | `pit.py:58`; `test_effective_time_is_respected` (`test_pit.py:55`) | |
| PIT financial statements | Done | `datasets.py:699`; `universe.py:114` | Synthetic fixture, EPS only. Statements cannot be ingested (§8.2D). |
| Historical market data | Done | `datasets.py:625`; `corporate_actions.py:134`; `test_data_lab.py:435` | As-of reads return closed sessions only. Synthetic fixture. |
| Historical index constituents | Done | `universe.py:85`; `datasets.py:674`; `test_data_lab.py:484` | Synthetic fixture. |
| Historical sector classifications | Done | `test_property_no_sector_query_reveals_anything_published_later`; `test_the_fixture_sectors_are_point_in_time_over_http`; revision `0009` | Point-in-time sectors (fixture data, labelled synthetic). |
| Earnings announcements | Done | `fixtures.py:402`; `test_data_lab.py:532` | The EPS observation's `published_at`. No announcement calendar. |
| Corporate events | Done | `datasets.py:721`; `corporate_actions.py:71`; `test_data_ingestion.py:731` | Synthetic fixture. |
| Revised financial data | Done | `pit.py:68`; `test_no_record_is_visible_before_its_publication` (`test_data_lab.py:532`) | A restatement applies from its own publication. |

### §8.2B Corporate actions

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Stock splits | Done | `corporate_actions.py:27`; `test_split_reverse_split_and_stock_dividend_factors_by_hand` (`test_data_lab.py:291`) | |
| Reverse splits | Done | same | |
| Cash dividends | Done | `corporate_actions.py:172-181`; `test_data_lab.py:267` | |
| Stock dividends | Done | `corporate_actions.py:27`; `test_data_lab.py:291` | |
| Rights issues | Done | `data/corporate_actions.py:42` (`DISTRIBUTIONS`); `test_a_rights_issue_under_every_view_by_hand`; `test_a_spin_off_under_every_view_by_hand` | Adjusted under every price view. |
| Mergers | Done | `data/corporate_actions.py:44` (`DEALS`); `test_a_merger_or_acquisition_ends_the_target_at_the_deal_value`; `test_every_merger_exit_equals_the_value_of_its_terms` | The target ends at the deal value (cash and stock terms). |
| Acquisitions | Done | `data/corporate_actions.py:44` (`DEALS`); `test_a_merger_or_acquisition_ends_the_target_at_the_deal_value`; `test_every_merger_exit_equals_the_value_of_its_terms` | The target ends at the deal value (cash and stock terms). |
| Delistings | Done | `corporate_actions.py:108`; `test_data_lab.py:463` | |
| Spin-offs | Done | `data/corporate_actions.py:42` (`DISTRIBUTIONS`); `test_a_rights_issue_under_every_view_by_hand`; `test_a_spin_off_under_every_view_by_hand` | Adjusted under every price view. |
| Symbol changes | Done | `universe.py:36-63`; `test_a_ticker_change_keeps_one_security_id` | |
| Raw prices | Done | `corporate_actions.py:30` (`VIEWS`); `test_data_lab.py:351` | |
| Split-adjusted | Done | `corporate_actions.py:170`; `test_data_lab.py:411` | |
| Dividend-adjusted | Done | `corporate_actions.py:172`; `test_data_lab.py:267` | |
| Total-return | Done | `corporate_actions.py:182-201`; `test_data_lab.py:216`, `:235` | |
| Raw kept separately, never overwritten | Done | `datasets.py:449`; `test_raw_bars_are_byte_identical_after_every_view` | Adjusted views are computed on read. |

### §8.2C Survivorship bias

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Delisted securities | Done | `datasets.py:616`; `test_data_lab.py:463` | Synthetic fixture. |
| Historical index membership | Done | `universe.py:85`; `test_data_lab.py:484` | Synthetic fixture. |
| Historical ticker changes | Done | `universe.py:36-63`; `test_data_lab.py:499` | |
| Bankruptcy and liquidation | Done | `corporate_actions.py:108`; `fixtures.py:331` | A delisting with reason and proceeds. No separate liquidation event. |
| Historical sector classifications | Done | `test_the_fixture_sectors_are_point_in_time_over_http` | See §8.2A. |
| Ticker-independent identifiers | Done | `models.py:424`; `universe.py:58`; `test_data_lab.py:499` | |
| Universe as of a date | Done | `datasets.py:674`, `:789`; `test_data_lab.py:863` | Needs membership events, which only the fixture has. |

### §8.2D Ingestion

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| OHLCV | Done | `ingest.py:39`; `test_data_ingestion.py:315` | Daily bars only (`ingest.py:172`). |
| Tick data | Done | `ingest_events.py`, `datasets.py` (`register_layer`) | Trades, quotes and book levels with microsecond UTC times; epoch seconds to nanoseconds by size. Tests: `test_data_layers.py`. |
| Trades | Done | `ingest_events.py` (`_trade`), `GET /datasets/{id}/layers/trades` | A store layer with side, trade id and venue; conflicts by trade id. Test: `test_trades_are_ticks_with_microseconds_dead_letters_and_their_own_layer`. |
| Quotes | Done | `ingest_events.py` (`_quote`, `checks`) | A store layer; crossed and locked quotes are kept and counted. Test: `test_quotes_count_crossed_and_locked_markets_without_rejecting_them`. |
| Order-book snapshots | Done | `ingest_events.py` (`_level`, `checks`) | Levels per snapshot, checked for gaps, order and crossing. The simulator does not replay ingested snapshots. Test: `test_book_snapshots_are_levels_checked_per_snapshot`. |
| Corporate actions | Done | `test_corporate_action_files_are_ingested_point_in_time` | Corporate-action files ingest point in time. |
| Financial statements | Done | `ingest_reference.py:1-40`; `test_statement_files_are_point_in_time_with_revisions`; `test_a_statement_parquet_file_is_ingested_too` | Statement files (CSV or Parquet) ingest as point-in-time observations with revisions; each record is stamped `ingested_at`. |
| Economic indicators | Done | `ingest_events.py` (`_indicator`, `as_of`) | Series with revisions read point in time. Test: `test_indicator_revisions_are_point_in_time`. |
| Interest-rate data | Done | `ingest_events.py` (`_rate`, `tenor_years`) | Curve points stored as decimals with tenors in years; corrections read point in time. Tests: `test_rates_are_stored_as_decimals_with_tenors_in_years`, `test_rates_in_basis_points`. |
| FX data | Done | `ingest_events.py` (`_fx`, `checks`), `GET /datasets/{id}/layers/fx` | Pairs of three-letter codes with optional bid, ask and fixing, read point in time; crossed, outside-spread and inverse pairs counted. Test: `test_fx_rates_are_pairs_with_fixings_read_point_in_time`. |
| Commodity data | Done | `ingest_events.py` (`_commodity`, `delivery_month`) | Spot and futures prices by contract month; negative settlements kept and counted. Test: `test_commodity_prices_keep_negative_settlements_and_contract_months`. |
| Local CSV | Done | `adapters.py:254`; `test_data_ingestion.py:278` | |
| Parquet | Done | `adapters.py:302`; `test_data_ingestion.py:379` | |
| REST APIs | Done | `adapters.py:363`; `test_data_ingestion.py:191` | API only, off unless `QUANTA_INGEST_REST_HOSTS` is set. No UI form. |
| Database connections | Partial | `adapters.py` `SqliteAdapter`; `test_database_file_ingestion.py` | One base table of an uploaded SQLite file is ingested, with the file opened as untrusted input. Native DuckDB files are refused (not hardened against crafted files; Parquet instead). A network database needs stored credentials, which wait on the pending credentials and data-source decision. |
| Streaming interfaces | Partial | `services/streams.py`; `streaming/sources.py`; `test_streams_api.py` | Stream pipelines read simulated, replayed and hand-written events and can write a dataset version ([DATA_LAB.md](DATA_LAB.md#streaming-pipelines)). No adapter for an external live stream: PRD §4.2 puts unverified real-time data out of scope, and §8.2E lets the first version stop at simulated streams and replay. |
| User-defined providers | Partial | `adapters.py:150` (`SourceAdapter`); `market_data.py:38` | Extensible in code. Users cannot register a provider. |
| No single hard-coded provider | Done | `market_data.py:122`; `adapters.py:438` | |

### §8.2E Streaming pipelines

Pipelines are JSON graphs of one source, stages and sinks, run on a virtual clock as queued lab jobs ([DATA_LAB.md](DATA_LAB.md#streaming-pipelines)). Sources are simulated, replayed or hand-written; there is no live external connection.

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Event ingestion | Done | `streaming/sources.py`; `services/streams.py`; `test_streaming.py`; `test_streams_api.py` | Simulated, replayed and inline sources. No live subscription (PRD allows simulated and replay first). |
| Timestamp normalisation | Done | `streaming/events.py`; `runner.py` (`NormalizeTime`); `test_streaming.py` | ISO-8601 or epoch seconds to UTC ms; naive times read in a configured zone or dead-lettered. |
| Schema validation | Done | `streaming/events.py` (`market_events_v1`); `test_streaming.py`; `test_streams_api.py` | Rejections are dead letters with a reason; a dataset sink records the stage as its write-time schema check. |
| Duplicate detection | Done | `runner.py` (`Dedup`); `test_streaming.py` | By id or content within an event-time window; conflicting repeats dead-lettered. |
| Out-of-order handling | Done | `runner.py` (`Watermark`); `test_streaming.py` | Watermark reordering, allowed lateness, a `late` side output. |
| Retry policies | Done | `spec.py` (`RetrySpec`); `runner.py`; `test_streaming.py` | Bounded attempts with exponential backoff on the virtual clock. |
| Backpressure | Done | `spec.py` (`QueueSpec`); `runner.py`; `test_streaming.py` | Bounded queues with block, shed-newest and shed-oldest policies; blocked ticks and lag measured. |
| Dead-letter handling | Done | `streaming/events.py` (`REASONS`); `runner.py`; `test_streaming.py` | 15 reasons; counts exact, 500 kept per run. |
| Consumer monitoring | Done | `runner.py` (stage metrics, timeline); `GET /data/streams/runs/{id}` | Per-stage throughput, queue depth, lag, shed, retries, watermarks; timeline of 200 points. |
| Integrate with Market Simulator | Done | `streaming/market.py`; `marketsim/config.py` (`ExternalStream`); `simulation.py`; `test_streaming_market.py`; `test_streams_api.py` | A simulator sink makes an external participant's flow; the simulation records the run as its origin. Configurations without a stream keep their digests. |
| Simulated streams and historical replay first | Done | `streaming/sources.py` | Simulated streams labelled synthetic; replays keep the replayed version's label. |

### §8.2F Data quality

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Missing-value checks | Done | `quality.py:59`; `test_data_lab.py:739` | |
| Duplicate detection | Done | `quality.py:102`; `test_data_lab.py:739` | |
| Timestamp validation | Done | `quality.py:127`; `test_data_lab.py:739`, `:747` | |
| Price validation | Done | `quality.py:166` | |
| Volume validation | Done | `quality.py:187` | |
| Corporate-action checks | Done | `quality.py:216`; `test_data_lab.py:747` | |
| Schema validation | Done | `quality.py:1064`; `test_data_quality.py:655`, `:826` | Enforced on write, and stored as the `schema` rule at every write with the schema version and the ingestion's `validate_schema` step. |
| Cross-source reconciliation | Done | `domain/data/reconcile.py`, `POST /datasets/{id}/reconcile`, Quality page | Bars matched by ticker as of each session and by session, with price and volume tolerances and coverage checks; kept as a quality result (`trigger: reconciliation`) naming the reference version. Tests: `test_data_reconcile.py`; e2e "two uploaded sources are reconciled with a price tolerance". |
| Outlier detection | Done | `quality.py:446`; `test_data_quality.py:256`, `:275` | Robust z-scores (median and MAD) on returns and volume, action ex-dates left out. |
| Distribution drift | Done | `quality.py:602`; `drift.py`; `test_data_quality.py:304`-`:360`, `:888` | KS on returns, PSI on volume with a no-drift bound; window or version mode; drift view endpoint. |
| Revision detection | Done | `quality.py:660`; `test_data_quality.py:389`-`:428`, `:851` | Changed, removed and backfilled bars against an earlier version; counts agree with the version diff. |
| Cross-asset consistency | Done | `quality.py:736`; `test_data_quality.py:453`-`:510` | Missing and lonely sessions, moves against the market scaled by each security's own residuals, identical series. |
| Market-calendar validation | Done | `quality.py:867`; `calendars.py`; `test_data_quality.py:529`-`:558` | Weekends, holidays and missing trading days on a configured calendar (synthetic default). |
| Trading-session validation | Done | `quality.py:916`; `test_data_quality.py:608`, `:632` | Session hours in the calendar's time zone, daylight saving included; daily bars skipped. |
| Auditable result | Done | `quality.py:1457`; `models.py:502`; `test_data_lab.py:761`; `test_data_quality.py:732` | Config, its SHA-256 and the saved config version stored with each result. |

### §8.2G Lineage and provenance

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Dataset ID | Done | `models.py:417` | |
| Dataset version | Done | `models.py:418`, `:339` | |
| Source provider | Done | `datasets.py:1161`, `:512` | |
| Original source identifiers | Done | `datasets.py:1162`, `:885`; `test_data_ingestion.py:379` | |
| Ingestion timestamp | Done | `models.py:421`; `ingestion.py:433` | Per version, not per record. |
| Transformation steps | Done | `datasets.py:1177`; `ingestion.py:376-406` | |
| Schema version | Done | `datasets.py:1164` | |
| Validation results | Done | `datasets.py:1180` | Links stored quality results. |
| Adjustment methodology | Done | `datasets.py:889`, `:1168` | |
| Code revision | Done | `datasets.py:1167`, `:888` | |
| Content checksum | Done | `datasets.py:1171`; `models.py:340` | |
| Parent dataset references | Done | `datasets.py:887`; `test_data_lab.py:863` | |
| Inspect full transformation history | Done | `api/routes/datasets.py:64`; `Lineage.tsx:95`; `frontend/src/features/data/model/lineage.test.ts:74` | |

### §8.2H Dataset versioning

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Create a version | Done | `datasets.py:1074`; `test_data_ingestion.py:429` | |
| Compare versions | Done | `dataset_diff.py:69`; `api/routes/datasets.py:176`; `test_data_ingestion.py:462` | |
| Restore an earlier version | Done | `test_a_restore_is_a_new_version_with_the_old_content_and_an_audit_record`; `test_the_restored_version_diffs_empty_and_a_reupload_is_unchanged`; `labs.spec.ts` ("an earlier dataset version is restored…") | A restore writes a new version with the old content and an audit record. |
| Inspect changed records | Done | `dataset_diff.py:126-140`; `frontend/src/features/data/model/diff.test.ts:97` | |
| Identify modified source data | Done | `dataset_diff.py:165`; `diff.test.ts:143` | |
| Reproduce with original version | Done | `experiments.py:874`, `:1137`; `api/routes/experiments.py:117`; `test_reproduce.py:157` | |
| Content addressing and dedup | Done | `blob_store.py:80`; `datasets.py:1100`, `:1396`; `test_data_ingestion.py:622` | Local capped volume (decision). |

### §8.3 Pages

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Data Catalog | Done | `DataLab.tsx:81`; `Catalog.tsx` | |
| Dataset Explorer | Done | `DataLab.tsx:82`; `Explorer.tsx` | |
| Data Ingestion Manager | Done | `DataLab.tsx:83`; `Ingestion.tsx` | CSV and Parquet upload. No REST form. |
| Pipeline Designer | Done | `Pipelines.tsx`; `model/streams.ts`; `labs.spec.ts` | Templates or an earlier run as a start, a JSON editor with the server's checks as you type, a read-only graph, and a run as a lab job. The draft stays in the browser; no saved pipelines. |
| Data Quality Dashboard | Done | `DataLab.tsx:86`; `Quality.tsx`; `QualityConfigPanel.tsx`; `DriftPanel.tsx`; `labs.spec.ts` | Runs the saved rules; edits and versions the rule configuration; drift per security with histograms. |
| Corporate Actions Explorer | Done | `DataLab.tsx:87`; `Actions.tsx` | |
| Point-in-Time Explorer | Done | `DataLab.tsx:88`; `PointInTime.tsx` | |
| Data Lineage Viewer | Done | `DataLab.tsx:85`; `Lineage.tsx` | |
| Dataset Version Manager | Done | `DataLab.tsx:84`; `Versions.tsx`; `RestoreDialog.tsx` | Diff, delete and an audited restore. |
| Streaming Monitor | Done | `Streams.tsx`; `labs.spec.ts` | Runs, per-stage metrics, a timeline in virtual time, dead letters and late events; open a run in the designer, run its simulator sink, delete it. |

### §8.5 Acceptance

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| PIT respects publication and effective time | Done | `pit.py:56`; `test_pit.py:55`; `test_data_lab.py:532`, `:654` | |
| Corporate actions preserve raw data | Done | `test_data_lab.py:351` | |
| Delisted securities in historical universes | Done | `test_data_lab.py:463` | |
| Ingestion retry and failure recovery | Done | `adapters.py:116`; `ingestion.py:236`; `test_data_ingestion.py:191-263` | |
| Quality checks configurable | Done | `quality.py:356`, `:386`; `test_data_lab.py:786` | API only. The UI cannot set rules. |
| Every dataset has versioned lineage | Done | `models.py:420`; `datasets.py:510`, `:882`, `:1158` | Data-lab datasets. Research `DatasetVersion` rows for trading bars keep `meta` only. |
| Snapshots reproducible | Done | `datasets.py:789`; `test_lineage.py:129`; `test_data_lab.py:897` | |
| Experiments reference immutable versions | Done | `experiments.py:825`, `:874`; `test_reproduce.py:157` | |
| Pipelines integrate with the other labs | Done | `test_an_ingested_store_has_a_default_universe_from_first_to_last_observation`; `test_a_store_run_and_a_risk_portfolio_read_ingested_data`; `services/streams.py` (simulator sink); `test_streams_api.py` | Ingested stores have a universe, so research and risk read them; stream pipelines feed the market simulator. |

## §9 Cross-lab integration

### §9.2 Shared data contracts

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Dataset | Done | `backend/quanta/db/models.py:385` | |
| DatasetVersion | Done | `models.py:333`; `DatasetVersionLink` `:407` | |
| Strategy | Done | `db/models.py:385` (`Strategy`), `:415` (`strategy_id`); revision `0010` | A Strategy entity, written once, that every version references. |
| StrategyVersion | Done | `models.py:317` | Content-addressed, numbered per owner and name. |
| Experiment | Done | `models.py:69`; `ExperimentLink` `:84` | |
| ExperimentRun | Done | `models.py:99` (`ResearchRun`) | |
| Model | Done | `models.py:219` | |
| ModelVersion | Done | `models.py:230` | |
| Simulation | Done | `contracts/schemas.py` (`Simulation`); `contracts/adapters.py`; `test_contracts.py` | One versioned contract; the engine, the market simulator and paper trading are adapted to it. |
| Order | Done | `contracts/schemas.py` (`Order`); `contracts/adapters.py`; `test_contracts.py` | One versioned contract; the engine, the market simulator and paper trading are adapted to it. |
| Execution | Done | `contracts/schemas.py` (`Execution`); `contracts/adapters.py`; `test_contracts.py` | One versioned contract; the engine, the market simulator and paper trading are adapted to it. |
| Portfolio | Done | `models.py:528` | Can link a research run and a dataset version (`models.py:550-552`). |
| RiskReport | Done | `models.py:578` | |
| Scenario | Done | `models.py:557` | |
| Artifact | Done | `models.py:347` | |
| Example contract fields (§9.2 JSON) | Done | `contracts/ids.py:58` (`execution_config_id`), `:72` (`environment_id`); `db/models.py:739` (risk report `config_sha256`); `test_contracts.py` | Dataset version, code revision, seed and status, stable execution-configuration and environment IDs as SHA-256 digests, and each risk report's `config_sha256` as its risk-configuration ID. |

### §9.3 Integration requirements

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Every experiment references its dataset version | Done | `backend/quanta/services/experiments.py:1484-1487`; `test_reproduce.py:157` | Normal runs record the version they read; reproduce pins it. |
| Every simulation references its execution configuration | Done | `backend/quanta/services/market_sim.py:228` (`provenance` holds config, seed, versions) | Market simulator. Paper-trading runs keep their own state. |
| Every risk report references portfolio and scenario | Done | `models.py:589-597`; `backend/quanta/services/risk.py:503`; `test_a_report_end_to_end` | |
| Every registered model references its training experiment | Done | `models.py:255-260` (`experiment_id`, `run_id`, `dataset_version_id`) | |
| Every output artifact has provenance | Done | `models.py:371`; producers `services/artifacts.py:157`, `:198`, `:261`, `services/ingestion.py:217`, `services/market_sim.py:218` | Risk reports keep provenance in their own table, not as artifacts. |
| Shared authorization and project ownership | Deferred by decision | `owner` checks per service | Per-owner ownership, no projects or roles. |
| Registry extended, not duplicated | Done | `models.py:166` (`ResearchTrial` on a `ResearchRun`); `models.py:230` | Studies and models hang off registry runs. |

## §11 UI/UX

### §11.2 Navigation

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Research Platform group in PRD order | Done | `frontend/src/app/layout/navigation.ts:37-41`, `:96-156` | Curriculum, Trading Simulator, Financial Data Lab, Research Workbench, Risk Management Lab, Research Registry, Model Registry. Market Simulator sits under Trading Simulator. |

### §11.3 UX requirements

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Configurable analytical dashboards | Partial | `features/labs/layout/LabPanels.tsx`; `workbench/OverviewPanel.tsx`; `labs.spec.ts` ("lab layouts…"); `TerminalWorkspace.tsx:177` | The Workbench overview's panels collapse and move up or down, and the order and collapsed panels are kept. The trading terminal splits its chart windows. No free-form drag-and-drop docking, and other lab dashboards have a fixed order. |
| Dockable and resizable panels | Partial | `features/labs/layout/ResizableSplit.tsx`; `Pipelines.tsx`; `Explorer.tsx`; `marketsim/pages/WorkspacePage.tsx`; `TerminalWorkspace.tsx:511-519` | Side-by-side panes resize by drag or arrow keys (Home resets) on the Pipeline designer, the Data Lab explorer and the simulation workspace; they stack below 1024 or 1100 px. Panels collapse on the Workbench overview. Nothing docks into another place. |
| Multi-tab research sessions | Done | `features/labs/session/LabSession.tsx`, `session.ts`, `session.test.ts`; `labs.spec.ts` ("lab pages are pinned…") | Pin page, in each lab's header, keeps a page (with its query) in a strip of links above every lab page, up to 8, oldest dropped first; each has an unpin button and the current one is marked. Kept per browser in `quanta.labPins`. Links, not browser tabs: one page shows at a time. |
| Advanced filtering and sorting | Done | `frontend/src/design-system/tableFilter.ts`, `tableFilter.test.ts`; `DataTable.tsx` (`filterable`, `initialSort`); `features/labs/components/useUrlFilter.ts`; `Catalog.tsx`, `Streams.tsx`, `SimulationsPage.tsx`; `ResearchHome.tsx:73`; `labs.spec.ts` | Sortable tables everywhere. The Data Lab catalogue, stream runs, dead letters and stored simulations have a filter box: every word must match, `column:text` looks in one column and `column>n` (or `<`, `>=`, `<=`) compares numbers. The filter is kept in the URL, so a filtered list can be linked or pinned, and CSV export takes the filtered rows. Paged lists (studies, models, artifacts) are filtered on the server by their own controls. No saved filters. |
| Keyboard shortcuts | Done | `features/labs/session/session.ts` (`shortcutFor`), `LabSession.tsx`; `Pipelines.tsx` (Ctrl/⌘+Enter); `Layout.tsx:69` (Ctrl/⌘-K); `useTradingTerminal.ts:277-` | On lab pages `[` and `]` move between the lab's tabs and `?` opens the list; they are ignored while typing or with a dialog open, and can be turned off in that list (WCAG 2.1.4). Ctrl/⌘+Enter runs the Pipeline designer; pane handles take arrow keys and Home. |
| Contextual documentation | Done | `WorkspacePage.tsx:832` (Definitions); `features/research/components/registry/IndicatorReference.tsx`; `features/simulator/components/HelpDialog.tsx` | In-page definitions and help. |
| Interactive charts and data tables | Done | `frontend/package.json` (`recharts`, `lightweight-charts`); `features/marketsim/components/charts.tsx`; `features/risk/components/charts.tsx` | |
| Exportable reports | Done | `features/risk/model/export.ts` (JSON, printable HTML); `ExperimentHeader.tsx` (research note); `research/runs/:runId/report`; `features/labs/components/DownloadArtifact.tsx`; `DataTable.tsx` (CSV) | Risk reports export as JSON and printable HTML, runs have a reproducibility report, stored market simulations and stream runs download as their verified JSON, and every lab table exports CSV. The Artifact Explorer downloads any stored output. |
| Persistent workspace layouts | Done | `features/labs/layout/layoutStore.ts`, `layoutStore.test.ts`; `useTradingTerminal.ts:191` | Splits, collapsed panels and panel order are kept per page in this browser (`quanta.labLayout.<page>`, versioned, read defensively), with a Reset layout button. Not synced across devices. |
| Dark and light themes | Done | `frontend/src/app/layout/Layout.tsx:58`; `frontend/src/styles/tokens.css` | |
| Responsive web interface | Done | `frontend/e2e/responsive.spec.ts` | |
| Native desktop integration | Done | `desktop/src/ui/LabsPage.cpp`; `desktop/tests/unit/test_labs.cpp` | Read-only views of experiments, runs, studies, models, datasets, risk reports and simulations. |
| Desktop advanced multi-panel workflows | Deferred by decision | `desktop/src/labs/LabsService.cpp` (GET only) | Desktop is read-only views only. |


## §12 Security, reliability and integrity

### §12.1 Security

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Role-based access control | Deferred by decision | `backend/quanta/db/models.py:9` (`User`, no role) | Per-owner ownership, no roles. |
| Project-level resource ownership | Deferred by decision | `owner` column on every lab table, e.g. `models.py:385-394` | Per-owner ownership, no projects. |
| Isolated computation workers | Partial | `backend/quanta/execution/worker.py`; `execution/lab_worker.py:1-17`; `execution/sandbox_worker.py:608-613` (rlimits); `execution/runner.py:35` (`--network`); `test_in_external_mode_the_api_never_executes_a_run` | With `QUANTA_WORKER=external`, research runs and lab jobs (simulations, risk reports, ingestion) run in the worker process, not the API. Research code runs in a sandboxed subprocess with CPU, memory and file limits and the network flag. Lab jobs run configuration, not user code, in worker threads. Container isolation waits on the pending container-runtime decision. |
| API rate limiting | Done | `backend/quanta/core/limits.py:9`; `api/routes/datasets.py:39`, `experiments.py:22`, `market_sim.py:26`, `risk.py:26-28` | Model-registry writes are not limited (`api/routes/model_registry.py:4`). |
| Job quotas | Done | `services/jobs.py:42-47`; `test_every_lab_gives_guests_smaller_caps_than_accounts` | One active job per owner, guest caps, byte quota. |
| Secure credential storage | Partial | `backend/quanta/core/auth.py:15-26` (0600 JWT secret) | No store for data-source credentials. The REST adapter takes a URL only (`services/adapters.py:99-101`). |
| Dataset access controls | Done | `test_another_owner_gets_404` (`backend/tests/test_data_lab.py:818`, `test_data_ingestion.py:667`) | Per owner. |
| Audit logs | Done | `core/audit.py`, `AuditEvent` (revision 0013), `GET /api/v1/labs/audit`; per-object histories `ModelStageEvent`, `ExperimentEdit`, `DatasetRestore` | Every lab write request (POST, PUT, PATCH, DELETE) with owner, route, resource ids, status and duration, owner-scoped to read, immutable, kept `QUANTA_AUDIT_RETENTION_DAYS`. Scope choice: reads are not logged (volume) and no body or query string is kept ([LABS_OPERATIONS.md](LABS_OPERATIONS.md#audit-log)). Tests: `test_audit_log.py`. |
| Dependency vulnerability scanning | Done | `.github/workflows/ci.yml` (Dependency audit: `pip-audit --strict`, `npm audit`) | Runs on every push. No Dependabot. |
| Input validation | Done | Pydantic models, e.g. `marketsim/config.py:60-266`; `test_the_api_refuses_over_limit_configurations_with_their_codes` | |
| Artifact access authorization | Done | `test_another_owner_cannot_see_a_simulation`; `test_models_are_private_to_their_owner` | No artifact route exists. Artifacts are reached only through their owner-checked producers. |

### §12.2 Reliability

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Worker health monitoring | Done | `execution/worker.py:47`, `:205` (health file); lease renewal `:182` | |
| Retry policies | Done | `services/jobs.py:40-42` (attempts); `services/adapters.py:116-147` (`RetryPolicy`) | |
| Graceful worker shutdown | Done | `execution/worker.py:217-233`, `:292-293`; `test_sigterm_releases_the_running_job` | |
| Job recovery | Done | `test_an_expired_lease_is_recovered` (`backend/tests/test_research_jobs.py:400`) | |
| Computation timeouts | Done | `services/jobs.py:44-47`; `services/labjobs.py` (`POLICIES`); `test_a_run_past_its_deadline_fails_with_a_clear_error`; `test_a_job_past_its_deadline_fails_and_guests_get_the_shorter_one` | Research jobs and lab jobs (simulations, risk reports, ingestion) have per-attempt deadlines and can be cancelled. |
| Idempotent job submission | Done | `services/experiments.py:687-701`; `test_the_same_idempotency_key_returns_the_same_run_and_job` | |
| Database transaction integrity | Done | `backend/quanta/db/migrations/versions/`; `test_two_workers_never_claim_the_same_job` | Postgres migration tests skip without `QUANTA_TEST_POSTGRES_URL` (`backend/tests/test_migrations.py:58`). |
| Artifact consistency checks | Done | `services/blob_store.py:91`; `services/market_sim.py:8-13` (SHA-256 checked on read) | |
| Persistent experiment metadata | Done | `models.py:69-128`; `models.py:215` (`ImmutableRow`) | |
| Backup and recovery procedures | Done | `quanta/ops/backup.py`; `tests/test_backup.py`; `docs/LABS_OPERATIONS.md` §Backup | `python -m quanta.ops.backup create`, `verify` and `restore` for SQLite and the storage volume, with a manifest of digests and a check that every file a row names is in the archive; a restore test compares every byte and row. Postgres uses `pg_dump` plus `create --storage-only`. |

### §12.3 Research integrity

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Historical vs synthetic data labelled | Done | `models.py:385-401` (`synthetic`, `label`); `frontend/src/features/data/model/labels.ts:11` | No historical data ships (decision). |
| Simulated execution labelled | Done | `frontend/src/features/marketsim/components/bits.tsx:10`; `test_every_report_is_labelled_simulated_and_decomposes_cost` | |
| Estimated parameters labelled | Done | `backend/quanta/domain/risk/factors.py:269-288` | Estimated vs realized factor results. |
| Hypothetical stress labelled | Done | `frontend/src/features/risk/model/types.ts:130`; `export.ts:94` | |
| Never shown as actual performance | Done | `frontend/src/features/risk/model/export.ts:16` | |
| In-sample vs out-of-sample labelled | Done | `frontend/src/features/research/model/registry.ts:122-132`, `:674` | |
| Reports document assumptions and limitations | Done | `backend/quanta/domain/research/report.py:136`, `:320`; risk report limitations in `domain/risk/report.py` | |


## §14 Critical invariants

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Sim: execution never exceeds available quantity | Done | Ledger `backend/tests/test_orderbook.py:328`; `test_the_market_simulator_invariants_hold_after_every_event` | Checked after every event of seeded streams. |
| Sim: a fully filled order never executes again | Done | Ledger `backend/tests/test_orderbook.py:326` | |
| Sim: matching follows the configured allocation | Done | `test_fills_follow_the_configured_allocation_rule` (`backend/tests/test_orderbook.py:453`) | Price-time and pro-rata. |
| Sim: cash and inventory reconcile with executions | Done | `test_cash_and_inventory_reconcile_with_the_tape_for_every_participant` (`backend/tests/test_market_sim.py:182`) | |
| Research: outer test never influences inner selection | Done | `test_perturbing_outer_test_bars_never_changes_an_inner_selection` (`backend/tests/test_nested_validation.py:333`) | |
| Research: metadata immutable after completion, except audited annotations | Done | `db/models.py:388-404` (finished-run guard), `:407` (`ExperimentEdit`); `services/experiments.py:565`; revision `0012`; `test_a_finished_run_refuses_every_change`; `test_edits_after_the_first_result_are_recorded_with_before_and_after`; `test_an_edit_row_is_immutable` | The ORM refuses any change to a completed, failed or interrupted run. After the first result, title, specification and notebook changes are numbered, immutable edit rows with the values before and after. Raw SQL bypasses the guard; only migrations write that way. |
| Research: model artifacts reference training experiment and data version | Done | `backend/quanta/db/models.py:255-260` | |
| Risk: weights and exposures reconcile | Done | `test_weights_and_exposures_reconcile_by_hand` | |
| Risk: VaR and ES follow documented sign conventions | Done | `backend/quanta/domain/risk/tail.py:5`; `test_historical_var_and_es_on_ten_points_by_hand` | Losses are positive. |
| Risk: Monte Carlo reproducible for a fixed seed | Done | `test_every_monte_carlo_model_is_reproducible_for_a_seed` | |
| Data: queries respect availability timestamps | Done | `test_a_record_published_after_the_instant_is_never_returned` (`backend/tests/test_pit.py:33`); property test `backend/tests/test_data_lab.py:654` | |
| Data: raw source data preserved | Done | `test_raw_bars_are_byte_identical_after_every_view` | |
| Data: dataset versions immutable | Done | `backend/quanta/db/models.py:336` (unique key and SHA-256); `test_a_tampered_blob_is_refused` | Content-addressed. No row-level update guard. |
| Data: corporate-action transformations traceable | Done | `test_every_view_records_its_methodology_and_actions` (`backend/tests/test_data_lab.py:446`) | |

## §16 Educational integration

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| Practical modules attachable to courses | Done | `content/labs/exercises.json` (`related_courses`, `prerequisites`); `features/labs/components/CourseLabs.tsx`, `features/labs/model/exercises.ts` (`exercisesForLesson`, `labsForCourse`); mounted in `LessonReader.tsx` and `TrackDetail.tsx` | A lesson page lists the exercises that name it as a prerequisite; a course page lists the labs that name the course, each with the exercises built on its lessons, and links to them. Tests: `exercises.test.ts`; e2e "course and lesson pages link to the lab exercises built on them". |
| Market Simulator ↔ trading, microstructure, execution courses | Done | `exercises.json` lab `market-simulator`: `microstructure-execution`, `stock-bots`, `rl-trading-agents`; `CourseLabs.tsx` | Each related course's page shows the lab with its exercises and a link to all of them; each lesson an exercise builds on links to it. |
| Research Workbench ↔ QIA, financial ML, econometrics | Done | `exercises.json` lab `research-workbench`: `statistical-foundations`, `stock-machine-learning`, `econometrics`, `strategy-lab`; `CourseLabs.tsx` | Each related course's page shows the lab with its exercises and a link to all of them; each lesson an exercise builds on links to it. |
| Risk ↔ portfolio theory, derivatives, QRM | Done | `exercises.json` lab `risk-lab`: `portfolio-optimization`, `derivatives-risk`, `fixed-income`, `statistical-foundations`; `CourseLabs.tsx` | Each related course's page shows the lab with its exercises and a link to all of them; each lesson an exercise builds on links to it. |
| Data Engineering ↔ data analysis, research, econometrics | Done | `exercises.json` lab `data-lab`: `data-hygiene`, `statistical-foundations`, `strategy-lab`; `CourseLabs.tsx` | Each related course's page shows the lab with its exercises and a link to all of them; each lesson an exercise builds on links to it. |
| Guided Lab mode | Done | `/labs/exercises` (`ExercisesPage.tsx`, `ExerciseDetail.tsx`); `test_each_lab_has_a_guided_exercise_this_module_runs_end_to_end`; `labs.spec.ts` ("the lab exercises filter, open a guided exercise…") | 11 guided exercises with steps, shown on the web. |
| Research Mode | Done | `/labs/exercises`; 12 research exercises in `exercises.json` | Shown on the web. |
| Challenge Mode | Done | `services/lab_grading.py`; `POST /api/v1/labs/exercises/{id}/evaluate`; `ExerciseDetail.tsx` (Grade your results); `test_lab_grading.py` | 6 challenges grade 15 criteria against the learner's linked simulations, runs and risk reports; each evaluation is kept as an `exercise_evaluation` artifact; criteria needing judgement stay self-assessed. |
| Every exercise has the 8 required fields | Done | `services/lab_exercises.py:101-108`; `test_an_incomplete_exercise_is_refused` | Objectives, prerequisites, datasets, steps, outputs, criteria, failure modes, references. |

## §17 Definition of Done

| Requirement | Status | Evidence | Note |
| --- | --- | --- | --- |
| All four labs have functional interfaces | Done | `frontend/src/app/App.tsx:94-110` | Data lab, research registry, risk lab, market simulator. Since item 12, "Research Workbench" opens the `/workbench` hub; `/lab` redirects to its Sandbox tab. |
| Research Registry reused and extended | Done | `models.py:166` (`ResearchTrial`), `:230` (`ModelVersion`) on registry runs | |
| Dataset and model versioning operational | Done | `models.py:333`, `:407`, `:230`; `test_model_registry.py:139` | |
| Financial data point-in-time aware | Done | `domain/data/pit.py:56`; `test_pit.py:33` | Synthetic fixture only reaches the other labs (§8.5). |
| Nested walk-forward validation | Done | `domain/research/nested.py:136`; `test_nested_validation.py:333` | |
| HPO integrated with experiment tracking | Done | `services/studies.py:114-116`; `test_optimization.py:693` | |
| Simulator supports L2/L3 mechanics | Done | `WorkspacePage.tsx:555`, `:573`; `test_the_l3_view_rebuilt_from_the_log_is_the_book_at_each_snapshot` |  |
| Market impact and transaction costs modelled | Done | `marketsim/config.py:278` (`Fees`); `microstructure.py:284`; `test_fees_reconcile_cash_and_inventory_with_the_tape` | Impact, spread, slippage, fees and adverse selection. |
| Risk supports stress testing and Monte Carlo | Done | `domain/risk/scenarios.py:335`; `domain/risk/montecarlo.py:48` | Hypothetical stress only (decision 1). |
| Cross-lab identifiers and contracts | Done | `db/models.py:385`; `contracts/`; `test_contracts.py` |  |
| Experiments reproducible from stored configurations | Done | `test_reproduce.py:157` | Data is pinned; the environment is not rebuilt (§6.2F). The web button calls rerun, not reproduce (`ExperimentDetail.tsx:188`, `:220`). |
| Desktop and web workflows integrated | Done | `desktop/src/ui/LabsPage.cpp`; `desktop/tests/unit/test_labs.cpp` | Read-only desktop views, per decision 5. Desktop tests not run in this audit. |
| Security, reliability and correctness tests pass | Done | CI run `48733412060` at `7eecbef`: engine, backend on SQLite and Postgres 17, frontend unit tests and build, dependency audit; locally at `fd58f41`: Vitest 601 and Chromium Playwright 170 (labs, accessibility, responsive, visual, simulator) | Firefox, WebKit, the desktop client and Docker Compose were not run for this audit. |
| Practical exercises for each lab | Done | `content/labs/exercises.json` (29); `/labs/exercises`; `labs.spec.ts` |  |
| Documentation of assumptions, methods, limits | Done | `docs/ORDER_BOOK.md`, `MARKET_SIMULATOR.md`, `RISK_LAB.md`, `DATA_LAB.md`, `RESEARCH_PLATFORM.md`, `LABS_OPERATIONS.md` | Docs are the deliverable here. |


## Build queue

The table rows above record the audit as of `7b1ae38`; they are re-audited once the queue is finished. The queue below is kept current.

These items need no user decision. Ranking: §13.1 P0, then P1, then Definition-of-Done gates that §13.1 does not list, then the P2 and P3 tail. Within a tier, failed acceptance criteria (§5.5, §6.5, §7.5, §8.5) come first.

1. **Done (`12e0ddd`). Reproducibility in the web** (P0; §6.5, §6.3, §6.2F). "Reproduce" calls `POST /runs/{id}/reproduce`; fork and cancel buttons; owner-scoped artifact API and Artifact Explorer; Reproducibility Report; `QUANTA_IMAGE` and `QUANTA_GIT_COMMIT` build args.
2. **Done (`6e48eb9`). Ingested data reaches the other labs** (P0; §8.5, §8.2D). Default universe for ingested stores; corporate-action and statement files through the CSV and Parquet adapters.
3. **Done (`2e31459`). Study recovery and diagnostics** (P0; §6.5, §6.2B). Resume from stored trials, capped retries, study-wide DSR and PBO.
4. **Done (`e28c3ad`). Shared contracts and dataset restore** (P0; §9.2, §8.2H). Add a `Strategy` entity and shared `Order`, `Execution` and `Simulation` schemas over the engine, market-sim and paper-trading shapes, with stable execution and environment ids on runs. Add an audited restore that makes an earlier dataset version the latest.
5. **Done (`b099b10`). Market simulator: fees, order types, L3 and order entry** (P1/P2; §5.5, §5.2A, §5.3, §17). Fee schedule; all order types and amend for agents and a scripted user; L3 rebuilt from a stored book log; candles and volume; primary and midpoint pegs.
6. **Done (`affb677`). Risk references and links** (P1/P2; §7.5, §7.2E, §7.2C). Hand-computed references; risk reports as run-linked artifacts; LVaR from a stored simulation's book; Monte Carlo correlation setting.
7. **Done (`2e31459`, `b1d1126`). HPO: multi-objective, search-space views and GP** (P1; §6.2C, §6.3). NSGA-II with a Pareto view; trial plots; Gaussian-process optimisation with EI, UCB and PI on scikit-learn.
8. **Done (`6e48eb9`). Corporate actions and sectors** (P1; §8.2B, §8.2C). Rights issues, mergers, acquisitions and spin-offs on the synthetic corporate-events fixture; point-in-time sectors.
9. **Definition-of-Done gates** (§17, §16, §12). Done: the exercises web page (`b6d1f22`) and CI with `pip-audit` and `npm audit` (`0d7903d`). Done (`22efb6b`): simulations, risk reports and ingestion run as lab jobs (`labjob`, migration 0011) with deadlines, cancellation, idempotency and their own slots, so they do not block research runs; the web app shows their progress and a Cancel job button.
10. **Later, P2** (§6.2E, §5.2D, §7.2C, §8.2F, §6.2D). Done (`ee6acc1`): GARCH, regime-switching, jump-diffusion and copula Monte Carlo. Done (`9ed8796`): adverse-selection and order-flow-imbalance metrics. Done (`0242cb4`): approval thresholds on drawdown, DSR and PBO; the `sma_{window}` feature schema; drawdown duration and recovery, transaction costs and directional ML metrics in the comparison; comparison of any run or dataset version in the UI; prediction-error and transaction-cost objectives; output artifacts on runs; simulated executions linked to runs. Done (`48b49bb`): opt-in quality rules (robust outliers, KS and PSI distribution drift with a sample-size bound, historical revisions, cross-asset consistency, market calendar, trading session, schema), versioned per-dataset rule configuration, the rule catalog and the drift view. Done (`f469123`): the rule editor and drift panel on the Quality page.
11. **Later, P3** (§8.2E, §8.3, §7.2F, §11.3). Done (`1b53c0d`): a simulated, replayed and hand-written event stream with schema checks, dedup, watermarks, retry, backpressure, dead letters and consumer metrics, run as a lab job, writing a dataset version or feeding the market simulator. Done (`86c7c16`): the Pipeline Designer and Streaming Monitor pages. Done (`b8fa1f3`): resizable splits and saved layouts on lab pages, and a configurable Workbench overview. Done (`c1bcbbc`): pinned lab pages and lab keyboard shortcuts. Done (`fd58f41`): table filters kept in the URL, and JSON downloads of simulations and stream runs. A simplified FVA (done, `ee6acc1`). Left: free-form panel docking, and collapsible, reorderable panels on dashboards other than the Workbench overview.
12. **Done (`55746ee`). Research Workbench hub** (§11.2, §17, §6.3). A `/workbench` page that gathers studies, walk-forward results, comparisons and models across experiments, with the strategy sandbox as a tab. Research Overview, Hyperparameter Optimization and Walk-Forward Validation (§6.3) are tabs of it; `/lab` redirects to `/workbench/sandbox`.

The rows were re-audited on 2026-12-11 against `1572103`. Items 13–17 come from the rows still open then that need no user decision, ranked by the rule above.

13. **P0: research integrity and lineage** (§14, §6.2F, §6.2D, §8.2A). Done (`41c7765`): the finished-run guard, audited experiment edits (revision 0012), and hardware and packages in provenance. Left: per-row bar ingestion time. Completed runs refuse changes with a row guard like the registry's, and notebook edits after completion are kept as audited annotations. The environment record gains the CPU model, memory and the installed package list, stored beside the hashed snapshot so `environment_id` and old runs' drift checks do not change. Bars get an optional per-row ingestion time (migration 0012, nullable, no backfill: null means the version's time).
14. **P1: optimisation, matching and Monte Carlo** (§6.2C, §6.3, §5.2B, §7.2C). Done (`6d668a2`): the DCC model and the study form settings. Done (`9c6db65`): self-trade prevention and exchange profiles. Done: call-auction uncross in C++ (engine ABI 5). A study plot of trials over each parameter's values; halving settings and the cost multiplier in the study form; self-trade prevention and named exchange profiles, off by default so stored configurations keep their digests; call-auction uncross in C++ with the Python version kept as the differential reference; a stochastic-correlation (DCC) Monte Carlo model with a parameter-recovery test.
15. **P1: more data types** (§8.2D, §8.2A). Trades, quotes and ticks; order-book snapshots; economic indicators and interest rates (done as store layers in `ade0ffb`; see DATA_LAB.md); financial-statement observations through the CSV and Parquet adapters (done in `6e48eb9`); an FX and commodity schema (done as store layers); a local SQLite file adapter (done in `348a184`; native DuckDB files refused). Uploaded data stays labelled unverified and fixtures synthetic.
16. **Definition-of-Done gates: education** (§16). Course and lesson pages show their related lab exercises; challenge exercises are evaluated against a linked run, simulation or risk report.
17. **P2/P3 tail** (§5.2C, §5.3, §6.2E, §7.2A, §7.2E, §7.2G, §12, §11.3). Risk tolerance and an external signal input for every agent; a staging model as a simulation agent; an industry field for concentration (done); a commission input in liquidity-adjusted VaR (done); two simulations side by side; indicator overlays (done); the report's scenario driving Monte Carlo and counterparty exposure; a general audit log of lab writes; a backup script with a restore test; panel docking. Done (`6d668a2`): industry concentration, the LVaR commission and the scenario driving Monte Carlo and counterparty. Done (`6e1ce7f`): the backup tool and restore test, and the image build script. Done (`95a6030`): indicator overlays. Done (this commit): the general audit log of lab writes. Left: risk tolerance and an external signal input for every agent, a staging model as a simulation agent, two simulations side by side, panel docking.

## Needs a user decision

- **Historical stress scenarios and real data** (§7.2B, §7.5, §8.2A). GFC, euro crisis, COVID-19 and 2022 need validated historical data and a licence. This revisits decision 1.
- **Environment reconstruction and full-Python isolation** (§6.2F, §6.5, §12.1). Recreating an experiment without the latest dependencies needs a container runtime and image store for lab jobs.
- **Data-source credentials** (§12.1). A secrets store is needed only once authenticated providers are allowed, which follows decision 1.
- **Projects and roles, desktop write workflows, object storage**. These are deferred by decisions 6, 5 and 7. They change only if those decisions change.

Decided on 2026-12-10: scikit-learn for GP optimisation and ML metrics (item 7, item 10); primary and midpoint pegs (item 5); batch runs with replay, no live sessions (§5.3, documented in `docs/MARKET_SIMULATOR.md`); a workbench hub for `/lab` (item 12).
