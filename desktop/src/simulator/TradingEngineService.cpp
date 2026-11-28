#include "simulator/TradingEngineService.h"

#include <QStringList>
#include <QtMath>

#include <cmath>
#include <random>

#if defined(QUANTA_HAVE_ENGINE)
#include "quanta_sim.h"
#endif

namespace quanta::desktop {

namespace {

constexpr int kSessionBars = 390;
constexpr int kBlockSessions = 21;
constexpr int kSymbolCount = 6;

QString symbolName(int index)
{
    return QStringLiteral("QX-%1").arg(index + 1, 3, 10, QLatin1Char('0'));
}

int symbolIndex(const QString& symbol)
{
    const QString upper = symbol.trimmed().toUpper();
    for (int index = 0; index < kSymbolCount; ++index) {
        if (upper == symbolName(index))
            return index;
    }
    return 0;
}

} // namespace

bool TradingEngineService::available()
{
#if defined(QUANTA_HAVE_ENGINE)
    return true;
#else
    return false;
#endif
}

QString TradingEngineService::version()
{
#if defined(QUANTA_HAVE_ENGINE)
    return QStringLiteral("C++ engine ABI %1").arg(qs_abi_version());
#else
    return QStringLiteral("not available in this build");
#endif
}

QJsonObject TradingEngineService::info()
{
    return {
        {QStringLiteral("available"), available()},
        {QStringLiteral("version"), version()},
        {QStringLiteral("abi"), 1},
        {QStringLiteral("source"),
         available() ? QStringLiteral("backend/engine (linked directly)")
                     : QStringLiteral("server simulator")},
    };
}

bool TradingEngineService::generateDailySeries(const QString& symbol, int years, quint64 seed,
                                               EngineSeries* series, QString* error)
{
    if (!series)
        return false;
#if defined(QUANTA_HAVE_ENGINE)
    const int index = symbolIndex(symbol);
    const int blocks = qBound(1, years, 10) * 12;
    QVector<double> carry{100.0, 87.2, 45.1, 210.3, 66.3, 128.4};
    const qs_company companies[kSymbolCount] = {
        {1.02, 0.018, 2400000.0, 0, 0}, {0.88, 0.026, 1700000.0, 1, 0},
        {1.15, 0.031, 900000.0, 2, 0},  {0.72, 0.017, 3100000.0, 3, 0},
        {1.05, 0.022, 1300000.0, 0, 0}, {0.94, 0.035, 700000.0, 2, 0},
    };
    QVector<int> cents(kSymbolCount * 4 * kBlockSessions * kSessionBars);
    QVector<int> volume(kSymbolCount * kBlockSessions * kSessionBars);
    double carryOut[kSymbolCount] = {};
    EngineSeries result;
    result.close.reserve(blocks * kBlockSessions);
    result.volume.reserve(blocks * kBlockSessions);
    for (int block = 0; block < blocks; ++block) {
        const int64_t firstSession = static_cast<int64_t>(block) * kBlockSessions;
        const int status = qs_generate_block(seed, firstSession, companies, kSymbolCount, 4,
                                             carry.constData(), nullptr, 0, 1, cents.data(),
                                             volume.data(), carryOut);
        if (status != 0) {
            if (error)
                *error = QStringLiteral("The simulation engine refused the market request: %1")
                             .arg(QString::fromUtf8(qs_last_error()));
            return false;
        }
        const int barsPerCompany = 4 * kBlockSessions * kSessionBars;
        for (int session = 0; session < kBlockSessions; ++session) {
            const int bar = session * kSessionBars + kSessionBars - 1;
            const int closeOffset = index * barsPerCompany + 3 * kBlockSessions * kSessionBars + bar;
            const int volumeOffset = index * kBlockSessions * kSessionBars + bar;
            result.close.append(cents.at(closeOffset) / 100.0);
            result.volume.append(volume.at(volumeOffset));
        }
        for (int company = 0; company < kSymbolCount; ++company)
            carry[company] = carryOut[company];
    }
    result.source = QStringLiteral("Quanta C++ engine · synthetic daily sessions");
    result.fromEngine = true;
    *series = result;
    return true;
#else
    Q_UNUSED(symbol)
    Q_UNUSED(years)
    Q_UNUSED(seed)
    if (error)
        *error = QStringLiteral("The native simulation engine is not available in this build.");
    return false;
#endif
}

QVector<double> TradingEngineService::fallbackSeries(int bars, quint64 seed, int symbol)
{
    std::mt19937_64 generator(seed * 1000003ULL + static_cast<quint64>(symbol) * 7919ULL + 17ULL);
    std::normal_distribution<double> normal(0.0002, 0.013);
    QVector<double> result;
    result.reserve(bars);
    double price = 40.0 + 17.0 * (symbol + 1);
    for (int index = 0; index < bars; ++index) {
        price *= std::exp(normal(generator));
        price = qMax(0.5, price);
        result.append(price);
    }
    return result;
}

} // namespace quanta::desktop