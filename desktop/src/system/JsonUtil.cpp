#include "system/JsonUtil.h"

#include <QCryptographicHash>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QRegularExpression>
#include <QSaveFile>
#include <QUuid>

namespace quanta::desktop {

QJsonDocument JsonUtil::parse(const QByteArray& data, bool* ok)
{
    QJsonParseError error;
    const QJsonDocument document = QJsonDocument::fromJson(data, &error);
    const bool valid = error.error == QJsonParseError::NoError;
    if (ok)
        *ok = valid;
    return valid ? document : QJsonDocument();
}

QJsonDocument JsonUtil::parse(const QString& data, bool* ok)
{
    return parse(data.toUtf8(), ok);
}

QByteArray JsonUtil::compact(const QJsonDocument& document)
{
    return document.toJson(QJsonDocument::Compact);
}

QByteArray JsonUtil::pretty(const QJsonDocument& document)
{
    return document.toJson(QJsonDocument::Indented);
}

bool JsonUtil::readFile(const QString& path, QJsonDocument* document, QString* error)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        if (error)
            *error = QStringLiteral("Unable to read %1.").arg(QDir::toNativeSeparators(path));
        return false;
    }
    const QByteArray data = file.readAll();
    bool ok = false;
    const QJsonDocument parsed = parse(data, &ok);
    if (!ok) {
        if (error)
            *error = QStringLiteral("%1 does not contain valid JSON.").arg(QDir::toNativeSeparators(path));
        return false;
    }
    if (document)
        *document = parsed;
    return true;
}

bool JsonUtil::writeFile(const QString& path, const QJsonValue& value, QString* error, bool atomic)
{
    const QByteArray data = pretty(QJsonDocument(value.isObject() ? QJsonDocument(value.toObject())
                                                                : QJsonDocument(value.toArray())));
    if (atomic) {
        QSaveFile file(path);
        if (!file.open(QIODevice::WriteOnly)) {
            if (error)
                *error = QStringLiteral("Unable to write %1.").arg(QDir::toNativeSeparators(path));
            return false;
        }
        file.write(data);
        if (!file.commit()) {
            if (error)
                *error = QStringLiteral("Unable to save %1.").arg(QDir::toNativeSeparators(path));
            return false;
        }
        return true;
    }
    QFile file(path);
    if (!file.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        if (error)
            *error = QStringLiteral("Unable to write %1.").arg(QDir::toNativeSeparators(path));
        return false;
    }
    if (file.write(data) != data.size()) {
        if (error)
            *error = QStringLiteral("Unable to finish writing %1.").arg(QDir::toNativeSeparators(path));
        return false;
    }
    return true;
}

QString JsonUtil::nowIso()
{
    return QDateTime::currentDateTimeUtc().toString(Qt::ISODateWithMs);
}

QString JsonUtil::uuid()
{
    return QUuid::createUuid().toString(QUuid::WithoutBraces);
}

QString JsonUtil::sha256File(const QString& path, QString* error)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        if (error)
            *error = QStringLiteral("Unable to read %1 for fingerprinting.").arg(QDir::toNativeSeparators(path));
        return {};
    }
    QCryptographicHash hash(QCryptographicHash::Sha256);
    if (!hash.addData(&file)) {
        if (error)
            *error = QStringLiteral("Unable to fingerprint %1.").arg(QDir::toNativeSeparators(path));
        return {};
    }
    return QString::fromLatin1(hash.result().toHex());
}

QString JsonUtil::sha256(const QByteArray& data)
{
    return QString::fromLatin1(QCryptographicHash::hash(data, QCryptographicHash::Sha256).toHex());
}

QString JsonUtil::safeFileName(const QString& value, const QString& fallback)
{
    QString name = value.trimmed();
    name.replace(QRegularExpression(QStringLiteral("[\\\\/:*?\"<>|\\x00-\\x1f]")), QStringLiteral("-"));
    name.replace(QRegularExpression(QStringLiteral("\\.\\.+")), QStringLiteral("."));
    name = name.left(80).trimmed();
    while (name.endsWith(QLatin1Char('.')) || name.endsWith(QLatin1Char(' ')))
        name.chop(1);
    return name.isEmpty() ? fallback : name;
}

QString JsonUtil::formatBytes(qint64 bytes)
{
    static const QStringList units = {QStringLiteral("B"), QStringLiteral("KB"), QStringLiteral("MB"),
                                      QStringLiteral("GB"), QStringLiteral("TB")};
    double size = static_cast<double>(qMax<qint64>(0, bytes));
    int unit = 0;
    while (size >= 1024.0 && unit + 1 < units.size()) {
        size /= 1024.0;
        ++unit;
    }
    return QStringLiteral("%1 %2").arg(size, 0, 'f', unit == 0 ? 0 : 1).arg(units.at(unit));
}

QString JsonUtil::formatDuration(qint64 milliseconds)
{
    const qint64 seconds = qMax<qint64>(0, milliseconds) / 1000;
    const qint64 hours = seconds / 3600;
    const qint64 minutes = (seconds % 3600) / 60;
    const qint64 secs = seconds % 60;
    if (hours > 0)
        return QStringLiteral("%1:%2:%3").arg(hours, 2, 10, QLatin1Char('0'))
            .arg(minutes, 2, 10, QLatin1Char('0')).arg(secs, 2, 10, QLatin1Char('0'));
    return QStringLiteral("%1:%2").arg(minutes, 2, 10, QLatin1Char('0')).arg(secs, 2, 10, QLatin1Char('0'));
}

QJsonValue JsonUtil::findKeyIgnoreCase(const QJsonObject& object, const QString& key)
{
    for (auto it = object.constBegin(); it != object.constEnd(); ++it) {
        if (it.key().compare(key, Qt::CaseInsensitive) == 0)
            return it.value();
    }
    return {};
}

QJsonObject JsonUtil::objectOrEmpty(const QJsonValue& value)
{
    return value.isObject() ? value.toObject() : QJsonObject();
}

QJsonArray JsonUtil::arrayOrEmpty(const QJsonValue& value)
{
    return value.isArray() ? value.toArray() : QJsonArray();
}

QString JsonUtil::stringOr(const QJsonValue& value, const QString& fallback)
{
    return value.isString() ? value.toString() : fallback;
}

double JsonUtil::numberOr(const QJsonValue& value, double fallback)
{
    if (value.isDouble())
        return value.toDouble();
    if (value.isString()) {
        bool ok = false;
        const double parsed = value.toString().toDouble(&ok);
        if (ok)
            return parsed;
    }
    return fallback;
}

bool JsonUtil::boolOr(const QJsonValue& value, bool fallback)
{
    return value.isBool() ? value.toBool() : fallback;
}

QStringList JsonUtil::strings(const QJsonArray& array)
{
    QStringList result;
    result.reserve(array.size());
    for (const QJsonValue& value : array) {
        if (value.isString())
            result.append(value.toString());
    }
    return result;
}

} // namespace quanta::desktop