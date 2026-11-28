#pragma once

#include <QJsonArray>
#include <QJsonObject>
#include <QObject>
#include <QSet>
#include <QString>
#include <functional>

class QTimer;

namespace quanta::desktop {

class ApiClient;
class OfflineStore;

class ResearchService : public QObject
{
    Q_OBJECT
public:
    explicit ResearchService(ApiClient& api, OfflineStore& offline, QObject* parent = nullptr);

    void initialize();
    void refreshOptions();
    void refreshExperiments();
    void refreshLocal();

    QJsonObject options() const;
    QJsonArray experiments() const;
    QJsonArray localExperiments() const;
    bool loading() const;
    bool hasActiveRuns() const;
    QJsonObject defaultSpec() const;

    void createExperiment(const QString& title, const QString& hypothesis, const QJsonObject& spec,
                          bool run,
                          std::function<void(bool, const QJsonObject&, const QString&)> done);
    void fetchExperiment(const QString& id,
                         std::function<void(bool, const QJsonObject&, const QString&)> done);
    void startRun(const QString& id, std::function<void(bool, const QString&)> done);
    void rerun(const QString& runId, std::function<void(bool, const QString&)> done);
    void removeExperiment(const QString& id, std::function<void(bool, const QString&)> done);
    void downloadReport(const QString& id, const QString& format, const QString& destination,
                        std::function<void(bool, const QString&)> done);

    QString saveLocalExperiment(const QJsonObject& experiment);
    void removeLocalExperiment(const QString& id);

signals:
    void experimentsChanged();
    void optionsChanged();
    void localExperimentsChanged();
    void loadingChanged(bool loading);
    void activeRunsChanged(bool active);
    void runCompleted(const QJsonObject& experiment);
    void errorOccurred(const QString& message);
    void notice(const QString& message);

private:
    void loadCached();
    void setLoading(bool loading);
    void schedulePolling();
    void pollActive();

    ApiClient& m_api;
    OfflineStore& m_offline;
    QJsonObject m_options;
    QJsonArray m_experiments;
    QJsonArray m_localExperiments;
    QSet<QString> m_activeIds;
    QTimer* m_pollTimer = nullptr;
    bool m_loading = false;
    bool m_optionsLoaded = false;
};

} // namespace quanta::desktop