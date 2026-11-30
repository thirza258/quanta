#pragma once

#include <QJsonObject>
#include <QObject>
#include <QString>
#include <QStringList>
#include <functional>

namespace quanta::desktop {

class ApiClient;
class Settings;

class SimulatorService : public QObject
{
    Q_OBJECT
public:
    explicit SimulatorService(ApiClient& api, Settings& settings, QObject* parent = nullptr);

    void bootstrap();
    void createRun(const QString& mode, const QString& account, qint64 seed, const QString& symbol,
                   double commission, std::function<void(bool, const QString&)> done = {});
    void refreshMarket(const QString& symbol = {}, const QString& interval = {});
    void refreshDesk();
    void fetchNews(const QString& symbol = {});
    /// A news read that returns to the caller and leaves the shared feed alone,
    /// so a second view of the newsroom cannot overwrite the trading desk's.
    void fetchNewsFeed(const QString& symbol, int limit,
                       std::function<void(bool, const QJsonObject&, const QString&)> done);
    void placeOrder(const QJsonObject& order, std::function<void(bool, const QString&)> done = {});
    void cancelOrder(const QString& orderId, std::function<void(bool, const QString&)> done = {});
    void amendOrder(const QString& orderId, const QJsonObject& changes,
                    std::function<void(bool, const QString&)> done = {});
    void journal(const QString& orderId, const QString& note,
                 std::function<void(bool, const QString&)> done = {});
    void advance(int steps, const QStringList& stopOn = {},
                 std::function<void(bool, const QString&)> done = {});
    void submitDecision(const QString& choice, const QString& note,
                        std::function<void(bool, const QString&)> done = {});

    QJsonObject run() const;
    QJsonObject bootstrapInfo() const;
    QJsonObject market() const;
    QJsonObject desk() const;
    QJsonObject news() const;
    QString selectedSymbol() const;
    void setSelectedSymbol(const QString& symbol);
    bool loading() const;
    bool hasRun() const;
    QStringList symbols() const;
    QString baseInterval() const;

    void checkOfflineSeries();

signals:
    void runChanged();
    void bootstrapChanged();
    void marketChanged();
    void deskChanged();
    void newsChanged();
    void loadingChanged(bool loading);
    void errorOccurred(const QString& message);
    void notice(const QString& message);
    void orderRejected(const QString& message);
    void offlineSeriesChanged();

private:
    void applyRun(const QJsonObject& run);
    void fetchMarketForSelected();
    bool ensureRun(QString* error) const;
    QJsonObject mutationPayload() const;

    ApiClient& m_api;
    Settings& m_settings;
    QJsonObject m_bootstrap;
    QJsonObject m_run;
    QJsonObject m_market;
    QJsonObject m_desk;
    QJsonObject m_news;
    QString m_selectedSymbol;
    QString m_selectedInterval;
    bool m_loading = false;
    bool m_creating = false;
    int m_pendingRequests = 0;
};

} // namespace quanta::desktop