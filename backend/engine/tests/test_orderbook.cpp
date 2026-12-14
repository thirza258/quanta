// Unit tests for the limit order book (docs/ORDER_BOOK.md): every order type,
// each lifecycle path and rejection reason, the L1/L2/L3 views, hand-worked
// pro-rata allocations, the event log and the C interface. The differential
// and property tests against the Python reference live in
// backend/tests/test_orderbook.py.
#include <cstdint>
#include <cstdio>
#include <functional>
#include <string>
#include <tuple>
#include <vector>

#include "../include/quanta_sim.h"
#include "../src/common.hpp"
#include "../src/orderbook.hpp"

namespace {

int failures = 0;
int checks = 0;

void check(bool ok, const char* what, int line) {
  ++checks;
  if (!ok) {
    ++failures;
    std::printf("FAIL line %d: %s\n", line, what);
  }
}

#define CHECK(cond) check((cond), #cond, __LINE__)
#define CHECK_EQ(a, b)                                                                   \
  do {                                                                                   \
    const auto lhs_ = (a);                                                               \
    const auto rhs_ = (b);                                                               \
    ++checks;                                                                            \
    if (!(lhs_ == rhs_)) {                                                               \
      ++failures;                                                                        \
      std::printf("FAIL line %d: %s == %s\n", __LINE__, #a, #b);                         \
    }                                                                                    \
  } while (0)
#define CHECK_THROWS(body)                     \
  do {                                         \
    bool thrown_ = false;                      \
    try {                                      \
      body;                                    \
    } catch (const quanta::Error&) {           \
      thrown_ = true;                          \
    }                                          \
    check(thrown_, "throws: " #body, __LINE__); \
  } while (0)

using quanta::orderbook::Book;
using Reports = std::vector<qs_book_report>;
using i64 = std::int64_t;

constexpr i64 BUY = QS_SIDE_BUY;
constexpr i64 SELL = QS_SIDE_SELL;

qs_book_config config(i64 tick = 1, i64 lot = 1, i64 matching = QS_MATCH_PRICE_TIME,
                      i64 self_trade = QS_STP_NONE) {
  return {tick, lot, matching, self_trade};
}

qs_book_event submit(i64 participant, i64 side, i64 type, i64 quantity, i64 price = 0,
                     i64 stop = 0, i64 display = 0, i64 offset = 0) {
  return {QS_EVENT_SUBMIT, side, type, 0, participant, price, stop, quantity, display, offset};
}

// A pegged order: `cap` is its limit (0 for none), `offset` the primary peg's ticks.
qs_book_event peg(i64 participant, i64 side, i64 type, i64 quantity, i64 cap = 0,
                  i64 offset = 0) {
  return submit(participant, side, type, quantity, cap, 0, 0, offset);
}

qs_book_event limit(i64 participant, i64 side, i64 quantity, i64 price) {
  return submit(participant, side, QS_ORDER_LIMIT, quantity, price);
}

qs_book_event amend(i64 id, i64 price, i64 quantity) {
  return {QS_EVENT_AMEND, 0, 0, id, 0, price, 0, quantity, 0, 0};
}

qs_book_event cancel(i64 id) { return {QS_EVENT_CANCEL, 0, 0, id, 0, 0, 0, 0, 0, 0}; }

// The price of every REPRICED report, in order (0 means the peg has no price).
std::vector<i64> repriced(const Reports& reports) {
  std::vector<i64> out;
  for (const auto& r : reports)
    if (r.kind == QS_REPORT_REPRICED) out.push_back(r.price);
  return out;
}


std::vector<i64> kinds(const Reports& reports) {
  std::vector<i64> out;
  for (const auto& r : reports) out.push_back(r.kind);
  return out;
}

// (aggressor, resting order, price, quantity) of every fill, in order.
using Fill = std::tuple<i64, i64, i64, i64>;
std::vector<Fill> fills(const Reports& reports) {
  std::vector<Fill> out;
  for (const auto& r : reports)
    if (r.kind == QS_REPORT_FILL) out.emplace_back(r.order_id, r.resting_order, r.price, r.quantity);
  return out;
}

i64 rejection(Book& book, const qs_book_event& event) {
  const Reports& r = book.apply(event);
  if (r.size() != 1 || r[0].kind != QS_REPORT_REJECTED) return -1;
  return r[0].reason;
}

const qs_book_order* find(const std::vector<qs_book_order>& orders, i64 id) {
  for (const auto& o : orders)
    if (o.order_id == id) return &o;
  return nullptr;
}

i64 position_of(const Book& book, i64 id) {
  const auto orders = book.orders();
  const qs_book_order* o = find(orders, id);
  return o ? o->position : -99;
}

i64 price_of(const Book& book, i64 id) {
  const auto orders = book.orders();
  const qs_book_order* o = find(orders, id);
  return o ? o->price : -1;
}

bool waiting(const Book& book, i64 id) { return find(book.stops(), id) != nullptr; }

bool same_level(const qs_book_level& a, const qs_book_level& b) {
  return a.side == b.side && a.price == b.price && a.visible == b.visible && a.total == b.total &&
         a.orders == b.orders;
}

bool same_order(const qs_book_order& a, const qs_book_order& b) {
  return a.order_id == b.order_id && a.participant == b.participant && a.side == b.side &&
         a.type == b.type && a.price == b.price && a.stop_price == b.stop_price &&
         a.quantity == b.quantity && a.visible == b.visible && a.display == b.display &&
         a.filled == b.filled && a.priority == b.priority && a.position == b.position;
}

bool same_report(const qs_book_report& a, const qs_book_report& b) {
  return a.sequence == b.sequence && a.event == b.event && a.kind == b.kind &&
         a.reason == b.reason && a.side == b.side && a.flags == b.flags &&
         a.order_id == b.order_id && a.participant == b.participant && a.price == b.price &&
         a.quantity == b.quantity && a.remaining == b.remaining &&
         a.resting_order == b.resting_order && a.resting_participant == b.resting_participant &&
         a.resting_remaining == b.resting_remaining;
}

template <class T, class Same>
bool all_same(const std::vector<T>& a, const std::vector<T>& b, Same same) {
  if (a.size() != b.size()) return false;
  for (std::size_t i = 0; i < a.size(); ++i)
    if (!same(a[i], b[i])) return false;
  return true;
}

// ---------------------------------------------------------------------------

void configuration() {
  CHECK_THROWS(Book(config(0, 1)));
  CHECK_THROWS(Book(config(1, 0)));
  CHECK_THROWS(Book(config(1, 1, 2)));
  CHECK_THROWS(Book(config(QS_BOOK_MAX_PRICE + 1, 1)));
  CHECK_THROWS(Book(config(1, QS_BOOK_MAX_QUANTITY + 1)));
  Book ok(config(5, 10, QS_MATCH_PRO_RATA));
  CHECK_EQ(ok.config().tick_size, i64{5});
  CHECK_EQ(ok.events(), i64{0});
}

void rejections() {
  Book book(config(5, 10));
  CHECK_EQ(rejection(book, submit(1, 3, QS_ORDER_LIMIT, 10, 100)), i64{QS_REASON_INVALID_SIDE});
  CHECK_EQ(rejection(book, submit(1, BUY, 12, 10, 100)), i64{QS_REASON_INVALID_TYPE});
  CHECK_EQ(rejection(book, submit(1, BUY, 0, 10, 100)), i64{QS_REASON_INVALID_TYPE});
  CHECK_EQ(rejection(book, submit(-1, BUY, QS_ORDER_LIMIT, 10, 100)),
           i64{QS_REASON_INVALID_PARTICIPANT});
  CHECK_EQ(rejection(book, limit(1, BUY, 0, 100)), i64{QS_REASON_INVALID_QUANTITY});
  CHECK_EQ(rejection(book, limit(1, BUY, -10, 100)), i64{QS_REASON_INVALID_QUANTITY});
  CHECK_EQ(rejection(book, limit(1, BUY, QS_BOOK_MAX_QUANTITY + 10, 100)),
           i64{QS_REASON_INVALID_QUANTITY});
  CHECK_EQ(rejection(book, limit(1, BUY, 15, 100)), i64{QS_REASON_LOT_SIZE});
  CHECK_EQ(rejection(book, limit(1, BUY, 10, 0)), i64{QS_REASON_INVALID_PRICE});
  CHECK_EQ(rejection(book, limit(1, BUY, 10, QS_BOOK_MAX_PRICE + 5)), i64{QS_REASON_INVALID_PRICE});
  CHECK_EQ(rejection(book, limit(1, BUY, 10, 101)), i64{QS_REASON_TICK_SIZE});
  CHECK_EQ(rejection(book, submit(1, BUY, QS_ORDER_MARKET, 10, 100)), i64{QS_REASON_INVALID_PRICE});
  CHECK_EQ(rejection(book, submit(1, BUY, QS_ORDER_STOP, 10, 0, 0)),
           i64{QS_REASON_INVALID_STOP_PRICE});
  CHECK_EQ(rejection(book, submit(1, BUY, QS_ORDER_STOP_LIMIT, 10, 100, 102)),
           i64{QS_REASON_STOP_TICK_SIZE});
  CHECK_EQ(rejection(book, submit(1, BUY, QS_ORDER_LIMIT, 10, 100, 100)),
           i64{QS_REASON_INVALID_STOP_PRICE});
  CHECK_EQ(rejection(book, submit(1, BUY, QS_ORDER_ICEBERG, 30, 100, 0, 0)),
           i64{QS_REASON_INVALID_DISPLAY});
  CHECK_EQ(rejection(book, submit(1, BUY, QS_ORDER_ICEBERG, 30, 100, 0, 15)),
           i64{QS_REASON_INVALID_DISPLAY});
  CHECK_EQ(rejection(book, submit(1, BUY, QS_ORDER_ICEBERG, 30, 100, 0, 40)),
           i64{QS_REASON_INVALID_DISPLAY});
  CHECK_EQ(rejection(book, submit(1, BUY, QS_ORDER_LIMIT, 30, 100, 0, 10)),
           i64{QS_REASON_INVALID_DISPLAY});
  qs_book_event odd = limit(1, BUY, 10, 100);
  odd.kind = 9;
  CHECK_EQ(rejection(book, odd), i64{QS_REASON_INVALID_EVENT});

  // A rejected submit still takes its sequence number as its id, and is closed.
  const Reports& r = book.apply(limit(7, SELL, 25, 100));
  CHECK_EQ(r.size(), std::size_t{1});
  CHECK_EQ(r[0].order_id, book.events());
  CHECK_EQ(r[0].event, book.events());
  CHECK_EQ(r[0].participant, i64{7});
  CHECK_EQ(r[0].side, SELL);
  CHECK_EQ(r[0].quantity, i64{25});
  CHECK_EQ(r[0].remaining, i64{0});
  CHECK_EQ(r[0].sequence, book.report_total());
  const i64 rejected = r[0].order_id;
  CHECK_EQ(rejection(book, cancel(rejected)), i64{QS_REASON_ORDER_CLOSED});
  // Ids that were never orders: 0, the future, and a cancel event's number.
  CHECK_EQ(rejection(book, cancel(0)), i64{QS_REASON_UNKNOWN_ORDER});
  CHECK_EQ(rejection(book, cancel(book.events() + 5)), i64{QS_REASON_UNKNOWN_ORDER});
  CHECK_EQ(rejection(book, cancel(book.events())), i64{QS_REASON_UNKNOWN_ORDER});
  CHECK_EQ(rejection(book, amend(book.events(), 100, 10)), i64{QS_REASON_UNKNOWN_ORDER});
  // Report sequence numbers have no gaps: one report per event so far.
  CHECK_EQ(book.report_total(), book.events());
  CHECK(book.orders().empty());
}

void views() {
  Book book(config());
  book.apply(limit(1, BUY, 10, 100));                                // id 1
  book.apply(limit(2, BUY, 5, 100));                                 // id 2
  book.apply(limit(3, BUY, 7, 99));                                  // id 3
  book.apply(limit(4, SELL, 4, 101));                                // id 4
  book.apply(submit(5, SELL, QS_ORDER_HIDDEN, 6, 102));              // id 5
  const Reports& r = book.apply(submit(6, SELL, QS_ORDER_ICEBERG, 20, 101, 0, 5));  // id 6
  CHECK(kinds(r) == std::vector<i64>{QS_REPORT_ACCEPTED});
  CHECK_EQ(r[0].order_id, i64{6});
  CHECK_EQ(r[0].quantity, i64{20});
  CHECK_EQ(r[0].remaining, i64{20});
  CHECK_EQ(r[0].price, i64{101});

  const qs_book_top top = book.top();
  CHECK_EQ(top.bid, i64{100});
  CHECK_EQ(top.bid_quantity, i64{15});
  CHECK_EQ(top.ask, i64{101});
  CHECK_EQ(top.ask_quantity, i64{9});  // 4 plus the iceberg's slice of 5
  CHECK_EQ(top.spread, i64{1});
  CHECK_EQ(top.last_price, i64{0});

  const std::vector<qs_book_level> expected{{BUY, 100, 15, 15, 2},
                                            {BUY, 99, 7, 7, 1},
                                            {SELL, 101, 9, 24, 2},
                                            {SELL, 102, 0, 6, 1}};
  CHECK(all_same(book.depth(), expected, same_level));

  const auto orders = book.orders();
  CHECK_EQ(orders.size(), std::size_t{6});
  const std::vector<i64> order_ids{1, 2, 3, 4, 6, 5};
  for (std::size_t i = 0; i < orders.size(); ++i) CHECK_EQ(orders[i].order_id, order_ids[i]);
  CHECK_EQ(find(orders, 1)->position, i64{0});
  CHECK_EQ(find(orders, 2)->position, i64{1});
  CHECK_EQ(find(orders, 3)->position, i64{0});
  CHECK_EQ(find(orders, 6)->position, i64{1});
  CHECK_EQ(find(orders, 6)->visible, i64{5});
  CHECK_EQ(find(orders, 6)->quantity, i64{20});
  CHECK_EQ(find(orders, 6)->display, i64{5});
  CHECK_EQ(find(orders, 5)->visible, i64{0});
  CHECK_EQ(find(orders, 5)->type, i64{QS_ORDER_HIDDEN});
  CHECK(find(orders, 1)->priority < find(orders, 2)->priority);

  const qs_book_stats stats = book.stats();
  CHECK_EQ(stats.events, i64{6});
  CHECK_EQ(stats.bid_levels, i64{2});
  CHECK_EQ(stats.ask_levels, i64{2});
  CHECK_EQ(stats.orders, i64{6});
  CHECK_EQ(stats.stops, i64{0});
  CHECK_EQ(stats.accounts, i64{0});
}

void price_time() {
  Book book(config());
  book.apply(limit(1, BUY, 10, 100));  // id 1
  book.apply(limit(2, BUY, 5, 100));   // id 2
  book.apply(limit(3, BUY, 7, 99));    // id 3
  // A market sell of 12: all of id 1 (first in time), then 2 of id 2.
  const Reports& r = book.apply(submit(7, SELL, QS_ORDER_MARKET, 12));
  CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_FILL, QS_REPORT_FILL}));
  CHECK(fills(r) == (std::vector<Fill>{{4, 1, 100, 10}, {4, 2, 100, 2}}));
  CHECK_EQ(r[1].side, SELL);
  CHECK_EQ(r[1].remaining, i64{2});
  CHECK_EQ(r[1].resting_remaining, i64{0});
  CHECK_EQ(r[2].remaining, i64{0});
  CHECK_EQ(r[2].resting_remaining, i64{3});
  CHECK_EQ(r[2].resting_participant, i64{2});
  CHECK_EQ(book.top().last_price, i64{100});
  CHECK_EQ(book.top().last_quantity, i64{2});
  CHECK_EQ(position_of(book, 2), i64{0});
  CHECK_EQ(book.orders()[0].filled, i64{2});

