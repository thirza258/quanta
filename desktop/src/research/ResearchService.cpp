#include "research/ResearchService.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "workspace/OfflineStore.h"

#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QJsonDocument>
#include <QSaveFile>
#include <QTimer>

namespace quanta::desktop {

ResearchService::ResearchService(ApiClient& api, OfflineStore& offline, QObject* parent)
    : QObject(parent)
    , m_api(api)
    , m_offline(offline)
{
    m_pollTimer = new QTimer(this);
    m_pollTimer->setInterval(2500);
    connect(m_pollTimer, &QTimer::timeout, this, &ResearchService::pollActive);
}

void ResearchService::initialize()
{
    loadCached();
    refreshOptions();
    refreshExperiments();
    refreshLocal();
}

void ResearchService::loadCached()
{
    const QString cachedOptions = m_offline.meta(QStringLiteral("research_options"));
    if (!cachedOptions.isEmpty()) {
        bool ok = false;
        const QJsonDocument document = JsonUtil::parse(cachedOptions, &ok);
        if (ok && document.isObject()) {
            m_options = document.object();
            m_optionsLoaded = true;
            emit optionsChanged();
        }
    }
    const QString cachedExperiments = m_offline.meta(QStringLiteral("research_experiments"));
    if (!cachedExperiments.isEmpty()) {
        bool ok = false;
        const QJsonDocument document = JsonUtil::parse(cachedExperiments, &ok);
        if (ok && document.isArray()) {
            m_experiments = document.array();
            emit experimentsChanged();
        }
    }
}

void ResearchService::refreshOptions()
{
    m_api.get(ApiEndpoints::researchOptions(), [this](const ApiResponse& response) {
        if (!response.ok())
            return;
        m_options = response.object();
        m_optionsLoaded = true;
        m_offline.setMeta(QStringLiteral("research_options"),
                          QString::fromUtf8(JsonUtil::compact(QJsonDocument(m_options))));
        emit optionsChanged();
    }, QStringLiteral("research-options"));
}

void ResearchService::refreshExperiments()
{
    if (m_loading)
        return;
    setLoading(true);
    m_api.get(ApiEndpoints::experiments(), [this](const ApiResponse& response) {
        setLoading(false);
        if (!response.ok()) {
            if (m_experiments.isEmpty())
                emit errorOccurred(response.actionableMessage());
            return;
        }
        const QJsonArray next =
            response.object().value(QStringLiteral("experiments")).toArray();
        const QSet<QString> previousActive = m_activeIds;
        QSet<QString> active;
        QSet<QString> current;
        for (const QJsonValue& value : next) {
            const QJsonObject experiment = value.toObject();
            const QString id = JsonUtil::stringOr(experiment.value(QStringLiteral("id")));
            current.insert(id);
            if (experiment.value(QStringLiteral("active")).toBool()
                || experiment.value(QStringLiteral("status")).toString() == QLatin1String("running")
                || experiment.value(QStringLiteral("status")).toString() == QLatin1String("queued"))
                active.insert(id);
        }
        if (m_activeIds != active) {
            m_activeIds = active;
            emit activeRunsChanged(!active.isEmpty());
        }
        m_experiments = next;
        m_offline.setMeta(QStringLiteral("research_experiments"),
                          QString::fromUtf8(JsonUtil::compact(QJsonDocument(m_experiments))));
        emit experimentsChanged();
        for (const QString& id : previousActive) {
            if (active.contains(id))
                continue;
            for (const QJsonValue& value : next) {
                const QJsonObject experiment = value.toObject();
                if (JsonUtil::stringOr(experiment.value(QStringLiteral("id"))) == id) {
                    emit runCompleted(experiment);
                    break;
                }
            }
        }
        schedulePolling();
    }, QStringLiteral("research-experiments"));
}

void ResearchService::refreshLocal()
{
    m_localExperiments = m_offline.localExperiments();
    emit localExperimentsChanged();
}

QJsonObject ResearchService::options() const { return m_options; }
QJsonArray ResearchService::experiments() const { return m_experiments; }
QJsonArray ResearchService::localExperiments() const { return m_localExperiments; }
bool ResearchService::loading() const { return m_loading; }
bool ResearchService::hasActiveRuns() const { return !m_activeIds.isEmpty(); }

QJsonObject ResearchService::defaultSpec() const
{
    const QJsonObject defaults = m_options.value(QStringLiteral("defaults")).toObject();
    if (!defaults.isEmpty())
        return defaults;

    QJsonObject params{
        {QStringLiteral("model"), QStringLiteral("gbm")},
        {QStringLiteral("scenario"), QStringLiteral("custom")},
        {QStringLiteral("mu"), 0.08},
        {QStringLiteral("sigma"), 0.2},
        {QStringLiteral("years"), 3},
        {QStringLiteral("seed"), 42},
        {QStringLiteral("window"), 50},
        {QStringLiteral("jump_frequency"), 1},
        {QStringLiteral("kappa"), 2},
        {QStringLiteral("theta"), 0.04},
        {QStringLiteral("xi"), 0.3},
        {QStringLiteral("rho"), -0.7},
    };
    QJsonObject dataset{
        {QStringLiteral("kind"), QStringLiteral("synthetic")},
        {QStringLiteral("params"), params},
    };
    QJsonArray parameters;
    parameters.append(QJsonObject{{QStringLiteral("name"), QStringLiteral("fast")},
                                  {QStringLiteral("values"), QJsonArray{10, 20, 30, 50}}});
    parameters.append(QJsonObject{{QStringLiteral("name"), QStringLiteral("slow")},
                                  {QStringLiteral("values"), QJsonArray{100, 150, 200}}});
    QJsonObject strategy{
        {QStringLiteral("name"), QStringLiteral("Trend rule")},
        {QStringLiteral("code"),
         QStringLiteral("def strategy(data, params):\n"
                        "    fast = sma(data[\"close\"], params[\"fast\"])\n"
                        "    slow = sma(data[\"close\"], params[\"slow\"])\n"
                        "    return fast > slow\n")},
        {QStringLiteral("parameters"), parameters},
        {QStringLiteral("base"),
         QJsonObject{{QStringLiteral("fast"), 20}, {QStringLiteral("slow"), 150}}},
    };
    return {
        {QStringLiteral("dataset"), dataset},
        {QStringLiteral("strategy"), strategy},
        {QStringLiteral("costs"),
         QJsonObject{{QStringLiteral("capital"), 100000},
                     {QStringLiteral("commission_bps"), 5},
                     {QStringLiteral("slippage_bps"), 3}}},
        {QStringLiteral("validation"),
         QJsonObject{{QStringLiteral("split"), 0.7},
                     {QStringLiteral("walk_forward"), true},
                     {QStringLiteral("train_bars"), 252},
                     {QStringLiteral("test_bars"), 126},
                     {QStringLiteral("anchored"), false},
                     {QStringLiteral("permutations"), 200},
                     {QStringLiteral("seed_paths"), 5}}},
    };
}

void ResearchService::createExperiment(const QString& title, const QString& hypothesis,
                                       const QJsonObject& spec, bool run,
                                       std::function<void(bool, const QJsonObject&, const QString&)> done)
{
    const QJsonObject payload{{QStringLiteral("title"), title},
                              {QStringLiteral("hypothesis"), hypothesis},
                              {QStringLiteral("spec"), spec},
                              {QStringLiteral("run"), run}};
    m_api.post(ApiEndpoints::experiments(), QJsonDocument(payload), [this, done](const ApiResponse& response) {
        if (!response.ok()) {
            if (done)
                done(false, {}, response.actionableMessage());
            return;
        }
        refreshExperiments();
        if (done)
            done(true, response.object(), QString());
    }, QStringLiteral("research-create"));
}

void ResearchService::fetchExperiment(const QString& id,
                                      std::function<void(bool, const QJsonObject&, const QString&)> done)
{
    m_api.get(ApiEndpoints::experiment(id), [done](const ApiResponse& response) {
        if (!response.ok()) {
            if (done)
                done(false, {}, response.actionableMessage());
            return;
        }
        if (done)
            done(true, response.object(), QString());
    }, QStringLiteral("research-detail"));
}

void ResearchService::startRun(const QString& id, std::function<void(bool, const QString&)> done)
{
    m_api.post(ApiEndpoints::experimentRuns(id), QJsonDocument(QJsonObject()),
               [this, done](const ApiResponse& response) {
                   if (!response.ok()) {
                       if (done)
                           done(false, response.actionableMessage());
                       return;
                   }
                   refreshExperiments();
                   if (done)
                       done(true, QString());
               },
               QStringLiteral("research-run"));
}

void ResearchService::rerun(const QString& runId, std::function<void(bool, const QString&)> done)
{
    m_api.post(ApiEndpoints::rerun(runId), QJsonDocument(QJsonObject()),
               [this, done](const ApiResponse& response) {
                   if (!response.ok()) {
                       if (done)
                           done(false, response.actionableMessage());
                       return;
                   }
                   refreshExperiments();
                   if (done)
                       done(true, QString());
               },
               QStringLiteral("research-rerun"));
}

void ResearchService::removeExperiment(const QString& id,
                                       std::function<void(bool, const QString&)> done)
{
    m_api.remove(ApiEndpoints::experiment(id), [this, done](const ApiResponse& response) {
        if (!response.ok()) {
            if (done)
                done(false, response.actionableMessage());
            return;
        }
        refreshExperiments();
        if (done)
            done(true, QString());
    }, QStringLiteral("research-delete"));
}

void ResearchService::downloadReport(const QString& id, const QString& format,
                                     const QString& destination,
                                     std::function<void(bool, const QString&)> done)
{
    m_api.get(ApiEndpoints::report(id, format), [destination, done](const ApiResponse& response) {
        if (!response.ok() || response.raw.isEmpty()) {
            if (done)
                done(false, response.actionableMessage());
            return;
        }
        QSaveFile file(destination);
        if (!file.open(QIODevice::WriteOnly) || file.write(response.raw) != response.raw.size()
            || !file.commit()) {
            if (done)
                done(false, QStringLiteral("Unable to save the report."));
            return;
        }
        if (done)
            done(true, destination);
    }, QStringLiteral("research-report"));
}

QString ResearchService::saveLocalExperiment(const QJsonObject& experiment)
{
    QJsonObject stored = experiment;
    if (JsonUtil::stringOr(stored.value(QStringLiteral("id"))).isEmpty())
        stored.insert(QStringLiteral("id"), JsonUtil::uuid());
    stored.insert(QStringLiteral("kind"), QStringLiteral("local"));
    stored.insert(QStringLiteral("updated_at"), JsonUtil::nowIso());
    if (!stored.contains(QStringLiteral("created_at")))
        stored.insert(QStringLiteral("created_at"), JsonUtil::nowIso());
    m_offline.saveLocalExperiment(stored);
    refreshLocal();
    return JsonUtil::stringOr(stored.value(QStringLiteral("id")));
}

void ResearchService::removeLocalExperiment(const QString& id)
{
    m_offline.removeLocalExperiment(id);
    refreshLocal();
}

void ResearchService::setLoading(bool loading)
{
    if (m_loading == loading)
        return;
    m_loading = loading;
    emit loadingChanged(loading);
}

void ResearchService::schedulePolling()
{
    if (m_activeIds.isEmpty()) {
        m_pollTimer->stop();
        return;
    }
    if (!m_pollTimer->isActive())
        m_pollTimer->start();
}

void ResearchService::pollActive()
{
    if (!m_activeIds.isEmpty())
        refreshExperiments();
}

} // namespace quanta::desktop