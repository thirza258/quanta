#include "simulator/SimulatorService.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"

#include <QJsonArray>
#include <QJsonDocument>

namespace quanta::desktop {

SimulatorService::SimulatorService(ApiClient& api, Settings& settings, QObject* parent)
    : QObject(parent)
    , m_api(api)
    , m_settings(settings)
    , m_selectedInterval(QStringLiteral("1m"))
{
}

void SimulatorService::bootstrap()
{
    if (m_loading)
        return;
    m_loading = true;
    emit loadingChanged(true);
    m_api.get(ApiEndpoints::simulator(), [this](const ApiResponse& response) {
        m_loading = false;
        emit loadingChanged(false);
        if (!response.ok()) {
            emit errorOccurred(response.actionableMessage());
            return;
        }
        m_bootstrap = response.object();
        applyRun(m_bootstrap.value(QStringLiteral("run")).toObject());
        const QJsonArray quotes = m_run.value(QStringLiteral("quotes")).toArray();
        if (m_selectedSymbol.isEmpty() && !quotes.isEmpty())
            m_selectedSymbol = JsonUtil::stringOr(quotes.first().toObject().value(QStringLiteral("symbol")));
        if (m_selectedSymbol.isEmpty())
            m_selectedSymbol = QStringLiteral("QX-001");
        emit bootstrapChanged();
        if (!m_run.isEmpty()) {
            fetchMarketForSelected();
            refreshDesk();
            fetchNews();
        }
    }, QStringLiteral("sim-bootstrap"));
}

void SimulatorService::createRun(const QString& mode, const QString& account, qint64 seed,
                                 const QString& symbol, double commission,
                                 std::function<void(bool, const QString&)> done)
{
    if (m_creating)
        return;
    m_creating = true;
    QJsonObject payload{
        {QStringLiteral("id"), JsonUtil::uuid()},
        {QStringLiteral("mode"), mode},
        {QStringLiteral("account"), account},
        {QStringLiteral("commission"), QString::number(commission, 'f', 2)},
        {QStringLiteral("slippage_bps"), QStringLiteral("2")},
        {QStringLiteral("spread_bps"), QStringLiteral("2")},
        {QStringLiteral("participation"), QStringLiteral("0.01")},
    };
    if (seed >= 0)
        payload.insert(QStringLiteral("seed"), seed);
    if (mode == QLatin1String("historical") && !symbol.isEmpty())
        payload.insert(QStringLiteral("symbol"), symbol);
    m_api.post(ApiEndpoints::simulatorRuns(), QJsonDocument(payload), [this, done](const ApiResponse& response) {
        m_creating = false;
        if (!response.ok()) {
            const QString message = response.actionableMessage();
            emit errorOccurred(message);
            if (done)
                done(false, message);
            return;
        }
        applyRun(response.object());
        emit bootstrapChanged();
        emit runChanged();
        fetchMarketForSelected();
        refreshDesk();
        Logger::info(QStringLiteral("simulator"), QStringLiteral("Paper account created."),
                     {{QStringLiteral("mode"), m_run.value(QStringLiteral("config")).toObject()
                                                    .value(QStringLiteral("mode"))
                                                    .toString()}});
        if (done)
            done(true, QString());
    }, QStringLiteral("sim-create"));
}

void SimulatorService::refreshMarket(const QString& symbol, const QString& interval)
{
    if (m_run.isEmpty())
        return;
    if (!symbol.isEmpty())
        m_selectedSymbol = symbol;
    if (!interval.isEmpty())
        m_selectedInterval = interval;
    fetchMarketForSelected();
}

void SimulatorService::fetchMarketForSelected()
{
    if (m_run.isEmpty() || m_selectedSymbol.isEmpty())
        return;
    const QJsonObject config = m_run.value(QStringLiteral("config")).toObject();
    const QString base = JsonUtil::stringOr(config.value(QStringLiteral("base_interval")),
                                            QStringLiteral("1m"));
    QString interval = m_selectedInterval;
    if (base == QLatin1String("1D"))
        interval = QStringLiteral("1D");
    const QString runId = JsonUtil::stringOr(m_run.value(QStringLiteral("id")));
    ++m_pendingRequests;
    m_api.get(ApiEndpoints::simulatorMarket(runId, m_selectedSymbol, interval, 1500),
              [this](const ApiResponse& response) {
                  --m_pendingRequests;
                  if (!response.ok()) {
                      emit errorOccurred(response.actionableMessage());
                      return;
                  }
                  m_market = response.object();
                  emit marketChanged();
                  fetchNews(m_selectedSymbol);
              },
              QStringLiteral("sim-market"));
}

void SimulatorService::refreshDesk()
{
    if (m_run.isEmpty())
        return;
    const QString runId = JsonUtil::stringOr(m_run.value(QStringLiteral("id")));
    m_api.get(ApiEndpoints::simulatorDesk(runId), [this](const ApiResponse& response) {
        if (!response.ok())
            return;
        m_desk = response.object();
        emit deskChanged();
    }, QStringLiteral("sim-desk"));
}

void SimulatorService::fetchNews(const QString& symbol)
{
    if (m_run.isEmpty())
        return;
    const QString runId = JsonUtil::stringOr(m_run.value(QStringLiteral("id")));
    m_api.get(ApiEndpoints::simulatorNews(runId, symbol),
              [this](const ApiResponse& response) {
                  if (!response.ok())
                      return;
                  m_news = response.object();
                  emit newsChanged();
              },
              QStringLiteral("sim-news"));
}

void SimulatorService::fetchNewsFeed(const QString& symbol, int limit,
                                     std::function<void(bool, const QJsonObject&, const QString&)> done)
{
    if (m_run.isEmpty()) {
        if (done)
            done(false, {}, QStringLiteral("No simulator run is open."));
        return;
    }
    const QString runId = JsonUtil::stringOr(m_run.value(QStringLiteral("id")));
    m_api.get(ApiEndpoints::simulatorNewsFeed(runId, symbol, limit),
              [done](const ApiResponse& response) {
                  if (!done)
                      return;
                  if (!response.ok()) {
                      done(false, {}, response.actionableMessage());
                      return;
                  }
                  done(true, response.object(), QString());
              },
              QStringLiteral("sim-newsroom"));
}

void SimulatorService::placeOrder(const QJsonObject& order,
                                  std::function<void(bool, const QString&)> done)
{
    QString error;
    if (!ensureRun(&error)) {
        emit orderRejected(error);
        if (done)
            done(false, error);
        return;
    }
    QJsonObject payload = order;
    payload.insert(QStringLiteral("id"), JsonUtil::uuid());
    payload.insert(QStringLiteral("version"), m_run.value(QStringLiteral("version")).toInt());
    if (!payload.contains(QStringLiteral("symbol")))
        payload.insert(QStringLiteral("symbol"), m_selectedSymbol);
    if (!payload.contains(QStringLiteral("tif")))
        payload.insert(QStringLiteral("tif"), QStringLiteral("GTC"));
    const QString runId = JsonUtil::stringOr(m_run.value(QStringLiteral("id")));
    m_api.post(ApiEndpoints::simulatorOrders(runId), QJsonDocument(payload),
               [this, done](const ApiResponse& response) {
                   if (!response.ok()) {
                       const QString message = response.actionableMessage();
                       emit orderRejected(message);
                       if (response.conflict())
                           bootstrap();
                       if (done)
                           done(false, message);
                       return;
                   }
                   applyRun(response.object());
                   emit runChanged();
                   emit notice(QStringLiteral("Order submitted."));
                   fetchMarketForSelected();
                   refreshDesk();
                   if (done)
                       done(true, QString());
               },
               QStringLiteral("sim-order"));
}

void SimulatorService::cancelOrder(const QString& orderId,
                                   std::function<void(bool, const QString&)> done)
{
    QString error;
    if (!ensureRun(&error)) {
        if (done)
            done(false, error);
        return;
    }
    const QString runId = JsonUtil::stringOr(m_run.value(QStringLiteral("id")));
    const QJsonObject payload{{QStringLiteral("id"), JsonUtil::uuid()},
                              {QStringLiteral("version"), m_run.value(QStringLiteral("version")).toInt()}};
    m_api.post(ApiEndpoints::simulatorOrder(runId, orderId) + QStringLiteral("/cancel"),
               QJsonDocument(payload), [this, done](const ApiResponse& response) {
                   if (!response.ok()) {
                       const QString message = response.actionableMessage();
                       emit errorOccurred(message);
                       if (done)
                           done(false, message);
                       return;
                   }
                   applyRun(response.object());
                   emit runChanged();
                   if (done)
                       done(true, QString());
               }, QStringLiteral("sim-cancel"));
}

void SimulatorService::amendOrder(const QString& orderId, const QJsonObject& changes,
                                  std::function<void(bool, const QString&)> done)
{
    QString error;
    if (!ensureRun(&error)) {
        if (done)
            done(false, error);
        return;
    }
    const QString runId = JsonUtil::stringOr(m_run.value(QStringLiteral("id")));
    QJsonObject payload = changes;
    payload.insert(QStringLiteral("id"), JsonUtil::uuid());
    payload.insert(QStringLiteral("version"), m_run.value(QStringLiteral("version")).toInt());
    m_api.post(ApiEndpoints::simulatorOrder(runId, orderId) + QStringLiteral("/amend"),
               QJsonDocument(payload), [this, done](const ApiResponse& response) {
                   if (!response.ok()) {
                       const QString message = response.actionableMessage();
                       emit errorOccurred(message);
                       if (done)
                           done(false, message);
                       return;
                   }
                   applyRun(response.object());
                   emit runChanged();
                   if (done)
                       done(true, QString());
               }, QStringLiteral("sim-amend"));
}

void SimulatorService::journal(const QString& orderId, const QString& note,
                               std::function<void(bool, const QString&)> done)
{
    QString error;
    if (!ensureRun(&error)) {
        if (done)
            done(false, error);
        return;
    }
    const QString runId = JsonUtil::stringOr(m_run.value(QStringLiteral("id")));
    const QJsonObject payload{{QStringLiteral("id"), JsonUtil::uuid()},
                              {QStringLiteral("version"), m_run.value(QStringLiteral("version")).toInt()},
                              {QStringLiteral("note"), note.left(2000)}};
    m_api.put(ApiEndpoints::simulatorJournal(runId, orderId), QJsonDocument(payload),
              [this, done](const ApiResponse& response) {
                  if (!response.ok()) {
                      const QString message = response.actionableMessage();
                      emit errorOccurred(message);
                      if (done)
                          done(false, message);
                      return;
                  }
                  applyRun(response.object());
                  emit runChanged();
                  if (done)
                      done(true, QString());
              }, QStringLiteral("sim-journal"));
}

void SimulatorService::advance(int steps, const QStringList& stopOn,
                               std::function<void(bool, const QString&)> done)
{
    QString error;
    if (!ensureRun(&error)) {
        if (done)
            done(false, error);
        return;
    }
    QJsonArray stops;
    for (const QString& stop : stopOn)
        stops.append(stop);
    const QJsonObject payload{
        {QStringLiteral("id"), JsonUtil::uuid()},
        {QStringLiteral("version"), m_run.value(QStringLiteral("version")).toInt()},
        {QStringLiteral("steps"), qBound(1, steps, 1950)},
        {QStringLiteral("stop_on"), stops},
    };
    const QString runId = JsonUtil::stringOr(m_run.value(QStringLiteral("id")));
    m_api.post(ApiEndpoints::simulatorAdvance(runId), QJsonDocument(payload),
               [this, done](const ApiResponse& response) {
                   if (!response.ok()) {
                       const QString message = response.actionableMessage();
                       emit errorOccurred(message);
                       if (response.conflict())
                           bootstrap();
                       if (done)
                           done(false, message);
                       return;
                   }
                   applyRun(response.object());
                   emit runChanged();
                   const QJsonObject interrupted =
                       m_run.value(QStringLiteral("interrupted")).toObject();
                   if (!interrupted.isEmpty()) {
                       emit notice(QStringLiteral("The clock stopped: %1. Record your decision.")
                                       .arg(JsonUtil::stringOr(interrupted.value(QStringLiteral("reason")))));
                   }
                   fetchMarketForSelected();
                   refreshDesk();
                   if (done)
                       done(true, QString());
               }, QStringLiteral("sim-advance"));
}

void SimulatorService::submitDecision(const QString& choice, const QString& note,
                                      std::function<void(bool, const QString&)> done)
{
    QString error;
    if (!ensureRun(&error)) {
        if (done)
            done(false, error);
        return;
    }
    const QJsonObject payload{
        {QStringLiteral("id"), JsonUtil::uuid()},
        {QStringLiteral("version"), m_run.value(QStringLiteral("version")).toInt()},
        {QStringLiteral("choice"), choice},
        {QStringLiteral("note"), note.left(2000)},
    };
    const QString runId = JsonUtil::stringOr(m_run.value(QStringLiteral("id")));
    m_api.post(ApiEndpoints::simulatorDecision(runId), QJsonDocument(payload),
               [this, done](const ApiResponse& response) {
                   if (!response.ok()) {
                       const QString message = response.actionableMessage();
                       emit errorOccurred(message);
                       if (done)
                           done(false, message);
                       return;
                   }
                   applyRun(response.object());
                   emit runChanged();
                   if (done)
                       done(true, QString());
               }, QStringLiteral("sim-decision"));
}

QJsonObject SimulatorService::run() const { return m_run; }
QJsonObject SimulatorService::bootstrapInfo() const { return m_bootstrap; }
QJsonObject SimulatorService::market() const { return m_market; }
QJsonObject SimulatorService::desk() const { return m_desk; }
QJsonObject SimulatorService::news() const { return m_news; }

QString SimulatorService::selectedSymbol() const
{
    return m_selectedSymbol;
}

void SimulatorService::setSelectedSymbol(const QString& symbol)
{
    if (symbol.isEmpty() || symbol == m_selectedSymbol)
        return;
    m_selectedSymbol = symbol;
    fetchMarketForSelected();
}

bool SimulatorService::loading() const
{
    return m_loading || m_pendingRequests > 0;
}

bool SimulatorService::hasRun() const
{
    return !m_run.isEmpty();
}

QStringList SimulatorService::symbols() const
{
    QStringList result;
    for (const QJsonValue& value : m_run.value(QStringLiteral("quotes")).toArray())
        result.append(JsonUtil::stringOr(value.toObject().value(QStringLiteral("symbol"))));
    if (result.isEmpty()) {
        for (const QJsonValue& value : m_bootstrap.value(QStringLiteral("symbols")).toArray())
            result.append(JsonUtil::stringOr(value.toObject().value(QStringLiteral("symbol"))));
    }
    return result;
}

QString SimulatorService::baseInterval() const
{
    return JsonUtil::stringOr(m_run.value(QStringLiteral("config")).toObject()
                                  .value(QStringLiteral("base_interval")),
                              QStringLiteral("1m"));
}

void SimulatorService::checkOfflineSeries()
{
    // Offline chart data is generated by the engine on demand in the page.
    emit offlineSeriesChanged();
}

void SimulatorService::applyRun(const QJsonObject& run)
{
    if (run.isEmpty())
        return;
    m_run = run;
    emit runChanged();
}

bool SimulatorService::ensureRun(QString* error) const
{
    if (m_run.isEmpty() || JsonUtil::stringOr(m_run.value(QStringLiteral("id"))).isEmpty()) {
        if (error)
            *error = QStringLiteral("Create a paper account before trading.");
        return false;
    }
    return true;
}

QJsonObject SimulatorService::mutationPayload() const
{
    return {{QStringLiteral("id"), JsonUtil::uuid()},
            {QStringLiteral("version"), m_run.value(QStringLiteral("version")).toInt()}};
}

} // namespace quanta::desktop