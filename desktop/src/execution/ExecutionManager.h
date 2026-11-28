#pragma once

#include <QHash>
#include <QObject>
#include <QProcessEnvironment>
#include <QString>
#include <QStringList>
#include <functional>

namespace quanta::desktop {

class Settings;
class WorkspaceManager;
class ExecutionJob;

struct ExecutionLimits
{
    int timeoutMs = 30000;
    qint64 memoryBytes = 512LL * 1024 * 1024;
    qint64 maxOutputBytes = 2LL * 1024 * 1024;
    bool restricted = true;
};

struct ExecutionOptions
{
    QString workingDirectory;
    QStringList arguments;
    ExecutionLimits limits;
    QString label;
    bool isolateEnvironment = true;
    QProcessEnvironment environment;
};

struct ExecutionResult
{
    QString id;
    QString label;
    QString program;
    bool success = false;
    bool timedOut = false;
    bool cancelled = false;
    bool started = false;
    int exitCode = -1;
    QString stdOut;
    QString stdErr;
    QString error;
    qint64 durationMs = 0;
    qint64 peakMemoryBytes = 0;
    double peakCpuPercent = 0.0;
    QString workingDirectory;
};

class ExecutionManager : public QObject
{
    Q_OBJECT
public:
    using ResultHandler = std::function<void(const ExecutionResult&)>;

    ExecutionManager(Settings& settings, WorkspaceManager& workspace, QObject* parent = nullptr);
    ~ExecutionManager() override;

    QString runCode(const QString& language, const QString& code, const ExecutionOptions& options,
                    ResultHandler handler);
    QString runProgram(const QString& program, const QStringList& arguments,
                       const ExecutionOptions& options, ResultHandler handler);

    bool cancel(const QString& id);
    void cancelAll();
    bool isRunning(const QString& id) const;
    int runningCount() const;
    QList<ExecutionResult> recentResults() const;

    QString pythonPath() const;
    QString createJobDirectory(const QString& label);

    static QString interpreterDisplayName(const QString& language);

signals:
    void jobStarted(const QString& id, const QString& label, const QString& program);
    void jobOutput(const QString& id, const QString& channel, const QString& text);
    void jobFinished(const QString& id, const ExecutionResult& result);
    void jobMetrics(const QString& id, qint64 rssBytes, qint64 elapsedMs, double cpuPercent);
    void errorOccurred(const QString& message);

private:
    friend class ExecutionJob;
    void addJob(ExecutionJob* job);
    void removeJob(const QString& id);

    Settings& m_settings;
    WorkspaceManager& m_workspace;
    QHash<QString, ExecutionJob*> m_jobs;
    QList<ExecutionResult> m_recent;
};

} // namespace quanta::desktop