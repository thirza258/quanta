#include "labs/LabsService.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"

#include <QUrl>

#include <utility>

namespace quanta::desktop::labs {

namespace {

/// An id as one path segment: it cannot add segments or a query.
QString segment(const QString& id)
{
    return QString::fromLatin1(QUrl::toPercentEncoding(id));
}

} // namespace

LabStatus LabStatus::fromResponse(const ApiResponse& response, bool expectsJson)
{
    if (response.status == 0) {
        return {LoadState::Offline,
                QStringLiteral("The Quanta server could not be reached. Check the connection and the server address "
                               "in Settings, then retry.")};
    }
    if (response.status == 401) {
        return {LoadState::SignIn,
                QStringLiteral("Sign in to see your lab objects. Your session has expired or this window is "
                               "signed out.")};
    }
    if (response.status == 404) {
        const QString detail = response.detail();
        return {LoadState::NotFound,
                detail.isEmpty() ? QStringLiteral("Not found: it may have been deleted on the web.") : detail};
    }
    if (!response.ok())
        return {LoadState::Error, response.actionableMessage()};
    if (expectsJson && response.json.isNull()) {
        return {LoadState::Error,
                QStringLiteral("The server's answer could not be read. Check the server address in Settings.")};
    }
    return {LoadState::Ready, {}};
}

LabsService::LabsService(ApiClient& api, QObject* parent)
    : QObject(parent)
    , m_transport([&api](const ApiRequest& request, Handler handler) { api.request(request, std::move(handler)); })
{
}

LabsService::LabsService(Transport transport, QObject* parent)
    : QObject(parent)
    , m_transport(std::move(transport))
{
}

template <typename T>
void LabsService::fetchList(const QString& path, const QString& tag,
                            std::function<QVector<T>(const QJsonDocument&)> parse, Done<QVector<T>> done)
{
    m_transport(ApiRequest::get(path, tag), [parse = std::move(parse), done = std::move(done)](const ApiResponse& response) {
        LabStatus status = LabStatus::fromResponse(response);
        if (!status.ok()) {
            done({}, status);
            return;
        }
        if (!response.json.isArray() && !response.json.isObject()) {
            done({}, {LoadState::Error, QStringLiteral("The server sent an unexpected answer.")});
            return;
        }
        const QVector<T> items = parse(response.json);
        if (items.isEmpty())
            status.state = LoadState::Empty;
        done(items, status);
    });
}

template <typename T>
void LabsService::fetchObject(const QString& path, const QString& tag, std::function<T(const QJsonObject&)> parse,
                              Done<T> done)
{
    m_transport(ApiRequest::get(path, tag), [parse = std::move(parse), done = std::move(done)](const ApiResponse& response) {
        const LabStatus status = LabStatus::fromResponse(response);
        if (!status.ok()) {
            done(T{}, status);
            return;
        }
        if (!response.json.isObject()) {
            done(T{}, {LoadState::Error, QStringLiteral("The server sent an unexpected answer.")});
            return;
        }
        done(parse(response.json.object()), status);
    });
}

// ---------------------------------------------------------------- research

void LabsService::experiments(Done<QVector<ExperimentSummary>> done)
{
    fetchList<ExperimentSummary>(ApiEndpoints::experiments(), QStringLiteral("labs.experiments"), parseExperimentList,
                                 std::move(done));
}

void LabsService::experiment(const QString& id, Done<ExperimentDetail> done)
{
    fetchObject<ExperimentDetail>(ApiEndpoints::experiment(segment(id)), QStringLiteral("labs.experiment"),
                                  parseExperimentDetail, std::move(done));
}

void LabsService::run(const QString& id, Done<RunDetail> done)
{
    fetchObject<RunDetail>(ApiEndpoints::researchRun(segment(id)), QStringLiteral("labs.run"), parseRunDetail,
                           std::move(done));
}

void LabsService::studyTrials(const QString& runId, Done<StudyTrials> done)
{
    fetchObject<StudyTrials>(ApiEndpoints::researchStudyTrials(segment(runId)), QStringLiteral("labs.trials"),
                             parseStudyTrials, std::move(done));
}

// ---------------------------------------------------------------- model registry

void LabsService::models(Done<QVector<ModelSummary>> done)
{
    fetchList<ModelSummary>(ApiEndpoints::researchModels(), QStringLiteral("labs.models"), parseModelList,
                            std::move(done));
}

void LabsService::model(const QString& id, Done<ModelDetail> done)
{
    fetchObject<ModelDetail>(ApiEndpoints::researchModel(segment(id)), QStringLiteral("labs.model"), parseModelDetail,
                             std::move(done));
}

// ---------------------------------------------------------------- data lab

void LabsService::datasets(Done<QVector<DatasetSummary>> done)
{
    fetchList<DatasetSummary>(ApiEndpoints::dataDatasets(), QStringLiteral("labs.datasets"), parseDatasetList,
                              std::move(done));
}

void LabsService::dataset(const QString& id, Done<DatasetDetail> done)
{
    fetchObject<DatasetDetail>(ApiEndpoints::dataDataset(segment(id)), QStringLiteral("labs.dataset"),
                               parseDatasetDetail, std::move(done));
}

void LabsService::datasetQuality(const QString& id, Done<QVector<QualityResult>> done)
{
    fetchList<QualityResult>(ApiEndpoints::dataQuality(segment(id)), QStringLiteral("labs.quality"),
                             parseQualityResults, std::move(done));
}

void LabsService::securities(const QString& datasetId, Done<QVector<Security>> done)
{
    fetchList<Security>(ApiEndpoints::dataSecurities(segment(datasetId)), QStringLiteral("labs.securities"),
                        parseSecurities, std::move(done));
}

void LabsService::series(const QString& datasetId, const QString& securityId, Done<SecuritySeries> done)
{
    fetchObject<SecuritySeries>(ApiEndpoints::dataSeries(segment(datasetId), segment(securityId)),
                                QStringLiteral("labs.series"), parseSeries, std::move(done));
}

// ---------------------------------------------------------------- risk lab

void LabsService::riskReports(Done<QVector<RiskReportSummary>> done)
{
    fetchList<RiskReportSummary>(ApiEndpoints::riskReports(), QStringLiteral("labs.riskReports"),
                                 parseRiskReportList, std::move(done));
}

void LabsService::riskPortfolios(Done<QVector<RiskPortfolio>> done)
{
    fetchList<RiskPortfolio>(ApiEndpoints::riskPortfolios(), QStringLiteral("labs.riskPortfolios"),
                             parseRiskPortfolios, std::move(done));
}

void LabsService::riskReport(const QString& id, Done<RiskReportDetail> done)
{
    fetchObject<RiskReportDetail>(ApiEndpoints::riskReport(segment(id)), QStringLiteral("labs.riskReport"),
                                  parseRiskReport, std::move(done));
}

// ---------------------------------------------------------------- market simulator

void LabsService::marketSimulations(Done<QVector<MarketSummary>> done)
{
    fetchList<MarketSummary>(ApiEndpoints::marketSimulations(), QStringLiteral("labs.markets"), parseMarketList,
                             std::move(done));
}

void LabsService::marketSimulation(const QString& id, Done<MarketDetail> done)
{
    fetchObject<MarketDetail>(ApiEndpoints::marketSimulation(segment(id)), QStringLiteral("labs.market"),
                              parseMarketDetail, std::move(done));
}

void LabsService::marketAnalytics(const QString& id, Done<MarketAnalytics> done)
{
    fetchObject<MarketAnalytics>(ApiEndpoints::marketAnalytics(segment(id)), QStringLiteral("labs.marketAnalytics"),
                                 parseMarketAnalytics, std::move(done));
}

void LabsService::marketTape(const QString& id, qint64 offset, int limit, Done<TapePage> done)
{
    fetchObject<TapePage>(ApiEndpoints::marketTape(segment(id), qMax<qint64>(0, offset), qBound(1, limit, 1000)),
                          QStringLiteral("labs.marketTape"), parseTape, std::move(done));
}

} // namespace quanta::desktop::labs
