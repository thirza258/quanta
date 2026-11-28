#include "app/AppController.h"

#include "api/ApiClient.h"
#include "app/Paths.h"
#include "assistant/AssistantService.h"
#include "auth/AuthManager.h"
#include "certificates/CertificateService.h"
#include "courses/CourseService.h"
#include "datasets/DatasetManager.h"
#include "execution/ExecutionManager.h"
#include "notifications/NotificationCenter.h"
#include "projects/ProjectManager.h"
#include "research/ResearchService.h"
#include "settings/Settings.h"
#include "simulator/SimulatorService.h"
#include "system/CrashRecovery.h"
#include "system/DeepLink.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "system/UpdateChecker.h"
#include "ui/Dialogs.h"
#include "ui/MainWindow.h"
#include "workspace/OfflineStore.h"
#include "workspace/SyncManager.h"
#include "workspace/WorkspaceManager.h"

#include <QApplication>
#include <QDir>
#include <QDesktopServices>
#include <QFileInfo>
#include <QMessageBox>
#include <QTextBrowser>
#include <QUrl>
#include <QVBoxLayout>
#include <QDialog>
#include <QPushButton>
#include <QTimer>

namespace quanta::desktop {

AppController::AppController(const AppContext& context, QObject* parent)
    : QObject(parent)
    , m_context(context)
{
}

AppController::~AppController()
{
    delete m_window;
}

void AppController::start(const QStringList& arguments)
{
    if (m_started)
        return;
    m_started = true;

    m_window = new MainWindow(m_context);
    connectSignals();
    applyFirstRun();
    initializeServices();
    m_window->show();
    m_context.auth->restoreSession();
    m_context.sync->start();

    if (m_context.settings->updateCheckEnabled())
        QTimer::singleShot(9000, this, &AppController::checkForUpdates);

    QTimer::singleShot(600, this, &AppController::checkRecovery);
    handleArguments(arguments);
    Logger::info(QStringLiteral("app"), QStringLiteral("Quanta Desktop started."));
}

void AppController::shutdown()
{
    if (m_context.workspace)
        m_context.workspace->saveNow();
    if (m_context.sync)
        m_context.sync->stop();
    if (m_context.execution)
        m_context.execution->cancelAll();
}

void AppController::connectSignals()
{
    connect(m_window, &MainWindow::loginRequested, this, &AppController::showLogin);
    connect(m_window, &MainWindow::signOutRequested, this, [this]() {
        m_context.auth->logout();
    });
    connect(m_window, &MainWindow::workspaceChangeRequested, this, &AppController::changeWorkspace);
    connect(m_window, &MainWindow::settingsApplied, this, [this]() {
        m_context.courses->refresh();
        m_context.research->refreshExperiments();
        m_context.certificates->refresh();
    });

    connect(m_context.auth, &AuthManager::authenticated, this, [this](const UserProfile&) {
        m_context.simulator->bootstrap();
        m_context.certificates->refresh();
        m_context.research->refreshExperiments();
        m_context.sync->requestSync();
        m_window->refreshAll();
    });
    connect(m_context.auth, &AuthManager::signedOut, this, [this]() {
        m_context.simulator->bootstrap();
        m_context.certificates->refresh();
        m_context.research->refreshExperiments();
        m_window->refreshAll();
    });
    connect(m_context.auth, &AuthManager::errorOccurred, this, [this](const QString& message) {
        if (!message.isEmpty())
            m_window->showToast(QStringLiteral("Account"), message);
    });

    connect(m_context.datasets, &DatasetManager::importFinished, this,
            [this](const QString&, bool success, const QString& error) {
                m_context.notifications->notify(
                    success ? QStringLiteral("Dataset imported") : QStringLiteral("Dataset import failed"),
                    success ? QStringLiteral("The dataset is validated and available in the workspace.") : error,
                    QStringLiteral("dataset-import"), true);
            });
    connect(m_context.updates, &UpdateChecker::updateAvailable, this,
            [this](const QString& version, const QString& url, const QString& notes) {
                QMessageBox box(m_window);
                box.setWindowTitle(QStringLiteral("Quanta Desktop update"));
                box.setText(QStringLiteral("Quanta Desktop %1 is available.").arg(version));
                box.setInformativeText(notes.left(1500));
                auto* download = box.addButton(QStringLiteral("Open release page"), QMessageBox::AcceptRole);
                box.addButton(QStringLiteral("Later"), QMessageBox::RejectRole);
                box.exec();
                if (box.clickedButton() == download)
                    QDesktopServices::openUrl(QUrl(url));
            });
    connect(m_context.updates, &UpdateChecker::updateAvailable, this,
            [this](const QString& version) {
                m_window->showToast(QStringLiteral("Update available"),
                                    QStringLiteral("Quanta Desktop %1 is available.").arg(version),
                                    QStringLiteral("update"));
            });

    connect(m_context.workspace, &WorkspaceManager::workspaceChanged, this, [this]() {
        m_context.recovery->setWorkspaceRoot(m_context.workspace->root());
    });
}

void AppController::applyFirstRun()
{
    if (m_context.settings->onboarded())
        return;
    FirstRunWizard wizard(m_context);
    if (wizard.exec() != QDialog::Accepted)
        return;
    m_context.settings->setServerUrl(wizard.serverUrl());
    m_context.api->setBaseUrl(wizard.serverUrl());
    m_context.settings->setSandboxModeName(wizard.sandboxMode());
    const QString workspace = wizard.workspacePath();
    if (QDir(m_context.workspace->root()).absolutePath() != workspace)
        changeWorkspace(workspace);
    m_context.settings->setOnboarded(true);
    DeepLink::registerUrlScheme();
    DeepLink::registerFileAssociations();
}

void AppController::initializeServices()
{
    m_context.courses->initialize();
    m_context.research->initialize();
    m_context.datasets->refresh();
    m_context.projects->refresh();
    m_context.certificates->refresh();
    m_context.simulator->bootstrap();
    m_context.assistant->refreshStatus();
    m_context.recovery->setWorkspaceRoot(m_context.workspace->root());
    if (!m_context.offline->isOpen())
        m_window->showToast(QStringLiteral("Offline cache unavailable"),
                            QStringLiteral("Qt's SQLite driver could not be opened. Lessons and progress will "
                                           "still work, but the offline catalog is unavailable."));
}

void AppController::showLogin()
{
    LoginDialog dialog(m_context, m_window);
    if (dialog.exec() == QDialog::Accepted && m_context.auth->signedIn()) {
        m_context.sync->requestSync();
        m_window->refreshAll();
    }
}

void AppController::changeWorkspace(const QString& path)
{
    if (path.trimmed().isEmpty())
        return;
    if (QDir(m_context.workspace->root()).absolutePath() == QDir(path).absolutePath())
        return;
    m_context.workspace->saveNow();
    QString error;
    if (!m_context.workspace->openWorkspace(path, true, &error)) {
        m_window->showError(QStringLiteral("Change workspace"), error);
        return;
    }
    m_context.settings->setWorkspacePath(m_context.workspace->root());
    QString cacheError;
    if (!m_context.offline->open(m_context.workspace->root(), &cacheError)) {
        m_window->showToast(QStringLiteral("Offline cache"), cacheError);
    }
    m_context.recovery->setWorkspaceRoot(m_context.workspace->root());
    initializeServices();
    m_window->refreshAll();
    m_context.sync->requestSync();
    m_window->showToast(QStringLiteral("Workspace changed"),
                        Paths::displayPath(m_context.workspace->root()));
    Logger::info(QStringLiteral("app"), QStringLiteral("Workspace changed."),
                 {{QStringLiteral("workspace"), m_context.workspace->id()}});
}

void AppController::handleArguments(const QStringList& arguments)
{
    if (!m_window)
        return;
    QStringList args = arguments;
    if (!args.isEmpty() && args.first().endsWith(QLatin1String("QuantaDesktop"), Qt::CaseInsensitive))
        args.removeFirst();
    for (const QString& argument : args) {
        if (argument.trimmed().isEmpty() || argument.startsWith(QLatin1Char('-')))
            continue;
        if (DeepLinkTarget::isQuantaUrl(argument)) {
            const DeepLinkTarget target = DeepLinkTarget::parse(argument);
            m_window->navigateDeepLink(target);
            continue;
        }
        const QFileInfo info(argument);
        if (info.exists() && !DeepLink::fileType(argument).isEmpty()) {
            openQuantaFile(info.absoluteFilePath());
        }
    }
}

void AppController::openQuantaFile(const QString& path)
{
    QString error;
    if (!DeepLink::validateFileType(path, &error)) {
        m_window->showError(QStringLiteral("Open Quanta file"), error);
        return;
    }
    const QString type = DeepLink::fileType(path);
    if (type == QLatin1String("project")) {
        if (!m_context.projects->openProjectFile(path, &error)) {
            m_window->showError(QStringLiteral("Open project"), error);
            return;
        }
        m_window->refreshAll();
        m_window->openProject(m_context.projects->currentProjectId());
        return;
    }
    if (type == QLatin1String("dataset")) {
        m_window->openDataset(QString());
        m_window->showToast(QStringLiteral("Dataset file"),
                            QStringLiteral("Use Datasets → Import dataset to add this file to the workspace."));
        return;
    }
    if (type == QLatin1String("experiment") || type == QLatin1String("strategy")) {
        m_window->navigateDeepLink(DeepLinkTarget::parse(QStringLiteral("quanta://strategy")));
        m_window->showToast(QStringLiteral("Research file"),
                            QStringLiteral("The descriptor was validated. Recreate the experiment in the "
                                           "research registry for server provenance."));
        return;
    }
    if (type == QLatin1String("report")) {
        QFile file(path);
        if (!file.open(QIODevice::ReadOnly)) {
            m_window->showError(QStringLiteral("Open report"),
                                QStringLiteral("Unable to read the report file."));
            return;
        }
        QDialog dialog(m_window);
        dialog.setWindowTitle(QStringLiteral("Quanta report"));
        dialog.resize(760, 600);
        auto* layout = new QVBoxLayout(&dialog);
        auto* viewer = new QTextBrowser(&dialog);
        viewer->setMarkdown(QString::fromUtf8(file.readAll()));
        layout->addWidget(viewer);
        auto* close = new QPushButton(QStringLiteral("Close"), &dialog);
        close->setObjectName(QStringLiteral("Primary"));
        connect(close, &QPushButton::clicked, &dialog, &QDialog::accept);
        layout->addWidget(close, 0, Qt::AlignRight);
        dialog.exec();
    }
}

void AppController::checkRecovery()
{
    const QVector<RecoveryItem> items = m_context.recovery->items();
    if (items.isEmpty())
        return;
    RecoveryDialog dialog(items, m_window);
    if (dialog.exec() == QDialog::Accepted && dialog.restoreRequested()) {
        int restored = 0;
        for (const RecoveryItem& item : items) {
            if (m_window->restoreRecovery(item))
                ++restored;
        }
        if (restored > 0)
            m_window->showToast(QStringLiteral("Work restored"),
                                QStringLiteral("%1 recovered draft(s) were restored.").arg(restored));
    }
    m_context.recovery->clearAll();
}

void AppController::checkForUpdates()
{
    m_context.updates->checkNow();
}

} // namespace quanta::desktop