#include "labs/LabsMarkdown.h"

#include <QDateTime>
#include <QLocale>
#include <QRegularExpression>
#include <QStringList>

#include <cmath>

namespace quanta::desktop::labs {

namespace {

const QString kDash = QStringLiteral("—");

QLocale english()
{
    return QLocale(QLocale::English, QLocale::UnitedStates);
}

using Row = QPair<QString, QString>;

/// A two-column "Field | Value" table. Values are already Markdown.
QString fieldTable(const QVector<Row>& rows)
{
    QString out = QStringLiteral("| Field | Value |\n| --- | --- |\n");
    for (const Row& row : rows)
        out += QStringLiteral("| %1 | %2 |\n").arg(row.first, row.second.isEmpty() ? kDash : row.second);
    return out + QLatin1Char('\n');
}

QString table(const QStringList& headers, const QVector<QStringList>& rows)
{
    QString out = QStringLiteral("| %1 |\n|").arg(headers.join(QStringLiteral(" | ")));
    for (int index = 0; index < headers.size(); ++index)
        out += QStringLiteral(" --- |");
    out += QLatin1Char('\n');
    for (const QStringList& row : rows) {
        QStringList cells;
        for (const QString& cell : row)
            cells.append(cell.isEmpty() ? kDash : cell);
        out += QStringLiteral("| %1 |\n").arg(cells.join(QStringLiteral(" | ")));
    }
    return out + QLatin1Char('\n');
}

QString code(const QString& value)
{
    if (value.isEmpty())
        return kDash;
    QString safe = value;
    safe.remove(QLatin1Char('`'));
    safe.replace(QLatin1Char('|'), QLatin1Char('/'));
    return QStringLiteral("`%1`").arg(safe);
}

QString hash(const QString& sha)
{
    return code(Format::shortHash(sha));
}

QString windowText(const SampleWindow& window)
{
    if (window.start.isEmpty() && window.bars == 0)
        return kDash;
    return QStringLiteral("%1 to %2 (%3 bars)")
        .arg(Format::instant(window.start), Format::instant(window.end), Format::integer(window.bars));
}

const QStringList kHeadlineMetrics = {QStringLiteral("total_return"), QStringLiteral("cagr"),
                                      QStringLiteral("sharpe"),       QStringLiteral("sortino"),
                                      QStringLiteral("max_drawdown"), QStringLiteral("volatility"),
                                      QStringLiteral("turnover"),     QStringLiteral("trades")};

QStringList metricKeys(const QVector<const Metrics*>& sets)
{
    QStringList keys;
    for (const QString& key : kHeadlineMetrics) {
        for (const Metrics* set : sets) {
            if (set->contains(key)) {
                keys.append(key);
                break;
            }
        }
    }
    return keys;
}

/// Metric rows for several samples side by side; each column header names its sample.
QString metricTable(const QStringList& columns, const QVector<const Metrics*>& sets)
{
    const QStringList keys = metricKeys(sets);
    if (keys.isEmpty())
        return QStringLiteral("No metrics were reported.\n\n");
    QVector<QStringList> rows;
    for (const QString& key : keys) {
        QStringList row{Format::metricName(key)};
        for (const Metrics* set : sets)
            row.append(Format::metric(*set, key));
        rows.append(row);
    }
    return table(QStringList{QStringLiteral("Metric")} + columns, rows);
}

QString yesNo(std::optional<bool> value, const QString& yes, const QString& no)
{
    if (!value.has_value())
        return kDash;
    return *value ? yes : no;
}

QString heading(int level, const QString& text)
{
    return QString(level, QLatin1Char('#')) + QLatin1Char(' ') + text + QStringLiteral("\n\n");
}

} // namespace

// ---------------------------------------------------------------- formatting

namespace Format {

QString text(const QString& value)
{
    return value.isEmpty() ? kDash : value;
}

QString integer(qint64 value)
{
    return english().toString(value);
}

QString decimal(std::optional<double> value, int decimals)
{
    if (!value.has_value())
        return kDash;
    return QString::number(*value, 'f', decimals);
}

QString percent(std::optional<double> value, int decimals)
{
    if (!value.has_value())
        return kDash;
    return QString::number(*value * 100.0, 'f', decimals) + QLatin1Char('%');
}

QString signedPercent(std::optional<double> value, int decimals)
{
    if (!value.has_value())
        return kDash;
    return (*value >= 0.0 ? QStringLiteral("+") : QString()) + percent(value, decimals);
}

QString money(std::optional<double> value, const QString& currency)
{
    if (!value.has_value())
        return kDash;
    const QString amount = english().toString(*value, 'f', 2);
    return currency.isEmpty() ? amount : QStringLiteral("%1 %2").arg(amount, currency);
}

QString bytes(qint64 value)
{
    if (value < 0)
        return kDash;
    static const QStringList units = {QStringLiteral("B"), QStringLiteral("KB"), QStringLiteral("MB"),
                                      QStringLiteral("GB"), QStringLiteral("TB")};
    double size = static_cast<double>(value);
    int unit = 0;
    while (size >= 1024.0 && unit < units.size() - 1) {
        size /= 1024.0;
        ++unit;
    }
    if (unit == 0)
        return QStringLiteral("%1 B").arg(value);
    return QStringLiteral("%1 %2").arg(QString::number(size, 'f', 1), units.at(unit));
}

QString shortHash(const QString& sha, int length)
{
    return sha.isEmpty() ? kDash : sha.left(length);
}

QString instant(const QString& iso)
{
    if (iso.isEmpty())
        return kDash;
    if (iso.size() == 10 && iso.at(4) == QLatin1Char('-'))
        return iso;
    QString value = iso;
    // Qt reads at most milliseconds; the API sends microseconds.
    static const QRegularExpression fraction(QStringLiteral("(\\.\\d{3})\\d+"));
    value.replace(fraction, QStringLiteral("\\1"));
    QDateTime when = QDateTime::fromString(value, Qt::ISODateWithMs);
    if (!when.isValid())
        when = QDateTime::fromString(value, Qt::ISODate);
    if (!when.isValid())
        return iso;
    return when.toUTC().toString(QStringLiteral("yyyy-MM-dd HH:mm")) + QStringLiteral(" UTC");
}

QString duration(qint64 milliseconds)
{
    if (milliseconds < 0)
        return kDash;
    if (milliseconds < 1000)
        return QStringLiteral("%1 ms").arg(milliseconds);
    if (milliseconds < 60000)
        return QStringLiteral("%1 s").arg(QString::number(milliseconds / 1000.0, 'f', 1));
    return QStringLiteral("%1 min %2 s").arg(milliseconds / 60000).arg((milliseconds % 60000) / 1000);
}

QString clock(qint64 milliseconds)
{
    if (milliseconds < 0)
        return kDash;
    const qint64 hours = milliseconds / 3600000;
    const qint64 minutes = (milliseconds / 60000) % 60;
    const qint64 seconds = (milliseconds / 1000) % 60;
    const qint64 millis = milliseconds % 1000;
    return QStringLiteral("%1:%2:%3.%4")
        .arg(hours, 2, 10, QLatin1Char('0'))
        .arg(minutes, 2, 10, QLatin1Char('0'))
        .arg(seconds, 2, 10, QLatin1Char('0'))
        .arg(millis, 3, 10, QLatin1Char('0'));
}

QString price(std::optional<double> ticks, double priceScale)
{
    if (!ticks.has_value())
        return kDash;
    const double scale = priceScale > 0.0 ? priceScale : 1.0;
    const int decimals = scale > 1.0 ? static_cast<int>(std::ceil(std::log10(scale))) : 2;
    return QString::number(*ticks / scale, 'f', decimals);
}

QString metric(const Metrics& metrics, const QString& key)
{
    if (!metrics.contains(key))
        return kDash;
    const double value = metrics.value(key);
    static const QStringList percentages = {
        QStringLiteral("total_return"), QStringLiteral("cagr"),     QStringLiteral("max_drawdown"),
        QStringLiteral("volatility"),   QStringLiteral("win_rate"), QStringLiteral("exposure"),
        QStringLiteral("expected_return"), QStringLiteral("downside_deviation"), QStringLiteral("return")};
    if (percentages.contains(key))
        return percent(value);
    if (key == QLatin1String("trades") || key == QLatin1String("periods"))
        return integer(static_cast<qint64>(std::llround(value)));
    if (key == QLatin1String("final_equity"))
        return money(value);
    return decimal(value, 2);
}

QString metricName(const QString& key)
{
    static const QMap<QString, QString> names = {
        {QStringLiteral("total_return"), QStringLiteral("Total return")},
        {QStringLiteral("cagr"), QStringLiteral("CAGR")},
        {QStringLiteral("sharpe"), QStringLiteral("Sharpe ratio")},
        {QStringLiteral("sortino"), QStringLiteral("Sortino ratio")},
        {QStringLiteral("calmar"), QStringLiteral("Calmar ratio")},
        {QStringLiteral("max_drawdown"), QStringLiteral("Max drawdown")},
        {QStringLiteral("volatility"), QStringLiteral("Volatility")},
        {QStringLiteral("turnover"), QStringLiteral("Turnover (per year)")},
        {QStringLiteral("win_rate"), QStringLiteral("Win rate")},
        {QStringLiteral("profit_factor"), QStringLiteral("Profit factor")},
        {QStringLiteral("exposure"), QStringLiteral("Exposure")},
        {QStringLiteral("trades"), QStringLiteral("Trades")},
        {QStringLiteral("final_equity"), QStringLiteral("Final equity")},
        {QStringLiteral("expected_return"), QStringLiteral("Expected return (annual)")},
        {QStringLiteral("downside_deviation"), QStringLiteral("Downside deviation")},
    };
    return names.value(key, humanize(key));
}

} // namespace Format

// ---------------------------------------------------------------- Markdown

namespace Markdown {

QString escape(const QString& text)
{
    // Inline syntax is escaped everywhere; block syntax (lists, headings, rules)
    // only where it would start a block, so "Production-ready" stays readable.
    static const QString inlineSpecial = QStringLiteral("\\`*_{}[]<>|~&");
    static const QString blockSpecial = QStringLiteral("-+#=");
    QString out;
    out.reserve(text.size() + 8);
    bool lineStart = true;
    bool digitsOnly = false; // the line so far is a number, as in "1." or "2)"
    for (const QChar ch : text) {
        if (inlineSpecial.contains(ch) || (lineStart && blockSpecial.contains(ch))
            || (digitsOnly && (ch == QLatin1Char('.') || ch == QLatin1Char(')'))))
            out += QLatin1Char('\\');
        out += ch;
        if (ch == QLatin1Char('\n')) {
            lineStart = true;
            digitsOnly = false;
        } else if (ch.isDigit() && (lineStart || digitsOnly)) {
            lineStart = false;
            digitsOnly = true;
        } else if (!(lineStart && ch.isSpace())) {
            lineStart = false;
            digitsOnly = false;
        }
    }
    out.replace(QLatin1Char('\n'), QStringLiteral("  \n"));
    return out;
}

QString cell(const QString& text)
{
    QString flat = text;
    flat.replace(QLatin1Char('\r'), QLatin1Char(' '));
    flat.replace(QLatin1Char('\n'), QLatin1Char(' '));
    return escape(flat);
}

QString labels(const QVector<Badge>& badges)
{
    QStringList texts;
    QStringList details;
    for (const Badge& badge : badges) {
        if (badge.text.isEmpty())
            continue;
        texts.append(QStringLiteral("**%1**").arg(escape(badge.text)));
        if (!badge.detail.isEmpty() && !details.contains(badge.detail))
            details.append(badge.detail);
    }
    if (texts.isEmpty())
        return {};
    // A paragraph, not a block quote: Qt's Markdown reader mis-draws a table that follows a quote.
    QString out = texts.join(QStringLiteral(" · "));
    for (const QString& detail : details)
        out += QStringLiteral("  \n*%1*").arg(escape(detail));
    return out + QStringLiteral("\n\n");
}

} // namespace Markdown

using Markdown::cell;
using Markdown::escape;

// ---------------------------------------------------------------- research

namespace {

Badge experimentDataBadge(const ExperimentDetail& experiment)
{
    if (experiment.hasCurrent && experiment.current.provenance.present)
        return researchDataBadge(experiment.current.provenance.dataset);
    return researchDataBadge(experiment.specDatasetKind);
}

} // namespace

QString experimentMarkdown(const ExperimentDetail& experiment)
{
    const ExperimentSummary& summary = experiment.summary;
    QString out = heading(1, summary.title.isEmpty() ? QStringLiteral("Experiment #%1").arg(summary.number)
                                                     : escape(summary.title));
    out += Markdown::labels({simulatedBacktestBadge(), experimentDataBadge(experiment)});
    if (!experiment.hypothesis.isEmpty()) {
        out += QStringLiteral("**Hypothesis.** %1\n\n").arg(escape(experiment.hypothesis));
        out += QStringLiteral("Registered %1%2.\n\n")
                   .arg(Format::instant(experiment.hypothesisRegisteredAt),
                        experiment.hypothesisLocked ? QStringLiteral(", locked by its first run") : QString());
    }
    QStringList steps;
    for (const auto& step : experiment.lifecycleSteps)
        steps.append(QStringLiteral("%1 %2").arg(step.second ? QStringLiteral("✓") : QStringLiteral("○"),
                                                 cell(step.first)));
    out += fieldTable({
        {QStringLiteral("Experiment"), QStringLiteral("#%1").arg(summary.number)},
        {QStringLiteral("Status"), cell(humanize(summary.status))},
        {QStringLiteral("Research risk"), summary.risk.isEmpty() ? QStringLiteral("Not assessed") : cell(humanize(summary.risk))},
        {QStringLiteral("Research quality"),
         experiment.qualityScore ? QStringLiteral("%1 / 100 (process quality, not investment quality)")
                                       .arg(*experiment.qualityScore)
                                 : QString()},
        {QStringLiteral("Lifecycle"), steps.join(QStringLiteral(" · "))},
        {QStringLiteral("Strategy"), cell(summary.strategy)},
        {QStringLiteral("Dataset"), cell(summary.dataset)},
        {QStringLiteral("Runs"), QString::number(summary.runCount)},
        {QStringLiteral("Decision"), cell(humanize(experiment.decision))},
        {QStringLiteral("Created"), Format::instant(summary.createdAt)},
        {QStringLiteral("Updated"), Format::instant(summary.updatedAt)},
    });

    out += heading(2, QStringLiteral("Backtest of the current run"));
    out += QStringLiteral("%1. %2\n\n").arg(LabelText::FullPeriod, LabelText::SimulatedBacktestDetail);
    out += metricTable({QStringLiteral("Full period")}, {&summary.metrics});

    out += heading(2, QStringLiteral("Lineage"));
    QVector<Row> lineage;
    lineage.append({QStringLiteral("Forked from"),
                    experiment.parent ? QStringLiteral("#%1 %2 (%3)")
                                            .arg(experiment.parent->number)
                                            .arg(cell(experiment.parent->title), cell(experiment.parent->relation))
                                      : QStringLiteral("None: an original experiment")});
    QStringList children;
    for (const LineageLink& child : experiment.children)
        children.append(QStringLiteral("#%1 %2").arg(child.number).arg(cell(child.title)));
    lineage.append({QStringLiteral("Forks"), children.isEmpty() ? QStringLiteral("None") : children.join(QStringLiteral(", "))});
    QStringList versions;
    for (const StrategyVersionRef& version : experiment.strategyVersions)
        versions.append(QStringLiteral("v%1 %2").arg(version.version).arg(hash(version.sha256)));
    lineage.append({QStringLiteral("Strategy versions"), versions.join(QStringLiteral(", "))});
    out += fieldTable(lineage);
    return out;
}

QString runMarkdown(const RunDetail& run)
{
    const RunSummary& summary = run.summary;
    QString out = heading(1, QStringLiteral("Run #%1 · %2").arg(summary.number).arg(cell(humanize(summary.kind))));
    out += Markdown::labels({simulatedBacktestBadge(), researchDataBadge(run.provenance.dataset)});
    out += fieldTable({
        {QStringLiteral("Status"), cell(humanize(summary.status))},
        {QStringLiteral("Progress"),
         summary.progressTotal >= 0 ? QStringLiteral("%1 / %2").arg(summary.progressDone).arg(summary.progressTotal)
                                    : QString::number(summary.progressDone)},
        {QStringLiteral("Research risk"), cell(humanize(summary.risk))},
        {QStringLiteral("Valid evidence"),
         yesNo(summary.valid, QStringLiteral("Yes"), QStringLiteral("No: look-ahead detected"))},
        {QStringLiteral("Look-ahead test"), cell(humanize(run.lookahead))},
        {QStringLiteral("Configurations"), QString::number(summary.configurations)},
        {QStringLiteral("Started"), Format::instant(summary.startedAt)},
        {QStringLiteral("Finished"), Format::instant(summary.finishedAt)},
        {QStringLiteral("Duration"), Format::duration(summary.durationMs)},
        {QStringLiteral("Error"), cell(summary.error)},
    });

    const RunValidation& validation = run.validation;
    if (validation.hasTrainTest) {
        out += heading(2, QStringLiteral("In sample and out of sample"));
        out += QStringLiteral("Train/test split%1. %2: %3. %4: %5.\n\n")
                   .arg(validation.split ? QStringLiteral(" at %1").arg(Format::percent(validation.split, 0)) : QString(),
                        LabelText::InSample, windowText(validation.inSample), LabelText::OutOfSample,
                        windowText(validation.outOfSample));
        out += QStringLiteral("Base configuration `%1`; selected on the in-sample window: `%2`.\n\n")
                   .arg(validation.baseParams, validation.selectedParams);
        out += metricTable({QStringLiteral("In sample (base)"), QStringLiteral("Out of sample (base)"),
                            QStringLiteral("In sample (selected)"), QStringLiteral("Out of sample (selected)")},
                           {&validation.baseInSample, &validation.baseOutOfSample, &validation.selectedInSample,
                            &validation.selectedOutOfSample});
    }
    if (validation.hasWalkForward) {
        out += heading(2, QStringLiteral("Walk-forward"));
        out += QStringLiteral("%1 folds, %2. Out of sample: the stitched test windows, %3. Mean in-sample "
                              "Sharpe %4.\n\n")
                   .arg(validation.folds.size())
                   .arg(cell(humanize(validation.walkForwardMode)), windowText(validation.walkForwardOutOfSample),
                        Format::decimal(validation.meanInSampleSharpe));
        out += metricTable({QStringLiteral("Out of sample (stitched)")}, {&validation.walkForwardOutOfSampleMetrics});
        QVector<QStringList> rows;
        for (const WalkForwardFold& fold : validation.folds) {
            rows.append({QString::number(fold.fold), windowText(fold.train), windowText(fold.test), code(fold.params),
                         Format::decimal(fold.inSampleSharpe), Format::decimal(fold.outOfSampleSharpe),
                         Format::percent(fold.outOfSampleReturn)});
        }
        if (!rows.isEmpty())
            out += table({QStringLiteral("Fold"), QStringLiteral("Train (in sample)"),
                          QStringLiteral("Test (out of sample)"), QStringLiteral("Chosen"),
                          QStringLiteral("In-sample Sharpe"), QStringLiteral("Out-of-sample Sharpe"),
                          QStringLiteral("Out-of-sample return")},
                         rows);
    }

    out += heading(2, QStringLiteral("Provenance"));
    const RunProvenance& provenance = run.provenance;
    if (!provenance.present) {
        out += QStringLiteral("No provenance was recorded for this run.\n\n");
        return out;
    }
    const DatasetProvenance& dataset = provenance.dataset;
    out += fieldTable({
        {QStringLiteral("Dataset"), QStringLiteral("%1 (%2)").arg(cell(dataset.label), cell(humanize(dataset.kind)))},
        {QStringLiteral("Dataset source"), cell(dataset.source)},
        {QStringLiteral("Dataset version"),
         QStringLiteral("v%1 %2%3")
             .arg(dataset.version)
             .arg(hash(dataset.versionSha256), dataset.pinned ? QStringLiteral(" (pinned)") : QString())},
        {QStringLiteral("Bars read"), windowText({dataset.start, dataset.end, dataset.bars})},
        {QStringLiteral("Bars checksum"), hash(dataset.sha256)},
        {QStringLiteral("Dataset seed"), provenance.datasetSeed >= 0 ? QString::number(provenance.datasetSeed) : QString()},
        {QStringLiteral("Strategy"), QStringLiteral("%1 v%2 %3")
                                         .arg(cell(provenance.strategyName))
                                         .arg(provenance.strategyVersion)
                                         .arg(hash(provenance.strategySha256))},
        {QStringLiteral("Code revision"),
         QStringLiteral("%1 (%2)").arg(code(provenance.gitCommit), cell(provenance.codeRevisionSource))},
        {QStringLiteral("Engine"), QStringLiteral("%1 %2 %3")
                                       .arg(cell(provenance.engineName), cell(provenance.engineVersion),
                                            hash(provenance.engineSha256))},
        {QStringLiteral("Runtime"), cell(provenance.runtime)},
        {QStringLiteral("Environment"), hash(provenance.environmentSha256)},
        {QStringLiteral("Configuration digest"), hash(provenance.configSha256)},
        {QStringLiteral("Result digest"), hash(provenance.resultSha256)},
        {QStringLiteral("Configurations tried"), QString::number(provenance.configurations)},
        {QStringLiteral("Prior trials"), QString::number(provenance.priorTrials)},
    });
    return out;
}

QString studyMarkdown(const StudyTrials& study)
{
    QString out = heading(1, QStringLiteral("Study · run #%1").arg(study.run.number));
    out += Markdown::labels({simulatedBacktestBadge()});
    QStringList counts;
    for (auto it = study.counts.constBegin(); it != study.counts.constEnd(); ++it) {
        if (it.key() != QLatin1String("total") && it.value() > 0)
            counts.append(QStringLiteral("%1 %2").arg(it.value()).arg(it.key()));
    }
    out += fieldTable({
        {QStringLiteral("Status"), cell(humanize(study.run.status))},
        {QStringLiteral("Algorithm"), cell(study.algorithm)},
        {QStringLiteral("Objective"),
         QStringLiteral("%1 (%2)").arg(cell(study.objectiveLabel.isEmpty() ? study.objectiveMetric : study.objectiveLabel),
                                       cell(study.objectiveDirection))},
        {QStringLiteral("Selection"), cell(humanize(study.selectionMode))},
        {QStringLiteral("Trials"), QStringLiteral("%1 of %2 (%3)")
                                       .arg(study.counts.value(QStringLiteral("total"), int(study.trials.size())))
                                       .arg(study.maxTrials)
                                       .arg(counts.join(QStringLiteral(", ")))},
        {LabelText::StudyInSample, windowText(study.validationWindow)},
        {LabelText::StudyOutOfSample, windowText(study.testWindow)},
    });
    if (study.hasBest) {
        out += heading(2, QStringLiteral("Best trial #%1: %2").arg(study.bestNumber).arg(code(study.bestParams)));
        if (study.bestCausal.has_value() && !*study.bestCausal)
            out += QStringLiteral("**Look-ahead detected: not valid evidence.**\n\n");
        out += metricTable({LabelText::StudyInSample, LabelText::StudyOutOfSample},
                           {&study.bestInSample, &study.bestOutOfSample});
    }
    out += QStringLiteral("Trial metrics are %1: the window the study selected on. Only the best trial was run "
                          "on the test window.\n")
               .arg(LabelText::StudyInSample.toLower());
    return out;
}

// ---------------------------------------------------------------- model registry

QString modelMarkdown(const ModelDetail& model)
{
    bool synthetic = false;
    for (const ModelVersion& version : model.versions)
        synthetic = synthetic || version.synthetic;
    QString out = heading(1, model.name.isEmpty() ? QStringLiteral("Model") : escape(model.name));
    out += Markdown::labels({modelDataBadge(synthetic), simulatedBacktestBadge()});
    out += QStringLiteral("*%1*\n\n").arg(escape(model.notice.isEmpty() ? LabelText::ModelNotice : model.notice));
    if (!model.description.isEmpty())
        out += escape(model.description) + QStringLiteral("\n\n");
    const ModelVersion* latest = model.versions.isEmpty() ? nullptr : &model.versions.last();
    const auto holder = [](int version, int rollback) {
        QString text = version > 0 ? QStringLiteral("Version %1").arg(version) : QStringLiteral("None");
        if (rollback > 0)
            text += QStringLiteral(" (rollback to version %1)").arg(rollback);
        return text;
    };
    out += fieldTable({
        {QStringLiteral("Versions"), QString::number(model.versions.size())},
        {QStringLiteral("Latest"), latest ? QStringLiteral("Version %1 · %2").arg(latest->version).arg(stageLabel(latest->stage))
                                          : QString()},
        {QStringLiteral("Staging"), holder(model.stagingVersion, model.stagingRollback)},
        {QStringLiteral("Production-ready (label only)"), holder(model.productionReadyVersion, model.productionReadyRollback)},
        {QStringLiteral("Approval gate"),
         model.minOosBars > 0 ? QStringLiteral("At least %1 out-of-sample bars and no failed look-ahead test")
                                    .arg(model.minOosBars)
                              : QString()},
        {QStringLiteral("Created"), Format::instant(model.createdAt)},
    });
    return out;
}

QString modelVersionMarkdown(const ModelVersion& version)
{
    QString out = heading(2, QStringLiteral("Version %1 · %2").arg(version.version).arg(stageLabel(version.stage)));
    out += Markdown::labels({modelDataBadge(version.synthetic || version.datasetSynthetic), simulatedBacktestBadge()});
    QStringList allowed;
    for (const QString& stage : version.allowed)
        allowed.append(stageLabel(stage));
    out += fieldTable({
        {QStringLiteral("Stage"), stageLabel(version.stage)},
        {QStringLiteral("Allowed moves (on the web)"), allowed.join(QStringLiteral(", "))},
        {QStringLiteral("Selection"), cell(humanize(version.selection))},
        {QStringLiteral("Parameters"), code(version.parameters)},
        {QStringLiteral("Note"), cell(version.note)},
        {QStringLiteral("Approval"), version.approvalReady
                                         ? QStringLiteral("Ready")
                                         : QStringLiteral("Not ready: %1").arg(cell(version.approvalReasons.join(QStringLiteral("; "))))},
        {QStringLiteral("Registered"), Format::instant(version.createdAt)},
    });

    out += heading(3, QStringLiteral("Evaluation"));
    if (version.hasOutOfSample) {
        out += QStringLiteral("%1: %2, %3.\n\n")
                   .arg(LabelText::OutOfSample, cell(version.outOfSample.label), windowText(version.outOfSample.span));
    } else {
        out += QStringLiteral("No out-of-sample result: this version cannot be approved.\n\n");
    }
    out += metricTable({LabelText::InSample, LabelText::OutOfSample}, {&version.inSample, &version.outOfSample.metrics});
    out += fieldTable({
        {QStringLiteral("Research risk"), cell(humanize(version.risk))},
        {QStringLiteral("Deflated Sharpe ratio"), Format::decimal(version.deflatedSharpe, 3)},
        {QStringLiteral("Probability of backtest overfitting"), Format::percent(version.pbo, 1)},
        {QStringLiteral("Look-ahead test"), yesNo(version.lookAheadPassed, QStringLiteral("Passed"), QStringLiteral("Failed"))},
    });

    out += heading(3, QStringLiteral("Lineage"));
    out += fieldTable({
        {QStringLiteral("Experiment"),
         version.experimentId.isEmpty() ? QString()
                                        : QStringLiteral("#%1 %2").arg(version.experimentNumber).arg(cell(version.experimentTitle))},
        {QStringLiteral("Training run"),
         version.runId.isEmpty() ? QString() : QStringLiteral("#%1 (%2)").arg(version.runNumber).arg(cell(version.runKind))},
        {QStringLiteral("Study trial"), version.trialNumber >= 0 ? QStringLiteral("#%1").arg(version.trialNumber) : QStringLiteral("None")},
        {QStringLiteral("Dataset version"),
         QStringLiteral("%1 v%2 %3").arg(cell(version.datasetLabel)).arg(version.datasetVersion).arg(hash(version.datasetSha256))},
        {QStringLiteral("Dataset source"), cell(version.datasetSource)},
        {QStringLiteral("Strategy version"),
         QStringLiteral("%1 v%2 %3").arg(cell(version.strategyName)).arg(version.strategyVersion).arg(hash(version.strategySha256))},
        {QStringLiteral("Code revision"), QStringLiteral("%1 (%2)").arg(code(version.codeCommit), cell(version.codeSource))},
        {QStringLiteral("Environment"), hash(version.environmentSha256)},
        {QStringLiteral("Evaluation digest"), hash(version.evaluationSha256)},
    });
    return out;
}

// ---------------------------------------------------------------- data lab

namespace {

QString kindLabel(const QString& kind)
{
    if (kind == QLatin1String("security_store"))
        return QStringLiteral("Security store");
    if (kind == QLatin1String("universe_snapshot"))
        return QStringLiteral("Universe snapshot");
    return humanize(kind);
}

} // namespace

QString datasetMarkdown(const DatasetDetail& dataset)
{
    const DatasetSummary& summary = dataset.summary;
    QString out = heading(1, summary.name.isEmpty() ? QStringLiteral("Dataset") : escape(summary.name));
    out += Markdown::labels({dataOriginBadge(summary.data)});
    out += fieldTable({
        {QStringLiteral("Kind"), kindLabel(summary.kind)},
        {QStringLiteral("Source"), cell(summary.source)},
        {QStringLiteral("Latest version"),
         summary.latestVersion > 0 ? QStringLiteral("v%1 %2").arg(summary.latestVersion).arg(hash(summary.latestSha256))
                                   : QString()},
        {QStringLiteral("Versions"), QString::number(dataset.versions.isEmpty() ? summary.versions : dataset.versions.size())},
        {QStringLiteral("Stored size"), Format::bytes(summary.size)},
        {QStringLiteral("Sessions"), summary.start.isEmpty() ? QString()
                                                             : QStringLiteral("%1 to %2").arg(summary.start, summary.end)},
        {QStringLiteral("Quality"), cell(humanize(summary.quality))},
        {QStringLiteral("Parent datasets"), summary.parents.isEmpty() ? QStringLiteral("None") : cell(summary.parents.join(QStringLiteral(", ")))},
        {QStringLiteral("Schema version"), dataset.schemaVersion > 0 ? QString::number(dataset.schemaVersion) : QString()},
        {QStringLiteral("Created"), Format::instant(summary.createdAt)},
    });
    return out;
}

QString datasetVersionMarkdown(const DatasetVersion& version)
{
    QString out = heading(2, QStringLiteral("Version %1").arg(version.number));
    DataLabel data;
    data.hasSynthetic = true;
    data.synthetic = version.synthetic;
    data.label = version.label;
    out += Markdown::labels({dataOriginBadge(data)});
    out += fieldTable({
        {QStringLiteral("Checksum"), hash(version.sha256)},
        {QStringLiteral("Kind"), kindLabel(version.kind)},
        {QStringLiteral("Rows"), version.rows >= 0 ? Format::integer(version.rows) : QString()},
        {QStringLiteral("Size"), Format::bytes(version.size)},
        {QStringLiteral("Sessions"), version.start.isEmpty() ? QString() : QStringLiteral("%1 to %2").arg(version.start, version.end)},
        {QStringLiteral("Universes"), cell(version.universes.join(QStringLiteral(", ")))},
        {QStringLiteral("Created"), Format::instant(version.createdAt)},
    });
    out += heading(3, QStringLiteral("Lineage"));
    out += fieldTable({
        {QStringLiteral("Source"), cell(version.lineageSource)},
        {QStringLiteral("Source ids"), cell(version.sourceIds.join(QStringLiteral(", ")))},
        {QStringLiteral("Parents"), version.parents.isEmpty() ? QStringLiteral("None") : cell(version.parents.join(QStringLiteral(", ")))},
        {QStringLiteral("Code revision"), code(version.codeRevision)},
        {QStringLiteral("Adjustment"), cell(version.adjustment)},
    });
    out += heading(3, QStringLiteral("Transformation steps"));
    QVector<QStringList> rows;
    for (int index = 0; index < version.steps.size(); ++index)
        rows.append({QString::number(index + 1), code(version.steps.at(index).step), cell(version.steps.at(index).details)});
    out += rows.isEmpty() ? QStringLiteral("No steps were recorded.\n\n")
                          : table({QStringLiteral("#"), QStringLiteral("Step"), QStringLiteral("Recorded fields")}, rows);
    return out;
}

QString qualityMarkdown(const QualityResult& result)
{
    QString out = heading(2, QStringLiteral("Quality check · %1").arg(cell(humanize(result.status))));
    out += Markdown::labels({dataOriginBadge(result.data)});
    out += fieldTable({
        {QStringLiteral("Trigger"), cell(humanize(result.trigger))},
        {QStringLiteral("Checked"), Format::instant(result.createdAt)},
        {QStringLiteral("Configuration digest"), hash(result.configSha256)},
    });
    QVector<QStringList> rows;
    for (const QualityRule& rule : result.rules)
        rows.append({cell(rule.label.isEmpty() ? rule.id : rule.label), cell(humanize(rule.severity)),
                     cell(humanize(rule.status)), Format::integer(rule.count)});
    if (!rows.isEmpty())
        out += table({QStringLiteral("Rule"), QStringLiteral("Severity"), QStringLiteral("Status"), QStringLiteral("Findings")}, rows);
    return out;
}

// ---------------------------------------------------------------- risk lab

namespace {

QString methodLabel(const QString& method)
{
    static const QMap<QString, QString> names = {
        {QStringLiteral("historical"), QStringLiteral("Historical simulation")},
        {QStringLiteral("parametric"), QStringLiteral("Parametric normal")},
        {QStringLiteral("cornish_fisher"), QStringLiteral("Cornish–Fisher")},
        {QStringLiteral("student_t"), QStringLiteral("Student t")},
        {QStringLiteral("monte_carlo"), QStringLiteral("Monte Carlo")},
    };
    return names.value(method, humanize(method));
}

} // namespace

QString riskReportMarkdown(const RiskReportDetail& report)
{
    const RiskReportSummary& summary = report.summary;
    QString out = heading(1, QStringLiteral("Risk report · %1")
                                 .arg(report.portfolioName.isEmpty() ? Format::instant(summary.createdAt)
                                                                     : escape(report.portfolioName)));
    out += Markdown::labels({riskNatureBadge(summary.nature, summary.disclaimer), dataOriginBadge(summary.data)});
    QStringList levels;
    for (double level : report.confidence)
        levels.append(Format::percent(level, level * 100.0 == std::floor(level * 100.0) ? 0 : 1));
    QStringList methods;
    for (const QString& method : report.methods)
        methods.append(methodLabel(method));
    out += fieldTable({
        {QStringLiteral("Portfolio"), cell(report.portfolioName)},
        {QStringLiteral("NAV"), Format::money(report.nav, report.baseCurrency)},
        {QStringLiteral("Horizon"), report.horizonDays > 0 ? QStringLiteral("%1 day(s)").arg(report.horizonDays) : QString()},
        {QStringLiteral("Confidence"), levels.join(QStringLiteral(", "))},
        {QStringLiteral("Methods"), methods.join(QStringLiteral(", "))},
        {QStringLiteral("Scenario"), report.hasScenario ? QStringLiteral("%1 (%2)").arg(cell(report.scenario.name), LabelText::HypotheticalScenario.toLower())
                                                        : QStringLiteral("None")},
        {QStringLiteral("Seed"), summary.seed >= 0 ? QString::number(summary.seed) : QString()},
        {QStringLiteral("Created"), Format::instant(summary.createdAt)},
    });

    out += heading(2, QStringLiteral("Portfolio history"));
    out += QStringLiteral("Estimated from the portfolio's stated return history. Drawdown is a positive depth "
                          "below the running peak. %1.\n\n")
               .arg(LabelText::SimulatedHypothetical);
    QVector<QStringList> rows;
    for (const QString& key : {QStringLiteral("total_return"), QStringLiteral("cagr"), QStringLiteral("volatility"),
                               QStringLiteral("sharpe"), QStringLiteral("sortino"), QStringLiteral("max_drawdown")}) {
        if (report.performance.contains(key))
            rows.append({Format::metricName(key), Format::metric(report.performance, key)});
    }
    out += rows.isEmpty() ? QStringLiteral("No history was reported.\n\n") : table({QStringLiteral("Metric"), QStringLiteral("Value")}, rows);

    if (!report.sections.isEmpty()) {
        out += heading(2, QStringLiteral("Sections"));
        QVector<QStringList> sections;
        for (const RiskSection& section : report.sections)
            sections.append({humanize(section.name), cell(humanize(section.status)), cell(section.label)});
        out += table({QStringLiteral("Section"), QStringLiteral("Status"), QStringLiteral("Data")}, sections);
    }
    if (!report.warnings.isEmpty()) {
        out += heading(2, QStringLiteral("Warnings"));
        for (const QString& warning : report.warnings)
            out += QStringLiteral("- %1\n").arg(escape(warning));
        out += QLatin1Char('\n');
    }
    out += heading(2, QStringLiteral("Provenance"));
    out += fieldTable({
        {QStringLiteral("Portfolio digest"), hash(report.portfolioSha256)},
        {QStringLiteral("Scenario digest"), hash(report.scenarioSha256)},
        {QStringLiteral("Configuration digest"), hash(summary.configSha256)},
        {QStringLiteral("Engine"), cell(report.engine)},
        {QStringLiteral("Code revision"), code(report.codeRevision)},
        {QStringLiteral("Execution"), cell(report.execution)},
    });
    return out;
}

QString riskScenarioMarkdown(const RiskReportDetail& report)
{
    if (!report.hasScenario)
        return heading(2, QStringLiteral("Scenario")) + QStringLiteral("This report was computed without a scenario.\n");
    const ScenarioResult& scenario = report.scenario;
    QString out = heading(2, QStringLiteral("Scenario: %1").arg(escape(scenario.name)));
    out += Markdown::labels({scenarioBadge(scenario.kind, scenario.source),
                             riskNatureBadge(report.summary.nature, report.summary.disclaimer)});
    out += fieldTable({
        {QStringLiteral("Profit and loss"), Format::money(scenario.pnl, report.baseCurrency)},
        {QStringLiteral("Return on NAV"), Format::signedPercent(scenario.returnOnNav)},
        {QStringLiteral("NAV after the shock"), Format::money(scenario.navAfter, report.baseCurrency)},
    });
    QVector<QStringList> shocks;
    for (auto it = scenario.shocks.constBegin(); it != scenario.shocks.constEnd(); ++it)
        shocks.append({humanize(it.key()), QString::number(it.value(), 'g', 6), cell(scenario.units.value(it.key()))});
    if (!shocks.isEmpty())
        out += table({QStringLiteral("Shock"), QStringLiteral("Value"), QStringLiteral("Unit")}, shocks);
    QVector<QStringList> factors;
    for (auto it = scenario.byFactor.constBegin(); it != scenario.byFactor.constEnd(); ++it)
        factors.append({humanize(it.key()), Format::money(it.value(), report.baseCurrency)});
    if (!factors.isEmpty())
        out += table({QStringLiteral("Factor"), QStringLiteral("Profit and loss")}, factors);
    return out;
}

QString riskMethodologyMarkdown(const RiskReportDetail& report)
{
    QString out = heading(2, QStringLiteral("Methodology"));
    out += Markdown::labels({riskNatureBadge(report.summary.nature, report.summary.disclaimer)});
    out += fieldTable({
        {QStringLiteral("Engine"), cell(report.engine)},
        {QStringLiteral("Estimation"), cell(report.estimation)},
    });
    if (!report.methodFormulas.isEmpty()) {
        out += heading(3, QStringLiteral("Methods"));
        for (const auto& method : report.methodFormulas)
            out += QStringLiteral("- **%1.** %2\n").arg(methodLabel(method.first), escape(method.second));
        out += QLatin1Char('\n');
    }
    if (!report.conventions.isEmpty()) {
        out += heading(3, QStringLiteral("Conventions"));
        for (const auto& convention : report.conventions)
            out += QStringLiteral("- **%1.** %2\n").arg(humanize(convention.first), escape(convention.second));
        out += QLatin1Char('\n');
    }
    out += heading(3, QStringLiteral("Limitations"));
    if (report.limitations.isEmpty())
        out += QStringLiteral("- %1\n").arg(escape(LabelText::RiskDisclaimer));
    for (const QString& limitation : report.limitations)
        out += QStringLiteral("- %1\n").arg(escape(limitation));
    return out;
}

// ---------------------------------------------------------------- market simulator

QString marketMarkdown(const MarketDetail& market)
{
    const MarketSummary& summary = market.summary;
    QString out = heading(1, QStringLiteral("Market simulation · %1").arg(Format::instant(summary.createdAt)));
    out += Markdown::labels({marketBadge(summary.label)});
    out += fieldTable({
        {QStringLiteral("Seed"), summary.seed >= 0 ? QString::number(summary.seed) : QString()},
        {QStringLiteral("Agents"), QString::number(summary.agents)},
        {QStringLiteral("Events"), Format::integer(summary.events)},
        {QStringLiteral("Trades"), Format::integer(summary.trades)},
        {QStringLiteral("Volume"), Format::integer(summary.volume)},
        {QStringLiteral("VWAP"), Format::price(summary.vwap, market.priceScale)},
        {QStringLiteral("Auctions"), QString::number(summary.auctions)},
        {QStringLiteral("Stopped"), summary.stopped.isEmpty() ? QStringLiteral("No: the session ran to its end")
                                                              : cell(summary.stopped)},
        {QStringLiteral("Matching"), cell(humanize(market.matching))},
        {QStringLiteral("Continuous session"),
         market.continuousSeconds > 0 ? Format::clock(market.continuousSeconds * 1000) : QString()},
        {QStringLiteral("Versions"), QStringLiteral("market model %1, book rules %2, engine ABI %3")
                                         .arg(summary.marketModelVersion)
                                         .arg(summary.bookRulesVersion)
                                         .arg(summary.engineAbi)},
        {QStringLiteral("Configuration digest"), hash(summary.configSha256)},
        {QStringLiteral("Result digest"), hash(summary.resultSha256)},
    });
    QVector<QStringList> phases;
    for (const MarketPhase& phase : market.phases)
        phases.append({Format::clock(phase.timeMs), cell(humanize(phase.phase)), cell(humanize(phase.cause))});
    if (!phases.isEmpty()) {
        out += heading(2, QStringLiteral("Session phases"));
        out += table({QStringLiteral("Time"), QStringLiteral("Phase"), QStringLiteral("Cause")}, phases);
    }
    QVector<QStringList> auctions;
    for (const MarketAuction& auction : market.auctions)
        auctions.append({Format::clock(auction.timeMs), cell(humanize(auction.kind)), cell(humanize(auction.rule)),
                         Format::price(auction.price, market.priceScale), Format::price(auction.reference, market.priceScale),
                         Format::integer(auction.volume), Format::integer(auction.imbalance), QString::number(auction.orders)});
    if (!auctions.isEmpty()) {
        out += heading(2, QStringLiteral("Auctions"));
        out += table({QStringLiteral("Time"), QStringLiteral("Auction"), QStringLiteral("Rule"), QStringLiteral("Price"),
                      QStringLiteral("Reference"), QStringLiteral("Volume"), QStringLiteral("Imbalance"),
                      QStringLiteral("Orders")},
                     auctions);
    }
    QVector<QStringList> accounts;
    for (const MarketAccount& account : market.accounts)
        accounts.append({cell(account.name), cell(humanize(account.kind)), Format::integer(account.position),
                         Format::integer(account.bought), Format::integer(account.sold),
                         Format::decimal(account.pnlCurrency)});
    if (!accounts.isEmpty()) {
        out += heading(2, QStringLiteral("Participants"));
        out += QStringLiteral("Simulated profit and loss of synthetic agents, marked at the last simulated trade.\n\n");
        out += table({QStringLiteral("Participant"), QStringLiteral("Kind"), QStringLiteral("Position"),
                      QStringLiteral("Bought"), QStringLiteral("Sold"), QStringLiteral("Simulated P&L")},
                     accounts);
    }
    return out;
}

QString marketAnalyticsMarkdown(const MarketAnalytics& analytics, double priceScale)
{
    QString out = heading(2, QStringLiteral("Analytics"));
    out += Markdown::labels({marketBadge(analytics.label)});
    out += fieldTable({
        {QStringLiteral("Trades"), Format::integer(analytics.trades)},
        {QStringLiteral("Volume"), Format::integer(analytics.volume)},
        {QStringLiteral("VWAP"), Format::price(analytics.vwap, priceScale)},
        {QStringLiteral("High"), Format::price(analytics.high, priceScale)},
        {QStringLiteral("Low"), Format::price(analytics.low, priceScale)},
        {QStringLiteral("Average quoted spread"), analytics.spreadBps ? QStringLiteral("%1 bps").arg(Format::decimal(analytics.spreadBps)) : QString()},
        {QStringLiteral("Session volatility"), Format::percent(analytics.sessionVolatility)},
    });
    QVector<QStringList> venues;
    for (auto it = analytics.volumeByVenue.constBegin(); it != analytics.volumeByVenue.constEnd(); ++it)
        venues.append({humanize(it.key()), Format::integer(it.value())});
    if (!venues.isEmpty())
        out += table({QStringLiteral("Venue"), QStringLiteral("Volume")}, venues);
    QVector<QStringList> rows;
    for (const ExecutionReport& report : analytics.execution)
        rows.append({cell(report.name), cell(humanize(report.side)), Format::integer(report.quantity),
                     Format::integer(report.filled), Format::percent(report.fillRate, 1),
                     Format::percent(report.participation, 1), Format::decimal(report.slippageBps),
                     Format::decimal(report.spreadCostBps), Format::decimal(report.permanentImpactBps),
                     Format::decimal(report.temporaryImpactBps), Format::decimal(report.squareRootReferenceBps)});
    if (!rows.isEmpty()) {
        out += heading(3, QStringLiteral("Execution agents"));
        out += QStringLiteral("Costs in basis points of the arrival mid, positive when they hurt; measured on the "
                              "simulated book.\n\n");
        out += table({QStringLiteral("Agent"), QStringLiteral("Side"), QStringLiteral("Quantity"), QStringLiteral("Filled"),
                      QStringLiteral("Fill rate"), QStringLiteral("Participation"), QStringLiteral("Slippage"),
                      QStringLiteral("Spread cost"), QStringLiteral("Permanent impact"),
                      QStringLiteral("Temporary impact"), QStringLiteral("Square-root reference")},
                     rows);
    }
    if (!analytics.squareRootFormula.isEmpty()) {
        out += QStringLiteral("**Square-root reference.** %1. %2\n")
                   .arg(code(analytics.squareRootFormula), escape(analytics.squareRootNote));
    }
    return out;
}

} // namespace quanta::desktop::labs