  // Cash and inventory: the buyers paid 100 a share, the seller received it.
  const auto accounts = book.accounts();
  CHECK_EQ(accounts.size(), std::size_t{3});
  CHECK_EQ(accounts[0].participant, i64{1});
  CHECK_EQ(accounts[0].position, i64{10});
  CHECK_EQ(accounts[0].cash, i64{-1000});
  CHECK_EQ(accounts[0].bought, i64{10});
  CHECK_EQ(accounts[1].position, i64{2});
  CHECK_EQ(accounts[1].cash, i64{-200});
  CHECK_EQ(accounts[2].participant, i64{7});
  CHECK_EQ(accounts[2].position, i64{-12});
  CHECK_EQ(accounts[2].cash, i64{1200});
  CHECK_EQ(accounts[2].sold, i64{12});

  // A limit buy through two price levels prints at each resting price, and
  // its remainder rests. Price before time: the 99 bid is untouched.
  book.apply(limit(8, SELL, 2, 101));  // id 5
  book.apply(limit(9, SELL, 4, 102));  // id 6
  const Reports& sweep = book.apply(limit(10, BUY, 8, 102));  // id 7
  CHECK(fills(sweep) == (std::vector<Fill>{{7, 5, 101, 2}, {7, 6, 102, 4}}));
  CHECK_EQ(book.top().bid, i64{102});
  CHECK_EQ(book.top().bid_quantity, i64{2});
  CHECK_EQ(book.top().ask, i64{0});
}

void icebergs_and_hidden() {
  {
    Book book(config());
    book.apply(limit(1, BUY, 10, 100));                                 // id 1
    book.apply(limit(4, SELL, 4, 101));                                 // id 2
    book.apply(submit(6, SELL, QS_ORDER_ICEBERG, 20, 101, 0, 5));       // id 3
    book.apply(submit(5, SELL, QS_ORDER_HIDDEN, 6, 102));               // id 4
    // A buy of 30 at 101: 4 from id 2, then the iceberg's four slices of 5,
    // replenishing after each of the first three. The hidden ask at 102 is
    // beyond the limit, so 6 rest.
    const Reports& r = book.apply(limit(8, BUY, 30, 101));  // id 5
    CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_FILL, QS_REPORT_FILL,
                                        QS_REPORT_REPLENISHED, QS_REPORT_FILL,
                                        QS_REPORT_REPLENISHED, QS_REPORT_FILL,
                                        QS_REPORT_REPLENISHED, QS_REPORT_FILL}));
    CHECK(fills(r) == (std::vector<Fill>{{5, 2, 101, 4},
                                         {5, 3, 101, 5},
                                         {5, 3, 101, 5},
                                         {5, 3, 101, 5},
                                         {5, 3, 101, 5}}));
    CHECK_EQ(r[3].order_id, i64{3});
    CHECK_EQ(r[3].quantity, i64{5});
    CHECK_EQ(r[3].remaining, i64{15});
    CHECK_EQ(r[3].flags, i64{QS_FLAG_PRIORITY_LOST});
    CHECK_EQ(r[3].side, SELL);
    CHECK_EQ(book.top().bid, i64{101});
    CHECK_EQ(book.top().bid_quantity, i64{6});
    CHECK_EQ(book.top().ask, i64{0});  // only hidden liquidity is left on the ask side
    CHECK_EQ(book.top().spread, i64{0});
    const std::vector<qs_book_level> expected{
        {BUY, 101, 6, 6, 1}, {BUY, 100, 10, 10, 1}, {SELL, 102, 0, 6, 1}};
    CHECK(all_same(book.depth(), expected, same_level));
  }
  {
    // A replenished slice goes behind an order that arrived after the iceberg.
    Book book(config());
    book.apply(submit(1, SELL, QS_ORDER_ICEBERG, 10, 50, 0, 3));  // id 1
    book.apply(limit(2, SELL, 4, 50));                            // id 2
    const Reports& r = book.apply(limit(3, BUY, 5, 50));          // id 3
    CHECK(fills(r) == (std::vector<Fill>{{3, 1, 50, 3}, {3, 2, 50, 2}}));
    CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_FILL,
                                        QS_REPORT_REPLENISHED, QS_REPORT_FILL}));
    CHECK_EQ(position_of(book, 2), i64{0});
    CHECK_EQ(position_of(book, 1), i64{1});
    const auto orders = book.orders();
    CHECK_EQ(find(orders, 1)->visible, i64{3});
    CHECK_EQ(find(orders, 1)->quantity, i64{7});
    CHECK_EQ(find(orders, 1)->filled, i64{3});
  }
  {
    // Displayed before hidden at one price, even when the hidden order is older.
    Book book(config());
    book.apply(submit(1, SELL, QS_ORDER_HIDDEN, 5, 50));  // id 1
    book.apply(limit(2, SELL, 5, 50));                    // id 2
    CHECK_EQ(position_of(book, 2), i64{0});
    CHECK_EQ(position_of(book, 1), i64{1});
    const Reports& r = book.apply(limit(3, BUY, 7, 50));
    CHECK(fills(r) == (std::vector<Fill>{{3, 2, 50, 5}, {3, 1, 50, 2}}));
    // An aggressive hidden order trades like a limit order and rests hidden.
    const Reports& h = book.apply(submit(4, BUY, QS_ORDER_HIDDEN, 6, 50));  // id 4
    CHECK(fills(h) == (std::vector<Fill>{{4, 1, 50, 3}}));
    CHECK_EQ(book.top().bid, i64{0});
    CHECK_EQ(book.depth().size(), std::size_t{1});
    CHECK_EQ(book.depth()[0].total, i64{3});
    CHECK_EQ(book.depth()[0].visible, i64{0});
  }
  {
    // An aggressive iceberg trades its whole quantity, then shows one slice.
    Book book(config());
    book.apply(limit(1, SELL, 7, 50));
    const Reports& r = book.apply(submit(2, BUY, QS_ORDER_ICEBERG, 20, 50, 0, 4));  // id 2
    CHECK(fills(r) == (std::vector<Fill>{{2, 1, 50, 7}}));
    const auto orders = book.orders();
    CHECK_EQ(orders.size(), std::size_t{1});
    CHECK_EQ(orders[0].quantity, i64{13});
    CHECK_EQ(orders[0].visible, i64{4});
  }
}

