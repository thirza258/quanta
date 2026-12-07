#include "ui/MainWindow.h"

#include "api/ApiClient.h"
#include "app/Paths.h"
#include "assistant/AssistantService.h"
#include "auth/AuthManager.h"
#include "certificates/CertificateService.h"
#include "courses/CourseService.h"
#include "datasets/DatasetManager.h"
#include "execution/ExecutionManager.h"
#include "projects/ProjectManager.h"
#include "research/ResearchService.h"
#include "notifications/NotificationCenter.h"
#include "settings/Settings.h"
#include "simulator/SimulatorService.h"
#include "simulator/TradingEngineService.h"
#include "system/JsonUtil.h"
#include "system/UpdateChecker.h"
#include "system/Logger.h"
#include "ui/AssistantPanel.h"
#include "ui/AiControlCenterPage.h"
#include "ui/CertificatesPage.h"
#include "ui/NewsroomPage.h"
#include "ui/CurriculumPage.h"
#include "ui/DashboardPage.h"
#include "ui/DatasetsPage.h"
#include "ui/Dialogs.h"
#include "ui/IconFactory.h"
#include "ui/LessonPage.h"
#include "ui/ProjectsPage.h"
#include "ui/ResearchPage.h"
#include "ui/SettingsDialog.h"
#include "ui/SimulatorPage.h"
#include "ui/StrategyLabPage.h"
#include "ui/Theme.h"
#include "ui/Widgets.h"
#include "workspace/SyncManager.h"
#include "workspace/WorkspaceManager.h"

#include <QAction>
#include <QApplication>
#include <QCloseEvent>
#include <QDesktopServices>
#include <QDockWidget>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QJsonObject>
#include <QListWidget>
#include <QMap>
#include <QMenu>
#include <QMenuBar>
#include <QMessageBox>
#include <QPushButton>
#include <QResizeEvent>
#include <QScrollBar>
#include <QShortcut>
#include <QStackedWidget>
#include <QStatusBar>
#include <QStyle>
#include <QTimer>
#include <QToolButton>
#include <QUrl>
#include <QVBoxLayout>

