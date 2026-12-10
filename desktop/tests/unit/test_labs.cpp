// Read-only lab views (milestone M13): parsing, labelling, web links and the
// service's states. The fixtures in tests/fixtures/labs are trimmed copies of
// real responses from the backend at b8bfdb5 (see desktop/README.md).

#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "labs/LabsLabels.h"
#include "labs/LabsMarkdown.h"
#include "labs/LabsModels.h"
#include "labs/LabsService.h"

#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QTest>

#include <cmath>

using namespace quanta::desktop;
using namespace quanta::desktop::labs;

namespace {

QByteArray fixtureBytes(const QString& name)
{
    QFile file(QStringLiteral(QUANTA_LABS_FIXTURES "/") + name);
    if (!file.open(QIODevice::ReadOnly))
        qFatal("Missing fixture %s", qPrintable(name));
    return file.readAll();
}

QJsonDocument fixture(const QString& name)
{
    QJsonParseError error;
    const QJsonDocument document = QJsonDocument::fromJson(fixtureBytes(name), &error);
    if (error.error != QJsonParseError::NoError)
        qFatal("Fixture %s is not JSON: %s", qPrintable(name), qPrintable(error.errorString()));
    return document;
}

QJsonObject fixtureObject(const QString& name)
{
    return fixture(name).object();
}

ApiResponse okResponse(const QString& name)
{
    ApiResponse response;
    response.status = 200;
    response.raw = fixtureBytes(name);
    response.json = QJsonDocument::fromJson(response.raw);
    return response;
}

bool near(double a, double b)
{
    return std::abs(a - b) < 1e-9;
}

/// Adds keys the client has never seen at every level of a JSON value.
QJsonValue withUnknownKeys(const QJsonValue& value)
{
    if (value.isObject()) {
        QJsonObject object;
        const QJsonObject source = value.toObject();
        for (auto it = source.constBegin(); it != source.constEnd(); ++it)
            object.insert(it.key(), withUnknownKeys(it.value()));
        object.insert(QStringLiteral("zz_future_field"), QJsonObject{{QStringLiteral("nested"), 1}});
        object.insert(QStringLiteral("zz_future_list"), QJsonArray{1, QStringLiteral("two")});
        return object;
    }
    if (value.isArray()) {
        QJsonArray array;
        for (const QJsonValue& item : value.toArray())
            array.append(withUnknownKeys(item));
        return array;
    }
    return value;
}

QJsonDocument withUnknownKeys(const QJsonDocument& document)
{
    if (document.isArray())
        return QJsonDocument(withUnknownKeys(QJsonValue(document.array())).toArray());
    return QJsonDocument(withUnknownKeys(QJsonValue(document.object())).toObject());
}

} // namespace

class TestLabs : public QObject
{
    Q_OBJECT

private slots:
    void parsesExperimentList();
    void parsesRunningExperimentWithNulls();
    void parsesExperimentDetail();
    void parsesRunProvenanceAndSamples();
    void parsesStudyTrials();
    void parsesModels();
    void parsesDatasets();
    void parsesDatasetQualitySecuritiesAndSeries();
    void parsesRiskReports();
    void parsesMarketSimulations();
    void ignoresUnknownKeys();
    void toleratesMissingAndMistypedFields();
    void labelsDataOrigin();
    void labelsResearchModelsRiskAndMarket();
    void detailViewsCarryTheirLabels();
    void escapesServerText();
    void mapsWebUrls();
    void mapsResponseStates();
    void serviceIssuesGetRequestsOnly();
    void serviceReportsFailuresAndEmptyLists();
    void formatsNumbers();
};

// ---------------------------------------------------------------- parsing

void TestLabs::parsesExperimentList()
{
    const QVector<ExperimentSummary> list = parseExperimentList(fixture(QStringLiteral("research_experiments.json")));
    QCOMPARE(list.size(), 1);
    const ExperimentSummary& experiment = list.first();
    QCOMPARE(experiment.id, QStringLiteral("80c3b964-5de2-4947-91c6-b3f534854bfe"));
    QCOMPARE(experiment.number, 1);
    QCOMPARE(experiment.title, QStringLiteral("Trend rule on synthetic GBM"));
    QCOMPARE(experiment.strategy, QStringLiteral("Trend rule"));
    QVERIFY(experiment.dataset.startsWith(QStringLiteral("Geometric Brownian motion")));
    QCOMPARE(experiment.status, QStringLiteral("WARNINGS"));
    QCOMPARE(experiment.risk, QStringLiteral("HIGH"));
    QCOMPARE(experiment.runCount, 1);
    QVERIFY(!experiment.active);
    QVERIFY(near(experiment.metrics.value(QStringLiteral("sharpe")), -1.2676973560596874));
    QVERIFY(experiment.metrics.contains(QStringLiteral("max_drawdown")));
    QVERIFY(!experiment.updatedAt.isEmpty());
}

void TestLabs::parsesRunningExperimentWithNulls()
{
    // While the first run is queued, `risk` and `metrics` are null.
    const QVector<ExperimentSummary> list =
        parseExperimentList(fixture(QStringLiteral("research_experiments_running.json")));
    QCOMPARE(list.size(), 1);
    QCOMPARE(list.first().status, QStringLiteral("RUNNING"));
    QVERIFY(list.first().active);
    QVERIFY(list.first().risk.isEmpty());
    QVERIFY(list.first().metrics.isEmpty());
    QCOMPARE(Format::metric(list.first().metrics, QStringLiteral("sharpe")), QStringLiteral("—"));
}

void TestLabs::parsesExperimentDetail()
{
    const ExperimentDetail detail = parseExperimentDetail(fixtureObject(QStringLiteral("research_experiment.json")));
    QCOMPARE(detail.summary.title, QStringLiteral("Trend rule on synthetic GBM"));
    QVERIFY(detail.hypothesis.startsWith(QStringLiteral("A 20/150 moving-average")));
    QVERIFY(detail.hypothesisLocked);
    QCOMPARE(detail.specDatasetKind, QStringLiteral("synthetic"));
    QCOMPARE(detail.lifecycleStatus, QStringLiteral("WARNINGS"));
    QCOMPARE(detail.lifecycleSteps.size(), 5);
    QCOMPARE(detail.lifecycleSteps.first().first, QStringLiteral("Hypothesis registered"));
    QVERIFY(detail.lifecycleSteps.first().second);
    QCOMPARE(detail.qualityScore.value_or(-1), 78);
    QCOMPARE(detail.runs.size(), 2);
    QCOMPARE(detail.runs.at(0).kind, QStringLiteral("study"));
    QCOMPARE(detail.runs.at(0).number, 2);
    QCOMPARE(detail.runs.at(1).kind, QStringLiteral("run"));
    QCOMPARE(detail.runs.at(1).status, QStringLiteral("completed"));
    QCOMPARE(detail.runs.at(1).risk, QStringLiteral("HIGH"));
    QVERIFY(detail.runs.at(1).valid.value_or(false));
    QCOMPARE(detail.runs.at(1).configurations, 12);
    QVERIFY(detail.activeRunId.isEmpty());
    QVERIFY(detail.hasCurrent);
    QCOMPARE(detail.current.summary.id, QStringLiteral("5da6da23-ad75-45de-8ee3-7b508ff2d8a3"));
    QVERIFY(detail.current.provenance.present);
    QVERIFY(!detail.parent.has_value());
    QVERIFY(detail.children.isEmpty());
    QCOMPARE(detail.strategyVersions.size(), 1);
    QCOMPARE(detail.strategyVersions.first().version, 1);
}

