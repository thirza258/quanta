/*
 * Quanta simulator engine: the C interface the Python API loads with ctypes.
 *
 * Every function returns 0 on success. On failure it returns a nonzero code and
 * qs_last_error() describes the problem on the calling thread; output buffers
 * are then unspecified and must be discarded. No function keeps a pointer it
 * was given after it returns, and none holds global mutable state, so calls on
 * different threads are independent. The one exception to "no state" is the
 * order book (qs_book_*): a book is state its caller owns through a handle, and
 * one handle must not be used on two threads at once.
 */
#ifndef QUANTA_SIM_H
#define QUANTA_SIM_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define QS_ABI_VERSION 5

int qs_abi_version(void);
const char* qs_last_error(void);

/* One listed company's generator parameters. */
typedef struct {
  double beta;
  double volatility;
  double volume;
  int32_t sector;
  int32_t reserved;
} qs_company;

/* A scored headline's price shock: scope 0 market, 1 sector, 2 company. */
typedef struct {
  int32_t scope;
  int32_t target;
  int32_t index;
  int32_t points;
  int32_t sign;
  int32_t span;
} qs_shock;

/* One block of 21 sessions x 390 bars. cents is [company][4][8190] (open, high,
 * low, close), volume is [company][8190], carry_out the closing price each
 * company opens the next block on. */
int qs_generate_block(uint64_t seed, int64_t first_session, const qs_company* companies,
                      int32_t company_count, int32_t sector_count, const double* carry,
                      const qs_shock* shocks, int64_t shock_count, int32_t workers, int32_t* cents,
                      int32_t* volume, double* carry_out);

/* Minute stamps and New York calendar days for consecutive weekday sessions. */
int qs_session_calendar(int64_t first_session, int64_t sessions, int64_t* time, int32_t* day);

/* The original six-symbol generator: cents is [symbol][4][6000], volume [symbol][6000]. */
int qs_legacy_paths(const uint64_t* seeds, const double* initial, int32_t count, int32_t workers,
                    int32_t* cents, int32_t* volume);

/* Coarser bars from minute observations [start, stop). Returns the bucket count
 * in *count. Output arrays need room for stop - start buckets. */
int qs_aggregate(const int32_t* open, const int32_t* high, const int32_t* low, const int32_t* close,
                 const int32_t* volume, const int64_t* time, const int64_t* session, int64_t length,
                 int64_t start, int64_t stop, int32_t per_bucket, int32_t aligned, int64_t* out_time,
                 int32_t* out_open, int32_t* out_high, int32_t* out_low, int32_t* out_close,
                 int64_t* out_volume, int64_t* count);

/* One symbol's bars for the execution engine: cents or float prices. */
typedef struct {
  int64_t length;
  const int32_t* cents[4];
  const double* values[4];
  const int32_t* volume_int;
  const double* volume_float;
  const int64_t* time;
  const int32_t* day;
} qs_bars;

/* Run one engine request (JSON) against the given bars. The response is
 * allocated by the engine; release it with qs_free. */
int qs_engine(const char* request, size_t length, const qs_bars* bars, int32_t count,
              char** response, size_t* response_length);
void qs_free(char* pointer);

/* Indicator series; NaN marks a value still warming up. */
int qs_sma(const double* values, int64_t n, int32_t period, double* out);
int qs_ema(const double* values, int64_t n, int32_t period, double* out);
int qs_rsi(const double* values, int64_t n, int32_t period, double* out);
int qs_macd(const double* values, int64_t n, int32_t fast, int32_t slow, int32_t signal,
            double* line, double* signal_line, double* histogram);

/* Equity, gross exposure and the equal-weighted index on every bar of a window. */
int qs_mark_to_market(int64_t bars, const int64_t* times, double opening, int64_t cash_events,
                      const int64_t* cash_times, const double* cash_values, int64_t fill_count,
                      const int32_t* fill_symbol, const int64_t* fill_quantity,
                      const int64_t* fill_time, int32_t symbols, const double* const* closes,
                      int32_t workers, double* equity, double* gross, double* level);

/* Test hooks: the primitives the differential tests compare against Python. */
int qs_decimal(const char* op, const char* a, const char* b, char* out, size_t capacity);
int qs_round_hundredths(double value, int64_t* out);
int qs_standard_normals(const uint64_t* entropy, int32_t words, int64_t n, double* out);
int qs_python_random(uint64_t seed, int64_t n, double* uniforms, double* gauss, int64_t* integers);

