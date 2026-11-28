#include "app/Paths.h"

#include <QDir>
#include <QFileInfo>
#include <QStandardPaths>
#include <QtGlobal>

namespace quanta::desktop::Paths {

namespace {

QString envDir(const char* variable)
{
    const QByteArray value = qgetenv(variable);
    return value.isEmpty() ? QString() : QString::fromLocal8Bit(value);
}

} // namespace

QString appDataDir()
{
#if defined(Q_OS_WIN)
    QString base = envDir("LOCALAPPDATA");
    if (base.isEmpty())
        base = QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation);
    return QDir(base).filePath(QStringLiteral("Quanta"));
#elif defined(Q_OS_MACOS)
    return QDir::home().filePath(QStringLiteral("Library/Application Support/Quanta"));
#else
    QString base = envDir("XDG_DATA_HOME");
    if (base.isEmpty())
        base = QDir::home().filePath(QStringLiteral(".local/share"));
    return QDir(base).filePath(QStringLiteral("quanta"));
#endif
}

QString cacheDir()
{
#if defined(Q_OS_WIN)
    QString base = envDir("LOCALAPPDATA");
    if (base.isEmpty())
        base = QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation);
    return QDir(base).filePath(QStringLiteral("Quanta/cache"));
#elif defined(Q_OS_MACOS)
    return QDir::home().filePath(QStringLiteral("Library/Caches/Quanta"));
#else
    QString base = envDir("XDG_CACHE_HOME");
    if (base.isEmpty())
        base = QDir::home().filePath(QStringLiteral(".cache"));
    return QDir(base).filePath(QStringLiteral("quanta"));
#endif
}

QString logsDir()
{
    return QDir(appDataDir()).filePath(QStringLiteral("logs"));
}

QString defaultWorkspace()
{
    return QDir::home().filePath(QStringLiteral("Quanta"));
}

QString configFile()
{
    return QDir(appDataDir()).filePath(QStringLiteral("quanta.ini"));
}

QString projectsDir(const QString& workspace)
{
    return QDir(workspace).filePath(QStringLiteral("projects"));
}

QString datasetsDir(const QString& workspace)
{
    return QDir(workspace).filePath(QStringLiteral("datasets"));
}

QString experimentsDir(const QString& workspace)
{
    return QDir(workspace).filePath(QStringLiteral("experiments"));
}

QString exportsDir(const QString& workspace)
{
    return QDir(workspace).filePath(QStringLiteral("exports"));
}

QString reportsDir(const QString& workspace)
{
    return QDir(workspace).filePath(QStringLiteral("reports"));
}

QString notebooksDir(const QString& workspace)
{
    return QDir(workspace).filePath(QStringLiteral("notebooks"));
}

QString cacheSubdir(const QString& workspace)
{
    return QDir(workspace).filePath(QStringLiteral("cache"));
}

QString recoveryDir(const QString& workspace)
{
    return QDir(cacheSubdir(workspace)).filePath(QStringLiteral("recovery"));
}

QString executionsDir(const QString& workspace)
{
    return QDir(cacheSubdir(workspace)).filePath(QStringLiteral("executions"));
}

bool ensureDir(const QString& path, QString* error)
{
    if (path.isEmpty()) {
        if (error)
            *error = QStringLiteral("The directory path is empty.");
        return false;
    }
    QDir dir;
    if (dir.mkpath(path))
        return true;
    if (error)
        *error = QStringLiteral("Unable to create %1.").arg(displayPath(path));
    return false;
}

bool isWritable(const QString& path)
{
    QFileInfo info(path);
    return info.exists() && info.isDir() && info.isWritable();
}

QString displayPath(const QString& path)
{
    if (path.isEmpty())
        return path;
    const QString home = QDir::homePath();
    if (path == home)
        return QStringLiteral("~");
    if (path.startsWith(home + QLatin1Char('/')))
        return QStringLiteral("~") + path.mid(home.size());
    return QDir::toNativeSeparators(path);
}

} // namespace quanta::desktop::Paths