void ioc_market_fok() {
  {
    Book book(config());
    book.apply(limit(1, SELL, 10, 100));                    // id 1
    book.apply(submit(2, SELL, QS_ORDER_HIDDEN, 10, 101));  // id 2
    const Reports& r = book.apply(submit(3, BUY, QS_ORDER_IOC, 25, 101));  // id 3
    CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_FILL, QS_REPORT_FILL,
                                        QS_REPORT_CANCELLED}));
    CHECK(fills(r) == (std::vector<Fill>{{3, 1, 100, 10}, {3, 2, 101, 10}}));
    CHECK_EQ(r[3].reason, i64{QS_REASON_UNFILLED_IOC});
    CHECK_EQ(r[3].quantity, i64{5});
    CHECK_EQ(r[3].remaining, i64{0});
    CHECK(book.orders().empty());
    CHECK_EQ(rejection(book, cancel(3)), i64{QS_REASON_ORDER_CLOSED});
  }
  {
    // A market order on an empty side is accepted, then its whole quantity cancelled.
    Book book(config());
    const Reports& r = book.apply(submit(1, BUY, QS_ORDER_MARKET, 9));
    CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_CANCELLED}));
    CHECK_EQ(r[1].reason, i64{QS_REASON_UNFILLED_MARKET});
    CHECK_EQ(r[1].quantity, i64{9});
    CHECK_EQ(r[0].price, i64{0});
  }
  {
    // FOK counts every marketable order, hidden ones and iceberg reserve included.
    auto build = [](Book& book) {
      book.apply(submit(1, SELL, QS_ORDER_ICEBERG, 10, 100, 0, 2));  // id 1: 2 shown, 8 reserve
      book.apply(submit(2, SELL, QS_ORDER_HIDDEN, 5, 101));          // id 2
      book.apply(limit(3, SELL, 50, 102));                           // id 3
    };
    Book kill(config());
    build(kill);
    const auto before = kill.orders();
    const Reports& k = kill.apply(submit(4, BUY, QS_ORDER_FOK, 16, 101));
    CHECK(kinds(k) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_CANCELLED}));
    CHECK_EQ(k[1].reason, i64{QS_REASON_FOK_UNFILLABLE});
    CHECK_EQ(k[1].quantity, i64{16});
    CHECK(all_same(kill.orders(), before, same_order));
    CHECK_EQ(kill.top().last_price, i64{0});

    Book fill(config());
    build(fill);
    const Reports& f = fill.apply(submit(4, BUY, QS_ORDER_FOK, 15, 101));
    CHECK(kinds(f).back() == QS_REPORT_FILL);
    i64 total = 0;
    for (const auto& x : fills(f)) total += std::get<3>(x);
    CHECK_EQ(total, i64{15});
    CHECK_EQ(f.back().remaining, i64{0});
  }
}

void post_only() {
  Book book(config());
  book.apply(submit(1, SELL, QS_ORDER_HIDDEN, 5, 101));  // id 1
  // Hidden liquidity counts: a post-only bid at 101 would trade with it.
  const Reports& r = book.apply(submit(2, BUY, QS_ORDER_POST_ONLY, 5, 101));  // id 2
  CHECK(kinds(r) == std::vector<i64>{QS_REPORT_REJECTED});
  CHECK_EQ(r[0].reason, i64{QS_REASON_POST_ONLY_WOULD_CROSS});
  CHECK_EQ(r[0].order_id, i64{2});
  const Reports& ok = book.apply(submit(2, BUY, QS_ORDER_POST_ONLY, 5, 100));  // id 3
  CHECK(kinds(ok) == std::vector<i64>{QS_REPORT_ACCEPTED});
  CHECK_EQ(book.top().bid, i64{100});
  const i64 stamp = book.orders()[0].priority;
  // Amending it to a crossing price is refused and changes nothing.
  CHECK_EQ(rejection(book, amend(3, 101, 5)), i64{QS_REASON_POST_ONLY_WOULD_CROSS});
  CHECK_EQ(book.orders()[0].price, i64{100});
  CHECK_EQ(book.orders()[0].priority, stamp);
  // A post-only sell rests at the same price as the hidden ask.
  const Reports& s = book.apply(submit(4, SELL, QS_ORDER_POST_ONLY, 5, 101));
  CHECK(kinds(s) == std::vector<i64>{QS_REPORT_ACCEPTED});
  CHECK_EQ(rejection(book, submit(4, SELL, QS_ORDER_POST_ONLY, 5, 100)),
           i64{QS_REASON_POST_ONLY_WOULD_CROSS});
}

void amend_and_cancel() {
  Book book(config());
  book.apply(limit(1, BUY, 10, 100));  // id 1
  book.apply(limit(2, BUY, 10, 100));  // id 2
  book.apply(limit(3, BUY, 10, 100));  // id 3
  const i64 stamp = book.orders()[1].priority;

  // A reduction keeps priority.
  const Reports& down = book.apply(amend(2, 100, 6));
  CHECK(kinds(down) == std::vector<i64>{QS_REPORT_AMENDED});
  CHECK_EQ(down[0].flags, i64{0});
  CHECK_EQ(down[0].quantity, i64{10});
  CHECK_EQ(down[0].remaining, i64{6});
  CHECK_EQ(down[0].price, i64{100});
  CHECK_EQ(down[0].participant, i64{2});
  CHECK_EQ(position_of(book, 2), i64{1});
  CHECK_EQ(book.orders()[1].priority, stamp);
  CHECK_EQ(book.orders()[1].visible, i64{6});

  // An increase loses priority: id 1 goes to the back.
  const Reports& up = book.apply(amend(1, 100, 12));
  CHECK_EQ(up[0].flags, i64{QS_FLAG_PRIORITY_LOST});
  CHECK_EQ(position_of(book, 2), i64{0});
  CHECK_EQ(position_of(book, 3), i64{1});
  CHECK_EQ(position_of(book, 1), i64{2});

  // A price change loses priority and moves the order to its new level.
  const Reports& move = book.apply(amend(3, 99, 10));
  CHECK_EQ(move[0].flags, i64{QS_FLAG_PRIORITY_LOST});
  CHECK_EQ(book.depth().size(), std::size_t{2});
  CHECK_EQ(book.depth()[1].price, i64{99});

  // A crossing amend trades as the aggressor, then rests its remainder.
  book.apply(limit(4, SELL, 5, 102));  // id 7: events 4-6 were amends
  const Reports& cross = book.apply(amend(2, 102, 6));
  CHECK(kinds(cross) == (std::vector<i64>{QS_REPORT_AMENDED, QS_REPORT_FILL}));
  CHECK(fills(cross) == (std::vector<Fill>{{2, 7, 102, 5}}));
  CHECK_EQ(cross[1].side, BUY);
  CHECK_EQ(book.top().bid, i64{102});
  CHECK_EQ(book.top().bid_quantity, i64{1});

  // Refusals: unknown, closed, and invalid new values.
  CHECK_EQ(rejection(book, amend(99, 100, 5)), i64{QS_REASON_UNKNOWN_ORDER});
  CHECK_EQ(rejection(book, amend(7, 102, 5)), i64{QS_REASON_ORDER_CLOSED});
  CHECK_EQ(rejection(book, amend(8, 102, 5)), i64{QS_REASON_UNKNOWN_ORDER});
  CHECK_EQ(rejection(book, amend(1, 100, 0)), i64{QS_REASON_INVALID_QUANTITY});
  CHECK_EQ(rejection(book, amend(1, 0, 5)), i64{QS_REASON_INVALID_PRICE});
  const Reports& refused = book.apply(amend(1, 100, 0));
  CHECK_EQ(refused[0].order_id, i64{1});
  CHECK_EQ(refused[0].remaining, i64{12});
  CHECK_EQ(refused[0].participant, i64{1});

  // Cancel reports the open quantity it removed; a second cancel is refused.
  const Reports& gone = book.apply(cancel(1));
  CHECK(kinds(gone) == std::vector<i64>{QS_REPORT_CANCELLED});
  CHECK_EQ(gone[0].reason, i64{QS_REASON_CANCEL_REQUESTED});
  CHECK_EQ(gone[0].quantity, i64{12});
  CHECK_EQ(gone[0].remaining, i64{0});
  CHECK_EQ(rejection(book, cancel(1)), i64{QS_REASON_ORDER_CLOSED});
  CHECK_EQ(rejection(book, amend(1, 100, 5)), i64{QS_REASON_ORDER_CLOSED});

  // Tick and lot rules apply to amends.
  Book coarse(config(5, 10));
  coarse.apply(limit(1, BUY, 20, 100));
  CHECK_EQ(rejection(coarse, amend(1, 100, 15)), i64{QS_REASON_LOT_SIZE});
  CHECK_EQ(rejection(coarse, amend(1, 102, 20)), i64{QS_REASON_TICK_SIZE});

  // An iceberg reduced below its slice shows the smaller quantity, keeping priority.
  Book ice(config());
  ice.apply(submit(1, SELL, QS_ORDER_ICEBERG, 30, 50, 0, 10));
  ice.apply(amend(1, 50, 4));
  CHECK_EQ(ice.orders()[0].visible, i64{4});
  CHECK_EQ(ice.orders()[0].quantity, i64{4});
  // and an increase reloads a full slice.
  ice.apply(amend(1, 50, 25));
  CHECK_EQ(ice.orders()[0].visible, i64{10});

  // The same price and quantity changes nothing and keeps priority.
  Book same(config());
  same.apply(limit(1, BUY, 10, 100));
  same.apply(limit(2, BUY, 10, 100));
  const i64 first = same.orders()[0].priority;
  const Reports& noop = same.apply(amend(1, 100, 10));
  CHECK(kinds(noop) == std::vector<i64>{QS_REPORT_AMENDED});
  CHECK_EQ(noop[0].flags, i64{0});
  CHECK_EQ(noop[0].quantity, i64{10});
  CHECK_EQ(noop[0].remaining, i64{10});
  CHECK_EQ(position_of(same, 1), i64{0});
  CHECK_EQ(same.orders()[0].priority, first);
}