/* ------------------------------------------------------------------------
 * Limit order book and matching engine (docs/ORDER_BOOK.md). Every field is
 * int64 so the layouts match on every platform without padding rules.
 *
 * An order-level refusal is not an error: qs_book_apply returns 0 and the
 * event's reports hold a REJECTED report with a reason code. A nonzero return
 * means misuse (a null handle, a short buffer) or a failed book.
 *
 * Sized getters write `*count` (or `*length`) always. Pass a null buffer with
 * capacity 0 to learn the size; a nonzero capacity smaller than the size is an
 * error. */

/* Bumped whenever a rule change would make an existing log produce different
 * reports; a log is only replayed under the rules version it was written with.
 * Rules 3 added pegged orders; log format 2 added the event's peg_offset.
 * Log format 3 adds the self-trade prevention mode to the header; a book with
 * self-trade prevention off still writes format 2, so its log is unchanged. */
#define QS_BOOK_RULES_VERSION 3
#define QS_BOOK_LOG_FORMAT 2
#define QS_BOOK_LOG_FORMAT_STP 3

#define QS_BOOK_MAX_PRICE 1000000000
#define QS_BOOK_MAX_QUANTITY 1000000000
/* Fills one event may make (rules version 2); see FILL_LIMIT. */
#define QS_BOOK_MAX_FILLS 10000
/* The largest primary-peg offset, in ticks either way (rules version 3). */
#define QS_BOOK_MAX_PEG_OFFSET 1000000

#define QS_MATCH_PRICE_TIME 0
#define QS_MATCH_PRO_RATA 1

/* Self-trade prevention: what happens when an aggressor would trade with a
 * resting order of its own participant (docs/ORDER_BOOK.md). */
#define QS_STP_NONE 0
#define QS_STP_CANCEL_NEWEST 1
#define QS_STP_CANCEL_OLDEST 2
#define QS_STP_CANCEL_BOTH 3

#define QS_SIDE_BUY 1
#define QS_SIDE_SELL 2

#define QS_ORDER_MARKET 1
#define QS_ORDER_LIMIT 2
#define QS_ORDER_IOC 3
#define QS_ORDER_FOK 4
#define QS_ORDER_POST_ONLY 5
#define QS_ORDER_STOP 6
#define QS_ORDER_STOP_LIMIT 7
#define QS_ORDER_ICEBERG 8
#define QS_ORDER_HIDDEN 9
#define QS_ORDER_PEG_PRIMARY 10
#define QS_ORDER_PEG_MIDPOINT 11

#define QS_EVENT_SUBMIT 1
#define QS_EVENT_AMEND 2
#define QS_EVENT_CANCEL 3

#define QS_REPORT_ACCEPTED 1
#define QS_REPORT_REJECTED 2
#define QS_REPORT_FILL 3
#define QS_REPORT_CANCELLED 4
#define QS_REPORT_AMENDED 5
#define QS_REPORT_TRIGGERED 6
#define QS_REPORT_REPLENISHED 7
#define QS_REPORT_REPRICED 8

#define QS_FLAG_PRIORITY_LOST 1

/* Rejections (1-16) and cancellations (32-37). */
#define QS_REASON_NONE 0
#define QS_REASON_INVALID_EVENT 1
#define QS_REASON_INVALID_SIDE 2
#define QS_REASON_INVALID_TYPE 3
#define QS_REASON_INVALID_PARTICIPANT 4
#define QS_REASON_INVALID_QUANTITY 5
#define QS_REASON_LOT_SIZE 6
#define QS_REASON_INVALID_PRICE 7
#define QS_REASON_TICK_SIZE 8
#define QS_REASON_INVALID_STOP_PRICE 9
#define QS_REASON_STOP_TICK_SIZE 10
#define QS_REASON_INVALID_DISPLAY 11
#define QS_REASON_POST_ONLY_WOULD_CROSS 12
#define QS_REASON_UNKNOWN_ORDER 13
#define QS_REASON_ORDER_CLOSED 14
#define QS_REASON_NOT_AMENDABLE 15
#define QS_REASON_INVALID_PEG_OFFSET 16
#define QS_REASON_CANCEL_REQUESTED 32
#define QS_REASON_UNFILLED_IOC 33
#define QS_REASON_UNFILLED_MARKET 34
#define QS_REASON_FOK_UNFILLABLE 35
#define QS_REASON_FILL_LIMIT 36
#define QS_REASON_SELF_TRADE 37

typedef struct qs_book qs_book;

typedef struct {
  int64_t tick_size;
  int64_t lot_size;
  int64_t matching;
  int64_t self_trade; /* QS_STP_*; 0 (none) for a zero-initialised config */
} qs_book_config;

/* Submit reads side..peg_offset; amend reads order_id, price, quantity (the new
 * open quantity); cancel reads order_id. A submit's order id is assigned. For a
 * pegged order, price is its limit cap (0 for none) and peg_offset the primary
 * peg's offset in ticks (positive is more aggressive). */
