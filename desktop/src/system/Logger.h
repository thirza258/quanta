#pragma once

#include <QJsonObject>
#include <QString>

namespace quanta::desktop {

class Logger
{
public:
    enum class Level { Debug, Info, Warning, Error };

    static void install();
    static void shutdown();
    static void setLogDirectory(const QString& directory);
    static QString logDirectory();
    static void setDiagnosticLogging(bool enabled);
    static bool diagnosticLogging();

    static void debug(const QString& component, const QString& message,
                      const QJsonObject& fields = {});
    static void info(const QString& component, const QString& message,
                     const QJsonObject& fields = {});
    static void warning(const QString& component, const QString& message,
                        const QJsonObject& fields = {});
    static void error(const QString& component, const QString& message,
                      const QJsonObject& fields = {});

    static void write(Level level, const QString& component, const QString& message,
                      const QJsonObject& fields = {});
    static QString redact(const QString& text);
    static QJsonObject redactFields(const QJsonObject& fields);
    static QString exportReport();
};

} // namespace quanta::desktop