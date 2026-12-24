# Limit order book and matching engine

Milestone M9 of the advanced labs ([gap analysis §8](ADVANCED_LABS_GAP_ANALYSIS.md#phase-4-institutional-market-simulator)) adds a limit order book and matching engine to the C++ engine. It is separate from the paper-trading engine: that engine, its ABI functions and every stored run are unchanged. M10 drives the book with seeded agents, sessions and call auctions, and records a market-model version per simulation ([MARKET_SIMULATOR.md](MARKET_SIMULATOR.md)); M10 also added the fill cap below (rules version 2). M13 adds the interface. Build-queue item 5 of [ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md) adds [pegged orders](#pegged-orders) (rules version 3, log format 2, ABI 3). [Self-trade prevention](#self-trade-prevention) followed (log format 3 when it is on, ABI 4; rules version unchanged). The call-auction uncross then moved into the engine too (`src/auction.cpp`, `qs_auction_uncross`, ABI 5; see [MARKET_SIMULATOR.md](MARKET_SIMULATOR.md#call-auctions)).

| Part | Where |
| --- | --- |
| Engine | `backend/engine/src/orderbook.hpp`, `orderbook.cpp`; C interface in `include/quanta_sim.h` (`qs_book_*`) |
| C++ tests | `backend/engine/tests/test_orderbook.cpp` (`make -C backend/engine test`) |
| Python wrapper | `backend/quanta/engine/orderbook.py` (`Book`) |
| Python reference | `backend/tests/reference/orderbook.py`, an independent implementation of these rules, used only as a test oracle |
| Differential, property and replay tests | `backend/tests/test_orderbook.py` |

This document is the specification both implementations follow. If one of them disagrees with it, the implementation is wrong.

## Units and limits

- **Prices** are integers in the instrument's smallest price unit: for example cents, or ten-thousandths of a dollar. A price must be between 1 and 10^9 and a multiple of the book's `tick_size`.
- **Quantities** are integers in units of the instrument, such as shares or contracts. A quantity must be between 1 and 10^9 and a multiple of the book's `lot_size`.
- **Book configuration:**
  - `tick_size`, from 1 to 10^9;
  - `lot_size`, from 1 to 10^9;
  - `matching`: `0` for price-time priority, `1` for pro-rata;
  - `self_trade`: `0` for none, `1` cancel newest, `2` cancel oldest, `3` cancel both ([Self-trade prevention](#self-trade-prevention)). A zero-initialised configuration has it off.

  The configuration is fixed when the book is created.
- **No floating point.** All arithmetic is int64. A participant's cash is a sum of price × quantity products. The engine checks it for overflow. An overflow is not reachable with realistic inputs: it needs more than nine fills at the maximum price and size. If it does happen, the event fails and the book refuses every later event. A failed event may have been partly applied, so the book's views cannot be trusted afterwards; build a new book from the log.
- **Sizes.** The book keeps every event in its log, every live order, and the reports of the most recent event only. Memory grows with the length of the log.
- **Work per event** grows with the fills the event produces. An iceberg with a small display, met by a large aggressor, produces one fill and one replenishment per slice: a display of 1 lot on 10^9 lots could mean 10^9 fills in one event. Since rules version 2 the engine caps it: one event makes at most `QS_BOOK_MAX_FILLS` (10 000) fills. See [The fill cap](#the-fill-cap).
- **One thread per book.** A book handle is owned by its caller and must not be used from two threads at once. Different books are independent. The engine holds no global state.

## Events and identifiers

A book changes only through events, applied one at a time:

| Kind | Code | Fields read |
| --- | --- | --- |
| Submit | 1 | `side`, `type`, `participant`, `price`, `stop_price`, `quantity`, `display`, `peg_offset` |
| Amend | 2 | `order_id`, `price`, `quantity` |
| Cancel | 3 | `order_id` |

- Every event receives the next **event sequence number**, starting at 1, whether it is accepted or rejected.
- A submitted order's **order id is the sequence number of its submit event**. That holds even when the submit is rejected, so ids are unique and are never reused.
- Every report receives the next **report sequence number**. Report sequence numbers start at 1 and have no gaps across the book.
- Participants are integers of 0 or more. A participant's orders may trade with each other: the book has no self-trade prevention. M10 deferred it; [MARKET_SIMULATOR.md](MARKET_SIMULATOR.md#limits) gives the reasons and the proposed rule.

## Priority

- **Price first.** The best price is the highest bid and the lowest ask.
- **Two tiers at each price level:**
  - the **displayed tier**: limit, post-only and iceberg orders, primary pegs, and stop-limit orders that have triggered and are resting;
  - the **hidden tier**: hidden orders and midpoint pegs.

  The displayed tier always trades before the hidden tier at the same price.
- **Priority stamps.** Within a tier, orders are ordered by a priority stamp. The stamp comes from a book-wide counter and is taken in three cases:
  - when an order starts to rest;
  - when an amend makes it lose priority;
  - when an iceberg replenishes;
  - when a pegged order is re-priced.
- **Queue position** is an order's 0-based place in its level: the displayed tier in stamp order, then the hidden tier in stamp order.

## Matching

An incoming order is the **aggressor**. The aggressor can be a new order, an amended order whose price changed, a stop that has just triggered, or a pegged order that has just been re-priced.

- It meets the opposite side's best level while three conditions hold:
  - it still has open quantity;
  - the opposite side is not empty;
  - the level's price is marketable for it. For a buy, the level price must be at or below its limit. For a sell, at or above. Market orders and triggered stop orders accept any price.
- **Trade price.** Every trade prints at the resting order's price.
- **Order within a level.** The displayed tier trades first, in rounds, until the tier is empty or the aggressor is done. The hidden tier follows in the same way.
- **Quantity a resting order offers in a round:**
  - in the displayed tier, its visible quantity (for an iceberg, its current slice);
  - in the hidden tier, its whole open quantity.
- **Leaving the book.** An order whose open quantity reaches 0 leaves the book.
- **Iceberg replenishment.** An iceberg whose slice reaches 0 while it still has a reserve replenishes:
  - its new slice is `min(display, open)`;
  - it takes a new priority stamp, which puts it at the back of the displayed tier;
  - the engine emits a `REPLENISHED` report.

  The same aggressor can meet the replenished slice again when it reaches it in the queue.

### Price-time priority (`matching = 0`)

Each round fills the first order of the tier for `min(aggressor open, offered)`. If that order's slice is exhausted, it replenishes or leaves at once, before the next round.

### Pro-rata (`matching = 1`)

Each round shares the aggressor's open quantity `X` among every order of the tier as the tier stands when the round starts. The orders are `o_1 … o_n` in queue order and offer `a_i`, with total `A`.

- If `X ≥ A`, every order is filled for its whole offer.
- Otherwise the allocation is made in lots. Let `x = X / lot_size`, `a'_i = a_i / lot_size` and `A' = A / lot_size`. Then:
  - each order first receives `floor(x × a'_i / A')` lots;
  - the remaining `r = x − Σ floor(…)` lots go one each to the first `r` orders in queue order: **leftover lots go by time priority**.

  Since `x < A'`, each floor is at most `a'_i − 1`, so every order has room for its extra lot. Also `r < n`, so one pass over the queue is enough.
- Fills are reported in queue order, for orders whose allocation is above 0. After all of a round's fills, the orders are processed in queue order. A filled-out order leaves the book. An iceberg whose slice is exhausted replenishes and goes to the back of the tier. Then the next round starts, if the aggressor still has quantity.

Worked example: three bids at one price offer 50, 30 and 20 lots, in that queue order, so `A' = 100`. A sell of 33 lots arrives.

- Floors:
  - first bid: 33 × 50 / 100 = 16.5, so 16;
  - second bid: 33 × 30 / 100 = 9.9, so 9;
  - third bid: 33 × 20 / 100 = 6.6, so 6.
- The floors sum to 31, which leaves 2 lots. They go to the first two orders in time.
- The fills are therefore 17, 10 and 6, which sum to 33.

The engine has no minimum allocation and no top-order priority.

### The fill cap

One event makes at most `QS_BOOK_MAX_FILLS` = 10 000 fills (`MAX_FILLS` in Python), counting every fill of the event: the incoming order's, and those of the stops it releases. The count starts again at the next event.

- **Price-time.** Before each fill, if the event has already made 10 000, the fill is not made and the aggressor stops.
- **Pro-rata.** A round is never split. Before a round, if its fills (the orders whose allocation is above 0) would take the event past 10 000, the round is not started and the aggressor stops.
- **The stopped aggressor** has its open remainder cancelled with `FILL_LIMIT` (36), whatever its type: a limit order does not rest, since the book it stopped against may still cross it. An amended order stopped this way is cancelled the same way.
- **Released stops.** A stop released after the cap is reached gets `TRIGGERED`, then, if it would trade, `CANCELLED` with `FILL_LIMIT` before any fill. A stop-limit that is not marketable rests as usual.
- **FOK** stays all-or-nothing. After the quantity check, a FOK is checked against a bound on the fills it could make:
  - walk the opposite side from the best price, over whole price levels, until their open quantity covers the order;
  - count one fill per order and, for an iceberg, `1 + ceil((open − visible) / display)` slices;
  - the bound is the smaller of that count and the order's quantity in lots, since every fill is at least one lot.

  If the bound exceeds the fills the event has left, the FOK is cancelled whole with `FILL_LIMIT` and no fills. The bound can be conservative: a FOK it kills might have filled within the cap.

The cap never fails the book.

### Self-trade prevention

With `self_trade` set, an aggressor never trades with a resting order of its own participant. "Aggressor" means every order that matches: a new order, an amended order, a released stop and a re-priced peg. "Its own" means the same `participant`, whatever the resting order's type or visibility: a hidden order or an iceberg's reserve counts. What happens when the two meet depends on the mode:

| Mode | Code | The resting order | The aggressor |
| --- | --- | --- | --- |
| Cancel newest | `1` | Stays | Its open remainder is cancelled; fills it made before stand |
| Cancel oldest | `2` | Cancelled | Matching continues |
| Cancel both | `3` | Cancelled | Its open remainder is cancelled |

Each cancellation is a `CANCELLED` report with `SELF_TRADE` (37) for that order's open quantity. It moves no cash and no inventory.

- **Price-time.** The check is per order, in queue order: when the next order in the queue is the aggressor's own, the mode applies there. Orders ahead of it in the queue have already traded. The fill cap is checked first.
- **Pro-rata.** A round has no order sequence, so the check runs once, on entering a tier (the displayed tier, then the hidden tier), before any round: if the tier holds any order of the aggressor's participant, cancel-newest cancels the aggressor before it trades in that tier; cancel-oldest cancels every own order in the tier, in priority order, and the rest share the round; cancel-both does both.
- **Stopped aggressor.** Under cancel-newest and cancel-both, the aggressor stops at that point. Its remainder is cancelled with `SELF_TRADE`, whatever its type: a limit order does not rest, like an order stopped by the fill cap.
- **FOK.** A fill-or-kill is never part-matched up to its own order. Before its quantity check, if any resting order of its participant lies within its price limit, it is cancelled whole with `SELF_TRADE`, in every mode, and no resting order is touched. Otherwise matching cannot meet its own order, so the quantity and fill-bound checks below hold as written.
- **Off.** With `self_trade` = 0 a participant can trade with itself, as before; reports, views and the log are exactly what they were.

## Order types

| Type | Code | Behaviour |
| --- | --- | --- |
| Market | 1 | Takes any price until it is filled or the opposite side is empty. Its remainder is cancelled (`UNFILLED_MARKET`). Its price must be 0. |
| Limit | 2 | Matches up to its limit price. Its remainder rests in the displayed tier. |
| IOC | 3 | A limit order whose remainder is cancelled (`UNFILLED_IOC`) instead of resting. |
| FOK | 4 | A limit order that must fill completely or not at all. Before it touches the book, the engine adds up every opposite resting order at a marketable price: displayed, iceberg reserve and hidden. If that total is less than the order's quantity, the order is cancelled whole (`FOK_UNFILLABLE`) with no fills. Otherwise it matches and fills completely. |
| Post-only | 5 | Rejected (`POST_ONLY_WOULD_CROSS`) if any opposite resting order, hidden ones included, sits at a price it would trade at. Otherwise it rests like a limit order. It never trades as the aggressor and is never repriced. |
| Stop | 6 | A stop-market order. It waits outside the book until it triggers, then acts as a market order. Its price must be 0. |
| Stop-limit | 7 | Waits like a stop. When it triggers, it acts as a limit order at its `price`, and any remainder rests. |
| Iceberg | 8 | A limit order that shows `display` at a time. `display` must be from 1 lot to the order's quantity, in whole lots. An aggressive iceberg matches its whole quantity. When it rests, it shows `min(display, open)`, and it replenishes as described under [Matching](#matching). |
| Hidden | 9 | A limit order that shows nothing. It rests in the hidden tier, behind displayed orders at the same price. |
| Primary peg | 10 | Priced from the same side's reference plus `peg_offset` ticks, displayed, and re-priced when the reference moves. `price` is an optional cap. See [Pegged orders](#pegged-orders). |
| Midpoint peg | 11 | Priced at the midpoint of the reference, not displayed, and re-priced when the reference moves. `price` is an optional cap. See [Pegged orders](#pegged-orders). |

**Fields a type does not use must be 0:**

- `price`, for market and stop orders; for a pegged order it is the cap, where 0 means none;
- `stop_price`, for anything that is not a stop;
- `display`, for anything that is not an iceberg;
- `peg_offset`, for anything that is not a primary peg.

**Stop triggers.** A stop reacts only to trades.

- **Condition.** A buy stop triggers when a trade prints at or above its `stop_price`. A sell stop triggers when a trade prints at or below it.
- **At acceptance.** If the book has a last trade price that already meets the condition, the stop triggers in the same event. If the book has no trade yet, the stop waits.
- **Marking.** Each matching run records the highest and lowest price it printed. After each run, every waiting stop whose condition is met by that range is marked as triggered.
- **Release.** At the end of the event, marked stops are released one at a time, lowest order id first. Each released stop:
  1. gets a `TRIGGERED` report;
  2. runs as the aggressor;
  3. has its remainder handled by the rules of its type.

  Its trades can mark further stops. The release loop continues until no stop is marked.
- **Not in the book.** A waiting stop does not appear in L1, L2 or L3. `stops()` lists waiting stops.

### Pegged orders

PRD §5.2 lists pegged orders as optional; they were added by user decision on 2026-12-10. The cited rules describe how exchanges peg; the rows marked *engine choice* are this engine's own simplifications, not exchange conventions.

**Reference prices.** A peg follows the **reference bid** and **reference ask**: the best price of each side that holds a displayed (visible quantity above 0) order that is not itself pegged. 0 means the side has none. *Engine choice:* exchanges peg to the national best bid and offer across venues ([Nasdaq Rule 4703(d)](https://www.govinfo.gov/content/pkg/FR-2016-11-22/html/2016-28037.htm); [Cboe BZX Rule 11.9(c)](https://cdn.cboe.com/resources/regulation/rule_book/BZX_Exchange_Rulebook.pdf)). This book is a single venue, so its reference is its own displayed quote, and pegs are left out of it so that no peg follows itself or another peg. L1 (`top()`) can therefore differ from the reference when a primary peg is the best displayed order.

**Prices,** with `tick` the book's tick size:

| Type | Buy | Sell |
| --- | --- | --- |
| Primary peg | `bid + peg_offset × tick`, at most `ask − tick` when there is an ask | `ask − peg_offset × tick`, at least `bid + tick` when there is a bid |
| Midpoint peg | `bid + half` | `ask − half` |

- `half = floor((ask − bid) / tick / 2) × tick`.
- **Offset.** `peg_offset` is in ticks, from −1 000 000 to 1 000 000 (`QS_BOOK_MAX_PEG_OFFSET`). A positive offset is aggressive (towards the other side), a negative one passive. Nasdaq Rule 4703(d) allows both and no offset on a midpoint peg. *Difference:* Cboe BZX Rule 11.9(c) requires a displayed primary peg's offset to leave it at or behind the same-side inside quote; this engine allows aggressive offsets on a displayed primary peg.
- **Never locks or crosses.** *Engine choice:* a primary peg stops one tick short of the other side's reference, whatever its offset.
- **Odd spreads.** The rules cited price a midpoint peg at the midpoint itself, which can fall between ticks. *Engine choice:* every price here stays on the tick grid, so when the spread is an odd number of ticks a buy rounds down and a sell rounds up, away from the other side. Two midpoint pegs on opposite sides then do not meet.
- **Cap.** A buy is priced at most its cap and a sell at least its cap, when a cap is set (Nasdaq Rule 4703(d): a pegged order may have a limit price). A peg never trades through its cap.
- **No price.** A primary peg needs a reference on its own side. A midpoint peg needs both, with `bid < ask`, so it never executes in a locked or crossed market (BZX Rule 11.9(c) makes a midpoint peg ineligible to execute when the market is crossed). Without them the peg waits off the book at price 0 (**parked**).

**Lifecycle.**

- **Entry.** `ACCEPTED` reports the cap in its price field. Then `REPRICED` (flags 0) gives the first price, or 0 for a parked peg. A priced peg then acts as an aggressor like a limit order at that price, and its remainder rests: a primary peg in the displayed tier, showing its whole open quantity; a midpoint peg in the hidden tier, showing nothing (both rules cited: a midpoint peg is not displayed).
- **Re-pricing.** After every event, and while the reference differs from the one the pegs were last priced at, the engine takes the open pegs in order-id order. Each peg whose price would change:
  1. leaves its queue, or stops being parked;
  2. gets a `REPRICED` report with flag `PRIORITY_LOST` and the new price (0 if it parks);
  3. if priced, acts as an aggressor and rests its remainder with a new priority stamp, behind the orders already at that price.

  The pass then releases any stops its trades marked. Trades in a pass can move the reference, so the loop repeats until the reference is unchanged. BZX Rule 11.9(c) gives a pegged order a new timestamp each time it is adjusted; the loss of priority here follows that.
- **Not amendable.** An amend of a pegged order is rejected with `NOT_AMENDABLE`: cancel it and submit a new one.
- **Cancel** removes a resting or parked peg.
- **Views.** A resting primary peg appears in L1, L2 and L3 like a limit order. A resting midpoint peg appears like a hidden order. A parked peg appears only in `stops()`, at price 0.

## Amend and cancel

An amend names an order, a new limit `price` and a new **open** quantity: the quantity still to trade, not a new total. To remove everything, use cancel.

- **Which orders.** Only orders resting in the book can be amended. A waiting stop or a pegged order cannot (`NOT_AMENDABLE`): cancel it and submit a new one.
- **Keeps priority:** the price is unchanged and the open quantity is unchanged or lower.
  - The open quantity is set to the new value.
  - The visible quantity becomes `min(visible, new open)`; for a hidden order it stays 0.
  - The reduction is counted as cancelled quantity.
- **Loses priority:** the price changes, or the open quantity rises. The order leaves its queue and takes the new price and quantity. A rise counts as newly submitted quantity, and a fall as cancelled quantity. Then the order behaves like an aggressor:
  - if the new price is marketable, the order trades;
  - any remainder rests with a new stamp. An iceberg shows `min(display, open)` again.
- **Post-only orders.** A post-only order amended to a price that would cross is rejected (`POST_ONLY_WOULD_CROSS`) and keeps its price, quantity and priority.
- **Cancel** removes a resting order or a waiting stop and reports the open quantity it removed.
- A filled, cancelled or rejected order never trades again. Amending or cancelling it is rejected with `ORDER_CLOSED`.

## Execution reports

`apply` returns the reports of one event in the order they happened. Each report has these fields:

| Field | Meaning |
| --- | --- |
| `sequence` | Report sequence number, from 1, with no gaps |
| `event` | Sequence number of the event that produced it |
| `kind` | `ACCEPTED` 1, `REJECTED` 2, `FILL` 3, `CANCELLED` 4, `AMENDED` 5, `TRIGGERED` 6, `REPLENISHED` 7, `REPRICED` 8 |
| `reason` | Reason code for `REJECTED` and `CANCELLED`, otherwise 0 |
| `side` | The order's side (1 buy, 2 sell). For a fill, the aggressor's side |
| `flags` | 1 (`PRIORITY_LOST`) on `AMENDED` and `REPLENISHED` when the order went to the back of its queue, and on every `REPRICED` after a peg's entry |
| `order_id`, `participant` | The order and its owner. For a fill, the aggressor |
| `price` | For a fill, the execution price. For `REPRICED`, the peg's new price (0 when parked). Otherwise the order's limit price (0 for market and stop orders; a pegged order's cap on `ACCEPTED` and `REJECTED`) |
| `quantity` | `FILL`: quantity executed. `ACCEPTED` and `REJECTED`: quantity requested. `CANCELLED`: open quantity removed. `AMENDED`: open quantity before the amend. `TRIGGERED` and `REPRICED`: open quantity. `REPLENISHED`: size of the new slice |
| `remaining` | The order's open quantity after this report |
| `resting_order`, `resting_participant`, `resting_remaining` | For a fill only: the passive order, its owner, and its open quantity after the fill |

**Reports for one event, in order:**

- **Submit:**
  - `REJECTED`, which ends the event;
  - or `ACCEPTED`, then one of three outcomes:
    - a stop that waits: nothing more for this order;
    - a pegged order: `REPRICED`, then, if it has a price, its fills and replenishments as for a limit order;
    - a FOK that cannot fill: `CANCELLED`;
    - a FOK over the fill bound: `CANCELLED` with `FILL_LIMIT`;
    - otherwise: the fills, with any `REPLENISHED` reports where they happen, then a `CANCELLED` for a market or IOC remainder, or for any remainder the fill cap stopped.
  - Then each released stop: `TRIGGERED`, its fills, and its own `CANCELLED` if it has a remainder.
- **After any event:** the re-pricing passes, each peg's `REPRICED` followed by its fills, then the stops each pass released.
- **Amend:**
  - `REJECTED`;
  - or `AMENDED`, then any fills and released stops, as for a submit.
- **Cancel:** `REJECTED` or `CANCELLED`.

### Reason codes

| Code | Name | When |
| --- | --- | --- |
| 1 | `INVALID_EVENT` | Unknown event kind |
| 2 | `INVALID_SIDE` | Side is not 1 or 2 |
| 3 | `INVALID_TYPE` | Type is not 1-11 |
| 4 | `INVALID_PARTICIPANT` | Participant is negative |
| 5 | `INVALID_QUANTITY` | Quantity not in 1..10^9 |
| 6 | `LOT_SIZE` | Quantity is not a multiple of the lot size |
| 7 | `INVALID_PRICE` | Price not in 1..10^9, or not 0 for a market or stop order (0, no cap, is allowed for a pegged order) |
| 8 | `TICK_SIZE` | Price (or a peg's cap) is not a multiple of the tick size |
| 9 | `INVALID_STOP_PRICE` | Stop price not in 1..10^9 for a stop, or not 0 for other types |
| 10 | `STOP_TICK_SIZE` | Stop price is not a multiple of the tick size |
| 11 | `INVALID_DISPLAY` | Iceberg display not a whole number of lots from 1 lot to the quantity, or display set on another type |
| 12 | `POST_ONLY_WOULD_CROSS` | A post-only submit or amend would trade |
| 13 | `UNKNOWN_ORDER` | Amend or cancel names an id that was never an order |
| 14 | `ORDER_CLOSED` | Amend or cancel names an order that is filled, cancelled or rejected |
| 15 | `NOT_AMENDABLE` | Amend names a waiting stop or a pegged order |
| 16 | `INVALID_PEG_OFFSET` | Peg offset outside ±1 000 000 ticks on a primary peg, or not 0 on another type |
| 32 | `CANCEL_REQUESTED` | Cancelled by a cancel event |
| 33 | `UNFILLED_IOC` | IOC remainder |
| 34 | `UNFILLED_MARKET` | Remainder of a market order or triggered stop when the opposite side ran out |
| 35 | `FOK_UNFILLABLE` | FOK could not fill completely |
| 36 | `FILL_LIMIT` | The event reached the fill cap: the aggressor's remainder, a released stop that would trade, or a FOK over the fill bound |
| 37 | `SELF_TRADE` | [Self-trade prevention](#self-trade-prevention): the aggressor's remainder, a resting order it met, or a FOK whose price range holds its participant's order |

**Validation order.** Validation stops at the first failure, checked in this order:

- **Submit:** side, type, participant, quantity range, lot, price, tick, stop price, stop tick, display, peg offset, post-only crossing.
- **Amend:** unknown, closed, amendable, quantity range, lot, price, tick, post-only crossing.

## Views

- **L1** (`Book.top()`, C `qs_book_l1`):
  - the best displayed bid and ask, with their visible quantities (a primary peg counts; the [peg reference](#pegged-orders) does not include it);
  - the spread;
  - the last trade's price and quantity.

  0 means none: prices are always 1 or more. Hidden liquidity can sit inside the displayed spread.
- **L2** (`Book.depth()`, C `qs_book_l2`): one entry per price level, bids best first, then asks best first. Each entry gives:
  - the visible quantity;
  - the total open quantity, with iceberg reserves and hidden orders included;
  - the number of orders.

  Levels holding only hidden orders appear, with visible quantity 0. `depth(public=True)` drops them.
- **L3** (`Book.orders()`, C `qs_book_l3`): every resting order in book order, with:
  - its type and price;
  - its open, visible and display quantities;
  - its filled quantity, priority stamp and queue position.

  `orders(public=True)` is what a market-data feed would show: only orders with a visible quantity, and only that quantity.
- **Waiting stops and parked pegs** (`Book.stops()`, C `qs_book_stops`): position -1, priority 0, visible 0. A parked peg has price 0.
- **Accounts** (`Book.accounts()`, C `qs_book_accounts`): for every participant with at least one fill, in participant order:
  - position: bought minus sold;
  - cash: sales proceeds minus purchase costs, in price units × quantity;
  - the quantities bought and sold.

  Across all participants, positions and cash each sum to zero.

## Quantity conservation

**Per order:**

> requested + amend increases = filled + open + cancelled

- **Cancelled** quantity includes:
  - cancel requests;
  - IOC and market remainders;
  - FOK kills;
  - amend reductions.
- **Open** includes waiting stops and parked pegs.
- A rejected submit contributes its quantity to **rejected** and nothing else.

Summed over the book, submitted = filled + open + cancelled + rejected. The property tests check this after every event.

## The event log and replay

The engine is deterministic. A book's state and every report it produced follow from its configuration and the sequence of events, so the log stores only those. `Book.save()` (C `qs_book_save`) writes the log. `Book.load()` builds a new book by applying every event again: the same reports in the same order, and the same book.

Format, little-endian. A book with self-trade prevention off writes log format 2, with a 48-byte header; a book with it on writes format 3, whose 56-byte header adds the mode after `matching`. So every log written before self-trade prevention existed, and every log written without it, has the same bytes as before.

| Offset (format 2) | Offset (format 3) | Size | Field |
| --- | --- | --- | --- |
| 0 | 0 | 8 | Magic `QSBOOKLG` |
| 8 | 8 | 4 | Log format, `2` or `3` |
| 12 | 12 | 4 | Matching rules version, `3` |
| 16 | 16 | 8 | `tick_size` (int64) |
| 24 | 24 | 8 | `lot_size` (int64) |
| 32 | 32 | 8 | `matching` (int64) |
| | 40 | 8 | `self_trade` (int64), never 0 in format 3 |
| 40 | 48 | 8 | Event count `n` (uint64) |
| 48 | 56 | 80 × n | Events |

Each event is ten int64 values: `kind`, `side`, `type`, `order_id`, `participant`, `price`, `stop_price`, `quantity`, `display`, `peg_offset`. Log format 1 (M9 and M10) had nine, without `peg_offset`; it is refused, as its rules version is. Events are stored as they were applied, except that a submit's `order_id` is the id it was given. Rejected events are kept, so a replay reproduces their reports too.

**Load checks.** `load()` (C `qs_book_load`) refuses seven kinds of log:

- the wrong magic;
- an unknown format;
- a format-3 log whose mode is 0 (this engine writes format 3 only with the mode on);
- a different rules version;
- an invalid configuration;
- a length that does not match the count;
- a submit whose stored id is not its sequence number.

**Rules version.** The rules version (`QS_BOOK_RULES_VERSION`) changes whenever a change to these rules would make an existing log produce different reports. A log written under one rules version is never replayed under another. That is the per-simulation market-model version the gap analysis asks for (risk 8), applied to the book itself. Rules version 2 (M10) added [the fill cap](#the-fill-cap); M9's rules-1 logs are refused. Rules version 3 (build-queue item 5) added [pegged orders](#pegged-orders) and re-pricing after every event; rules-2 logs are refused. The C ABI went from 2 to 3 with the event's new field, and from 3 to 4 when `qs_book_config` gained `self_trade`. Self-trade prevention did not change the rules version: with it off, every log replays to the same reports. The market simulator records its own, separate market-model version ([MARKET_SIMULATOR.md](MARKET_SIMULATOR.md#design)).

The Python reference writes byte-identical logs. The tests check that, and they replay logs through both implementations.

## Tests

- **C++ unit tests** (`tests/test_orderbook.cpp`):
  - every order type;
  - each lifecycle path, each rejection reason and the L1/L2/L3 views;
  - hand-worked pro-rata allocations, with the arithmetic in the comments;
  - save and load;
  - corrupt logs;
  - the overflow failure;
  - the fill cap: a price-time sweep, released stops, a crossing amend, pro-rata rounds that would pass it, and the FOK bound;
  - pegged orders: validation, entry, parking, offsets and the clamp, odd-spread midpoint rounding, caps, re-pricing with loss of priority, a re-priced peg trading against hidden interest, refused amends, and replay;
  - self-trade prevention: each mode under price-time and pro-rata, a FOK in and out of its own order's range, a hidden own order, and format-3 logs (and a corrupt one);
  - the C interface's buffer rules.
- **Differential tests.**
  - Seeded random streams of thousands of events cover every order type (pegs included, with and without a cap), amend, cancel and invalid input, under both algorithms and several tick and lot sizes.
  - Peg-heavy streams check that a peg never trades through its cap, that a midpoint peg never shows a visible quantity, and that re-pricing is deterministic (two runs, identical reports).
  - The C++ engine and the Python reference must produce identical reports, L1, L2, L3, waiting stops and accounts after every event, and identical log bytes.
  - A scripted stream reaches the fill cap by every path, under both algorithms and two lot sizes, with the same comparisons and the invariants below.
  - Every book event of a market simulation (`test_market_sim.py`) is replayed through both implementations.
  - With each self-trade prevention mode, streams in which six participants cross each other compare the two implementations after every event, check that no fill has the same participant on both sides, and replay the format-3 log; the invariants below are checked under each mode too.
- **Property tests** check the PRD §14 invariants on the engine's own output, after every event:
  - no fill exceeds either order's open quantity;
  - a closed order never trades or changes again;
  - fills follow the configured price-time or pro-rata rule, recomputed from the L3 view before the event;
  - quantity is conserved;
  - each participant's cash and position equal the sum of their fills, and both sum to zero over all participants;
  - the book is never crossed, hidden orders included;
  - every price and quantity respects the tick and the lot.
- **Replay tests.** A book rebuilt from its saved log has identical state, identical reports and identical log bytes. A rebuilt prefix equals the original book at that point.
