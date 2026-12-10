#pragma once

#include <QMainWindow>
#include <QPair>
#include <QVector>

#include "app/AppContext.h"
#include "system/CrashRecovery.h"
#include "system/DeepLink.h"

class QAction;
class QDockWidget;
class QLabel;
class QListWidget;
class QPushButton;
class QStackedWidget;
class QTimer;
class QToolButton;

namespace quanta::desktop {

struct SearchHit;

class AssistantPanel;
class DashboardPage;
class CurriculumPage;
class DatasetsPage;
class LessonPage;
class ProjectsPage;
class ResearchPage;
class SimulatorPage;
class StrategyLabPage;
class CertificatesPage;
class NewsroomPage;
class AiControlCenterPage;
class LabsPage;

class MainWindow : public QMainWindow
{
    Q_OBJECT
public:
    enum class Page {
        Dashboard,
        Curriculum,
        Lesson,
        Simulator,
        StrategyLab,
        Research,
        Projects,
        Datasets,
        Certificates,
        Newsroom,
        AiControlCenter,
        Labs, // read-only lab views (M13); kept last, the stack's indices follow this order
    };

    explicit MainWindow(const AppContext& context, QWidget* parent = nullptr);
    ~MainWindow() override;

    void navigate(Page page);
    void openLesson(const QString& lessonId);
    void openCourse(const QString& courseId);
    void openExperiment(const QString& experimentId);
    void openProject(const QString& projectId, const QString& file = {});
    void openDataset(const QString& datasetId);
    void navigateDeepLink(const DeepLinkTarget& target);
    void showSettings(const QString& section = {});
    void showAssistant(bool visible);
    void toggleAssistant();
    void showToast(const QString& title, const QString& body, const QString& actionId = {});
    void refreshAll();
    bool restoreRecovery(const RecoveryItem& item);
    void showError(const QString& title, const QString& message, const QString& details = {},
                   bool networkError = false);

signals:
    void loginRequested();
    void signOutRequested();
    void workspaceChangeRequested(const QString& path);
    void settingsApplied();

protected:
    void resizeEvent(QResizeEvent* event) override;
    void closeEvent(QCloseEvent* event) override;

private:
    void buildUi();
    void buildMenus();
    void buildShortcuts();
    void buildSidebar();
    void applyTheme();
    void refreshSidebarIcons();
    void updateAccount();
    void updateSyncStatus();
    void updateOnlineStatus();
    void updateBreadcrumb();
    void pushHistory(Page page, const QString& id);
    void goBack();
    void goForward();
    void applyNavigation(Page page, const QString& id, bool push);
    void openCommandPalette();
    void openSearch();
    void executeCommand(const QString& id);
    void handleSearchHit(const SearchHit& hit);
    void refreshCurrentPage();
    void updateAssistantContext();
    void showAbout();
    void showEnvironmentDoctor();
    void openSimulatorWindow();
    void openAssistantWindow();
    void backupWorkspace();
    void importDataset();
    void newProjectRequest();
    void updateToastPosition();
    int pageIndex(Page page) const;
    QString pageLabel(Page page) const;

    AppContext m_context;
    QWidget* m_central = nullptr;
    QWidget* m_sidebar = nullptr;
    QListWidget* m_nav = nullptr;
    QStackedWidget* m_pages = nullptr;
    QLabel* m_breadcrumb = nullptr;
    QPushButton* m_syncButton = nullptr;
    QLabel* m_online = nullptr;
    QLabel* m_jobs = nullptr;
    QPushButton* m_accountButton = nullptr;
    QToolButton* m_aiButton = nullptr;
    QToolButton* m_sidebarToggle = nullptr;
    QTimer* m_clockTimer = nullptr;
    QDockWidget* m_assistantDock = nullptr;
    AssistantPanel* m_assistant = nullptr;
    DashboardPage* m_dashboard = nullptr;
    CurriculumPage* m_curriculum = nullptr;
    LessonPage* m_lesson = nullptr;
    SimulatorPage* m_simulator = nullptr;
    StrategyLabPage* m_strategy = nullptr;
    ResearchPage* m_research = nullptr;
    ProjectsPage* m_projects = nullptr;
    DatasetsPage* m_datasets = nullptr;
    CertificatesPage* m_certificates = nullptr;
    NewsroomPage* m_newsroom = nullptr;
    AiControlCenterPage* m_aiCentre = nullptr;
    LabsPage* m_labs = nullptr;
    QWidget* m_toast = nullptr;
    QLabel* m_toastTitle = nullptr;
    QLabel* m_toastBody = nullptr;
    QTimer* m_toastTimer = nullptr;
    QString m_toastAction;
    QString m_currentCourseId;
    QString m_currentLessonId;
    QString m_currentLessonTitle;
    bool m_sidebarCollapsed = false;
    QVector<QPair<Page, QString>> m_history;
    int m_historyIndex = -1;
    bool m_applyingNavigation = false;
    bool m_sidebarVisible = true;
};

} // namespace quanta::desktop