// The C boundary: argument checks, exception capture and buffer handover.
#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <string>
#include <vector>

#include "../include/quanta_sim.h"
#include "analytics.hpp"
#include "auction.hpp"
#include "common.hpp"
#include "decimal.hpp"
#include "engine.hpp"
#include "market.hpp"
#include "numeric.hpp"
#include "orderbook.hpp"
#include "parallel.hpp"
#include "rng.hpp"

namespace {

thread_local std::string last_error;

int workers_or_default(std::int32_t workers) {
  return workers > 0 ? workers : quanta::default_workers();
}

// Runs a body, turning any exception into an error code and a message. Nothing
// escapes into the caller's runtime.
template <class Body>
int guarded(Body&& body) {
  try {
    body();
    last_error.clear();
    return 0;
  } catch (const quanta::DomainError& error) {
    last_error = error.what();
    return 2;
  } catch (const std::exception& error) {
    last_error = error.what();
    return 1;
  } catch (...) {
    last_error = "unknown engine failure";
    return 1;
  }
}

// A sized copy out: the size is always reported; a null buffer with capacity 0
// asks for the size only, and any other buffer must hold everything.
template <class T>
void copy_out(const std::vector<T>& items, T* out, int64_t capacity, int64_t* count) {
  quanta::require(count != nullptr, "count is missing");
  const auto size = static_cast<int64_t>(items.size());
  *count = size;
  if (out == nullptr && capacity == 0) return;
  quanta::require(out != nullptr && capacity >= size, "the buffer is too small");
  std::copy(items.begin(), items.end(), out);
}

const quanta::orderbook::Book& checked(const qs_book* book);

}  // namespace

struct qs_book {
  quanta::orderbook::Book book;
};

namespace {

const quanta::orderbook::Book& checked(const qs_book* book) {
  quanta::require(book != nullptr, "the order book handle is missing");
  return book->book;
}

static_assert(sizeof(qs_book_config) == 32 && sizeof(qs_book_event) == 80 &&
                  sizeof(qs_book_report) == 112 && sizeof(qs_book_top) == 56 &&
                  sizeof(qs_book_level) == 40 && sizeof(qs_book_order) == 96 &&
                  sizeof(qs_book_account) == 40 && sizeof(qs_book_stats) == 64,
              "order-book structs must have their documented layouts");

}  // namespace

