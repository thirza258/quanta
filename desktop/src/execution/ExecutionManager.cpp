#include "execution/ExecutionManager.h"

#include "app/Paths.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "system/ProcessMetrics.h"
#include "workspace/WorkspaceManager.h"

#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QProcess>
#include <QStandardPaths>
#include <QTimer>
#include <QtGlobal>

#if defined(Q_OS_UNIX)
#include <csignal>
#include <sys/resource.h>
#include <unistd.h>
#elif defined(Q_OS_WIN)
#include <windows.h>
#endif

namespace quanta::desktop {

namespace {

QString cleanEnvironmentSuffix()
{
    return QStringLiteral("Quanta execution");
}

QProcessEnvironment isolatedEnvironment(const QString& jobDirectory,
                                        const QProcessEnvironment& overrides)
{
    QProcessEnvironment environment;
    const QProcessEnvironment system = QProcessEnvironment::systemEnvironment();
    const QStringList keep = {
        QStringLiteral("PATH"), QStringLiteral("LANG"), QStringLiteral("LC_ALL"), QStringLiteral("LC_CTYPE"),
        QStringLiteral("SYSTEMROOT"), QStringLiteral("WINDIR"), QStringLiteral("COMSPEC"),
        QStringLiteral("PATHEXT"), QStringLiteral("PROGRAMDATA"), QStringLiteral("NUMBER_OF_PROCESSORS"),
        QStringLiteral("PROCESSOR_ARCHITECTURE"), QStringLiteral("USERPROFILE"), QStringLiteral("APPDATA"),
    };
    for (const QString& key : keep) {
        if (system.contains(key))
            environment.insert(key, system.value(key));
    }
    environment.insert(QStringLiteral("HOME"), jobDirectory);
    environment.insert(QStringLiteral("TMPDIR"), jobDirectory);
    environment.insert(QStringLiteral("TMP"), jobDirectory);
    environment.insert(QStringLiteral("TEMP"), jobDirectory);
    environment.insert(QStringLiteral("PYTHONIOENCODING"), QStringLiteral("utf-8"));
    environment.insert(QStringLiteral("PYTHONUNBUFFERED"), QStringLiteral("1"));
    environment.insert(QStringLiteral("PYTHONDONTWRITEBYTECODE"), QStringLiteral("1"));
    for (const QString& key : overrides.keys())
        environment.insert(key, overrides.value(key));
    return environment;
}

QString resolveProgram(const QString& program)
{
    if (program.isEmpty())
        return {};
    if (program.contains(QLatin1Char('/')) || program.contains(QLatin1Char('\\'))) {
        const QFileInfo info(program);
        return info.exists() && info.isFile() ? info.absoluteFilePath() : QString();
    }
    return QStandardPaths::findExecutable(program);
}

#if defined(Q_OS_UNIX)
qint64 clockTicksPerSecond()
{
    const long value = sysconf(_SC_CLK_TCK);
    return value > 0 ? value : 100;
}
#endif

qint64 sampleCpuMilliseconds(const ProcessSample& sample)
{
#if defined(Q_OS_UNIX)
    return sample.cpuTicks * 1000 / clockTicksPerSecond();
#else
    return sample.cpuTicks;
#endif
}

} // namespace

class ExecutionJob : public QObject
{
public:
    ExecutionJob(ExecutionManager& manager, const QString& id, const QString& program,
                 const QStringList& arguments, const ExecutionOptions& options, QString jobDirectory,
                 QString sourceFile, ExecutionManager::ResultHandler handler)
        : QObject(&manager)
        , m_manager(&manager)
        , m_id(id)
        , m_program(program)
        , m_arguments(arguments)
        , m_options(options)
        , m_jobDirectory(std::move(jobDirectory))
        , m_sourceFile(std::move(sourceFile))
        , m_handler(std::move(handler))
    {
        m_process = new QProcess(this);
        m_process->setProcessChannelMode(QProcess::SeparateChannels);
        m_process->setInputChannelMode(QProcess::ManagedInputChannel);
    }