void TestLabs::parsesRunProvenanceAndSamples()
{
    const RunDetail run = parseRunDetail(fixtureObject(QStringLiteral("research_run.json")));
    QCOMPARE(run.summary.kind, QStringLiteral("run"));
    QCOMPARE(run.summary.durationMs, qint64(1172));
    QCOMPARE(run.summary.progressDone, 24);
    QCOMPARE(run.summary.strategyName, QStringLiteral("Trend rule"));

    const RunProvenance& provenance = run.provenance;
    QVERIFY(provenance.present);
    QCOMPARE(provenance.gitCommit, QStringLiteral("b8bfdb5"));
    QCOMPARE(provenance.codeRevisionSource, QStringLiteral("env"));
    QCOMPARE(provenance.engineName, QStringLiteral("quanta-research"));
    QCOMPARE(provenance.configSha256.size(), 64);
    QCOMPARE(provenance.resultSha256.size(), 64);
    QCOMPARE(provenance.datasetSeed, qint64(42));
    QCOMPARE(provenance.dataset.kind, QStringLiteral("synthetic"));
    QVERIFY(provenance.dataset.label.startsWith(QStringLiteral("Geometric Brownian motion")));
    QCOMPARE(provenance.dataset.bars, 756);
    QCOMPARE(provenance.dataset.version, 1);
    QVERIFY(!provenance.dataset.hasSynthetic);
    QCOMPARE(provenance.strategyVersion, 1);

    const RunValidation& validation = run.validation;
    QVERIFY(validation.hasTrainTest);
    QCOMPARE(validation.inSample.bars, 529);
    QCOMPARE(validation.outOfSample.bars, 227);
    QCOMPARE(validation.outOfSample.start, QStringLiteral("2022-01-12"));
    QCOMPARE(validation.baseParams, QStringLiteral("fast=20, slow=150"));
    QVERIFY(near(validation.baseInSample.value(QStringLiteral("sharpe")), -1.2598387717874058));
    QVERIFY(validation.baseOutOfSample.contains(QStringLiteral("sharpe")));
    QCOMPARE(validation.selectedParams, QStringLiteral("fast=50, slow=200"));
    QVERIFY(validation.hasWalkForward);
    QCOMPARE(validation.walkForwardMode, QStringLiteral("rolling"));
    QCOMPARE(validation.walkForwardOutOfSample.bars, 504);
    QCOMPARE(validation.folds.size(), 2);
    QCOMPARE(validation.folds.first().params, QStringLiteral("fast=10, slow=200"));
    QVERIFY(near(validation.folds.first().outOfSampleSharpe.value_or(0), 0.6391496320641907));
    QVERIFY(validation.walkForwardOutOfSampleMetrics.contains(QStringLiteral("sharpe")));
    QCOMPARE(run.lookahead, QStringLiteral("pass"));
    QCOMPARE(run.dataset.bars, 756);
}

void TestLabs::parsesStudyTrials()
{
    const StudyTrials study = parseStudyTrials(fixtureObject(QStringLiteral("research_trials.json")));
    QCOMPARE(study.run.kind, QStringLiteral("study"));
    QCOMPARE(study.run.status, QStringLiteral("completed"));
    QCOMPARE(study.algorithm, QStringLiteral("random"));
    QCOMPARE(study.objectiveMetric, QStringLiteral("sharpe"));
    QCOMPARE(study.objectiveDirection, QStringLiteral("maximize"));
    QCOMPARE(study.objectiveLabel, QStringLiteral("Sharpe ratio"));
    QCOMPARE(study.selectionMode, QStringLiteral("holdout"));
    QCOMPARE(study.validationWindow.bars, 529);
    QCOMPARE(study.testWindow.bars, 227);
    QCOMPARE(study.maxTrials, 6);
    QCOMPARE(study.counts.value(QStringLiteral("complete")), 6);
    QCOMPARE(study.trials.size(), 3);
    QCOMPARE(study.trials.first().number, 0);
    QCOMPARE(study.trials.first().status, QStringLiteral("complete"));
    QCOMPARE(study.trials.first().params, QStringLiteral("fast=50, slow=100"));
    QVERIFY(near(study.trials.first().value.value_or(0), -0.478150733108848));
    QVERIFY(study.trials.first().feasible);
    QVERIFY(study.trials.first().metrics.contains(QStringLiteral("cagr")));
    QVERIFY(study.hasBest);
    QCOMPARE(study.bestNumber, 0);
    QVERIFY(study.bestInSample.contains(QStringLiteral("sharpe")));
    QVERIFY(near(study.bestOutOfSample.value(QStringLiteral("sharpe")), -2.115067670969271));
    QVERIFY(study.bestCausal.value_or(false));
}

void TestLabs::parsesModels()
{
    const QVector<ModelSummary> list = parseModelList(fixture(QStringLiteral("research_models.json")));
    QCOMPARE(list.size(), 1);
    QCOMPARE(list.first().name, QStringLiteral("Trend rule 20/150"));
    QCOMPARE(list.first().versions, 1);
    QCOMPARE(list.first().latestVersion, 1);
    QCOMPARE(list.first().latestStage, QStringLiteral("validation"));
    QCOMPARE(list.first().stagingVersion, 0);
    QCOMPARE(list.first().productionReadyVersion, 0);
    QVERIFY(list.first().synthetic);

    const ModelDetail model = parseModelDetail(fixtureObject(QStringLiteral("research_model.json")));
    QCOMPARE(model.id, list.first().id);
    QVERIFY(model.notice.startsWith(QStringLiteral("Staging and Production-ready are labels only")));
    QCOMPARE(model.minOosBars, 126);
    QCOMPARE(model.versions.size(), 1);
    const ModelVersion& version = model.versions.first();
    QCOMPARE(version.version, 1);
    QCOMPARE(version.stage, QStringLiteral("validation"));
    QCOMPARE(version.allowed.size(), 3);
    QCOMPARE(version.selection, QStringLiteral("selected"));
    QCOMPARE(version.parameters, QStringLiteral("fast=50, slow=200"));
    QVERIFY(version.synthetic);
    QCOMPARE(version.experimentNumber, 1);
    QCOMPARE(version.experimentTitle, QStringLiteral("Trend rule on synthetic GBM"));
    QCOMPARE(version.runNumber, 1);
    QCOMPARE(version.trialNumber, -1);
    QVERIFY(version.datasetSynthetic);
    QCOMPARE(version.codeCommit, QStringLiteral("b8bfdb5"));
    QVERIFY(version.hasOutOfSample);
    QCOMPARE(version.outOfSample.source, QStringLiteral("walk_forward"));
    QCOMPARE(version.outOfSample.label, QStringLiteral("Walk-forward: the stitched test windows"));
    QCOMPARE(version.outOfSample.bars, 504);
    QVERIFY(version.outOfSample.metrics.contains(QStringLiteral("sharpe")));
    QVERIFY(version.inSample.contains(QStringLiteral("sharpe")));
    QCOMPARE(version.risk, QStringLiteral("HIGH"));
    QVERIFY(version.lookAheadPassed.value_or(false));
    QVERIFY(version.approvalReady);
    QCOMPARE(model.history.size(), 2);
    QCOMPARE(model.history.first().number, 2);
    QCOMPARE(model.history.first().kind, QStringLiteral("transition"));
    QCOMPARE(model.history.first().from, QStringLiteral("development"));
    QCOMPARE(model.history.first().to, QStringLiteral("validation"));
    QCOMPARE(model.history.last().kind, QStringLiteral("register"));
    QVERIFY(model.history.last().from.isEmpty());
}