void stops() {
  {
    Book book(config());
    // No trade yet, so the stop waits outside the book.
    const Reports& w = book.apply(submit(1, BUY, QS_ORDER_STOP, 5, 0, 105));  // id 1
    CHECK(kinds(w) == std::vector<i64>{QS_REPORT_ACCEPTED});
    CHECK(book.orders().empty());
    const auto waiting = book.stops();
    CHECK_EQ(waiting.size(), std::size_t{1});
    CHECK_EQ(waiting[0].stop_price, i64{105});
    CHECK_EQ(waiting[0].position, i64{-1});
    CHECK_EQ(book.stats().stops, i64{1});
    CHECK_EQ(rejection(book, amend(1, 100, 5)), i64{QS_REASON_NOT_AMENDABLE});  // event 2

    book.apply(limit(2, SELL, 3, 105));   // id 3
    book.apply(limit(3, SELL, 10, 106));  // id 4
    // A trade at 105 triggers the buy stop, which then buys 5 at market.
    const Reports& r = book.apply(limit(4, BUY, 3, 105));  // id 5
    CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_FILL, QS_REPORT_TRIGGERED,
                                        QS_REPORT_FILL}));
    CHECK(fills(r) == (std::vector<Fill>{{5, 3, 105, 3}, {1, 4, 106, 5}}));
    CHECK_EQ(r[2].order_id, i64{1});
    CHECK_EQ(r[2].quantity, i64{5});
    CHECK_EQ(r[3].side, BUY);
    CHECK(book.stops().empty());

    // The last trade (106) is already through this stop-limit, so it triggers at once.
    const Reports& now = book.apply(submit(5, BUY, QS_ORDER_STOP_LIMIT, 2, 106, 100));  // id 6
    CHECK(kinds(now) ==
          (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_TRIGGERED, QS_REPORT_FILL}));
    CHECK(fills(now) == (std::vector<Fill>{{6, 4, 106, 2}}));
    // A triggered stop-limit that cannot fill rests as a limit order.
    const Reports& rest = book.apply(submit(6, BUY, QS_ORDER_STOP_LIMIT, 4, 104, 100));  // id 7
    CHECK(kinds(rest) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_TRIGGERED}));
    CHECK_EQ(book.top().bid, i64{104});
    const auto orders = book.orders();
    CHECK_EQ(find(orders, 7)->type, i64{QS_ORDER_STOP_LIMIT});
    CHECK_EQ(find(orders, 7)->stop_price, i64{100});
    // A sell stop below the last trade waits; cancelling removes it.
    book.apply(submit(7, SELL, QS_ORDER_STOP, 4, 0, 104));  // id 8
    CHECK_EQ(book.stops().size(), std::size_t{1});
    const Reports& c = book.apply(cancel(8));
    CHECK_EQ(c[0].quantity, i64{4});
    CHECK(book.stops().empty());
  }
  {
    // A cascade: each released stop's trades can trigger the next.
    Book book(config());
    book.apply(limit(1, BUY, 5, 100));                       // id 1
    book.apply(limit(2, BUY, 5, 99));                        // id 2
    book.apply(limit(3, BUY, 5, 98));                        // id 3
    book.apply(submit(4, SELL, QS_ORDER_STOP, 5, 0, 99));    // id 4
    book.apply(submit(5, SELL, QS_ORDER_STOP, 5, 0, 100));   // id 5
    const Reports& r = book.apply(limit(6, SELL, 5, 100));   // id 6
    // The trade at 100 triggers only id 5 (stop 100). Its sale at 99 triggers id 4.
    CHECK(fills(r) == (std::vector<Fill>{{6, 1, 100, 5}, {5, 2, 99, 5}, {4, 3, 98, 5}}));
    CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_FILL, QS_REPORT_TRIGGERED,
                                        QS_REPORT_FILL, QS_REPORT_TRIGGERED, QS_REPORT_FILL}));
    CHECK_EQ(book.top().last_price, i64{98});
  }
  {
    // Stops triggered together are released lowest id first; a stop whose
    // market order finds no liquidity has its remainder cancelled.
    Book book(config());
    book.apply(limit(1, BUY, 4, 100));                      // id 1
    book.apply(submit(2, SELL, QS_ORDER_STOP, 3, 0, 100));  // id 2
    book.apply(submit(3, SELL, QS_ORDER_STOP, 3, 0, 101));  // id 3
    const Reports& r = book.apply(limit(4, SELL, 1, 100));  // id 4
    CHECK(fills(r) == (std::vector<Fill>{{4, 1, 100, 1}, {2, 1, 100, 3}}));
    CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_FILL, QS_REPORT_TRIGGERED,
                                        QS_REPORT_FILL, QS_REPORT_TRIGGERED,
                                        QS_REPORT_CANCELLED}));
    CHECK_EQ(r[4].order_id, i64{3});
    CHECK_EQ(r[5].reason, i64{QS_REASON_UNFILLED_MARKET});
    CHECK_EQ(r[5].quantity, i64{3});
  }
}