    ~ExecutionJob() override
    {
        if (m_process) {
            m_process->disconnect();
            if (m_process->state() != QProcess::NotRunning) {
                killTree();
                m_process->waitForFinished(500);
            }
        }
    }

    const QString& id() const { return m_id; }

    void start()
    {
        const QString executable = resolveProgram(m_program);
        if (executable.isEmpty()) {
            m_result.started = false;
            m_result.error = QStringLiteral("The program '%1' was not found. Check Settings → Execution.")
                                 .arg(m_program);
            QTimer::singleShot(0, this, [this]() { finalize(); });
            return;
        }
        m_resolvedProgram = executable;
        m_result.program = executable;
        m_result.label = m_options.label;
        m_result.workingDirectory = m_options.workingDirectory.isEmpty()
            ? m_jobDirectory
            : m_options.workingDirectory;

        QString working = m_result.workingDirectory;
        if (working.isEmpty())
            working = m_jobDirectory;
        if (!QFileInfo(working).isDir()) {
            QDir().mkpath(working);
        }
        m_process->setWorkingDirectory(working);
        m_process->setProgram(executable);
        m_process->setArguments(m_arguments);
        if (m_options.isolateEnvironment)
            m_process->setProcessEnvironment(isolatedEnvironment(m_jobDirectory, m_options.environment));
        else if (!m_options.environment.isEmpty())
            m_process->setProcessEnvironment(m_options.environment);

        m_startedAtMs = QDateTime::currentMSecsSinceEpoch();

#if defined(Q_OS_UNIX)
        if (m_options.limits.restricted) {
            const ExecutionLimits limits = m_options.limits;
            m_process->setChildProcessModifier([limits]() {
                setsid();
                struct rlimit cpuLimit {};
                cpuLimit.rlim_cur = static_cast<rlim_t>(qMax(1, limits.timeoutMs / 1000 + 2));
                cpuLimit.rlim_max = cpuLimit.rlim_cur;
                setrlimit(RLIMIT_CPU, &cpuLimit);
                struct rlimit memoryLimit {};
                memoryLimit.rlim_cur = static_cast<rlim_t>(limits.memoryBytes);
                memoryLimit.rlim_max = static_cast<rlim_t>(limits.memoryBytes);
                setrlimit(RLIMIT_AS, &memoryLimit);
                struct rlimit fileLimit {};
                fileLimit.rlim_cur = 64 * 1024 * 1024;
                fileLimit.rlim_max = 64 * 1024 * 1024;
                setrlimit(RLIMIT_FSIZE, &fileLimit);
                struct rlimit descriptorLimit {};
                descriptorLimit.rlim_cur = 128;
                descriptorLimit.rlim_max = 128;
                setrlimit(RLIMIT_NOFILE, &descriptorLimit);
                struct rlimit coreLimit {};
                coreLimit.rlim_cur = 0;
                coreLimit.rlim_max = 0;
                setrlimit(RLIMIT_CORE, &coreLimit);
            });
        }
#endif

        connect(m_process, &QProcess::started, this, &ExecutionJob::onStarted);
        connect(m_process, &QProcess::readyReadStandardOutput, this, &ExecutionJob::readStdout);
        connect(m_process, &QProcess::readyReadStandardError, this, &ExecutionJob::readStderr);
        connect(m_process, &QProcess::finished, this, &ExecutionJob::onFinished);
        connect(m_process, &QProcess::errorOccurred, this, &ExecutionJob::onError);

        m_metricsTimer = new QTimer(this);
        m_metricsTimer->setInterval(500);
        connect(m_metricsTimer, &QTimer::timeout, this, &ExecutionJob::sampleMetrics);

        m_killTimer = new QTimer(this);
        m_killTimer->setSingleShot(true);
        m_killTimer->setInterval(900);
        connect(m_killTimer, &QTimer::timeout, this, [this]() { forceKill(); });

        m_process->start();
    }

