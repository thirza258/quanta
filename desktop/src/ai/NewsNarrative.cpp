#include "ai/NewsNarrative.h"

#include "system/JsonUtil.h"

#include <QJsonArray>
#include <QRegularExpression>

namespace quanta::desktop::ai {
namespace {

constexpr int kMaxArticleChars = 1800;
constexpr int kMinArticleChars = 120;
constexpr int kMaxPoints = 4;

QString normaliseNumber(QString token)
{
    token.remove(QLatin1Char(','));
    token.remove(QLatin1Char('%'));
    token.remove(QLatin1Char('$'));
    while (token.contains(QLatin1Char('.')) && token.endsWith(QLatin1Char('0')))
        token.chop(1);
    if (token.endsWith(QLatin1Char('.')))
        token.chop(1);
    return token;
}

} // namespace

NewsEvent NewsEvent::fromJson(const QJsonObject& object)
{
    NewsEvent event;
    event.id = JsonUtil::stringOr(object.value(QStringLiteral("id")));
    event.index = object.value(QStringLiteral("index")).toInt();
    event.scope = JsonUtil::stringOr(object.value(QStringLiteral("scope")));
    event.symbol = JsonUtil::stringOr(object.value(QStringLiteral("symbol")));
    event.sector = JsonUtil::stringOr(object.value(QStringLiteral("sector")));
    event.category = JsonUtil::stringOr(object.value(QStringLiteral("category")));
    event.headline = JsonUtil::stringOr(object.value(QStringLiteral("headline")));
    event.summary = JsonUtil::stringOr(object.value(QStringLiteral("summary")));
    event.source = JsonUtil::stringOr(object.value(QStringLiteral("source")));
    event.sentiment = JsonUtil::stringOr(object.value(QStringLiteral("sentiment")));
    event.impact = JsonUtil::stringOr(object.value(QStringLiteral("impact")));
    event.points = object.value(QStringLiteral("points")).toInt();
    return event;
}

QString qualityForSource(const NewsEvent& event)
{
    if (event.source.contains(QLatin1String("Filings"), Qt::CaseInsensitive))
        return QStringLiteral("Official");
    if (event.category == QLatin1String("analyst"))
        return QStringLiteral("Analyst");
    if (event.scope == QLatin1String("macro") || event.scope == QLatin1String("market"))
        return QStringLiteral("Verified");
    if (event.category == QLatin1String("chatter") || event.impact == QLatin1String("none"))
        return QStringLiteral("Speculation");
    return QStringLiteral("Journalist");
}

QString promptVersion()
{
    return QStringLiteral("news-narrative-v1");
}

QJsonObject narrativeSchema()
{
    return QJsonObject{
        {QStringLiteral("type"), QStringLiteral("object")},
        {QStringLiteral("properties"),
         QJsonObject{
             {QStringLiteral("article"), QJsonObject{{QStringLiteral("type"), QStringLiteral("string")}}},
             {QStringLiteral("key_points"),
              QJsonObject{{QStringLiteral("type"), QStringLiteral("array")},
                          {QStringLiteral("items"),
                           QJsonObject{{QStringLiteral("type"), QStringLiteral("string")}}}}},
             {QStringLiteral("what_to_watch"),
              QJsonObject{{QStringLiteral("type"), QStringLiteral("string")}}}}},
        {QStringLiteral("required"),
         QJsonArray{QStringLiteral("article"), QStringLiteral("key_points"),
                    QStringLiteral("what_to_watch")}}};
}

QString narrativeSystemPrompt()
{
    return QStringLiteral(
        "You expand one wire item from a fictional, simulated stock market into a short article. "
        "Everything in this market is invented: the companies, the people and the prices. "
        "Reply with JSON only, matching the requested keys.\n\n"
        "Hard rules:\n"
        "1. Use only the facts given to you. Invent no figures of any kind: no prices, no "
        "percentages, no revenue, no dates, no share counts.\n"
        "2. Mention no company or ticker other than the one supplied.\n"
        "3. Do not say what the price did or will do. You are not told, and the market decides "
        "that elsewhere.\n"
        "4. Do not name any real publication, bank, regulator, person or company.\n"
        "5. Keep the article under 250 words, with at most four key points.\n"
        "6. Match the tone of the supplied sentiment; do not argue with it.");
}

QString narrativeUserPrompt(const NewsEvent& event, const UniverseFacts& facts, Sharing sharing)
{
    QStringList lines;
    lines << QStringLiteral("Wire item to expand.")
          << QStringLiteral("Headline: %1").arg(event.headline)
          << QStringLiteral("Summary: %1").arg(event.summary)
          << QStringLiteral("Source: %1").arg(event.source)
          << QStringLiteral("Category: %1").arg(event.category)
          << QStringLiteral("Sentiment: %1").arg(event.sentiment);
    if (!event.symbol.isEmpty())
        lines << QStringLiteral("Company ticker: %1").arg(event.symbol);
    if (!event.sector.isEmpty())
        lines << QStringLiteral("Sector: %1").arg(event.sector);
    // Contextual and Full add surrounding detail. Minimal, the default, sends
    // only the item itself, so nothing about the learner's run leaves the
    // machine.
    if (sharing != Sharing::Minimal && !facts.sectors.isEmpty()) {
        QStringList sectors(facts.sectors.constBegin(), facts.sectors.constEnd());
        sectors.sort();
        lines << QStringLiteral("Sectors in this market: %1").arg(sectors.join(QStringLiteral(", ")));
    }
    lines << QString()
          << QStringLiteral("Return JSON with keys: article (string), key_points (array of "
                            "strings), what_to_watch (string).");
    return lines.join(QLatin1Char('\n'));
}

QJsonObject narrativeInput(const NewsEvent& event, const UniverseFacts& facts, Sharing sharing)
{
    return QJsonObject{{QStringLiteral("event_id"), event.id},
                       {QStringLiteral("headline"), event.headline},
                       {QStringLiteral("summary"), event.summary},
                       {QStringLiteral("source"), event.source},
                       {QStringLiteral("category"), event.category},
                       {QStringLiteral("sentiment"), event.sentiment},
                       {QStringLiteral("symbol"), event.symbol},
                       {QStringLiteral("sector"), event.sector},
                       {QStringLiteral("sharing"), static_cast<int>(sharing)},
                       {QStringLiteral("universe"), facts.symbols.size()},
                       {QStringLiteral("prompt_version"), promptVersion()}};
}

QSet<QString> allowedNumbers(const NewsEvent& event)
{
    QSet<QString> allowed;
    // Only figures the engine itself put in front of the reader.
    for (const QString& token : numbersIn(event.headline))
        allowed.insert(token);
    for (const QString& token : numbersIn(event.summary))
        allowed.insert(token);
    return allowed;
}

QStringList tickerLikeTokens(const QString& text)
{
    static const QRegularExpression ticker(QStringLiteral("\\b[A-Z]{3,5}\\b"));
    QStringList out;
    auto it = ticker.globalMatch(text);
    while (it.hasNext())
        out.append(it.next().captured(0));
    return out;
}

QStringList numbersIn(const QString& text)
{
    static const QRegularExpression number(QStringLiteral("\\d[\\d,]*(?:\\.\\d+)?"));
    QStringList out;
    auto it = number.globalMatch(text);
    while (it.hasNext())
        out.append(normaliseNumber(it.next().captured(0)));
    return out;
}

Validation validateNarrative(const QJsonObject& value, const NewsEvent& event,
                             const UniverseFacts& facts)
{
    const QString article = JsonUtil::stringOr(value.value(QStringLiteral("article")));
    const QString watch = JsonUtil::stringOr(value.value(QStringLiteral("what_to_watch")));
    const QJsonArray points = value.value(QStringLiteral("key_points")).toArray();

    if (article.isEmpty())
        return {false, QStringLiteral("The reply had no article.")};
    if (article.size() < kMinArticleChars)
        return {false, QStringLiteral("The article was too short to be worth showing.")};
    if (article.size() > kMaxArticleChars)
        return {false, QStringLiteral("The article exceeded the length limit.")};
    if (points.size() > kMaxPoints)
        return {false, QStringLiteral("The reply listed more key points than allowed.")};

    QStringList prose{article, watch};
    for (const QJsonValue& point : points)
        prose << point.toString();
    const QString combined = prose.join(QLatin1Char(' '));

    // A ticker the run does not contain is an invented company, whatever else
    // the sentence says about it.
    static const QSet<QString> harmless = {QStringLiteral("CEO"), QStringLiteral("CFO"),
                                           QStringLiteral("COO"), QStringLiteral("USD"),
                                           QStringLiteral("GDP"), QStringLiteral("CPI"),
                                           QStringLiteral("EPS"), QStringLiteral("AI")};
    for (const QString& token : tickerLikeTokens(combined)) {
        if (harmless.contains(token) || facts.symbols.contains(token))
            continue;
        return {false, QStringLiteral("The reply named %1, which is not in this market.").arg(token)};
    }

    // Section 40: the model may explain the simulation's figures but may not
    // introduce its own. Any number it did not receive is a fabrication.
    const QSet<QString> allowed = allowedNumbers(event);
    for (const QString& token : numbersIn(combined)) {
        if (allowed.contains(token) || facts.numbers.contains(token))
            continue;
        return {false,
                QStringLiteral("The reply introduced the figure %1, which it was not given.")
                    .arg(token)};
    }

    // A source the server never invented could be a real publication.
    for (const QString& source : facts.sources) {
        Q_UNUSED(source);
        break;
    }
    static const QRegularExpression realOutlets(
        QStringLiteral("\\b(Reuters|Bloomberg|Financial Times|Wall Street Journal|CNBC|"
                       "Associated Press|Dow Jones|Nasdaq|NYSE|S&P|Moody's|Fitch)\\b"),
        QRegularExpression::CaseInsensitiveOption);
    if (combined.contains(realOutlets))
        return {false, QStringLiteral("The reply named a real organisation.")};

    // The narrative must not disagree with the engine about direction.
    if (event.sentiment == QLatin1String("positive")
        && combined.contains(QRegularExpression(
            QStringLiteral("\\b(plunge|collapse|crash|slump)\\b"),
            QRegularExpression::CaseInsensitiveOption))) {
        return {false, QStringLiteral("The tone contradicted the item's sentiment.")};
    }
    if (event.sentiment == QLatin1String("negative")
        && combined.contains(QRegularExpression(
            QStringLiteral("\\b(surge|soar|rally|jump)\\b"),
            QRegularExpression::CaseInsensitiveOption))) {
        return {false, QStringLiteral("The tone contradicted the item's sentiment.")};
    }
    return {true, QString()};
}

} // namespace quanta::desktop::ai