// Pegged orders (rules version 3). The reference prices are the best displayed
// bid and ask of orders that are not pegged; a re-price takes a new priority
// stamp, as a Cboe BZX pegged order takes a new timestamp (BZX Rule 11.9(c)).
void pegs() {
  constexpr i64 PRIMARY = QS_ORDER_PEG_PRIMARY;
  constexpr i64 MIDPOINT = QS_ORDER_PEG_MIDPOINT;
  {
    // Validation: cap on the grid, no stop price or display, offset only on a primary peg.
    Book book(config(5, 10));
    CHECK_EQ(rejection(book, submit(1, BUY, QS_ORDER_LIMIT, 10, 100, 0, 0, 1)),
             i64{QS_REASON_INVALID_PEG_OFFSET});
    CHECK_EQ(rejection(book, peg(1, BUY, MIDPOINT, 10, 0, 1)), i64{QS_REASON_INVALID_PEG_OFFSET});
    CHECK_EQ(rejection(book, peg(1, BUY, PRIMARY, 10, 0, QS_BOOK_MAX_PEG_OFFSET + 1)),
             i64{QS_REASON_INVALID_PEG_OFFSET});
    CHECK_EQ(rejection(book, peg(1, SELL, PRIMARY, 10, 0, -QS_BOOK_MAX_PEG_OFFSET - 1)),
             i64{QS_REASON_INVALID_PEG_OFFSET});
    CHECK_EQ(rejection(book, peg(1, BUY, PRIMARY, 10, 101)), i64{QS_REASON_TICK_SIZE});
    CHECK_EQ(rejection(book, peg(1, BUY, PRIMARY, 10, -5)), i64{QS_REASON_INVALID_PRICE});
    CHECK_EQ(rejection(book, submit(1, BUY, PRIMARY, 10, 0, 100)),
             i64{QS_REASON_INVALID_STOP_PRICE});
    CHECK_EQ(rejection(book, submit(1, BUY, MIDPOINT, 10, 0, 0, 10)),
             i64{QS_REASON_INVALID_DISPLAY});
    CHECK_EQ(rejection(book, peg(1, BUY, PRIMARY, 15)), i64{QS_REASON_LOT_SIZE});
    const Reports& r = book.apply(peg(1, BUY, PRIMARY, 10, 0, QS_BOOK_MAX_PEG_OFFSET));
    CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_REPRICED}));
    CHECK_EQ(r[1].price, i64{0});  // no bid to peg to: it waits without a price
    CHECK_EQ(rejection(book, amend(r[0].order_id, 100, 10)), i64{QS_REASON_NOT_AMENDABLE});
  }
  {
    // A primary peg follows the best non-pegged displayed bid; each re-price
    // sends it to the back of its new level.
    Book book(config());
    book.apply(limit(1, BUY, 10, 100));   // 1
    book.apply(limit(2, SELL, 10, 105));  // 2
    const Reports& entry = book.apply(peg(3, BUY, PRIMARY, 5));  // 3
    CHECK(kinds(entry) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_REPRICED}));
    CHECK_EQ(entry[1].price, i64{100});
    CHECK_EQ(entry[1].flags, i64{0});
    CHECK_EQ(position_of(book, 3), i64{1});
    CHECK(repriced(book.apply(limit(4, BUY, 10, 100))).empty());  // 4: the reference held
    CHECK_EQ(position_of(book, 3), i64{1});
    const Reports& up = book.apply(limit(5, BUY, 10, 101));  // 5
    CHECK(repriced(up) == std::vector<i64>{101});
    CHECK_EQ(up.back().flags, i64{QS_FLAG_PRIORITY_LOST});
    CHECK_EQ(position_of(book, 3), i64{1});
    CHECK(repriced(book.apply(cancel(5))) == std::vector<i64>{100});  // 6
    CHECK_EQ(position_of(book, 3), i64{2});  // behind orders 1 and 4 now
    CHECK_EQ(book.top().bid, i64{100});
    CHECK_EQ(book.top().bid_quantity, i64{25});  // a primary peg is displayed
    // The ask moving leaves the bid peg's price, so it keeps its place.
    CHECK(repriced(book.apply(limit(6, SELL, 10, 104))).empty());  // 7
    CHECK_EQ(position_of(book, 3), i64{2});
    const Reports& hit = book.apply(limit(7, SELL, 25, 100));  // 8
    CHECK(fills(hit) == (std::vector<Fill>{{8, 1, 100, 10}, {8, 4, 100, 10}, {8, 3, 100, 5}}));
  }
  {
    // Offsets, the clamp one tick inside the opposite reference, and the cap.
    Book book(config());
    book.apply(limit(1, BUY, 10, 100));   // 1
    book.apply(limit(2, SELL, 10, 105));  // 2
    CHECK(repriced(book.apply(peg(3, BUY, PRIMARY, 5, 0, 2))) == std::vector<i64>{102});    // 3
    CHECK(repriced(book.apply(peg(3, BUY, PRIMARY, 5, 0, 10))) == std::vector<i64>{104});   // 4
    CHECK(repriced(book.apply(peg(3, BUY, PRIMARY, 5, 0, -3))) == std::vector<i64>{97});    // 5
    CHECK(repriced(book.apply(peg(3, BUY, PRIMARY, 5, 99, 0))) == std::vector<i64>{99});    // 6
    // A sell peg one tick inside the ask meets the buy peg there and trades at its price.
    const Reports& met = book.apply(peg(4, SELL, PRIMARY, 5, 0, 1));  // 7
    CHECK(repriced(met) == std::vector<i64>{104});
    CHECK((fills(met) == std::vector<Fill>{{7, 4, 104, 5}}));
    // A new best bid moves every uncapped bid peg; the capped one keeps price and place.
    const i64 stamp = find(book.orders(), 6)->priority;
    const Reports& moved = book.apply(limit(5, BUY, 10, 101));  // 8
    CHECK(repriced(moved) == (std::vector<i64>{103, 98}));
    CHECK_EQ(price_of(book, 3), i64{103});
    CHECK_EQ(price_of(book, 5), i64{98});
    CHECK_EQ(price_of(book, 6), i64{99});
    CHECK_EQ(find(book.orders(), 6)->priority, stamp);
    // A sell peg's cap is a floor.
    CHECK(repriced(book.apply(peg(6, SELL, PRIMARY, 5, 106))) == std::vector<i64>{106});  // 9
  }
  {
    // Without its reference a peg waits, off the book, and comes back with a new stamp.
    Book book(config());
    const Reports& entry = book.apply(peg(1, BUY, PRIMARY, 5));  // 1
    CHECK(repriced(entry) == std::vector<i64>{0});
    CHECK(waiting(book, 1));
    CHECK(book.orders().empty());
    CHECK_EQ(book.stats().stops, i64{1});
    CHECK_EQ(book.stats().orders, i64{0});
    CHECK(repriced(book.apply(limit(2, BUY, 10, 100))) == std::vector<i64>{100});  // 2
    CHECK_EQ(position_of(book, 1), i64{1});
    CHECK(!waiting(book, 1));
    CHECK(repriced(book.apply(cancel(2))) == std::vector<i64>{0});  // 3
    CHECK(waiting(book, 1));
    CHECK(book.orders().empty());
    const Reports& gone = book.apply(cancel(1));  // 4
    CHECK(kinds(gone) == std::vector<i64>{QS_REPORT_CANCELLED});
    CHECK_EQ(gone[0].quantity, i64{5});
    CHECK_EQ(book.stats().stops, i64{0});
    // A midpoint peg needs both sides.
    book.apply(limit(2, BUY, 10, 100));  // 5
    CHECK(repriced(book.apply(peg(3, SELL, MIDPOINT, 5))) == std::vector<i64>{0});  // 6
    CHECK(waiting(book, 6));
    CHECK(repriced(book.apply(limit(4, SELL, 10, 104))) == std::vector<i64>{102});  // 7
    const auto resting = book.orders();
    const qs_book_order* mid = find(resting, 6);
    CHECK(mid != nullptr && mid->visible == 0 && mid->price == 102);
    CHECK_EQ(book.top().ask, i64{104});  // never displayed
    CHECK(same_level(book.depth()[1], qs_book_level{SELL, 102, 0, 5, 1}));
  }
  {
    // The midpoint on a tick grid of 5: an odd spread rounds away from the other side.
    Book book(config(5, 1));
    book.apply(limit(1, BUY, 10, 100));   // 1
    book.apply(limit(2, SELL, 10, 115));  // 2: three ticks wide
    CHECK(repriced(book.apply(peg(3, BUY, MIDPOINT, 5))) == std::vector<i64>{105});   // 3
    CHECK(repriced(book.apply(peg(4, SELL, MIDPOINT, 5))) == std::vector<i64>{110});  // 4
    CHECK_EQ(book.top().bid, i64{100});
    CHECK_EQ(book.top().ask, i64{115});
    // An ask at 110 makes the spread two ticks: both pegs price at 105 and meet there.
    const Reports& met = book.apply(limit(5, SELL, 10, 110));  // 5
    CHECK(repriced(met) == std::vector<i64>{105});
    CHECK((fills(met) == std::vector<Fill>{{4, 3, 105, 5}}));
    // A capped midpoint bid joins the 100 level, behind the displayed order.
    CHECK(repriced(book.apply(peg(6, BUY, MIDPOINT, 5, 100))) == std::vector<i64>{100});  // 6
    CHECK_EQ(position_of(book, 6), i64{1});
    const Reports& sweep = book.apply(submit(7, SELL, QS_ORDER_MARKET, 15));  // 7
    CHECK(fills(sweep) == (std::vector<Fill>{{7, 1, 100, 10}, {7, 6, 100, 5}}));
  }
  {
    // A re-priced peg that is marketable against non-displayed interest trades.
    Book book(config());
    book.apply(limit(1, BUY, 10, 100));                       // 1
    book.apply(limit(2, SELL, 10, 105));                      // 2
    book.apply(submit(3, SELL, QS_ORDER_HIDDEN, 4, 102));     // 3
    const Reports& r = book.apply(peg(4, BUY, PRIMARY, 6, 0, 2));  // 4
    CHECK((fills(r) == std::vector<Fill>{{4, 3, 102, 4}}));
    CHECK_EQ(price_of(book, 4), i64{102});
    CHECK_EQ(book.top().bid, i64{102});
    CHECK_EQ(book.top().bid_quantity, i64{2});
  }
  {
    // Re-pricing is part of the rules, not of the log: a replay gives the same reports.
    Book book(config(1, 1, QS_MATCH_PRO_RATA));
    std::vector<Reports> produced;
    for (const auto& e :
         {limit(1, BUY, 10, 100), peg(2, BUY, PRIMARY, 5), peg(3, BUY, MIDPOINT, 7),
          limit(4, SELL, 10, 104), peg(5, SELL, PRIMARY, 6, 0, 1), limit(6, BUY, 10, 101),
          submit(7, SELL, QS_ORDER_MARKET, 9), cancel(6), peg(8, SELL, MIDPOINT, 3, 0)}) {
      produced.push_back(book.apply(e));
    }
    Book again(config(1, 1, QS_MATCH_PRO_RATA));
    const std::string log = book.save();
    const Book loaded = Book::load(log);
    CHECK(all_same(loaded.orders(), book.orders(), same_order));
    CHECK(all_same(loaded.stops(), book.stops(), same_order));
    CHECK_EQ(loaded.save(), log);
    std::size_t at = 0;
    for (const auto& e :
         {limit(1, BUY, 10, 100), peg(2, BUY, PRIMARY, 5), peg(3, BUY, MIDPOINT, 7),
          limit(4, SELL, 10, 104), peg(5, SELL, PRIMARY, 6, 0, 1), limit(6, BUY, 10, 101),
          submit(7, SELL, QS_ORDER_MARKET, 9), cancel(6), peg(8, SELL, MIDPOINT, 3, 0)}) {
      CHECK(all_same(again.apply(e), produced[at++], same_report));
    }
  }
}

