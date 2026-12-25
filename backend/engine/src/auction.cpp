// Call-auction uncrossing; see auction.hpp and the Python reference
// backend/quanta/domain/marketsim/auction.py, whose rules it follows line for
// line:
//
// 1. volume: maximise V(p) = min(D(p), S(p));
// 2. imbalance: minimise |D(p) - S(p)|;
// 3. pressure: if every remaining price has D > S, the highest; if every one
//    has D < S, the lowest;
// 4. reference: otherwise the remaining price nearest the reference price, and
//    the lower of two equally near.
//
// D and S change only at limit prices, so the ticks between two consecutive
// limits share one (V, D - S): the search visits each limit and each gap once.
#include "auction.hpp"

#include <algorithm>
#include <cstdlib>
#include <map>
#include <unordered_set>

#include "common.hpp"

namespace quanta::auction {
namespace {

constexpr std::int64_t MAX_QUANTITY = std::int64_t{1} << 40;
constexpr std::int64_t MAX_PRICE = std::int64_t{1} << 53;
constexpr std::int64_t MAX_TICK = std::int64_t{1} << 40;
constexpr std::size_t MAX_ORDERS = std::size_t{1} << 20;

bool is_market(const CallOrder& order) { return order.price == 0; }

// Market orders first, then the better limit, then the earlier order: Python's
// (price is not None, -price or price, key) tuple.
bool before(const CallOrder& a, const CallOrder& b) {
  const bool a_limit = !is_market(a);
  const bool b_limit = !is_market(b);
  if (a_limit != b_limit) return !a_limit;
  if (a_limit && a.price != b.price) {
    return a.side == BUY ? a.price > b.price : a.price < b.price;
  }
  return a.key < b.key;
}

std::int64_t demand(const std::vector<CallOrder>& orders, std::int64_t price) {
  std::int64_t total = 0;
  for (const auto& o : orders) {
    if (o.side == BUY && (is_market(o) || o.price >= price)) total += o.quantity;
  }
  return total;
}

std::int64_t supply(const std::vector<CallOrder>& orders, std::int64_t price) {
  std::int64_t total = 0;
  for (const auto& o : orders) {
    if (o.side == SELL && (is_market(o) || o.price <= price)) total += o.quantity;
  }
  return total;
}

struct Row {
  std::int64_t low;
  std::int64_t high;
  std::int64_t volume;
  std::int64_t imbalance;
};

std::vector<Row> candidates(const std::vector<CallOrder>& orders, std::int64_t tick) {
  std::map<std::int64_t, std::int64_t> buys;
  std::map<std::int64_t, std::int64_t> sells;
  std::int64_t market_buys = 0;
  std::int64_t market_sells = 0;
  for (const auto& o : orders) {
    if (is_market(o)) {
      (o.side == BUY ? market_buys : market_sells) += o.quantity;
    } else {
      (o.side == BUY ? buys : sells)[o.price] += o.quantity;
    }
  }
  std::vector<std::int64_t> limits;
  for (const auto& entry : buys) limits.push_back(entry.first);
  for (const auto& entry : sells) limits.push_back(entry.first);
  std::sort(limits.begin(), limits.end());
  limits.erase(std::unique(limits.begin(), limits.end()), limits.end());

  const auto at = [](const std::map<std::int64_t, std::int64_t>& side, std::int64_t price) {
    const auto found = side.find(price);
    return found == side.end() ? std::int64_t{0} : found->second;
  };
  std::vector<std::int64_t> demand_at(limits.size());
  std::int64_t running = market_buys;
  for (std::size_t i = limits.size(); i-- > 0;) {
    running += at(buys, limits[i]);
    demand_at[i] = running;
  }
  std::vector<Row> out;
  std::int64_t supplied = market_sells;
  for (std::size_t i = 0; i < limits.size(); ++i) {
    const std::int64_t price = limits[i];
    supplied += at(sells, price);
    out.push_back({price, price, std::min(demand_at[i], supplied), demand_at[i] - supplied});
    if (i + 1 < limits.size() && limits[i + 1] - price > tick) {
      const std::int64_t d = demand_at[i + 1];
      out.push_back({price + tick, limits[i + 1] - tick, std::min(d, supplied), d - supplied});
    }
  }
  return out;
}

std::int64_t nearest(const std::vector<Row>& rows, std::int64_t reference) {
  bool found = false;
  std::int64_t best_distance = 0;
  std::int64_t best_price = 0;
  for (const auto& row : rows) {
    const std::int64_t candidate = std::min(std::max(reference, row.low), row.high);
    const std::int64_t distance = std::llabs(candidate - reference);
    if (!found || distance < best_distance ||
        (distance == best_distance && candidate < best_price)) {
      found = true;
      best_distance = distance;
      best_price = candidate;
    }
  }
  return best_price;
}

std::vector<CallOrder> by_priority(const std::vector<CallOrder>& orders, std::int64_t side) {
  std::vector<CallOrder> out;
  for (const auto& o : orders) {
    if (o.side == side) out.push_back(o);
  }
  std::sort(out.begin(), out.end(), before);
  return out;
}

void allocate(const std::vector<CallOrder>& orders, std::int64_t price, std::int64_t volume,
              Uncross& result) {
  std::vector<Fill> queues[2];
  for (const std::int64_t side : {std::int64_t{BUY}, std::int64_t{SELL}}) {
    std::int64_t left = volume;
    for (const auto& o : by_priority(orders, side)) {
      const bool eligible =
          is_market(o) || (side == BUY ? o.price >= price : o.price <= price);
      if (!eligible) continue;
      const std::int64_t take = std::min(left, o.quantity);
      if (take == 0) break;
      result.allocations.push_back({o.key, take});
      queues[side == BUY ? 0 : 1].push_back({o.key, take});
      left -= take;
    }
  }
  auto& buys = queues[0];
  auto& sells = queues[1];
  std::size_t b = 0;
  std::size_t s = 0;
  while (b < buys.size() && s < sells.size()) {
    const std::int64_t quantity = std::min(buys[b].quantity, sells[s].quantity);
    result.pairs.push_back({buys[b].key, sells[s].key, quantity});
    buys[b].quantity -= quantity;
    sells[s].quantity -= quantity;
    if (buys[b].quantity == 0) ++b;
    if (sells[s].quantity == 0) ++s;
  }
  result.crossed = true;
  result.price = price;
  result.volume = volume;
  result.imbalance = demand(orders, price) - supply(orders, price);
}

void residual(const std::vector<CallOrder>& orders, Uncross& result) {
  std::map<std::int64_t, std::int64_t> executed;
  for (const auto& fill : result.allocations) executed[fill.key] = fill.quantity;
  for (const std::int64_t side : {std::int64_t{BUY}, std::int64_t{SELL}}) {
    for (const auto& o : by_priority(orders, side)) {
      const auto found = executed.find(o.key);
      const std::int64_t left = o.quantity - (found == executed.end() ? 0 : found->second);
      if (left > 0) result.residual.push_back({o.key, left});
    }
  }
}

void validate(const std::vector<CallOrder>& orders, std::int64_t tick, std::int64_t reference) {
  require(orders.size() <= MAX_ORDERS, "a call book holds at most 1048576 orders");
  require(tick >= 1 && tick <= MAX_TICK, "the tick must be between 1 and 2^40");
  require(reference >= -MAX_PRICE && reference <= MAX_PRICE,
          "the reference price must be within 2^53");
  std::unordered_set<std::int64_t> keys;
  for (const auto& o : orders) {
    require(o.side == BUY || o.side == SELL, "an order's side must be 1 (buy) or 2 (sell)");
    require(o.quantity >= 1 && o.quantity <= MAX_QUANTITY,
            "an order's quantity must be between 1 and 2^40");
    require(o.price >= 0 && o.price <= MAX_PRICE,
            "an order's price must be between 0 (market) and 2^53");
    require(keys.insert(o.key).second, "order keys must be unique");
  }
}

}  // namespace

Uncross uncross(const std::vector<CallOrder>& orders, std::int64_t tick, std::int64_t reference) {
  validate(orders, tick, reference);
  Uncross result;
  const bool has_limit =
      std::any_of(orders.begin(), orders.end(), [](const CallOrder& o) { return !is_market(o); });
  if (!has_limit) {
    const std::int64_t volume = std::min(demand(orders, reference), supply(orders, reference));
    if (volume > 0) {
      allocate(orders, reference, volume, result);
      result.rule = REFERENCE;
    }
    residual(orders, result);
    return result;
  }

  std::vector<Row> rows = candidates(orders, tick);
  std::int64_t best = 0;
  for (const auto& row : rows) best = std::max(best, row.volume);
  if (best == 0) {
    residual(orders, result);
    return result;
  }
  rows.erase(std::remove_if(rows.begin(), rows.end(),
                            [best](const Row& row) { return row.volume != best; }),
             rows.end());
  const auto single = [](const std::vector<Row>& r) {
    return r.size() == 1 && r[0].low == r[0].high;
  };
  Rule rule = NONE;
  std::int64_t price = 0;
  if (single(rows)) {
    rule = VOLUME;
    price = rows[0].low;
  } else {
    std::int64_t least = std::llabs(rows[0].imbalance);
    for (const auto& row : rows) least = std::min<std::int64_t>(least, std::llabs(row.imbalance));
    rows.erase(std::remove_if(rows.begin(), rows.end(),
                              [least](const Row& row) { return std::llabs(row.imbalance) != least; }),
               rows.end());
    const bool all_buy_pressure = std::all_of(
        rows.begin(), rows.end(), [](const Row& row) { return row.imbalance > 0; });
    const bool all_sell_pressure = std::all_of(
        rows.begin(), rows.end(), [](const Row& row) { return row.imbalance < 0; });
    if (single(rows)) {
      rule = IMBALANCE;
      price = rows[0].low;
    } else if (all_buy_pressure) {
      rule = PRESSURE;
      price = rows[0].high;
      for (const auto& row : rows) price = std::max(price, row.high);
    } else if (all_sell_pressure) {
      rule = PRESSURE;
      price = rows[0].low;
      for (const auto& row : rows) price = std::min(price, row.low);
    } else {
      rule = REFERENCE;
      price = nearest(rows, reference);
    }
  }
  allocate(orders, price, best, result);
  result.rule = rule;
  residual(orders, result);
  return result;
}

}  // namespace quanta::auction