namespace quanta::desktop {

namespace {

struct NavEntry
{
    MainWindow::Page page;
    QString label;
    AppIcon icon;
};

QColor mutedColor(const AppContext& context)
{
    return Theme::colors(context.settings->theme()).muted;
}

} // namespace

MainWindow::MainWindow(const AppContext& context, QWidget* parent)
    : QMainWindow(parent)
    , m_context(context)
{
    setWindowTitle(QStringLiteral("Quanta"));
    setWindowIcon(IconFactory::appIcon());
    resize(1340, 860);
    setMinimumSize(980, 640);
    m_sidebarCollapsed = m_context.settings->sidebarCollapsed();
    buildUi();
    buildMenus();
    buildShortcuts();
    applyTheme();

    const QByteArray geometry = m_context.settings->windowGeometry();
    if (!geometry.isEmpty())
        restoreGeometry(geometry);
    const QByteArray state = m_context.settings->windowState();
    if (!state.isEmpty())
        restoreState(state);
    // Lesson has no sidebar entry; start on dashboard.
    navigate(Page::Dashboard);

    connect(m_context.auth, &AuthManager::changed, this, &MainWindow::updateAccount);
    connect(m_context.sync, &SyncManager::syncStateChanged, this, &MainWindow::updateSyncStatus);
    connect(m_context.sync, &SyncManager::onlineChanged, this, &MainWindow::updateOnlineStatus);
    connect(m_context.sync, &SyncManager::conflictDetected, this,
            [this](const QString& reason, const QJsonObject& local, const QJsonObject& remote) {
                ConflictDialog dialog(reason, local, remote, this);
                if (dialog.exec() == QDialog::Accepted
                    && dialog.choice() != ConflictDialog::Choice::Later) {
                    SyncManager::Resolution resolution = SyncManager::Resolution::MergeSafely;
                    if (dialog.choice() == ConflictDialog::Choice::KeepLocal)
                        resolution = SyncManager::Resolution::KeepLocal;
                    else if (dialog.choice() == ConflictDialog::Choice::KeepServer)
                        resolution = SyncManager::Resolution::KeepServer;
                    m_context.sync->resolveConflict(resolution);
                }
            });
    connect(m_context.sync, &SyncManager::notice, this, [this](const QString& message) {
        statusBar()->showMessage(message, 6000);
    });
    connect(m_context.notifications, &NotificationCenter::notification, this, &MainWindow::showToast);
    connect(m_context.execution, &ExecutionManager::jobStarted, this, [this](const QString&, const QString&, const QString&) {
        m_jobs->setText(QStringLiteral("%1 local job(s)").arg(m_context.execution->runningCount()));
    });
    connect(m_context.execution, &ExecutionManager::jobFinished, this, [this](const QString&, const ExecutionResult&) {
        const int count = m_context.execution->runningCount();
        m_jobs->setText(count == 0 ? QString() : QStringLiteral("%1 local job(s)").arg(count));
    });
    updateAccount();
    updateSyncStatus();
    updateOnlineStatus();
    m_jobs->setText(QString());
}

MainWindow::~MainWindow() = default;

void MainWindow::buildUi()
{
    m_central = new QWidget(this);
    setCentralWidget(m_central);
    auto* root = new QHBoxLayout(m_central);
    root->setContentsMargins(0, 0, 0, 0);
    root->setSpacing(0);

    buildSidebar();
    root->addWidget(m_sidebar);

    auto* right = new QWidget();
    auto* rightLayout = new QVBoxLayout(right);
    rightLayout->setContentsMargins(0, 0, 0, 0);
    rightLayout->setSpacing(0);

    auto* topBar = new QWidget();
    topBar->setObjectName(QStringLiteral("TopBar"));
    auto* topLayout = new QHBoxLayout(topBar);
    topLayout->setContentsMargins(14, 8, 16, 8);
    topLayout->setSpacing(8);
    auto* search = new QPushButton(QStringLiteral("  Search courses, datasets, projects…"));
    search->setObjectName(QStringLiteral("Ghost"));
    search->setIcon(IconFactory::icon(AppIcon::Search, mutedColor(m_context), 16));
    search->setMinimumWidth(300);
    search->setMaximumWidth(460);
    search->setCursor(Qt::PointingHandCursor);
    connect(search, &QPushButton::clicked, this, &MainWindow::openSearch);
    topLayout->addWidget(search);
    topLayout->addStretch();
    m_syncButton = Ui::button(QString(), QStringLiteral("Ghost"));
    m_syncButton->setCursor(Qt::PointingHandCursor);
    connect(m_syncButton, &QPushButton::clicked, this, [this]() {
        if (!m_context.auth->signedIn()) {
            emit loginRequested();
            return;
        }
        m_context.sync->requestSync();
    });
    topLayout->addWidget(m_syncButton);
    m_aiButton = new QToolButton();
    m_aiButton->setCheckable(true);
    m_aiButton->setIcon(IconFactory::icon(AppIcon::Assistant, mutedColor(m_context), 18));
    m_aiButton->setToolTip(QStringLiteral("AI assistant (Ctrl+Shift+A)"));
    connect(m_aiButton, &QToolButton::clicked, this, &MainWindow::toggleAssistant);
    topLayout->addWidget(m_aiButton);
    m_accountButton = Ui::button(QStringLiteral("Sign in"), QStringLiteral("Ghost"));
    m_accountButton->setCursor(Qt::PointingHandCursor);
    connect(m_accountButton, &QPushButton::clicked, this, [this]() {
        QMenu menu(this);
        if (m_context.auth->signedIn()) {
            auto* profile = menu.addAction(m_context.auth->user().email);
            profile->setEnabled(false);
            menu.addSeparator();
            menu.addAction(QStringLiteral("Sync now"), m_context.sync, &SyncManager::requestSync);
            menu.addAction(QStringLiteral("Settings…"), this, [this]() { showSettings(QStringLiteral("Account")); });
            menu.addSeparator();
            menu.addAction(QStringLiteral("Sign out"), this, [this]() {
                if (QMessageBox::question(this, QStringLiteral("Sign out"),
                                          QStringLiteral("Sign out? Local work stays on this device."))
                    == QMessageBox::Yes)
                    emit signOutRequested();
            });
        } else {
            menu.addAction(QStringLiteral("Sign in with Quanta account"), this,
                           [this]() { emit loginRequested(); });
            menu.addAction(QStringLiteral("Continue as guest"), this, [this]() {
                m_context.auth->enterGuestMode();
            });
            menu.addSeparator();
            menu.addAction(QStringLiteral("Settings…"), this, [this]() { showSettings(QStringLiteral("Account")); });
        }
        menu.addSeparator();
        menu.addAction(QStringLiteral("Environment Doctor"), this, &MainWindow::showEnvironmentDoctor);
        menu.addAction(QStringLiteral("About Quanta"), this, &MainWindow::showAbout);
        menu.exec(m_accountButton->mapToGlobal(QPoint(0, m_accountButton->height())));
    });
    topLayout->addWidget(m_accountButton);
    rightLayout->addWidget(topBar);

    auto* breadcrumbBar = new QWidget();
    breadcrumbBar->setObjectName(QStringLiteral("BreadcrumbBar"));
    auto* breadcrumbLayout = new QHBoxLayout(breadcrumbBar);
    breadcrumbLayout->setContentsMargins(14, 5, 16, 5);
    breadcrumbLayout->setSpacing(4);
    auto* back = new QToolButton();
    back->setIcon(IconFactory::icon(AppIcon::Back, mutedColor(m_context), 16));
    back->setToolTip(QStringLiteral("Back"));
    auto* forward = new QToolButton();
    forward->setIcon(IconFactory::icon(AppIcon::Forward, mutedColor(m_context), 16));
    forward->setToolTip(QStringLiteral("Forward"));
    connect(back, &QToolButton::clicked, this, &MainWindow::goBack);
    connect(forward, &QToolButton::clicked, this, &MainWindow::goForward);
    breadcrumbLayout->addWidget(back);
    breadcrumbLayout->addWidget(forward);
    m_breadcrumb = Ui::muted(QString());
    m_breadcrumb->setContentsMargins(6, 0, 0, 0);
    breadcrumbLayout->addWidget(m_breadcrumb);
    breadcrumbLayout->addStretch();
    auto* refresh = new QToolButton();
    refresh->setIcon(IconFactory::icon(AppIcon::Sync, mutedColor(m_context), 15));
    refresh->setToolTip(QStringLiteral("Refresh this page"));
    connect(refresh, &QToolButton::clicked, this, &MainWindow::refreshCurrentPage);
    breadcrumbLayout->addWidget(refresh);
    rightLayout->addWidget(breadcrumbBar);

    m_pages = new QStackedWidget();
    m_pages->setObjectName(QStringLiteral("Page"));
    m_dashboard = new DashboardPage(m_context);
    m_curriculum = new CurriculumPage(m_context);
    m_lesson = new LessonPage(m_context);
    m_simulator = new SimulatorPage(m_context);
    m_strategy = new StrategyLabPage(m_context);
    m_research = new ResearchPage(m_context);
    m_projects = new ProjectsPage(m_context);
    m_datasets = new DatasetsPage(m_context);
    m_certificates = new CertificatesPage(m_context);
    m_newsroom = new NewsroomPage(m_context);
    m_aiCentre = new AiControlCenterPage(m_context);
    m_pages->addWidget(m_dashboard);
    m_pages->addWidget(m_curriculum);
    m_pages->addWidget(m_lesson);
    m_pages->addWidget(m_simulator);
    m_pages->addWidget(m_strategy);
    m_pages->addWidget(m_research);
    m_pages->addWidget(m_projects);
    m_pages->addWidget(m_datasets);
    m_pages->addWidget(m_certificates);
    m_pages->addWidget(m_newsroom);
    m_pages->addWidget(m_aiCentre);
    rightLayout->addWidget(m_pages, 1);
    root->addWidget(right, 1);

    statusBar()->setSizeGripEnabled(false);
    m_online = new QLabel(QStringLiteral("Offline"));
    m_online->setContentsMargins(10, 0, 10, 0);
    statusBar()->addWidget(m_online);
    m_jobs = new QLabel();
    statusBar()->addWidget(m_jobs);
    auto* version = new QLabel(QStringLiteral("Quanta Desktop %1").arg(QStringLiteral(QUANTA_DESKTOP_VERSION)));
    version->setContentsMargins(10, 0, 10, 0);
    statusBar()->addPermanentWidget(version);

    m_assistantDock = new QDockWidget(QStringLiteral("AI Assistant"), this);
    m_assistantDock->setObjectName(QStringLiteral("AssistantDock"));
    m_assistantDock->setAllowedAreas(Qt::LeftDockWidgetArea | Qt::RightDockWidgetArea);
    m_assistant = new AssistantPanel(m_context);
    m_assistantDock->setWidget(m_assistant);
    m_assistantDock->setMinimumWidth(340);
    addDockWidget(Qt::RightDockWidgetArea, m_assistantDock);
    m_assistantDock->hide();
    connect(m_assistantDock, &QDockWidget::visibilityChanged, this, [this](bool visible) {
        if (m_aiButton)
            m_aiButton->setChecked(visible);
        if (visible)
            updateAssistantContext();
    });
    connect(m_assistant, &AssistantPanel::applyFile, this, [this](const QString& path, const QString& content) {
        if (m_pages->currentWidget() != m_projects) {
            showToast(QStringLiteral("Open a project"),
                      QStringLiteral("Open a project before applying an assistant-generated file."),
                      QStringLiteral("projects"));
            return;
        }
        m_projects->applyAssistantFile(path, content);
    });

    connect(m_dashboard, &DashboardPage::openLesson, this, &MainWindow::openLesson);
    connect(m_dashboard, &DashboardPage::openCourse, this, &MainWindow::openCourse);
    connect(m_dashboard, &DashboardPage::openSimulator, this, [this]() { navigate(Page::Simulator); });
    connect(m_dashboard, &DashboardPage::openStrategyLab, this, [this]() { navigate(Page::StrategyLab); });
    connect(m_dashboard, &DashboardPage::openResearch, this, [this](const QString& id) {
        if (id.isEmpty())
            navigate(Page::Research);
        else
            openExperiment(id);
    });
    connect(m_dashboard, &DashboardPage::openDatasets, this, [this]() { navigate(Page::Datasets); });
    connect(m_dashboard, &DashboardPage::openProjects, this, [this]() { navigate(Page::Projects); });
    connect(m_dashboard, &DashboardPage::openCertificates, this, [this]() { navigate(Page::Certificates); });
    connect(m_dashboard, &DashboardPage::openAssistant, this, [this]() { showAssistant(true); });
    connect(m_curriculum, &CurriculumPage::openLesson, this, &MainWindow::openLesson);
    connect(m_curriculum, &CurriculumPage::openExam, this, [this](const QString& examId) {
        const QJsonObject exam = m_context.courses->exam(examId);
        if (exam.isEmpty()) {
            QMessageBox::warning(this, QStringLiteral("Checkpoint"),
                                 QStringLiteral("This checkpoint is not in the downloaded catalog."));
            return;
        }
        ExamDialog dialog(m_context, exam, this);
        dialog.exec();
    });
    connect(m_lesson, &LessonPage::openLesson, this, &MainWindow::openLesson);
    connect(m_lesson, &LessonPage::backToCourse, this, &MainWindow::openCourse);
    connect(m_lesson, &LessonPage::openAssistant, this, [this]() { showAssistant(true); });
    connect(m_research, &ResearchPage::openStrategyLab, this, [this]() { navigate(Page::StrategyLab); });
    connect(m_projects, &ProjectsPage::statusMessage, this, [this](const QString& message) {
        statusBar()->showMessage(message, 5000);
    });
    connect(m_context.courses, &CourseService::errorOccurred, this, [this](const QString& message) {
        if (!message.isEmpty())
            statusBar()->showMessage(message, 8000);
    });
    connect(m_context.workspace, &WorkspaceManager::errorOccurred, this, [this](const QString& message) {
        showError(QStringLiteral("Workspace"), message);
    });
    connect(m_context.api, &ApiClient::onlineChanged, this, [this](bool) { updateOnlineStatus(); });
    connect(m_context.api, &ApiClient::apiVersionDetected, this, [this](const QString& version, bool compatible) {
        if (!compatible) {
            showError(QStringLiteral("Incompatible server"),
                      QStringLiteral("This desktop build requires Quanta API 1.x. The server reports API %1.")
                          .arg(version),
                      QStringLiteral("Update Quanta Desktop or point it at a compatible server."));
        }
    });

    m_clockTimer = new QTimer(this);
    m_clockTimer->setInterval(60000);
    connect(m_clockTimer, &QTimer::timeout, this, &MainWindow::updateSyncStatus);
    m_clockTimer->start();

    m_toast = new QFrame(m_central);
    m_toast->setObjectName(QStringLiteral("Toast"));
    m_toast->setAttribute(Qt::WA_TransparentForMouseEvents, false);
    auto* toastLayout = new QVBoxLayout(m_toast);
    toastLayout->setContentsMargins(14, 10, 14, 10);
    toastLayout->setSpacing(3);
    m_toastTitle = Ui::label(QString(), QStringLiteral("h3"));
    m_toastBody = Ui::label(QString(), QStringLiteral("muted"));
    m_toastBody->setWordWrap(true);
    auto* toastButtons = new QHBoxLayout();
    auto* view = Ui::button(QStringLiteral("View"), QStringLiteral("Ghost"));
    auto* close = Ui::button(QStringLiteral("Dismiss"), QStringLiteral("Ghost"));
    toastButtons->addStretch();
    toastButtons->addWidget(view);
    toastButtons->addWidget(close);
    toastLayout->addWidget(m_toastTitle);
    toastLayout->addWidget(m_toastBody);
    toastLayout->addLayout(toastButtons);
    connect(close, &QPushButton::clicked, m_toast, &QWidget::hide);
    connect(view, &QPushButton::clicked, this, [this]() {
        const QString action = m_toastAction;
        m_toast->hide();
        if (action == QLatin1String("research-complete") || action == QLatin1String("research-queued")
            || action == QLatin1String("research-started") || action == QLatin1String("save-local")
            || action == QLatin1String("export-backtest"))
            navigate(Page::Research);
        else if (action == QLatin1String("build-complete") || action == QLatin1String("run-complete")
                 || action == QLatin1String("build-diagnostics") || action == QLatin1String("projects"))
            navigate(Page::Projects);
        else if (action == QLatin1String("certificate-pdf"))
            navigate(Page::Certificates);
        else if (action == QLatin1String("dataset-export") || action == QLatin1String("dataset-import"))
            navigate(Page::Datasets);
        else if (action == QLatin1String("update"))
            QDesktopServices::openUrl(QUrl(QStringLiteral("https://github.com/thirza258/quanta/releases")));
    });
    m_toastTimer = new QTimer(this);
    m_toastTimer->setSingleShot(true);
    m_toastTimer->setInterval(6500);
    connect(m_toastTimer, &QTimer::timeout, m_toast, &QWidget::hide);
    m_toast->hide();
}

void MainWindow::buildSidebar()
{
    m_sidebar = new QWidget();
    m_sidebar->setObjectName(QStringLiteral("Sidebar"));
    m_sidebar->setFixedWidth(m_sidebarCollapsed ? 64 : 228);
    auto* layout = new QVBoxLayout(m_sidebar);
    layout->setContentsMargins(0, 10, 0, 10);
    layout->setSpacing(6);
    auto* brand = new QWidget();
    auto* brandLayout = new QHBoxLayout(brand);
    brandLayout->setContentsMargins(12, 0, 8, 4);
    brandLayout->setSpacing(8);
    auto* logo = new QLabel();
    logo->setPixmap(IconFactory::logo(28));
    logo->setFixedSize(30, 30);
    logo->setScaledContents(true);
    brandLayout->addWidget(logo);
    auto* name = Ui::label(QStringLiteral("Quanta"), QStringLiteral("h3"));
    name->setObjectName(QStringLiteral("BrandName"));
    brandLayout->addWidget(name);
    brandLayout->addStretch();
    m_sidebarToggle = new QToolButton();
    m_sidebarToggle->setText(m_sidebarCollapsed ? QStringLiteral("›") : QStringLiteral("‹"));
    m_sidebarToggle->setToolTip(QStringLiteral("Collapse sidebar"));
    connect(m_sidebarToggle, &QToolButton::clicked, this, [this]() {
        m_sidebarCollapsed = !m_sidebarCollapsed;
        m_context.settings->setSidebarCollapsed(m_sidebarCollapsed);
        m_sidebar->setFixedWidth(m_sidebarCollapsed ? 64 : 228);
        m_sidebarToggle->setText(m_sidebarCollapsed ? QStringLiteral("›") : QStringLiteral("‹"));
        refreshSidebarIcons();
    });
    brandLayout->addWidget(m_sidebarToggle);
    layout->addWidget(brand);

    m_nav = new QListWidget();
    m_nav->setObjectName(QStringLiteral("NavList"));
    m_nav->setIconSize(QSize(20, 20));
    m_nav->setSpacing(1);
    const QVector<NavEntry> entries = {
        {Page::Dashboard, QStringLiteral("Dashboard"), AppIcon::Dashboard},
        {Page::Curriculum, QStringLiteral("Curriculum"), AppIcon::Curriculum},
        {Page::Simulator, QStringLiteral("Simulator"), AppIcon::Simulator},
        {Page::StrategyLab, QStringLiteral("Strategy Lab"), AppIcon::StrategyLab},
        {Page::Research, QStringLiteral("Research"), AppIcon::Research},
        {Page::Datasets, QStringLiteral("Datasets"), AppIcon::Datasets},
        {Page::Projects, QStringLiteral("Projects"), AppIcon::Projects},
        {Page::Certificates, QStringLiteral("Certificates"), AppIcon::Certificates},
        {Page::Newsroom, QStringLiteral("Newsroom"), AppIcon::Newsroom},
        {Page::AiControlCenter, QStringLiteral("AI control centre"), AppIcon::Ai},
    };
    for (const NavEntry& entry : entries) {
        auto* item = new QListWidgetItem(entry.label);
        item->setData(Qt::UserRole, static_cast<int>(entry.page));
        item->setToolTip(entry.label);
        item->setIcon(IconFactory::icon(entry.icon, mutedColor(m_context), 20));
        m_nav->addItem(item);
    }
    layout->addWidget(m_nav, 1);
    connect(m_nav, &QListWidget::currentRowChanged, this, [this](int row) {
        if (m_applyingNavigation || row < 0)
            return;
        const int page = m_nav->item(row)->data(Qt::UserRole).toInt();
        navigate(static_cast<Page>(page));
    });

    auto* separator = Ui::separator();
    separator->setContentsMargins(12, 0, 12, 0);
    layout->addWidget(separator);

    auto* assistant = new QPushButton(QStringLiteral("AI Assistant"));
    assistant->setObjectName(QStringLiteral("Ghost"));
    assistant->setIcon(IconFactory::icon(AppIcon::Assistant, mutedColor(m_context), 18));
    assistant->setIconSize(QSize(20, 20));
    assistant->setCheckable(true);
    assistant->setToolTip(QStringLiteral("Toggle assistant (Ctrl+Shift+A)"));
    connect(assistant, &QPushButton::clicked, this, &MainWindow::toggleAssistant);
    layout->addWidget(assistant);
    auto* settings = new QPushButton(QStringLiteral("Settings"));
    settings->setObjectName(QStringLiteral("Ghost"));
    settings->setIcon(IconFactory::icon(AppIcon::Settings, mutedColor(m_context), 18));
    settings->setIconSize(QSize(20, 20));
    settings->setToolTip(QStringLiteral("Settings (Ctrl+,)"));
    connect(settings, &QPushButton::clicked, this, [this]() { showSettings(); });
    layout->addWidget(settings);
    auto* workspace = Ui::muted(Paths::displayPath(m_context.workspace->root()));
    workspace->setObjectName(QStringLiteral("SidebarWorkspace"));
    workspace->setContentsMargins(14, 4, 10, 0);
    workspace->setWordWrap(true);
    layout->addWidget(workspace);

    // Store pointers for collapse handling through object names.
    assistant->setProperty("kind", QStringLiteral("sidebarAction"));
    settings->setProperty("kind", QStringLiteral("sidebarAction"));
    if (m_sidebarCollapsed) {
        name->hide();
        assistant->setText(QString());
        settings->setText(QString());
        workspace->hide();
        for (int row = 0; row < m_nav->count(); ++row)
            m_nav->item(row)->setText(QString());
    }
    connect(m_sidebarToggle, &QToolButton::clicked, this, [this, name, assistant, settings, workspace]() {
        name->setVisible(!m_sidebarCollapsed);
        workspace->setVisible(!m_sidebarCollapsed);
        assistant->setText(m_sidebarCollapsed ? QString() : QStringLiteral("AI Assistant"));
        settings->setText(m_sidebarCollapsed ? QString() : QStringLiteral("Settings"));
    });
}

void MainWindow::buildMenus()
{
    auto* file = menuBar()->addMenu(QStringLiteral("&File"));
    file->addAction(QStringLiteral("New project…"), this, [this]() {
        navigate(Page::Projects);
        m_projects->newProjectDialog();
    });
    file->addAction(QStringLiteral("Import dataset…"), this, [this]() {
        navigate(Page::Datasets);
        m_datasets->importDatasetDialog();
    });
    file->addAction(QStringLiteral("Back up workspace…"), this, &MainWindow::backupWorkspace);
    file->addSeparator();
    file->addAction(QStringLiteral("Settings…"), this, [this]() { showSettings(); }, QKeySequence(Qt::CTRL | Qt::Key_Comma));
    file->addSeparator();
    file->addAction(QStringLiteral("Quit"), this, &QWidget::close, QKeySequence::Quit);

    auto* edit = menuBar()->addMenu(QStringLiteral("&Edit"));
    edit->addAction(QStringLiteral("Command palette…"), this, &MainWindow::openCommandPalette, QKeySequence(Qt::CTRL | Qt::Key_K));
    edit->addAction(QStringLiteral("Search…"), this, &MainWindow::openSearch, QKeySequence(Qt::CTRL | Qt::SHIFT | Qt::Key_F));
    edit->addAction(QStringLiteral("Save current file"), this, [this]() {
        if (m_pages->currentWidget() == m_projects)
            m_projects->saveCurrent();
    });

    auto* view = menuBar()->addMenu(QStringLiteral("&View"));
    view->addAction(QStringLiteral("Dashboard"), this, [this]() { navigate(Page::Dashboard); }, QKeySequence(Qt::CTRL | Qt::Key_1));
    view->addAction(QStringLiteral("Curriculum"), this, [this]() { navigate(Page::Curriculum); }, QKeySequence(Qt::CTRL | Qt::Key_2));
    view->addAction(QStringLiteral("Simulator"), this, [this]() { navigate(Page::Simulator); }, QKeySequence(Qt::CTRL | Qt::Key_3));
    view->addAction(QStringLiteral("Research"), this, [this]() { navigate(Page::Research); }, QKeySequence(Qt::CTRL | Qt::Key_4));
    view->addAction(QStringLiteral("Projects"), this, [this]() { navigate(Page::Projects); }, QKeySequence(Qt::CTRL | Qt::Key_5));
    view->addSeparator();
    view->addAction(QStringLiteral("Toggle sidebar"), this, [this]() { m_sidebarToggle->click(); });
    view->addAction(QStringLiteral("Toggle AI assistant"), this, &MainWindow::toggleAssistant, QKeySequence(Qt::CTRL | Qt::SHIFT | Qt::Key_A));
    view->addAction(QStringLiteral("Open simulator window"), this, &MainWindow::openSimulatorWindow);
    view->addAction(QStringLiteral("Open assistant window"), this, &MainWindow::openAssistantWindow);

    auto* research = menuBar()->addMenu(QStringLiteral("&Research"));
    research->addAction(QStringLiteral("Sync now"), this, [this]() { m_context.sync->requestSync(); });
    research->addAction(QStringLiteral("Environment Doctor…"), this, &MainWindow::showEnvironmentDoctor);
    research->addAction(QStringLiteral("Check for updates…"), m_context.updates, &UpdateChecker::checkNow);

    auto* help = menuBar()->addMenu(QStringLiteral("&Help"));
    help->addAction(QStringLiteral("Documentation"), this, []() {
        QDesktopServices::openUrl(QUrl(QStringLiteral("https://github.com/thirza258/quanta")));
    });
    help->addAction(QStringLiteral("Environment Doctor…"), this, &MainWindow::showEnvironmentDoctor);
    help->addAction(QStringLiteral("About Quanta Desktop"), this, &MainWindow::showAbout);
}

void MainWindow::buildShortcuts()
{
    auto* build = new QShortcut(QKeySequence(Qt::CTRL | Qt::Key_B), this);
    connect(build, &QShortcut::activated, this, [this]() {
        if (m_pages->currentWidget() == m_projects)
            m_projects->buildCurrent(false);
    });
    auto* runResearch = new QShortcut(QKeySequence(Qt::CTRL | Qt::SHIFT | Qt::Key_R), this);
    connect(runResearch, &QShortcut::activated, this, [this]() { navigate(Page::StrategyLab); });
    auto* assistant = new QShortcut(QKeySequence(Qt::CTRL | Qt::SHIFT | Qt::Key_A), this);
    connect(assistant, &QShortcut::activated, this, &MainWindow::toggleAssistant);
    auto* search = new QShortcut(QKeySequence(Qt::CTRL | Qt::Key_P), this);
    connect(search, &QShortcut::activated, this, &MainWindow::openSearch);
}

void MainWindow::applyTheme()
{
    Theme::apply(qobject_cast<QApplication*>(QApplication::instance()), m_context.settings->theme());
    refreshSidebarIcons();
    const QColor muted = mutedColor(m_context);
    for (QToolButton* button : findChildren<QToolButton*>()) {
        button->setIconSize(QSize(16, 16));
    }
    // Refresh colored action icons.
    if (m_syncButton)
        m_syncButton->setIcon(IconFactory::icon(
            m_context.api->online() ? AppIcon::Cloud : AppIcon::Offline, muted, 15));
    if (m_aiButton)
        m_aiButton->setIcon(IconFactory::icon(AppIcon::Assistant, muted, 18));
    updateSyncStatus();
    updateOnlineStatus();
}

void MainWindow::refreshSidebarIcons()
{
    if (!m_nav)
        return;
    const QColor muted = mutedColor(m_context);
    const QMap<int, AppIcon> icons = {
        {static_cast<int>(Page::Dashboard), AppIcon::Dashboard},
        {static_cast<int>(Page::Curriculum), AppIcon::Curriculum},
        {static_cast<int>(Page::Simulator), AppIcon::Simulator},
        {static_cast<int>(Page::StrategyLab), AppIcon::StrategyLab},
        {static_cast<int>(Page::Research), AppIcon::Research},
        {static_cast<int>(Page::Datasets), AppIcon::Datasets},
        {static_cast<int>(Page::Projects), AppIcon::Projects},
        {static_cast<int>(Page::Certificates), AppIcon::Certificates},
    };
    const QVector<NavEntry> labels = {
        {Page::Dashboard, QStringLiteral("Dashboard"), AppIcon::Dashboard},
        {Page::Curriculum, QStringLiteral("Curriculum"), AppIcon::Curriculum},
        {Page::Simulator, QStringLiteral("Simulator"), AppIcon::Simulator},
        {Page::StrategyLab, QStringLiteral("Strategy Lab"), AppIcon::StrategyLab},
        {Page::Research, QStringLiteral("Research"), AppIcon::Research},
        {Page::Datasets, QStringLiteral("Datasets"), AppIcon::Datasets},
        {Page::Projects, QStringLiteral("Projects"), AppIcon::Projects},
        {Page::Certificates, QStringLiteral("Certificates"), AppIcon::Certificates},
    };
    for (int row = 0; row < m_nav->count() && row < labels.size(); ++row) {
        QListWidgetItem* item = m_nav->item(row);
        const AppIcon icon = icons.value(item->data(Qt::UserRole).toInt(), AppIcon::Dashboard);
        item->setIcon(IconFactory::icon(icon, muted, 20));
        item->setText(m_sidebarCollapsed ? QString() : labels.at(row).label);
        item->setToolTip(labels.at(row).label);
    }
    for (QPushButton* button : m_sidebar->findChildren<QPushButton*>()) {
        if (button->property("kind").toString() == QLatin1String("sidebarAction")) {
            if (button->text().isEmpty() && !m_sidebarCollapsed) {
                // Text was cleared on collapse; restore by tooltip.
                button->setText(button->toolTip().startsWith(QLatin1String("Toggle assistant"))
                                    ? QStringLiteral("AI Assistant")
                                    : QStringLiteral("Settings"));
            } else if (m_sidebarCollapsed) {
                button->setText(QString());
            }
            button->setIcon(IconFactory::icon(
                button->toolTip().startsWith(QLatin1String("Toggle assistant")) ? AppIcon::Assistant
                                                                                 : AppIcon::Settings,
                muted, 18));
        }
    }
    if (QLabel* name = m_sidebar->findChild<QLabel*>(QStringLiteral("BrandName")))
        name->setVisible(!m_sidebarCollapsed);
    if (QLabel* workspace = m_sidebar->findChild<QLabel*>(QStringLiteral("SidebarWorkspace")))
        workspace->setVisible(!m_sidebarCollapsed);
}

void MainWindow::updateAccount()
{
    if (!m_accountButton)
        return;
    if (m_context.auth->signedIn()) {
        const QString name = m_context.auth->displayName();
        m_accountButton->setText(name.isEmpty() ? QStringLiteral("Account") : name);
        m_accountButton->setToolTip(QStringLiteral("%1\n%2")
                                        .arg(m_context.auth->user().email, m_context.auth->statusText()));
    } else {
        m_accountButton->setText(QStringLiteral("Sign in"));
        m_accountButton->setToolTip(QStringLiteral("Sign in to sync progress, certificates, and research."));
    }
    updateSyncStatus();
}

void MainWindow::updateSyncStatus()
{
    if (!m_syncButton)
        return;
    const QString status = m_context.sync->statusText();
    m_syncButton->setText(status);
    m_syncButton->setToolTip(QStringLiteral("%1\n%2 pending change(s)\nClick to sync.")
                                 .arg(status)
                                 .arg(m_context.sync->pendingChanges()));
    AppIcon icon = AppIcon::Sync;
    if (!m_context.api->online())
        icon = AppIcon::Offline;
    else if (!m_context.auth->signedIn())
        icon = AppIcon::Cloud;
    m_syncButton->setIcon(IconFactory::icon(icon, mutedColor(m_context), 15));
}

void MainWindow::updateOnlineStatus()
{
    if (!m_online)
        return;
    m_online->setText(m_context.api->online() ? QStringLiteral("● Online") : QStringLiteral("● Offline"));
    m_online->setStyleSheet(QStringLiteral("color: %1;")
                                .arg((m_context.api->online() ? Theme::current().positive
                                                              : Theme::current().negative)
                                         .name()));
    updateSyncStatus();
}

int MainWindow::pageIndex(Page page) const
{
    switch (page) {
    case Page::Dashboard: return 0;
    case Page::Curriculum: return 1;
    case Page::Lesson: return 2;
    case Page::Simulator: return 3;
    case Page::StrategyLab: return 4;
    case Page::Research: return 5;
    case Page::Projects: return 6;
    case Page::Datasets: return 7;
    case Page::Certificates: return 8;
    case Page::Newsroom: return 9;
    case Page::AiControlCenter: return 10;
    }
    return 0;
}

QString MainWindow::pageLabel(Page page) const
{
    switch (page) {
    case Page::Dashboard: return QStringLiteral("Dashboard");
    case Page::Curriculum: return QStringLiteral("Curriculum");
    case Page::Lesson: return QStringLiteral("Lesson");
    case Page::Simulator: return QStringLiteral("Simulator");
    case Page::StrategyLab: return QStringLiteral("Strategy Lab");
    case Page::Research: return QStringLiteral("Research");
    case Page::Projects: return QStringLiteral("Projects");
    case Page::Datasets: return QStringLiteral("Datasets");
    case Page::Certificates: return QStringLiteral("Certificates");
    case Page::Newsroom: return QStringLiteral("Newsroom");
    case Page::AiControlCenter: return QStringLiteral("AI control centre");
    }
    return {};
}

void MainWindow::navigate(Page page)
{
    applyNavigation(page, QString(), true);
}

void MainWindow::openLesson(const QString& lessonId)
{
    if (lessonId.isEmpty())
        return;
    const QJsonObject lesson = m_context.courses->lesson(lessonId);
    m_currentCourseId = m_context.courses->courseIdForLesson(lessonId);
    m_currentLessonId = lessonId;
    m_currentLessonTitle = JsonUtil::stringOr(lesson.value(QStringLiteral("title")));
    applyNavigation(Page::Lesson, lessonId, true);
}

void MainWindow::openCourse(const QString& courseId)
{
    applyNavigation(Page::Curriculum, courseId, true);
}

void MainWindow::openExperiment(const QString& experimentId)
{
    applyNavigation(Page::Research, experimentId, true);
}

void MainWindow::openProject(const QString& projectId, const QString& file)
{
    applyNavigation(Page::Projects, projectId, true);
    if (!file.isEmpty() && m_projects)
        m_projects->openProject(projectId, file);
}

void MainWindow::openDataset(const QString& datasetId)
{
    applyNavigation(Page::Datasets, datasetId, true);
}

void MainWindow::applyNavigation(Page page, const QString& id, bool push)
{
    m_applyingNavigation = true;
    if (push) {
        while (m_history.size() > m_historyIndex + 1)
            m_history.removeLast();
        if (m_history.isEmpty() || m_history.last() != qMakePair(page, id)) {
            m_history.append({page, id});
            m_historyIndex = m_history.size() - 1;
        }
    }
    switch (page) {
    case Page::Dashboard:
        m_dashboard->refresh();
        break;
    case Page::Curriculum:
        if (id.isEmpty()) {
            m_currentCourseId.clear();
            m_curriculum->showCatalog();
        } else {
            m_currentCourseId = id;
            m_curriculum->openCourse(id);
        }
        break;
    case Page::Lesson:
        if (!id.isEmpty()) {
            m_currentLessonId = id;
            m_lesson->loadLesson(id);
            const QJsonObject lesson = m_context.courses->lesson(id);
            m_currentLessonTitle = JsonUtil::stringOr(lesson.value(QStringLiteral("title")));
        }
        break;
    case Page::Simulator:
        m_simulator->refresh();
        break;
    case Page::StrategyLab:
        m_strategy->refresh();
        break;
    case Page::Research:
        m_research->refresh();
        if (!id.isEmpty())
            m_research->openExperiment(id);
        break;
    case Page::Projects:
        m_projects->refresh();
        if (!id.isEmpty())
            m_projects->openProject(id);
        break;
    case Page::Datasets:
        m_datasets->refresh();
        if (!id.isEmpty())
            m_datasets->openDataset(id);
        break;
    case Page::Certificates:
        m_certificates->refresh();
        break;
    case Page::Newsroom:
        m_newsroom->refresh();
        break;
    case Page::AiControlCenter:
        m_aiCentre->refresh();
        break;
    }
    m_pages->setCurrentIndex(pageIndex(page));
    int navRow = -1;
    for (int row = 0; row < m_nav->count(); ++row) {
        if (m_nav->item(row)->data(Qt::UserRole).toInt() == static_cast<int>(page)) {
            navRow = row;
            break;
        }
    }
    if (navRow >= 0)
        m_nav->setCurrentRow(navRow);
    else
        m_nav->clearSelection();
    m_applyingNavigation = false;
    updateBreadcrumb();
    updateAssistantContext();
}

void MainWindow::updateBreadcrumb()
{
    if (!m_breadcrumb)
        return;
    const Page page = static_cast<Page>(m_pages->currentIndex());
    QString text = pageLabel(page);
    if ((page == Page::Curriculum || page == Page::Lesson) && !m_currentCourseId.isEmpty()) {
        const QJsonObject course = m_context.courses->course(m_currentCourseId);
        const QString courseTitle = JsonUtil::stringOr(course.value(QStringLiteral("title")), m_currentCourseId);
        text = QStringLiteral("Curriculum  ›  %1").arg(courseTitle);
        if (page == Page::Lesson) {
            text += QStringLiteral("  ›  %1  %2").arg(m_currentLessonId, m_currentLessonTitle);
        }
    }
    m_breadcrumb->setText(text);
}

void MainWindow::goBack()
{
    if (m_historyIndex <= 0)
        return;
    --m_historyIndex;
    const auto entry = m_history.at(m_historyIndex);
    applyNavigation(entry.first, entry.second, false);
}

void MainWindow::goForward()
{
    if (m_historyIndex + 1 >= m_history.size())
        return;
    ++m_historyIndex;
    const auto entry = m_history.at(m_historyIndex);
    applyNavigation(entry.first, entry.second, false);
}

void MainWindow::refreshCurrentPage()
{
    const Page page = static_cast<Page>(m_pages->currentIndex());
    switch (page) {
    case Page::Dashboard: m_dashboard->refresh(); break;
    case Page::Curriculum:
        if (m_currentCourseId.isEmpty())
            m_curriculum->refresh();
        else
            m_curriculum->openCourse(m_currentCourseId);
        break;
    case Page::Simulator: m_simulator->refresh(); m_context.simulator->bootstrap(); break;
    case Page::StrategyLab: m_strategy->refresh(); break;
    case Page::Research: m_research->refresh(); m_context.research->refreshExperiments(); break;
    case Page::Projects: m_projects->refresh(); break;
    case Page::Datasets: m_datasets->refresh(); break;
    case Page::Certificates: m_certificates->refresh(); break;
    case Page::Newsroom: m_newsroom->refresh(); break;
    case Page::AiControlCenter: m_aiCentre->refresh(); break;
    case Page::Lesson:
        if (!m_currentLessonId.isEmpty())
            m_lesson->loadLesson(m_currentLessonId);
        break;
    }
    updateAssistantContext();
}

void MainWindow::refreshAll()
{
    m_dashboard->refresh();
    m_curriculum->refresh();
    m_simulator->refresh();
    m_strategy->refresh();
    m_research->refresh();
    m_projects->refresh();
    m_datasets->refresh();
    m_certificates->refresh();
    m_newsroom->refresh();
    m_aiCentre->refresh();
    updateAccount();
    updateSyncStatus();
    updateOnlineStatus();
}

void MainWindow::openCommandPalette()
{
    QVector<CommandItem> commands = {
        {QStringLiteral("dashboard"), QStringLiteral("Go to Dashboard"), QStringLiteral("Ctrl+1"), QStringLiteral("Navigation")},
        {QStringLiteral("curriculum"), QStringLiteral("Open Curriculum"), QStringLiteral("Ctrl+2"), QStringLiteral("Navigation")},
        {QStringLiteral("simulator"), QStringLiteral("Open Simulator"), QStringLiteral("Ctrl+3"), QStringLiteral("Navigation")},
        {QStringLiteral("strategy"), QStringLiteral("Open Strategy Lab"), QString(), QStringLiteral("Research")},
        {QStringLiteral("research"), QStringLiteral("Open Research Registry"), QStringLiteral("Ctrl+4"), QStringLiteral("Research")},
        {QStringLiteral("projects"), QStringLiteral("Open Projects"), QStringLiteral("Ctrl+5"), QStringLiteral("Workspace")},
        {QStringLiteral("datasets"), QStringLiteral("Open Datasets"), QString(), QStringLiteral("Workspace")},
        {QStringLiteral("certificates"), QStringLiteral("Open Certificates"), QString(), QStringLiteral("Account")},
        {QStringLiteral("assistant"), QStringLiteral("Toggle AI Assistant"), QStringLiteral("Ctrl+Shift+A"), QStringLiteral("AI")},
        {QStringLiteral("search"), QStringLiteral("Search everything"), QStringLiteral("Ctrl+Shift+F"), QStringLiteral("Navigation")},
        {QStringLiteral("sync"), QStringLiteral("Sync workspace"), QString(), QStringLiteral("Account")},
        {QStringLiteral("settings"), QStringLiteral("Open Settings"), QStringLiteral("Ctrl+,"), QStringLiteral("Application")},
        {QStringLiteral("theme"), QStringLiteral("Toggle dark mode"), QString(), QStringLiteral("Application")},
        {QStringLiteral("new-project"), QStringLiteral("New project"), QString(), QStringLiteral("Workspace")},
        {QStringLiteral("new-experiment"), QStringLiteral("New research experiment"), QString(), QStringLiteral("Research")},
        {QStringLiteral("import-dataset"), QStringLiteral("Import dataset"), QString(), QStringLiteral("Workspace")},
        {QStringLiteral("run-backtest"), QStringLiteral("Run current strategy backtest"), QString(), QStringLiteral("Research")},
        {QStringLiteral("simulator-account"), QStringLiteral("Create paper trading account"), QString(), QStringLiteral("Simulator")},
        {QStringLiteral("backup"), QStringLiteral("Back up workspace"), QString(), QStringLiteral("Workspace")},
        {QStringLiteral("doctor"), QStringLiteral("Run Environment Doctor"), QString(), QStringLiteral("Application")},
        {QStringLiteral("signin"), QStringLiteral("Sign in to Quanta"), QString(), QStringLiteral("Account")},
        {QStringLiteral("signout"), QStringLiteral("Sign out"), QString(), QStringLiteral("Account")},
        {QStringLiteral("update"), QStringLiteral("Check for updates"), QString(), QStringLiteral("Application")},
        {QStringLiteral("about"), QStringLiteral("About Quanta Desktop"), QString(), QStringLiteral("Application")},
    };
    CommandPalette palette(commands, this);
    const QPoint center = mapToGlobal(rect().center()) - QPoint(280, 215);
    palette.move(center);
    if (palette.exec() == QDialog::Accepted) {
        const QString command = palette.selectedCommand();
        if (!command.isEmpty())
            executeCommand(command);
    }
}

void MainWindow::openSearch()
{
    GlobalSearchDialog dialog(m_context, this);
    if (dialog.exec() == QDialog::Accepted) {
        const SearchHit hit = dialog.selectedHit();
        if (!hit.type.isEmpty())
            handleSearchHit(hit);
    }
}

void MainWindow::handleSearchHit(const SearchHit& hit)
{
    if (hit.type == QLatin1String("course"))
        openCourse(hit.id);
    else if (hit.type == QLatin1String("lesson"))
        openLesson(hit.id);
    else if (hit.type == QLatin1String("dataset"))
        openDataset(hit.id);
    else if (hit.type == QLatin1String("project"))
        openProject(hit.id);
    else if (hit.type == QLatin1String("research"))
        openExperiment(hit.id);
    else if (hit.type == QLatin1String("local-experiment"))
        navigate(Page::Research);
    else if (hit.type == QLatin1String("certificate"))
        navigate(Page::Certificates);
    else if (hit.type == QLatin1String("symbol")) {
        navigate(Page::Simulator);
        m_simulator->selectSymbol(hit.id);
    }
}

void MainWindow::executeCommand(const QString& id)
{
    if (id == QLatin1String("dashboard")) navigate(Page::Dashboard);
    else if (id == QLatin1String("curriculum")) navigate(Page::Curriculum);
    else if (id == QLatin1String("simulator")) navigate(Page::Simulator);
    else if (id == QLatin1String("strategy")) navigate(Page::StrategyLab);
    else if (id == QLatin1String("research")) navigate(Page::Research);
    else if (id == QLatin1String("projects")) navigate(Page::Projects);
    else if (id == QLatin1String("datasets")) navigate(Page::Datasets);
    else if (id == QLatin1String("certificates")) navigate(Page::Certificates);
    else if (id == QLatin1String("assistant")) toggleAssistant();
    else if (id == QLatin1String("search")) openSearch();
    else if (id == QLatin1String("sync")) m_context.sync->requestSync();
    else if (id == QLatin1String("settings")) showSettings();
    else if (id == QLatin1String("theme")) {
        const Settings::Theme current = m_context.settings->theme();
        const QString next = current == Settings::Theme::Dark ? QStringLiteral("light")
            : current == Settings::Theme::Light ? QStringLiteral("system") : QStringLiteral("dark");
        m_context.settings->setThemeName(next);
        applyTheme();
    } else if (id == QLatin1String("new-project")) {
        navigate(Page::Projects);
        m_projects->newProjectDialog();
    } else if (id == QLatin1String("new-experiment")) {
        navigate(Page::Research);
        m_research->newExperiment();
    } else if (id == QLatin1String("import-dataset")) {
        navigate(Page::Datasets);
        m_datasets->importDatasetDialog();
    } else if (id == QLatin1String("run-backtest")) {
        navigate(Page::StrategyLab);
        m_strategy->runCurrent();
    } else if (id == QLatin1String("simulator-account")) {
        navigate(Page::Simulator);
        m_simulator->newAccount();
    } else if (id == QLatin1String("backup")) backupWorkspace();
    else if (id == QLatin1String("doctor")) showEnvironmentDoctor();
    else if (id == QLatin1String("signin")) emit loginRequested();
    else if (id == QLatin1String("signout")) emit signOutRequested();
    else if (id == QLatin1String("update")) m_context.updates->checkNow();
    else if (id == QLatin1String("about")) showAbout();
}

void MainWindow::toggleAssistant()
{
    showAssistant(!m_assistantDock->isVisible());
}

void MainWindow::showAssistant(bool visible)
{
    m_assistantDock->setVisible(visible);
    m_aiButton->setChecked(visible);
    if (visible) {
        updateAssistantContext();
        m_assistant->setFocus();
    }
}

void MainWindow::updateAssistantContext()
{
    if (!m_assistant)
        return;
    const Page page = static_cast<Page>(m_pages->currentIndex());
    if (page == Page::Lesson && !m_currentLessonId.isEmpty()) {
        const QJsonObject lesson = m_context.courses->lesson(m_currentLessonId);
        m_assistant->setContext(JsonUtil::stringOr(lesson.value(QStringLiteral("courseId"))),
                                m_currentLessonId,
                                JsonUtil::stringOr(lesson.value(QStringLiteral("title"))),
                                JsonUtil::stringOr(lesson.value(QStringLiteral("code"))), QString());
    } else if (page == Page::Projects) {
        const ProjectInfo project =
            m_context.projects->project(m_context.projects->currentProjectId());
        m_assistant->setContext(QString(), QString(), project.name, m_projects->currentCode(),
                                m_projects->currentDiagnosticsText());
    } else {
        m_assistant->setContext(m_currentCourseId, QString(), QString(), QString(), QString());
    }
}

void MainWindow::navigateDeepLink(const DeepLinkTarget& target)
{
    if (!target.valid) {
        showError(QStringLiteral("Quanta link"), target.error);
        return;
    }
    if (target.type == QLatin1String("dashboard")) navigate(Page::Dashboard);
    else if (target.type == QLatin1String("curriculum")) navigate(Page::Curriculum);
    else if (target.type == QLatin1String("course")) openCourse(target.id);
    else if (target.type == QLatin1String("lesson")) openLesson(target.id);
    else if (target.type == QLatin1String("simulator")) navigate(Page::Simulator);
    else if (target.type == QLatin1String("strategy")) navigate(Page::StrategyLab);
    else if (target.type == QLatin1String("research")) {
        if (target.id.isEmpty())
            navigate(Page::Research);
        else
            openExperiment(target.id);
    } else if (target.type == QLatin1String("project")) openProject(target.id);
    else if (target.type == QLatin1String("dataset")) openDataset(target.id);
    else if (target.type == QLatin1String("certificates")) navigate(Page::Certificates);
    else if (target.type == QLatin1String("settings")) showSettings();
    else if (target.type == QLatin1String("assistant")) showAssistant(true);
}

void MainWindow::showSettings(const QString& section)
{
    SettingsDialog dialog(m_context, this);
    if (!section.isEmpty())
        dialog.selectPage(section);
    connect(&dialog, &SettingsDialog::accountRequested, this, [this]() { emit loginRequested(); });
    connect(&dialog, &SettingsDialog::signOutRequested, this, [this]() { emit signOutRequested(); });
    connect(&dialog, &SettingsDialog::workspaceChangeRequested, this, [this](const QString& path) {
        emit workspaceChangeRequested(path);
    });
    connect(&dialog, &SettingsDialog::themeChanged, this, &MainWindow::applyTheme);
    if (dialog.exec() == QDialog::Accepted) {
        applyTheme();
        updateAccount();
        refreshAll();
        emit settingsApplied();
        statusBar()->showMessage(QStringLiteral("Settings saved."), 4000);
    }
}

bool MainWindow::restoreRecovery(const RecoveryItem& item)
{
    if (!m_projects)
        return false;
    if (m_projects->restoreRecovery(item)) {
        navigate(Page::Projects);
        return true;
    }
    return false;
}

void MainWindow::showToast(const QString& title, const QString& body, const QString& actionId)
{
    if (!m_toast)
        return;
    m_toastAction = actionId;
    m_toastTitle->setText(title);
    m_toastBody->setText(body);
    m_toast->adjustSize();
    m_toast->setFixedWidth(qMin(360, width() - 60));
    m_toast->adjustSize();
    updateToastPosition();
    m_toast->show();
    m_toast->raise();
    m_toastTimer->start();
}

void MainWindow::updateToastPosition()
{
    if (!m_toast || !m_central)
        return;
    m_toast->move(m_central->width() - m_toast->width() - 22,
                  m_central->height() - m_toast->height() - 28);
}

void MainWindow::showError(const QString& title, const QString& message, const QString& details,
                           bool networkError)
{
    ErrorDialog dialog(title, message, details, networkError, this);
    dialog.exec();
    if (dialog.action() == ErrorDialog::Action::Settings)
        showSettings(QStringLiteral("API"));
    else if (dialog.action() == ErrorDialog::Action::Retry)
        refreshCurrentPage();
}

void MainWindow::showEnvironmentDoctor()
{
    EnvironmentDoctorDialog dialog(m_context, this);
    dialog.exec();
}

void MainWindow::showAbout()
{
    QMessageBox::about(
        this, QStringLiteral("About Quanta Desktop"),
        QStringLiteral("<h3>Quanta Desktop %1</h3>"
                       "<p>A native quantitative learning and research workspace built with C++20 and Qt %2.</p>"
                       "<p>The same Quanta account and curriculum are shared with the web platform. "
                       "Local execution runs in isolated processes; credentials use the OS secure store.</p>"
                       "<p>Trading engine: %3</p>")
            .arg(QStringLiteral(QUANTA_DESKTOP_VERSION), QString::fromLatin1(qVersion()),
                 TradingEngineService::version()));
}

void MainWindow::openSimulatorWindow()
{
    auto* window = new QMainWindow(this, Qt::Window);
    window->setAttribute(Qt::WA_DeleteOnClose);
    window->setWindowTitle(QStringLiteral("Quanta Simulator"));
    window->setWindowIcon(IconFactory::appIcon());
    window->setCentralWidget(new SimulatorPage(m_context));
    window->resize(1180, 780);
    window->show();
}

void MainWindow::openAssistantWindow()
{
    auto* window = new QMainWindow(this, Qt::Window);
    window->setAttribute(Qt::WA_DeleteOnClose);
    window->setWindowTitle(QStringLiteral("Quanta Assistant"));
    window->setWindowIcon(IconFactory::appIcon());
    auto* panel = new AssistantPanel(m_context);
    panel->setContext(m_currentCourseId, m_currentLessonId, m_currentLessonTitle,
                      m_projects ? m_projects->currentCode() : QString(),
                      m_projects ? m_projects->currentDiagnosticsText() : QString());
    window->setCentralWidget(panel);
    window->resize(420, 700);
    window->show();
}

void MainWindow::backupWorkspace()
{
    QString error;
    const QString path = m_context.workspace->backup(&error);
    if (path.isEmpty()) {
        showError(QStringLiteral("Backup failed"), error);
        return;
    }
    showToast(QStringLiteral("Workspace backed up"), path, QStringLiteral("projects"));
}

void MainWindow::resizeEvent(QResizeEvent* event)
{
    QMainWindow::resizeEvent(event);
    updateToastPosition();
}

void MainWindow::closeEvent(QCloseEvent* event)
{
    m_context.settings->setWindowGeometry(saveGeometry());
    m_context.settings->setWindowState(saveState());
    m_context.settings->setSidebarCollapsed(m_sidebarCollapsed);
    m_context.workspace->saveNow();
    QMainWindow::closeEvent(event);
}

} // namespace quanta::desktop