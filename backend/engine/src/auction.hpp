// Call-auction uncrossing (docs/MARKET_SIMULATOR.md, "Call auctions").
//
// A port of backend/quanta/domain/marketsim/auction.py, which stays as the
// reference the differential tests compare against: same clearing price, rule,
// allocations, prints and residual for every call book.
#pragma once

#include <cstdint>
#include <vector>

namespace quanta::auction {

enum Side : std::int64_t { BUY = 1, SELL = 2 };

// The rule that decided the clearing price; NONE when the book does not cross.
enum Rule : std::int64_t { NONE = 0, VOLUME = 1, IMBALANCE = 2, PRESSURE = 3, REFERENCE = 4 };

struct CallOrder {
  std::int64_t key;       // unique; also time priority: lower is earlier
  std::int64_t side;      // BUY or SELL
  std::int64_t quantity;  // at least 1
  std::int64_t price;     // 0 for a market order
  std::int64_t owner;
};

struct Fill {
  std::int64_t key;
  std::int64_t quantity;
};

struct Pair {
  std::int64_t buy;
  std::int64_t sell;
  std::int64_t quantity;
};

struct Uncross {
  bool crossed = false;
  std::int64_t price = 0;
  std::int64_t volume = 0;
  std::int64_t imbalance = 0;  // D(p) - S(p) at the clearing price
  Rule rule = NONE;
  std::vector<Fill> allocations;  // buys in priority order, then sells
  std::vector<Pair> pairs;
  std::vector<Fill> residual;  // open remainders: buys, then sells, in priority order
};

// Inputs are checked: keys unique, sides BUY or SELL, quantities in [1, 2^40],
// prices in [0, 2^53] (0 marks a market order), tick in [1, 2^40], |reference|
// at most 2^53 and at most 2^20 orders, so no sum or step can leave int64.
Uncross uncross(const std::vector<CallOrder>& orders, std::int64_t tick, std::int64_t reference);

}  // namespace quanta::auction