    void cancel()
    {
        if (m_finished || m_cancelled)
            return;
        m_cancelled = true;
        terminateTree();
    }

    void abortNow()
    {
        m_handler = nullptr;
        m_manager = nullptr;
        if (m_process && m_process->state() != QProcess::NotRunning)
            killTree();
    }

private:
    void onStarted()
    {
        if (m_finished)
            return;
        m_result.started = true;
        m_announced = true;
        emit m_manager->jobStarted(m_id, m_options.label, m_resolvedProgram);
        m_metricsTimer->start();
        m_timeoutTimer = new QTimer(this);
        m_timeoutTimer->setSingleShot(true);
        m_timeoutTimer->setInterval(m_options.limits.timeoutMs);
        connect(m_timeoutTimer, &QTimer::timeout, this, [this]() {
            if (m_finished)
                return;
            m_timedOut = true;
            m_result.error = QStringLiteral("Execution timed out after %1 seconds.")
                                 .arg(m_options.limits.timeoutMs / 1000.0, 0, 'f', 1);
            terminateTree();
        });
        m_timeoutTimer->start();
#if defined(Q_OS_WIN)
        attachJobObject();
#endif
    }

    void readStdout()
    {
        appendOutput(QStringLiteral("stdout"), m_process->readAllStandardOutput());
    }

    void readStderr()
    {
        appendOutput(QStringLiteral("stderr"), m_process->readAllStandardError());
    }

    void appendOutput(const QString& channel, const QByteArray& data)
    {
        if (data.isEmpty())
            return;
        QString& target = channel == QLatin1String("stdout") ? m_result.stdOut : m_result.stdErr;
        qint64& count = channel == QLatin1String("stdout") ? m_stdoutBytes : m_stderrBytes;
        const qint64 remaining = qMax<qint64>(0, m_options.limits.maxOutputBytes - count);
        QByteArray accepted = data;
        if (accepted.size() > remaining) {
            accepted.truncate(static_cast<int>(remaining));
            if (!m_truncationNotified) {
                m_truncationNotified = true;
                accepted.append("\n[output truncated]\n");
            }
        }
        count += accepted.size();
        const QString text = QString::fromUtf8(accepted);
        target += text;
        if (m_manager && !text.isEmpty())
            emit m_manager->jobOutput(m_id, channel, text);
    }

    void sampleMetrics()
    {
        if (m_finished)
            return;
        const qint64 pid = m_process->processId();
        if (pid <= 0)
            return;
        const ProcessSample sample = ProcessMetrics::sample(pid);
        if (!sample.valid)
            return;
        m_peakMemory = qMax(m_peakMemory, sample.rssBytes);
        const qint64 now = sample.sampledAtMs;
        if (m_lastSample.valid) {
            const qint64 wall = now - m_lastSample.sampledAtMs;
            const qint64 cpu = sampleCpuMilliseconds(sample) - sampleCpuMilliseconds(m_lastSample);
            if (wall > 0)
                m_peakCpu = qMax(m_peakCpu, qMax(0.0, 100.0 * static_cast<double>(cpu) / wall));
        }
        m_lastSample = sample;
        if (m_manager) {
            emit m_manager->jobMetrics(m_id, m_peakMemory, QDateTime::currentMSecsSinceEpoch() - m_startedAtMs,
                                       m_peakCpu);
        }
    }

    void terminateTree()
    {
        if (!m_process || m_process->state() == QProcess::NotRunning)
            return;
        m_process->terminate();
        killTree();
        m_killTimer->start();
    }

    void forceKill()
    {
        if (m_process && m_process->state() != QProcess::NotRunning)
            m_process->kill();
    }

