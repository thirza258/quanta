#pragma once

// Read-only views of the labs' research objects (PRD §11.3, §15; milestone M13).
//
// Each struct holds what the desktop shows of one API response, and each parse
// function reads only the keys it knows. Unknown keys are ignored and missing
// ones keep their defaults, so the server can add fields without breaking the
// client. Nothing here talks to the network: LabsService fetches, these parse.

#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QMap>
#include <QPair>
#include <QString>
#include <QStringList>
#include <QVector>

#include <optional>

namespace quanta::desktop::labs {

/// Finite numeric metrics by key. A key that is absent was not reported (or was null).
using Metrics = QMap<QString, double>;

/// How a data source labels itself: the `synthetic`, `label` and `origin` fields.
struct DataLabel
{
    bool hasSynthetic = false; // the response carried a `synthetic` flag
    bool synthetic = false;
    QString label;
    QString origin;
};

struct SampleWindow
{
    QString start;
    QString end;
    int bars = 0;
};

// ---------------------------------------------------------------- research

struct ExperimentSummary
{
    QString id;
    int number = 0;
    QString title;
    QString strategy;
    QString dataset;
    QString status;
    QString risk;
    Metrics metrics; // full-period backtest of the current run's base configuration
    int runCount = 0;
    bool active = false;
    QString createdAt;
    QString updatedAt;
};

struct RunSummary
{
    QString id;
    QString experimentId;
    int number = 0;
    QString kind; // run, rerun, reproduce or study
    QString rerunOf;
    QString status;
    QString stage;
    QString error;
    QString createdAt;
    QString startedAt;
    QString finishedAt;
    qint64 durationMs = -1;
    int progressDone = 0;
    int progressTotal = -1;
    QString risk;
    std::optional<bool> valid;
    int configurations = 0;
    Metrics metrics;
    QString strategyName;
    int strategyVersion = 0;
};

struct DatasetProvenance
{
    QString kind; // synthetic, historical or universe_snapshot
    QString key;
    QString label;
    QString source;
    QString versionId;
    int version = 0;
    QString versionSha256;
    QString sha256;
    int bars = 0;
    QString start;
    QString end;
    bool pinned = false;
    bool hasSynthetic = false;
    bool synthetic = false;
};

struct RunProvenance
{
    bool present = false;
    QString quantaVersion;
    QString engineName;
    QString engineVersion;
    QString engineSha256;
    QString environmentSha256;
    QString runtime;
    QString gitCommit;
    QString codeRevisionSource;
    QString configSha256;
    QString resultSha256;
    DatasetProvenance dataset;
    QString strategyName;
    int strategyVersion = 0;
    QString strategySha256;
    qint64 datasetSeed = -1;
    int configurations = 0;
    int priorTrials = 0;
};

struct WalkForwardFold
{
    int fold = 0;
    SampleWindow train;
    SampleWindow test;
    QString params;
    std::optional<double> inSampleSharpe;
    std::optional<double> outOfSampleSharpe;
    std::optional<double> outOfSampleReturn;
};

struct RunValidation
{
    bool hasTrainTest = false;
    QString trainTestStatus;
    std::optional<double> split;
    SampleWindow inSample;
    SampleWindow outOfSample;
    QString baseParams;
    Metrics baseInSample;
    Metrics baseOutOfSample;
    QString selectedParams;
    Metrics selectedInSample;
    Metrics selectedOutOfSample;

