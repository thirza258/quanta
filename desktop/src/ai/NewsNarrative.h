#pragma once

#include "ai/AiTypes.h"

#include <QJsonObject>
#include <QSet>
#include <QString>
#include <QStringList>

namespace quanta::desktop::ai {

/// The deterministic event a narrative is written around.
///
/// Every field here came from the server, which has already decided the market
/// consequence. The model is given this and asked to expand the summary; it is
/// never asked what the event should do to a price.
struct NewsEvent
{
    QString id;
    int index = 0;
    QString scope;              ///< company, sector, macro, market
    QString symbol;
    QString sector;
    QString category;
    QString headline;
    QString summary;
    QString source;
    QString sentiment;          ///< positive, negative, neutral
    QString impact;             ///< high, medium, low, none
    int points = 0;             ///< Basis points of modelled move. Engine's number.

    static NewsEvent fromJson(const QJsonObject& object);
};

/// What the simulation permits a narrative to mention.
struct UniverseFacts
{
    QSet<QString> symbols;      ///< Every ticker in the run.
    QSet<QString> sectors;
    QSet<QString> sources;      ///< The server's invented wires, brokers, filings.
    QSet<QString> numbers;      ///< Canonical forms of every figure supplied.
};

/// Information quality, derived from the event rather than asked of the model
/// (PRD section 11). A filing is official because it is a filing, not because
/// a model rated its own confidence.
QString qualityForSource(const NewsEvent& event);

/// Prompt version. Bumping this invalidates cached narratives, which is the
/// point: a changed prompt is a different artifact.
QString promptVersion();

/// The schema the model is asked to fill. Narrative only: no numbers, no
/// sentiment, no impact, because those already exist and are authoritative.
QJsonObject narrativeSchema();

QString narrativeSystemPrompt();
QString narrativeUserPrompt(const NewsEvent& event, const UniverseFacts& facts, Sharing sharing);

/// The canonical input for the cache key and provenance hash.
QJsonObject narrativeInput(const NewsEvent& event, const UniverseFacts& facts, Sharing sharing);

struct Validation
{
    bool ok = false;
    QString reason;
};

/// Reject anything the model was not entitled to say.
///
/// A rejection is not an error state to recover from: the caller falls back to
/// the engine's own headline and summary, which were always going to be
/// correct. That is what makes it safe to show generated text at all.
Validation validateNarrative(const QJsonObject& value, const NewsEvent& event,
                             const UniverseFacts& facts);

/// Collect the figures a narrative is allowed to contain.
QSet<QString> allowedNumbers(const NewsEvent& event);

/// Tokens that look like tickers, for the universe check.
QStringList tickerLikeTokens(const QString& text);

/// Numbers appearing in free text, normalised for comparison.
QStringList numbersIn(const QString& text);

} // namespace quanta::desktop::ai