    void killTree()
    {
#if defined(Q_OS_UNIX)
        const qint64 pid = m_process ? m_process->processId() : 0;
        if (pid > 0) {
            ::kill(static_cast<pid_t>(-pid), SIGKILL);
        }
        if (m_process && m_process->state() != QProcess::NotRunning)
            m_process->kill();
#elif defined(Q_OS_WIN)
        if (m_jobObject) {
            TerminateJobObject(m_jobObject, 1);
            CloseHandle(m_jobObject);
            m_jobObject = nullptr;
        } else if (m_process) {
            m_process->kill();
        }
#else
        if (m_process)
            m_process->kill();
#endif
    }

#if defined(Q_OS_WIN)
    void attachJobObject()
    {
        const qint64 pid = m_process->processId();
        if (pid <= 0)
            return;
        m_jobObject = CreateJobObjectW(nullptr, nullptr);
        if (!m_jobObject)
            return;
        JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits{};
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            | JOB_OBJECT_LIMIT_PROCESS_MEMORY;
        limits.ProcessMemoryLimit = static_cast<SIZE_T>(m_options.limits.memoryBytes);
        SetInformationJobObject(m_jobObject, JobObjectExtendedLimitInformation, &limits, sizeof(limits));
        HANDLE process = OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, FALSE,
                                     static_cast<DWORD>(pid));
        if (process) {
            AssignProcessToJobObject(m_jobObject, process);
            CloseHandle(process);
        }
    }
#endif

    void onError(QProcess::ProcessError error)
    {
        if (m_finished)
            return;
        if (error == QProcess::FailedToStart) {
            m_result.error = QStringLiteral("The program '%1' could not be started. %2")
                                 .arg(m_program, m_process->errorString());
            finalize();
        }
    }

    void onFinished(int exitCode, QProcess::ExitStatus status)
    {
        if (m_finished)
            return;
        readStdout();
        readStderr();
        m_result.exitCode = exitCode;
        m_exitStatus = status;
        finalize();
    }

    void finalize()
    {
        if (m_finished)
            return;
        m_finished = true;
        if (m_metricsTimer)
            m_metricsTimer->stop();
        if (m_timeoutTimer)
            m_timeoutTimer->stop();
        if (m_killTimer)
            m_killTimer->stop();
#if defined(Q_OS_WIN)
        if (m_jobObject) {
            CloseHandle(m_jobObject);
            m_jobObject = nullptr;
        }
#endif
        m_result.timedOut = m_timedOut;
        m_result.cancelled = m_cancelled;
        m_result.durationMs = m_startedAtMs > 0
            ? QDateTime::currentMSecsSinceEpoch() - m_startedAtMs
            : 0;
        m_result.peakMemoryBytes = m_peakMemory;
        m_result.peakCpuPercent = m_peakCpu;
        m_result.success = m_result.started && !m_timedOut && !m_cancelled && m_result.error.isEmpty()
            && m_exitStatus == QProcess::NormalExit && m_result.exitCode == 0;
        if (!m_result.started && m_result.error.isEmpty())
            m_result.error = QStringLiteral("The process never started.");
        if (m_result.started && m_exitStatus == QProcess::CrashExit && !m_timedOut && !m_cancelled
            && m_result.error.isEmpty())
            m_result.error = QStringLiteral("The process stopped unexpectedly.");
        if (m_cancelled && m_result.error.isEmpty())
            m_result.error = QStringLiteral("Execution cancelled.");

        if (m_manager) {
            m_manager->m_recent.prepend(m_result);
            while (m_manager->m_recent.size() > 20)
                m_manager->m_recent.removeLast();
            emit m_manager->jobFinished(m_id, m_result);
            m_manager->removeJob(m_id);
        }
        if (m_handler)
            m_handler(m_result);
        m_handler = nullptr;
        deleteLater();
    }

