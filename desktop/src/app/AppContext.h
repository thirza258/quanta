#pragma once

namespace quanta::desktop {

class ApiClient;
class AssistantService;
class AuthManager;
class CertificateService;
class CourseService;
class CrashRecovery;
class DatasetManager;
class EnvironmentDoctor;
class ExecutionManager;
class NotificationCenter;
class OfflineStore;
class ProjectManager;
class ResearchService;
class Settings;
class SimulatorService;
class SyncManager;
class UpdateChecker;
class WorkspaceManager;

namespace ai {
class AiService;
}

namespace labs {
class LabsService;
}

struct AppContext
{
    Settings* settings = nullptr;
    ApiClient* api = nullptr;
    AuthManager* auth = nullptr;
    WorkspaceManager* workspace = nullptr;
    OfflineStore* offline = nullptr;
    SyncManager* sync = nullptr;
    CourseService* courses = nullptr;
    SimulatorService* simulator = nullptr;
    ResearchService* research = nullptr;
    labs::LabsService* labs = nullptr; // read-only lab views (M13)
    AssistantService* assistant = nullptr;
    ai::AiService* ai = nullptr;
    CertificateService* certificates = nullptr;
    DatasetManager* datasets = nullptr;
    ProjectManager* projects = nullptr;
    ExecutionManager* execution = nullptr;
    CrashRecovery* recovery = nullptr;
    NotificationCenter* notifications = nullptr;
    UpdateChecker* updates = nullptr;
    EnvironmentDoctor* doctor = nullptr;
};

} // namespace quanta::desktop