void pro_rata() {
  {
    // Bids of 50, 30 and 20 lots, in that order; a sell of 33 lots.
    //   floor(33 * 50 / 100) = floor(16.5) = 16
    //   floor(33 * 30 / 100) = floor(9.9)  = 9
    //   floor(33 * 20 / 100) = floor(6.6)  = 6
    // 16 + 9 + 6 = 31, so 2 leftover lots go to the first two in time: 17, 10, 6.
    Book book(config(1, 1, QS_MATCH_PRO_RATA));
    book.apply(limit(1, BUY, 50, 100));  // id 1
    book.apply(limit(2, BUY, 30, 100));  // id 2
    book.apply(limit(3, BUY, 20, 100));  // id 3
    const Reports& r = book.apply(limit(4, SELL, 33, 100));
    CHECK(fills(r) == (std::vector<Fill>{{4, 1, 100, 17}, {4, 2, 100, 10}, {4, 3, 100, 6}}));
    const auto accounts = book.accounts();
    CHECK_EQ(accounts[0].position, i64{17});
    CHECK_EQ(accounts[0].cash, i64{-1700});
    CHECK_EQ(accounts[3].position, i64{-33});
    CHECK_EQ(accounts[3].cash, i64{3300});
  }
  {
    // Lot size 10: bids of 70, 20 and 10 shares (7, 2, 1 lots); a sell of 50 (5 lots).
    //   floor(5 * 7 / 10) = floor(3.5) = 3
    //   floor(5 * 2 / 10) = floor(1.0) = 1
    //   floor(5 * 1 / 10) = floor(0.5) = 0
    // 3 + 1 + 0 = 4 lots, so 1 leftover lot goes to the first in time: 4, 1, 0 lots.
    Book book(config(1, 10, QS_MATCH_PRO_RATA));
    book.apply(limit(1, BUY, 70, 100));
    book.apply(limit(2, BUY, 20, 100));
    book.apply(limit(3, BUY, 10, 100));
    const Reports& r = book.apply(limit(4, SELL, 50, 100));
    CHECK(fills(r) == (std::vector<Fill>{{4, 1, 100, 40}, {4, 2, 100, 10}}));
    CHECK_EQ(position_of(book, 3), i64{2});  // 30, 10 and 10 remain, in time order
  }
  {
    // Leftovers by time, even to orders whose floor is 0. Bids of 1, 1 and 8; a sell of 3.
    //   floor(3 * 1 / 10) = 0, floor(3 * 1 / 10) = 0, floor(3 * 8 / 10) = floor(2.4) = 2
    // 2 allocated, 1 leftover lot to the first in time: 1, 0, 2.
    Book book(config(1, 1, QS_MATCH_PRO_RATA));
    book.apply(limit(1, BUY, 1, 100));
    book.apply(limit(2, BUY, 1, 100));
    book.apply(limit(3, BUY, 8, 100));
    const Reports& r = book.apply(limit(4, SELL, 3, 100));
    CHECK(fills(r) == (std::vector<Fill>{{4, 1, 100, 1}, {4, 3, 100, 2}}));
  }
  {
    // An aggressor at least as large as a level takes all of it with no rounding,
    // then the next level is shared: 5 + 5 at 100, then 5 of 10 at 99.
    Book book(config(1, 1, QS_MATCH_PRO_RATA));
    book.apply(limit(1, BUY, 5, 100));
    book.apply(limit(2, BUY, 5, 100));
    book.apply(limit(3, BUY, 10, 99));
    const Reports& r = book.apply(submit(4, SELL, QS_ORDER_MARKET, 15));
    CHECK(fills(r) == (std::vector<Fill>{{4, 1, 100, 5}, {4, 2, 100, 5}, {4, 3, 99, 5}}));
  }
  {
    // Icebergs offer their slice. Round 1: 10 >= 4 + 4, so both fill fully; the
    // iceberg replenishes to the back. Round 2: 2 of the new slice of 4.
    Book book(config(1, 1, QS_MATCH_PRO_RATA));
    book.apply(submit(1, BUY, QS_ORDER_ICEBERG, 20, 100, 0, 4));  // id 1
    book.apply(limit(2, BUY, 4, 100));                            // id 2
    const Reports& r = book.apply(limit(3, SELL, 10, 100));
    CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_FILL, QS_REPORT_FILL,
                                        QS_REPORT_REPLENISHED, QS_REPORT_FILL}));
    CHECK(fills(r) == (std::vector<Fill>{{3, 1, 100, 4}, {3, 2, 100, 4}, {3, 1, 100, 2}}));
    CHECK_EQ(book.orders()[0].quantity, i64{14});
    CHECK_EQ(book.orders()[0].visible, i64{2});
  }
  {
    // The hidden tier is shared after the displayed tier, by open quantity.
    // Displayed: 9 >= 4, so 4. Hidden 6 and 4 share 5:
    //   floor(5 * 6 / 10) = 3, floor(5 * 4 / 10) = 2; no leftover.
    Book book(config(1, 1, QS_MATCH_PRO_RATA));
    book.apply(submit(1, BUY, QS_ORDER_HIDDEN, 6, 100));  // id 1
    book.apply(limit(2, BUY, 4, 100));                    // id 2
    book.apply(submit(3, BUY, QS_ORDER_HIDDEN, 4, 100));  // id 3
    const Reports& r = book.apply(limit(4, SELL, 9, 100));
    CHECK(fills(r) == (std::vector<Fill>{{4, 2, 100, 4}, {4, 1, 100, 3}, {4, 3, 100, 2}}));
  }
}

// A book exercising every report kind, for the log tests.
void busy(Book& book) {
  book.apply(limit(1, BUY, 10, 100));
  book.apply(submit(2, BUY, QS_ORDER_ICEBERG, 30, 99, 0, 10));
  book.apply(submit(3, SELL, QS_ORDER_HIDDEN, 5, 103));
  book.apply(limit(4, SELL, 8, 102));
  book.apply(submit(5, SELL, QS_ORDER_STOP, 6, 0, 99));
  book.apply(limit(6, SELL, 12, 100));
  book.apply(amend(4, 101, 9));
  book.apply(limit(7, BUY, 3, 0));
  book.apply(cancel(3));
  book.apply(submit(8, BUY, QS_ORDER_FOK, 50, 103));
  book.apply(submit(9, BUY, QS_ORDER_IOC, 20, 102));
}

void event_log() {
  for (const i64 matching : {i64{QS_MATCH_PRICE_TIME}, i64{QS_MATCH_PRO_RATA}}) {
    Book book(config(1, 1, matching));
    busy(book);
    const std::string log = book.save();
    CHECK_EQ(log.size(), std::size_t{48 + 80 * 11});
    CHECK_EQ(log.substr(0, 8), std::string("QSBOOKLG"));
    CHECK_EQ(static_cast<unsigned char>(log[8]), 2u);   // format (2: the peg offset)
    CHECK_EQ(static_cast<unsigned char>(log[12]), 3u);  // rules (3: pegged orders)
    CHECK_EQ(static_cast<unsigned char>(log[32]), static_cast<unsigned char>(matching));
    CHECK_EQ(static_cast<unsigned char>(log[40]), 11u);  // event count

    const Book again = Book::load(log);
    CHECK_EQ(again.save(), log);
    CHECK(all_same(again.orders(), book.orders(), same_order));
    CHECK(all_same(again.stops(), book.stops(), same_order));
    CHECK(all_same(again.depth(), book.depth(), same_level));
    CHECK_EQ(again.report_total(), book.report_total());
    CHECK_EQ(again.top().last_price, book.top().last_price);
    CHECK_EQ(again.accounts().size(), book.accounts().size());
    CHECK(all_same(again.reports(), book.reports(), same_report));
    const auto a = again.accounts();
    const auto b = book.accounts();
    for (std::size_t i = 0; i < a.size() && i < b.size(); ++i) {
      CHECK_EQ(a[i].cash, b[i].cash);
      CHECK_EQ(a[i].position, b[i].position);
    }
  }
  Book book(config());
  busy(book);
  const std::string log = book.save();
  auto corrupt = [&](std::size_t at, char value) {
    std::string bad = log;
    bad[at] = value;
    return bad;
  };
  CHECK_THROWS(Book::load(corrupt(0, 'X')));                    // magic
  CHECK_THROWS(Book::load(corrupt(8, 1)));                      // format 1 (no peg offset)
  CHECK_THROWS(Book::load(corrupt(12, 1)));                     // rules version 1 (M9)
  CHECK_THROWS(Book::load(corrupt(12, 2)));                     // rules version 2 (no pegs)
  CHECK_THROWS(Book::load(corrupt(12, 4)));                     // a later rules version
  CHECK_THROWS(Book::load(corrupt(16, 0)));                     // tick size 0
  CHECK_THROWS(Book::load(corrupt(40, 12)));                    // count
  CHECK_THROWS(Book::load(corrupt(48 + 24, 5)));                // first submit's id
  CHECK_THROWS(Book::load(std::string_view(log).substr(0, log.size() - 1)));
  CHECK_THROWS(Book::load(std::string_view(log).substr(0, 20)));
  const Book empty = Book::load(Book(config(5, 10, QS_MATCH_PRO_RATA)).save());
  CHECK_EQ(empty.config().lot_size, i64{10});
  CHECK_EQ(empty.config().matching, i64{QS_MATCH_PRO_RATA});
}

void overflow_fails_the_book() {
  // Ten fills of 10^9 at 10^9: the buyer's cash would reach -10^19, beyond int64.
  Book book(config());
  const i64 big = QS_BOOK_MAX_QUANTITY;
  for (int i = 0; i < 10; ++i) book.apply(limit(2, SELL, big, QS_BOOK_MAX_PRICE));
  for (int i = 0; i < 9; ++i) book.apply(submit(1, BUY, QS_ORDER_MARKET, big));
  CHECK_EQ(book.accounts()[0].cash, i64{-9000000000000000000});
  CHECK_THROWS(book.apply(submit(1, BUY, QS_ORDER_MARKET, big)));
  CHECK(book.failed());
  CHECK_THROWS(book.apply(cancel(1)));
}