    ExecutionManager* m_manager = nullptr;
    QString m_id;
    QString m_program;
    QStringList m_arguments;
    ExecutionOptions m_options;
    QString m_jobDirectory;
    QString m_sourceFile;
    QString m_resolvedProgram;
    ExecutionManager::ResultHandler m_handler;
    QProcess* m_process = nullptr;
    QTimer* m_metricsTimer = nullptr;
    QTimer* m_timeoutTimer = nullptr;
    QTimer* m_killTimer = nullptr;
    ExecutionResult m_result;
    QProcess::ExitStatus m_exitStatus = QProcess::NormalExit;
    qint64 m_startedAtMs = 0;
    qint64 m_stdoutBytes = 0;
    qint64 m_stderrBytes = 0;
    qint64 m_peakMemory = 0;
    double m_peakCpu = 0.0;
    ProcessSample m_lastSample;
    bool m_finished = false;
    bool m_cancelled = false;
    bool m_timedOut = false;
    bool m_announced = false;
    bool m_truncationNotified = false;
#if defined(Q_OS_WIN)
    HANDLE m_jobObject = nullptr;
#endif
};

ExecutionManager::ExecutionManager(Settings& settings, WorkspaceManager& workspace, QObject* parent)
    : QObject(parent)
    , m_settings(settings)
    , m_workspace(workspace)
{
}

ExecutionManager::~ExecutionManager()
{
    const auto jobs = m_jobs.values();
    for (ExecutionJob* job : jobs)
        job->abortNow();
    m_jobs.clear();
}

QString ExecutionManager::runCode(const QString& language, const QString& code,
                                  const ExecutionOptions& options, ResultHandler handler)
{
    const QString normalized = language.trimmed().toLower();
    if (normalized != QLatin1String("python") && normalized != QLatin1String("py")) {
        ExecutionResult result;
        result.id = JsonUtil::uuid();
        result.label = options.label;
        result.error = QStringLiteral("This editor executes Python directly. Create a C/C++ project to compile "
                                      "and run native code in the sandbox.");
        if (handler)
            handler(result);
        return result.id;
    }
    const QString interpreter = pythonPath();
    if (interpreter.isEmpty()) {
        ExecutionResult result;
        result.id = JsonUtil::uuid();
        result.label = options.label;
        result.error = QStringLiteral("No Python runtime was found. Install Python or set its path in "
                                      "Settings → Execution.");
        QTimer::singleShot(0, this, [handler, result]() {
            if (handler)
                handler(result);
        });
        emit errorOccurred(result.error);
        return result.id;
    }

    const QString id = JsonUtil::uuid();
    const QString jobDirectory = createJobDirectory(options.label.isEmpty() ? QStringLiteral("python")
                                                                             : options.label);
    const QString sourcePath = QDir(jobDirectory).filePath(QStringLiteral("main.py"));
    QFile source(sourcePath);
    if (!source.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        ExecutionResult result;
        result.id = id;
        result.error = QStringLiteral("Unable to prepare the execution folder.");
        QTimer::singleShot(0, this, [handler, result]() {
            if (handler)
                handler(result);
        });
        return id;
    }
    source.write(code.toUtf8());
    source.close();

    ExecutionOptions effective = options;
    effective.limits.timeoutMs = options.limits.timeoutMs > 0 ? options.limits.timeoutMs
                                                              : m_settings.executionTimeoutMs();
    if (options.limits.memoryBytes == 512LL * 1024 * 1024)
        effective.limits.memoryBytes = static_cast<qint64>(m_settings.memoryLimitMb()) * 1024 * 1024;
    if (options.limits.maxOutputBytes == 2LL * 1024 * 1024)
        effective.limits.maxOutputBytes = m_settings.maxOutputBytes();
    effective.limits.restricted = m_settings.sandboxMode() != Settings::SandboxMode::Native;
    if (effective.label.isEmpty())
        effective.label = QStringLiteral("Python execution");
    if (effective.workingDirectory.isEmpty())
        effective.workingDirectory = jobDirectory;

    QStringList arguments{QStringLiteral("-I"), QStringLiteral("-B"), sourcePath};
    arguments.append(options.arguments);

    QJsonObject meta{{QStringLiteral("language"), QStringLiteral("python")},
                     {QStringLiteral("label"), effective.label},
                     {QStringLiteral("created_at"), JsonUtil::nowIso()},
                     {QStringLiteral("interpreter"), interpreter}};
    JsonUtil::writeFile(QDir(jobDirectory).filePath(QStringLiteral("meta.json")), meta);

    auto* job = new ExecutionJob(*this, id, interpreter, arguments, effective, jobDirectory, sourcePath,
                                 std::move(handler));
    addJob(job);
    job->start();
    return id;
}

