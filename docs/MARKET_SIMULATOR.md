# Market simulator: participants, impact, auctions and market making

Milestone M10 of the advanced labs ([gap analysis §8](ADVANCED_LABS_GAP_ANALYSIS.md#phase-4-institutional-market-simulator); PRD [§5.2](ADVANCED_LABS_PRD.md) C–F, §5.4, §5.5 and §14 "Market simulator"). It runs seeded, causal agents around one [M9 order book](ORDER_BOOK.md), with trading sessions, call auctions, price bands, volatility interruptions and halts, and reports execution cost and impact measured on the simulated book.

**Everything here is simulated.** Every report, page and summary carries `simulated: true` and a label saying the market is synthetic agents on a simulated book: not market data, not a forecast, not actual performance.

The paper-trading simulator (`docs/SIMULATOR.md`), its engine functions and its stored runs are unchanged. M10 adds no table and no migration.

Build-queue item 10 (PRD §5.2D "Adverse selection" and "Order-flow imbalance", §5.4 exercise 2) adds [order-flow imbalance, mark-outs and adverse selection](#order-flow-imbalance-and-adverse-selection) to the analytics. They are computed when a report is asked for and change no simulation, tape or digest.

Build-queue item 5 of [ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md) (market model 2) adds [fees](#fees), [every order type](#order-types) to the agents, amends, [the scripted user](#the-scripted-user), [pegged orders](ORDER_BOOK.md#pegged-orders) in the book, the [L3 view](#l3) and candles. It also adds no table and no migration.

PRD §5.3's start/pause/resume/step controls are met by deterministic batch runs plus replay of the stored tape, by user decision.

| Path | Role |
| --- | --- |
| `backend/quanta/domain/marketsim/config.py` | The configuration, its hard limits, the refusal codes, `MARKET_MODEL_VERSION` |
| `backend/quanta/domain/marketsim/models.py` | Avellaneda–Stoikov, TWAP, VWAP, POV, Almgren–Chriss and square-root formulas |
| `backend/quanta/domain/marketsim/auction.py` | Call-auction uncrossing: `uncross` runs in the C++ engine (`backend/engine/src/auction.cpp`, `qs_auction_uncross`); `reference_uncross` is the Python reference it is tested against |
| `backend/quanta/domain/marketsim/agents.py` | The participants and what they see |
| `backend/quanta/domain/marketsim/simulation.py` | The discrete-event harness |
| `backend/quanta/domain/marketsim/analytics.py` | Cost, impact and participation reports |
| `backend/quanta/domain/marketsim/microstructure.py` | Order-flow imbalance, the imbalance table, mark-outs and the spread decomposition |
| `backend/quanta/domain/marketsim/l3.py` | The L3 view, rebuilt from the stored book log |
| `backend/quanta/services/market_sim.py` | Storage as M1 artifacts, ownership, replay |
| `backend/quanta/api/routes/market_sim.py` | `/api/v1/simulator/markets/…` |
| `backend/tests/test_market_models.py` | The closed forms on hand values |
| `backend/tests/test_market_auction.py` | Hand-computed auctions and a brute-force oracle |
| `backend/tests/test_market_sim.py` | Reproducibility, causality, reconciliation, invariants, sessions, limits, API |
| `backend/tests/test_market_sim_orders.py` | Fees, order types, the scripted user, L3, and market-model-1 compatibility |
| `backend/tests/test_market_sim_microstructure.py` | OFI, the regression, mark-outs, the imbalance table, phases, invariance |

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
| `market_model_version` (2) | `config.MARKET_MODEL_VERSION` | Agent behaviour, session or auction rules, the random streams, the book's rules or the result's columns change |
| `book_rules_version` (3) | `QS_BOOK_RULES_VERSION` | The book's matching rules change ([ORDER_BOOK.md](ORDER_BOOK.md#the-event-log-and-replay)) |
| `engine_abi` (5) | `QS_ABI_VERSION` | The C interface changes |

**Engine ABIs 3 and 4.** ABI 4 widened the book's configuration for self-trade prevention, and ABI 5 added `qs_auction_uncross` when the call-auction uncross moved into the C++ engine. Neither changed a price, a print or an allocation. The ABI number is a field of the result document, so a run stored under an older ABI has a different `result_sha256` from its replay today. The replay re-hashes its document with the ABI the run recorded: if that matches, the run is reported `identical`, with for example `engine_abi: {recorded: 3, replayed: 5}`. Any other difference is still reported.

**Market model 1.** Version 2 (build-queue item 5) added fees, every order type, amends, the scripted user, pegged orders (book rules 3) and the stored book log. The agents' random streams are named by `STREAM_VERSION` (1), not by the model version, so a version-1 configuration draws the same numbers under version 2, and with no fees and the default order types it gives the same tape. Results stored under version 1 still load, page and report: their trades have no fee columns (read as 0), their accounts no fees, and their L3 view says it is not available. A replay of a version-1 result is refused (409), like any replay under another model version; run the configuration again instead.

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
| Risk tolerance | `max_loss`, and per model | Every kind: an optional loss limit, a fraction of capital (below). Per model: Avellaneda–Stoikov `gamma`, Almgren–Chriss `risk_aversion` |
| Execution policy | `execution` | `aggressive` (taking orders) or `passive` (resting at the near touch); the [order types](#order-types) are set per agent |
| Strategy parameters | per model | See each model below |
| Information | `information`, `data_delay_ms` | See [Time and causality](#time-and-causality) |
| Reaction delay | `reaction_delay_ms` | Decision to arrival at the exchange |
| Randomness seed | `seed` | Optional; derived from the run seed otherwise |
| Open orders | `max_open_orders` | More are refused (`OPEN_ORDER_LIMIT`, 114) |

**Buying power** is checked at decision time: capital plus cash, less the cost of open buy orders, must cover the new order at the observed price. Two consequences:

- a market buy can overdraw by its slippage;
- short sales are limited only by `max_inventory`.

**Loss limit (`max_loss`).** Optional for every agent kind, as a fraction of `capital` in (0, 1]. At each decision the agent's loss is marked to its price hint (mid, then indicative, then last, then reference), before fees. Once the loss reaches `max_loss × capital`, the breach is permanent:
- every open order is cancelled at each decision;
- only orders that bring the position toward zero are sent (no stops);
- the agent still decides, so its random stream advances exactly as without a limit.

The account then reports `max_loss` and `stopped_out_ms`, the breach time or null. Unset, the field is left out of the configuration and the account, so stored configurations and results keep their digests.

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

### Signal agent: external signals and registered models

`signal` is the external signal input (PRD §5.2C). Its `points` are a schedule of target positions, each `{at_ms, target}`:
- times strictly increasing and within the session;
- targets in shares, at most `max_inventory` in absolute value and multiples of the lot size.

At each decision the agent takes the latest target it can see, at or before `time − data_delay_ms` (0 before the first point), and trades toward it, at most `size` per decision, in whole lots:
- **Aggressive** execution takes with its `aggressive_type` and counts its working orders.
- **Passive** execution cancels and re-rests at the near touch.

It acts only in continuous trading and stays within `max_inventory` and its buying power.

**A registered model as a participant.** `POST /api/v1/simulator/markets/signal-agent` builds such an agent from one of the caller's model versions (PRD §6.2E: Staging is "available for controlled simulation").
- **Which versions.** The version must be in Staging or Production-ready. Otherwise the answer is 409; another owner's version, or an unknown one, is 404.
- **How the schedule is made.**
  1. The version's frozen strategy code and parameters run in the sandbox on the bars of the dataset version it was trained on, verified by digest.
  2. The long or flat signal of bar t sets the position over bar t + 1, as in the research backtest.
  3. The last `bars` bars become points `bar_ms` apart from `start_ms`, holding `quantity` shares while long.
- **Provenance.** The answer's `source` names the model, the version, its stage, its dataset version and the SHA-256 of the signals.
- **What it stores.** Nothing: the caller adds the agent to a configuration. The schedule is part of that configuration, so a stored run replays identically after the model is demoted or archived.
- **What such a run measures.** The cost and market impact of executing the model's position changes in a simulated market. The signals come from the model's own dataset and the prices from the simulation, so the run says nothing about the model's returns.

### Retail flow

`retail` arrives as a Poisson process with mean gap `interval_ms`. Each arrival:

- buys with probability `buy_share`;
- sends `1..max_lots` lots;
- sends a market order with probability `market_share`, in continuous trading only;
- otherwise sends a limit order offset from the price by a uniform number of ticks in `[−max_offset_ticks/4, max_offset_ticks]`. A negative offset is marketable.

Limit orders older than `order_ttl_ms` are cancelled. Every arrival makes the same draws, whatever it then sends, so one decision never shifts the next one's stream.

### Order types

Each agent kind can use these order types ([ORDER_BOOK.md](ORDER_BOOK.md#order-types)). The defaults reproduce market model 1: limit quotes, market orders and limit orders.

| Agent | Fields | Types |
| --- | --- | --- |
| Market makers | `order_type`, `display`, `peg_offset_ticks`, `amend` | `limit`, `post_only`, `iceberg`, `hidden`, `peg_primary` |
| Execution agents | `passive_type`, `aggressive_type`, `limit_ticks`, `display`, `amend` | passive: `limit`, `post_only`, `iceberg`, `hidden`, `peg_primary`, `peg_midpoint`; aggressive: `market`, `ioc`, `fok` |
| Signal traders | `aggressive_type`, `limit_ticks`, `stop_ticks`, `display` | `market`, `ioc`, `fok`, `stop`, `stop_limit` |
| Retail flow | `passive_type`, `aggressive_type`, `limit_ticks`, `display` | as execution agents; the market share uses `aggressive_type` |

- **IOC and FOK** are priced `limit_ticks` beyond the far touch the agent observed.
- **Icebergs** show `display` (one lot if unset), at most the order.
- **Stops.** A signal trader's stop triggers `stop_ticks` beyond the far touch, so it confirms the move with a trade. A stop-limit's limit is `limit_ticks` beyond its stop. A signal trader using stops cancels its waiting stop at each decision.
- **Pegs.** The reference bid and ask a peg follows are the best displayed prices of orders that are not pegged, on each side of this book. That is the simulator's own single-venue choice, not the national best bid and offer that exchange rules peg to; [ORDER_BOOK.md](ORDER_BOOK.md#pegged-orders) gives the pricing rules and the Nasdaq Rule 4703(d) and Cboe BZX Rule 11.9(c) citations. A maker's primary peg rests at the same-side reference plus `peg_offset_ticks`, which must be 0 or less: an aggressive offset could make a maker's two pegs meet. A maker keeps a pegged quote while it wants that side, since the book re-prices it. An execution agent keeps a single working peg while its size is still right. Retail caps a pegged order at the limit price it would otherwise have sent. Outside continuous trading an agent sends a limit order instead of a peg.
- **Amend** (`amend: true`). A maker moves a quote whose price changed by amending it, and an execution agent its single working order, instead of cancelling and sending a new one. The book keeps priority or not by its own rules ([ORDER_BOOK.md](ORDER_BOOK.md#amend-and-cancel)). Pegged orders cannot be amended, so `amend` with a peg is refused by validation.

**Amends in the session.** An amend reaches the exchange like any order. It is refused, and the refusal recorded as `amend_rejected:<code>`, when:

- the order is already closed (`ORDER_CLOSED`, 14);
- the market is closed (`SESSION_CLOSED`, 101) or halted (`HALTED`, 102);
- the order waits in a call, or the market is in one (`AMEND_IN_CALL`, 108);
- the new price is outside the static band (`PRICE_BAND`, 104);
- it would trade outside the dynamic band: the market enters a volatility auction, as for an arriving order, and the amend is refused (`VOLATILITY_INTERRUPTION`, 105).

The book's own refusals (tick, lot, post-only crossing, not amendable) are recorded the same way.

### Fees

`market.fees` sets a fee schedule. Fees are charged per fill, in price units, and recorded on the tape (`buyer_fee`, `seller_fee`).

| Field | Meaning | Limits |
| --- | --- | --- |
| `maker_bps` | Charged to the resting order, in bp of the fill's notional; negative is a rebate | −10 to 100, in hundredths of a bp |
| `taker_bps` | Charged to the aggressor | 0 to 100, in hundredths of a bp |
| `per_order` | Charged once, on an order's first fill, in price units | 0 to 1 000 000 |

- **Auctions.** An auction print has no aggressor, so both sides pay `taker_bps`.
- **Rounding.** A fee is `ceil(price × quantity × rate / 10 000)` in exact integers: rounded up, in the exchange's favour, so a rebate rounds toward zero.
- **No net rebate.** `maker_bps + taker_bps` must be 0 or more, so the exchange never pays out on a continuous fill.
- **Accounts.** `cash` stays the book's cash from trades alone; `fees` is what the participant paid; `pnl = cash − fees + position × mark`, and `pnl_before_fees` leaves the fees out. Agents see their cash net of fees when they check buying power.
- **Reconciliation** (PRD §14). For every participant, the fees on the tape sum to its `fees`, and its cash and position equal the sum of its fills; the tests check both. With fees at 0, a run is identical to one without the schedule.

### The scripted user

`user` adds the learner's own participant: a script of up to 200 timed instructions (`orders`). Each reaches the exchange at `at_ms`, milliseconds from the session start, with no data or reaction delay.

| Action | Fields |
| --- | --- |
| `submit` | `ref`, `at_ms`, `side`, `type` (any of the eleven), `quantity`, `price` (a peg's cap, 0 for none; 0 for market and stop orders), `stop_price`, `display`, `peg_offset_ticks` |
| `amend` | `ref`, `at_ms`, `price`, `quantity` (the new open quantity) |
| `cancel` | `ref`, `at_ms` |

- **References.** A `ref` names one submit; an amend or cancel must follow its submit in the script, at the same time or later. Every instruction must be at or before the session's end.
- **Checks.** Validation checks the script's shape only. Tick, lot, display, the price band and the session rules are checked when the instruction arrives, as for an agent, and a refusal is recorded with its code. So a learner sees why an order was refused.
- **In a call** an order joins the call if its type can (limit, market, post-only, iceberg, hidden), after the book's own checks; IOC, FOK, stop and pegged orders are refused (`NOT_IN_CALL`, 103).
- **Leaving continuous trading** (a call, a halt or the close) cancels every waiting stop and every pegged order, an agent's or the user's, with `CONTINUOUS_ONLY` (107), or `SESSION_CLOSED` at the close: neither has a price a call can use. Other resting orders move to the call as before.
- **Results.** The user is a participant like the agents, with kind `user`, its own account and outcomes. `user.orders` is the blotter: each order's status, reason, fills, average price, fees and book order ids. `user.events` is the order-event tape: `accepted`, `rejected`, `fill`, `amended`, `amend_rejected`, `cancel_rejected`, `cancelled`, `repriced`, `triggered` and `moved_to_call`, each with its time, price, quantity, open quantity and reason code.

### An external event stream

`external` adds one more participant after the agents and the scripted user: the background flow of a stream pipeline's simulator sink ([DATA_LAB.md](DATA_LAB.md#streaming-pipelines)). It has kind `external`, its own account and at most 5,000 events, in time order. Each event reaches the exchange at `at_ms` with no delay. The agents see it only through the book and the tape.

| Event | Fields | What the exchange receives |
| --- | --- | --- |
| `trade` | `at_ms`, `side`, `price`, `quantity` | An IOC order at the price |
| `quote` | `at_ms`, `bid`, `bid_quantity`, `ask`, `ask_quantity` | The stream's resting bid and ask, cancelled and replaced by the next quote. A side with no price or quantity rests nothing. |

**Mapping a stream** (`domain/data/streaming/market.py`).

- **Symbol.** One symbol is replayed: the sink's `symbol`, or the first one seen. Events of other symbols are counted and left out.
- **Time.** Each event's time from the first, divided by `time_compression`, is its time after the open. Events after the close, bars with no volume and events past the 5,000th are counted and left out.
- **Grid.** Prices go to integer price units on the tick grid and quantities to whole lots. A quote that crosses on the grid is left out.
- **Bars.** A bar becomes one print at its close, in its direction (a buy when it closed at or above its open), of its volume capped at 1,000 units.
- **Reference price.** The first mapped event sets the configuration's reference price, so the price bands sit around the stream.

**Digests.** A configuration without `external` leaves it out of its dump, so every configuration made before streams keeps its configuration and result digests (`test_streaming_market.py` pins both for the default configuration and a scripted user). With a stream, the result has an `external` block (events, trades, quotes) inside the result digest.

**Provenance.** A simulation queued from a stream run (`POST /api/v1/data/streams/runs/{id}/simulations`) records `origin`: the run id, the sink and the run's digest. `origin` is kept in the stored simulation's provenance, outside the configuration and its digest, and shown in its summary.

## Sessions

The session (`session`) runs these phases in order:

| Phase | From | Orders | Matching |
| --- | --- | --- | --- |
| `pre_open` | 0 | Limit and market orders join the call | None; the indicative price is published at each snapshot |
| `continuous` | `pre_open_s` (opening uncross) | All order types | The M9 book |
| `auction` | an on-demand auction, a volatility interruption or a reopening | As `pre_open` | Uncross at the end of the call |
| `halted` | a scheduled halt or the circuit breaker | New orders refused (`HALTED`, 102); cancels accepted | None; resting orders stay in the book |
| `closing_auction` | `pre_open_s + continuous_s` | As `pre_open` | Uncross at the end |
| `closed` | after the closing uncross | Refused (`SESSION_CLOSED`, 101) | None; every open order is cancelled with 101 |

**Transitions:**

- With `pre_open_s = 0`, trading starts continuous.
- With `closing_auction_s = 0`, the market closes at the end of continuous trading.
- Entering any call from continuous trading or a halt moves every resting order out of the book into the call. Each order keeps its arrival number as its time priority. Waiting stops and pegged orders are cancelled first (`CONTINUOUS_ONLY`, 107).
- In a call, post-only, iceberg and hidden orders wait as limits at their price. A call snapshot shows an iceberg's displayed slice and leaves hidden orders out. Their remainders re-enter the book with their own type; a triggered stop-limit re-enters as a limit.
- On-demand auctions (`session.auctions`: `at_s`, `call_s`) and scheduled halts (`session.halts`: `at_s`, `duration_s`) apply only during continuous trading. At any other time they are skipped.
- A halt ends in a reopening auction lasting `market.reopen_auction_s`.
- The closing call takes over any auction or halt still running at its start.

### Venue rules: self-trade prevention and exchange profiles

**Self-trade prevention** (`market.self_trade_prevention`): `none` (the default), `cancel_newest`, `cancel_oldest` or `cancel_both`. "Own" means the same agent; each agent, the scripted user and an external stream are separate participants.

- **Continuous trading.** The book applies it ([ORDER_BOOK.md](ORDER_BOOK.md#self-trade-prevention)). A cancelled order closes with reason 37 (`SELF_TRADE`), and its agent learns of it like any other cancellation.
- **Call phases.** A call has no matching sequence, so the check runs when an order joins the call: the arriving order meets every call order of its agent on the other side that it crosses (a market order crosses anything; limits cross when the buy price is at or above the sell price). Cancel-newest cancels the arriving order, cancel-oldest the orders it meets, in arrival order, and cancel-both all of them, each with reason 37. Orders moved into a call from the book never cross each other, because the book held no crossed orders. So an uncross never pairs an agent with itself, and its prints through the book never meet the book's own check.
- **Off.** With `none`, an agent can trade with itself, as before. The configuration leaves the field out of its stored form while it is `none`, so every earlier configuration keeps its `config_sha256`, and the book log keeps format 2.

**Exchange profiles** (`EXCHANGE_PROFILES` in `marketsim/config.py`, published by `/defaults` as `profiles`): named starting points for the venue rules. They are teaching archetypes, not any real exchange's rulebook, and every value in them is illustrative.

| Profile | Matching | Tick | Bands (static, dynamic) | Breaker | Fees (maker, taker bp) | Self-trade prevention |
| --- | --- | --- | --- | --- | --- | --- |
| `continuous_equity` | price-time | 1 | 1 000, 300 | none | −0.2, 0.3 | cancel newest |
| `pro_rata_futures` | pro-rata | 5 | 500, 200 | 700 bp, 300 s halt | 0.1, 0.1 | cancel oldest |
| `thin_market` | price-time | 1 | 2 000, 800 | none | 0, 1.0 | cancel both |
| `teaching_baseline` | price-time | 1 | none | none | 0, 0 | none |

A profile fills the market's venue fields and keeps its name as `market.profile`, a label. It never sets the instrument's reference price or price scale; the reference price moves down to the profile's tick grid. The stored configuration holds the fields themselves, so changing a profile later never changes a stored simulation or its replay. In the web form, choosing a profile fills the fields, and editing a venue field by hand clears the label.

### Price bands, volatility interruptions and the circuit breaker

| Rule | Field | Reference | Effect |
| --- | --- | --- | --- |
| Static band | `static_band_bps` | The last auction price, else `reference_price` | A limit price outside `reference ± reference × bps / 10 000` (integer division) is refused (`PRICE_BAND`, 104), in every phase |
| Volatility interruption | `volatility_band_bps`, `volatility_auction_s` | The last trade, else the static reference | See below |
| Circuit breaker | `circuit_breaker_bps`, `halt_s`, `reopen_auction_s` | `reference_price` | See below |

**Volatility interruption.** Before a marketable order trades in continuous trading, the harness walks the book's full depth to find the worst price the order would print at. If that price is outside the band:

1. the market enters an `auction` for `volatility_auction_s`;
2. an order a call accepts (limit, market, post-only, iceberg, hidden) joins the call;
3. any other order, such as an IOC or a FOK, is refused (`VOLATILITY_INTERRUPTION`, 105).

**Circuit breaker.** A continuous trade beyond the band halts the market for `halt_s`, followed by a reopening auction. It triggers at most once per simulation.

Each band can be switched off with `null`.

## Call auctions

`auction.uncross` chooses the clearing price over every tick from the lowest to the highest limit price in the call. It runs in the C++ engine (`src/auction.cpp`, PRD §5.2B). The original Python implementation stays as `auction.reference_uncross`, and the tests require the two to agree exactly: same price, rule, allocations in priority order, prints and residual. They are compared on 3,200 random books, on the edge books (empty, market-only, one-sided, the largest quantities and prices), and end to end through the pinned result digests of two default runs, each with an opening and a closing call. The rules apply in this order:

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
| Fees | Fees paid on the fills, in price units |
| Fee cost | `fees / (filled × arrival mid)`, bps |
| Total cost | Slippage + fee cost, bps |
| Permanent impact | `s (mid 60 s after the last fill, capped at the end of continuous trading − arrival mid) / arrival mid`, from the snapshots |
| Temporary impact | Slippage − permanent impact: the part that reverted |
| Immediate impact | q-weighted `s (mid after − mid before)` of the agent's aggressive fills |
| Fill rate | Filled / parent quantity |
| Participation | Filled / market volume from arrival to the last fill |
| Square-root reference | `Y σ √(Q/V)`, bps |
| Sweep at arrival | `s (average price walking the whole parent quantity through the arrival snapshot's opposite levels − its mid) / mid`, bps; none when the displayed depth is smaller than the quantity |
| Saved vs sweep | Sweep at arrival − slippage: what slicing saved against an immediate sweep (negative: it cost more) |
| Size / depth | Parent quantity / displayed depth on the opposite side at arrival |

**Participants.** Cash, fees, position, mark, P&L before and after fees, equity, peak absolute inventory, orders, fill rate, outcomes by reason code, and `adverse_selection`: mark-outs and the spread decomposition of the participant's fills ([below](#order-flow-imbalance-and-adverse-selection)). Each execution row carries its agent's `adverse_selection` too.

**Version.** The report carries `analytics_version` (2 since order-flow imbalance and adverse selection, 3 since the liquidity cost). It names the report's shape only. No analytics version is stored with a result, because every report is computed when it is asked for, so stored results need no migration: a market-model-1 or -2 result gets the new figures on its next report.

**Market.** Trades, volume by venue, fees collected, VWAP, high and low, average quoted spread, session volatility, auctions, interruptions and the liquidity cost.

**Liquidity cost.** The explicit liquidity-dependent cost model is the book walk (`marketsim/liquidity.py`): the cost of taking a quantity at once from one snapshot's displayed levels on the opposite side, in bps of that snapshot's mid. `liquidity_cost` gives the session's curve: for quantities of 5%, 10%, 25%, 50% and 100% of the mean displayed depth, the mean walk cost to buy and to sell over the continuous snapshots that can fill them, and `coverage`, the share of snapshots that can. Snapshots record the top levels only and no hidden or iceberg quantity, so displayed depth is a lower bound of real depth. Each execution agent's row gives the same walk for its whole quantity at its arrival, which shows what slicing saved against an immediate sweep.

**Square-root model.** This is a reference curve, not a fitted model. Its assumptions are stated in every report:

- `Y = 1`;
- σ is measured: the standard deviation of log changes in the continuous-session snapshot mid, times the square root of their number;
- V is the session's total simulated volume.

The curve is given at participations from 0.1% to 20%.

**Mark.** The mark is the last trade, which is the closing auction price when there is one, or `reference_price` if nothing traded. P&L is `cash − fees + position × mark` in price units. Equity is capital plus P&L. The tests recompute every participant's cash, fees, position and trade P&L from the tape:

- `capital + cash − fees + position × mark = capital + Σ trade P&L − Σ fees` holds exactly, in integers;
- positions and cash each sum to zero over all participants.

## Order-flow imbalance and adverse selection

`GET …/analytics` adds a `microstructure` section and a per-participant `adverse_selection` block. They are analytics only: computed on request from the stored result, never written back. The tests check that a report leaves the result, its tape and its `result_sha256` unchanged, and the digests of five configurations (default, two seeds, auctions and a halt, pro-rata) were compared before and after the change.

### The L1 path

- **From the book log** (market model 2). The service unpacks the stored log and replays it into a fresh book one event at a time, reading the best bid and ask with their displayed sizes after each event: `states[n]` is the L1 after the log's first n events. Every FILL report of the replay is one tape row, in order, so each fill sits on its event. If the count of fills differs from the tape, or a snapshot's `book_events` is past the log, the log is not used.
- **From the snapshots** (market model 1, or a log that is damaged or does not match). The L1 of each snapshot is the path, sampled once per `snapshot_interval_ms`. The section's `source` is then `snapshots`, its note says why, and event horizons are not reported.
- **Cost.** The replay is about 7 µs per book event: about 0.1 s for the default configuration's 10 868 events, and so about 1 s at the 150 000-event cap. It is not cached.

### Continuous trading only

The log has no clock; the snapshots do. Snapshot k counts the book events before it, so the events between snapshots k−1 and k happened in (t_k−1, t_k]. That interval is a **bar**, measured only when:

- snapshots k−1 and k are both `continuous`; and
- no phase began in (t_k−1, t_k].

So these are left out: every call (pre-open, on-demand, volatility, reopening, closing), whose moves into the call empty the book; auction prints and residual re-entries; halts, where only cancels reach the book; the close; and the events after the last snapshot of a stopped run. `ofi.excluded_bars` counts the bars left out. Consecutive measured bars form a **stretch**; no horizon or sample crosses from one stretch to the next.

### Order-flow imbalance

Cont, Kukanov and Stoikov (2014), §2.1. For consecutive L1 states (bid price Pb, bid size qb, ask price Pa, ask size qa):

```
e_n = I{Pb_n ≥ Pb_n−1} qb_n − I{Pb_n ≤ Pb_n−1} qb_n−1 − I{Pa_n ≤ Pa_n−1} qa_n + I{Pa_n ≥ Pa_n−1} qa_n−1
OFI_k = Σ e_n over the bar's events
```

| Figure | Definition |
| --- | --- |
| Empty side | An empty bid is below every price and an empty ask above every price. So a side that appears adds its size (bid) or subtracts it (ask), and one that empties subtracts its old size (bid) or adds it (ask) |
| Sign | Positive OFI is buying pressure: bids added or raised, asks taken, cancelled or lifted. Negative is selling pressure |
| Mid change | `(mid at snapshot k − mid at snapshot k−1) / tick`, in ticks; null when either side is empty at either end |
| Regression | `ΔP_k = α + β OFI_k + ε_k` by least squares with an intercept, over the bars with a mid change: slope β (the price-impact coefficient, ticks per share), intercept, R², the slope's standard error, n. β is null with fewer than three bars or no spread in OFI; R² is null with no spread in ΔP |
| Depth | Mean `(qb + qa) / 2` over the bar's two-sided states after each event; a bar without events keeps its opening state |
| Depth-normalised OFI | `OFI_k / depth_k`, and the same regression on it. In the paper's stylized book (depth D at every level) `ΔP = OFI / (2D)`, so a slope of ½ is the reference (`stylized_slope`), not a prediction |
| Series | `ofi.rows`, one row per measured bar: `start_ms`, `end_ms`, `ofi`, `depth`, `normalized_ofi`, `mid_change_ticks`, `events` |

**Deviations from the paper.** The paper measures ΔP and OFI on a 10 s grid and estimates β once per half-hour window, with average depth `AD_i` over the window, and models `β_i = c / AD_i^λ`. Here a bar is one snapshot interval (1 s by default), one β is fitted over the whole run, and depth is averaged per bar.

### The imbalance table (PRD §5.4 exercise 2)

At every two-sided L1 state i in a stretch whose state i + h is in the same stretch and has a mid:

- imbalance `ρ = (qb − qa) / (qb + qa)`, from −1 (all on the ask) to +1 (all on the bid);
- the change `(mid_(i+h) − mid_i) / tick`, in ticks.

Buckets are `[−1, −0.6)`, `[−0.6, −0.2)`, `[−0.2, 0.2)`, `[0.2, 0.6)` and `[0.6, 1]`. Each row gives the count, mean change, up, down and unchanged counts, and the hit rate: the share of samples with ρ ≠ 0 whose mid moved in ρ's direction. No move is a miss, and ρ = 0 has no direction. h is 1, 5 and 30 book events, or snapshots without the log. Samples are taken at every state, so neighbouring samples overlap and are not independent: the counts overstate the information in them.

### Mark-outs and the spread decomposition

For each continuous fill (auction prints have no aggressor and no prevailing mid; they are counted in `auction_fills` and left out), with price p, quantity q, m0 the tape's `mid_before`, m_h the mid at horizon h, the participant's own direction s (+1 bought, −1 sold) and the trade's sign d (+1 when the buyer was the aggressor):

| Figure | Definition | Sign |
| --- | --- | --- |
| Mark-out | `s q (m_h − p)`, price units; `markout_bps` is the quantity-weighted `s (m_h − p) / m0` | Positive is a gain to the participant |
| Effective spread | `d (p − m0) / m0`, bps | Positive when the taker paid more than the mid |
| Realized spread | `d (p − m_h) / m0`, bps | What the liquidity provider kept after h |
| Price impact | `d (m_h − m0) / m0`, bps | Positive when the mid moved with the trade |
| Adverse-selection share | `Σ q impact / Σ q effective`; null when the effective spread is 0 or less | |

**Identity.** `effective = realized + impact` for every fill, and so for every quantity-weighted average over the same fills. These are half-spreads: much of the literature doubles them.

**Who earns what.** The decomposition is signed by the trade, not by the participant, so both sides of one trade show the same numbers. Each participant's block splits them by role:

- **provided** (its resting order was hit): the effective spread was earned, the impact was lost to the taker's information, and its mark-out per share equals its realized spread;
- **took** (it was the aggressor): the effective spread was paid, the impact is how far the mid followed its trade, and its mark-out per share is minus the realized spread.

A trade between two orders of one participant (the retail crowd) appears on both sides.

**Horizons.**

- Event horizons, 1, 5 and 30 book events after the fill's own event: `m_h` is the mid after event n + h. They need the log.
- Time horizons, 1, 5 and 30 s: `m_h` is the mid of the first snapshot at or after the fill's time plus h. So they are exact to the snapshot interval: a 1 s horizon with 1 s snapshots is 1 to 2 s.
- A horizon that leaves the fill's stretch (a call, a halt, the close, the end of the log), or lands on an empty side, drops the fill at that horizon, counted in `dropped`. A fill in a bar where the phase changed cannot be placed in a stretch, so it is dropped at every horizon.

**Market.** `microstructure.spreads` gives the decomposition of every continuous trade once, per horizon: the liquidity providers' side of the market.

**Limitations.** The L1 is the displayed book: hidden orders, iceberg reserves and midpoint pegs move no quote until they trade, and a fill at the midpoint has an effective spread of 0. The mid is the only fair value used. Imbalance is measured at the best quotes only. One instrument, no latency between feeds.

**References.**

- Cont, R., Kukanov, A. and Stoikov, S. (2014), "The Price Impact of Order Book Events", *Journal of Financial Econometrics* 12(1), 47–88; arXiv:1011.6402. Checked against the arXiv text: e_n and OFI (§2.1), the stylized `ΔP = OFI/(2D)` (eq. 1), `β_i = c/AD_i^λ` (eq. 3), the regression with an intercept on ΔP in ticks (eq. 4), the 10 s grid and half-hour windows (§3).
- Huang, R. D. and Stoll, H. R. (1996), "Dealer versus auction markets: A paired comparison of execution costs on NASDAQ and the NYSE", *Journal of Financial Economics* 41(3), 313–357. The citation and the abstract (effective and realized spreads as execution-cost measures) are checked; the full text was not available, so their exact horizon and scaling are **not checked**. The decomposition above is the standard one, in half-spreads.

## Limits

Refusals before a run return 422 with `{"code", "reason", "message"}`. A configuration a model could not run is refused by validation, also with 422, before anything runs: an Almgren–Chriss schedule with η̃ ≤ 0 or a κ that is not finite, a shortfall window that starts after the session, or a VWAP profile whose weights sum to 0. Order-level refusals appear in each participant's `outcomes`, as `rejected:<code>`, `cancelled:<code>`, `refused:<code>` or `amend_rejected:<code>`. Codes below 100 are the book's ([ORDER_BOOK.md](ORDER_BOOK.md#reason-codes)).

| Limit | Value | Code |
| --- | --- | --- |
| Agents per simulation | 24 | `AGENT_LIMIT` 111 |
| Session length | 4 h | `SESSION_LIMIT` 112 |
| L2 snapshots | 5 000 | `SNAPSHOT_LIMIT` 113 |
| Events per simulation (`max_events`) | at most 150 000; default 100 000 | `EVENT_LIMIT` 110 |
| Events the agents would need (estimate) | at most `max_events` | `EVENT_LIMIT` 110, before running |
| Open orders per agent | `max_open_orders`, at most 200 | `OPEN_ORDER_LIMIT` 114 |
| Scripted user instructions | 200 | 422 (validation) |
| L3 levels per side in one view | 20 (default 5) | 422 |
| Fills per book event | 10 000 (engine) | `FILL_LIMIT` 36 |
| Stored simulations per owner | 50; 10 for a guest | HTTP 409 |
| Stored result bytes | The owner's data byte quota ([DATA_LAB.md](DATA_LAB.md#deletion-quota-and-blob-collection-m5)) | HTTP 409 |

**Events.** An event is any change to the book or a call:

- submits;
- cancels, including moving orders into a call and closing;
- auction prints;
- residual re-entries;
- amends.

Refusals are not events. The pre-run estimate counts two events for each scripted user instruction: the instruction, and its cancel when a call or the close comes.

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

**Not modelled:** more than one instrument; estimated σ and k; latency that differs per data feed; fee tiers by volume; self-trade prevention (above).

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
| GET | `/api/v1/simulator/markets/{id}/analytics` | The analytics report, with `microstructure` and each participant's `adverse_selection`; a damaged log degrades those to the snapshots, never the report |
| GET | `/api/v1/simulator/markets/{id}/l3?index&levels` | The [L3 view](#l3) at snapshot `index`, `levels` per side (1 to 20, default 5); 404 for an index past the last snapshot |
| POST | `/api/v1/simulator/markets/{id}/replay` | Runs it again: `identical` and both digests |
| POST | `/api/v1/simulator/markets/signal-agent` | A `signal` agent from the caller's Staging or Production-ready model version (body: `model_version_id`, `quantity`, `bar_ms`, `start_ms`, `bars`, optional `size`); stores nothing |
| DELETE | `/api/v1/simulator/markets/{id}` | Deletes the simulation (204), and its result file when no other simulation names it |

**A lab job.** A simulation runs as a lab job (`labjob`, migration 0011), within the limits above, separate from the research queue so it never blocks a research run. The create waits up to `wait` seconds and answers 201 with the stored simulation, or 202 with the job. The job can be cancelled: the engine loop stops at a safe point every 512 events, before anything is stored. Deadlines, caps and the jobs API are in [LABS_OPERATIONS.md](LABS_OPERATIONS.md#lab-jobs).

**Storage.** There is no new table. Each simulation is one M1 `Artifact`:

- `kind` and `producer_kind` are `market_simulation`, and `producer_id` is the simulation id;
- `provenance` holds the configuration, seed, versions, digests and headline numbers;
- the result document (tape, snapshots, auctions, phases, accounts) is canonical JSON at `STORAGE/simulations/<sha256[:2]>/<sha256>`, checked against the row's SHA-256 on every read; `storage_ref` is that path relative to `STORAGE`.

The research artifact queries filter on their own producer kinds, so they never list simulations.

### L3

**Rebuilt, not stored.** A market-model-2 result keeps the book's event log, compressed (`book_log`: zlib, base64), and each snapshot keeps `book_events`, the number of book events before it. The L3 view at a snapshot is the book rebuilt from that prefix of the log (`Book.load`).

- **Why.** On the default configuration the log is about 780 KB raw and about 60 KB compressed, and a rebuild takes about a millisecond. Order-level snapshots of the top five levels at every snapshot would be about 1.3 MB, three times the rest of the result. So rebuilding keeps the stored file and the quota small, and gives every level, not only the top N.
- **Digest.** The packed log sits outside `result_sha256`, because compressed bytes can differ between zlib versions. The log's own SHA-256 (`book_log_sha256`) is inside it and is checked when the log is unpacked; a log that does not match is a 500.
- **Quota.** The log is part of the stored file, so it counts toward the owner's byte quota like the rest of the result.

**What it shows.** Every resting order in the top `levels` price levels of each side, in queue order, with its order id, owner, type, price, visible quantity and queue position (the displayed tier by time, then the hidden tier; [ORDER_BOOK.md](ORDER_BOOK.md#priority)). The scripted user's orders are shown wherever they are, marked `mine` and `beyond` past the levels asked for, with their `ref`; the user's waiting stops and parked pegs are listed under `waiting`.

**Privacy.** A market-by-order feed does not show hidden size, so neither does the view. Another participant's hidden order or midpoint peg has `quantity: null` (shown as "hidden"), and an iceberg shows its displayed slice only. The user's own orders show their full open quantity.

**In a call** the orders wait in the call, not in the book, so the view returns no orders and a note; the L2 snapshot shows the call. A market-model-1 result has no log: the view returns `available: false` with a note.

**Deletion and quota (M13).** One configuration and seed give one result file, which simulations of one owner or several can share. Deleting a simulation deletes its row, then its file only when no simulation names that SHA-256. Storing and collecting hold the data lab's blob guard, so a file is never collected between another simulation's write and its commit. Stored results count toward the owner's data byte quota, each distinct file once; a result the owner already keeps costs nothing more. The count cap is checked before a run, the byte quota after it and before anything is written. `GET /api/v1/data/usage` reports `bytes.simulations` and `counts.simulations`. See [LABS_OPERATIONS.md](LABS_OPERATIONS.md#caps-and-quotas).

## Web interface

M13 added the lab pages of PRD §5.3 in `frontend/src/features/marketsim/`. They sit at `/simulator/markets`, next to the API prefix, and the sidebar lists **Market Simulator** under Trading Simulator. The paper-trading terminal at `/simulator` is unchanged. Every view carries the label "Simulated — not market data, not actual performance" and the result's own label.

- **`/simulator/markets`** lists the stored simulations and holds the run form. The form starts from `/defaults` and edits the run, market, session (with on-demand auctions and halts), output and agents; an agent is added from a template per kind. Beside it the published limits are shown against this run, and the refusals the run would meet are predicted with their codes (`checkLimits`, which mirrors the server's estimate). The server still decides: a 422 refusal is shown with its reason and code, as in `SESSION_LIMIT 112`, and nothing is stored.
- **`/simulator/markets/{id}`** opens a stored run. A run is a stored tape, so the replay moves through the stored L2 snapshots: first, back 10, back 1, play and pause at 1×, 5×, 20× or 60× snapshots per tick, forward 1 and 10, last, and a slider. Clicking a phase or an auction jumps there. As of the cursor the page shows:
  - the price chart, mid with trades up to the cursor and later trades greyed, with call phases and halts shaded;
  - the L2 ladder with cumulative depth, spread, imbalance and the indicative price during a call;
  - candles and volume built from the tape, with a bar interval to choose (1 s to 15 min, offering between 4 and 720 bars), bars after the cursor greyed;
  - indicator overlays on the candles, off by default (`model/indicators.ts`): a simple and an exponential moving average of the closes, Bollinger bands (the SMA plus and minus two population standard deviations of the same closes) and the session VWAP from every trade up to each bar's end. The period is 2 to 200 bars (default 20). The EMA uses alpha = 2/(n+1), seeded with the SMA of the first n closes. Every value uses its bar and earlier bars only, and a unit test checks that changing a later bar leaves earlier values unchanged;
  - the [L3 queues](#l3) of the top 3, 5 or 10 levels, fetched for the cursor's snapshot (while playing, once the cursor rests for 250 ms) and kept per snapshot, with others' hidden quantity shown as "hidden" and the user's orders highlighted;
  - with a scripted user, **Your orders**: the blotter with each order's state at the cursor and at the end, and the user's order-event tape to the cursor, each refusal with its code and meaning; clicking a reference jumps to the snapshot where it was sent;
  - the trade tape, newest first;
  - each participant's inventory, P&L and fees, rebuilt from the tape and marked at the last trade, as the server marks the final accounts;
  - the session and auction timeline.

  The whole-run panels are the P&L and inventory paths per agent (eight at most, in the tables beyond that), order outcomes with their codes, execution analytics with the square-root reference curve, auctions, phases and the analytics definitions. **Verify by re-running** calls the replay route and shows whether the digests match.
- Three panels, each headed "· Simulated", show the [microstructure figures](#order-flow-imbalance-and-adverse-selection):
  - **Order-flow imbalance**: the regression's slope (per 1 000 shares), R², bars and the depth-normalised slope against ½; OFI and the mid change per bar through the session; the mid change against OFI with the fitted line.
  - **Imbalance and the next mid move**: the bucket table at 1, 5 or 30 events.
  - **Adverse selection and mark-outs**: per participant that traded, at a chosen horizon, the mark-out in price units and per share, then the provided and taken decompositions, with the market's row.

  Each panel's help text states its sign convention. A report without the section says it is unavailable, and a result without the log says event horizons are unavailable. The participant and execution tables also show the 5 s mark-out per share.

- **`/simulator/markets/compare?a={id}&b={id}`** puts two stored runs side by side (PRD §5.2E; the comparison step of exercise `sim-auctions`). It shows three tables, and every row that differs is marked:
  - the market figures: trades, volume and each venue's share, VWAP, high and low, average quoted spread, session volatility and interruptions;
  - each call auction, matched by kind and occurrence: price (or no cross), volume and deciding rule;
  - every configuration setting that differs, by path.

  The page reads the stored analytics and configurations and computes nothing new (`model/compare.ts`, tested in `compare.test.ts`). The typical use: run a market once with its opening and closing calls and once without, and compare price discovery.

The run form also edits the fee schedule, each agent's order types, and the scripted user: add, edit and remove submit, amend and cancel instructions. Every agent can carry a loss limit (`max_loss`). A model version in Staging can be added as a [signal agent](#signal-agent-external-signals-and-registered-models) with **From a staging model**.

Times are a session clock (T+mm:ss from the session start), never a date. Replay stepping, L2 aggregation, participant state, limit checks and code messages are in `features/marketsim/model/`, tested in `marketsim.test.ts`; the L3 rows, OHLCV bars, user events and refusal texts are in `model/orders.ts`, tested in `orders.test.ts`; the client, which keeps the 422 refusal's `code` and `reason`, is tested in `api/client.test.ts`; the microstructure panels' data shaping (horizons, OFI series, fitted line, bucket labels, mark-out rows) is in `model/microstructure.ts`, tested in `microstructure.test.ts`. The pages have no delete button yet; the DELETE route is API-only.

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
| Fees: tape fees sum to each account's fees; cash, position and P&L reconcile with the fills; zero fees change nothing; limits refused | `test_market_sim_orders.py` |
| Every order type and amend from the agents and the user, under both matching rules: the M9 invariants after every event, and the C++ book against the Python reference | `test_market_sim_orders.py` |
| One seed and configuration give one digest, with fees, pegs and the user | `test_market_sim_orders.py` |
| Stops and pegs leave the book when continuous trading stops; the user's submits, amends and cancels; every user refusal's code | `test_market_sim_orders.py` |
| L3: the rebuilt book equals the live one at each snapshot; queue positions follow price-time priority; others' hidden quantity is withheld; calls | `test_market_sim_orders.py` |
| Market model 1: a stored version-1 result loads, pages and reports through the API, and its configuration reruns to the same tape | `test_market_sim_orders.py`, `fixtures/market_sim_v1.json` |
| The stored log counts toward the quota | `test_market_sim_orders.py` |
| Pegged orders: caps, never displayed midpoints, deterministic re-pricing, against the reference | `test_orderbook.cpp`, `test_orderbook.py` |
| Self-trade prevention: each mode in continuous trading and in a call, never a print with one agent on both sides, the old config digest and log format when off; profiles resolve to explicit fields and run; a run stored under engine ABI 3 replays `identical` | `test_market_sim_venue.py`, `test_orderbook.cpp`, `test_orderbook.py` |
| Only the engine ABI number moved the pinned result digests (ABI 4 and ABI 5) | `test_streaming_market.py` |
| The signal agent reaches each target within its limits, a later point leaves earlier events unchanged, a loss limit lets the agent only reduce its position, and only the owner's Staging model becomes an agent, whose run replays identically after the model is archived | `test_market_sim_signal.py` |
| The C++ uncross equals the Python reference on random and edge books, refuses books it cannot represent, and its C interface writes nothing on an error | `test_market_auction.py`, `engine/tests/test_auction.cpp` |
| A scripted user order rests and shows in the L3 panel | `frontend/e2e/labs.spec.ts` |
| e_n on a hand-computed book sequence (bid up and down, ask up and down, size-only changes, a side emptying and appearing); OFI, depth and mid change per bar | `test_market_sim_microstructure.py` |
| The regression recovers a known slope; degenerate inputs give null, never NaN | `test_market_sim_microstructure.py` |
| A scripted fill and a known mid path give exact mark-outs and decomposition at event and time horizons; effective = realized + impact for every participant, the scripted user included | `test_market_sim_microstructure.py` |
| The rebuilt L1 equals every continuous snapshot; fills map one to one onto the tape; bars and marks leave out calls, halts and the close | `test_market_sim_microstructure.py` |
| The imbalance table's buckets on hand states, and its determinism on a run | `test_market_sim_microstructure.py` |
| A report never changes the result, its tape or its digest; without a log, or for market model 1, the snapshots are used and event horizons are unavailable; a damaged log degrades only this section | `test_market_sim_microstructure.py`, `test_market_sim_orders.py` |
| The three panels render and switch horizons | `frontend/e2e/labs.spec.ts` |