typedef struct {
  int64_t kind;
  int64_t side;
  int64_t type;
  int64_t order_id;
  int64_t participant;
  int64_t price;
  int64_t stop_price;
  int64_t quantity;
  int64_t display;
  int64_t peg_offset;
} qs_book_event;

typedef struct {
  int64_t sequence;
  int64_t event;
  int64_t kind;
  int64_t reason;
  int64_t side;
  int64_t flags;
  int64_t order_id;
  int64_t participant;
  int64_t price;
  int64_t quantity;
  int64_t remaining;
  int64_t resting_order;
  int64_t resting_participant;
  int64_t resting_remaining;
} qs_book_report;

/* L1. 0 means none: prices are always at least 1. */
typedef struct {
  int64_t bid;
  int64_t bid_quantity;
  int64_t ask;
  int64_t ask_quantity;
  int64_t spread;
  int64_t last_price;
  int64_t last_quantity;
} qs_book_top;

/* L2: visible is displayed quantity, total adds iceberg reserves and hidden orders. */
typedef struct {
  int64_t side;
  int64_t price;
  int64_t visible;
  int64_t total;
  int64_t orders;
} qs_book_level;

/* L3, and waiting orders: stops not yet triggered and pegged orders with no
 * price (position -1, priority 0, visible 0). quantity is the open quantity; a
 * pegged order's price is its current pegged price (0 while it has none). */
typedef struct {
  int64_t order_id;
  int64_t participant;
  int64_t side;
  int64_t type;
  int64_t price;
  int64_t stop_price;
  int64_t quantity;
  int64_t visible;
  int64_t display;
  int64_t filled;
  int64_t priority;
  int64_t position;
} qs_book_order;

typedef struct {
  int64_t participant;
  int64_t position;
  int64_t cash;
  int64_t bought;
  int64_t sold;
} qs_book_account;

typedef struct {
  int64_t events;
  int64_t reports;
  int64_t last_reports;
  int64_t bid_levels;
  int64_t ask_levels;
  int64_t orders;
  int64_t stops;
  int64_t accounts;
} qs_book_stats;

int qs_book_create(const qs_book_config* config, qs_book** book);
void qs_book_destroy(qs_book* book);
/* Applies one event; *sequence is its event number, *reports how many reports it made. */
int qs_book_apply(qs_book* book, const qs_book_event* event, int64_t* sequence, int64_t* reports);
/* The reports of the most recent qs_book_apply. */
int qs_book_reports(const qs_book* book, qs_book_report* out, int64_t capacity, int64_t* count);
int qs_book_summary(const qs_book* book, qs_book_stats* out);
int qs_book_l1(const qs_book* book, qs_book_top* out);
int qs_book_l2(const qs_book* book, qs_book_level* out, int64_t capacity, int64_t* count);
int qs_book_l3(const qs_book* book, qs_book_order* out, int64_t capacity, int64_t* count);
/* Waiting orders, in id order: untriggered stops and pegged orders without a price. */
int qs_book_stops(const qs_book* book, qs_book_order* out, int64_t capacity, int64_t* count);
int qs_book_accounts(const qs_book* book, qs_book_account* out, int64_t capacity, int64_t* count);
/* The event log in the documented binary format; qs_book_load replays one. */
int qs_book_save(const qs_book* book, uint8_t* out, size_t capacity, size_t* length);
int qs_book_load(const uint8_t* log, size_t length, qs_book** book);

/* Call-auction uncrossing (docs/MARKET_SIMULATOR.md, "Call auctions"); the
 * Python reference is backend/quanta/domain/marketsim/auction.py.
 * orders: count rows of five values (key, side 1 buy or 2 sell, quantity,
 * price with 0 for a market order, owner); keys are unique and a lower key is
 * earlier. summary receives five values: crossed (0 or 1), price, volume,
 * imbalance D(p) - S(p), and the deciding rule (0 none, 1 volume, 2 imbalance,
 * 3 pressure, 4 reference). allocations and residual receive (key, quantity)
 * rows and pairs (buy key, sell key, quantity) rows; each buffer must hold
 * count rows (none when count is 0). counts receives the rows written to
 * allocations, pairs and residual. Nothing is written on an error. */
int qs_auction_uncross(const int64_t* orders, int64_t count, int64_t tick, int64_t reference,
                       int64_t* summary, int64_t* allocations, int64_t* pairs,
                       int64_t* residual, int64_t* counts);

#ifdef __cplusplus
}
#endif

#endif /* QUANTA_SIM_H */
