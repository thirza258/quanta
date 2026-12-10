#pragma once

#include <QObject>
#include <QStringList>
#include <memory>

#include "app/AppContext.h"

class QApplication;

namespace quanta::desktop {

namespace ai {
class AiService;
class NetworkTransport;
}

namespace labs {
class LabsService;
}

class ApiClient;
class AppController;
class AssistantService;
class AuthManager;
class CertificateService;
class CourseService;
class CrashRecovery;
class DatasetManager;
class DeepLink;
class EnvironmentDoctor;
class ExecutionManager;
class NotificationCenter;
class OfflineStore;
class ProjectManager;
class ResearchService;
class Settings;
class SimulatorService;
class SingleInstance;
class SyncManager;
class UpdateChecker;
class WorkspaceManager;

class Application : public QObject
{
    Q_OBJECT
public:
    explicit Application(QApplication& application, QObject* parent = nullptr);
    ~Application() override;

    bool start(const QStringList& arguments, QString* error = nullptr);
    bool forwardedToRunningInstance() const;
    void sendArgumentsToRunningInstance(const QStringList& arguments);

private:
    QApplication& m_application;
    AppContext m_context;
    std::unique_ptr<Settings> m_settings;
    std::unique_ptr<ApiClient> m_api;
    std::unique_ptr<AuthManager> m_auth;
    std::unique_ptr<WorkspaceManager> m_workspace;
    std::unique_ptr<OfflineStore> m_offline;
    std::unique_ptr<SyncManager> m_sync;
    std::unique_ptr<CourseService> m_courses;
    std::unique_ptr<SimulatorService> m_simulator;
    std::unique_ptr<ResearchService> m_research;
    std::unique_ptr<labs::LabsService> m_labs;
    std::unique_ptr<AssistantService> m_assistant;
    std::unique_ptr<ai::NetworkTransport> m_aiTransport;
    std::unique_ptr<ai::AiService> m_ai;
    std::unique_ptr<CertificateService> m_certificates;
    std::unique_ptr<DatasetManager> m_datasets;
    std::unique_ptr<ExecutionManager> m_execution;
    std::unique_ptr<ProjectManager> m_projects;
    std::unique_ptr<CrashRecovery> m_recovery;
    std::unique_ptr<NotificationCenter> m_notifications;
    std::unique_ptr<UpdateChecker> m_updates;
    std::unique_ptr<EnvironmentDoctor> m_doctor;
    std::unique_ptr<DeepLink> m_deepLink;
    std::unique_ptr<SingleInstance> m_singleInstance;
    std::unique_ptr<AppController> m_controller;
    QStringList m_initialArguments;
    bool m_forwarded = false;
};

} // namespace quanta::desktop