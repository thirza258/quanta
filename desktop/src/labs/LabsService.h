#pragma once

// Fetches the labs' research objects for the desktop's read-only views.
//
// The service is read-only by construction: it has fetch methods only, and
// every request it makes is a GET. Creating, editing, running and deleting
// stay on the web.

#include "api/ApiRequest.h"
#include "api/ApiResponse.h"
#include "labs/LabsModels.h"

#include <QObject>
#include <QString>

#include <functional>

namespace quanta::desktop {

class ApiClient;

namespace labs {

enum class LoadState {
    Ready,    // the object or a non-empty list
    Empty,    // a list with nothing in it
    SignIn,   // 401: the session expired or the account is signed out
    NotFound, // 404: deleted, or another owner's
    Offline,  // no response: network down, server unreachable or timed out
    Error,    // any other failure, including a body that is not JSON
};

struct LabStatus
{
    LoadState state = LoadState::Ready;
    QString message;

    bool ok() const { return state == LoadState::Ready || state == LoadState::Empty; }

    /// The state of a response, before its body is parsed. `expectsJson` refuses a
    /// 2xx body that is not JSON.
    static LabStatus fromResponse(const ApiResponse& response, bool expectsJson = true);
};

class LabsService : public QObject
{
    Q_OBJECT
public:
    using Handler = std::function<void(const ApiResponse&)>;
    using Transport = std::function<void(const ApiRequest&, Handler)>;
    template <typename T>
    using Done = std::function<void(const T&, const LabStatus&)>;

    explicit LabsService(ApiClient& api, QObject* parent = nullptr);
    /// For tests: answer requests without a network.
    explicit LabsService(Transport transport, QObject* parent = nullptr);

    void experiments(Done<QVector<ExperimentSummary>> done);
    void experiment(const QString& id, Done<ExperimentDetail> done);
    void run(const QString& id, Done<RunDetail> done);
    void studyTrials(const QString& runId, Done<StudyTrials> done);

    void models(Done<QVector<ModelSummary>> done);
    void model(const QString& id, Done<ModelDetail> done);

    void datasets(Done<QVector<DatasetSummary>> done);
    void dataset(const QString& id, Done<DatasetDetail> done);
    void datasetQuality(const QString& id, Done<QVector<QualityResult>> done);
    void securities(const QString& datasetId, Done<QVector<Security>> done);
    void series(const QString& datasetId, const QString& securityId, Done<SecuritySeries> done);

    void riskReports(Done<QVector<RiskReportSummary>> done);
    void riskPortfolios(Done<QVector<RiskPortfolio>> done);
    void riskReport(const QString& id, Done<RiskReportDetail> done);

    void marketSimulations(Done<QVector<MarketSummary>> done);
    void marketSimulation(const QString& id, Done<MarketDetail> done);
    void marketAnalytics(const QString& id, Done<MarketAnalytics> done);
    void marketTape(const QString& id, qint64 offset, int limit, Done<TapePage> done);

    static constexpr int TapePageSize = 200;

private:
    template <typename T>
    void fetchList(const QString& path, const QString& tag,
                   std::function<QVector<T>(const QJsonDocument&)> parse, Done<QVector<T>> done);
    template <typename T>
    void fetchObject(const QString& path, const QString& tag,
                     std::function<T(const QJsonObject&)> parse, Done<T> done);

    Transport m_transport;
};

} // namespace labs
} // namespace quanta::desktop
