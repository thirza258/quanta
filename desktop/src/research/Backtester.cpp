#include "research/Backtester.h"

#include "simulator/TradingEngineService.h"
#include "system/JsonUtil.h"

#include <QDateTime>
#include <QJsonArray>
#include <QJsonDocument>
#include <QtMath>

#include <algorithm>
#include <cmath>
#include <numeric>
#include <random>

namespace quanta::desktop {

namespace {

struct Series
{
    QVector<double> close;
    QString source;
};

double mean(const QVector<double>& values)
{
    if (values.isEmpty())
        return 0.0;
    return std::accumulate(values.begin(), values.end(), 0.0) / values.size();
}

double standardDeviation(const QVector<double>& values)
{
    if (values.size() < 2)
        return 0.0;
    const double average = mean(values);
    double sum = 0.0;
    for (double value : values)
        sum += (value - average) * (value - average);
    return std::sqrt(sum / (values.size() - 1));
}

void computeMetrics(BacktestResult* result)
{
    if (!result || result->curve.isEmpty())
        return;
    const BacktestConfig& config = result->config;
    QVector<double> returns;
    returns.reserve(result->curve.size());
    for (int index = 1; index < result->curve.size(); ++index) {
        const double previous = result->curve.at(index - 1).equity;
        if (previous > 0.0)
            returns.append(result->curve.at(index).equity / previous - 1.0);
    }
    const double totalReturn = result->curve.last().equity / config.capital - 1.0;
    const double volatility = standardDeviation(returns);
    const double averageReturn = mean(returns);
    const double sharpe = volatility > 0.0 ? averageReturn / volatility * std::sqrt(252.0) : 0.0;
    QVector<double> negative;
    for (double value : returns) {
        if (value < 0.0)
            negative.append(value);
    }
    const double downside = standardDeviation(negative);
    const double sortino = downside > 0.0 ? averageReturn / downside * std::sqrt(252.0) : 0.0;
    double peak = config.capital;
    double maxDrawdown = 0.0;
    for (const EquityPoint& point : result->curve) {
        peak = qMax(peak, point.equity);
        if (peak > 0.0)
            maxDrawdown = qMax(maxDrawdown, (peak - point.equity) / peak);
    }
    int wins = 0;
    double grossProfit = 0.0;
    double grossLoss = 0.0;
    for (const BacktestTrade& trade : result->trades) {
        if (trade.pnl > 0.0) {
            ++wins;
            grossProfit += trade.pnl;
        } else {
            grossLoss += -trade.pnl;
        }
    }
    QVector<double> sorted = returns;
    std::sort(sorted.begin(), sorted.end());
    const double var95 = sorted.isEmpty() ? 0.0
                                          : sorted.at(qMax(0, static_cast<int>(sorted.size() * 0.05) - 1));
    const int periods = qMax(1, result->curve.size() - 1);
    const double cagr = std::pow(qMax(1e-9, 1.0 + totalReturn), 252.0 / periods) - 1.0;

    QJsonObject metrics{
        {QStringLiteral("total_return"), totalReturn},
        {QStringLiteral("cagr"), cagr},
        {QStringLiteral("sharpe"), sharpe},
        {QStringLiteral("sortino"), sortino},
        {QStringLiteral("max_drawdown"), maxDrawdown},
        {QStringLiteral("volatility"), volatility},
        {QStringLiteral("var_95"), var95},
        {QStringLiteral("win_rate"), result->trades.isEmpty()
                                          ? QJsonValue(QJsonValue::Null)
                                          : QJsonValue(static_cast<double>(wins) / result->trades.size())},
        {QStringLiteral("profit_factor"), grossLoss > 0.0
                                          ? QJsonValue(grossProfit / grossLoss)
                                          : QJsonValue(QJsonValue::Null)},
        {QStringLiteral("trades"), result->trades.size()},
        {QStringLiteral("final_equity"), result->curve.last().equity},
        {QStringLiteral("bars"), result->curve.size()},
    };
    result->metrics = metrics;
}

} // namespace

QStringList Backtester::strategies()
{
    return {QStringLiteral("trend"), QStringLiteral("momentum"), QStringLiteral("reversion"),
            QStringLiteral("buyhold")};
}

QString Backtester::strategyLabel(const QString& id)
{
    if (id == QLatin1String("trend"))
        return QStringLiteral("Moving-average crossover");
    if (id == QLatin1String("momentum"))
        return QStringLiteral("Time-series momentum");
    if (id == QLatin1String("reversion"))
        return QStringLiteral("Mean reversion (z-score)");
    if (id == QLatin1String("buyhold"))
        return QStringLiteral("Buy and hold");
    return id;
}

BacktestResult Backtester::run(const BacktestConfig& config, Progress progress, std::atomic_bool* cancel)
{
    const qint64 started = QDateTime::currentMSecsSinceEpoch();
    BacktestResult result;
    result.config = config;
    bool cancelled = false;

    if (progress)
        progress(2, QStringLiteral("Preparing data"));
    Series series;
    EngineSeries engineData;
    QString engineError;
    if (TradingEngineService::generateDailySeries(config.symbol, qBound(1, config.years, 10),
                                                  config.seed, &engineData, &engineError)) {
        series.close = engineData.close;
        series.source = engineData.source;
        if (progress)
            progress(75, QStringLiteral("Market series ready"));
    } else {
        series.close = TradingEngineService::fallbackSeries(qMax(300, config.years * 252), config.seed,
                                                            config.symbol.right(1).toInt() - 1);
        series.source = QStringLiteral("Local deterministic fallback series");
        if (!engineError.isEmpty())
            series.source += QStringLiteral(" (%1)").arg(engineError);
        if (progress)
            progress(75, QStringLiteral("Generating fallback data"));
    }
    if (cancelled || (cancel && cancel->load())) {
        result.cancelled = true;
        result.error = QStringLiteral("Backtest cancelled.");
        result.durationMs = QDateTime::currentMSecsSinceEpoch() - started;
        return result;
    }
    if (series.close.size() < 60) {
        result.error = QStringLiteral("Not enough market history to run this strategy.");
        result.durationMs = QDateTime::currentMSecsSinceEpoch() - started;
        return result;
    }
    if (progress)
        progress(78, QStringLiteral("Running strategy"));

    const QVector<double>& close = series.close;
    const int count = close.size();
    const double commission = qMax(0.0, config.commissionBps) / 10000.0;
    const double slippage = qMax(0.0, config.slippageBps) / 10000.0;
    double cash = config.capital;
    int shares = 0;
    double entryCost = 0.0;
    int entryIndex = -1;
    double entryPrice = 0.0;
    double peakEquity = config.capital;
    const double benchmarkStart = close.first();
    const int window = qMax(1, qBound(2, config.fast, 400));
    const int slow = qMax(window + 1, qBound(config.fast + 1, config.slow, 800));
    const int lookback = qMax(2, config.lookback);

    result.curve.reserve(count);

    for (int index = 0; index < count; ++index) {
        if (cancel && cancel->load()) {
            cancelled = true;
            break;
        }
        bool desired = false;
        if (index > slow) {
            if (config.strategy == QLatin1String("trend")) {
                double fastSum = 0.0;
                double slowSum = 0.0;
                for (int offset = 0; offset < window; ++offset)
                    fastSum += close.at(index - offset);
                for (int offset = 0; offset < slow; ++offset)
                    slowSum += close.at(index - offset);
                desired = fastSum / window > slowSum / slow;
            } else if (config.strategy == QLatin1String("momentum")) {
                if (index > lookback) {
                    const double change = close.at(index) / close.at(index - lookback) - 1.0;
                    desired = change > config.threshold;
                }
            } else if (config.strategy == QLatin1String("reversion")) {
                double sum = 0.0;
                for (int offset = 0; offset < lookback; ++offset)
                    sum += close.at(index - offset);
                const double average = sum / lookback;
                double variance = 0.0;
                for (int offset = 0; offset < lookback; ++offset) {
                    const double difference = close.at(index - offset) - average;
                    variance += difference * difference;
                }
                const double deviation = std::sqrt(variance / lookback);
                const double zscore = deviation > 0.0 ? (close.at(index) - average) / deviation : 0.0;
                desired = zscore < -1.0;
            } else {
                desired = true;
            }
        } else if (config.strategy == QLatin1String("buyhold")) {
            desired = true;
        }

        if (desired && shares == 0) {
            const double price = close.at(index) * (1.0 + slippage);
            const double budget = qMax(0.0, cash);
            const int quantity = static_cast<int>(std::floor(budget / (price * (1.0 + commission))));
            if (quantity > 0) {
                const double notional = quantity * price;
                cash -= notional + notional * commission;
                shares = quantity;
                entryCost = notional + notional * commission;
                entryIndex = index;
                entryPrice = price;
            }
        } else if (!desired && shares > 0) {
            const double price = close.at(index) * (1.0 - slippage);
            const double notional = shares * price;
            const double fees = notional * commission;
            cash += notional - fees;
            BacktestTrade trade;
            trade.entryIndex = entryIndex;
            trade.exitIndex = index;
            trade.entryPrice = entryPrice;
            trade.exitPrice = price;
            trade.quantity = shares;
            trade.pnl = notional - fees - entryCost;
            result.trades.append(trade);
            shares = 0;
            entryCost = 0.0;
        }

        const double equity = cash + shares * close.at(index);
        peakEquity = qMax(peakEquity, equity);
        EquityPoint point;
        point.index = index;
        point.equity = equity;
        point.benchmark = config.capital * close.at(index) / benchmarkStart;
        point.drawdown = peakEquity > 0.0 ? (peakEquity - equity) / peakEquity : 0.0;
        result.curve.append(point);
    }
    if (cancelled) {
        result.cancelled = true;
        result.error = QStringLiteral("Backtest cancelled.");
        result.durationMs = QDateTime::currentMSecsSinceEpoch() - started;
        return result;
    }
    if (shares > 0) {
        const int last = count - 1;
        const double price = close.at(last) * (1.0 - slippage);
        const double notional = shares * price;
        const double fees = notional * commission;
        cash += notional - fees;
        BacktestTrade trade;
        trade.entryIndex = entryIndex;
        trade.exitIndex = last;
        trade.entryPrice = entryPrice;
        trade.exitPrice = price;
        trade.quantity = shares;
        trade.pnl = notional - fees - entryCost;
        result.trades.append(trade);
        shares = 0;
        result.curve.last().equity = cash;
    }

    result.prices = close;
    result.dataSource = series.source;
    computeMetrics(&result);
    result.metrics.insert(QStringLiteral("data_source"), series.source);
    result.metrics.insert(QStringLiteral("symbol"), config.symbol);
    result.metrics.insert(QStringLiteral("strategy"), config.strategy);
    result.ok = true;
    result.durationMs = QDateTime::currentMSecsSinceEpoch() - started;
    if (progress)
        progress(100, QStringLiteral("Complete"));
    return result;
}

QJsonObject BacktestResult::toJson() const
{
    QJsonObject object{
        {QStringLiteral("ok"), ok},
        {QStringLiteral("error"), error},
        {QStringLiteral("data_source"), dataSource},
        {QStringLiteral("duration_ms"), durationMs},
        {QStringLiteral("metrics"), metrics},
        {QStringLiteral("config"),
         QJsonObject{{QStringLiteral("symbol"), config.symbol},
                     {QStringLiteral("strategy"), config.strategy},
                     {QStringLiteral("fast"), config.fast},
                     {QStringLiteral("slow"), config.slow},
                     {QStringLiteral("lookback"), config.lookback},
                     {QStringLiteral("threshold"), config.threshold},
                     {QStringLiteral("years"), config.years},
                     {QStringLiteral("capital"), config.capital},
                     {QStringLiteral("commission_bps"), config.commissionBps},
                     {QStringLiteral("slippage_bps"), config.slippageBps},
                     {QStringLiteral("seed"), static_cast<double>(config.seed)}}},
    };
    QJsonArray curve;
    for (const EquityPoint& point : this->curve) {
        curve.append(QJsonObject{{QStringLiteral("i"), point.index},
                                 {QStringLiteral("equity"), point.equity},
                                 {QStringLiteral("benchmark"), point.benchmark},
                                 {QStringLiteral("drawdown"), point.drawdown}});
    }
    object.insert(QStringLiteral("equity_curve"), curve);
    QJsonArray tradeArray;
    for (const BacktestTrade& trade : trades) {
        tradeArray.append(QJsonObject{{QStringLiteral("entry_index"), trade.entryIndex},
                                      {QStringLiteral("exit_index"), trade.exitIndex},
                                      {QStringLiteral("entry_price"), trade.entryPrice},
                                      {QStringLiteral("exit_price"), trade.exitPrice},
                                      {QStringLiteral("quantity"), trade.quantity},
                                      {QStringLiteral("pnl"), trade.pnl}});
    }
    object.insert(QStringLiteral("trades"), tradeArray);
    return object;
}

} // namespace quanta::desktop