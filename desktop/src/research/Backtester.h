#pragma once

#include <QJsonObject>
#include <QString>
#include <QVector>
#include <QtGlobal>
#include <atomic>
#include <functional>

namespace quanta::desktop {

struct BacktestConfig
{
    QString symbol = QStringLiteral("QX-001");
    QString strategy = QStringLiteral("trend");
    int fast = 20;
    int slow = 100;
    int lookback = 63;
    double threshold = 0.0;
    int years = 2;
    double capital = 100000.0;
    double commissionBps = 5.0;
    double slippageBps = 3.0;
    quint64 seed = 42;
};

struct EquityPoint
{
    int index = 0;
    double equity = 0.0;
    double benchmark = 0.0;
    double drawdown = 0.0;
};

struct BacktestTrade
{
    int entryIndex = 0;
    int exitIndex = 0;
    double entryPrice = 0.0;
    double exitPrice = 0.0;
    int quantity = 0;
    double pnl = 0.0;
};

struct BacktestResult
{
    bool ok = false;
    bool cancelled = false;
    QString error;
    BacktestConfig config;
    QVector<double> prices;
    QVector<EquityPoint> curve;
    QVector<BacktestTrade> trades;
    QJsonObject metrics;
    qint64 durationMs = 0;
    QString dataSource;
    QJsonObject toJson() const;
};

class Backtester
{
public:
    using Progress = std::function<void(int percent, const QString& stage)>;

    static BacktestResult run(const BacktestConfig& config, Progress progress = {},
                              std::atomic_bool* cancel = nullptr);
    static QStringList strategies();
    static QString strategyLabel(const QString& id);
};

} // namespace quanta::desktop