void TestLabs::parsesDatasets()
{
    const QVector<DatasetSummary> list = parseDatasetList(fixture(QStringLiteral("data_datasets.json")));
    QCOMPARE(list.size(), 1);
    const DatasetSummary& dataset = list.first();
    QCOMPARE(dataset.kind, QStringLiteral("security_store"));
    QCOMPARE(dataset.latestVersion, 1);
    QCOMPARE(dataset.versions, 1);
    QCOMPARE(dataset.size, qint64(166577));
    QCOMPARE(dataset.start, QStringLiteral("2020-01-02"));
    QCOMPARE(dataset.quality, QStringLiteral("pass"));
    QVERIFY(dataset.data.hasSynthetic);
    QVERIFY(dataset.data.synthetic);
    QCOMPARE(dataset.data.origin, QStringLiteral("synthetic"));
    QVERIFY(dataset.data.label.contains(QStringLiteral("not historical")));

    const DatasetDetail detail = parseDatasetDetail(fixtureObject(QStringLiteral("data_dataset.json")));
    QCOMPARE(detail.summary.id, dataset.id);
    QCOMPARE(detail.schemaVersion, 1);
    QCOMPARE(detail.versions.size(), 1);
    const DatasetVersion& version = detail.versions.first();
    QCOMPARE(version.number, 1);
    QCOMPARE(version.sha256.size(), 64);
    QCOMPARE(version.rows, qint64(5443));
    QCOMPARE(version.size, qint64(166577));
    QCOMPARE(version.universes, QStringList{QStringLiteral("SYN-BROAD")});
    QVERIFY(version.synthetic);
    QCOMPARE(version.sourceIds, QStringList{QStringLiteral("quanta-fixture:synthetic-equities:seed=7")});
    QCOMPARE(version.codeRevision, QStringLiteral("b8bfdb5"));
    QVERIFY(version.adjustment.startsWith(QStringLiteral("None")));
    QCOMPARE(version.steps.size(), 3);
    QCOMPARE(version.steps.first().step, QStringLiteral("generate"));
    QVERIFY(!version.steps.first().details.isEmpty());
    QCOMPARE(detail.quality.size(), 1);
    QCOMPARE(detail.quality.first().status, QStringLiteral("pass"));
    QCOMPARE(detail.quality.first().trigger, QStringLiteral("registration"));
}

void TestLabs::parsesDatasetQualitySecuritiesAndSeries()
{
    const QVector<QualityResult> quality = parseQualityResults(fixture(QStringLiteral("data_quality.json")));
    QCOMPARE(quality.size(), 1);
    QCOMPARE(quality.first().rules.size(), 3);
    QCOMPARE(quality.first().rules.first().id, QStringLiteral("missing_values"));
    QCOMPARE(quality.first().rules.first().severity, QStringLiteral("error"));
    QCOMPARE(quality.first().rules.first().status, QStringLiteral("pass"));
    QVERIFY(quality.first().data.synthetic);

    const QVector<Security> securities = parseSecurities(fixture(QStringLiteral("data_securities.json")));
    QCOMPARE(securities.size(), 3);
    QCOMPARE(securities.first().id, QStringLiteral("syn-sec-0001"));
    QCOMPARE(securities.first().ticker, QStringLiteral("SYN.A"));
    QCOMPARE(securities.first().status, QStringLiteral("listed"));

    const SecuritySeries series = parseSeries(fixtureObject(QStringLiteral("data_series.json")));
    QCOMPARE(series.securityId, QStringLiteral("syn-sec-0001"));
    QCOMPARE(series.view, QStringLiteral("raw"));
    QCOMPARE(series.version, 1);
    QCOMPARE(series.bars.size(), 5);
    QCOMPARE(series.bars.first().date, QStringLiteral("2020-01-02"));
    // String dates become epoch seconds, so the existing price chart can draw them.
    QCOMPARE(series.bars.first().time, qint64(1577923200));
    QVERIFY(near(series.bars.first().close, 42.0));
    QVERIFY(near(series.bars.first().volume, 946934.0));
    QVERIFY(series.data.synthetic);
}

void TestLabs::parsesRiskReports()
{
    const QVector<RiskReportSummary> list = parseRiskReportList(fixture(QStringLiteral("risk_reports.json")));
    QCOMPARE(list.size(), 1);
    QCOMPARE(list.first().nature, QStringLiteral("simulated_hypothetical"));
    QVERIFY(list.first().disclaimer.contains(QStringLiteral("not actual performance")));
    QVERIFY(list.first().data.synthetic);
    QVERIFY(near(list.first().headline.value(QStringLiteral("historical.var.0.95")), 0.010863042750512588));
    QCOMPARE(list.first().seed, qint64(7));

    const QVector<RiskPortfolio> portfolios = parseRiskPortfolios(fixture(QStringLiteral("risk_portfolios.json")));
    QCOMPARE(portfolios.size(), 1);
    QCOMPARE(portfolios.first().id, list.first().portfolioId);
    QCOMPARE(portfolios.first().name, QStringLiteral("Synthetic multi-asset portfolio (seed 11)"));
    QCOMPARE(portfolios.first().positions, 8);
    QVERIFY(near(portfolios.first().nav.value_or(0), 1572900.0));

    const RiskReportDetail report = parseRiskReport(fixtureObject(QStringLiteral("risk_report.json")));
    QCOMPARE(report.summary.id, list.first().id);
    QCOMPARE(report.portfolioName, QStringLiteral("Synthetic multi-asset portfolio (seed 11)"));
    QCOMPARE(report.baseCurrency, QStringLiteral("USD"));
    QVERIFY(near(report.nav.value_or(0), 1572900.0));
    QCOMPARE(report.horizonDays, 1);
    QCOMPARE(report.confidence, (QList<double>{0.95, 0.99}));
    QCOMPARE(report.methods.size(), 5);
    // Four analytic methods and Monte Carlo, at two confidence levels each.
    QCOMPARE(report.var.size(), 10);
    QCOMPARE(report.var.first().method, QStringLiteral("historical"));
    QVERIFY(near(report.var.first().confidence, 0.95));
    QVERIFY(near(report.var.first().var.value_or(0), 0.010863042750512588));
    QVERIFY(report.var.first().varAmount.has_value());
    QCOMPARE(report.var.last().method, QStringLiteral("monte_carlo"));
    QVERIFY(report.performance.contains(QStringLiteral("sharpe")));
    QVERIFY(report.hasScenario);
    QCOMPARE(report.scenario.name, QStringLiteral("Equity market decline"));
    QCOMPARE(report.scenario.kind, QStringLiteral("hypothetical"));
    QVERIFY(near(report.scenario.pnl.value_or(0), -167800.0));
    QVERIFY(near(report.scenario.shocks.value(QStringLiteral("equity_market")), -0.2));
    QCOMPARE(report.scenario.positions.size(), 2);
    QCOMPARE(report.sections.size(), 3);
    QCOMPARE(report.sections.first().name, QStringLiteral("factors"));
    QCOMPARE(report.sections.first().status, QStringLiteral("computed"));
    QCOMPARE(report.engine, QStringLiteral("quanta-risk/m12.1"));
    QVERIFY(!report.estimation.isEmpty());
    QVERIFY(!report.methodFormulas.isEmpty());
    QVERIFY(!report.limitations.isEmpty());
    QCOMPARE(report.warnings.size(), 1);
    QCOMPARE(report.codeRevision, QStringLiteral("b8bfdb5"));
}