// The fill cap (docs/ORDER_BOOK.md, "Limits"): one event makes at most
// QS_BOOK_MAX_FILLS fills. An aggressor that would make one more has its
// remainder cancelled with FILL_LIMIT; the book never fails for it.
void fill_limit() {
  const i64 cap = QS_BOOK_MAX_FILLS;
  CHECK_EQ(cap, i64{10000});
  i64 count = 0;
  auto count_kind = [&count](const Reports& r, i64 kind) {
    count = 0;
    for (const auto& x : r) count += x.kind == kind;
    return count;
  };
  {
    // Price-time. An iceberg of 20000 lots showing 1 at a time, and a buy stop
    // at 100 that waits because nothing has traded.
    Book book(config());
    book.apply(submit(1, SELL, QS_ORDER_ICEBERG, 20000, 100, 0, 1));  // id 1
    book.apply(submit(3, BUY, QS_ORDER_STOP, 7, 0, 100));             // id 2
    const Reports& r = book.apply(submit(2, BUY, QS_ORDER_MARKET, 20000));  // id 3
    // 10000 one-lot fills, each followed by a replenishment; the 10001st fill
    // is not made, so the market order's last 10000 lots are cancelled.
    CHECK_EQ(count_kind(r, QS_REPORT_FILL), cap);
    CHECK_EQ(count_kind(r, QS_REPORT_REPLENISHED), cap);
    const auto& cancelled = r[r.size() - 3];
    CHECK_EQ(cancelled.kind, i64{QS_REPORT_CANCELLED});
    CHECK_EQ(cancelled.reason, i64{QS_REASON_FILL_LIMIT});
    CHECK_EQ(cancelled.order_id, i64{3});
    CHECK_EQ(cancelled.quantity, i64{10000});
    // The prints at 100 triggered the stop. The budget is spent, so it is
    // released and cancelled before it trades.
    CHECK_EQ(r[r.size() - 2].kind, i64{QS_REPORT_TRIGGERED});
    CHECK_EQ(r.back().kind, i64{QS_REPORT_CANCELLED});
    CHECK_EQ(r.back().reason, i64{QS_REASON_FILL_LIMIT});
    CHECK_EQ(r.back().order_id, i64{2});
    CHECK_EQ(r.back().quantity, i64{7});
    CHECK(!book.failed());
    CHECK_EQ(book.orders().size(), std::size_t{1});
    CHECK_EQ(book.orders()[0].quantity, i64{10000});
    CHECK_EQ(book.accounts()[1].position, i64{10000});  // participant 2 bought 10000
    // The budget is per event: the next event trades again.
    const Reports& next = book.apply(submit(2, BUY, QS_ORDER_IOC, 3, 100));
    CHECK_EQ(count_kind(next, QS_REPORT_FILL), i64{3});
    CHECK_EQ(next.back().kind, i64{QS_REPORT_REPLENISHED});
  }
  {
    // An amended order that crosses is an aggressor like any other.
    Book book(config());
    book.apply(submit(1, SELL, QS_ORDER_ICEBERG, 10005, 100, 0, 1));  // id 1
    book.apply(limit(2, BUY, 10005, 99));                             // id 2
    const Reports& r = book.apply(amend(2, 100, 10005));
    CHECK_EQ(count_kind(r, QS_REPORT_FILL), cap);
    CHECK_EQ(r.back().kind, i64{QS_REPORT_CANCELLED});
    CHECK_EQ(r.back().reason, i64{QS_REASON_FILL_LIMIT});
    CHECK_EQ(r.back().quantity, i64{5});
    CHECK_EQ(book.top().bid, i64{0});  // the remainder did not rest
  }
  {
    // Pro-rata rounds are never split. 10001 one-lot sells at 100: a buy of
    // 10001 covers the whole tier (X >= A), so the round would make 10001
    // fills, one more than the cap. It is not started: no fills at all.
    Book book(config(1, 1, QS_MATCH_PRO_RATA));
    for (i64 i = 0; i < cap + 1; ++i) book.apply(limit(1, SELL, 1, 100));
    const auto before = book.orders();
    const Reports& r = book.apply(submit(2, BUY, QS_ORDER_MARKET, cap + 1));
    CHECK(kinds(r) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_CANCELLED}));
    CHECK_EQ(r[1].reason, i64{QS_REASON_FILL_LIMIT});
    CHECK_EQ(r[1].quantity, cap + 1);
    CHECK(all_same(book.orders(), before, same_order));
  }
  {
    // Two levels: 9999 one-lot sells at 100, two at 101. The round at 100
    // makes 9999 fills; the round at 101 would make 2 more, 10001 in all, so
    // it is not started and the last 2 lots are cancelled.
    Book book(config(1, 1, QS_MATCH_PRO_RATA));
    for (i64 i = 0; i < cap - 1; ++i) book.apply(limit(1, SELL, 1, 100));
    book.apply(limit(1, SELL, 1, 101));
    book.apply(limit(1, SELL, 1, 101));
    const Reports& r = book.apply(submit(2, BUY, QS_ORDER_MARKET, cap + 1));
    CHECK_EQ(count_kind(r, QS_REPORT_FILL), cap - 1);
    CHECK_EQ(r.back().reason, i64{QS_REASON_FILL_LIMIT});
    CHECK_EQ(r.back().quantity, i64{2});
    CHECK_EQ(book.depth().size(), std::size_t{1});
    CHECK_EQ(book.depth()[0].orders, i64{2});
  }
  {
    // FOK stays all-or-nothing: it is checked against a bound before it
    // touches the book. The bound is the smaller of the slices it could meet
    // (1 per order, 1 + ceil(reserve / display) per iceberg) and its own lots,
    // since every fill is at least one lot. An iceberg of 10001 lots showing 1
    // has 1 + 10000 = 10001 slices.
    for (const i64 matching : {i64{QS_MATCH_PRICE_TIME}, i64{QS_MATCH_PRO_RATA}}) {
      Book book(config(1, 1, matching));
      book.apply(submit(1, SELL, QS_ORDER_ICEBERG, cap + 1, 100, 0, 1));  // id 1
      // 10001 lots: min(10001 slices, 10001 lots) = 10001 > 10000, killed whole.
      const Reports& kill = book.apply(submit(2, BUY, QS_ORDER_FOK, cap + 1, 100));
      CHECK(kinds(kill) == (std::vector<i64>{QS_REPORT_ACCEPTED, QS_REPORT_CANCELLED}));
      CHECK_EQ(kill[1].reason, i64{QS_REASON_FILL_LIMIT});
      CHECK_EQ(book.orders()[0].quantity, cap + 1);
      // 10000 lots: min(10001, 10000) = 10000 fills at most, within the cap.
      const Reports& fill = book.apply(submit(2, BUY, QS_ORDER_FOK, cap, 100));
      CHECK_EQ(count_kind(fill, QS_REPORT_FILL), cap);
      CHECK_EQ(fill.back().kind, i64{QS_REPORT_REPLENISHED});
      CHECK_EQ(book.orders()[0].quantity, i64{1});
    }
  }
  {
    // Quantity still decides first: an unfillable FOK is FOK_UNFILLABLE.
    Book book(config());
    book.apply(limit(1, SELL, 5, 100));
    const Reports& r = book.apply(submit(2, BUY, QS_ORDER_FOK, 6, 100));
    CHECK_EQ(r[1].reason, i64{QS_REASON_FOK_UNFILLABLE});
  }
  {
    // A capped book replays from its log with the same reports.
    Book book(config());
    book.apply(submit(1, SELL, QS_ORDER_ICEBERG, 10003, 100, 0, 1));
    const Reports original = book.apply(submit(2, BUY, QS_ORDER_MARKET, 10003));
    Book again(config());
    again.apply(submit(1, SELL, QS_ORDER_ICEBERG, 10003, 100, 0, 1));
    CHECK(all_same(again.apply(submit(2, BUY, QS_ORDER_MARKET, 10003)), original, same_report));
    CHECK(all_same(Book::load(book.save()).orders(), book.orders(), same_order));
  }
}

// Reasons of every CANCELLED report, as (order, reason), in order.
std::vector<std::pair<i64, i64>> cancels(const Reports& reports) {
  std::vector<std::pair<i64, i64>> out;
  for (const auto& r : reports)
    if (r.kind == QS_REPORT_CANCELLED) out.emplace_back(r.order_id, r.reason);
  return out;
}

