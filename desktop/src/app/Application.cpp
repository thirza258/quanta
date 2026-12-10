#include "app/Application.h"

#include "api/ApiClient.h"
#include "app/AppController.h"
#include "app/Paths.h"
#include "ai/AiService.h"
#include "assistant/AssistantService.h"
#include "auth/AuthManager.h"
#include "auth/CredentialStore.h"
#include "certificates/CertificateService.h"
#include "courses/CourseService.h"
#include "datasets/DatasetManager.h"
#include "labs/LabsService.h"
#include "execution/ExecutionManager.h"
#include "notifications/NotificationCenter.h"
#include "projects/ProjectManager.h"
#include "research/ResearchService.h"
#include "settings/Settings.h"
#include "simulator/SimulatorService.h"
#include "system/CrashRecovery.h"
#include "system/DeepLink.h"
#include "system/EnvironmentDoctor.h"
#include "system/Logger.h"
#include "system/SingleInstance.h"
#include "system/UpdateChecker.h"
#include "workspace/OfflineStore.h"
#include "workspace/SyncManager.h"
#include "workspace/WorkspaceManager.h"

#include <QApplication>
#include <QMessageBox>

namespace quanta::desktop {

Application::Application(QApplication& application, QObject* parent)
    : QObject(parent)
    , m_application(application)
{
}

Application::~Application()
{
    if (m_controller)
        m_controller->shutdown();
    if (m_execution)
        m_execution->cancelAll();
    if (m_sync)
        m_sync->stop();
    if (m_workspace)
        m_workspace->saveNow();
    m_controller.reset();
}

bool Application::start(const QStringList& arguments, QString* error)
{
    QStringList args = arguments;
    if (!args.isEmpty())
        args.removeFirst();
    m_initialArguments = args;

    m_settings = std::make_unique<Settings>();
    Logger::setDiagnosticLogging(m_settings->diagnosticLogging());
    CredentialStore::initialize();

    m_singleInstance = std::make_unique<SingleInstance>();
    QString instanceError;
    if (!m_singleInstance->acquire(QStringLiteral("quanta.desktop.instance"), args, &instanceError)) {
        m_forwarded = true;
        return false;
    }
    if (!instanceError.isEmpty())
        Logger::warning(QStringLiteral("app"), QStringLiteral("Single-instance channel unavailable."),
                        {{QStringLiteral("reason"), instanceError}});

    m_workspace = std::make_unique<WorkspaceManager>(*m_settings);
    QString workspaceError;
    if (!m_workspace->initialize(&workspaceError)) {
        const QString fallback = Paths::defaultWorkspace();
        if (!m_workspace->openWorkspace(fallback, true, &workspaceError)) {
            if (error)
                *error = QStringLiteral("Unable to open a Quanta workspace.\n\n%1").arg(workspaceError);
            return false;
        }
        QMessageBox::warning(nullptr, QStringLiteral("Workspace"),
                             QStringLiteral("The configured workspace could not be opened. Quanta is using "
                                            "%1 instead.\n\n%2")
                                 .arg(Paths::displayPath(fallback), workspaceError));
    }
    Paths::ensureDir(Paths::logsDir());

    m_offline = std::make_unique<OfflineStore>();
    QString cacheError;
    if (!m_offline->open(m_workspace->root(), &cacheError)) {
        Logger::warning(QStringLiteral("offline"), QStringLiteral("Offline cache unavailable."),
                        {{QStringLiteral("reason"), cacheError}});
    }

    m_api = std::make_unique<ApiClient>(*m_settings);
    m_auth = std::make_unique<AuthManager>(*m_api, *m_settings);
    m_sync = std::make_unique<SyncManager>(*m_api, *m_auth, *m_workspace, *m_offline, *m_settings);
    m_courses = std::make_unique<CourseService>(*m_api, *m_offline, *m_workspace);
    m_simulator = std::make_unique<SimulatorService>(*m_api, *m_settings);
    m_research = std::make_unique<ResearchService>(*m_api, *m_offline);
    m_labs = std::make_unique<labs::LabsService>(*m_api);
    m_assistant = std::make_unique<AssistantService>(*m_api);
    m_aiTransport = std::make_unique<ai::NetworkTransport>();
    m_ai = std::make_unique<ai::AiService>(*m_settings);
    m_ai->setTransport(m_aiTransport.get());
    // Generated articles are cached beside the other local data so a
    // replay can show the same words without calling a provider again.
    m_ai->openCache(Paths::cacheDir() + QStringLiteral("/ai-artifacts.sqlite"));
    m_certificates = std::make_unique<CertificateService>(*m_api, *m_auth, *m_offline, *m_workspace);
    m_datasets = std::make_unique<DatasetManager>(*m_settings, *m_workspace);
    m_execution = std::make_unique<ExecutionManager>(*m_settings, *m_workspace);
    m_projects = std::make_unique<ProjectManager>(*m_settings, *m_workspace, *m_execution);
    m_recovery = std::make_unique<CrashRecovery>();
    m_recovery->setWorkspaceRoot(m_workspace->root());
    m_notifications = std::make_unique<NotificationCenter>(*m_settings);
    m_updates = std::make_unique<UpdateChecker>(*m_settings);
    m_doctor = std::make_unique<EnvironmentDoctor>(*m_settings, *m_workspace, *m_api);
    m_deepLink = std::make_unique<DeepLink>();

    m_context.settings = m_settings.get();
    m_context.api = m_api.get();
    m_context.auth = m_auth.get();
    m_context.workspace = m_workspace.get();
    m_context.offline = m_offline.get();
    m_context.sync = m_sync.get();
    m_context.courses = m_courses.get();
    m_context.simulator = m_simulator.get();
    m_context.research = m_research.get();
    m_context.labs = m_labs.get();
    m_context.assistant = m_assistant.get();
    m_context.ai = m_ai.get();
    m_context.certificates = m_certificates.get();
    m_context.datasets = m_datasets.get();
    m_context.projects = m_projects.get();
    m_context.execution = m_execution.get();
    m_context.recovery = m_recovery.get();
    m_context.notifications = m_notifications.get();
    m_context.updates = m_updates.get();
    m_context.doctor = m_doctor.get();

    m_controller = std::make_unique<AppController>(m_context);
    connect(m_singleInstance.get(), &SingleInstance::argumentsReceived, this,
            [this](const QStringList& incoming) { m_controller->handleArguments(incoming); });
    m_controller->start(m_initialArguments);
    return true;
}

bool Application::forwardedToRunningInstance() const
{
    return m_forwarded;
}

void Application::sendArgumentsToRunningInstance(const QStringList& arguments)
{
    Q_UNUSED(arguments)
}

} // namespace quanta::desktop