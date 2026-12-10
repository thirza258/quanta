#pragma once

// How the desktop labels lab objects (PRD §12.3). The rules match the web:
// synthetic data is never shown without saying so, user-supplied data is never
// called verified history, and simulated or hypothetical results never read as
// actual performance. The server's own label text is preferred; when a flag or
// label is missing, the cautious label is shown, never none.

#include "labs/LabsModels.h"

#include <QString>
#include <QUrl>

namespace quanta::desktop::labs {

enum class Tone { Neutral, Info, Warning, Positive, Negative };

struct Badge
{
    QString text;   // short words shown on the badge
    QString detail; // the full label, shown as a tooltip or a notice
    Tone tone = Tone::Neutral;
};

namespace LabelText {
// The web's own wording (frontend/src/features/data/model/labels.ts and
// features/research/components/models/StageBadge.tsx).
inline const QString Synthetic = QStringLiteral("Synthetic — not historical");
inline const QString UserSupplied = QStringLiteral("User-supplied — unverified");
inline const QString SyntheticModel = QStringLiteral("Synthetic data");
inline const QString SyntheticModelDetail = QStringLiteral("Trained on generated data, not market history");
inline const QString InSample = QStringLiteral("In sample");
inline const QString OutOfSample = QStringLiteral("Out of sample");
inline const QString StudyInSample = QStringLiteral("In sample (validation, selected on)");
inline const QString StudyOutOfSample = QStringLiteral("Out of sample (test window)");

// Desktop wording for what the web says in context.
inline const QString Historical = QStringLiteral("Historical data — imported");
inline const QString UnknownOrigin = QStringLiteral("Data origin not recorded");
inline const QString SimulatedBacktest = QStringLiteral("Simulated backtest — not actual performance");
inline const QString SimulatedBacktestDetail = QStringLiteral(
    "Backtest figures are simulated on the run's dataset with modelled costs. They are not actual "
    "investment performance, not a forecast and not investment advice.");
inline const QString FullPeriod = QStringLiteral("Full period (in-sample and out-of-sample bars together)");
inline const QString SimulatedHypothetical = QStringLiteral("Simulated and hypothetical");
inline const QString RiskDisclaimer = QStringLiteral(
    "Simulated and hypothetical results, computed from the stated inputs and models. They are not "
    "actual performance, not a forecast and not investment advice.");
inline const QString HypotheticalScenario = QStringLiteral("Hypothetical scenario");
inline const QString SimulatedMarket = QStringLiteral("Simulated market");
inline const QString MarketDisclaimer = QStringLiteral(
    "Simulated market: synthetic agents trading on a simulated order book. Not market data, not a "
    "forecast and not actual performance.");
inline const QString ModelNotice = QStringLiteral(
    "Staging and Production-ready are labels only. Quanta runs research and simulations: there is no "
    "live deployment, broker connection or real-money trading.");
inline const QString ReadOnly = QStringLiteral(
    "Read-only on the desktop. Create, edit, run and delete these objects on the web.");
} // namespace LabelText

/// A dataset, version, series or quality result: synthetic, user-supplied or unknown.
Badge dataOriginBadge(const DataLabel& data);
/// The data a research run read, from its provenance or, before a run, the specification's kind.
Badge researchDataBadge(const DatasetProvenance& dataset);
Badge researchDataBadge(const QString& specKind);
/// Every research backtest figure is simulated.
Badge simulatedBacktestBadge();
/// A model version or model trained on generated data.
Badge modelDataBadge(bool synthetic);
/// A risk report: the server's nature and disclaimer, or the cautious default.
Badge riskNatureBadge(const QString& nature, const QString& disclaimer);
Badge scenarioBadge(const QString& kind, const QString& source);
/// A market simulation is always simulated; a missing flag does not change that.
Badge marketBadge(const QString& label);

/// "production_ready" -> "Production-ready"; "WARNINGS" -> "Warnings".
QString humanize(const QString& value);
QString stageLabel(const QString& stage);
/// A status's tone, case-insensitive: completed/pass/validated are positive, failed negative…
Tone statusTone(const QString& status);

// ---------------------------------------------------------------- "Open on the web"

enum class WebTarget {
    ResearchHome,
    Experiment, // also runs and studies: they live on their experiment's page
    ModelRegistry,
    Model,
    DataLab,
    Dataset,
    DatasetVersions,
    DatasetLineage,
    DatasetQuality,
    DatasetExplorer,
    RiskLab,
    RiskReport,
    MarketLab,
    MarketSimulation,
};

/// The web page for a lab object. `serverUrl` is the address the desktop already
/// uses for the API and for certificate links; the web is served from the same
/// origin. An empty id falls back to the lab's top page. `parentId` is the risk
/// report's portfolio: the web selects a report within its portfolio.
QUrl webUrl(const QString& serverUrl, WebTarget target, const QString& id = {}, const QString& parentId = {});

} // namespace quanta::desktop::labs
