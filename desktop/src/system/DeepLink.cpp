#include "system/DeepLink.h"

#include "app/Paths.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"

#include <QCoreApplication>
#include <QDir>
#include <QFileInfo>
#include <QJsonDocument>
#include <QSettings>
#include <QUrl>
#include <QUrlQuery>

namespace quanta::desktop {

DeepLinkTarget DeepLinkTarget::parse(const QString& text)
{
    DeepLinkTarget target;
    target.raw = text;
    const QUrl url(text.trimmed(), QUrl::StrictMode);
    if (!url.isValid() || url.scheme().compare(QLatin1String("quanta"), Qt::CaseInsensitive) != 0) {
        target.error = QStringLiteral("Not a Quanta link.");
        return target;
    }
    QStringList parts;
    if (!url.host().isEmpty())
        parts.append(url.host());
    for (const QString& part : url.path().split(QLatin1Char('/'), Qt::SkipEmptyParts))
        parts.append(part);
    if (parts.isEmpty()) {
        target.error = QStringLiteral("The Quanta link does not name a destination.");
        return target;
    }
    target.type = parts.takeFirst().toLower();
    static const QStringList allowed = {
        QStringLiteral("dashboard"), QStringLiteral("curriculum"), QStringLiteral("course"),
        QStringLiteral("lesson"), QStringLiteral("simulator"), QStringLiteral("research"),
        QStringLiteral("strategy"), QStringLiteral("project"), QStringLiteral("dataset"),
        QStringLiteral("certificates"), QStringLiteral("assistant"), QStringLiteral("settings"),
    };
    if (!allowed.contains(target.type)) {
        target.error = QStringLiteral("Unsupported Quanta link destination.");
        return target;
    }
    if (target.type == QLatin1String("lesson") || target.type == QLatin1String("course")
        || target.type == QLatin1String("project") || target.type == QLatin1String("dataset")) {
        if (parts.isEmpty()) {
            target.error = QStringLiteral("The Quanta link is missing its identifier.");
            return target;
        }
        target.id = parts.join(QLatin1Char('/'));
    } else if (target.type == QLatin1String("research")) {
        if (parts.size() >= 2 && parts.first() == QLatin1String("experiment"))
            target.id = parts.at(1);
        else if (!parts.isEmpty())
            target.id = parts.join(QLatin1Char('/'));
    }
    target.valid = true;
    return target;
}

bool DeepLinkTarget::isQuantaUrl(const QString& url)
{
    return url.trimmed().startsWith(QLatin1String("quanta://"), Qt::CaseInsensitive);
}

DeepLink::DeepLink(QObject* parent)
    : QObject(parent)
{
}

bool DeepLink::registerUrlScheme(QString* error)
{
#if defined(Q_OS_WIN)
    const QString app = QDir::toNativeSeparators(QCoreApplication::applicationFilePath());
    QSettings registry(QStringLiteral("HKEY_CURRENT_USER\\Software\\Classes\\quanta"), QSettings::NativeFormat);
    registry.setValue(QStringLiteral("."), QStringLiteral("URL:Quanta Protocol"));
    registry.setValue(QStringLiteral("URL Protocol"), QString());
    registry.setValue(QStringLiteral("DefaultIcon/."), QStringLiteral("%1,0").arg(app));
    registry.setValue(QStringLiteral("shell/open/command/."),
                      QStringLiteral("\"%1\" \"%2\"").arg(app, QStringLiteral("%1")));
    registry.sync();
    if (registry.status() != QSettings::NoError) {
        if (error)
            *error = QStringLiteral("Unable to register the quanta:// URL scheme in the registry.");
        return false;
    }
    return true;
#elif defined(Q_OS_MACOS)
    // The bundle Info.plist declares the scheme; nothing to register at runtime.
    return true;
#else
    Q_UNUSED(error)
    // Linux desktop integration registers the scheme through the installed
    // .desktop file (MimeType=x-scheme-handler/quanta).
    return true;
#endif
}

bool DeepLink::registerFileAssociations(QString* error)
{
#if defined(Q_OS_WIN)
    const QString app = QDir::toNativeSeparators(QCoreApplication::applicationFilePath());
    const QStringList extensions = {
        QStringLiteral(".qproject"), QStringLiteral(".qexperiment"), QStringLiteral(".qdataset"),
        QStringLiteral(".qstrategy"), QStringLiteral(".qreport"),
    };
    for (const QString& extension : extensions) {
        QSettings registry(QStringLiteral("HKEY_CURRENT_USER\\Software\\Classes\\%1").arg(extension),
                           QSettings::NativeFormat);
        registry.setValue(QStringLiteral("."), QStringLiteral("Quanta %1").arg(extension));
        registry.setValue(QStringLiteral("DefaultIcon/."), QStringLiteral("%1,0").arg(app));
        registry.setValue(QStringLiteral("shell/open/command/."),
                          QStringLiteral("\"%1\" \"%2\"").arg(app, QStringLiteral("%1")));
        registry.sync();
        if (registry.status() != QSettings::NoError) {
            if (error)
                *error = QStringLiteral("Unable to register Quanta file associations.");
            return false;
        }
        QSettings openWith(
            QStringLiteral("HKEY_CURRENT_USER\\Software\\Classes\\%1\\OpenWithProgids").arg(extension),
            QSettings::NativeFormat);
        openWith.setValue(QStringLiteral("Quanta.Document"), QString());
        openWith.sync();
    }
    return true;
#else
    Q_UNUSED(error)
    return true;
#endif
}

QString DeepLink::fileType(const QString& path)
{
    const QString suffix = QFileInfo(path).suffix().toLower();
    if (suffix == QLatin1String("qproject"))
        return QStringLiteral("project");
    if (suffix == QLatin1String("qexperiment"))
        return QStringLiteral("experiment");
    if (suffix == QLatin1String("qdataset"))
        return QStringLiteral("dataset");
    if (suffix == QLatin1String("qstrategy"))
        return QStringLiteral("strategy");
    if (suffix == QLatin1String("qreport"))
        return QStringLiteral("report");
    return {};
}

bool DeepLink::validateFileType(const QString& path, QString* error)
{
    const QString type = fileType(path);
    if (type.isEmpty()) {
        if (error)
            *error = QStringLiteral("Unsupported Quanta file type.");
        return false;
    }
    QFileInfo info(path);
    if (!info.exists() || !info.isFile() || info.size() > 4 * 1024 * 1024) {
        if (error)
            *error = QStringLiteral("The Quanta file is missing or unexpectedly large.");
        return false;
    }
    QJsonDocument document;
    if (!JsonUtil::readFile(path, &document, error))
        return false;
    if (!document.isObject()) {
        if (error)
            *error = QStringLiteral("The Quanta file is not valid JSON.");
        return false;
    }
    const QJsonObject object = document.object();
    QString expected;
    if (type == QLatin1String("project"))
        expected = QStringLiteral("quanta-project");
    else if (type == QLatin1String("experiment"))
        expected = QStringLiteral("quanta-experiment");
    else if (type == QLatin1String("dataset"))
        expected = QStringLiteral("quanta-dataset");
    else if (type == QLatin1String("strategy"))
        expected = QStringLiteral("quanta-strategy");
    else
        expected = QStringLiteral("quanta-report");
    if (JsonUtil::stringOr(object.value(QStringLiteral("format"))) != expected) {
        if (error)
            *error = QStringLiteral("The file does not declare the expected Quanta format.");
        return false;
    }
    const int version = object.value(QStringLiteral("version")).toInt(-1);
    if (version < 1 || version > 1) {
        if (error)
            *error = QStringLiteral("This file uses an unsupported format version (%1).").arg(version);
        return false;
    }
    if (type == QLatin1String("project")) {
        const QString entry = JsonUtil::stringOr(object.value(QStringLiteral("entry")));
        if (entry.isEmpty() || entry.startsWith(QLatin1Char('/')) || entry.startsWith(QLatin1Char('\\'))
            || entry.contains(QLatin1Char('\\')) || entry.contains(QStringLiteral(".."))
            || entry.contains(QLatin1Char(':'))) {
            if (error)
                *error = QStringLiteral("The project entry path is unsafe.");
            return false;
        }
    }
    return true;
}

} // namespace quanta::desktop