void TestLabs::parsesMarketSimulations()
{
    // This list is a bare JSON array, unlike the other labs' lists.
    const QVector<MarketSummary> list = parseMarketList(fixture(QStringLiteral("market_simulations.json")));
    QCOMPARE(list.size(), 1);
    const MarketSummary& market = list.first();
    QVERIFY(market.hasSimulated);
    QVERIFY(market.simulated);
    QVERIFY(market.label.startsWith(QStringLiteral("Simulated market")));
    QCOMPARE(market.trades, qint64(2710));
    QCOMPARE(market.volume, qint64(210751));
    QCOMPARE(market.agents, 7);
    QCOMPARE(market.auctions, 2);
    QCOMPARE(market.marketModelVersion, 1);
    QVERIFY(market.stopped.isEmpty());

    const MarketDetail detail = parseMarketDetail(fixtureObject(QStringLiteral("market_simulation.json")));
    QCOMPARE(detail.summary.id, market.id);
    QVERIFY(near(detail.priceScale, 100.0));
    QCOMPARE(detail.matching, QStringLiteral("price_time"));
    QCOMPARE(detail.continuousSeconds, qint64(1800));
    QCOMPARE(detail.phases.size(), 4);
    QCOMPARE(detail.auctions.size(), 2);
    QCOMPARE(detail.auctions.first().kind, QStringLiteral("opening"));
    QVERIFY(near(detail.auctions.first().price.value_or(0), 9998.0));
    QCOMPARE(detail.accounts.size(), 7);
    QCOMPARE(detail.accounts.first().name, QStringLiteral("Symmetric maker"));
    QVERIFY(near(detail.accounts.first().pnlCurrency.value_or(0), 397.41));

    const MarketAnalytics analytics = parseMarketAnalytics(fixtureObject(QStringLiteral("market_analytics.json")));
    QVERIFY(analytics.simulated);
    QCOMPARE(analytics.trades, qint64(2710));
    QCOMPARE(analytics.volumeByVenue.value(QStringLiteral("opening")), qint64(1128));
    QCOMPARE(analytics.execution.size(), 2);
    QCOMPARE(analytics.execution.first().name, QStringLiteral("TWAP seller"));
    QCOMPARE(analytics.execution.first().side, QStringLiteral("sell"));
    QVERIFY(analytics.execution.first().slippageBps.has_value());
    QCOMPARE(analytics.participants.size(), 2);
    QVERIFY(!analytics.squareRootNote.isEmpty());

    const TapePage tape = parseTape(fixtureObject(QStringLiteral("market_tape.json")));
    QVERIFY(tape.simulated);
    QCOMPARE(tape.total, qint64(2710));
    QCOMPARE(tape.rows.size(), 5);
    QCOMPARE(tape.rows.first().timeMs, qint64(60000));
    QVERIFY(near(tape.rows.first().price, 9998.0));
    QCOMPARE(tape.rows.first().venue, QStringLiteral("opening"));
    QCOMPARE(Format::price(tape.rows.first().price, detail.priceScale), QStringLiteral("99.98"));
}

void TestLabs::ignoresUnknownKeys()
{
    // A server that adds fields anywhere must not change what the client reads.
    const QJsonDocument experiments = fixture(QStringLiteral("research_experiments.json"));
    QVERIFY(withUnknownKeys(experiments) != experiments);
    const QVector<ExperimentSummary> before = parseExperimentList(experiments);
    const QVector<ExperimentSummary> after = parseExperimentList(withUnknownKeys(experiments));
    QCOMPARE(after.size(), before.size());
    QCOMPARE(after.first().title, before.first().title);
    QCOMPARE(after.first().status, before.first().status);
    QCOMPARE(after.first().metrics, before.first().metrics);

    // Each detail renders the same document with or without the extra keys.
    const auto markdownOf = [](const QString& name, auto parse, auto render) {
        const QJsonDocument original = fixture(name);
        return render(parse(original.object())) == render(parse(withUnknownKeys(original).object()));
    };
    QVERIFY(markdownOf(QStringLiteral("research_experiment.json"), parseExperimentDetail, experimentMarkdown));
    QVERIFY(markdownOf(QStringLiteral("research_run.json"), parseRunDetail, runMarkdown));
    QVERIFY(markdownOf(QStringLiteral("research_trials.json"), parseStudyTrials, studyMarkdown));
    QVERIFY(markdownOf(QStringLiteral("research_model.json"), parseModelDetail, modelMarkdown));
    QVERIFY(markdownOf(QStringLiteral("data_dataset.json"), parseDatasetDetail, datasetMarkdown));
    QVERIFY(markdownOf(QStringLiteral("risk_report.json"), parseRiskReport, riskReportMarkdown));
    QVERIFY(markdownOf(QStringLiteral("risk_report.json"), parseRiskReport, riskMethodologyMarkdown));
    QVERIFY(markdownOf(QStringLiteral("market_simulation.json"), parseMarketDetail, marketMarkdown));
    QVERIFY(markdownOf(QStringLiteral("market_analytics.json"), parseMarketAnalytics,
                       [](const MarketAnalytics& a) { return marketAnalyticsMarkdown(a, 100.0); }));

    // Every list keeps its length and its first item.
    QCOMPARE(parseModelList(withUnknownKeys(fixture(QStringLiteral("research_models.json")))).first().name,
             QStringLiteral("Trend rule 20/150"));
    QCOMPARE(parseDatasetList(withUnknownKeys(fixture(QStringLiteral("data_datasets.json")))).first().size,
             qint64(166577));
    QCOMPARE(parseRiskReportList(withUnknownKeys(fixture(QStringLiteral("risk_reports.json")))).first().nature,
             QStringLiteral("simulated_hypothetical"));
    QCOMPARE(parseMarketList(withUnknownKeys(fixture(QStringLiteral("market_simulations.json")))).first().trades,
             qint64(2710));
    QCOMPARE(parseTape(withUnknownKeys(fixture(QStringLiteral("market_tape.json"))).object()).rows.size(), 5);
    QCOMPARE(parseSeries(withUnknownKeys(fixture(QStringLiteral("data_series.json"))).object()).bars.size(), 5);
    QCOMPARE(parseQualityResults(withUnknownKeys(fixture(QStringLiteral("data_quality.json")))).first().rules.size(), 3);
}

