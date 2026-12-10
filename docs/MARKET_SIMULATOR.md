# Market simulator: participants, impact, auctions and market making

Milestone M10 of the advanced labs ([gap analysis §8](ADVANCED_LABS_GAP_ANALYSIS.md#phase-4-institutional-market-simulator); PRD [§5.2](ADVANCED_LABS_PRD.md) C–F, §5.4, §5.5 and §14 "Market simulator"). It runs seeded, causal agents around one [M9 order book](ORDER_BOOK.md), with trading sessions, call auctions, price bands, volatility interruptions and halts, and reports execution cost and impact measured on the simulated book.

**Everything here is simulated.** Every report, page and summary carries `simulated: true` and a label saying the market is synthetic agents on a simulated book: not market data, not a forecast, not actual performance.

The paper-trading simulator (`docs/SIMULATOR.md`), its engine functions and its stored runs are unchanged. M10 adds no table and no migration.

| Path | Role |
| --- | --- |
| `backend/quanta/domain/marketsim/config.py` | The configuration, its hard limits, the refusal codes, `MARKET_MODEL_VERSION` |
| `backend/quanta/domain/marketsim/models.py` | Avellaneda–Stoikov, TWAP, VWAP, POV, Almgren–Chriss and square-root formulas |
| `backend/quanta/domain/marketsim/auction.py` | Call-auction uncrossing |
| `backend/quanta/domain/marketsim/agents.py` | The participants and what they see |
| `backend/quanta/domain/marketsim/simulation.py` | The discrete-event harness |
| `backend/quanta/domain/marketsim/analytics.py` | Cost, impact and participation reports |
| `backend/quanta/services/market_sim.py` | Storage as M1 artifacts, ownership, replay |
| `backend/quanta/api/routes/market_sim.py` | `/api/v1/simulator/markets/…` |
| `backend/tests/test_market_models.py` | The closed forms on hand values |
| `backend/tests/test_market_auction.py` | Hand-computed auctions and a brute-force oracle |
| `backend/tests/test_market_sim.py` | Reproducibility, causality, reconciliation, invariants, sessions, limits, API |

## Design

**Python orchestration, C++ matching.** The harness is Python; every order goes through the C++ book.

- A submit plus an L1 read costs about 8 µs through ctypes, and a full L2 read about 76 µs (measured on the development machine).
- An agent's decision costs more than either, so moving the event loop to C++ would not change what bounds a run.
- The default configuration (seven agents, 32 minutes) makes about 11 000 exchange events and runs in about 0.6 s.

**One ledger.** Auction prints go through the book too (see [Executing an uncross](#executing-an-uncross)). So:

- `Book.accounts()` is the only cash and inventory ledger;
- the book's event log replays the whole run, continuous trading and auctions alike.

**Versioning.** Every simulation records its full configuration, its seed and three versions. A stored simulation is replayed only under the market-model version it ran with; the API refuses a replay under another one, or of a configuration this server no longer accepts (409).

| Version | Where | Changes when |
| --- | --- | --- |
| `market_model_version` (1) | `config.MARKET_MODEL_VERSION` | Agent behaviour, session or auction rules, or the random streams change |
| `book_rules_version` (2) | `QS_BOOK_RULES_VERSION` | The book's matching rules change ([ORDER_BOOK.md](ORDER_BOOK.md#the-event-log-and-replay)) |
| `engine_abi` (2) | `QS_ABI_VERSION` | The C interface changes |

## Time and causality

- **Clock.** Time is integer milliseconds from the start of the simulation. Session lengths are configured in whole seconds.
- **Event order.** The queue is ordered by (time, class, sequence). At one millisecond:
  1. session changes;
  2. orders reaching the exchange;
  3. agent decisions;
  4. L2 snapshots.

  Within a class, events run in the order they were scheduled.
- **What an agent sees.** A decision at time `t` gets a `View` built by the harness, never the book:
  - the newest public market record at or before `t - data_delay_ms`;
  - its own orders, fills, cash and position as known at that same time.

  The view records which market record it used (`seen`). The tests check `seen <= t - data_delay_ms` for every decision.
- **When it acts.** The agent's orders and cancels reach the exchange at `t + reaction_delay_ms`.
- **No look-ahead.** The tests add an agent that first acts at 200 s. Every trade before 200 s stays identical.

**Information levels** (`information`):

| Level | The agent sees |
| --- | --- |
| `trades` | Last trade price and market volume |
| `l1` | Also the best bid and ask with sizes, and the indicative auction price during a call |
| `l2` | Also the levels of the newest L2 snapshot at or before `t - data_delay_ms` |

**Randomness.**

- Each agent has its own `random.Random`, seeded from the run seed and the agent's position: the first 8 bytes of `sha256("quanta-marketsim/<model>/<seed>/<index>")`, unless the agent sets `seed`.
- Adding an agent never changes another agent's stream.
- Agents draw only `random()` and `randint`. Exponential waits are `round(-mean * ln(1 - u))` milliseconds, at least 1.
- A replay is bit-for-bit on the same build. The quotes use floating point and `math.log`, so another platform's libm could, rarely, round one quote differently.

## Participants

Every agent has the PRD §5.2 C settings:

| Setting | Field | Meaning |
| --- | --- | --- |
| Starting capital | `capital` | Currency units; `capital × price_scale` price units |
| Inventory limit | `max_inventory` | Largest absolute position, in shares, counting open orders on that side |
| Order frequency | `interval_ms`, `arrival` | Time between decisions: fixed, or exponential with that mean (`poisson`) |
| Risk tolerance | per model | Avellaneda–Stoikov `gamma`, Almgren–Chriss `risk_aversion`, signal traders' `max_inventory` |
| Execution policy | `execution` | `aggressive` (market orders) or `passive` (limit at the near touch) |
| Strategy parameters | per model | See each model below |
| Information | `information`, `data_delay_ms` | See [Time and causality](#time-and-causality) |
| Reaction delay | `reaction_delay_ms` | Decision to arrival at the exchange |
| Randomness seed | `seed` | Optional; derived from the run seed otherwise |
| Open orders | `max_open_orders` | More are refused (`OPEN_ORDER_LIMIT`, 114) |

**Buying power** is checked at decision time: capital plus cash, less the cost of open buy orders, must cover the new order at the observed price. Two consequences:

- a market buy can overdraw by its slippage;
- short sales are limited only by `max_inventory`.

Each agent is one book participant (`participant = index + 1`). The retail agent stands for a crowd of independent accounts, so its orders may trade with each other. This happens notably in auctions.

### Market makers

Both makers quote `size` on each side at every decision, in every phase except halted and closed.

- They keep a resting quote whose price is still wanted, and cancel and replace the others.
- A side that would take the position past `max_inventory` is not quoted.
- The price they quote around is the observed mid; failing that, the indicative auction price, then the last trade, then the reference price.

**Symmetric quoter** (`symmetric_maker`): bid `floor(mid - h)` and ask `ceil(mid + h)` on the tick, where `h = half_spread_ticks × tick`.

**Avellaneda–Stoikov** (`avellaneda_stoikov`): Avellaneda, M. and Stoikov, S. (2008), "High-frequency trading in a limit order book", *Quantitative Finance* 8(3), 217–224. The variant is the paper's finite-horizon approximation with constant σ and k:

- reservation price `r = s − q γ σ² (T − t)`;
- total spread `δa + δb = γ σ² (T − t) + (2/γ) ln(1 + γ/k)`;
- quotes `r − spread/2` and `r + spread/2`, the bid rounded down and the ask up to the tick, and always at least one tick apart.

| Symbol | Field | Unit |
| --- | --- | --- |
| s | observed mid | price units |
| q | position known to the agent | shares |
| γ | `gamma` | risk aversion, per price unit and share |
| σ | `sigma` | price units per √second; configured, not estimated |
| k | `k` | order-arrival decay, per price unit |
| T − t | from the decision to the end of continuous trading | seconds, floored at 0 |

The inventory skew of the reservation price is the inventory penalty. The tests compare every quote the agent sent against the closed form on its own view.

### Institutional execution agents

Each works a parent order:

- `side`, `quantity`;
- between `start_s` and `end_s`, seconds from the simulation's start.

They act only in continuous trading. A slice that falls in a call or a halt is carried to the next slice.

Child quantities are cumulative targets rounded to whole lots: `child_j = R(L·F_j) − R(L·F_(j−1))`, where:

- `L` is the parent in lots;
- `F_j` is the cumulative fraction after slice j;
- `R` rounds half up, in exact rational arithmetic.

The children therefore sum to the parent exactly.

| Agent | Kind | Schedule |
| --- | --- | --- |
| TWAP | `twap` | `F_j = j / N`, N = `slices` |
| VWAP | `vwap` | `F_j = Σ_(i≤j) w_i / Σ w`, weights `profile` (one slice per weight) |
| Implementation shortfall | `implementation_shortfall` | Almgren–Chriss holdings below |
| POV | `pov` | Own volume `= ρ / (1 − ρ) × others' volume` since it started, rounded down to lots |

**Almgren–Chriss.** Almgren, R. and Chriss, N. (2000/2001), "Optimal execution of portfolio transactions", *Journal of Risk* 3(2), 5–39. The discrete-time optimal trajectory with linear impact is:

- holdings `x_j = X sinh(κ (T − t_j)) / sinh(κ T)`, with `t_j = j τ` and `τ = T / N`;
- `κ` from `cosh(κ τ) = 1 + κ̃² τ² / 2`, where `κ̃² = λ σ² / η̃` and `η̃ = η − γ τ / 2`;
- the fields are `risk_aversion` (λ), `sigma` (σ), `eta` (η, temporary impact) and `gamma` (γ, permanent impact);
- `η̃ ≤ 0` is refused;
- λ = 0 gives the straight line, which is TWAP. The tests check that λ → 0 tends to it.
- The ratio is computed as `exp(−κ t_j) expm1(−2κ(T − t_j)) / expm1(−2κT)`: the same value, without overflow when κT passes about 710.
- T is the window, cut at the session's last millisecond.

**POV.** POV's rate is a share of total volume, own volume included. With ρ = 0.1, the agent targets 1 share for every 9 traded by others. Its decision every `interval_ms` tops its volume up to that target; the end of the window ends the order.

**Execution policies:**

- *Aggressive*: each decision sends a market order for `target − filled − open`.
- *Passive*: each decision cancels the open child and posts `target − filled` at the near touch. At `end_s`, the remainder is sent as a market order (TWAP, VWAP and IS).

### Signal traders

Momentum (`momentum`) and mean reversion (`mean_reversion`) keep the mids they have observed themselves, so their history is as delayed as their data.

- **Momentum** buys `size` after a rise of `threshold_bps` over `lookback_ms` and sells after a fall of the same size.
- **Mean reversion** sells when the mid is `threshold_bps` above the average of its observed mids over `lookback_ms`, and buys when it is that far below.

Both act only in continuous trading and stay within `max_inventory`.

### Retail flow

`retail` arrives as a Poisson process with mean gap `interval_ms`. Each arrival:

- buys with probability `buy_share`;
- sends `1..max_lots` lots;
- sends a market order with probability `market_share`, in continuous trading only;
- otherwise sends a limit order offset from the price by a uniform number of ticks in `[−max_offset_ticks/4, max_offset_ticks]`. A negative offset is marketable.

Limit orders older than `order_ttl_ms` are cancelled. Every arrival makes the same draws, whatever it then sends, so one decision never shifts the next one's stream.

## Sessions

The session (`session`) runs these phases in order:

| Phase | From | Orders | Matching |
| --- | --- | --- | --- |
| `pre_open` | 0 | Limit and market orders join the call | None; the indicative price is published at each snapshot |
| `continuous` | `pre_open_s` (opening uncross) | All agent order types | The M9 book |
| `auction` | an on-demand auction, a volatility interruption or a reopening | As `pre_open` | Uncross at the end of the call |
| `halted` | a scheduled halt or the circuit breaker | New orders refused (`HALTED`, 102); cancels accepted | None; resting orders stay in the book |
| `closing_auction` | `pre_open_s + continuous_s` | As `pre_open` | Uncross at the end |
| `closed` | after the closing uncross | Refused (`SESSION_CLOSED`, 101) | None; every open order is cancelled with 101 |

**Transitions:**

- With `pre_open_s = 0`, trading starts continuous.
- With `closing_auction_s = 0`, the market closes at the end of continuous trading.
- Entering any call from continuous trading or a halt moves every resting order out of the book into the call. Each order keeps its arrival number as its time priority.
- On-demand auctions (`session.auctions`: `at_s`, `call_s`) and scheduled halts (`session.halts`: `at_s`, `duration_s`) apply only during continuous trading. At any other time they are skipped.
- A halt ends in a reopening auction lasting `market.reopen_auction_s`.
- The closing call takes over any auction or halt still running at its start.

### Price bands, volatility interruptions and the circuit breaker

| Rule | Field | Reference | Effect |
| --- | --- | --- | --- |
| Static band | `static_band_bps` | The last auction price, else `reference_price` | A limit price outside `reference ± reference × bps / 10 000` (integer division) is refused (`PRICE_BAND`, 104), in every phase |
| Volatility interruption | `volatility_band_bps`, `volatility_auction_s` | The last trade, else the static reference | See below |
| Circuit breaker | `circuit_breaker_bps`, `halt_s`, `reopen_auction_s` | `reference_price` | See below |

**Volatility interruption.** Before a marketable order trades in continuous trading, the harness walks the book's full depth to find the worst price the order would print at. If that price is outside the band:

1. the market enters an `auction` for `volatility_auction_s`;
2. a limit or market order joins the call;
3. an IOC is refused (`VOLATILITY_INTERRUPTION`, 105).

**Circuit breaker.** A continuous trade beyond the band halts the market for `halt_s`, followed by a reopening auction. It triggers at most once per simulation.

Each band can be switched off with `null`.

## Call auctions

`auction.uncross` chooses the clearing price over every tick from the lowest to the highest limit price in the call. The rules apply in this order:

1. **Volume.** Maximise `V(p) = min(D(p), S(p))`, where:
   - `D(p)` is market buys plus buy limits at or above p;
   - `S(p)` is market sells plus sell limits at or below p.
2. **Imbalance.** Minimise `|D(p) − S(p)|`.
3. **Market pressure.**
   - If every remaining price has `D > S`, take the highest.
   - If every one has `D < S`, take the lowest.
4. **Reference price.** Otherwise take the remaining price nearest the reference price, and the lower of two equally near.
   - The reference is the last trade, else the static reference.
   - When the remaining prices form a range that contains the reference, the reference itself is chosen, even if no order names it.

**Edge cases:**

- **Market orders only.** A call of market orders only crosses at the reference price.
- **No volume.** If V is 0 at every price, nothing trades and the orders carry over.
- **Bands.** The auction price lies within the limits that passed the static band, so it is never outside it. The dynamic band does not apply to auctions.
- **Search cost.** D and S change only at limit prices, so the search evaluates each limit and each gap between two limits once. The test oracle applies the four rules literally to every tick.

**Allocation.** At the clearing price, allocation is by price-time priority, on both sides and under either matching rule:

1. market orders first;
2. then better limits;
3. then earlier arrival.

The side with less eligible quantity fills completely. Prints pair buyers and sellers in that order.

**Residual.** What is left after an uncross never crosses: maximal volume implies it, and the harness asserts it. Then:

- after an opening, intraday, volatility or reopening auction, limit remainders re-enter the continuous book in priority order (buys, then sells), with no trades;
- market remainders are cancelled (`AUCTION_UNFILLED`, 106);
- after the closing auction, every remainder is cancelled (`SESSION_CLOSED`, 101).

### Executing an uncross

Each pair (buyer, seller, quantity) goes through the empty book as two events:

1. a buy limit of that quantity at the clearing price, which rests;
2. a sell limit of the same quantity and price, which fills it.

The tape records such prints with `aggressor = 0` and the auction's kind as `venue`: `opening`, `intraday`, `volatility`, `reopening` or `closing`. Continuous prints have `venue = continuous` and the aggressor's side.

### Hand-computed books

`test_market_auction.py` works seven books by hand, with a D/S/V/imbalance table in each:

- one decided by volume;
- one by imbalance;
- one by market pressure;
- one by the reference price with opposite imbalances;
- one by the reference inside a zero-imbalance range;
- the tie-break;
- market-only and empty calls.

Random books are checked against the literal rules, and their residuals against crossing.

## Analytics

`GET …/analytics` reports these figures, measured on the simulated book and labelled simulated.

**Execution agents.** Here s = +1 for a buy and −1 for a sell, and costs are positive when they hurt.

| Figure | Definition |
| --- | --- |
| Arrival mid | The book's mid when the agent first decided, before any delay |
| Slippage | `s (average fill price − arrival mid) / arrival mid`, bps |
| Spread cost | `Σ q s (price − mid before the fill's event) / (filled × arrival mid)`, bps; auction prints count 0 |
| Permanent impact | `s (mid 60 s after the last fill, capped at the end of continuous trading − arrival mid) / arrival mid`, from the snapshots |
| Temporary impact | Slippage − permanent impact: the part that reverted |
| Immediate impact | q-weighted `s (mid after − mid before)` of the agent's aggressive fills |
| Fill rate | Filled / parent quantity |
| Participation | Filled / market volume from arrival to the last fill |
| Square-root reference | `Y σ √(Q/V)`, bps |

**Participants.** Cash, position, mark, P&L and equity, peak absolute inventory, orders, fill rate, and outcomes by reason code.

**Market.** Trades, volume by venue, VWAP, high and low, average quoted spread, session volatility, auctions and interruptions.

**Square-root model.** This is a reference curve, not a fitted model. Its assumptions are stated in every report:

- `Y = 1`;
- σ is measured: the standard deviation of log changes in the continuous-session snapshot mid, times the square root of their number;
- V is the session's total simulated volume.

The curve is given at participations from 0.1% to 20%.

**Mark.** The mark is the last trade, which is the closing auction price when there is one, or `reference_price` if nothing traded. P&L is `cash + position × mark` in price units. Equity is capital plus P&L. The tests recompute every participant's cash, position and trade P&L from the tape:

- `capital + cash + position × mark = capital + Σ trade P&L` holds exactly, in integers;
- positions and cash each sum to zero over all participants.

## Limits

Refusals before a run return 422 with `{"code", "reason", "message"}`. A configuration a model could not run is refused by validation, also with 422, before anything runs: an Almgren–Chriss schedule with η̃ ≤ 0 or a κ that is not finite, a shortfall window that starts after the session, or a VWAP profile whose weights sum to 0. Order-level refusals appear in each participant's `outcomes`, as `rejected:<code>`, `cancelled:<code>` or `refused:<code>`. Codes below 100 are the book's ([ORDER_BOOK.md](ORDER_BOOK.md#reason-codes)).

| Limit | Value | Code |
| --- | --- | --- |
| Agents per simulation | 24 | `AGENT_LIMIT` 111 |
| Session length | 4 h | `SESSION_LIMIT` 112 |
| L2 snapshots | 5 000 | `SNAPSHOT_LIMIT` 113 |
| Events per simulation (`max_events`) | at most 150 000; default 100 000 | `EVENT_LIMIT` 110 |
| Events the agents would need (estimate) | at most `max_events` | `EVENT_LIMIT` 110, before running |
| Open orders per agent | `max_open_orders`, at most 200 | `OPEN_ORDER_LIMIT` 114 |
| Fills per book event | 10 000 (engine) | `FILL_LIMIT` 36 |
| Stored simulations per owner | 50; 10 for a guest | HTTP 409 |
| Stored result bytes | The owner's data byte quota ([DATA_LAB.md](DATA_LAB.md#deletion-quota-and-blob-collection-m5)) | HTTP 409 |

**Events.** An event is any change to the book or a call:

- submits;
- cancels, including moving orders into a call and closing;
- auction prints;
- residual re-entries.

Refusals are not events.

**The event budget.** If a run spends its budget anyway, it stops there:

- `stopped` is `{"code": 110, "reason": "EVENT_LIMIT", "time_ms", "detail"}`;
- the result holds what happened until then;
- the stop is deterministic, so the same configuration stops at the same event.

**Self-trade prevention is deferred.** A per-book option needs:

- a new configuration field, which changes `qs_book_config` and the log header (ABI 3, log format 2);
- rules for two cases M9 does not define:
  - an aggressor whose own order sits inside a pro-rata round;
  - FOK pre-checks that must stay all-or-nothing.

M10's agents do not need it:

- makers never cross their own quotes;
- execution agents work one side;
- the retail agent is a crowd whose internal matches are trades between different people.

The proposed rule for a later milestone:

- the modes cancel-newest, cancel-oldest and cancel-both;
- checked before each price-time fill and before each pro-rata round;
- a new cancellation reason;
- a FOK pre-check that stops counting at the first tier holding the aggressor's own order.

**Not modelled:** fees; more than one instrument; hidden, iceberg, stop or pegged orders from agents; estimated σ and k; latency that differs per data feed.

## HTTP API

The routes sit under the existing simulator prefix, so the `/api/v1/simulator` no-store rule in `core/http.py` already covers them. Every route is owner-scoped: another owner's simulation is a 404. Creating, replaying and deleting share a rate limit of 20 per minute.

| Method | Path | Returns |
| --- | --- | --- |
| GET | `/api/v1/simulator/markets/defaults` | The default configuration, agent kinds, limits and codes |
| POST | `/api/v1/simulator/markets` | Runs a `SimulationConfig` and stores it (201): id, versions, digests, headline |
| GET | `/api/v1/simulator/markets` | The owner's simulations |
| GET | `/api/v1/simulator/markets/{id}` | Configuration, phases, auctions, arrivals, accounts, order outcomes |
| GET | `/api/v1/simulator/markets/{id}/tape?offset&limit` | Trades, at most 5 000 a page |
| GET | `/api/v1/simulator/markets/{id}/snapshots?offset&limit` | L2 snapshots, with the indicative price during a call |
| GET | `/api/v1/simulator/markets/{id}/analytics` | The analytics report |
| POST | `/api/v1/simulator/markets/{id}/replay` | Runs it again: `identical` and both digests |
| DELETE | `/api/v1/simulator/markets/{id}` | Deletes the simulation (204), and its result file when no other simulation names it |

**Synchronous.** A simulation runs in the request, within the limits above. The M3 job queue is bound to research runs: one job per run, and one active job per owner. A simulation queued there would block its owner's research runs, so, as for the risk lab, it is left for later.

**Storage.** There is no new table. Each simulation is one M1 `Artifact`:

- `kind` and `producer_kind` are `market_simulation`, and `producer_id` is the simulation id;
- `provenance` holds the configuration, seed, versions, digests and headline numbers;
- the result document (tape, snapshots, auctions, phases, accounts) is canonical JSON at `STORAGE/simulations/<sha256[:2]>/<sha256>`, checked against the row's SHA-256 on every read; `storage_ref` is that path relative to `STORAGE`.

The research artifact queries filter on their own producer kinds, so they never list simulations.

**Deletion and quota (M13).** One configuration and seed give one result file, which simulations of one owner or several can share. Deleting a simulation deletes its row, then its file only when no simulation names that SHA-256. Storing and collecting hold the data lab's blob guard, so a file is never collected between another simulation's write and its commit. Stored results count toward the owner's data byte quota, each distinct file once; a result the owner already keeps costs nothing more. The count cap is checked before a run, the byte quota after it and before anything is written. `GET /api/v1/data/usage` reports `bytes.simulations` and `counts.simulations`. See [LABS_OPERATIONS.md](LABS_OPERATIONS.md#caps-and-quotas).

## Web interface

M13 added the lab pages of PRD §5.3 in `frontend/src/features/marketsim/`. They sit at `/simulator/markets`, next to the API prefix, and the sidebar lists **Market Simulator** under Trading Simulator. The paper-trading terminal at `/simulator` is unchanged. Every view carries the label "Simulated — not market data, not actual performance" and the result's own label.

- **`/simulator/markets`** lists the stored simulations and holds the run form. The form starts from `/defaults` and edits the run, market, session (with on-demand auctions and halts), output and agents; an agent is added from a template per kind. Beside it the published limits are shown against this run, and the refusals the run would meet are predicted with their codes (`checkLimits`, which mirrors the server's estimate). The server still decides: a 422 refusal is shown with its reason and code, as in `SESSION_LIMIT 112`, and nothing is stored.
- **`/simulator/markets/{id}`** opens a stored run. A run is a stored tape, so the replay moves through the stored L2 snapshots: first, back 10, back 1, play and pause at 1×, 5×, 20× or 60× snapshots per tick, forward 1 and 10, last, and a slider. Clicking a phase or an auction jumps there. As of the cursor the page shows:
  - the price chart, mid with trades up to the cursor and later trades greyed, with call phases and halts shaded;
  - the L2 ladder with cumulative depth, spread, imbalance and the indicative price during a call;
  - the trade tape, newest first;
  - each participant's inventory and P&L, rebuilt from the tape and marked at the last trade, as the server marks the final accounts;
  - the session and auction timeline.

  The whole-run panels are the P&L and inventory paths per agent (eight at most, in the tables beyond that), order outcomes with their codes, execution analytics with the square-root reference curve, auctions, phases and the analytics definitions. **Verify by re-running** calls the replay route and shows whether the digests match.

Times are a session clock (T+mm:ss from the session start), never a date. **L3 is not shown:** a stored result keeps L2 snapshots and a per-agent order summary, not the book log, so individual orders and queue positions cannot be rebuilt in the browser. Replay stepping, L2 aggregation, participant state, limit checks and code messages are in `features/marketsim/model/`, tested in `marketsim.test.ts`; the client, which keeps the 422 refusal's `code` and `reason`, is tested in `api/client.test.ts`. The pages have no delete button yet; the DELETE route is API-only.

## Tests

| Property | Test |
| --- | --- |
| Avellaneda–Stoikov reservation price and spread equal the closed form on hand values | `test_market_models.py` |
| TWAP, VWAP, POV and Almgren–Chriss schedules match their formulas; λ → 0 is TWAP | `test_market_models.py` |
| Clearing price and volume on hand-computed books, including ties | `test_market_auction.py` |
| One seed gives identical tapes, snapshots, analytics and digests; a stored configuration replays bit for bit | `test_market_sim.py` |
| Agents see only the past; adding a later agent leaves earlier trades unchanged | `test_market_sim.py` |
| Cash plus inventory at the mark equals capital plus trade P&L for every participant | `test_market_sim.py` |
| The M9 invariants hold after every book event of a simulation, and the C++ book matches the Python reference on all of them, under both matching rules | `test_market_sim.py` |
| Agents follow their models: AS quotes, schedule targets, POV participation | `test_market_sim.py` |
| Session phases, auctions, halts, bands, volatility interruptions and the circuit breaker | `test_market_sim.py` |
| Hard limits refuse with their codes; the event budget stops a run deterministically | `test_market_sim.py` |
| API: create, list, pages, analytics, replay, ownership, limits, storage | `test_market_sim.py` |
| The fill cap, in C++ and against the reference | `test_orderbook.cpp`, `test_orderbook.py` |
