#include "labs/LabsModels.h"

#include <QDate>
#include <QDateTime>
#include <QTimeZone>

#include <cmath>

namespace quanta::desktop::labs {

namespace {

// Tolerant readers: a missing key or a value of another type gives the default.

QJsonObject obj(const QJsonValue& value)
{
    return value.isObject() ? value.toObject() : QJsonObject();
}

QJsonArray arr(const QJsonValue& value)
{
    return value.isArray() ? value.toArray() : QJsonArray();
}

QString str(const QJsonObject& object, const QString& key)
{
    const QJsonValue value = object.value(key);
    if (value.isString())
        return value.toString();
    if (value.isDouble())
        return QString::number(value.toDouble(), 'g', 15);
    return {};
}

qint64 integer(const QJsonObject& object, const QString& key, qint64 fallback = 0)
{
    const QJsonValue value = object.value(key);
    if (!value.isDouble())
        return fallback;
    const double number = value.toDouble();
    if (!std::isfinite(number))
        return fallback;
    return static_cast<qint64>(std::llround(number));
}

int integer32(const QJsonObject& object, const QString& key, int fallback = 0)
{
    return static_cast<int>(integer(object, key, fallback));
}

bool boolean(const QJsonObject& object, const QString& key, bool fallback = false)
{
    const QJsonValue value = object.value(key);
    return value.isBool() ? value.toBool() : fallback;
}

std::optional<bool> optionalBool(const QJsonObject& object, const QString& key)
{
    const QJsonValue value = object.value(key);
    if (!value.isBool())
        return std::nullopt;
    return value.toBool();
}

std::optional<double> num(const QJsonObject& object, const QString& key)
{
    return number(object.value(key));
}

Metrics metrics(const QJsonValue& value)
{
    Metrics out;
    const QJsonObject object = obj(value);
    for (auto it = object.constBegin(); it != object.constEnd(); ++it) {
        if (const std::optional<double> parsed = number(it.value()))
            out.insert(it.key(), *parsed);
    }
    return out;
}

QStringList strings(const QJsonValue& value)
{
    QStringList out;
    for (const QJsonValue& item : arr(value)) {
        if (item.isString())
            out.append(item.toString());
    }
    return out;
}

SampleWindow window(const QJsonValue& value)
{
    const QJsonObject object = obj(value);
    SampleWindow out;
    out.start = str(object, QStringLiteral("start"));
    out.end = str(object, QStringLiteral("end"));
    out.bars = integer32(object, QStringLiteral("bars"));
    return out;
}

DataLabel dataLabel(const QJsonObject& object)
{
    DataLabel out;
    const QJsonValue synthetic = object.value(QStringLiteral("synthetic"));
    out.hasSynthetic = synthetic.isBool();
    out.synthetic = synthetic.toBool(false);
    out.label = str(object, QStringLiteral("label"));
    out.origin = str(object, QStringLiteral("origin"));
    return out;
}

/// A compact, readable rendering of a lineage step's recorded fields.
QString describe(const QJsonValue& value)
{
    if (value.isString())
        return value.toString();
    if (value.isBool())
        return value.toBool() ? QStringLiteral("yes") : QStringLiteral("no");
    if (value.isDouble())
        return QString::number(value.toDouble(), 'g', 12);
    if (value.isNull() || value.isUndefined())
        return QStringLiteral("—");
    if (value.isArray()) {
        QStringList parts;
        for (const QJsonValue& item : value.toArray())
            parts.append(describe(item));
        return QStringLiteral("[%1]").arg(parts.join(QStringLiteral(", ")));
    }
    QStringList parts;
    const QJsonObject object = value.toObject();
    for (auto it = object.constBegin(); it != object.constEnd(); ++it)
        parts.append(QStringLiteral("%1: %2").arg(it.key(), describe(it.value())));
    return parts.join(QStringLiteral("; "));
}

} // namespace

// ---------------------------------------------------------------- shared

QJsonArray listFrom(const QJsonDocument& document, const QString& key)
{
    if (document.isArray())
        return document.array();
    return arr(document.object().value(key));
}

QString formatParams(const QJsonObject& params)
{
    QStringList parts;
    for (auto it = params.constBegin(); it != params.constEnd(); ++it) {
        const QJsonValue value = it.value();
        QString text;
        if (value.isDouble())
            text = QString::number(value.toDouble(), 'g', 10);
        else if (value.isString())
            text = value.toString();
        else if (value.isBool())
            text = value.toBool() ? QStringLiteral("true") : QStringLiteral("false");
        else
            continue; // parameters are scalars; a nested value is not one the client knows
        parts.append(QStringLiteral("%1=%2").arg(it.key(), text));
    }
    return parts.join(QStringLiteral(", "));
}

std::optional<double> number(const QJsonValue& value)
{
    if (!value.isDouble())
        return std::nullopt;
    const double parsed = value.toDouble();
    if (!std::isfinite(parsed))
        return std::nullopt;
    return parsed;
}

qint64 epochSeconds(const QString& value)
{
    if (value.isEmpty())
        return 0;
    const QDate date = QDate::fromString(value, Qt::ISODate);
    if (date.isValid() && value.size() == 10)
        return date.startOfDay(QTimeZone::utc()).toSecsSinceEpoch();
    QDateTime when = QDateTime::fromString(value, Qt::ISODateWithMs);
    if (!when.isValid())
        when = QDateTime::fromString(value, Qt::ISODate);
    return when.isValid() ? when.toSecsSinceEpoch() : 0;
}

// ---------------------------------------------------------------- research

ExperimentSummary parseExperimentSummary(const QJsonObject& object)
{
    ExperimentSummary out;
    out.id = str(object, QStringLiteral("id"));
    out.number = integer32(object, QStringLiteral("number"));
    out.title = str(object, QStringLiteral("title"));
    out.strategy = str(object, QStringLiteral("strategy"));
    out.dataset = str(object, QStringLiteral("dataset"));
    out.status = str(object, QStringLiteral("status"));
    out.risk = str(object, QStringLiteral("risk"));
    out.metrics = metrics(object.value(QStringLiteral("metrics")));
    out.runCount = integer32(object, QStringLiteral("run_count"));
    out.active = boolean(object, QStringLiteral("active"));
    out.createdAt = str(object, QStringLiteral("created_at"));
    out.updatedAt = str(object, QStringLiteral("updated_at"));
    return out;
}

QVector<ExperimentSummary> parseExperimentList(const QJsonDocument& document)
{
    QVector<ExperimentSummary> out;
    for (const QJsonValue& value : listFrom(document, QStringLiteral("experiments"))) {
        if (value.isObject())
            out.append(parseExperimentSummary(value.toObject()));
    }
    return out;
}

RunSummary parseRunSummary(const QJsonObject& object)
{
    RunSummary out;
    out.id = str(object, QStringLiteral("id"));
    out.experimentId = str(object, QStringLiteral("experiment_id"));
    out.number = integer32(object, QStringLiteral("number"));
    out.kind = str(object, QStringLiteral("kind"));
    out.rerunOf = str(object, QStringLiteral("rerun_of"));
    out.status = str(object, QStringLiteral("status"));
    out.stage = str(object, QStringLiteral("stage"));
    out.error = str(object, QStringLiteral("error"));
    out.createdAt = str(object, QStringLiteral("created_at"));
    out.startedAt = str(object, QStringLiteral("started_at"));
    out.finishedAt = str(object, QStringLiteral("finished_at"));
    out.durationMs = integer(object, QStringLiteral("duration_ms"), -1);
    const QJsonObject progress = obj(object.value(QStringLiteral("progress")));
    out.progressDone = integer32(progress, QStringLiteral("done"));
    out.progressTotal = integer32(progress, QStringLiteral("total"), -1);
    const QJsonObject summary = obj(object.value(QStringLiteral("summary")));
    out.risk = str(summary, QStringLiteral("risk"));
    out.valid = optionalBool(summary, QStringLiteral("valid"));
    out.configurations = integer32(summary, QStringLiteral("configurations"));
    out.metrics = metrics(summary.value(QStringLiteral("metrics")));
    const QJsonObject strategy = obj(object.value(QStringLiteral("strategy")));
    out.strategyName = str(strategy, QStringLiteral("name"));
    out.strategyVersion = integer32(strategy, QStringLiteral("version"));
    return out;
}

namespace {

RunProvenance parseProvenance(const QJsonValue& value)
{
    RunProvenance out;
    if (!value.isObject())
        return out;
    const QJsonObject object = value.toObject();
    out.present = !object.isEmpty();
    out.quantaVersion = str(object, QStringLiteral("quanta_version"));
    const QJsonObject engine = obj(object.value(QStringLiteral("engine")));
    out.engineName = str(engine, QStringLiteral("name"));
    out.engineVersion = str(engine, QStringLiteral("version"));
    out.engineSha256 = str(engine, QStringLiteral("sha256"));
    out.environmentSha256 = str(obj(object.value(QStringLiteral("environment"))), QStringLiteral("sha256"));
    out.runtime = str(object, QStringLiteral("runtime"));
    out.gitCommit = str(object, QStringLiteral("git_commit"));
    out.codeRevisionSource = str(object, QStringLiteral("code_revision_source"));
    out.configSha256 = str(object, QStringLiteral("config_sha256"));
    out.resultSha256 = str(object, QStringLiteral("result_sha256"));
    out.configurations = integer32(object, QStringLiteral("configurations"));
    out.priorTrials = integer32(object, QStringLiteral("prior_trials"));
    out.datasetSeed = integer(obj(object.value(QStringLiteral("seeds"))), QStringLiteral("dataset"), -1);

    const QJsonObject dataset = obj(object.value(QStringLiteral("dataset")));
    DatasetProvenance& d = out.dataset;
    d.kind = str(dataset, QStringLiteral("kind"));
    d.key = str(dataset, QStringLiteral("key"));
    d.label = str(dataset, QStringLiteral("label"));
    d.source = str(dataset, QStringLiteral("source"));
    d.versionId = str(dataset, QStringLiteral("version_id"));
    d.version = integer32(dataset, QStringLiteral("version"));
    d.versionSha256 = str(dataset, QStringLiteral("version_sha256"));
    d.sha256 = str(dataset, QStringLiteral("sha256"));
    d.bars = integer32(dataset, QStringLiteral("bars"));
    d.start = str(dataset, QStringLiteral("start"));
    d.end = str(dataset, QStringLiteral("end"));
    d.pinned = boolean(dataset, QStringLiteral("pinned"));
    const QJsonValue synthetic = dataset.value(QStringLiteral("synthetic"));
    d.hasSynthetic = synthetic.isBool();
    d.synthetic = synthetic.toBool(false);

    const QJsonObject strategy = obj(object.value(QStringLiteral("strategy")));
    out.strategyName = str(strategy, QStringLiteral("name"));
    out.strategyVersion = integer32(strategy, QStringLiteral("version"));
    out.strategySha256 = str(strategy, QStringLiteral("sha256"));
    return out;
}

RunValidation parseValidation(const QJsonObject& validation)
{
    RunValidation out;
    const QJsonValue trainTestValue = validation.value(QStringLiteral("train_test"));
    if (trainTestValue.isObject()) {
        const QJsonObject trainTest = trainTestValue.toObject();
        out.hasTrainTest = true;
        out.trainTestStatus = str(trainTest, QStringLiteral("status"));
        out.split = num(trainTest, QStringLiteral("split"));
        out.inSample = window(trainTest.value(QStringLiteral("in_sample")));
        out.outOfSample = window(trainTest.value(QStringLiteral("out_of_sample")));
        const QJsonObject base = obj(trainTest.value(QStringLiteral("base")));
        out.baseParams = formatParams(obj(base.value(QStringLiteral("params"))));
        out.baseInSample = metrics(base.value(QStringLiteral("in_sample")));
        out.baseOutOfSample = metrics(base.value(QStringLiteral("out_of_sample")));
        const QJsonObject selected = obj(trainTest.value(QStringLiteral("selected")));
        out.selectedParams = formatParams(obj(selected.value(QStringLiteral("params"))));
        out.selectedInSample = metrics(selected.value(QStringLiteral("in_sample")));
        out.selectedOutOfSample = metrics(selected.value(QStringLiteral("out_of_sample")));
    }
    const QJsonValue walkValue = validation.value(QStringLiteral("walk_forward"));
    if (walkValue.isObject()) {
        const QJsonObject walk = walkValue.toObject();
        out.hasWalkForward = true;
        out.walkForwardStatus = str(walk, QStringLiteral("status"));
        out.walkForwardMode = str(walk, QStringLiteral("mode"));
        out.walkForwardOutOfSample = window(walk.value(QStringLiteral("out_of_sample")));
        const QJsonObject aggregate = obj(walk.value(QStringLiteral("aggregate")));
        out.meanInSampleSharpe = num(aggregate, QStringLiteral("mean_in_sample_sharpe"));
        out.walkForwardOutOfSampleMetrics = metrics(aggregate.value(QStringLiteral("out_of_sample")));
        for (const QJsonValue& item : arr(walk.value(QStringLiteral("folds")))) {
            const QJsonObject fold = obj(item);
            WalkForwardFold parsed;
            parsed.fold = integer32(fold, QStringLiteral("fold"));
            parsed.train = window(fold.value(QStringLiteral("train")));
            parsed.test = window(fold.value(QStringLiteral("test")));
            parsed.params = formatParams(obj(fold.value(QStringLiteral("params"))));
            parsed.inSampleSharpe = num(fold, QStringLiteral("in_sample_sharpe"));
            parsed.outOfSampleSharpe = num(fold, QStringLiteral("out_of_sample_sharpe"));
            parsed.outOfSampleReturn = num(fold, QStringLiteral("out_of_sample_return"));
            out.folds.append(parsed);
        }
    }
    return out;
}

LineageLink lineageLink(const QJsonObject& object)
{
    LineageLink out;
    out.id = str(object, QStringLiteral("id"));
    out.number = integer32(object, QStringLiteral("number"));
    out.title = str(object, QStringLiteral("title"));
    out.relation = str(object, QStringLiteral("relation"));
    return out;
}

} // namespace

RunDetail parseRunDetail(const QJsonObject& object)
{
    RunDetail out;
    out.summary = parseRunSummary(object);
    out.provenance = parseProvenance(object.value(QStringLiteral("provenance")));
    const QJsonObject results = obj(object.value(QStringLiteral("results")));
    out.validation = parseValidation(obj(results.value(QStringLiteral("validation"))));
    out.lookahead = str(obj(results.value(QStringLiteral("lookahead"))), QStringLiteral("status"));
    out.dataset = window(results.value(QStringLiteral("dataset")));
    return out;
}

ExperimentDetail parseExperimentDetail(const QJsonObject& object)
{
    ExperimentDetail out;
    out.summary = parseExperimentSummary(object);
    out.hypothesis = str(object, QStringLiteral("hypothesis"));
    out.hypothesisRegisteredAt = str(object, QStringLiteral("hypothesis_registered_at"));
    out.hypothesisLocked = boolean(object, QStringLiteral("hypothesis_locked"));
    const QJsonObject spec = obj(object.value(QStringLiteral("spec")));
    out.specDatasetKind = str(obj(spec.value(QStringLiteral("dataset"))), QStringLiteral("kind"));
    const QJsonObject lifecycle = obj(object.value(QStringLiteral("lifecycle")));
    out.lifecycleStatus = str(lifecycle, QStringLiteral("status"));
    for (const QJsonValue& item : arr(lifecycle.value(QStringLiteral("steps")))) {
        const QJsonObject step = obj(item);
        out.lifecycleSteps.append({str(step, QStringLiteral("label")), boolean(step, QStringLiteral("done"))});
    }
    const QJsonObject quality = obj(object.value(QStringLiteral("quality")));
    if (const std::optional<double> score = num(quality, QStringLiteral("score")))
        out.qualityScore = static_cast<int>(std::lround(*score));
    out.decision = str(obj(object.value(QStringLiteral("notebook"))), QStringLiteral("decision"));
    for (const QJsonValue& item : arr(object.value(QStringLiteral("runs")))) {
        if (item.isObject())
            out.runs.append(parseRunSummary(item.toObject()));
    }
    out.activeRunId = str(obj(object.value(QStringLiteral("active_run"))), QStringLiteral("id"));
    const QJsonValue current = object.value(QStringLiteral("current"));
    if (current.isObject() && !current.toObject().isEmpty()) {
        out.hasCurrent = true;
        out.current = parseRunDetail(current.toObject());
    }
    const QJsonValue parent = object.value(QStringLiteral("parent"));
    if (parent.isObject())
        out.parent = lineageLink(parent.toObject());
    for (const QJsonValue& item : arr(object.value(QStringLiteral("children")))) {
        if (item.isObject())
            out.children.append(lineageLink(item.toObject()));
    }
    for (const QJsonValue& item : arr(object.value(QStringLiteral("strategy_versions")))) {
        const QJsonObject version = obj(item);
        out.strategyVersions.append({integer32(version, QStringLiteral("version")),
                                     str(version, QStringLiteral("sha256")),
                                     str(version, QStringLiteral("created_at"))});
    }
    return out;
}

StudyTrials parseStudyTrials(const QJsonObject& object)
{
    StudyTrials out;
    const QJsonObject run = obj(object.value(QStringLiteral("run")));
    out.run = parseRunSummary(run);
    const QJsonObject results = obj(run.value(QStringLiteral("results")));
    const QJsonObject study = obj(object.value(QStringLiteral("study")));

    out.algorithm = str(results, QStringLiteral("algorithm"));
    if (out.algorithm.isEmpty())
        out.algorithm = str(study, QStringLiteral("algorithm"));
    const QJsonObject objective = obj(results.value(QStringLiteral("objective")));
    out.objectiveMetric = str(objective, QStringLiteral("metric"));
    if (out.objectiveMetric.isEmpty())
        out.objectiveMetric = str(study, QStringLiteral("objective"));
    out.objectiveDirection = str(objective, QStringLiteral("direction"));
    out.objectiveLabel = str(objective, QStringLiteral("label"));
    const QJsonObject selection = obj(results.value(QStringLiteral("selection")));
    out.selectionMode = str(selection, QStringLiteral("mode"));
    out.validationWindow = window(selection.value(QStringLiteral("validation")));
    out.testWindow = window(selection.value(QStringLiteral("test")));
    out.maxTrials = integer32(study, QStringLiteral("max_trials"));
    const QJsonObject counts = obj(results.value(QStringLiteral("trials")));
    for (auto it = counts.constBegin(); it != counts.constEnd(); ++it) {
        if (it.value().isDouble())
            out.counts.insert(it.key(), static_cast<int>(it.value().toDouble()));
    }

    const QJsonValue bestValue = results.value(QStringLiteral("best"));
    if (bestValue.isObject()) {
        const QJsonObject best = bestValue.toObject();
        out.hasBest = true;
        out.bestNumber = integer32(best, QStringLiteral("number"), -1);
        out.bestParams = formatParams(obj(best.value(QStringLiteral("params"))));
        out.bestValue = num(best, QStringLiteral("value"));
        out.bestInSample = metrics(best.value(QStringLiteral("selection")));
        out.bestOutOfSample = metrics(best.value(QStringLiteral("out_of_sample")));
        out.bestCausal = optionalBool(best, QStringLiteral("causal"));
    }

    for (const QJsonValue& item : arr(object.value(QStringLiteral("trials")))) {
        const QJsonObject trial = obj(item);
        Trial parsed;
        parsed.number = integer32(trial, QStringLiteral("number"));
        parsed.status = str(trial, QStringLiteral("status"));
        parsed.value = num(trial, QStringLiteral("value"));
        parsed.params = formatParams(obj(trial.value(QStringLiteral("params"))));
        parsed.metrics = metrics(trial.value(QStringLiteral("metrics")));
        parsed.feasible = boolean(trial, QStringLiteral("feasible"), true);
        parsed.error = str(trial, QStringLiteral("error"));
        out.trials.append(parsed);
    }
    return out;
}

// ---------------------------------------------------------------- model registry

QVector<ModelSummary> parseModelList(const QJsonDocument& document)
{
    QVector<ModelSummary> out;
    for (const QJsonValue& value : listFrom(document, QStringLiteral("models"))) {
        if (!value.isObject())
            continue;
        const QJsonObject object = value.toObject();
        ModelSummary model;
        model.id = str(object, QStringLiteral("id"));
        model.name = str(object, QStringLiteral("name"));
        model.description = str(object, QStringLiteral("description"));
        model.createdAt = str(object, QStringLiteral("created_at"));
        model.versions = integer32(object, QStringLiteral("versions"));
        const QJsonObject latest = obj(object.value(QStringLiteral("latest")));
        model.latestVersion = integer32(latest, QStringLiteral("version"));
        model.latestStage = str(latest, QStringLiteral("stage"));
        model.latestCreatedAt = str(latest, QStringLiteral("created_at"));
        const QJsonObject holders = obj(object.value(QStringLiteral("holders")));
        model.stagingVersion = integer32(holders, QStringLiteral("staging"));
        model.productionReadyVersion = integer32(holders, QStringLiteral("production_ready"));
        model.synthetic = boolean(object, QStringLiteral("synthetic"));
        out.append(model);
    }
    return out;
}

namespace {

ModelVersion parseModelVersion(const QJsonObject& object)
{
    ModelVersion out;
    out.id = str(object, QStringLiteral("id"));
    out.version = integer32(object, QStringLiteral("version"));
    out.stage = str(object, QStringLiteral("stage"));
    out.allowed = strings(object.value(QStringLiteral("allowed")));
    out.note = str(object, QStringLiteral("note"));
    out.selection = str(object, QStringLiteral("selection"));
    out.parameters = formatParams(obj(object.value(QStringLiteral("parameters"))));
    out.synthetic = boolean(object, QStringLiteral("synthetic"));
    out.createdAt = str(object, QStringLiteral("created_at"));

    const QJsonObject experiment = obj(object.value(QStringLiteral("experiment")));
    out.experimentId = str(experiment, QStringLiteral("id"));
    out.experimentNumber = integer32(experiment, QStringLiteral("number"));
    out.experimentTitle = str(experiment, QStringLiteral("title"));
    const QJsonObject run = obj(object.value(QStringLiteral("run")));
    out.runId = str(run, QStringLiteral("id"));
    out.runNumber = integer32(run, QStringLiteral("number"));
    out.runKind = str(run, QStringLiteral("kind"));
    const QJsonValue trial = object.value(QStringLiteral("trial"));
    if (trial.isObject())
        out.trialNumber = integer32(trial.toObject(), QStringLiteral("number"), -1);
    else if (trial.isDouble())
        out.trialNumber = static_cast<int>(trial.toDouble());

    const QJsonObject dataset = obj(object.value(QStringLiteral("dataset")));
    out.datasetLabel = str(dataset, QStringLiteral("label"));
    out.datasetSource = str(dataset, QStringLiteral("source"));
    out.datasetSha256 = str(dataset, QStringLiteral("sha256"));
    out.datasetVersion = integer32(dataset, QStringLiteral("version"));
    out.datasetSynthetic = boolean(dataset, QStringLiteral("synthetic"), out.synthetic);
    const QJsonObject strategy = obj(object.value(QStringLiteral("strategy")));
    out.strategyName = str(strategy, QStringLiteral("name"));
    out.strategyVersion = integer32(strategy, QStringLiteral("version"));
    out.strategySha256 = str(strategy, QStringLiteral("sha256"));
    const QJsonObject code = obj(object.value(QStringLiteral("code_revision")));
    out.codeCommit = str(code, QStringLiteral("commit"));
    out.codeSource = str(code, QStringLiteral("source"));
    out.environmentSha256 = str(obj(object.value(QStringLiteral("environment"))), QStringLiteral("sha256"));
    out.evaluationSha256 = str(object, QStringLiteral("evaluation_sha256"));

    const QJsonObject evaluation = obj(object.value(QStringLiteral("evaluation")));
    out.inSample = metrics(evaluation.value(QStringLiteral("in_sample")));
    const QJsonValue oos = evaluation.value(QStringLiteral("out_of_sample"));
    if (oos.isObject()) {
        const QJsonObject result = oos.toObject();
        out.hasOutOfSample = true;
        out.outOfSample.source = str(result, QStringLiteral("source"));
        out.outOfSample.label = str(result, QStringLiteral("label"));
        out.outOfSample.bars = integer32(result, QStringLiteral("bars"));
        out.outOfSample.span = window(result.value(QStringLiteral("span")));
        out.outOfSample.metrics = metrics(result.value(QStringLiteral("metrics")));
    }
    out.risk = str(evaluation, QStringLiteral("risk"));
    out.pbo = num(evaluation, QStringLiteral("pbo"));
    out.deflatedSharpe = num(obj(evaluation.value(QStringLiteral("deflated_sharpe"))), QStringLiteral("dsr"));
    out.lookAheadPassed = optionalBool(obj(evaluation.value(QStringLiteral("look_ahead"))), QStringLiteral("passed"));

    const QJsonObject approval = obj(object.value(QStringLiteral("approval")));
    out.approvalReady = boolean(approval, QStringLiteral("ready"));
    out.approvalReasons = strings(approval.value(QStringLiteral("reasons")));
    return out;
}

StageEvent parseStageEvent(const QJsonObject& object)
{
    StageEvent out;
    out.number = integer32(object, QStringLiteral("number"));
    out.version = integer32(object, QStringLiteral("version"));
    out.kind = str(object, QStringLiteral("kind"));
    out.from = str(object, QStringLiteral("from"));
    out.to = str(object, QStringLiteral("to"));
    out.actor = str(object, QStringLiteral("actor"));
    out.reason = str(object, QStringLiteral("reason"));
    out.createdAt = str(object, QStringLiteral("created_at"));
    return out;
}

} // namespace

ModelDetail parseModelDetail(const QJsonObject& object)
{
    ModelDetail out;
    out.id = str(object, QStringLiteral("id"));
    out.name = str(object, QStringLiteral("name"));
    out.description = str(object, QStringLiteral("description"));
    out.createdAt = str(object, QStringLiteral("created_at"));
    out.notice = str(object, QStringLiteral("notice"));
    out.minOosBars = integer32(obj(object.value(QStringLiteral("gate"))), QStringLiteral("min_oos_bars"));
    const QJsonObject holders = obj(object.value(QStringLiteral("holders")));
    out.stagingVersion = integer32(holders, QStringLiteral("staging"));
    out.productionReadyVersion = integer32(holders, QStringLiteral("production_ready"));
    const QJsonObject rollback = obj(object.value(QStringLiteral("rollback")));
    const auto rollbackVersion = [&rollback](const QString& stage) {
        const QJsonValue value = rollback.value(stage);
        if (value.isDouble())
            return static_cast<int>(value.toDouble());
        return integer32(obj(value), QStringLiteral("version"));
    };
    out.stagingRollback = rollbackVersion(QStringLiteral("staging"));
    out.productionReadyRollback = rollbackVersion(QStringLiteral("production_ready"));
    for (const QJsonValue& item : arr(object.value(QStringLiteral("versions")))) {
        if (item.isObject())
            out.versions.append(parseModelVersion(item.toObject()));
    }
    for (const QJsonValue& item : arr(object.value(QStringLiteral("history")))) {
        if (item.isObject())
            out.history.append(parseStageEvent(item.toObject()));
    }
    return out;
}

// ---------------------------------------------------------------- data lab

namespace {

DatasetSummary parseDatasetSummary(const QJsonObject& object)
{
    DatasetSummary out;
    out.id = str(object, QStringLiteral("id"));
    out.name = str(object, QStringLiteral("name"));
    out.kind = str(object, QStringLiteral("kind"));
    out.source = str(object, QStringLiteral("source"));
    out.createdAt = str(object, QStringLiteral("created_at"));
    const QJsonValue versions = object.value(QStringLiteral("versions"));
    out.versions = versions.isArray() ? static_cast<int>(versions.toArray().size()) : integer32(object, QStringLiteral("versions"));
    out.latestVersion = integer32(object, QStringLiteral("number"));
    const QJsonObject version = obj(object.value(QStringLiteral("version")));
    out.latestSha256 = str(version, QStringLiteral("sha256"));
    if (out.latestVersion == 0)
        out.latestVersion = integer32(version, QStringLiteral("version"));
    out.size = integer(object, QStringLiteral("size"), -1);
    out.start = str(object, QStringLiteral("start"));
    out.end = str(object, QStringLiteral("end"));
    out.quality = str(object, QStringLiteral("quality"));
    for (const QJsonValue& parent : arr(object.value(QStringLiteral("parents")))) {
        if (parent.isString())
            out.parents.append(parent.toString());
        else if (parent.isObject())
            out.parents.append(str(parent.toObject(), QStringLiteral("dataset_id")));
    }
    out.data = dataLabel(object);
    return out;
}

DatasetVersion parseDatasetVersion(const QJsonObject& object)
{
    DatasetVersion out;
    out.number = integer32(object, QStringLiteral("number"));
    out.versionId = str(object, QStringLiteral("version_id"));
    out.key = str(object, QStringLiteral("key"));
    out.sha256 = str(object, QStringLiteral("sha256"));
    out.kind = str(object, QStringLiteral("kind"));
    out.createdAt = str(object, QStringLiteral("created_at"));
    const QJsonObject meta = obj(object.value(QStringLiteral("meta")));
    out.label = str(meta, QStringLiteral("label"));
    out.source = str(meta, QStringLiteral("source"));
    out.synthetic = boolean(meta, QStringLiteral("synthetic"));
    const QJsonObject bars = obj(meta.value(QStringLiteral("bars")));
    out.rows = integer(bars, QStringLiteral("rows"), -1);
    out.size = integer(bars, QStringLiteral("size"), integer(meta, QStringLiteral("size"), -1));
    out.start = str(meta, QStringLiteral("start"));
    out.end = str(meta, QStringLiteral("end"));
    out.universes = strings(meta.value(QStringLiteral("universes")));
    const QJsonObject lineage = obj(object.value(QStringLiteral("lineage")));
    out.lineageSource = str(lineage, QStringLiteral("source"));
    out.sourceIds = strings(lineage.value(QStringLiteral("source_ids")));
    for (const QJsonValue& item : arr(lineage.value(QStringLiteral("parents")))) {
        const QJsonObject parent = obj(item);
        const QString key = str(parent, QStringLiteral("key"));
        const int version = integer32(parent, QStringLiteral("version"));
        out.parents.append(version > 0 ? QStringLiteral("%1 v%2").arg(key).arg(version) : key);
    }
    out.codeRevision = str(lineage, QStringLiteral("code_revision"));
    out.adjustment = str(lineage, QStringLiteral("adjustment"));
    for (const QJsonValue& item : arr(lineage.value(QStringLiteral("steps")))) {
        const QJsonObject step = obj(item);
        LineageStep parsed;
        parsed.step = str(step, QStringLiteral("step"));
        QJsonObject rest = step;
        rest.remove(QStringLiteral("step"));
        parsed.details = describe(rest);
        out.steps.append(parsed);
    }
    return out;
}

QualityResult parseQualityResult(const QJsonObject& object)
{
    QualityResult out;
    out.id = str(object, QStringLiteral("id"));
    out.versionId = str(object, QStringLiteral("version_id"));
    out.status = str(object, QStringLiteral("status"));
    out.trigger = str(object, QStringLiteral("trigger"));
    out.createdAt = str(object, QStringLiteral("created_at"));
    out.configSha256 = str(object, QStringLiteral("config_sha256"));
    for (const QJsonValue& item : arr(object.value(QStringLiteral("rules")))) {
        const QJsonObject rule = obj(item);
        QualityRule parsed;
        parsed.id = str(rule, QStringLiteral("id"));
        parsed.label = str(rule, QStringLiteral("label"));
        parsed.description = str(rule, QStringLiteral("description"));
        parsed.severity = str(rule, QStringLiteral("severity"));
        parsed.status = str(rule, QStringLiteral("status"));
        parsed.count = integer32(rule, QStringLiteral("count"));
        out.rules.append(parsed);
    }
    out.data = dataLabel(object);
    return out;
}

} // namespace

QVector<DatasetSummary> parseDatasetList(const QJsonDocument& document)
{
    QVector<DatasetSummary> out;
    for (const QJsonValue& value : listFrom(document, QStringLiteral("datasets"))) {
        if (value.isObject())
            out.append(parseDatasetSummary(value.toObject()));
    }
    return out;
}

DatasetDetail parseDatasetDetail(const QJsonObject& object)
{
    DatasetDetail out;
    out.summary = parseDatasetSummary(object);
    out.schemaVersion = integer32(object, QStringLiteral("schema_version"));
    for (const QJsonValue& item : arr(object.value(QStringLiteral("versions")))) {
        if (item.isObject())
            out.versions.append(parseDatasetVersion(item.toObject()));
    }
    if (!out.versions.isEmpty()) {
        const DatasetVersion& latest = out.versions.last();
        if (out.summary.latestVersion == 0)
            out.summary.latestVersion = latest.number;
        if (out.summary.latestSha256.isEmpty())
            out.summary.latestSha256 = latest.sha256;
        if (out.summary.size < 0)
            out.summary.size = latest.size;
        if (out.summary.start.isEmpty())
            out.summary.start = latest.start;
        if (out.summary.end.isEmpty())
            out.summary.end = latest.end;
    }
    for (const QJsonValue& item : arr(object.value(QStringLiteral("quality")))) {
        if (item.isObject())
            out.quality.append(parseQualityResult(item.toObject()));
    }
    if (out.summary.quality.isEmpty() && !out.quality.isEmpty())
        out.summary.quality = out.quality.first().status;
    return out;
}

QVector<QualityResult> parseQualityResults(const QJsonDocument& document)
{
    QVector<QualityResult> out;
    for (const QJsonValue& value : listFrom(document, QStringLiteral("results"))) {
        if (value.isObject())
            out.append(parseQualityResult(value.toObject()));
    }
    return out;
}

QVector<Security> parseSecurities(const QJsonDocument& document)
{
    QVector<Security> out;
    for (const QJsonValue& value : listFrom(document, QStringLiteral("securities"))) {
        const QJsonObject object = obj(value);
        if (object.isEmpty())
            continue;
        Security security;
        security.id = str(object, QStringLiteral("security_id"));
        security.name = str(object, QStringLiteral("name"));
        security.ticker = str(object, QStringLiteral("ticker"));
        security.status = str(object, QStringLiteral("status"));
        security.currency = str(object, QStringLiteral("currency"));
        security.assetClass = str(object, QStringLiteral("asset_class"));
        security.listedOn = str(object, QStringLiteral("listed_on"));
        security.delistedOn = str(object, QStringLiteral("delisted_on"));
        out.append(security);
    }
    return out;
}

SecuritySeries parseSeries(const QJsonObject& object)
{
    SecuritySeries out;
    out.datasetId = str(object, QStringLiteral("dataset_id"));
    out.securityId = str(object, QStringLiteral("security_id"));
    out.view = str(object, QStringLiteral("view"));
    out.methodology = str(object, QStringLiteral("methodology"));
    out.version = integer32(obj(object.value(QStringLiteral("version"))), QStringLiteral("version"));
    for (const QJsonValue& item : arr(object.value(QStringLiteral("bars")))) {
        const QJsonObject bar = obj(item);
        SeriesBar parsed;
        const QJsonValue time = bar.value(QStringLiteral("time"));
        if (time.isDouble()) {
            parsed.time = static_cast<qint64>(time.toDouble());
        } else {
            parsed.date = time.toString();
            parsed.time = epochSeconds(parsed.date);
        }
        parsed.open = num(bar, QStringLiteral("open")).value_or(0.0);
        parsed.high = num(bar, QStringLiteral("high")).value_or(0.0);
        parsed.low = num(bar, QStringLiteral("low")).value_or(0.0);
        parsed.close = num(bar, QStringLiteral("close")).value_or(0.0);
        parsed.volume = num(bar, QStringLiteral("volume")).value_or(0.0);
        out.bars.append(parsed);
    }
    out.data = dataLabel(object);
    return out;
}

// ---------------------------------------------------------------- risk lab

namespace {

RiskReportSummary parseRiskSummary(const QJsonObject& object)
{
    RiskReportSummary out;
    out.id = str(object, QStringLiteral("id"));
    out.portfolioId = str(object, QStringLiteral("portfolio_id"));
    out.scenarioId = str(object, QStringLiteral("scenario_id"));
    out.createdAt = str(object, QStringLiteral("created_at"));
    out.configSha256 = str(object, QStringLiteral("config_sha256"));
    out.seed = integer(object, QStringLiteral("seed"), -1);
    out.nature = str(object, QStringLiteral("nature"));
    out.disclaimer = str(object, QStringLiteral("disclaimer"));
    out.data = dataLabel(object);
    out.headline = metrics(object.value(QStringLiteral("headline")));
    return out;
}

void appendVarRows(QVector<VarRow>& rows, const QString& method, const QJsonObject& section)
{
    const QString status = str(section, QStringLiteral("status"));
    for (const QJsonValue& item : arr(section.value(QStringLiteral("risk")))) {
        const QJsonObject risk = obj(item);
        VarRow row;
        row.method = method;
        row.status = status;
        row.confidence = num(risk, QStringLiteral("confidence")).value_or(0.0);
        row.var = num(risk, QStringLiteral("var"));
        row.es = num(risk, QStringLiteral("es"));
        row.varAmount = num(risk, QStringLiteral("var_amount"));
        row.esAmount = num(risk, QStringLiteral("es_amount"));
        rows.append(row);
    }
}

QVector<QPair<QString, QString>> textPairs(const QJsonValue& value)
{
    QVector<QPair<QString, QString>> out;
    const QJsonObject object = obj(value);
    for (auto it = object.constBegin(); it != object.constEnd(); ++it) {
        if (it.value().isString()) // prose entries only; other shapes are not ones the client knows
            out.append({it.key(), it.value().toString()});
    }
    return out;
}

} // namespace

QVector<RiskReportSummary> parseRiskReportList(const QJsonDocument& document)
{
    QVector<RiskReportSummary> out;
    for (const QJsonValue& value : listFrom(document, QStringLiteral("reports"))) {
        if (value.isObject())
            out.append(parseRiskSummary(value.toObject()));
    }
    return out;
}

QVector<RiskPortfolio> parseRiskPortfolios(const QJsonDocument& document)
{
    QVector<RiskPortfolio> out;
    for (const QJsonValue& value : listFrom(document, QStringLiteral("portfolios"))) {
        const QJsonObject object = obj(value);
        if (object.isEmpty())
            continue;
        RiskPortfolio portfolio;
        portfolio.id = str(object, QStringLiteral("id"));
        portfolio.name = str(object, QStringLiteral("name"));
        portfolio.baseCurrency = str(object, QStringLiteral("base_currency"));
        portfolio.nav = num(object, QStringLiteral("nav"));
        const QJsonValue positions = object.value(QStringLiteral("positions"));
        portfolio.positions = positions.isArray() ? static_cast<int>(positions.toArray().size())
                                                  : integer32(object, QStringLiteral("positions"));
        portfolio.data = dataLabel(object);
        out.append(portfolio);
    }
    return out;
}

RiskReportDetail parseRiskReport(const QJsonObject& object)
{
    RiskReportDetail out;
    out.summary = parseRiskSummary(object);
    const QJsonObject results = obj(object.value(QStringLiteral("results")));
    // The results repeat the labels; they fill in anything the top level lacks.
    if (out.summary.nature.isEmpty())
        out.summary.nature = str(results, QStringLiteral("nature"));
    if (out.summary.disclaimer.isEmpty())
        out.summary.disclaimer = str(results, QStringLiteral("disclaimer"));
    if (!out.summary.data.hasSynthetic)
        out.summary.data = dataLabel(results);

    const QJsonObject config = obj(object.value(QStringLiteral("config")));
    out.horizonDays = integer32(config, QStringLiteral("horizon_days"));
    for (const QJsonValue& level : arr(config.value(QStringLiteral("confidence")))) {
        if (const std::optional<double> parsed = number(level))
            out.confidence.append(*parsed);
    }
    out.methods = strings(config.value(QStringLiteral("methods")));

    const QJsonObject provenance = obj(object.value(QStringLiteral("provenance")));
    const QJsonObject portfolioProvenance = obj(provenance.value(QStringLiteral("portfolio")));
    out.portfolioName = str(portfolioProvenance, QStringLiteral("name"));
    out.portfolioSha256 = str(portfolioProvenance, QStringLiteral("sha256"));
    out.scenarioSha256 = str(obj(provenance.value(QStringLiteral("scenario"))), QStringLiteral("sha256"));
    out.codeRevision = str(provenance, QStringLiteral("code_revision"));
    out.execution = str(provenance, QStringLiteral("execution"));

    const QJsonObject portfolio = obj(results.value(QStringLiteral("portfolio")));
    out.nav = num(portfolio, QStringLiteral("nav"));
    out.baseCurrency = str(portfolio, QStringLiteral("base_currency"));
    out.performance = metrics(obj(results.value(QStringLiteral("performance"))).value(QStringLiteral("portfolio")));

    const QJsonObject var = obj(results.value(QStringLiteral("var")));
    if (out.horizonDays == 0)
        out.horizonDays = integer32(var, QStringLiteral("horizon"));
    const QJsonObject methods = obj(var.value(QStringLiteral("methods")));
    QStringList order = out.methods;
    order.removeAll(QStringLiteral("monte_carlo"));
    for (auto it = methods.constBegin(); it != methods.constEnd(); ++it) {
        if (!order.contains(it.key()) && it.key() != QLatin1String("monte_carlo"))
            order.append(it.key());
    }
    for (const QString& method : order) {
        if (methods.contains(method))
            appendVarRows(out.var, method, obj(methods.value(method)));
    }
    const QJsonValue monteCarlo = results.value(QStringLiteral("monte_carlo"));
    if (monteCarlo.isObject())
        appendVarRows(out.var, QStringLiteral("monte_carlo"), monteCarlo.toObject());

    const QJsonValue scenarioValue = results.value(QStringLiteral("scenario"));
    if (scenarioValue.isObject() && !scenarioValue.toObject().isEmpty()) {
        const QJsonObject scenario = scenarioValue.toObject();
        ScenarioResult& s = out.scenario;
        out.hasScenario = !str(scenario, QStringLiteral("name")).isEmpty() || scenario.contains(QStringLiteral("pnl"));
        s.id = str(scenario, QStringLiteral("id"));
        s.name = str(scenario, QStringLiteral("name"));
        s.kind = str(scenario, QStringLiteral("kind"));
        s.nature = str(scenario, QStringLiteral("nature"));
        s.source = str(scenario, QStringLiteral("source"));
        s.shocks = metrics(scenario.value(QStringLiteral("shocks")));
        const QJsonObject units = obj(scenario.value(QStringLiteral("units")));
        for (auto it = units.constBegin(); it != units.constEnd(); ++it) {
            if (it.value().isString())
                s.units.insert(it.key(), it.value().toString());
        }
        s.pnl = num(scenario, QStringLiteral("pnl"));
        s.returnOnNav = num(scenario, QStringLiteral("return_on_nav"));
        s.navAfter = num(scenario, QStringLiteral("nav_after"));
        s.byFactor = metrics(scenario.value(QStringLiteral("by_factor")));
        for (const QJsonValue& item : arr(scenario.value(QStringLiteral("positions")))) {
            const QJsonObject position = obj(item);
            ScenarioPosition parsed;
            parsed.id = str(position, QStringLiteral("id"));
            parsed.marketValue = num(position, QStringLiteral("market_value"));
            parsed.ret = num(position, QStringLiteral("return"));
            parsed.pnl = num(position, QStringLiteral("pnl"));
            s.positions.append(parsed);
        }
    }

    for (const QString& name : {QStringLiteral("factors"), QStringLiteral("liquidity"), QStringLiteral("counterparty")}) {
        const QJsonValue value = results.value(name);
        if (!value.isObject())
            continue;
        const QJsonObject section = value.toObject();
        out.sections.append({name, str(section, QStringLiteral("status")), str(section, QStringLiteral("nature")),
                             str(section, QStringLiteral("label"))});
    }

    const QJsonObject methodology = obj(object.value(QStringLiteral("methodology")));
    out.engine = str(methodology, QStringLiteral("engine"));
    out.estimation = str(methodology, QStringLiteral("estimation"));
    out.methodFormulas = textPairs(methodology.value(QStringLiteral("methods")));
    out.conventions = textPairs(methodology.value(QStringLiteral("conventions")));
    if (out.conventions.isEmpty())
        out.conventions = textPairs(results.value(QStringLiteral("conventions")));
    out.limitations = strings(methodology.value(QStringLiteral("limitations")));
    out.warnings = strings(results.value(QStringLiteral("warnings")));
    return out;
}

// ---------------------------------------------------------------- market simulator

namespace {

void readSimulated(const QJsonObject& object, bool& has, bool& simulated, QString& label)
{
    const QJsonValue value = object.value(QStringLiteral("simulated"));
    has = value.isBool();
    simulated = value.toBool(false);
    label = str(object, QStringLiteral("label"));
}

MarketSummary parseMarketSummary(const QJsonObject& object)
{
    MarketSummary out;
    out.id = str(object, QStringLiteral("id"));
    out.createdAt = str(object, QStringLiteral("created_at"));
    readSimulated(object, out.hasSimulated, out.simulated, out.label);
    out.seed = integer(object, QStringLiteral("seed"), -1);
    out.marketModelVersion = integer32(object, QStringLiteral("market_model_version"));
    out.bookRulesVersion = integer32(object, QStringLiteral("book_rules_version"));
    out.engineAbi = integer32(object, QStringLiteral("engine_abi"));
    out.configSha256 = str(object, QStringLiteral("config_sha256"));
    out.resultSha256 = str(object, QStringLiteral("result_sha256"));
    const QJsonObject headline = obj(object.value(QStringLiteral("headline")));
    out.events = integer(headline, QStringLiteral("events"));
    out.trades = integer(headline, QStringLiteral("trades"));
    out.volume = integer(headline, QStringLiteral("volume"));
    out.vwap = num(headline, QStringLiteral("vwap"));
    out.auctions = integer32(headline, QStringLiteral("auctions"));
    out.agents = integer32(headline, QStringLiteral("agents"));
    const QJsonValue stopped = object.value(QStringLiteral("stopped"));
    if (stopped.isObject())
        out.stopped = str(stopped.toObject(), QStringLiteral("reason"));
    else if (stopped.isString())
        out.stopped = stopped.toString();
    return out;
}

MarketAccount parseAccount(const QJsonObject& object)
{
    MarketAccount out;
    out.participant = integer32(object, QStringLiteral("participant"));
    out.name = str(object, QStringLiteral("name"));
    out.kind = str(object, QStringLiteral("kind"));
    out.position = integer(object, QStringLiteral("position"));
    out.bought = integer(object, QStringLiteral("bought"));
    out.sold = integer(object, QStringLiteral("sold"));
    out.pnlCurrency = num(object, QStringLiteral("pnl_currency"));
    out.fillRate = num(object, QStringLiteral("fill_rate"));
    out.maxAbsInventory = integer(object, QStringLiteral("max_abs_inventory"), -1);
    return out;
}

} // namespace

QVector<MarketSummary> parseMarketList(const QJsonDocument& document)
{
    QVector<MarketSummary> out;
    for (const QJsonValue& value : listFrom(document, QStringLiteral("simulations"))) {
        if (value.isObject())
            out.append(parseMarketSummary(value.toObject()));
    }
    return out;
}

MarketDetail parseMarketDetail(const QJsonObject& object)
{
    MarketDetail out;
    out.summary = parseMarketSummary(object);
    const QJsonObject config = obj(object.value(QStringLiteral("config")));
    const QJsonObject market = obj(config.value(QStringLiteral("market")));
    const std::optional<double> scale = num(market, QStringLiteral("price_scale"));
    out.priceScale = scale && *scale > 0.0 ? *scale : 1.0;
    out.matching = str(market, QStringLiteral("matching"));
    out.continuousSeconds = integer(obj(config.value(QStringLiteral("session"))), QStringLiteral("continuous_s"));
    for (const QJsonValue& item : arr(config.value(QStringLiteral("agents"))))
        out.agentNames.append(str(obj(item), QStringLiteral("name")));
    for (const QJsonValue& item : arr(object.value(QStringLiteral("phases")))) {
        const QJsonObject phase = obj(item);
        out.phases.append({str(phase, QStringLiteral("phase")), str(phase, QStringLiteral("cause")),
                           integer(phase, QStringLiteral("time_ms"))});
    }
    for (const QJsonValue& item : arr(object.value(QStringLiteral("auctions")))) {
        const QJsonObject auction = obj(item);
        MarketAuction parsed;
        parsed.kind = str(auction, QStringLiteral("kind"));
        parsed.rule = str(auction, QStringLiteral("rule"));
        parsed.timeMs = integer(auction, QStringLiteral("time_ms"));
        parsed.price = num(auction, QStringLiteral("price"));
        parsed.reference = num(auction, QStringLiteral("reference"));
        parsed.volume = integer(auction, QStringLiteral("volume"));
        parsed.imbalance = integer(auction, QStringLiteral("imbalance"));
        parsed.orders = integer32(auction, QStringLiteral("orders"));
        out.auctions.append(parsed);
    }
    for (const QJsonValue& item : arr(object.value(QStringLiteral("accounts")))) {
        if (item.isObject())
            out.accounts.append(parseAccount(item.toObject()));
    }
    return out;
}

MarketAnalytics parseMarketAnalytics(const QJsonObject& object)
{
    MarketAnalytics out;
    readSimulated(object, out.hasSimulated, out.simulated, out.label);
    const QJsonObject market = obj(object.value(QStringLiteral("market")));
    out.trades = integer(market, QStringLiteral("trades"));
    out.volume = integer(market, QStringLiteral("volume"));
    out.vwap = num(market, QStringLiteral("vwap"));
    out.high = num(market, QStringLiteral("high"));
    out.low = num(market, QStringLiteral("low"));
    out.spreadBps = num(market, QStringLiteral("average_quoted_spread_bps"));
    out.sessionVolatility = num(market, QStringLiteral("session_volatility"));
    const QJsonObject venues = obj(market.value(QStringLiteral("volume_by_venue")));
    for (auto it = venues.constBegin(); it != venues.constEnd(); ++it) {
        if (const std::optional<double> volume = number(it.value()))
            out.volumeByVenue.insert(it.key(), static_cast<qint64>(*volume));
    }
    for (const QJsonValue& item : arr(object.value(QStringLiteral("execution")))) {
        const QJsonObject execution = obj(item);
        ExecutionReport report;
        report.name = str(execution, QStringLiteral("name"));
        report.kind = str(execution, QStringLiteral("kind"));
        report.side = str(execution, QStringLiteral("side"));
        report.quantity = integer(execution, QStringLiteral("quantity"));
        report.filled = integer(execution, QStringLiteral("filled"));
        report.fillRate = num(execution, QStringLiteral("fill_rate"));
        report.participation = num(execution, QStringLiteral("participation"));
        report.slippageBps = num(execution, QStringLiteral("slippage_bps"));
        report.spreadCostBps = num(execution, QStringLiteral("spread_cost_bps"));
        report.permanentImpactBps = num(execution, QStringLiteral("permanent_impact_bps"));
        report.temporaryImpactBps = num(execution, QStringLiteral("temporary_impact_bps"));
        report.squareRootReferenceBps = num(execution, QStringLiteral("square_root_reference_bps"));
        out.execution.append(report);
    }
    for (const QJsonValue& item : arr(object.value(QStringLiteral("participants")))) {
        if (item.isObject())
            out.participants.append(parseAccount(item.toObject()));
    }
    const QJsonObject reference = obj(object.value(QStringLiteral("square_root_reference")));
    out.squareRootFormula = str(reference, QStringLiteral("formula"));
    out.squareRootNote = str(obj(reference.value(QStringLiteral("assumptions"))), QStringLiteral("note"));
    return out;
}

TapePage parseTape(const QJsonObject& object)
{
    TapePage out;
    readSimulated(object, out.hasSimulated, out.simulated, out.label);
    out.total = integer(object, QStringLiteral("total"));
    out.offset = integer(object, QStringLiteral("offset"));
    out.limit = integer(object, QStringLiteral("limit"));
    for (const QJsonValue& item : arr(object.value(QStringLiteral("rows")))) {
        const QJsonObject row = obj(item);
        TradeRow trade;
        trade.timeMs = integer(row, QStringLiteral("time_ms"));
        trade.price = num(row, QStringLiteral("price")).value_or(0.0);
        trade.quantity = integer(row, QStringLiteral("quantity"));
        trade.buyer = integer32(row, QStringLiteral("buyer"));
        trade.seller = integer32(row, QStringLiteral("seller"));
        trade.aggressor = integer32(row, QStringLiteral("aggressor"));
        trade.venue = str(row, QStringLiteral("venue"));
        out.rows.append(trade);
    }
    return out;
}

} // namespace quanta::desktop::labs
