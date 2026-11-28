#pragma once

#include <QByteArray>
#include <QObject>
#include <QSettings>
#include <QString>

namespace quanta::desktop {

class Settings : public QObject
{
    Q_OBJECT
public:
    enum class Theme { System, Light, Dark };
    enum class SandboxMode { Restricted, Native, Server };

    explicit Settings(QObject* parent = nullptr, const QString& configPath = QString());

    QString serverUrl() const;
    void setServerUrl(const QString& url);

    QString workspacePath() const;
    void setWorkspacePath(const QString& path);

    QString themeName() const;
    Theme theme() const;
    void setThemeName(const QString& name);

    QString language() const;
    void setLanguage(const QString& language);

    bool notificationsEnabled() const;
    void setNotificationsEnabled(bool enabled);
    bool jobNotifications() const;
    void setJobNotifications(bool enabled);

    int apiTimeoutMs() const;
    void setApiTimeoutMs(int timeout);
    bool allowInsecureLocalhost() const;

    QString pythonPath() const;
    void setPythonPath(const QString& path);
    QString cCompilerPath() const;
    void setCCompilerPath(const QString& path);
    QString cppCompilerPath() const;
    void setCppCompilerPath(const QString& path);

    QString sandboxModeName() const;
    SandboxMode sandboxMode() const;
    void setSandboxModeName(const QString& mode);
    int executionTimeoutMs() const;
    void setExecutionTimeoutMs(int timeout);
    int memoryLimitMb() const;
    void setMemoryLimitMb(int megabytes);
    int maxOutputBytes() const;

    double defaultCommission() const;
    void setDefaultCommission(double commission);
    QString defaultInterval() const;
    void setDefaultInterval(const QString& interval);

    QString aiProvider() const;
    bool aiContextLesson() const;
    bool aiContextEditor() const;
    bool aiContextErrors() const;
    bool aiContextFiles() const;
    bool aiContextDataset() const;
    void setAiContext(bool lesson, bool editor, bool errors, bool files, bool dataset);

    bool diagnosticLogging() const;
    void setDiagnosticLogging(bool enabled);
    bool updateCheckEnabled() const;
    void setUpdateCheckEnabled(bool enabled);
    bool checkServerOnStartup() const;

    bool onboarded() const;
    void setOnboarded(bool onboarded);

    QByteArray windowGeometry() const;
    void setWindowGeometry(const QByteArray& geometry);
    QByteArray windowState() const;
    void setWindowState(const QByteArray& state);
    bool sidebarCollapsed() const;
    void setSidebarCollapsed(bool collapsed);

    QString cachedUserName() const;
    QString cachedUserEmail() const;
    QString cachedUserId() const;
    void setCachedUser(const QString& id, const QString& name, const QString& email);
    void clearCachedUser();

    bool telemetryEnabled() const; // Always false: no telemetry is collected.
    QSettings* raw();

    static QString normalizedServerUrl(const QString& value);

signals:
    void changed();

private:
    QSettings m_settings;
};

} // namespace quanta::desktop