void TestLabs::toleratesMissingAndMistypedFields()
{
    // Empty and wrong-typed documents parse to defaults instead of failing.
    QVERIFY(parseExperimentList(QJsonDocument()).isEmpty());
    QVERIFY(parseExperimentList(QJsonDocument(QJsonObject{{QStringLiteral("experiments"), 3}})).isEmpty());
    QVERIFY(parseMarketList(QJsonDocument(QJsonObject())).isEmpty());
    const ExperimentDetail empty = parseExperimentDetail(QJsonObject());
    QVERIFY(empty.summary.id.isEmpty());
    QVERIFY(!empty.hasCurrent);
    QVERIFY(!empty.qualityScore.has_value());
    const RunDetail run = parseRunDetail(QJsonObject{{QStringLiteral("provenance"), QStringLiteral("text")},
                                                     {QStringLiteral("results"), QJsonArray()}});
    QVERIFY(!run.provenance.present);
    QVERIFY(!run.validation.hasTrainTest);
    const MarketDetail market = parseMarketDetail(QJsonObject{{QStringLiteral("config"), QJsonObject()}});
    QVERIFY(near(market.priceScale, 1.0)); // without a scale, prices are shown as stored
    const RiskReportDetail report = parseRiskReport(QJsonObject{{QStringLiteral("results"), 5}});
    QVERIFY(report.var.isEmpty());
    QVERIFY(!report.hasScenario);
    // Numbers that are null, strings or non-finite are "not reported".
    QVERIFY(!number(QJsonValue()).has_value());
    QVERIFY(!number(QJsonValue(QStringLiteral("1.5"))).has_value());
    QVERIFY(number(QJsonValue(2.5)).has_value());
    const QVector<ExperimentSummary> list = parseExperimentList(QJsonDocument(QJsonObject{
        {QStringLiteral("experiments"),
         QJsonArray{QJsonObject{{QStringLiteral("id"), QStringLiteral("x")},
                                {QStringLiteral("metrics"), QJsonObject{{QStringLiteral("sharpe"), QJsonValue()},
                                                                        {QStringLiteral("cagr"), QStringLiteral("n/a")}}}}}}}));
    QCOMPARE(list.size(), 1);
    QVERIFY(list.first().metrics.isEmpty());
}

// ---------------------------------------------------------------- labelling

void TestLabs::labelsDataOrigin()
{
    DataLabel synthetic;
    synthetic.hasSynthetic = true;
    synthetic.synthetic = true;
    synthetic.label = QStringLiteral("Synthetic fixture generated by Quanta");
    synthetic.origin = QStringLiteral("synthetic");
    Badge badge = dataOriginBadge(synthetic);
    QCOMPARE(badge.text, QStringLiteral("Synthetic — not historical"));
    QCOMPARE(badge.detail, synthetic.label);
    QCOMPARE(badge.tone, Tone::Warning);

    DataLabel user;
    user.hasSynthetic = true;
    user.synthetic = false;
    user.origin = QStringLiteral("user_supplied");
    badge = dataOriginBadge(user);
    QCOMPARE(badge.text, QStringLiteral("User-supplied — unverified"));
    QVERIFY(!badge.detail.isEmpty());
    QCOMPARE(badge.tone, Tone::Info);

    // No flag at all: never presented as verified history.
    badge = dataOriginBadge(DataLabel());
    QCOMPARE(badge.text, QStringLiteral("Data origin not recorded"));
    QVERIFY(!badge.text.contains(QStringLiteral("Historical")));

    DatasetProvenance provenance;
    provenance.kind = QStringLiteral("synthetic");
    provenance.label = QStringLiteral("Geometric Brownian motion");
    QCOMPARE(researchDataBadge(provenance).text, QStringLiteral("Synthetic — not historical"));
    provenance.kind = QStringLiteral("historical");
    QCOMPARE(researchDataBadge(provenance).text, QStringLiteral("Historical data — imported"));
    provenance.kind = QStringLiteral("universe_snapshot");
    provenance.hasSynthetic = true;
    provenance.synthetic = true;
    QCOMPARE(researchDataBadge(provenance).text, QStringLiteral("Synthetic — not historical"));
    provenance.synthetic = false;
    QCOMPARE(researchDataBadge(provenance).text, QStringLiteral("User-supplied — unverified"));
    provenance.hasSynthetic = false;
    QCOMPARE(researchDataBadge(provenance).text, QStringLiteral("Data origin not recorded"));
    QCOMPARE(researchDataBadge(QStringLiteral("synthetic")).text, QStringLiteral("Synthetic — not historical"));
    QCOMPARE(researchDataBadge(QString()).text, QStringLiteral("Data origin not recorded"));
}

void TestLabs::labelsResearchModelsRiskAndMarket()
{
    const Badge backtest = simulatedBacktestBadge();
    QVERIFY(backtest.text.contains(QStringLiteral("not actual performance")));
    QCOMPARE(modelDataBadge(true).text, QStringLiteral("Synthetic data"));
    QVERIFY(modelDataBadge(false).text.isEmpty());

    Badge risk = riskNatureBadge(QStringLiteral("simulated_hypothetical"),
                                 QStringLiteral("Simulated and hypothetical results, from the server."));
    QCOMPARE(risk.text, QStringLiteral("Simulated and hypothetical"));
    QCOMPARE(risk.detail, QStringLiteral("Simulated and hypothetical results, from the server."));
    // A missing nature or disclaimer still gets the cautious label.
    risk = riskNatureBadge(QString(), QString());
    QCOMPARE(risk.text, QStringLiteral("Simulated and hypothetical"));
    QVERIFY(risk.detail.contains(QStringLiteral("not actual performance")));
    QCOMPARE(scenarioBadge(QStringLiteral("hypothetical"), QString()).text, QStringLiteral("Hypothetical scenario"));
    QCOMPARE(scenarioBadge(QString(), QString()).text, QStringLiteral("Hypothetical scenario"));

    Badge market = marketBadge(QStringLiteral("Simulated market: from the server."));
    QCOMPARE(market.text, QStringLiteral("Simulated market"));
    QCOMPARE(market.detail, QStringLiteral("Simulated market: from the server."));
    market = marketBadge(QString());
    QCOMPARE(market.text, QStringLiteral("Simulated market"));
    QVERIFY(market.detail.contains(QStringLiteral("not actual performance")));

    QCOMPARE(stageLabel(QStringLiteral("production_ready")), QStringLiteral("Production-ready"));
    QCOMPARE(stageLabel(QStringLiteral("validation")), QStringLiteral("Validation"));
    QCOMPARE(humanize(QStringLiteral("WARNINGS")), QStringLiteral("Warnings"));
    QCOMPARE(statusTone(QStringLiteral("COMPLETED")), Tone::Positive);
    QCOMPARE(statusTone(QStringLiteral("failed")), Tone::Negative);
    QCOMPARE(statusTone(QStringLiteral("running")), Tone::Warning);
}

