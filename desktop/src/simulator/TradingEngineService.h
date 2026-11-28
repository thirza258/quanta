#pragma once

#include <QJsonObject>
#include <QString>
#include <QVector>

namespace quanta::desktop {

struct EngineSeries
{
    QVector<double> close;
    QVector<qint64> volume;
    QString source;
    bool fromEngine = false;
};

// The only C++ boundary around the existing Quanta simulator engine. Live
// orders and account state remain authoritative on the Quanta server; this
// adapter provides the engine's deterministic market generation and metadata
// for offline charts and research without exposing engine internals.
class TradingEngineService
{
public:
    static bool available();
    static QString version();
    static QJsonObject info();

    static bool generateDailySeries(const QString& symbol, int years, quint64 seed,
                                    EngineSeries* series, QString* error = nullptr);
    static QVector<double> fallbackSeries(int bars, quint64 seed, int symbolIndex);
};

} // namespace quanta::desktop