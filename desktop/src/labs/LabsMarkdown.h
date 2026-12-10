#pragma once

// The Markdown each read-only detail view renders. Built here, outside the UI,
// so the labelling of every view is tested: each document opens with its
// labels, and every metrics block names its sample.

#include "labs/LabsLabels.h"
#include "labs/LabsModels.h"

#include <QString>

#include <optional>

namespace quanta::desktop::labs {

namespace Format {
QString text(const QString& value); // "—" when empty
QString integer(qint64 value);
QString decimal(std::optional<double> value, int decimals = 2);
QString percent(std::optional<double> value, int decimals = 2); // 0.1234 -> "12.34%"
QString signedPercent(std::optional<double> value, int decimals = 2);
QString money(std::optional<double> value, const QString& currency = {});
QString bytes(qint64 value);
QString shortHash(const QString& sha, int length = 12);
QString instant(const QString& iso); // "2026-12-10 10:14 UTC"; dates pass through
QString duration(qint64 milliseconds);
QString clock(qint64 milliseconds); // session time "00:32:10.250"
QString price(std::optional<double> ticks, double priceScale);
/// A metric by its key: returns, drawdowns and rates as percentages, ratios as decimals.
QString metric(const Metrics& metrics, const QString& key);
QString metricName(const QString& key);
} // namespace Format

namespace Markdown {
/// Backslash-escapes Markdown and HTML syntax in text that came from the server or a user.
QString escape(const QString& text);
/// As escape(), for a table cell: newlines become spaces.
QString cell(const QString& text);
/// "**Synthetic — not historical** · …" with each badge's detail below it, in italics.
QString labels(const QVector<Badge>& badges);
} // namespace Markdown

QString experimentMarkdown(const ExperimentDetail& experiment);
QString runMarkdown(const RunDetail& run);
QString studyMarkdown(const StudyTrials& study);
QString modelMarkdown(const ModelDetail& model);
QString modelVersionMarkdown(const ModelVersion& version);
QString datasetMarkdown(const DatasetDetail& dataset);
QString datasetVersionMarkdown(const DatasetVersion& version);
QString qualityMarkdown(const QualityResult& result);
QString riskReportMarkdown(const RiskReportDetail& report);
QString riskScenarioMarkdown(const RiskReportDetail& report);
QString riskMethodologyMarkdown(const RiskReportDetail& report);
QString marketMarkdown(const MarketDetail& market);
QString marketAnalyticsMarkdown(const MarketAnalytics& analytics, double priceScale);

} // namespace quanta::desktop::labs
