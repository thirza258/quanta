// Limit order book and matching engine. The rules are in docs/ORDER_BOOK.md;
// comments here only say how the code follows them.
#include "orderbook.hpp"

#include <algorithm>
#include <cstring>

#include "common.hpp"

namespace quanta::orderbook {

namespace {

constexpr char kMagic[8] = {'Q', 'S', 'B', 'O', 'O', 'K', 'L', 'G'};
constexpr std::size_t kHeader = 48;     // log format 2
constexpr std::size_t kHeaderStp = 56;  // log format 3: the self-trade mode follows matching
constexpr std::size_t kEventBytes = 80;

bool in_range(std::int64_t value, std::int64_t high) { return value >= 1 && value <= high; }

bool is_stop(std::int64_t type) { return type == QS_ORDER_STOP || type == QS_ORDER_STOP_LIMIT; }

bool is_peg(std::int64_t type) {
  return type == QS_ORDER_PEG_PRIMARY || type == QS_ORDER_PEG_MIDPOINT;
}

// Hidden orders and midpoint pegs rest in the hidden tier.
bool rests_hidden(std::int64_t type) {
  return type == QS_ORDER_HIDDEN || type == QS_ORDER_PEG_MIDPOINT;
}

// Market orders and triggered stop orders take any price.
bool takes_any_price(std::int64_t type) { return type == QS_ORDER_MARKET || type == QS_ORDER_STOP; }

// Whether an aggressor at `limit` on `side` trades with a resting price.
bool marketable(std::int64_t side, std::int64_t type, std::int64_t limit, std::int64_t resting) {
  if (takes_any_price(type)) return true;
  return side == QS_SIDE_BUY ? resting <= limit : resting >= limit;
}

std::int64_t key_of(std::int64_t side, std::int64_t price) {
  return side == QS_SIDE_BUY ? -price : price;
}

std::int64_t opposite(std::int64_t side) { return side == QS_SIDE_BUY ? QS_SIDE_SELL : QS_SIDE_BUY; }

void put_u32(std::string& out, std::uint32_t value) {
  for (int i = 0; i < 4; ++i) out.push_back(static_cast<char>((value >> (8 * i)) & 0xFF));
}

void put_u64(std::string& out, std::uint64_t value) {
  for (int i = 0; i < 8; ++i) out.push_back(static_cast<char>((value >> (8 * i)) & 0xFF));
}

std::uint64_t get_u64(std::string_view in, std::size_t at, int bytes) {
  std::uint64_t value = 0;
  for (int i = 0; i < bytes; ++i)
    value |= static_cast<std::uint64_t>(static_cast<unsigned char>(in[at + i])) << (8 * i);
  return value;
}

std::int64_t get_i64(std::string_view in, std::size_t at) {
  return static_cast<std::int64_t>(get_u64(in, at, 8));
}

void check_config(const Config& config) {
  require(in_range(config.tick_size, QS_BOOK_MAX_PRICE), "tick_size must be from 1 to 10^9");
  require(in_range(config.lot_size, QS_BOOK_MAX_QUANTITY), "lot_size must be from 1 to 10^9");
  require(config.matching == QS_MATCH_PRICE_TIME || config.matching == QS_MATCH_PRO_RATA,
          "matching must be 0 (price-time) or 1 (pro-rata)");
  require(config.self_trade >= QS_STP_NONE && config.self_trade <= QS_STP_CANCEL_BOTH,
          "self_trade must be from 0 (none) to 3 (cancel both)");
}

}  // namespace

Book::Book(const Config& config) : config_(config) { check_config(config); }

// ---------------------------------------------------------------------------
// Events

const std::vector<Report>& Book::apply(const Event& input) {
  require(!failed_, "the order book failed on an earlier event; rebuild it from its log");
  reports_.clear();
  event_fills_ = 0;
  Event event = input;
  const std::int64_t sequence = events() + 1;
  if (event.kind == QS_EVENT_SUBMIT) event.order_id = sequence;
  log_.push_back(event);
  try {
    switch (event.kind) {
      case QS_EVENT_SUBMIT:
        submit(event, sequence);
        break;
      case QS_EVENT_AMEND:
        amend(event);
        break;
      case QS_EVENT_CANCEL:
        cancel(event);
        break;
      default:
        emit(QS_REPORT_REJECTED, QS_REASON_INVALID_EVENT, 0, 0, 0, 0, 0, 0, 0);
    }
    reprice();
  } catch (...) {
    failed_ = true;
    throw;
  }
  return reports_;
}

std::int64_t Book::validate_submit(const Event& e) const {
  if (e.side != QS_SIDE_BUY && e.side != QS_SIDE_SELL) return QS_REASON_INVALID_SIDE;
  if (e.type < QS_ORDER_MARKET || e.type > QS_ORDER_PEG_MIDPOINT) return QS_REASON_INVALID_TYPE;
  if (e.participant < 0) return QS_REASON_INVALID_PARTICIPANT;
  if (!in_range(e.quantity, QS_BOOK_MAX_QUANTITY)) return QS_REASON_INVALID_QUANTITY;
  if (e.quantity % config_.lot_size != 0) return QS_REASON_LOT_SIZE;
  if (takes_any_price(e.type)) {
    if (e.price != 0) return QS_REASON_INVALID_PRICE;
  } else if (is_peg(e.type) && e.price == 0) {
    // A pegged order without a cap.
  } else {
    if (!in_range(e.price, QS_BOOK_MAX_PRICE)) return QS_REASON_INVALID_PRICE;
    if (e.price % config_.tick_size != 0) return QS_REASON_TICK_SIZE;
  }
  if (is_stop(e.type)) {
    if (!in_range(e.stop_price, QS_BOOK_MAX_PRICE)) return QS_REASON_INVALID_STOP_PRICE;
    if (e.stop_price % config_.tick_size != 0) return QS_REASON_STOP_TICK_SIZE;
  } else if (e.stop_price != 0) {
    return QS_REASON_INVALID_STOP_PRICE;
  }
  if (e.type == QS_ORDER_ICEBERG) {
    if (!in_range(e.display, e.quantity) || e.display % config_.lot_size != 0)
      return QS_REASON_INVALID_DISPLAY;
  } else if (e.display != 0) {
    return QS_REASON_INVALID_DISPLAY;
  }
  if (e.type == QS_ORDER_PEG_PRIMARY) {
    if (e.peg_offset < -QS_BOOK_MAX_PEG_OFFSET || e.peg_offset > QS_BOOK_MAX_PEG_OFFSET)
      return QS_REASON_INVALID_PEG_OFFSET;
  } else if (e.peg_offset != 0) {
    return QS_REASON_INVALID_PEG_OFFSET;
  }
  if (e.type == QS_ORDER_POST_ONLY && would_cross(e.side, e.price))
    return QS_REASON_POST_ONLY_WOULD_CROSS;
  return QS_REASON_NONE;
}

void Book::submit(const Event& e, std::int64_t id) {
  const std::int64_t reason = validate_submit(e);
  if (reason != QS_REASON_NONE) {
    emit(QS_REPORT_REJECTED, reason, 0, id, e.participant, e.side, e.price, e.quantity, 0);
    return;
  }
  Live& order = live_[id];
  order.id = id;
  order.participant = e.participant;
  order.side = e.side;
  order.type = e.type;
  order.price = is_peg(e.type) ? 0 : e.price;
  order.stop_price = e.stop_price;
  order.display = e.display;
  order.open = e.quantity;
  order.cap = is_peg(e.type) ? e.price : 0;
  order.offset = e.peg_offset;
  emit(QS_REPORT_ACCEPTED, 0, 0, id, e.participant, e.side, e.price, e.quantity, e.quantity);

  if (is_stop(order.type)) {
    order.waiting = true;
    const bool through = last_price_ > 0 && (order.side == QS_SIDE_BUY
                                                  ? last_price_ >= order.stop_price
                                                  : last_price_ <= order.stop_price);
    (through ? triggered_ : waiting_).insert(id);
  } else if (order.type == QS_ORDER_FOK && config_.self_trade != QS_STP_NONE &&
             meets_self(order)) {
    // All or nothing: a fill-or-kill is never part-matched up to its own order.
    emit(QS_REPORT_CANCELLED, QS_REASON_SELF_TRADE, 0, id, order.participant, order.side,
         order.price, order.open, 0);
    close(order);
  } else if (order.type == QS_ORDER_FOK && fillable(order) < order.open) {
    emit(QS_REPORT_CANCELLED, QS_REASON_FOK_UNFILLABLE, 0, id, order.participant, order.side,
         order.price, order.open, 0);
    close(order);
  } else if (order.type == QS_ORDER_FOK &&
             fill_bound(order) > QS_BOOK_MAX_FILLS - event_fills_) {
    emit(QS_REPORT_CANCELLED, QS_REASON_FILL_LIMIT, 0, id, order.participant, order.side,
         order.price, order.open, 0);
    close(order);
  } else if (is_peg(order.type)) {
    // Priced against the reference as it stands; without one it waits off the book.
    pegs_.insert(id);
    const auto [bid, ask] = reference();
    order.price = peg_price(order, bid, ask);
    emit(QS_REPORT_REPRICED, 0, 0, id, order.participant, order.side, order.price, order.open,
         order.open);
    if (order.price == 0) {
      parked_.insert(id);
    } else {
      const bool done = run(order);
      finish(order, !done);
    }
  } else {
    const bool done = run(order);
    finish(order, !done);
  }
  release_stops();
}

bool Book::is_order_id(std::int64_t id) const {
  return id >= 1 && id <= events() && log_[static_cast<std::size_t>(id - 1)].kind == QS_EVENT_SUBMIT;
}

std::int64_t Book::validate_amend(const Event& e) const {
  if (!is_order_id(e.order_id)) return QS_REASON_UNKNOWN_ORDER;
  const auto found = live_.find(e.order_id);
  if (found == live_.end()) return QS_REASON_ORDER_CLOSED;
  const Live& order = found->second;
  if (order.waiting || is_peg(order.type)) return QS_REASON_NOT_AMENDABLE;
  if (!in_range(e.quantity, QS_BOOK_MAX_QUANTITY)) return QS_REASON_INVALID_QUANTITY;
  if (e.quantity % config_.lot_size != 0) return QS_REASON_LOT_SIZE;
  if (!in_range(e.price, QS_BOOK_MAX_PRICE)) return QS_REASON_INVALID_PRICE;
  if (e.price % config_.tick_size != 0) return QS_REASON_TICK_SIZE;
  if (order.type == QS_ORDER_POST_ONLY && would_cross(order.side, e.price))
    return QS_REASON_POST_ONLY_WOULD_CROSS;
  return QS_REASON_NONE;
}

void Book::amend(const Event& e) {
  const std::int64_t reason = validate_amend(e);
  if (reason != QS_REASON_NONE) {
    const auto found = live_.find(e.order_id);
    const Live* order = found == live_.end() ? nullptr : &found->second;
    emit(QS_REPORT_REJECTED, reason, 0, e.order_id, order ? order->participant : 0,
         order ? order->side : 0, e.price, e.quantity, order ? order->open : 0);
    return;
  }
  Live& order = live_.at(e.order_id);
  const std::int64_t before = order.open;
  if (e.price == order.price && e.quantity <= order.open) {
    order.open = e.quantity;
    order.visible = std::min(order.visible, order.open);
    emit(QS_REPORT_AMENDED, 0, 0, order.id, order.participant, order.side, order.price, before,
         order.open);
    return;
  }
  unlink(order);
  order.price = e.price;
  order.open = e.quantity;
  order.visible = 0;
  emit(QS_REPORT_AMENDED, 0, QS_FLAG_PRIORITY_LOST, order.id, order.participant, order.side,
       order.price, before, order.open);
  const bool done = run(order);
  finish(order, !done);
  release_stops();
}

void Book::cancel(const Event& e) {
  std::int64_t reason = QS_REASON_NONE;
  if (!is_order_id(e.order_id)) reason = QS_REASON_UNKNOWN_ORDER;
  else if (live_.find(e.order_id) == live_.end()) reason = QS_REASON_ORDER_CLOSED;
  if (reason != QS_REASON_NONE) {
    emit(QS_REPORT_REJECTED, reason, 0, e.order_id, 0, 0, 0, 0, 0);
    return;
  }
  Live& order = live_.at(e.order_id);
  if (order.waiting) waiting_.erase(order.id);
  else if (parked_.count(order.id) == 0) unlink(order);
  emit(QS_REPORT_CANCELLED, QS_REASON_CANCEL_REQUESTED, 0, order.id, order.participant, order.side,
       order.price, order.open, 0);
  close(order);
}

// ---------------------------------------------------------------------------
// Matching

bool Book::would_cross(std::int64_t side, std::int64_t price) const {
  const Side& other = side_of(opposite(side));
  return !other.empty() && marketable(side, QS_ORDER_LIMIT, price, other.begin()->second.price);
}

std::int64_t Book::fillable(const Live& order) const {
  std::int64_t total = 0;
  for (const auto& [key, level] : side_of(opposite(order.side))) {
    if (!marketable(order.side, order.type, order.price, level.price)) break;
    for (const auto* queue : {&level.shown, &level.hidden})
      for (const std::int64_t id : *queue) total = checked_add(total, live_.at(id).open);
  }
  return total;
}

// Whether an order's marketable range holds a resting order of its participant.
bool Book::meets_self(const Live& order) const {
  for (const auto& [key, level] : side_of(opposite(order.side))) {
    if (!marketable(order.side, order.type, order.price, level.price)) break;
    for (const auto* queue : {&level.shown, &level.hidden})
      for (const std::int64_t id : *queue)
        if (live_.at(id).participant == order.participant) return true;
  }
  return false;
}

// Cancels a resting order the aggressor met under self-trade prevention. The
// caller has taken it out of its queue.
void Book::cancel_self(Live& maker) {
  emit(QS_REPORT_CANCELLED, QS_REASON_SELF_TRADE, 0, maker.id, maker.participant, maker.side,
       maker.price, maker.open, 0);
  close(maker);
}

// A bound on the fills a FOK could make, for the fill cap: walking the opposite
// side from the best price over whole levels until their open quantity covers
// the order, one fill per order and one per iceberg slice; and never more than
// the order's lots, since every fill is at least one lot.
std::int64_t Book::fill_bound(const Live& order) const {
  std::int64_t total = 0;
  std::int64_t slices = 0;
  for (const auto& [key, level] : side_of(opposite(order.side))) {
    if (!marketable(order.side, order.type, order.price, level.price)) break;
    for (const auto* queue : {&level.shown, &level.hidden}) {
      for (const std::int64_t id : *queue) {
        const Live& resting = live_.at(id);
        total = checked_add(total, resting.open);
        const std::int64_t reserve = resting.open - resting.visible;
        slices += resting.type == QS_ORDER_ICEBERG && reserve > 0
                      ? 1 + (reserve + resting.display - 1) / resting.display
                      : 1;
      }
    }
    if (total >= order.open) break;
  }
  return std::min(slices, order.open / config_.lot_size);
}

bool Book::run(Live& taker) {
  Run run;
  bool done = true;
  self_stopped_ = false;
  Side& other = side_of(opposite(taker.side));
  while (taker.open > 0 && !self_stopped_ && !other.empty()) {
    const auto best = other.begin();
    Level& level = best->second;
    if (!marketable(taker.side, taker.type, taker.price, level.price)) break;
    done = trade_tier(taker, level, true, run);
    if (done && taker.open > 0 && !self_stopped_) done = trade_tier(taker, level, false, run);
    if (level.shown.empty() && level.hidden.empty()) other.erase(best);
    if (!done) break;
  }
  mark_stops(run);
  return done;
}

bool Book::trade_tier(Live& taker, Level& level, bool shown, Run& run) {
  std::list<std::int64_t>& queue = shown ? level.shown : level.hidden;
  auto offer = [shown](const Live& order) { return shown ? order.visible : order.open; };
  const std::int64_t stp = config_.self_trade;

  if (config_.matching == QS_MATCH_PRICE_TIME) {
    while (taker.open > 0 && !queue.empty()) {
      if (event_fills_ >= QS_BOOK_MAX_FILLS) return false;
      Live& maker = live_.at(queue.front());
      if (stp && maker.participant == taker.participant) {
        if (stp != QS_STP_CANCEL_NEWEST) {
          queue.pop_front();
          cancel_self(maker);
        }
        if (stp != QS_STP_CANCEL_OLDEST) {
          self_stopped_ = true;
          return true;
        }
        continue;
      }
      fill(taker, maker, std::min(taker.open, offer(maker)), level.price, shown, run);
      if (maker.open == 0) {
        queue.pop_front();
        close(maker);
      } else if (shown && maker.visible == 0) {
        queue.pop_front();
        replenish(maker, queue);
      }
    }
    return true;
  }

  // Pro-rata: one round shares the aggressor's quantity across the tier as it
  // stands, in lots, leftovers by time; replenished icebergs join the next round.
  // Self-trade prevention acts once, on entering the tier, before any round.
  if (stp && taker.open > 0) {
    bool met = false;
    for (auto it = queue.begin(); it != queue.end();) {
      Live& maker = live_.at(*it);
      if (maker.participant != taker.participant) {
        ++it;
        continue;
      }
      met = true;
      if (stp == QS_STP_CANCEL_NEWEST) break;
      it = queue.erase(it);
      cancel_self(maker);
    }
    if (met && stp != QS_STP_CANCEL_OLDEST) {
      self_stopped_ = true;
      return true;
    }
  }
  const std::int64_t lot = config_.lot_size;
  while (taker.open > 0 && !queue.empty()) {
    const std::vector<std::int64_t> ids(queue.begin(), queue.end());
    std::vector<std::int64_t> share(ids.size());
    std::int64_t total = 0;
    for (std::size_t i = 0; i < ids.size(); ++i) {
      share[i] = offer(live_.at(ids[i]));
      total = checked_add(total, share[i]);
    }
    if (taker.open < total) {
      const std::int64_t lots = taker.open / lot;
      const std::int64_t total_lots = total / lot;
      std::int64_t given = 0;
      for (std::size_t i = 0; i < ids.size(); ++i) {
        const i128 product = static_cast<i128>(lots) * (share[i] / lot);
        share[i] = static_cast<std::int64_t>(product / total_lots);
        given += share[i];
      }
      std::int64_t leftover = lots - given;
      for (std::size_t i = 0; i < ids.size() && leftover > 0; ++i, --leftover) share[i] += 1;
      require(leftover == 0, "pro-rata leftover exceeds the queue");
      for (auto& lots_given : share) lots_given *= lot;
    }
    // A round is never split: it starts only if all of its fills fit.
    const auto making = static_cast<std::int64_t>(
        std::count_if(share.begin(), share.end(), [](std::int64_t x) { return x > 0; }));
    if (making > QS_BOOK_MAX_FILLS - event_fills_) return false;
    for (std::size_t i = 0; i < ids.size(); ++i)
      if (share[i] > 0) fill(taker, live_.at(ids[i]), share[i], level.price, shown, run);
    for (std::size_t i = 0; i < ids.size(); ++i) {
      if (share[i] == 0) continue;
      Live& maker = live_.at(ids[i]);
      if (maker.open == 0) {
        queue.erase(maker.slot);
        close(maker);
      } else if (shown && maker.visible == 0) {
        queue.erase(maker.slot);
        replenish(maker, queue);
      }
    }
  }
  return true;
}

void Book::fill(Live& taker, Live& maker, std::int64_t quantity, std::int64_t price, bool shown,
                Run& run) {
  require(quantity > 0 && quantity <= taker.open && quantity <= maker.open,
          "a fill exceeds an order's open quantity");
  ++event_fills_;
  taker.open -= quantity;
  taker.filled += quantity;
  maker.open -= quantity;
  maker.filled += quantity;
  if (shown) maker.visible -= quantity;

  const Live& buyer = taker.side == QS_SIDE_BUY ? taker : maker;
  const Live& seller = taker.side == QS_SIDE_BUY ? maker : taker;
  const std::int64_t value = checked_mul(price, quantity);
  qs_book_account& b = accounts_[buyer.participant];
  b.participant = buyer.participant;
  b.position = checked_add(b.position, quantity);
  b.cash = checked_sub(b.cash, value);
  b.bought = checked_add(b.bought, quantity);
  qs_book_account& s = accounts_[seller.participant];
  s.participant = seller.participant;
  s.position = checked_sub(s.position, quantity);
  s.cash = checked_add(s.cash, value);
  s.sold = checked_add(s.sold, quantity);

  last_price_ = price;
  last_quantity_ = quantity;
  run.high = run.printed ? std::max(run.high, price) : price;
  run.low = run.printed ? std::min(run.low, price) : price;
  run.printed = true;

  emit(QS_REPORT_FILL, 0, 0, taker.id, taker.participant, taker.side, price, quantity, taker.open);
  Report& report = reports_.back();
  report.resting_order = maker.id;
  report.resting_participant = maker.participant;
  report.resting_remaining = maker.open;
}

void Book::replenish(Live& order, std::list<std::int64_t>& queue) {
  order.visible = std::min(order.display, order.open);
  order.priority = ++stamp_;
  order.slot = queue.insert(queue.end(), order.id);
  emit(QS_REPORT_REPLENISHED, 0, QS_FLAG_PRIORITY_LOST, order.id, order.participant, order.side,
       order.price, order.visible, order.open);
}

// The remainder of an order that has finished its matching run, or that the
// fill cap stopped (`capped`).
void Book::finish(Live& order, bool capped) {
  if (order.open == 0) {
    close(order);
    return;
  }
  require(order.type != QS_ORDER_FOK, "a fill-or-kill order was left unfilled");
  if (self_stopped_) {
    emit(QS_REPORT_CANCELLED, QS_REASON_SELF_TRADE, 0, order.id, order.participant, order.side,
         order.price, order.open, 0);
    close(order);
    return;
  }
  std::int64_t reason = QS_REASON_NONE;
  if (capped) reason = QS_REASON_FILL_LIMIT;
  else if (takes_any_price(order.type)) reason = QS_REASON_UNFILLED_MARKET;
  else if (order.type == QS_ORDER_IOC) reason = QS_REASON_UNFILLED_IOC;
  if (reason != QS_REASON_NONE) {
    emit(QS_REPORT_CANCELLED, reason, 0, order.id, order.participant, order.side, order.price,
         order.open, 0);
    close(order);
    return;
  }
  rest(order);
}

// Forgets a closed order. The id is copied first: erasing by a reference into
// the element being erased would read freed memory.
void Book::close(const Live& order) {
  const std::int64_t id = order.id;
  pegs_.erase(id);
  parked_.erase(id);
  live_.erase(id);
}

void Book::rest(Live& order) {
  const bool hidden = rests_hidden(order.type);
  order.visible = hidden                              ? 0
                  : order.type == QS_ORDER_ICEBERG ? std::min(order.display, order.open)
                                                   : order.open;
  order.priority = ++stamp_;
  Level& level = side_of(order.side)[key_of(order.side, order.price)];
  level.price = order.price;
  std::list<std::int64_t>& queue = hidden ? level.hidden : level.shown;
  order.slot = queue.insert(queue.end(), order.id);
}

void Book::unlink(Live& order) {
  Side& side = side_of(order.side);
  const auto found = side.find(key_of(order.side, order.price));
  require(found != side.end(), "a resting order's level is missing");
  Level& level = found->second;
  (rests_hidden(order.type) ? level.hidden : level.shown).erase(order.slot);
  if (level.shown.empty() && level.hidden.empty()) side.erase(found);
}

void Book::mark_stops(const Run& run) {
  if (!run.printed) return;
  for (auto it = waiting_.begin(); it != waiting_.end();) {
    const Live& stop = live_.at(*it);
    const bool through =
        stop.side == QS_SIDE_BUY ? run.high >= stop.stop_price : run.low <= stop.stop_price;
    if (through) {
      triggered_.insert(*it);
      it = waiting_.erase(it);
    } else {
      ++it;
    }
  }
}

void Book::release_stops() {
  while (!triggered_.empty()) {
    const std::int64_t id = *triggered_.begin();
    triggered_.erase(triggered_.begin());
    Live& order = live_.at(id);
    order.waiting = false;
    emit(QS_REPORT_TRIGGERED, 0, 0, id, order.participant, order.side, order.price, order.open,
         order.open);
    const bool done = run(order);
    finish(order, !done);
  }
}

// ---------------------------------------------------------------------------
// Pegged orders

// The best displayed bid and ask of orders that are not pegged; 0 for none. A
// peg never follows itself or another peg.
std::pair<std::int64_t, std::int64_t> Book::reference() const {
  auto best = [this](const Side& side) -> std::int64_t {
    for (const auto& [key, level] : side)
      for (const std::int64_t id : level.shown) {
        const Live& order = live_.at(id);
        if (!is_peg(order.type) && order.visible > 0) return level.price;
      }
    return 0;
  };
  return {best(bids_), best(asks_)};
}

std::int64_t Book::peg_price(const Live& order, std::int64_t bid, std::int64_t ask) const {
  const std::int64_t tick = config_.tick_size;
  const bool buy = order.side == QS_SIDE_BUY;
  std::int64_t price = 0;
  if (order.type == QS_ORDER_PEG_PRIMARY) {
    // Same-side reference plus the offset, never locking the other side.
    if (buy) {
      if (bid == 0) return 0;
      price = bid + order.offset * tick;
      if (ask > 0) price = std::min(price, ask - tick);
    } else {
      if (ask == 0) return 0;
      price = ask - order.offset * tick;
      if (bid > 0) price = std::max(price, bid + tick);
    }
  } else {
    // The midpoint, on the grid: an odd spread rounds away from the other side.
    if (bid == 0 || ask == 0 || bid >= ask) return 0;
    const std::int64_t half = (ask - bid) / tick / 2 * tick;
    price = buy ? bid + half : ask - half;
  }
  if (order.cap > 0) price = buy ? std::min(price, order.cap) : std::max(price, order.cap);
  return in_range(price, QS_BOOK_MAX_PRICE) ? price : 0;
}

// After every event: while the reference has moved since the pegs were last
// priced, re-price each peg whose price changes, in id order. A re-priced peg
// leaves its queue, takes a new stamp and acts as an aggressor; one without a
// price waits off the book. A pass ends with the stops its trades released.
void Book::reprice() {
  for (;;) {
    const auto [bid, ask] = reference();
    if (bid == reference_bid_ && ask == reference_ask_) return;
    reference_bid_ = bid;
    reference_ask_ = ask;
    const std::vector<std::int64_t> ids(pegs_.begin(), pegs_.end());
    for (const std::int64_t id : ids) {
      const auto found = live_.find(id);
      if (found == live_.end()) continue;  // filled earlier in this pass
      Live& order = found->second;
      const std::int64_t target = peg_price(order, bid, ask);
      if (target == order.price) continue;
      if (order.price == 0) parked_.erase(id);
      else unlink(order);
      order.price = target;
      order.visible = 0;
      order.priority = 0;
      emit(QS_REPORT_REPRICED, 0, QS_FLAG_PRIORITY_LOST, id, order.participant, order.side,
           target, order.open, order.open);
      if (target == 0) {
        parked_.insert(id);
        continue;
      }
      const bool done = run(order);
      finish(order, !done);
    }
    release_stops();
  }
}

void Book::emit(std::int64_t kind, std::int64_t reason, std::int64_t flags, std::int64_t order,
                std::int64_t participant, std::int64_t side, std::int64_t price,
                std::int64_t quantity, std::int64_t remaining) {
  Report report{};
  report.sequence = ++report_total_;
  report.event = events();
  report.kind = kind;
  report.reason = reason;
  report.side = side;
  report.flags = flags;
  report.order_id = order;
  report.participant = participant;
  report.price = price;
  report.quantity = quantity;
  report.remaining = remaining;
  reports_.push_back(report);
}

// ---------------------------------------------------------------------------
// Views

qs_book_top Book::top() const {
  qs_book_top top{};
  auto best = [this](const Side& side, std::int64_t& price, std::int64_t& quantity) {
    for (const auto& [key, level] : side) {
      std::int64_t visible = 0;
      for (const std::int64_t id : level.shown) visible += live_.at(id).visible;
      if (visible > 0) {
        price = level.price;
        quantity = visible;
        return;
      }
    }
  };
  best(bids_, top.bid, top.bid_quantity);
  best(asks_, top.ask, top.ask_quantity);
  top.spread = top.bid > 0 && top.ask > 0 ? top.ask - top.bid : 0;
  top.last_price = last_price_;
  top.last_quantity = last_quantity_;
  return top;
}

std::vector<qs_book_level> Book::depth() const {
  std::vector<qs_book_level> out;
  for (const std::int64_t side : {std::int64_t{QS_SIDE_BUY}, std::int64_t{QS_SIDE_SELL}}) {
    for (const auto& [key, level] : side_of(side)) {
      qs_book_level entry{side, level.price, 0, 0, 0};
      for (const std::int64_t id : level.shown) {
        entry.visible += live_.at(id).visible;
        entry.total += live_.at(id).open;
      }
      for (const std::int64_t id : level.hidden) entry.total += live_.at(id).open;
      entry.orders = static_cast<std::int64_t>(level.shown.size() + level.hidden.size());
      out.push_back(entry);
    }
  }
  return out;
}

namespace {

template <class Live>
qs_book_order view(const Live& o, std::int64_t position) {
  return {o.id,          o.participant, o.side,    o.type,   o.price,    o.stop_price,
          o.open,        o.visible,     o.display, o.filled, o.priority, position};
}

}  // namespace

std::vector<qs_book_order> Book::orders() const {
  std::vector<qs_book_order> out;
  for (const Side* side : {&bids_, &asks_}) {
    for (const auto& [key, level] : *side) {
      std::int64_t position = 0;
      for (const auto* queue : {&level.shown, &level.hidden})
        for (const std::int64_t id : *queue) out.push_back(view(live_.at(id), position++));
    }
  }
  return out;
}

std::vector<qs_book_order> Book::stops() const {
  std::vector<std::int64_t> ids(waiting_.begin(), waiting_.end());
  ids.insert(ids.end(), parked_.begin(), parked_.end());
  std::sort(ids.begin(), ids.end());
  std::vector<qs_book_order> out;
  for (const std::int64_t id : ids) {
    qs_book_order entry = view(live_.at(id), -1);
    entry.visible = 0;
    entry.priority = 0;
    out.push_back(entry);
  }
  return out;
}

std::vector<qs_book_account> Book::accounts() const {
  std::vector<qs_book_account> out;
  for (const auto& [participant, account] : accounts_) out.push_back(account);
  return out;
}

qs_book_stats Book::stats() const {
  qs_book_stats stats{};
  stats.events = events();
  stats.reports = report_total_;
  stats.last_reports = static_cast<std::int64_t>(reports_.size());
  stats.bid_levels = static_cast<std::int64_t>(bids_.size());
  stats.ask_levels = static_cast<std::int64_t>(asks_.size());
  stats.orders = static_cast<std::int64_t>(live_.size() - waiting_.size() - triggered_.size() -
                                           parked_.size());
  stats.stops = static_cast<std::int64_t>(waiting_.size() + parked_.size());
  stats.accounts = static_cast<std::int64_t>(accounts_.size());
  return stats;
}

// ---------------------------------------------------------------------------
// The event log

std::string Book::save() const {
  const bool stp = config_.self_trade != QS_STP_NONE;
  std::string out(kMagic, sizeof kMagic);
  out.reserve((stp ? kHeaderStp : kHeader) + kEventBytes * log_.size());
  put_u32(out, stp ? QS_BOOK_LOG_FORMAT_STP : QS_BOOK_LOG_FORMAT);
  put_u32(out, QS_BOOK_RULES_VERSION);
  put_u64(out, static_cast<std::uint64_t>(config_.tick_size));
  put_u64(out, static_cast<std::uint64_t>(config_.lot_size));
  put_u64(out, static_cast<std::uint64_t>(config_.matching));
  if (stp) put_u64(out, static_cast<std::uint64_t>(config_.self_trade));
  put_u64(out, log_.size());
  for (const Event& e : log_) {
    for (const std::int64_t field : {e.kind, e.side, e.type, e.order_id, e.participant, e.price,
                                     e.stop_price, e.quantity, e.display, e.peg_offset})
      put_u64(out, static_cast<std::uint64_t>(field));
  }
  return out;
}

Book Book::load(std::string_view log) {
  require(log.size() >= kHeader && std::memcmp(log.data(), kMagic, sizeof kMagic) == 0,
          "not an order-book log");
  const std::uint64_t format = get_u64(log, 8, 4);
  const std::uint64_t rules = get_u64(log, 12, 4);
  if (format != QS_BOOK_LOG_FORMAT && format != QS_BOOK_LOG_FORMAT_STP)
    fail("order-book log format " + std::to_string(format) + " is not supported");
  if (rules != QS_BOOK_RULES_VERSION)
    fail("the log was written under order-book rules " + std::to_string(rules) +
         ", and this engine implements rules " + std::to_string(QS_BOOK_RULES_VERSION));
  const bool stp = format == QS_BOOK_LOG_FORMAT_STP;
  const std::size_t header = stp ? kHeaderStp : kHeader;
  require(log.size() >= header, "the order-book log's header is truncated");
  const Config config{get_i64(log, 16), get_i64(log, 24), get_i64(log, 32),
                      stp ? get_i64(log, 40) : QS_STP_NONE};
  // Format 3 writes the mode only when it is on; a format-3 log saying "none" is not one
  // this engine wrote.
  require(!stp || config.self_trade != QS_STP_NONE,
          "a format-3 order-book log must carry a self-trade mode");
  const std::uint64_t count = get_u64(log, header - 8, 8);
  require(count <= (log.size() - header) / kEventBytes &&
              log.size() == header + kEventBytes * count,
          "the order-book log's length does not match its event count");
  Book book(config);
  for (std::uint64_t n = 0; n < count; ++n) {
    const std::size_t at = header + kEventBytes * n;
    std::int64_t f[10];
    for (int i = 0; i < 10; ++i) f[i] = get_i64(log, at + 8 * static_cast<std::size_t>(i));
    const Event event{f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], f[9]};
    require(event.kind != QS_EVENT_SUBMIT || event.order_id == static_cast<std::int64_t>(n + 1),
            "the order-book log is corrupt: a submit's id is not its sequence number");
    book.apply(event);
  }
  return book;
}

}  // namespace quanta::orderbook
