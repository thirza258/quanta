#include "system/Logger.h"

#include "app/Paths.h"

#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonDocument>
#include <QMutex>
#include <QMutexLocker>
#include <QRegularExpression>
#include <QTextStream>
#include <QtGlobal>

namespace quanta::desktop {

namespace {

constexpr qint64 kMaxLogBytes = 5 * 1024 * 1024;
constexpr int kMaxLogFiles = 5;

QMutex g_mutex;
QString g_directory;
QString g_currentPath;
bool g_diagnostic = false;
bool g_installed = false;
QtMessageHandler g_previousHandler = nullptr;

QString levelName(Logger::Level level)
{
    switch (level) {
    case Logger::Level::Debug:
        return QStringLiteral("debug");
    case Logger::Level::Info:
        return QStringLiteral("info");
    case Logger::Level::Warning:
        return QStringLiteral("warn");
    case Logger::Level::Error:
        return QStringLiteral("error");
    }
    return QStringLiteral("info");
}

void rotateIfNeeded(const QString& path)
{
    QFileInfo info(path);
    if (!info.exists() || info.size() < kMaxLogBytes)
        return;
    for (int index = kMaxLogFiles - 1; index >= 1; --index) {
        const QString from = QStringLiteral("%1.%2").arg(path).arg(index);
        const QString to = QStringLiteral("%1.%2").arg(path).arg(index + 1);
        if (QFile::exists(to))
            QFile::remove(to);
        if (QFile::exists(from))
            QFile::rename(from, to);
    }
    const QString first = path + QStringLiteral(".1");
    if (QFile::exists(first))
        QFile::remove(first);
    QFile::rename(path, first);
}

void writeLine(const QJsonObject& record)
{
    QMutexLocker locker(&g_mutex);
    if (g_directory.isEmpty()) {
        g_directory = Paths::logsDir();
        Paths::ensureDir(g_directory);
    }
    const QString path = QDir(g_directory).filePath(QStringLiteral("quanta.log"));
    if (path != g_currentPath) {
        Paths::ensureDir(g_directory);
        g_currentPath = path;
    }
    rotateIfNeeded(path);
    QFile file(path);
    if (!file.open(QIODevice::WriteOnly | QIODevice::Append | QIODevice::Text))
        return;
    file.write(QJsonDocument(record).toJson(QJsonDocument::Compact));
    file.write("\n");
}

void messageHandler(QtMsgType type, const QMessageLogContext& context, const QString& message)
{
    if (g_previousHandler)
        g_previousHandler(type, context, message);
    Logger::Level level = Logger::Level::Debug;
    switch (type) {
    case QtDebugMsg:
        level = Logger::Level::Debug;
        break;
    case QtInfoMsg:
        level = Logger::Level::Info;
        break;
    case QtWarningMsg:
        level = Logger::Level::Warning;
        break;
    case QtCriticalMsg:
    case QtFatalMsg:
        level = Logger::Level::Error;
        break;
    }
    if (level == Logger::Level::Debug && !g_diagnostic)
        return;
    QJsonObject fields;
    if (context.category)
        fields.insert(QStringLiteral("category"), QString::fromUtf8(context.category));
    Logger::write(level, QStringLiteral("qt"), message, fields);
}

} // namespace

void Logger::install()
{
    if (g_installed)
        return;
    g_directory = Paths::logsDir();
    Paths::ensureDir(g_directory);
    g_previousHandler = qInstallMessageHandler(messageHandler);
    g_installed = true;
    info(QStringLiteral("app"), QStringLiteral("Quanta Desktop logging started."),
         {{QStringLiteral("version"), QStringLiteral(QUANTA_DESKTOP_VERSION)},
          {QStringLiteral("log_dir"), g_directory}});
}

void Logger::shutdown()
{
    if (g_installed) {
        qInstallMessageHandler(g_previousHandler);
        g_previousHandler = nullptr;
        g_installed = false;
    }
}

void Logger::setLogDirectory(const QString& directory)
{
    QMutexLocker locker(&g_mutex);
    g_directory = directory;
    g_currentPath.clear();
}

QString Logger::logDirectory()
{
    QMutexLocker locker(&g_mutex);
    return g_directory.isEmpty() ? Paths::logsDir() : g_directory;
}

void Logger::setDiagnosticLogging(bool enabled)
{
    g_diagnostic = enabled;
}

bool Logger::diagnosticLogging()
{
    return g_diagnostic;
}

void Logger::debug(const QString& component, const QString& message, const QJsonObject& fields)
{
    if (!g_diagnostic)
        return;
    write(Level::Debug, component, message, fields);
}

void Logger::info(const QString& component, const QString& message, const QJsonObject& fields)
{
    write(Level::Info, component, message, fields);
}

void Logger::warning(const QString& component, const QString& message, const QJsonObject& fields)
{
    write(Level::Warning, component, message, fields);
}

void Logger::error(const QString& component, const QString& message, const QJsonObject& fields)
{
    write(Level::Error, component, message, fields);
}

void Logger::write(Level level, const QString& component, const QString& message,
                   const QJsonObject& fields)
{
    QJsonObject record = redactFields(fields);
    record.insert(QStringLiteral("ts"), QDateTime::currentDateTimeUtc().toString(Qt::ISODateWithMs));
    record.insert(QStringLiteral("level"), levelName(level));
    record.insert(QStringLiteral("component"), component);
    record.insert(QStringLiteral("event"), redact(message));
    writeLine(record);
}

QString Logger::redact(const QString& text)
{
    static const QRegularExpression secrets(
        QStringLiteral("(?i)(password|passwd|secret|token|api[_-]?key|cookie|authorization)"
                       "\\s*[:=]\\s*(\"[^\"]*\"|'[^']*'|[^\\s;,]+)"),
        QRegularExpression::CaseInsensitiveOption);
    static const QRegularExpression sessionCookie(
        QStringLiteral("quanta_session=[^;\\s]+"), QRegularExpression::CaseInsensitiveOption);
    static const QRegularExpression bearer(QStringLiteral("Bearer\\s+[A-Za-z0-9._~+/=-]+"),
                                           QRegularExpression::CaseInsensitiveOption);
    // A provider key carries its own prefix, so it is recognisable with no
    // label in front of it. An AI provider's key must not survive a paste into
    // an error message or a URL.
    static const QRegularExpression providerKey(
        QStringLiteral("\\bsk-[A-Za-z0-9_-]{12,}"), QRegularExpression::CaseInsensitiveOption);
    QString safe = text;
    safe.replace(bearer, QStringLiteral("Bearer [redacted]"));
    safe.replace(providerKey, QStringLiteral("[redacted]"));
    safe.replace(sessionCookie, QStringLiteral("quanta_session=[redacted]"));
    safe.replace(secrets, QStringLiteral("\\1=[redacted]"));
    return safe;
}

QJsonObject Logger::redactFields(const QJsonObject& fields)
{
    static const QStringList blocked = {
        QStringLiteral("password"), QStringLiteral("passwd"), QStringLiteral("secret"),
        QStringLiteral("token"), QStringLiteral("api_key"), QStringLiteral("apikey"),
        QStringLiteral("cookie"), QStringLiteral("authorization"), QStringLiteral("session"),
    };
    QJsonObject safe;
    for (auto it = fields.constBegin(); it != fields.constEnd(); ++it) {
        const QString key = it.key();
        bool redactValue = false;
        for (const QString& name : blocked) {
            if (key.compare(name, Qt::CaseInsensitive) == 0) {
                redactValue = true;
                break;
            }
        }
        if (redactValue)
            safe.insert(key, QStringLiteral("[redacted]"));
        else if (it.value().isString())
            safe.insert(key, redact(it.value().toString()));
        else
            safe.insert(key, it.value());
    }
    return safe;
}

QString Logger::exportReport()
{
    const QString path = QDir(logDirectory()).filePath(QStringLiteral("quanta.log"));
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly | QIODevice::Text))
        return QStringLiteral("No log file is available yet.");
    const QByteArray data = file.read(512 * 1024);
    return QString::fromUtf8(data);
}

} // namespace quanta::desktop