extern "C" {

int qs_abi_version(void) { return QS_ABI_VERSION; }

const char* qs_last_error(void) { return last_error.c_str(); }

int qs_generate_block(uint64_t seed, int64_t first_session, const qs_company* companies,
                      int32_t company_count, int32_t sector_count, const double* carry,
                      const qs_shock* shocks, int64_t shock_count, int32_t workers, int32_t* cents,
                      int32_t* volume, double* carry_out) {
  return guarded([&] {
    quanta::require(companies != nullptr && company_count > 0, "companies are missing");
    std::vector<quanta::market::Company> roster(static_cast<std::size_t>(company_count));
    for (int32_t j = 0; j < company_count; ++j) {
      roster[j] = {companies[j].beta, companies[j].volatility, companies[j].volume, companies[j].sector};
    }
    quanta::require(shock_count >= 0 && (shock_count == 0 || shocks), "shocks are missing");
    std::vector<quanta::market::Shock> schedule(static_cast<std::size_t>(shock_count));
    for (int64_t k = 0; k < shock_count; ++k) {
      const qs_shock& s = shocks[k];
      schedule[k] = {s.scope, s.target, s.index, s.points, s.sign, s.span};
    }
    quanta::market::BlockInput input{seed,        first_session, roster.data(),   company_count,
                                     sector_count, carry,         schedule.data(), shock_count,
                                     workers_or_default(workers)};
    quanta::market::BlockOutput output{cents, volume, carry_out};
    quanta::market::generate_block(input, output);
  });
}

int qs_session_calendar(int64_t first_session, int64_t sessions, int64_t* time, int32_t* day) {
  return guarded([&] { quanta::market::session_calendar(first_session, sessions, time, day); });
}

int qs_legacy_paths(const uint64_t* seeds, const double* initial, int32_t count, int32_t workers,
                    int32_t* cents, int32_t* volume) {
  return guarded([&] {
    quanta::market::legacy_paths(seeds, initial, count, workers_or_default(workers), cents, volume);
  });
}

int qs_aggregate(const int32_t* open, const int32_t* high, const int32_t* low, const int32_t* close,
                 const int32_t* volume, const int64_t* time, const int64_t* session, int64_t length,
                 int64_t start, int64_t stop, int32_t per_bucket, int32_t aligned, int64_t* out_time,
                 int32_t* out_open, int32_t* out_high, int32_t* out_low, int32_t* out_close,
                 int64_t* out_volume, int64_t* count) {
  return guarded([&] {
    quanta::require(open && high && low && close && count, "aggregate buffers are missing");
    quanta::require(out_time && out_open && out_high && out_low && out_close && out_volume,
                    "aggregate outputs are missing");
    const quanta::market::Columns series{{open, high, low, close}, volume, time, session, length};
    const quanta::market::Buckets buckets{out_time, {out_open, out_high, out_low, out_close}, out_volume};
    *count = quanta::market::aggregate(series, start, stop, per_bucket, aligned != 0, buckets);
  });
}

int qs_engine(const char* request, size_t length, const qs_bars* bars, int32_t count, char** response,
              size_t* response_length) {
  return guarded([&] {
    quanta::require(request && response && response_length, "engine buffers are missing");
    quanta::require(count >= 0 && count <= 100000, "symbol count out of range");
    std::vector<quanta::engine::Bars> columns(static_cast<std::size_t>(count));
    for (int32_t i = 0; i < count; ++i) {
      const qs_bars& b = bars[i];
      columns[i] = {b.length,
                    {b.cents[0], b.cents[1], b.cents[2], b.cents[3]},
                    {b.values[0], b.values[1], b.values[2], b.values[3]},
                    b.volume_int,
                    b.volume_float,
                    b.time,
                    b.day};
    }
    const std::string text = quanta::engine::handle(std::string_view(request, length),
                                                    count ? columns.data() : nullptr, count);
    char* buffer = static_cast<char*>(std::malloc(text.size() + 1));
    quanta::require(buffer != nullptr, "out of memory");
    std::memcpy(buffer, text.data(), text.size());
    buffer[text.size()] = '\0';
    *response = buffer;
    *response_length = text.size();
  });
}

void qs_free(char* pointer) { std::free(pointer); }

int qs_sma(const double* values, int64_t n, int32_t period, double* out) {
  return guarded([&] { quanta::analytics::sma(values, n, period, out); });
}

int qs_ema(const double* values, int64_t n, int32_t period, double* out) {
  return guarded([&] { quanta::analytics::ema(values, n, period, out); });
}

int qs_rsi(const double* values, int64_t n, int32_t period, double* out) {
  return guarded([&] { quanta::analytics::rsi(values, n, period, out); });
}

int qs_macd(const double* values, int64_t n, int32_t fast, int32_t slow, int32_t signal,
            double* line, double* signal_line, double* histogram) {
  return guarded(
      [&] { quanta::analytics::macd(values, n, fast, slow, signal, line, signal_line, histogram); });
}

int qs_mark_to_market(int64_t bars, const int64_t* times, double opening, int64_t cash_events,
                      const int64_t* cash_times, const double* cash_values, int64_t fill_count,
                      const int32_t* fill_symbol, const int64_t* fill_quantity,
                      const int64_t* fill_time, int32_t symbols, const double* const* closes,
                      int32_t workers, double* equity, double* gross, double* level) {
  return guarded([&] {
    const quanta::analytics::MarkInput input{bars,       times,       opening,       cash_events,
                                             cash_times, cash_values, fill_count,    fill_symbol,
                                             fill_quantity, fill_time, symbols,      closes,
                                             workers_or_default(workers)};
    quanta::analytics::mark_to_market(input, {equity, gross, level});
  });
}

int qs_decimal(const char* op, const char* a, const char* b, char* out, size_t capacity) {
  return guarded([&] {
    using quanta::Dec;
    quanta::require(op && a && out && capacity > 0, "decimal buffers are missing");
    const std::string name(op);
    const Dec x = Dec::parse(a);
    auto other = [&] {
      quanta::require(b != nullptr, "second operand is missing");
      return Dec::parse(b);
    };
    std::string result;
    if (name == "add") result = (x + other()).str();
    else if (name == "sub") result = (x - other()).str();
    else if (name == "mul") result = (x * other()).str();
    else if (name == "div") result = (x / other()).str();
    else if (name == "neg") result = (-x).str();
    else if (name == "abs") result = quanta::abs(x).str();
    else if (name == "cmp") result = std::to_string(quanta::compare(x, other()));
    else if (name == "half_up") result = quanta::quantize(x, -2, quanta::Rounding::HalfUp).str();
    else if (name == "ceiling") result = quanta::quantize(x, -2, quanta::Rounding::Ceiling).str();
    else if (name == "down") result = quanta::quantize(x, -2, quanta::Rounding::Down).str();
    else if (name == "integral") result = quanta::to_integral_down(x).str();
    else if (name == "int") result = std::to_string(quanta::to_int64(x));
    else if (name == "str") result = x.str();
    else quanta::fail("unknown decimal operation");
    quanta::require(result.size() < capacity, "decimal result does not fit the buffer");
    std::memcpy(out, result.c_str(), result.size() + 1);
  });
}

int qs_round_hundredths(double value, int64_t* out) {
  return guarded([&] { *out = quanta::numeric::python_round_hundredths(value); });
}

int qs_standard_normals(const uint64_t* entropy, int32_t words, int64_t n, double* out) {
  return guarded([&] {
    quanta::require(words > 0 && entropy && out && n >= 0, "normal draw buffers are missing");
    quanta::Pcg64 rng(std::vector<std::uint64_t>(entropy, entropy + words));
    for (int64_t i = 0; i < n; ++i) out[i] = rng.standard_normal();
  });
}

int qs_python_random(uint64_t seed, int64_t n, double* uniforms, double* gauss, int64_t* integers) {
  return guarded([&] {
    quanta::require(uniforms && gauss && integers && n >= 0, "random buffers are missing");
    quanta::PythonRandom rng(seed);
    for (int64_t i = 0; i < n; ++i) {
      uniforms[i] = rng.random();
      gauss[i] = rng.gauss(0.0, 1.0);
      integers[i] = rng.randint(2000, 30000);
    }
  });
}

int qs_book_create(const qs_book_config* config, qs_book** book) {
  return guarded([&] {
    quanta::require(config != nullptr && book != nullptr, "order book arguments are missing");
    *book = nullptr;
    *book = new qs_book{quanta::orderbook::Book(*config)};
  });
}

void qs_book_destroy(qs_book* book) { delete book; }

int qs_book_apply(qs_book* book, const qs_book_event* event, int64_t* sequence, int64_t* reports) {
  return guarded([&] {
    quanta::require(book != nullptr, "the order book handle is missing");
    quanta::require(event != nullptr && sequence != nullptr && reports != nullptr,
                    "order book arguments are missing");
    const auto& produced = book->book.apply(*event);
    *sequence = book->book.events();
    *reports = static_cast<int64_t>(produced.size());
  });
}

int qs_book_reports(const qs_book* book, qs_book_report* out, int64_t capacity, int64_t* count) {
  return guarded([&] { copy_out(checked(book).reports(), out, capacity, count); });
}

int qs_book_summary(const qs_book* book, qs_book_stats* out) {
  return guarded([&] {
    quanta::require(out != nullptr, "stats buffer is missing");
    *out = checked(book).stats();
  });
}

int qs_book_l1(const qs_book* book, qs_book_top* out) {
  return guarded([&] {
    quanta::require(out != nullptr, "top buffer is missing");
    *out = checked(book).top();
  });
}

int qs_book_l2(const qs_book* book, qs_book_level* out, int64_t capacity, int64_t* count) {
  return guarded([&] { copy_out(checked(book).depth(), out, capacity, count); });
}

int qs_book_l3(const qs_book* book, qs_book_order* out, int64_t capacity, int64_t* count) {
  return guarded([&] { copy_out(checked(book).orders(), out, capacity, count); });
}

int qs_book_stops(const qs_book* book, qs_book_order* out, int64_t capacity, int64_t* count) {
  return guarded([&] { copy_out(checked(book).stops(), out, capacity, count); });
}

int qs_book_accounts(const qs_book* book, qs_book_account* out, int64_t capacity, int64_t* count) {
  return guarded([&] { copy_out(checked(book).accounts(), out, capacity, count); });
}

int qs_book_save(const qs_book* book, uint8_t* out, size_t capacity, size_t* length) {
  return guarded([&] {
    quanta::require(length != nullptr, "length is missing");
    const std::string log = checked(book).save();
    *length = log.size();
    if (out == nullptr && capacity == 0) return;
    quanta::require(out != nullptr && capacity >= log.size(), "the buffer is too small");
    std::memcpy(out, log.data(), log.size());
  });
}

int qs_book_load(const uint8_t* log, size_t length, qs_book** book) {
  return guarded([&] {
    quanta::require(log != nullptr && book != nullptr, "order book arguments are missing");
    *book = nullptr;
    const std::string_view bytes(reinterpret_cast<const char*>(log), length);
    *book = new qs_book{quanta::orderbook::Book::load(bytes)};
  });
}

int qs_auction_uncross(const int64_t* orders, int64_t count, int64_t tick, int64_t reference,
                       int64_t* summary, int64_t* allocations, int64_t* pairs,
                       int64_t* residual, int64_t* counts) {
  return guarded([&] {
    quanta::require(count >= 0 && count <= (int64_t{1} << 20),
                    "a call book holds at most 1048576 orders");
    quanta::require(count == 0 || orders != nullptr, "the orders buffer is missing");
    quanta::require(summary != nullptr && counts != nullptr,
                    "the summary or counts buffer is missing");
    quanta::require(count == 0 || (allocations != nullptr && pairs != nullptr && residual != nullptr),
                    "an output buffer is missing");
    std::vector<quanta::auction::CallOrder> book(static_cast<std::size_t>(count));
    for (int64_t i = 0; i < count; ++i) {
      const int64_t* row = orders + 5 * i;
      book[static_cast<std::size_t>(i)] = {row[0], row[1], row[2], row[3], row[4]};
    }
    const auto result = quanta::auction::uncross(book, tick, reference);
    // Every row count is bounded by the order count: an order is allocated
    // and left open at most once, and pairing two queues of a and b orders
    // prints at most a + b - 1 times.
    quanta::require(static_cast<int64_t>(result.allocations.size()) <= count &&
                        static_cast<int64_t>(result.pairs.size()) <= count &&
                        static_cast<int64_t>(result.residual.size()) <= count,
                    "the uncross produced more rows than orders");
    summary[0] = result.crossed ? 1 : 0;
    summary[1] = result.price;
    summary[2] = result.volume;
    summary[3] = result.imbalance;
    summary[4] = static_cast<int64_t>(result.rule);
    for (std::size_t i = 0; i < result.allocations.size(); ++i) {
      allocations[2 * i] = result.allocations[i].key;
      allocations[2 * i + 1] = result.allocations[i].quantity;
    }
    for (std::size_t i = 0; i < result.pairs.size(); ++i) {
      pairs[3 * i] = result.pairs[i].buy;
      pairs[3 * i + 1] = result.pairs[i].sell;
      pairs[3 * i + 2] = result.pairs[i].quantity;
    }
    for (std::size_t i = 0; i < result.residual.size(); ++i) {
      residual[2 * i] = result.residual[i].key;
      residual[2 * i + 1] = result.residual[i].quantity;
    }
    counts[0] = static_cast<int64_t>(result.allocations.size());
    counts[1] = static_cast<int64_t>(result.pairs.size());
    counts[2] = static_cast<int64_t>(result.residual.size());
  });
}

}  // extern "C"
