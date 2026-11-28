#pragma once

#include <QByteArray>
#include <QDateTime>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QJsonValue>
#include <QString>
#include <functional>

namespace quanta::desktop {

class JsonUtil
{
public:
    static QJsonDocument parse(const QByteArray& data, bool* ok = nullptr);
    static QJsonDocument parse(const QString& data, bool* ok = nullptr);
    static QByteArray compact(const QJsonDocument& document);
    static QByteArray pretty(const QJsonDocument& document);
    static bool readFile(const QString& path, QJsonDocument* document, QString* error = nullptr);
    static bool writeFile(const QString& path, const QJsonValue& value, QString* error = nullptr,
                          bool atomic = true);
    static QString nowIso();
    static QString uuid();
    static QString sha256File(const QString& path, QString* error = nullptr);
    static QString sha256(const QByteArray& data);
    static QString safeFileName(const QString& value, const QString& fallback = QStringLiteral("item"));
    static QString formatBytes(qint64 bytes);
    static QString formatDuration(qint64 milliseconds);
    static QJsonValue findKeyIgnoreCase(const QJsonObject& object, const QString& key);
    static QJsonObject objectOrEmpty(const QJsonValue& value);
    static QJsonArray arrayOrEmpty(const QJsonValue& value);
    static QString stringOr(const QJsonValue& value, const QString& fallback = {});
    static double numberOr(const QJsonValue& value, double fallback = 0.0);
    static bool boolOr(const QJsonValue& value, bool fallback = false);
    static QStringList strings(const QJsonArray& array);
};

} // namespace quanta::desktop