    bool hasWalkForward = false;
    QString walkForwardStatus;
    QString walkForwardMode;
    SampleWindow walkForwardOutOfSample;
    std::optional<double> meanInSampleSharpe;
    Metrics walkForwardOutOfSampleMetrics;
    QVector<WalkForwardFold> folds;
};

struct RunDetail
{
    RunSummary summary;
    RunProvenance provenance;
    RunValidation validation;
    QString lookahead; // pass, fail, skipped… or empty when not reported
    SampleWindow dataset;
};

struct LineageLink
{
    QString id;
    int number = 0;
    QString title;
    QString relation;
};

struct StrategyVersionRef
{
    int version = 0;
    QString sha256;
    QString createdAt;
};

struct ExperimentDetail
{
    ExperimentSummary summary;
    QString hypothesis;
    QString hypothesisRegisteredAt;
    bool hypothesisLocked = false;
    QString specDatasetKind;
    QString lifecycleStatus;
    QVector<QPair<QString, bool>> lifecycleSteps;
    std::optional<int> qualityScore;
    QString decision;
    QVector<RunSummary> runs; // as the API orders them, newest first
    QString activeRunId;
    bool hasCurrent = false;
    RunDetail current;
    std::optional<LineageLink> parent;
    QVector<LineageLink> children;
    QVector<StrategyVersionRef> strategyVersions;
};

struct Trial
{
    int number = 0;
    QString status;
    std::optional<double> value;
    QString params;
    Metrics metrics; // in-sample: the validation window the study selected on
    bool feasible = true;
    QString error;
};

struct StudyTrials
{
    RunSummary run;
    QString algorithm;
    QString objectiveMetric;
    QString objectiveDirection;
    QString objectiveLabel;
    QString selectionMode;
    SampleWindow validationWindow;
    SampleWindow testWindow;
    int maxTrials = 0;
    QMap<QString, int> counts; // total, complete, failed, pruned, cancelled, infeasible
    bool hasBest = false;
    int bestNumber = -1;
    QString bestParams;
    std::optional<double> bestValue;
    Metrics bestInSample;
    Metrics bestOutOfSample;
    std::optional<bool> bestCausal;
    QVector<Trial> trials;
};

// ---------------------------------------------------------------- model registry

struct ModelSummary
{
    QString id;
    QString name;
    QString description;
    QString createdAt;
    int versions = 0;
    int latestVersion = 0;
    QString latestStage;
    QString latestCreatedAt;
    int stagingVersion = 0;        // 0: no holder
    int productionReadyVersion = 0; // 0: no holder
    bool synthetic = false;
};

struct ModelSampleResult
{
    QString source;
    QString label;
    int bars = 0;
    SampleWindow span;
    Metrics metrics;
};

struct ModelVersion
{
    QString id;
    int version = 0;
    QString stage;
    QStringList allowed;
    QString note;
    QString selection;
    QString parameters;
    bool synthetic = false;
    QString createdAt;
    QString experimentId;
    int experimentNumber = 0;
    QString experimentTitle;
    QString runId;
    int runNumber = 0;
    QString runKind;
    int trialNumber = -1;
    QString datasetLabel;
    QString datasetSource;
    QString datasetSha256;
    int datasetVersion = 0;
    bool datasetSynthetic = false;
    QString strategyName;
    int strategyVersion = 0;
    QString strategySha256;
    QString codeCommit;
    QString codeSource;
    QString environmentSha256;
    QString evaluationSha256;
    Metrics inSample;
    bool hasOutOfSample = false;
    ModelSampleResult outOfSample;
    QString risk;
    std::optional<double> pbo;
    std::optional<double> deflatedSharpe;
    std::optional<bool> lookAheadPassed;
    bool approvalReady = false;
    QStringList approvalReasons;
};

struct StageEvent
{
    int number = 0;
    int version = 0;
    QString kind;
    QString from;
    QString to;
    QString actor;
    QString reason;
    QString createdAt;
};

struct ModelDetail
{
    QString id;
    QString name;
    QString description;
    QString createdAt;
    QString notice;
    int minOosBars = 0;
    int stagingVersion = 0;
    int productionReadyVersion = 0;
    int stagingRollback = 0;
    int productionReadyRollback = 0;
    QVector<ModelVersion> versions;
    QVector<StageEvent> history; // newest first
};

// ---------------------------------------------------------------- data lab

struct DatasetSummary
{
    QString id;
    QString name;
    QString kind;
    QString source;
    QString createdAt;
    int versions = 0;
    int latestVersion = 0;
    QString latestSha256;
    qint64 size = -1;
    QString start;
    QString end;
    QString quality;
    QStringList parents;
    DataLabel data;
};

struct LineageStep
{
    QString step;
    QString details;
};

struct DatasetVersion
{
    int number = 0;
    QString versionId;
    QString key;
    QString sha256;
    QString kind;
    QString createdAt;
    QString label;
    QString source;
    bool synthetic = false;
    qint64 rows = -1;
    qint64 size = -1;
    QString start;
    QString end;
    QStringList universes;
    QString lineageSource;
    QStringList sourceIds;
    QStringList parents;
    QString codeRevision;
    QString adjustment;
    QVector<LineageStep> steps;
};

struct QualityRule
{
    QString id;
    QString label;
    QString description;
    QString severity;
    QString status;
    int count = 0;
};

struct QualityResult
{
    QString id;
    QString versionId;
    QString status;
    QString trigger;
    QString createdAt;
    QString configSha256;
    QVector<QualityRule> rules;
    DataLabel data;
};

struct DatasetDetail
{
    DatasetSummary summary;
    int schemaVersion = 0;
    QVector<DatasetVersion> versions;
    QVector<QualityResult> quality; // recent results, without their rules
};

struct Security
{
    QString id;
    QString name;
    QString ticker;
    QString status;
    QString currency;
    QString assetClass;
    QString listedOn;
    QString delistedOn;
};

struct SeriesBar
{
    QString date;
    qint64 time = 0; // seconds since the epoch, UTC
    double open = 0.0;
    double high = 0.0;
    double low = 0.0;
    double close = 0.0;
    double volume = 0.0;
};

struct SecuritySeries
{
    QString datasetId;
    QString securityId;
    QString view;
    QString methodology;
    int version = 0;
    QVector<SeriesBar> bars;
    DataLabel data;
};

// ---------------------------------------------------------------- risk lab

struct RiskReportSummary
{
    QString id;
    QString portfolioId;
    QString scenarioId;
    QString createdAt;
    QString configSha256;
    qint64 seed = -1;
    QString nature;
    QString disclaimer;
    DataLabel data;
    QMap<QString, double> headline;
};

struct RiskPortfolio
{
    QString id;
    QString name;
    QString baseCurrency;
    std::optional<double> nav;
    int positions = 0;
    DataLabel data;
};

struct VarRow
{
    QString method;
    QString status;
    double confidence = 0.0;
    std::optional<double> var;
    std::optional<double> es;
    std::optional<double> varAmount;
    std::optional<double> esAmount;
};

struct ScenarioPosition
{
    QString id;
    std::optional<double> marketValue;
    std::optional<double> ret;
    std::optional<double> pnl;
};

struct ScenarioResult
{
    QString id;
    QString name;
    QString kind;
    QString nature;
    QString source;
    QMap<QString, double> shocks;
    QMap<QString, QString> units;
    std::optional<double> pnl;
    std::optional<double> returnOnNav;
    std::optional<double> navAfter;
    QMap<QString, double> byFactor;
    QVector<ScenarioPosition> positions;
};

struct RiskSection
{
    QString name;
    QString status;
    QString nature;
    QString label;
};

struct RiskReportDetail
{
    RiskReportSummary summary;
    QString portfolioName;
    QString baseCurrency;
    std::optional<double> nav;
    int horizonDays = 0;
    QList<double> confidence;
    QStringList methods;
    Metrics performance; // portfolio: total_return, cagr, volatility, sharpe, sortino, max_drawdown…
    QVector<VarRow> var; // the four analytic methods, then Monte Carlo
    bool hasScenario = false;
    ScenarioResult scenario;
    QVector<RiskSection> sections; // factors, liquidity, counterparty
    QString engine;
    QString estimation;
    QVector<QPair<QString, QString>> methodFormulas;
    QVector<QPair<QString, QString>> conventions;
    QStringList limitations;
    QStringList warnings;
    QString portfolioSha256;
    QString scenarioSha256;
    QString codeRevision;
    QString execution;
};

// ---------------------------------------------------------------- market simulator

struct MarketSummary
{
    QString id;
    QString createdAt;
    bool hasSimulated = false;
    bool simulated = false;
    QString label;
    qint64 seed = -1;
    int marketModelVersion = 0;
    int bookRulesVersion = 0;
    int engineAbi = 0;
    QString configSha256;
    QString resultSha256;
    qint64 events = 0;
    qint64 trades = 0;
    qint64 volume = 0;
    std::optional<double> vwap; // in ticks
    int auctions = 0;
    int agents = 0;
    QString stopped; // the stop reason, empty when the run finished
};

struct MarketPhase
{
    QString phase;
    QString cause;
    qint64 timeMs = 0;
};

struct MarketAuction
{
    QString kind;
    QString rule;
    qint64 timeMs = 0;
    std::optional<double> price; // in ticks
    std::optional<double> reference;
    qint64 volume = 0;
    qint64 imbalance = 0;
    int orders = 0;
};

struct MarketAccount
{
    int participant = 0;
    QString name;
    QString kind;
    qint64 position = 0;
    qint64 bought = 0;
    qint64 sold = 0;
    std::optional<double> pnlCurrency;
    std::optional<double> fillRate;
    qint64 maxAbsInventory = -1;
};

struct MarketDetail
{
    MarketSummary summary;
    double priceScale = 1.0;
    QString matching;
    qint64 continuousSeconds = 0;
    QStringList agentNames;
    QVector<MarketPhase> phases;
    QVector<MarketAuction> auctions;
    QVector<MarketAccount> accounts;
};

struct ExecutionReport
{
    QString name;
    QString kind;
    QString side;
    qint64 quantity = 0;
    qint64 filled = 0;
    std::optional<double> fillRate;
    std::optional<double> participation;
    std::optional<double> slippageBps;
    std::optional<double> spreadCostBps;
    std::optional<double> permanentImpactBps;
    std::optional<double> temporaryImpactBps;
    std::optional<double> squareRootReferenceBps;
};

struct MarketAnalytics
{
    bool hasSimulated = false;
    bool simulated = false;
    QString label;
    qint64 trades = 0;
    qint64 volume = 0;
    std::optional<double> vwap;
    std::optional<double> high;
    std::optional<double> low;
    std::optional<double> spreadBps;
    std::optional<double> sessionVolatility;
    QMap<QString, qint64> volumeByVenue;
    QVector<ExecutionReport> execution;
    QVector<MarketAccount> participants;
    QString squareRootFormula;
    QString squareRootNote;
};

struct TradeRow
{
    qint64 timeMs = 0;
    double price = 0.0; // in ticks
    qint64 quantity = 0;
    int buyer = 0;
    int seller = 0;
    int aggressor = 0;
    QString venue;
};

struct TapePage
{
    bool hasSimulated = false;
    bool simulated = false;
    QString label;
    qint64 total = 0;
    qint64 offset = 0;
    qint64 limit = 0;
    QVector<TradeRow> rows;
};

// ---------------------------------------------------------------- parsing

/// Reads the list under `key`, or the document itself when it is a bare array.
QJsonArray listFrom(const QJsonDocument& document, const QString& key);

/// "fast=20, slow=150", in the object's key order.
QString formatParams(const QJsonObject& params);
/// A finite number, or nothing for null, strings and non-finite values.
std::optional<double> number(const QJsonValue& value);
/// A date ("2020-01-02") or an ISO-8601 instant as seconds since the epoch, UTC; 0 if unreadable.
qint64 epochSeconds(const QString& value);

QVector<ExperimentSummary> parseExperimentList(const QJsonDocument& document);
ExperimentSummary parseExperimentSummary(const QJsonObject& object);
ExperimentDetail parseExperimentDetail(const QJsonObject& object);
RunSummary parseRunSummary(const QJsonObject& object);
RunDetail parseRunDetail(const QJsonObject& object);
StudyTrials parseStudyTrials(const QJsonObject& object);

QVector<ModelSummary> parseModelList(const QJsonDocument& document);
ModelDetail parseModelDetail(const QJsonObject& object);

QVector<DatasetSummary> parseDatasetList(const QJsonDocument& document);
DatasetDetail parseDatasetDetail(const QJsonObject& object);
QVector<QualityResult> parseQualityResults(const QJsonDocument& document);
QVector<Security> parseSecurities(const QJsonDocument& document);
SecuritySeries parseSeries(const QJsonObject& object);

QVector<RiskReportSummary> parseRiskReportList(const QJsonDocument& document);
QVector<RiskPortfolio> parseRiskPortfolios(const QJsonDocument& document);
RiskReportDetail parseRiskReport(const QJsonObject& object);

QVector<MarketSummary> parseMarketList(const QJsonDocument& document);
MarketDetail parseMarketDetail(const QJsonObject& object);
MarketAnalytics parseMarketAnalytics(const QJsonObject& object);
TapePage parseTape(const QJsonObject& object);

} // namespace quanta::desktop::labs