void self_trade_prevention() {
  using Cancels = std::vector<std::pair<i64, i64>>;
  CHECK_THROWS(Book(config(1, 1, QS_MATCH_PRICE_TIME, 4)));
  CHECK_THROWS(Book(config(1, 1, QS_MATCH_PRICE_TIME, -1)));

  // The queue at 100: another's 5 (order 1), own 5 (order 2), another's 5 (order 3).
  auto seeded = [](i64 matching, i64 mode) {
    Book book(config(1, 1, matching, mode));
    book.apply(limit(2, SELL, 5, 100));
    book.apply(limit(1, SELL, 5, 100));
    book.apply(limit(3, SELL, 5, 100));
    return book;
  };

  {  // Cancel newest: trades ahead of its own order, then its remainder is cancelled.
    Book book = seeded(QS_MATCH_PRICE_TIME, QS_STP_CANCEL_NEWEST);
    const Reports r = book.apply(limit(1, BUY, 12, 100));
    CHECK((fills(r) == std::vector<Fill>{Fill{4, 1, 100, 5}}));
    CHECK(cancels(r) == (Cancels{{4, QS_REASON_SELF_TRADE}}));
    CHECK(find(book.orders(), 2) != nullptr);
    CHECK(find(book.orders(), 3) != nullptr);
    CHECK(find(book.orders(), 4) == nullptr);
  }
  {  // Cancel oldest: its resting order goes and matching carries on.
    Book book = seeded(QS_MATCH_PRICE_TIME, QS_STP_CANCEL_OLDEST);
    const Reports r = book.apply(limit(1, BUY, 12, 100));
    CHECK(fills(r) == (std::vector<Fill>{Fill{4, 1, 100, 5}, Fill{4, 3, 100, 5}}));
    CHECK(cancels(r) == (Cancels{{2, QS_REASON_SELF_TRADE}}));
    const std::vector<qs_book_order> resting = book.orders();
    const qs_book_order* rest = find(resting, 4);
    CHECK(rest != nullptr && rest->quantity == 2 && rest->price == 100);
  }
  {  // Cancel both.
    Book book = seeded(QS_MATCH_PRICE_TIME, QS_STP_CANCEL_BOTH);
    const Reports r = book.apply(limit(1, BUY, 12, 100));
    CHECK((fills(r) == std::vector<Fill>{Fill{4, 1, 100, 5}}));
    CHECK(cancels(r) == (Cancels{{2, QS_REASON_SELF_TRADE}, {4, QS_REASON_SELF_TRADE}}));
    CHECK(find(book.orders(), 3) != nullptr);
  }
  {  // Off: the participant trades with itself, as before.
    Book book = seeded(QS_MATCH_PRICE_TIME, QS_STP_NONE);
    const Reports r = book.apply(limit(1, BUY, 12, 100));
    CHECK_EQ(fills(r).size(), std::size_t{3});
    CHECK(cancels(r).empty());
  }
  {  // Pro-rata acts on entering the tier: newest stops before any fill there.
    Book book = seeded(QS_MATCH_PRO_RATA, QS_STP_CANCEL_NEWEST);
    const Reports r = book.apply(limit(1, BUY, 12, 100));
    CHECK(fills(r).empty());
    CHECK(cancels(r) == (Cancels{{4, QS_REASON_SELF_TRADE}}));
  }
  {  // Pro-rata, oldest: own orders leave first, the rest share the quantity.
    Book book = seeded(QS_MATCH_PRO_RATA, QS_STP_CANCEL_OLDEST);
    const Reports r = book.apply(limit(1, BUY, 6, 100));
    CHECK(cancels(r) == (Cancels{{2, QS_REASON_SELF_TRADE}}));
    CHECK(fills(r) == (std::vector<Fill>{Fill{4, 1, 100, 3}, Fill{4, 3, 100, 3}}));
  }
  {  // A FOK meeting its own order is cancelled whole, whatever else could fill it.
    Book book = seeded(QS_MATCH_PRICE_TIME, QS_STP_CANCEL_OLDEST);
    const Reports r = book.apply(submit(1, BUY, QS_ORDER_FOK, 5, 100));
    CHECK(fills(r).empty());
    CHECK(cancels(r) == (Cancels{{4, QS_REASON_SELF_TRADE}}));
    CHECK(find(book.orders(), 2) != nullptr);
    // Out of its price range, its own order does not stop it.
    Book other(config(1, 1, QS_MATCH_PRICE_TIME, QS_STP_CANCEL_NEWEST));
    other.apply(limit(2, SELL, 5, 100));
    other.apply(limit(1, SELL, 5, 101));
    const Reports f = other.apply(submit(1, BUY, QS_ORDER_FOK, 5, 100));
    CHECK((fills(f) == std::vector<Fill>{Fill{3, 1, 100, 5}}));
  }
  {  // A hidden own order stops an aggressor too: the rule is the owner, not visibility.
    Book book(config(1, 1, QS_MATCH_PRICE_TIME, QS_STP_CANCEL_NEWEST));
    book.apply(submit(1, SELL, QS_ORDER_HIDDEN, 5, 100));
    const Reports r = book.apply(submit(1, BUY, QS_ORDER_MARKET, 5));
    CHECK(fills(r).empty());
    CHECK(cancels(r) == (Cancels{{2, QS_REASON_SELF_TRADE}}));
  }
  {  // The log: format 3 carries the mode, and the replay matches; format 2 when off.
    Book book = seeded(QS_MATCH_PRO_RATA, QS_STP_CANCEL_BOTH);
    book.apply(limit(1, BUY, 12, 100));
    const std::string log = book.save();
    CHECK_EQ(log.size(), std::size_t{56 + 80 * 4});
    CHECK(Book::load(log).config().self_trade == QS_STP_CANCEL_BOTH);
    CHECK(all_same(Book::load(log).orders(), book.orders(), same_order));
    Book off = seeded(QS_MATCH_PRO_RATA, QS_STP_NONE);
    CHECK_EQ(off.save().size(), std::size_t{48 + 80 * 3});
    CHECK(Book::load(off.save()).config().self_trade == QS_STP_NONE);
    std::string bad = log;
    bad[40] = 0;  // format 3 saying "none"
    CHECK_THROWS(Book::load(bad));
  }
}

void c_interface() {
  static_assert(sizeof(qs_book_config) == 32, "config layout");
  static_assert(sizeof(qs_book_event) == 80, "event layout");
  static_assert(sizeof(qs_book_report) == 112, "report layout");
  static_assert(sizeof(qs_book_top) == 56, "top layout");
  static_assert(sizeof(qs_book_level) == 40, "level layout");
  static_assert(sizeof(qs_book_order) == 96, "order layout");
  static_assert(sizeof(qs_book_account) == 40, "account layout");
  static_assert(sizeof(qs_book_stats) == 64, "stats layout");

  qs_book* book = nullptr;
  const qs_book_config bad{0, 1, 0, 0};
  CHECK(qs_book_create(&bad, &book) != 0);
  CHECK(book == nullptr);
  CHECK(std::string(qs_last_error()).find("tick") != std::string::npos);
  CHECK(qs_book_create(nullptr, &book) != 0);
  const qs_book_config good{1, 1, QS_MATCH_PRICE_TIME, QS_STP_NONE};
  CHECK_EQ(qs_book_create(&good, &book), 0);
  CHECK(book != nullptr);

  i64 sequence = 0;
  i64 count = 0;
  const qs_book_event a = limit(1, BUY, 10, 100);
  CHECK_EQ(qs_book_apply(book, &a, &sequence, &count), 0);
  CHECK_EQ(sequence, i64{1});
  CHECK_EQ(count, i64{1});
  const qs_book_event b = limit(2, SELL, 4, 100);
  CHECK_EQ(qs_book_apply(book, &b, &sequence, &count), 0);
  CHECK_EQ(count, i64{2});

  // Size query, short buffer, exact buffer.
  i64 n = -1;
  CHECK_EQ(qs_book_reports(book, nullptr, 0, &n), 0);
  CHECK_EQ(n, i64{2});
  qs_book_report reports[2];
  CHECK(qs_book_reports(book, reports, 1, &n) != 0);
  CHECK_EQ(qs_book_reports(book, reports, 2, &n), 0);
  CHECK_EQ(reports[1].kind, i64{QS_REPORT_FILL});
  CHECK_EQ(reports[1].quantity, i64{4});

  qs_book_stats stats{};
  CHECK_EQ(qs_book_summary(book, &stats), 0);
  CHECK_EQ(stats.events, i64{2});
  CHECK_EQ(stats.reports, i64{3});
  CHECK_EQ(stats.last_reports, i64{2});
  CHECK_EQ(stats.orders, i64{1});
  CHECK_EQ(stats.accounts, i64{2});
  qs_book_top top{};
  CHECK_EQ(qs_book_l1(book, &top), 0);
  CHECK_EQ(top.bid_quantity, i64{6});
  qs_book_level levels[1];
  CHECK_EQ(qs_book_l2(book, levels, 1, &n), 0);
  CHECK_EQ(levels[0].total, i64{6});
  qs_book_order orders[1];
  CHECK_EQ(qs_book_l3(book, orders, 1, &n), 0);
  CHECK_EQ(orders[0].filled, i64{4});
  CHECK_EQ(qs_book_stops(book, nullptr, 0, &n), 0);
  CHECK_EQ(n, i64{0});
  qs_book_account accounts[2];
  CHECK_EQ(qs_book_accounts(book, accounts, 2, &n), 0);
  CHECK_EQ(accounts[1].cash, i64{400});

  std::size_t length = 0;
  CHECK_EQ(qs_book_save(book, nullptr, 0, &length), 0);
  CHECK_EQ(length, std::size_t{48 + 2 * 80});
  std::vector<std::uint8_t> bytes(length);
  CHECK(qs_book_save(book, bytes.data(), length - 1, &length) != 0);
  CHECK_EQ(qs_book_save(book, bytes.data(), bytes.size(), &length), 0);
  qs_book* copy = nullptr;
  CHECK_EQ(qs_book_load(bytes.data(), bytes.size(), &copy), 0);
  CHECK_EQ(qs_book_l3(copy, orders, 1, &n), 0);
  CHECK_EQ(orders[0].quantity, i64{6});
  bytes[0] = 'X';
  qs_book* refused = nullptr;
  CHECK(qs_book_load(bytes.data(), bytes.size(), &refused) != 0);
  CHECK(refused == nullptr);

  // Misuse is an error code, never a crash.
  CHECK(qs_book_apply(nullptr, &a, &sequence, &count) != 0);
  CHECK(qs_book_apply(book, nullptr, &sequence, &count) != 0);
  CHECK(qs_book_l3(nullptr, orders, 1, &n) != 0);
  CHECK(qs_book_load(nullptr, 10, &refused) != 0);
  qs_book_destroy(copy);
  qs_book_destroy(book);
  qs_book_destroy(nullptr);
}

}  // namespace

int main() {
  const std::pair<const char*, std::function<void()>> suites[] = {
      {"configuration", configuration},
      {"rejections", rejections},
      {"L1, L2 and L3 views", views},
      {"price-time priority", price_time},
      {"icebergs and hidden orders", icebergs_and_hidden},
      {"IOC, market and FOK", ioc_market_fok},
      {"post-only", post_only},
      {"amend and cancel", amend_and_cancel},
      {"stops and stop-limits", stops},
      {"pegged orders", pegs},
      {"pro-rata allocation", pro_rata},
      {"event log and replay", event_log},
      {"overflow fails the book", overflow_fails_the_book},
      {"fill limit per event", fill_limit},
      {"self-trade prevention", self_trade_prevention},
      {"C interface", c_interface},
  };
  for (const auto& [name, suite] : suites) {
    const int before = failures;
    try {
      suite();
    } catch (const std::exception& error) {
      ++failures;
      std::printf("FAIL %s: unexpected exception: %s\n", name, error.what());
    }
    std::printf("%-34s %s\n", name, failures == before ? "ok" : "FAILED");
  }
  std::printf("%d checks, %d failed\n", checks, failures);
  return failures == 0 ? 0 : 1;
}
