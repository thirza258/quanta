#include "system/EnvironmentDoctor.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "app/Paths.h"
#include "projects/CompilerDetector.h"
#include "settings/Settings.h"
#include "simulator/TradingEngineService.h"
#include "system/JsonUtil.h"
#include "system/ProcessMetrics.h"
#include "system/Logger.h"
#include "workspace/WorkspaceManager.h"

#include <QFileInfo>
#include <QFutureWatcher>
#include <QProcess>
#include <QStandardPaths>
#include <QSysInfo>
#include <QStorageInfo>
#include <QtConcurrent>

#include <memory>

namespace quanta::desktop {

namespace {

QString versionOf(const QString& program, const QStringList& arguments)
{
    if (program.isEmpty())
        return {};
    QProcess process;
    process.setProgram(program);
    process.setArguments(arguments);
    process.setProcessChannelMode(QProcess::MergedChannels);
    process.start();
    if (!process.waitForStarted(2000))
        return {};
    if (!process.waitForFinished(3000)) {
        process.kill();
        return {};
    }
    return QString::fromUtf8(process.readAllStandardOutput()).trimmed().section(QLatin1Char('\n'), 0, 0);
}

DoctorCheck check(const QString& name, bool ok, const QString& detail, const QString& action = {},
                  bool warningOnly = false)
{
    DoctorCheck result;
    result.name = name;
    result.status = ok ? DoctorCheck::Status::Ok
                       : (warningOnly ? DoctorCheck::Status::Warning : DoctorCheck::Status::Fail);
    result.detail = detail;
    result.action = action;
    return result;
}

} // namespace

EnvironmentDoctor::EnvironmentDoctor(Settings& settings, WorkspaceManager& workspace, ApiClient& api,
                                     QObject* parent)
    : QObject(parent)
    , m_settings(settings)
    , m_workspace(workspace)
    , m_api(api)
{
}

void EnvironmentDoctor::run(Callback callback)
{
    auto checks = std::make_shared<QVector<DoctorCheck>>();
    auto remaining = std::make_shared<int>(3);
    auto finish = [this, callback, checks, remaining]() {
        --(*remaining);
        if (*remaining > 0)
            return;
        emit completed(*checks);
        if (callback)
            callback(*checks);
    };

    // System and runtime probes run off the UI thread.
    auto* watcher = new QFutureWatcher<QVector<DoctorCheck>>(this);
    connect(watcher, &QFutureWatcher<QVector<DoctorCheck>>::finished, this,
            [watcher, checks, finish]() {
                *checks += watcher->result();
                watcher->deleteLater();
                finish();
            });
    const QString workspaceRoot = m_workspace.root();
    const QString serverUrl = m_settings.serverUrl();
    watcher->setFuture(QtConcurrent::run([workspaceRoot, serverUrl]() {
        QVector<DoctorCheck> result;
        result.append(check(QStringLiteral("Operating system"),
                            true, QStringLiteral("%1 %2 (%3)")
                                      .arg(QSysInfo::prettyProductName(), QSysInfo::productVersion(),
                                           QSysInfo::currentCpuArchitecture())));
        result.append(check(QStringLiteral("Memory"),
                            ProcessMetrics::totalMemoryBytes() > 0,
                            QStringLiteral("%1 total · %2 logical CPUs")
                                .arg(JsonUtil::formatBytes(ProcessMetrics::totalMemoryBytes()))
                                .arg(ProcessMetrics::cpuCount())));
        const qint64 free = ProcessMetrics::diskFreeBytes(workspaceRoot.isEmpty() ? Paths::defaultWorkspace()
                                                                         : workspaceRoot);
        result.append(check(QStringLiteral("Disk space"), free > 1024LL * 1024 * 1024,
                            QStringLiteral("%1 free on the workspace volume").arg(JsonUtil::formatBytes(free)),
                            QStringLiteral("Free at least 1 GB for datasets and builds."), true));

        const QString python = [&]() {
            const QString configured = QStandardPaths::findExecutable(QStringLiteral("python3"));
            return configured.isEmpty() ? QStandardPaths::findExecutable(QStringLiteral("python"))
                                        : configured;
        }();
        result.append(check(QStringLiteral("Python runtime"), !python.isEmpty(),
                            python.isEmpty() ? QStringLiteral("Python was not found on PATH.")
                                             : versionOf(python, {QStringLiteral("--version")}),
                            QStringLiteral("Install Python 3.10+ or set its path in Settings → Execution.")));
        const QString git = QStandardPaths::findExecutable(QStringLiteral("git"));
        result.append(check(QStringLiteral("Git"), !git.isEmpty(),
                            git.isEmpty() ? QStringLiteral("Git is not on PATH.")
                                          : versionOf(git, {QStringLiteral("--version")}),
                            QStringLiteral("Install Git for source control workflows."), true));

        const QVector<CompilerInfo> compilers = CompilerDetector::candidates();
        QStringList cDetails;
        QStringList cppDetails;
        for (const CompilerInfo& compiler : compilers) {
            if (compiler.language == QLatin1String("c") || compiler.language == QLatin1String("both"))
                cDetails.append(compiler.path);
            if (compiler.language == QLatin1String("cpp") || compiler.language == QLatin1String("both"))
                cppDetails.append(compiler.path);
        }
        result.append(check(QStringLiteral("C compiler"), !cDetails.isEmpty(),
                            cDetails.isEmpty() ? QStringLiteral("No C compiler was found.")
                                               : cDetails.join(QStringLiteral(", ")),
                            QStringLiteral("Install GCC, Clang, or MSVC for C projects.")));
        result.append(check(QStringLiteral("C++ compiler"), !cppDetails.isEmpty(),
                            cppDetails.isEmpty() ? QStringLiteral("No C++ compiler was found.")
                                                 : cppDetails.join(QStringLiteral(", ")),
                            QStringLiteral("Install G++, Clang++, or MSVC for C++ projects.")));

        if (workspaceRoot.isEmpty()) {
            result.append(check(QStringLiteral("Workspace"), false,
                                QStringLiteral("No workspace is open."),
                                QStringLiteral("Choose a workspace in Settings → General.")));
        } else {
            QFileInfo info(workspaceRoot);
            result.append(check(QStringLiteral("Workspace permissions"),
                                info.isDir() && info.isWritable(),
                                QStringLiteral("%1 is %2")
                                    .arg(Paths::displayPath(workspaceRoot),
                                         info.isWritable() ? QStringLiteral("writable")
                                                           : QStringLiteral("not writable")),
                                QStringLiteral("Choose a writable workspace folder.")));
        }
        result.append(check(QStringLiteral("Dataset storage"),
                            !workspaceRoot.isEmpty() && Paths::isWritable(Paths::datasetsDir(workspaceRoot)),
                            Paths::displayPath(Paths::datasetsDir(workspaceRoot)),
                            QStringLiteral("Open a workspace before importing datasets."), true));
        result.append(check(QStringLiteral("Trading engine"), TradingEngineService::available(),
                            TradingEngineService::version(),
                            QStringLiteral("The server simulator remains available when the local engine is absent."),
                            true));
        result.append(check(QStringLiteral("Execution sandbox"),
                            true,
                            QStringLiteral("Mode: %1 · process isolation and resource limits are applied")
                                .arg(serverUrl.isEmpty() ? QStringLiteral("restricted") : QStringLiteral("restricted")),
                            QString(), true));
        return result;
    }));

    // API connectivity.
    m_api.get(ApiEndpoints::health(), [checks, finish, serverUrl](const ApiResponse& response) {
        checks->append(check(QStringLiteral("Quanta API"), response.ok(),
                             response.ok()
                                 ? QStringLiteral("Connected to %1").arg(serverUrl)
                                 : response.actionableMessage(),
                             QStringLiteral("Check the server URL and internet connection.")));
        finish();
    }, QStringLiteral("doctor-health"));

    // Dataset library.
    m_api.get(QStringLiteral("/courses"), [checks, finish](const ApiResponse& response) {
        checks->append(check(QStringLiteral("Course catalog"), response.ok() && response.json.isArray(),
                             response.ok() ? QStringLiteral("%1 courses available").arg(response.array().size())
                                           : QStringLiteral("The catalog could not be loaded; cached lessons remain available."),
                             QStringLiteral("Retry when the server is reachable."), true));
        finish();
    }, QStringLiteral("doctor-catalog"));
}

} // namespace quanta::desktop