void TestLabs::detailViewsCarryTheirLabels()
{
    const QString backtest = QStringLiteral("Simulated backtest — not actual performance");
    const QString synthetic = QStringLiteral("Synthetic — not historical");

    const QString experiment = experimentMarkdown(parseExperimentDetail(fixtureObject(QStringLiteral("research_experiment.json"))));
    QVERIFY(experiment.contains(backtest));
    QVERIFY(experiment.contains(synthetic));
    QVERIFY(experiment.contains(QStringLiteral("Full period")));
    QVERIFY(experiment.contains(QStringLiteral("Trend rule on synthetic GBM")));

    const QString run = runMarkdown(parseRunDetail(fixtureObject(QStringLiteral("research_run.json"))));
    QVERIFY(run.contains(backtest));
    QVERIFY(run.contains(synthetic));
    QVERIFY(run.contains(QStringLiteral("In sample")));
    QVERIFY(run.contains(QStringLiteral("Out of sample")));
    QVERIFY(run.contains(QStringLiteral("b8bfdb5")));                // code revision
    QVERIFY(run.contains(QStringLiteral("Provenance")));

    const QString study = studyMarkdown(parseStudyTrials(fixtureObject(QStringLiteral("research_trials.json"))));
    QVERIFY(study.contains(backtest));
    QVERIFY(study.contains(QStringLiteral("In sample (validation, selected on)")));
    QVERIFY(study.contains(QStringLiteral("Out of sample (test window)")));

    const ModelDetail modelDetail = parseModelDetail(fixtureObject(QStringLiteral("research_model.json")));
    const QString model = modelMarkdown(modelDetail);
    QVERIFY(model.contains(QStringLiteral("Synthetic data")));
    QVERIFY(model.contains(QStringLiteral("Staging and Production-ready are labels only")));
    const QString version = modelVersionMarkdown(modelDetail.versions.first());
    QVERIFY(version.contains(QStringLiteral("Synthetic data")));
    QVERIFY(version.contains(QStringLiteral("Walk-forward: the stitched test windows")));
    QVERIFY(version.contains(QStringLiteral("In sample")));
    QVERIFY(version.contains(backtest));

    const DatasetDetail datasetDetail = parseDatasetDetail(fixtureObject(QStringLiteral("data_dataset.json")));
    QVERIFY(datasetMarkdown(datasetDetail).contains(synthetic));
    QVERIFY(datasetVersionMarkdown(datasetDetail.versions.first()).contains(QStringLiteral("generate")));
    QVERIFY(qualityMarkdown(parseQualityResults(fixture(QStringLiteral("data_quality.json"))).first()).contains(synthetic));

    const RiskReportDetail report = parseRiskReport(fixtureObject(QStringLiteral("risk_report.json")));
    const QString risk = riskReportMarkdown(report);
    QVERIFY(risk.contains(QStringLiteral("Simulated and hypothetical")));
    QVERIFY(risk.contains(QStringLiteral("not actual performance")));
    QVERIFY(risk.contains(synthetic));
    QVERIFY(riskScenarioMarkdown(report).contains(QStringLiteral("Hypothetical scenario")));
    QVERIFY(riskMethodologyMarkdown(report).contains(QStringLiteral("Limitations")));
    QVERIFY(riskMethodologyMarkdown(report).contains(QStringLiteral("Simulated and hypothetical")));

    const MarketDetail market = parseMarketDetail(fixtureObject(QStringLiteral("market_simulation.json")));
    QVERIFY(marketMarkdown(market).contains(QStringLiteral("Simulated market")));
    QVERIFY(marketMarkdown(market).contains(QStringLiteral("not actual performance")));
    const MarketAnalytics analytics = parseMarketAnalytics(fixtureObject(QStringLiteral("market_analytics.json")));
    QVERIFY(marketAnalyticsMarkdown(analytics, market.priceScale).contains(QStringLiteral("Simulated market")));
    QVERIFY(marketAnalyticsMarkdown(analytics, market.priceScale).contains(QStringLiteral("99.89"))); // VWAP 9989.16 ticks

    // Nothing renders an object without its label, even when the server sent none.
    QVERIFY(experimentMarkdown(ExperimentDetail()).contains(backtest));
    QVERIFY(riskReportMarkdown(RiskReportDetail()).contains(QStringLiteral("not actual performance")));
    QVERIFY(marketMarkdown(MarketDetail()).contains(QStringLiteral("not actual performance")));
    QVERIFY(datasetMarkdown(DatasetDetail()).contains(QStringLiteral("Data origin not recorded")));
}

void TestLabs::escapesServerText()
{
    QCOMPARE(Markdown::escape(QStringLiteral("a*b_c")), QStringLiteral("a\\*b\\_c"));
    QCOMPARE(Markdown::escape(QStringLiteral("<script>")), QStringLiteral("\\<script\\>"));
    // Block syntax only where it would open a block.
    QCOMPARE(Markdown::escape(QStringLiteral("Production-ready")), QStringLiteral("Production-ready"));
    QCOMPARE(Markdown::escape(QStringLiteral("- item")), QStringLiteral("\\- item"));
    QCOMPARE(Markdown::escape(QStringLiteral("# title")), QStringLiteral("\\# title"));
    QCOMPARE(Markdown::escape(QStringLiteral("2024. A year")), QStringLiteral("2024\\. A year"));
    QCOMPARE(Markdown::escape(QStringLiteral("v1.2")), QStringLiteral("v1.2"));
    QCOMPARE(Markdown::cell(QStringLiteral("x|y\nz")), QStringLiteral("x\\|y z"));
    ExperimentDetail detail;
    detail.summary.title = QStringLiteral("<b>bold</b> | [link](http://example.com)");
    const QString markdown = experimentMarkdown(detail);
    QVERIFY(!markdown.contains(QStringLiteral("<b>")));
    QVERIFY(!markdown.contains(QStringLiteral("[link](")));
}

// ---------------------------------------------------------------- web links

