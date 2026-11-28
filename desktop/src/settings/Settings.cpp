#include "settings/Settings.h"

#include "app/Paths.h"

#include <QDir>
#include <QFileInfo>
#include <QUrl>

namespace quanta::desktop {

namespace {
constexpr auto kDefaultServer = "https://quant.nevatal.id";
}

Settings::Settings(QObject* parent, const QString& configPath)
    : QObject(parent)
    , m_settings(configPath.isEmpty() ? Paths::configFile() : configPath, QSettings::IniFormat)
{
    QDir().mkpath(QFileInfo(m_settings.fileName()).absolutePath());
}

QString Settings::serverUrl() const
{
    return m_settings.value(QStringLiteral("api/serverUrl"), QString::fromLatin1(kDefaultServer)).toString();
}

void Settings::setServerUrl(const QString& url)
{
    m_settings.setValue(QStringLiteral("api/serverUrl"), normalizedServerUrl(url));
    emit changed();
}

QString Settings::workspacePath() const
{
    return m_settings.value(QStringLiteral("app/workspace"), Paths::defaultWorkspace()).toString();
}

void Settings::setWorkspacePath(const QString& path)
{
    m_settings.setValue(QStringLiteral("app/workspace"), QDir::cleanPath(path));
    emit changed();
}

QString Settings::themeName() const
{
    return m_settings.value(QStringLiteral("app/theme"), QStringLiteral("system")).toString();
}

Settings::Theme Settings::theme() const
{
    const QString name = themeName();
    if (name == QLatin1String("light"))
        return Theme::Light;
    if (name == QLatin1String("dark"))
        return Theme::Dark;
    return Theme::System;
}

void Settings::setThemeName(const QString& name)
{
    m_settings.setValue(QStringLiteral("app/theme"), name);
    emit changed();
}

QString Settings::language() const
{
    return m_settings.value(QStringLiteral("app/language"), QStringLiteral("system")).toString();
}

void Settings::setLanguage(const QString& language)
{
    m_settings.setValue(QStringLiteral("app/language"), language);
    emit changed();
}

bool Settings::notificationsEnabled() const
{
    return m_settings.value(QStringLiteral("notifications/enabled"), true).toBool();
}

void Settings::setNotificationsEnabled(bool enabled)
{
    m_settings.setValue(QStringLiteral("notifications/enabled"), enabled);
    emit changed();
}

bool Settings::jobNotifications() const
{
    return m_settings.value(QStringLiteral("notifications/jobs"), true).toBool();
}

void Settings::setJobNotifications(bool enabled)
{
    m_settings.setValue(QStringLiteral("notifications/jobs"), enabled);
    emit changed();
}

int Settings::apiTimeoutMs() const
{
    return qBound(3000, m_settings.value(QStringLiteral("api/timeoutMs"), 25000).toInt(), 120000);
}

void Settings::setApiTimeoutMs(int timeout)
{
    m_settings.setValue(QStringLiteral("api/timeoutMs"), qBound(3000, timeout, 120000));
    emit changed();
}

bool Settings::allowInsecureLocalhost() const
{
    return m_settings.value(QStringLiteral("api/allowInsecureLocalhost"), true).toBool();
}

QString Settings::pythonPath() const
{
    return m_settings.value(QStringLiteral("execution/pythonPath")).toString();
}

void Settings::setPythonPath(const QString& path)
{
    m_settings.setValue(QStringLiteral("execution/pythonPath"), path);
    emit changed();
}

QString Settings::cCompilerPath() const
{
    return m_settings.value(QStringLiteral("execution/cCompiler")).toString();
}

void Settings::setCCompilerPath(const QString& path)
{
    m_settings.setValue(QStringLiteral("execution/cCompiler"), path);
    emit changed();
}

QString Settings::cppCompilerPath() const
{
    return m_settings.value(QStringLiteral("execution/cppCompiler")).toString();
}

void Settings::setCppCompilerPath(const QString& path)
{
    m_settings.setValue(QStringLiteral("execution/cppCompiler"), path);
    emit changed();
}

QString Settings::sandboxModeName() const
{
    return m_settings.value(QStringLiteral("execution/sandbox"), QStringLiteral("restricted")).toString();
}

Settings::SandboxMode Settings::sandboxMode() const
{
    const QString name = sandboxModeName();
    if (name == QLatin1String("native"))
        return SandboxMode::Native;
    if (name == QLatin1String("server"))
        return SandboxMode::Server;
    return SandboxMode::Restricted;
}

void Settings::setSandboxModeName(const QString& mode)
{
    m_settings.setValue(QStringLiteral("execution/sandbox"), mode);
    emit changed();
}

int Settings::executionTimeoutMs() const
{
    return qBound(1000, m_settings.value(QStringLiteral("execution/timeoutMs"), 30000).toInt(), 600000);
}

void Settings::setExecutionTimeoutMs(int timeout)
{
    m_settings.setValue(QStringLiteral("execution/timeoutMs"), qBound(1000, timeout, 600000));
    emit changed();
}

int Settings::memoryLimitMb() const
{
    return qBound(64, m_settings.value(QStringLiteral("execution/memoryMb"), 512).toInt(), 16384);
}

void Settings::setMemoryLimitMb(int megabytes)
{
    m_settings.setValue(QStringLiteral("execution/memoryMb"), qBound(64, megabytes, 16384));
    emit changed();
}

int Settings::maxOutputBytes() const
{
    return qBound(64 * 1024, m_settings.value(QStringLiteral("execution/maxOutput"), 2 * 1024 * 1024).toInt(),
                  32 * 1024 * 1024);
}

double Settings::defaultCommission() const
{
    return m_settings.value(QStringLiteral("trading/commission"), 1.0).toDouble();
}

void Settings::setDefaultCommission(double commission)
{
    m_settings.setValue(QStringLiteral("trading/commission"), commission);
    emit changed();
}

QString Settings::defaultInterval() const
{
    return m_settings.value(QStringLiteral("trading/interval"), QStringLiteral("1m")).toString();
}

void Settings::setDefaultInterval(const QString& interval)
{
    m_settings.setValue(QStringLiteral("trading/interval"), interval);
    emit changed();
}

QString Settings::aiProvider() const
{
    return m_settings.value(QStringLiteral("ai/provider"), QStringLiteral("server")).toString();
}

bool Settings::aiContextLesson() const
{
    return m_settings.value(QStringLiteral("ai/contextLesson"), true).toBool();
}

bool Settings::aiContextEditor() const
{
    return m_settings.value(QStringLiteral("ai/contextEditor"), true).toBool();
}

bool Settings::aiContextErrors() const
{
    return m_settings.value(QStringLiteral("ai/contextErrors"), true).toBool();
}

bool Settings::aiContextFiles() const
{
    return m_settings.value(QStringLiteral("ai/contextFiles"), false).toBool();
}

bool Settings::aiContextDataset() const
{
    return m_settings.value(QStringLiteral("ai/contextDataset"), false).toBool();
}

void Settings::setAiContext(bool lesson, bool editor, bool errors, bool files, bool dataset)
{
    m_settings.setValue(QStringLiteral("ai/contextLesson"), lesson);
    m_settings.setValue(QStringLiteral("ai/contextEditor"), editor);
    m_settings.setValue(QStringLiteral("ai/contextErrors"), errors);
    m_settings.setValue(QStringLiteral("ai/contextFiles"), files);
    m_settings.setValue(QStringLiteral("ai/contextDataset"), dataset);
    emit changed();
}

bool Settings::diagnosticLogging() const
{
    return m_settings.value(QStringLiteral("diagnostics/verboseLogging"), false).toBool();
}

void Settings::setDiagnosticLogging(bool enabled)
{
    m_settings.setValue(QStringLiteral("diagnostics/verboseLogging"), enabled);
    emit changed();
}

bool Settings::updateCheckEnabled() const
{
    return m_settings.value(QStringLiteral("updates/check"), true).toBool();
}

void Settings::setUpdateCheckEnabled(bool enabled)
{
    m_settings.setValue(QStringLiteral("updates/check"), enabled);
    emit changed();
}

bool Settings::checkServerOnStartup() const
{
    return m_settings.value(QStringLiteral("api/checkOnStartup"), true).toBool();
}

bool Settings::onboarded() const
{
    return m_settings.value(QStringLiteral("app/onboarded"), false).toBool();
}

void Settings::setOnboarded(bool onboarded)
{
    m_settings.setValue(QStringLiteral("app/onboarded"), onboarded);
}

QByteArray Settings::windowGeometry() const
{
    return m_settings.value(QStringLiteral("window/geometry")).toByteArray();
}

void Settings::setWindowGeometry(const QByteArray& geometry)
{
    m_settings.setValue(QStringLiteral("window/geometry"), geometry);
}

QByteArray Settings::windowState() const
{
    return m_settings.value(QStringLiteral("window/state")).toByteArray();
}

void Settings::setWindowState(const QByteArray& state)
{
    m_settings.setValue(QStringLiteral("window/state"), state);
}

bool Settings::sidebarCollapsed() const
{
    return m_settings.value(QStringLiteral("window/sidebarCollapsed"), false).toBool();
}

void Settings::setSidebarCollapsed(bool collapsed)
{
    m_settings.setValue(QStringLiteral("window/sidebarCollapsed"), collapsed);
}

QString Settings::cachedUserName() const
{
    return m_settings.value(QStringLiteral("account/name")).toString();
}

QString Settings::cachedUserEmail() const
{
    return m_settings.value(QStringLiteral("account/email")).toString();
}

QString Settings::cachedUserId() const
{
    return m_settings.value(QStringLiteral("account/id")).toString();
}

void Settings::setCachedUser(const QString& id, const QString& name, const QString& email)
{
    m_settings.setValue(QStringLiteral("account/id"), id);
    m_settings.setValue(QStringLiteral("account/name"), name);
    m_settings.setValue(QStringLiteral("account/email"), email);
}

void Settings::clearCachedUser()
{
    m_settings.remove(QStringLiteral("account/id"));
    m_settings.remove(QStringLiteral("account/name"));
    m_settings.remove(QStringLiteral("account/email"));
}

bool Settings::telemetryEnabled() const
{
    return false;
}

QSettings* Settings::raw()
{
    return &m_settings;
}

QString Settings::normalizedServerUrl(const QString& value)
{
    QString trimmed = value.trimmed();
    if (trimmed.isEmpty())
        return QString::fromLatin1(kDefaultServer);
    while (trimmed.endsWith(QLatin1Char('/')))
        trimmed.chop(1);
    QUrl url(trimmed);
    if (!url.isValid() || url.host().isEmpty()) {
        url = QUrl(QStringLiteral("https://") + trimmed);
    }
    if (url.scheme().isEmpty())
        url.setScheme(QStringLiteral("https"));
    url.setPath(QString());
    url.setQuery(QString());
    url.setFragment(QString());
    return url.toString(QUrl::FullyEncoded | QUrl::StripTrailingSlash);
}

} // namespace quanta::desktop