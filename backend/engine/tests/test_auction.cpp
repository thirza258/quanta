// Unit tests for call-auction uncrossing (src/auction.cpp): the hand-worked
// books of backend/tests/test_market_auction.py, each of the four rules, market
// orders, empty and one-sided books, input refusals and the C interface. The
// differential tests against the Python reference run from
// backend/tests/test_market_auction.py.
#include <cstdint>
#include <cstdio>
#include <functional>
#include <utility>
#include <vector>

#include "../include/quanta_sim.h"
#include "../src/auction.hpp"
#include "../src/common.hpp"

namespace {

using quanta::auction::BUY;
using quanta::auction::CallOrder;
using quanta::auction::SELL;
using quanta::auction::uncross;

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

CallOrder order(std::int64_t key, std::int64_t side, std::int64_t quantity, std::int64_t price = 0) {
  return {key, side, quantity, price, 0};
}

using Rows = std::vector<std::vector<std::int64_t>>;

Rows fills(const std::vector<quanta::auction::Fill>& items) {
  Rows out;
  for (const auto& f : items) out.push_back({f.key, f.quantity});
  return out;
}

Rows prints(const std::vector<quanta::auction::Pair>& items) {
  Rows out;
  for (const auto& p : items) out.push_back({p.buy, p.sell, p.quantity});
  return out;
}

bool refused(const std::function<void()>& body) {
  try {
    body();
  } catch (const quanta::Error&) {
    return true;
  }
  return false;
}

void volume_rule() {
  // p 99..102: V = 150, 250, 300, 100; V is largest at 101 alone.
  const auto r = uncross({order(1, BUY, 100, 102), order(2, BUY, 200, 101), order(3, BUY, 100, 100),
                          order(4, SELL, 150, 99), order(5, SELL, 100, 100), order(6, SELL, 200, 101)},
                         1, 100);
  CHECK(r.crossed && r.price == 101 && r.volume == 300 && r.imbalance == -150);
  CHECK(r.rule == quanta::auction::VOLUME);
  CHECK(fills(r.allocations) == (Rows{{1, 100}, {2, 200}, {4, 150}, {5, 100}, {6, 50}}));
  CHECK(prints(r.pairs) == (Rows{{1, 4, 100}, {2, 4, 50}, {2, 5, 100}, {2, 6, 50}}));
  CHECK(fills(r.residual) == (Rows{{3, 100}, {6, 150}}));
}

void imbalance_rule() {
  const auto r = uncross({order(1, BUY, 300, 101), order(2, BUY, 50, 100), order(3, SELL, 200, 99),
                          order(4, SELL, 100, 100), order(5, SELL, 100, 101)},
                         1, 101);
  CHECK(r.price == 100 && r.volume == 300 && r.imbalance == 50);
  CHECK(r.rule == quanta::auction::IMBALANCE);
  CHECK(fills(r.allocations) == (Rows{{1, 300}, {3, 200}, {4, 100}}));
  CHECK(fills(r.residual) == (Rows{{2, 50}, {5, 100}}));
}

void pressure_rule() {
  // Every tick from 100 to 103 counts, including 101 and 102, which no order names.
  auto r = uncross({order(1, BUY, 200, 103), order(2, SELL, 100, 100)}, 1, 100);
  CHECK(r.price == 103 && r.volume == 100 && r.rule == quanta::auction::PRESSURE);
  r = uncross({order(1, BUY, 100, 103), order(2, SELL, 200, 100)}, 1, 103);
  CHECK(r.price == 100 && r.volume == 100 && r.rule == quanta::auction::PRESSURE);
}

void reference_rule() {
  const std::vector<CallOrder> book = {order(1, BUY, 300, 101), order(2, BUY, 100, 100),
                                       order(3, SELL, 200, 99), order(4, SELL, 100, 100),
                                       order(5, SELL, 100, 101)};
  CHECK(uncross(book, 1, 105).price == 101);
  CHECK(uncross(book, 1, 95).price == 100);
  const auto r = uncross(book, 1, 100);
  CHECK(r.price == 100 && r.volume == 300 && r.rule == quanta::auction::REFERENCE);
  // A zero-imbalance range takes the reference inside it, or its nearest end.
  const std::vector<CallOrder> range = {order(1, BUY, 100, 105), order(2, SELL, 100, 101)};
  CHECK(uncross(range, 1, 103).price == 103);
  CHECK(uncross(range, 1, 110).price == 105);
  CHECK(uncross(range, 1, 90).price == 101);
  CHECK(uncross({order(1, BUY, 10, 120), order(2, SELL, 10, 100)}, 5, 110).price == 110);
  CHECK(uncross({order(1, BUY, 10, 104), order(2, BUY, 10, 100), order(3, SELL, 10, 100),
                 order(4, SELL, 10, 104)},
                1, 102)
            .price == 102);
}

void market_orders_and_empty_books() {
  auto r = uncross({order(1, BUY, 50), order(2, SELL, 30, 100), order(3, SELL, 40, 101)}, 1, 99);
  CHECK(r.price == 101 && r.volume == 50);
  CHECK(fills(r.allocations) == (Rows{{1, 50}, {2, 30}, {3, 20}}));
  // Market orders only: they cross at the reference price.
  r = uncross({order(1, BUY, 40), order(2, SELL, 25)}, 1, 100);
  CHECK(r.price == 100 && r.volume == 25 && r.rule == quanta::auction::REFERENCE);
  CHECK(fills(r.residual) == (Rows{{1, 15}}));
  // One-sided market orders do not cross.
  r = uncross({order(1, BUY, 40), order(2, BUY, 25)}, 1, 100);
  CHECK(!r.crossed && r.volume == 0 && r.rule == quanta::auction::NONE);
  CHECK(fills(r.residual) == (Rows{{1, 40}, {2, 25}}));
  // Nothing crosses: no price, no prints, everything carries over.
  r = uncross({order(1, BUY, 10, 99), order(2, SELL, 10, 100)}, 1, 100);
  CHECK(!r.crossed && r.volume == 0 && r.imbalance == 0 && r.pairs.empty());
  CHECK(fills(r.residual) == (Rows{{1, 10}, {2, 10}}));
  CHECK(!uncross({}, 1, 100).crossed);
  // Market buys first, then limit buys by price, then time.
  r = uncross({order(1, BUY, 10, 105), order(2, BUY, 10), order(3, BUY, 10, 105),
               order(4, SELL, 25, 100)},
              1, 100);
  CHECK(fills(r.allocations) == (Rows{{2, 10}, {1, 10}, {3, 5}, {4, 25}}));
  // Keys need not arrive in time order: a lower key is earlier whatever its position.
  r = uncross({order(9, BUY, 10, 105), order(3, BUY, 10, 105), order(1, SELL, 15, 100)}, 1, 100);
  CHECK(fills(r.allocations) == (Rows{{3, 10}, {9, 5}, {1, 15}}));
}

void the_largest_inputs_do_not_overflow() {
  const std::int64_t q = std::int64_t{1} << 40;
  const std::int64_t p = std::int64_t{1} << 53;
  const auto r = uncross({order(1, BUY, q, p), order(2, SELL, q, 1)}, 1, p);
  CHECK(r.crossed && r.volume == q && r.price == p);
}

void refusals() {
  CHECK(refused([] { uncross({order(1, BUY, 10, 100), order(1, SELL, 10, 100)}, 1, 100); }));
  CHECK(refused([] { uncross({order(1, 3, 10, 100)}, 1, 100); }));
  CHECK(refused([] { uncross({order(1, BUY, 0, 100)}, 1, 100); }));
  CHECK(refused([] { uncross({order(1, BUY, (std::int64_t{1} << 40) + 1, 100)}, 1, 100); }));
  CHECK(refused([] { uncross({order(1, BUY, 10, -5)}, 1, 100); }));
  CHECK(refused([] { uncross({order(1, BUY, 10, 100)}, 0, 100); }));
  CHECK(refused([] { uncross({order(1, BUY, 10, 100)}, 1, (std::int64_t{1} << 53) + 1); }));
}

void c_interface() {
  const std::int64_t book[] = {1, 1, 100, 102, 7, 2, 1, 200, 101, 7, 3, 1, 100, 100, 7,
                               4, 2, 150, 99, 8,  5, 2, 100, 100, 8, 6, 2, 200, 101, 8};
  std::int64_t summary[5] = {};
  std::int64_t allocations[12] = {};
  std::int64_t pairs[18] = {};
  std::int64_t residual[12] = {};
  std::int64_t counts[3] = {};
  CHECK(qs_auction_uncross(book, 6, 1, 100, summary, allocations, pairs, residual, counts) == 0);
  CHECK(summary[0] == 1 && summary[1] == 101 && summary[2] == 300 && summary[3] == -150 &&
        summary[4] == 1);
  CHECK(counts[0] == 5 && counts[1] == 4 && counts[2] == 2);
  CHECK(pairs[0] == 1 && pairs[1] == 4 && pairs[2] == 100);
  CHECK(residual[0] == 3 && residual[1] == 100 && residual[2] == 6 && residual[3] == 150);
  // An empty book needs no buffers but the summary and the counts.
  CHECK(qs_auction_uncross(nullptr, 0, 1, 100, summary, nullptr, nullptr, nullptr, counts) == 0);
  CHECK(summary[0] == 0 && counts[0] == 0 && counts[1] == 0 && counts[2] == 0);
  // A refusal reports an error and writes nothing.
  const std::int64_t duplicate[] = {1, 1, 10, 100, 0, 1, 2, 10, 100, 0};
  std::int64_t untouched[5] = {-1, -1, -1, -1, -1};
  CHECK(qs_auction_uncross(duplicate, 2, 1, 100, untouched, allocations, pairs, residual, counts) ==
        1);
  CHECK(untouched[0] == -1 && untouched[4] == -1);
  CHECK(qs_auction_uncross(book, 6, 1, 100, nullptr, allocations, pairs, residual, counts) == 1);
  CHECK(qs_auction_uncross(book, 6, 1, 100, summary, nullptr, pairs, residual, counts) == 1);
  CHECK(qs_auction_uncross(book, -1, 1, 100, summary, allocations, pairs, residual, counts) == 1);
}

}  // namespace

int main() {
  const std::pair<const char*, std::function<void()>> suites[] = {
      {"volume rule", volume_rule},
      {"imbalance rule", imbalance_rule},
      {"pressure rule", pressure_rule},
      {"reference rule", reference_rule},
      {"market orders and empty books", market_orders_and_empty_books},
      {"largest inputs", the_largest_inputs_do_not_overflow},
      {"refusals", refusals},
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