void TestLabs::mapsWebUrls()
{
    const QString base = QStringLiteral("https://quant.nevatal.id");
    QCOMPARE(webUrl(base, WebTarget::Experiment, QStringLiteral("80c3b964")).toString(),
             QStringLiteral("https://quant.nevatal.id/research/80c3b964"));
    QCOMPARE(webUrl(base, WebTarget::ResearchHome).toString(), QStringLiteral("https://quant.nevatal.id/research"));
    QCOMPARE(webUrl(base, WebTarget::Model, QStringLiteral("21c7")).toString(),
             QStringLiteral("https://quant.nevatal.id/models/21c7"));
    QCOMPARE(webUrl(base, WebTarget::ModelRegistry).toString(), QStringLiteral("https://quant.nevatal.id/models"));
    QCOMPARE(webUrl(base, WebTarget::Dataset, QStringLiteral("5d45")).toString(),
             QStringLiteral("https://quant.nevatal.id/data-lab?dataset=5d45"));
    QCOMPARE(webUrl(base, WebTarget::DatasetVersions, QStringLiteral("5d45")).toString(),
             QStringLiteral("https://quant.nevatal.id/data-lab/versions?dataset=5d45"));
    QCOMPARE(webUrl(base, WebTarget::DatasetLineage, QStringLiteral("5d45")).toString(),
             QStringLiteral("https://quant.nevatal.id/data-lab/lineage?dataset=5d45"));
    QCOMPARE(webUrl(base, WebTarget::DatasetQuality, QStringLiteral("5d45")).toString(),
             QStringLiteral("https://quant.nevatal.id/data-lab/quality?dataset=5d45"));
    QCOMPARE(webUrl(base, WebTarget::DatasetExplorer, QStringLiteral("5d45")).toString(),
             QStringLiteral("https://quant.nevatal.id/data-lab/explorer?dataset=5d45"));
    QCOMPARE(webUrl(base, WebTarget::DataLab).toString(), QStringLiteral("https://quant.nevatal.id/data-lab"));
    // Without a dataset the data lab opens on its catalogue.
    QCOMPARE(webUrl(base, WebTarget::DatasetLineage).toString(), QStringLiteral("https://quant.nevatal.id/data-lab"));
    // The risk and market lab pages (added on the web in parallel with this view).
    QCOMPARE(webUrl(base, WebTarget::RiskLab).toString(), QStringLiteral("https://quant.nevatal.id/risk"));
    QCOMPARE(webUrl(base, WebTarget::RiskReport, QStringLiteral("0e75"), QStringLiteral("p1")).toString(),
             QStringLiteral("https://quant.nevatal.id/risk/reports?portfolio=p1&report=0e75"));
    // The web selects a report within its portfolio; without one it opens the reports page.
    QCOMPARE(webUrl(base, WebTarget::RiskReport, QStringLiteral("0e75")).toString(),
             QStringLiteral("https://quant.nevatal.id/risk/reports?report=0e75"));
    QCOMPARE(webUrl(base, WebTarget::RiskReport).toString(), QStringLiteral("https://quant.nevatal.id/risk"));
    QCOMPARE(webUrl(base, WebTarget::MarketLab).toString(),
             QStringLiteral("https://quant.nevatal.id/simulator/markets"));
    QCOMPARE(webUrl(base, WebTarget::MarketSimulation, QStringLiteral("9cd5")).toString(),
             QStringLiteral("https://quant.nevatal.id/simulator/markets/9cd5"));
    QCOMPARE(webUrl(base, WebTarget::MarketSimulation).toString(),
             QStringLiteral("https://quant.nevatal.id/simulator/markets"));
    // An empty id opens the lab's top page.
    QCOMPARE(webUrl(base, WebTarget::Experiment).toString(), QStringLiteral("https://quant.nevatal.id/research"));
    QCOMPARE(webUrl(base, WebTarget::Model).toString(), QStringLiteral("https://quant.nevatal.id/models"));

    // The base is normalised as the API's is: trailing slashes and paths are dropped.
    QCOMPARE(webUrl(QStringLiteral("https://quant.nevatal.id/"), WebTarget::Model, QStringLiteral("m")).toString(),
             QStringLiteral("https://quant.nevatal.id/models/m"));
    QCOMPARE(webUrl(QStringLiteral("http://localhost:8000/api/v1"), WebTarget::Model, QStringLiteral("m")).toString(),
             QStringLiteral("http://localhost:8000/models/m"));
    QCOMPARE(webUrl(QStringLiteral("quant.example.org"), WebTarget::ModelRegistry).toString(),
             QStringLiteral("https://quant.example.org/models"));

    // Ids are encoded: they cannot add path segments, queries or fragments.
    const QUrl odd = webUrl(base, WebTarget::Experiment, QStringLiteral("a/b?c#d e"));
    QCOMPARE(odd.toString(QUrl::FullyEncoded), QStringLiteral("https://quant.nevatal.id/research/a%2Fb%3Fc%23d%20e"));
    QVERIFY(odd.query().isEmpty());
    QVERIFY(odd.fragment().isEmpty());
    const QUrl oddQuery = webUrl(base, WebTarget::Dataset, QStringLiteral("x&y=z#w"));
    QCOMPARE(oddQuery.toString(QUrl::FullyEncoded), QStringLiteral("https://quant.nevatal.id/data-lab?dataset=x%26y%3Dz%23w"));

    // Only http(s) web addresses are produced; anything else is no link at all.
    QVERIFY(!webUrl(QStringLiteral("file:///etc/passwd"), WebTarget::Model, QStringLiteral("m")).isValid());
    QVERIFY(!webUrl(QStringLiteral("ftp://quant.example.org"), WebTarget::Model, QStringLiteral("m")).isValid());
    QVERIFY(!webUrl(QString(), WebTarget::Model, QStringLiteral("m")).isEmpty()); // the default server
}

// ---------------------------------------------------------------- states and service

void TestLabs::mapsResponseStates()
{
    ApiResponse offline;
    offline.networkError = QStringLiteral("Connection refused");
    LabStatus status = LabStatus::fromResponse(offline);
    QCOMPARE(status.state, LoadState::Offline);
    QVERIFY(!status.ok());
    QVERIFY(!status.message.isEmpty());

    ApiResponse unauthorized;
    unauthorized.status = 401;
    unauthorized.json = QJsonDocument(QJsonObject{{QStringLiteral("detail"), QStringLiteral("Not signed in")}});
    status = LabStatus::fromResponse(unauthorized);
    QCOMPARE(status.state, LoadState::SignIn);
    QVERIFY(status.message.contains(QStringLiteral("Sign in")));

    ApiResponse notFound;
    notFound.status = 404;
    notFound.raw = fixtureBytes(QStringLiteral("error_not_found.json"));
    notFound.json = QJsonDocument::fromJson(notFound.raw);
    status = LabStatus::fromResponse(notFound);
    QCOMPARE(status.state, LoadState::NotFound);
    QVERIFY(status.message.contains(QStringLiteral("not found"), Qt::CaseInsensitive));

    ApiResponse server;
    server.status = 503;
    status = LabStatus::fromResponse(server);
    QCOMPARE(status.state, LoadState::Error);
    QVERIFY(!status.message.isEmpty());

    ApiResponse html;
    html.status = 200;
    html.raw = QByteArrayLiteral("<html>proxy page</html>");
    status = LabStatus::fromResponse(html);
    QCOMPARE(status.state, LoadState::Error);

    status = LabStatus::fromResponse(okResponse(QStringLiteral("research_models.json")));
    QCOMPARE(status.state, LoadState::Ready);
    QVERIFY(status.ok());
}