QString ExecutionManager::runProgram(const QString& program, const QStringList& arguments,
                                     const ExecutionOptions& options, ResultHandler handler)
{
    const QString id = JsonUtil::uuid();
    ExecutionOptions effective = options;
    if (effective.limits.timeoutMs <= 0)
        effective.limits.timeoutMs = m_settings.executionTimeoutMs();
    if (effective.label.isEmpty())
        effective.label = QFileInfo(program).baseName();
    const QString jobDirectory = createJobDirectory(effective.label);

    QJsonObject meta{{QStringLiteral("program"), program},
                     {QStringLiteral("label"), effective.label},
                     {QStringLiteral("created_at"), JsonUtil::nowIso()},
                     {QStringLiteral("restricted"), effective.limits.restricted}};
    JsonUtil::writeFile(QDir(jobDirectory).filePath(QStringLiteral("meta.json")), meta);

    auto* job = new ExecutionJob(*this, id, program, arguments, effective, jobDirectory, QString(),
                                 std::move(handler));
    addJob(job);
    job->start();
    return id;
}

bool ExecutionManager::cancel(const QString& id)
{
    ExecutionJob* job = m_jobs.value(id, nullptr);
    if (!job)
        return false;
    job->cancel();
    return true;
}

void ExecutionManager::cancelAll()
{
    const auto jobs = m_jobs.values();
    for (ExecutionJob* job : jobs)
        job->cancel();
}

bool ExecutionManager::isRunning(const QString& id) const
{
    return m_jobs.contains(id);
}

int ExecutionManager::runningCount() const
{
    return m_jobs.size();
}

QList<ExecutionResult> ExecutionManager::recentResults() const
{
    return m_recent;
}

QString ExecutionManager::pythonPath() const
{
    const QString configured = m_settings.pythonPath().trimmed();
    if (!configured.isEmpty() && QFileInfo::exists(configured))
        return configured;
    for (const QString& candidate : {QStringLiteral("python3"), QStringLiteral("python"),
                                     QStringLiteral("python3.13"), QStringLiteral("python3.12")}) {
        const QString path = QStandardPaths::findExecutable(candidate);
        if (!path.isEmpty())
            return path;
    }
    return {};
}

QString ExecutionManager::createJobDirectory(const QString& label)
{
    const QString root = m_workspace.isOpen() ? m_workspace.root() : Paths::defaultWorkspace();
    const QString directory = QDir(Paths::executionsDir(root)).filePath(JsonUtil::uuid());
    Paths::ensureDir(directory);
    QJsonObject marker{{QStringLiteral("label"), label}, {QStringLiteral("created_at"), JsonUtil::nowIso()}};
    JsonUtil::writeFile(QDir(directory).filePath(QStringLiteral("job.json")), marker);
    return directory;
}

QString ExecutionManager::interpreterDisplayName(const QString& language)
{
    if (language.compare(QLatin1String("python"), Qt::CaseInsensitive) == 0
        || language.compare(QLatin1String("py"), Qt::CaseInsensitive) == 0)
        return QStringLiteral("Python");
    return language;
}

void ExecutionManager::addJob(ExecutionJob* job)
{
    m_jobs.insert(job->id(), job);
}

void ExecutionManager::removeJob(const QString& id)
{
    if (m_jobs.contains(id)) {
        ExecutionJob* job = m_jobs.take(id);
        job->deleteLater();
    }
}

} // namespace quanta::desktop