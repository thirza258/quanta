// Limit order book and matching engine: price-time or pro-rata matching, the
// order types of docs/ORDER_BOOK.md (pegged orders included), per-participant
// cash and inventory, and a replayable event log. It shares nothing with the
// paper-trading engine.
//
// The records are the C interface's structs, so the boundary copies them as
// they are. Every rule here is specified in docs/ORDER_BOOK.md, and
// backend/tests/reference/orderbook.py implements the same rules independently
// as the differential tests' oracle.
#pragma once

#include <cstdint>
#include <list>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

#include "../include/quanta_sim.h"

namespace quanta::orderbook {

using Config = qs_book_config;
using Event = qs_book_event;
using Report = qs_book_report;

class Book {
 public:
  // Refuses an invalid configuration with quanta::Error.
  explicit Book(const Config& config);

  // Applies one event and returns its reports. Throws quanta::Error only for a
  // failed book or an internal failure (which fails the book).
  const std::vector<Report>& apply(const Event& event);

  const std::vector<Report>& reports() const { return reports_; }
  const Config& config() const { return config_; }
  std::int64_t events() const { return static_cast<std::int64_t>(log_.size()); }
  std::int64_t report_total() const { return report_total_; }
  bool failed() const { return failed_; }

  qs_book_top top() const;
  std::vector<qs_book_level> depth() const;
  std::vector<qs_book_order> orders() const;
  std::vector<qs_book_order> stops() const;
  std::vector<qs_book_account> accounts() const;
  qs_book_stats stats() const;

  // The event log in the binary format of docs/ORDER_BOOK.md, and a book built
  // by replaying one.
  std::string save() const;
  static Book load(std::string_view log);

 private:
  struct Live {
    std::int64_t id = 0;
    std::int64_t participant = 0;
    std::int64_t side = 0;
    std::int64_t type = 0;
    std::int64_t price = 0;
    std::int64_t stop_price = 0;
    std::int64_t display = 0;
    std::int64_t open = 0;
    std::int64_t visible = 0;
    std::int64_t filled = 0;
    std::int64_t priority = 0;
    std::int64_t cap = 0;     // a pegged order's limit, 0 for none
    std::int64_t offset = 0;  // a primary peg's offset in ticks
    bool waiting = false;  // a stop that has not triggered
    std::list<std::int64_t>::iterator slot;
  };

  struct Level {
    std::int64_t price = 0;
    std::list<std::int64_t> shown;   // displayed tier, in priority order
    std::list<std::int64_t> hidden;  // hidden tier, in priority order
  };

  // Levels keyed so that begin() is the best price: -price for bids.
  using Side = std::map<std::int64_t, Level>;

  // The price range one matching run printed, for stop triggers.
  struct Run {
    bool printed = false;
    std::int64_t high = 0;
    std::int64_t low = 0;
  };

  void submit(const Event& event, std::int64_t id);
  void amend(const Event& event);
  void cancel(const Event& event);

  std::int64_t validate_submit(const Event& event) const;
  std::int64_t validate_amend(const Event& event) const;
  bool is_order_id(std::int64_t id) const;
  bool would_cross(std::int64_t side, std::int64_t price) const;
  std::int64_t fillable(const Live& order) const;
  bool meets_self(const Live& order) const;
  void cancel_self(Live& maker);
  std::int64_t fill_bound(const Live& order) const;

  // A matching run returns false when the fill cap stopped it.
  bool run(Live& taker);
  bool trade_tier(Live& taker, Level& level, bool shown, Run& run);
  void fill(Live& taker, Live& maker, std::int64_t quantity, std::int64_t price, bool shown,
            Run& run);
  void replenish(Live& order, std::list<std::int64_t>& queue);
  void finish(Live& order, bool capped);
  void rest(Live& order);
  void close(const Live& order);
  void unlink(Live& order);
  void release_stops();
  void mark_stops(const Run& run);

  // Pegged orders: the reference prices, a peg's price against them (0 when it
  // has none), and the re-pricing pass that follows every event.
  std::pair<std::int64_t, std::int64_t> reference() const;
  std::int64_t peg_price(const Live& order, std::int64_t bid, std::int64_t ask) const;
  void reprice();

  Side& side_of(std::int64_t side) { return side == QS_SIDE_BUY ? bids_ : asks_; }
  const Side& side_of(std::int64_t side) const { return side == QS_SIDE_BUY ? bids_ : asks_; }
  void emit(std::int64_t kind, std::int64_t reason, std::int64_t flags, std::int64_t order,
            std::int64_t participant, std::int64_t side, std::int64_t price, std::int64_t quantity,
            std::int64_t remaining);

  Config config_;
  std::vector<Event> log_;
  std::vector<Report> reports_;
  std::int64_t report_total_ = 0;
  std::int64_t stamp_ = 0;
  std::unordered_map<std::int64_t, Live> live_;
  Side bids_;
  Side asks_;
  std::set<std::int64_t> waiting_;
  std::set<std::int64_t> triggered_;
  std::set<std::int64_t> pegs_;    // every live pegged order
  std::set<std::int64_t> parked_;  // pegged orders without a price, off the book
  std::int64_t reference_bid_ = 0;  // the reference the pegs were last priced against
  bool self_stopped_ = false;  // self-trade prevention stopped the current aggressor
  std::int64_t reference_ask_ = 0;
  std::map<std::int64_t, qs_book_account> accounts_;
  std::int64_t last_price_ = 0;
  std::int64_t last_quantity_ = 0;
  std::int64_t event_fills_ = 0;  // fills made by the current event
  bool failed_ = false;
};

}  // namespace quanta::orderbook