void TestLabs::serviceIssuesGetRequestsOnly()
{
    QStringList paths;
    QStringList methods;
    const QMap<QString, QString> fixtures = {
        {QStringLiteral("/research/experiments"), QStringLiteral("research_experiments.json")},
        {QStringLiteral("/research/experiments/e1"), QStringLiteral("research_experiment.json")},
        {QStringLiteral("/research/runs/r1"), QStringLiteral("research_run.json")},
        {QStringLiteral("/research/runs/s1/trials"), QStringLiteral("research_trials.json")},
        {QStringLiteral("/research/models"), QStringLiteral("research_models.json")},
        {QStringLiteral("/research/models/m1"), QStringLiteral("research_model.json")},
        {QStringLiteral("/data/datasets"), QStringLiteral("data_datasets.json")},
        {QStringLiteral("/data/datasets/d1"), QStringLiteral("data_dataset.json")},
        {QStringLiteral("/data/datasets/d1/quality"), QStringLiteral("data_quality.json")},
        {QStringLiteral("/data/datasets/d1/securities"), QStringLiteral("data_securities.json")},
        {QStringLiteral("/data/datasets/d1/securities/syn-sec-0001/series?view=raw"), QStringLiteral("data_series.json")},
        {QStringLiteral("/risk/reports"), QStringLiteral("risk_reports.json")},
        {QStringLiteral("/risk/portfolios"), QStringLiteral("risk_portfolios.json")},
        {QStringLiteral("/risk/reports/k1"), QStringLiteral("risk_report.json")},
        {QStringLiteral("/simulator/markets"), QStringLiteral("market_simulations.json")},
        {QStringLiteral("/simulator/markets/x1"), QStringLiteral("market_simulation.json")},
        {QStringLiteral("/simulator/markets/x1/analytics"), QStringLiteral("market_analytics.json")},
        {QStringLiteral("/simulator/markets/x1/tape?offset=0&limit=200"), QStringLiteral("market_tape.json")},
    };
    LabsService service([&](const ApiRequest& request, LabsService::Handler handler) {
        paths.append(request.path);
        methods.append(request.methodName());
        QVERIFY2(!request.hasBody(), qPrintable(request.path));
        handler(okResponse(fixtures.value(request.path, QStringLiteral("error_not_found.json"))));
    });

    int answered = 0;
    const auto count = [&answered](const auto&, const LabStatus& status) {
        QVERIFY2(status.ok(), qPrintable(status.message));
        ++answered;
    };
    service.experiments([&](const QVector<ExperimentSummary>& list, const LabStatus& status) {
        QCOMPARE(list.size(), 1);
        QCOMPARE(status.state, LoadState::Ready);
        ++answered;
    });
    service.experiment(QStringLiteral("e1"), [&](const ExperimentDetail& detail, const LabStatus& status) {
        QCOMPARE(detail.runs.size(), 2);
        count(detail, status);
    });
    service.run(QStringLiteral("r1"), count);
    service.studyTrials(QStringLiteral("s1"), [&](const StudyTrials& study, const LabStatus& status) {
        QCOMPARE(study.trials.size(), 3);
        count(study, status);
    });
    service.models(count);
    service.model(QStringLiteral("m1"), count);
    service.datasets(count);
    service.dataset(QStringLiteral("d1"), count);
    service.datasetQuality(QStringLiteral("d1"), count);
    service.securities(QStringLiteral("d1"), count);
    service.series(QStringLiteral("d1"), QStringLiteral("syn-sec-0001"), [&](const SecuritySeries& series, const LabStatus& status) {
        QCOMPARE(series.bars.size(), 5);
        count(series, status);
    });
    service.riskReports(count);
    service.riskPortfolios(count);
    service.riskReport(QStringLiteral("k1"), count);
    service.marketSimulations([&](const QVector<MarketSummary>& list, const LabStatus& status) {
        QCOMPARE(list.size(), 1);
        count(list, status);
    });
    service.marketSimulation(QStringLiteral("x1"), count);
    service.marketAnalytics(QStringLiteral("x1"), count);
    service.marketTape(QStringLiteral("x1"), 0, LabsService::TapePageSize, count);

    QCOMPARE(answered, fixtures.size());
    QCOMPARE(paths.size(), fixtures.size());
    for (const QString& path : fixtures.keys())
        QVERIFY2(paths.contains(path), qPrintable(path));
    // Read-only: nothing but GET.
    QCOMPARE(methods.count(QStringLiteral("GET")), methods.size());

    // The service's paths are the API's documented ones.
    QCOMPARE(ApiEndpoints::researchModels(), QStringLiteral("/research/models"));
    QCOMPARE(ApiEndpoints::marketTape(QStringLiteral("x"), 400, 200),
             QStringLiteral("/simulator/markets/x/tape?offset=400&limit=200"));
}

void TestLabs::serviceReportsFailuresAndEmptyLists()
{
    ApiResponse next;
    LabsService service([&](const ApiRequest&, LabsService::Handler handler) { handler(next); });

    // An empty list is a state of its own, so the view can say what to do next.
    next = ApiResponse();
    next.status = 200;
    next.json = QJsonDocument(QJsonObject{{QStringLiteral("experiments"), QJsonArray()}});
    next.raw = next.json.toJson();
    LoadState state = LoadState::Error;
    service.experiments([&](const QVector<ExperimentSummary>& list, const LabStatus& status) {
        QVERIFY(list.isEmpty());
        state = status.state;
    });
    QCOMPARE(state, LoadState::Empty);

    next.json = QJsonDocument(QJsonArray());
    next.raw = next.json.toJson();
    service.marketSimulations([&](const QVector<MarketSummary>&, const LabStatus& status) { state = status.state; });
    QCOMPARE(state, LoadState::Empty);

    next = ApiResponse();
    next.status = 401;
    service.models([&](const QVector<ModelSummary>& list, const LabStatus& status) {
        QVERIFY(list.isEmpty());
        state = status.state;
    });
    QCOMPARE(state, LoadState::SignIn);

    next = ApiResponse();
    next.status = 404;
    next.json = QJsonDocument(QJsonObject{{QStringLiteral("detail"), QStringLiteral("Model not found")}});
    service.model(QStringLiteral("gone"), [&](const ModelDetail& model, const LabStatus& status) {
        QVERIFY(model.id.isEmpty());
        state = status.state;
        QVERIFY(status.message.contains(QStringLiteral("Model not found")));
    });
    QCOMPARE(state, LoadState::NotFound);

    next = ApiResponse();
    next.networkError = QStringLiteral("Host unreachable");
    service.riskReport(QStringLiteral("k"), [&](const RiskReportDetail&, const LabStatus& status) { state = status.state; });
    QCOMPARE(state, LoadState::Offline);

    // A detail whose body is not an object is an error, not an empty object.
    next = ApiResponse();
    next.status = 200;
    next.json = QJsonDocument(QJsonArray{1, 2});
    next.raw = next.json.toJson();
    service.dataset(QStringLiteral("d"), [&](const DatasetDetail&, const LabStatus& status) { state = status.state; });
    QCOMPARE(state, LoadState::Error);
}

void TestLabs::formatsNumbers()
{
    QCOMPARE(Format::percent(0.1234), QStringLiteral("12.34%"));
    QCOMPARE(Format::percent(std::nullopt), QStringLiteral("—"));
    QCOMPARE(Format::signedPercent(0.05), QStringLiteral("+5.00%"));
    QCOMPARE(Format::signedPercent(-0.05), QStringLiteral("-5.00%"));
    QCOMPARE(Format::decimal(1.23456, 3), QStringLiteral("1.235"));
    QCOMPARE(Format::money(17086.48, QStringLiteral("USD")), QStringLiteral("17,086.48 USD"));
    QCOMPARE(Format::bytes(166577), QStringLiteral("162.7 KB"));
    QCOMPARE(Format::shortHash(QStringLiteral("0123456789abcdef0123")), QStringLiteral("0123456789ab"));
    QCOMPARE(Format::instant(QStringLiteral("2026-12-10T10:14:12.870374+00:00")), QStringLiteral("2026-12-10 10:14 UTC"));
    QCOMPARE(Format::instant(QStringLiteral("2020-01-02")), QStringLiteral("2020-01-02"));
    QCOMPARE(Format::clock(1570000), QStringLiteral("00:26:10.000"));
    QCOMPARE(Format::price(9998.0, 100.0), QStringLiteral("99.98"));
    Metrics metrics{{QStringLiteral("sharpe"), -1.2677}, {QStringLiteral("cagr"), -0.1186}, {QStringLiteral("trades"), 12}};
    QCOMPARE(Format::metric(metrics, QStringLiteral("sharpe")), QStringLiteral("-1.27"));
    QCOMPARE(Format::metric(metrics, QStringLiteral("cagr")), QStringLiteral("-11.86%"));
    QCOMPARE(Format::metric(metrics, QStringLiteral("trades")), QStringLiteral("12"));
    QCOMPARE(Format::metric(metrics, QStringLiteral("missing")), QStringLiteral("—"));
    QCOMPARE(Format::metricName(QStringLiteral("max_drawdown")), QStringLiteral("Max drawdown"));
}

QTEST_GUILESS_MAIN(TestLabs)
#include "test_labs.moc"
