#include "ai/AiJson.h"

#include <QCryptographicHash>
#include <QJsonDocument>
#include <QJsonParseError>
#include <QRegularExpression>

namespace quanta::desktop::ai::AiJson {

QString stripThinking(const QString& text)
{
    static const QRegularExpression block(
        QStringLiteral("<(think|thinking|reasoning)>.*?</\\1>"),
        QRegularExpression::DotMatchesEverythingOption
            | QRegularExpression::CaseInsensitiveOption);
    QString out = text;
    out.remove(block);
    // An unterminated opener means the reply was cut off mid-thought; there is
    // no answer after it to keep.
    static const QRegularExpression dangling(
        QStringLiteral("<(think|thinking|reasoning)>.*"),
        QRegularExpression::DotMatchesEverythingOption
            | QRegularExpression::CaseInsensitiveOption);
    out.remove(dangling);
    return out.trimmed();
}

QString stripFences(const QString& text)
{
    QString out = text.trimmed();
    static const QRegularExpression opening(QStringLiteral("^```[A-Za-z0-9_-]*\\s*"));
    static const QRegularExpression closing(QStringLiteral("\\s*```$"));
    out.remove(opening);
    out.remove(closing);
    return out.trimmed();
}

bool parseObject(const QString& text, QJsonObject* out, QString* error)
{
    const QString cleaned = stripFences(stripThinking(text));
    if (cleaned.isEmpty()) {
        if (error)
            *error = QStringLiteral("The model returned no content.");
        return false;
    }
    QJsonParseError parse{};
    const QJsonDocument document = QJsonDocument::fromJson(cleaned.toUtf8(), &parse);
    if (parse.error != QJsonParseError::NoError) {
        if (error)
            *error = QStringLiteral("The reply was not valid JSON: %1").arg(parse.errorString());
        return false;
    }
    if (!document.isObject()) {
        if (error)
            *error = QStringLiteral("The reply was valid JSON but not an object.");
        return false;
    }
    if (out)
        *out = document.object();
    return true;
}

QString hashInput(const QJsonObject& input)
{
    const QByteArray canonical = QJsonDocument(input).toJson(QJsonDocument::Compact);
    return QString::fromLatin1(
        QCryptographicHash::hash(canonical, QCryptographicHash::Sha256).toHex());
}

} // namespace quanta::desktop::ai::AiJson
