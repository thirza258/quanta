#include "ui/SettingsDialog.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "app/Paths.h"
#include "assistant/AssistantService.h"
#include "auth/AuthManager.h"
#include "courses/CourseService.h"
#include "execution/ExecutionManager.h"
#include "projects/CompilerDetector.h"
#include "settings/Settings.h"
#include "simulator/TradingEngineService.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "system/UpdateChecker.h"
#include "ui/IconFactory.h"
#include "ui/Widgets.h"
#include "workspace/OfflineStore.h"
#include "workspace/WorkspaceManager.h"

#include <QCheckBox>
#include <QComboBox>
#include <QDesktopServices>
#include <QDialogButtonBox>
#include <QDir>
#include <QFileDialog>
#include <QFileInfo>
#include <QFormLayout>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMessageBox>
#include <QPointer>
#include <QPushButton>
#include <QScrollArea>
#include <QSpinBox>
#include <QDoubleSpinBox>
#include <QStackedWidget>
#include <QUrl>
#include <QVBoxLayout>

namespace quanta::desktop {

SettingsDialog::SettingsDialog(const AppContext& context, QWidget* parent)
    : QDialog(parent)
    , m_context(context)
{
    setWindowTitle(QStringLiteral("Settings"));
    setMinimumSize(860, 620);
    auto* layout = new QHBoxLayout(this);
    layout->setContentsMargins(0, 0, 0, 0);
    layout->setSpacing(0);
    m_categories = new QListWidget();
    m_categories->setObjectName(QStringLiteral("NavList"));
    m_categories->setFixedWidth(200);
    m_categories->setStyleSheet(QStringLiteral("QListWidget#NavList { border-right: 1px solid palette(mid); }"));
    layout->addWidget(m_categories);
    auto* right = new QWidget();
    auto* rightLayout = new QVBoxLayout(right);
    rightLayout->setContentsMargins(18, 14, 18, 14);
    m_pages = new QStackedWidget();
    rightLayout->addWidget(m_pages, 1);
    auto* footer = new QHBoxLayout();
    auto* version = Ui::muted(QStringLiteral("Quanta Desktop %1").arg(QStringLiteral(QUANTA_DESKTOP_VERSION)));
    footer->addWidget(version);
    footer->addStretch();
    auto* cancel = Ui::button(QStringLiteral("Cancel"));
    auto* save = Ui::button(QStringLiteral("Save settings"), QStringLiteral("Primary"));
    footer->addWidget(cancel);
    footer->addWidget(save);
    rightLayout->addLayout(footer);
    layout->addWidget(right, 1);
    connect(cancel, &QPushButton::clicked, this, &QDialog::reject);
    connect(save, &QPushButton::clicked, this, &SettingsDialog::apply);
    connect(m_categories, &QListWidget::currentRowChanged, m_pages, &QStackedWidget::setCurrentIndex);

    buildGeneral();
    buildAccount();
    buildApi();
    buildAi();
    buildExecution();
    buildTrading();
    buildStorage();
    buildNotifications();
    buildAbout();
    m_categories->setCurrentRow(0);
}

void SettingsDialog::selectPage(const QString& title)
{
    for (int row = 0; row < m_categories->count(); ++row) {
        if (m_categories->item(row)->text().compare(title, Qt::CaseInsensitive) == 0) {
            m_categories->setCurrentRow(row);
            return;
        }
    }
}

void SettingsDialog::addPage(const QString& title, QWidget* page)
{
    auto* scroll = new QScrollArea();
    scroll->setWidgetResizable(true);
    scroll->setFrameShape(QFrame::NoFrame);
    scroll->setWidget(page);
    m_pages->addWidget(scroll);
    m_categories->addItem(title);
}

void SettingsDialog::buildGeneral()
{
    auto* page = new QWidget();
    auto* layout = new QVBoxLayout(page);
    layout->setContentsMargins(0, 0, 12, 0);
    layout->addWidget(Ui::label(QStringLiteral("General"), QStringLiteral("h2")));
    layout->addWidget(Ui::muted(QStringLiteral("Appearance, language, and the local workspace.")));
    auto* form = new QFormLayout();
    form->setSpacing(10);
    m_theme = new QComboBox();
    m_theme->addItem(QStringLiteral("System"), QStringLiteral("system"));
    m_theme->addItem(QStringLiteral("Light"), QStringLiteral("light"));
    m_theme->addItem(QStringLiteral("Dark"), QStringLiteral("dark"));
    m_theme->setCurrentIndex(m_theme->findData(m_context.settings->themeName()));
    m_language = new QComboBox();
    m_language->addItem(QStringLiteral("System language"), QStringLiteral("system"));
    m_language->addItem(QStringLiteral("English"), QStringLiteral("en"));
    m_language->addItem(QStringLiteral("Bahasa Indonesia"), QStringLiteral("id"));
    m_language->addItem(QStringLiteral("日本語"), QStringLiteral("ja"));
    m_language->setCurrentIndex(qMax(0, m_language->findData(m_context.settings->language())));
    form->addRow(QStringLiteral("Theme"), m_theme);
    form->addRow(QStringLiteral("Language"), m_language);
    m_workspace = new QLineEdit(Paths::displayPath(m_context.settings->workspacePath()));
    auto* browse = Ui::button(QStringLiteral("Choose…"));
    connect(browse, &QPushButton::clicked, this, &SettingsDialog::chooseWorkspace);
    auto* workspaceRow = new QHBoxLayout();
    workspaceRow->addWidget(m_workspace, 1);
    workspaceRow->addWidget(browse);
    form->addRow(QStringLiteral("Workspace"), workspaceRow);
    layout->addLayout(form);
    auto* note = Ui::muted(QStringLiteral("Switching workspaces reloads the offline cache and research library. "
                                          "No files are deleted."));
    note->setWordWrap(true);
    layout->addWidget(note);
    layout->addStretch();
    addPage(QStringLiteral("General"), page);
}

void SettingsDialog::buildAccount()
{
    auto* page = new QWidget();
    auto* layout = new QVBoxLayout(page);
    layout->setContentsMargins(0, 0, 12, 0);
    layout->addWidget(Ui::label(QStringLiteral("Account"), QStringLiteral("h2")));
    layout->addWidget(Ui::muted(QStringLiteral("The same account works on the web and desktop platforms.")));
    m_accountLabel = Ui::label(QString(), QStringLiteral("h3"));
    m_syncLabel = Ui::muted(QString());
    layout->addWidget(m_accountLabel);
    layout->addWidget(m_syncLabel);
    auto* signIn = Ui::button(QStringLiteral("Sign in"), QStringLiteral("Primary"));
    auto* signOut = Ui::button(QStringLiteral("Sign out"));
    auto* guest = Ui::button(QStringLiteral("Continue as guest"), QStringLiteral("Ghost"));
    connect(signIn, &QPushButton::clicked, this, [this]() {
        emit accountRequested();
        accept();
    });
    connect(signOut, &QPushButton::clicked, this, [this]() {
        if (QMessageBox::question(this, QStringLiteral("Sign out"),
                                  QStringLiteral("Sign out? Local work remains on this device."))
            == QMessageBox::Yes)
            emit signOutRequested();
    });
    connect(guest, &QPushButton::clicked, this, [this]() {
        m_context.auth->enterGuestMode();
        accept();
    });
    auto* buttons = new QHBoxLayout();
    buttons->addWidget(signIn);
    buttons->addWidget(signOut);
    buttons->addWidget(guest);
    buttons->addStretch();
    layout->addLayout(buttons);
    auto refreshAccount = [this]() {
        if (m_context.auth->signedIn()) {
            m_accountLabel->setText(QStringLiteral("%1\n%2")
                                        .arg(m_context.auth->displayName(), m_context.auth->user().email));
            m_syncLabel->setText(QStringLiteral("Session: %1").arg(m_context.auth->statusText()));
        } else {
            m_accountLabel->setText(QStringLiteral("Guest mode"));
            m_syncLabel->setText(QStringLiteral("Progress and local research are saved on this device. "
                                                "Sign in to synchronize with the web platform."));
        }
    };
    refreshAccount();
    connect(m_context.auth, &AuthManager::changed, this, refreshAccount);
    auto* privacyCard = new Card(nullptr, QStringLiteral("Credential storage"));
    privacyCard->body()->addWidget(Ui::muted(QStringLiteral(
        "Session credentials are stored using the operating system secure store. Passwords are never saved "
        "in files, SQLite databases, or logs. If the OS keyring is unavailable, the session lives only in memory.")));
    layout->addWidget(privacyCard);
    layout->addStretch();
    addPage(QStringLiteral("Account"), page);
}

void SettingsDialog::buildApi()
{
    auto* page = new QWidget();
    auto* layout = new QVBoxLayout(page);
    layout->setContentsMargins(0, 0, 12, 0);
    layout->addWidget(Ui::label(QStringLiteral("API"), QStringLiteral("h2")));
    layout->addWidget(Ui::muted(QStringLiteral("The backend remains the source of truth for accounts, grading, "
                                               "certificates, and cloud workspace state.")));
    auto* form = new QFormLayout();
    form->setSpacing(10);
    m_server = new QLineEdit(m_context.settings->serverUrl());
    m_testButton = Ui::button(QStringLiteral("Test connection"));
    connect(m_testButton, &QPushButton::clicked, this, &SettingsDialog::testConnection);
    auto* serverRow = new QHBoxLayout();
    serverRow->addWidget(m_server, 1);
    serverRow->addWidget(m_testButton);
    form->addRow(QStringLiteral("Server URL"), serverRow);
    m_timeout = new QSpinBox();
    m_timeout->setRange(3, 120);
    m_timeout->setSuffix(QStringLiteral(" s"));
    m_timeout->setValue(m_context.settings->apiTimeoutMs() / 1000);
    form->addRow(QStringLiteral("Request timeout"), m_timeout);
    layout->addLayout(form);
    m_connectionStatus = Ui::muted(QStringLiteral("HTTPS is required. Plain HTTP is allowed only for "
                                                   "localhost development."));
    m_connectionStatus->setWordWrap(true);
    layout->addWidget(m_connectionStatus);
    m_apiVersion = Ui::muted(QStringLiteral("Detected API: %1 · %2")
                                 .arg(m_context.api->apiVersion(),
                                      m_context.api->apiCompatible() ? QStringLiteral("compatible")
                                                                     : QStringLiteral("incompatible")));
    layout->addWidget(m_apiVersion);
    layout->addStretch();
    addPage(QStringLiteral("API"), page);
}

void SettingsDialog::buildAi()
{
    auto* page = new QWidget();
    auto* layout = new QVBoxLayout(page);
    layout->setContentsMargins(0, 0, 12, 0);
    layout->addWidget(Ui::label(QStringLiteral("AI Assistant"), QStringLiteral("h2")));
    layout->addWidget(Ui::muted(QStringLiteral("The assistant is a cloud request. Only the context you approve "
                                               "is sent.")));
    m_aiStatus = Ui::muted(QStringLiteral("Provider: %1").arg(m_context.assistant->providerName()));
    m_aiStatus->setWordWrap(true);
    layout->addWidget(m_aiStatus);
    auto* card = new Card(nullptr, QStringLiteral("Context sent with a question"));
    m_aiLesson = new QCheckBox(QStringLiteral("Current lesson and course identifier"), card);
    m_aiEditor = new QCheckBox(QStringLiteral("Current editor code"), card);
    m_aiErrors = new QCheckBox(QStringLiteral("Compiler diagnostics"), card);
    m_aiLesson->setChecked(m_context.settings->aiContextLesson());
    m_aiEditor->setChecked(m_context.settings->aiContextEditor());
    m_aiErrors->setChecked(m_context.settings->aiContextErrors());
    card->body()->addWidget(m_aiLesson);
    card->body()->addWidget(m_aiEditor);
    card->body()->addWidget(m_aiErrors);
    auto* files = new QCheckBox(QStringLiteral("Workspace files (requires explicit selection per request)"), card);
    files->setEnabled(false);
    files->setToolTip(QStringLiteral("File attachments are not enabled in this release; the assistant never "
                                     "reads workspace files automatically."));
    card->body()->addWidget(files);
    layout->addWidget(card);
    auto* privacy = new Card(nullptr, QStringLiteral("Privacy"));
    privacy->body()->addWidget(Ui::muted(QStringLiteral(
        "AI requests go to the configured Quanta server, which may forward them to its configured provider. "
        "Credentials, cookies, datasets, and files are never attached automatically. Offline use is not supported.")));
    layout->addWidget(privacy);
    layout->addStretch();
    addPage(QStringLiteral("AI"), page);
}

void SettingsDialog::buildExecution()
{
    auto* page = new QWidget();
    auto* layout = new QVBoxLayout(page);
    layout->setContentsMargins(0, 0, 12, 0);
    layout->addWidget(Ui::label(QStringLiteral("Execution"), QStringLiteral("h2")));
    layout->addWidget(Ui::muted(QStringLiteral("User code runs in a separate process with time and memory limits. "
                                               "The main Quanta process never evaluates student code.")));
    auto* form = new QFormLayout();
    form->setSpacing(10);
    m_python = new QLineEdit(m_context.settings->pythonPath());
    m_python->setPlaceholderText(m_context.execution->pythonPath().isEmpty()
                                     ? QStringLiteral("Python not detected")
                                     : m_context.execution->pythonPath());
    auto* pythonBrowse = Ui::button(QStringLiteral("Browse…"));
    connect(pythonBrowse, &QPushButton::clicked, this, &SettingsDialog::choosePython);
    auto* pythonRow = new QHBoxLayout();
    pythonRow->addWidget(m_python, 1);
    pythonRow->addWidget(pythonBrowse);
    form->addRow(QStringLiteral("Python runtime"), pythonRow);
    m_cCompiler = new QLineEdit(m_context.settings->cCompilerPath());
    m_cCompiler->setPlaceholderText(QStringLiteral("Auto-detect"));
    auto* cBrowse = Ui::button(QStringLiteral("Browse…"));
    connect(cBrowse, &QPushButton::clicked, this, &SettingsDialog::chooseCCompiler);
    auto* cRow = new QHBoxLayout();
    cRow->addWidget(m_cCompiler, 1);
    cRow->addWidget(cBrowse);
    form->addRow(QStringLiteral("C compiler"), cRow);
    m_cppCompiler = new QLineEdit(m_context.settings->cppCompilerPath());
    m_cppCompiler->setPlaceholderText(QStringLiteral("Auto-detect"));
    auto* cppBrowse = Ui::button(QStringLiteral("Browse…"));
    connect(cppBrowse, &QPushButton::clicked, this, &SettingsDialog::chooseCppCompiler);
    auto* cppRow = new QHBoxLayout();
    cppRow->addWidget(m_cppCompiler, 1);
    cppRow->addWidget(cppBrowse);
    form->addRow(QStringLiteral("C++ compiler"), cppRow);
    m_sandbox = new QComboBox();
    m_sandbox->addItem(QStringLiteral("Restricted process (recommended)"), QStringLiteral("restricted"));
    m_sandbox->addItem(QStringLiteral("Native process (less isolation)"), QStringLiteral("native"));
    m_sandbox->setCurrentIndex(m_sandbox->findData(m_context.settings->sandboxModeName()));
    form->addRow(QStringLiteral("Sandbox mode"), m_sandbox);
    m_executionTimeout = new QSpinBox();
    m_executionTimeout->setRange(1, 600);
    m_executionTimeout->setSuffix(QStringLiteral(" s"));
    m_executionTimeout->setValue(m_context.settings->executionTimeoutMs() / 1000);
    form->addRow(QStringLiteral("Timeout"), m_executionTimeout);
    m_memoryLimit = new QSpinBox();
    m_memoryLimit->setRange(64, 16384);
    m_memoryLimit->setSuffix(QStringLiteral(" MB"));
    m_memoryLimit->setValue(m_context.settings->memoryLimitMb());
    form->addRow(QStringLiteral("Memory limit"), m_memoryLimit);
    layout->addLayout(form);
    m_detectedCompilers = Ui::muted(QStringLiteral("Detecting compilers…"));
    m_detectedCompilers->setWordWrap(true);
    layout->addWidget(m_detectedCompilers);
    auto* refresh = Ui::button(QStringLiteral("Detect compilers again"), QStringLiteral("Ghost"));
    connect(refresh, &QPushButton::clicked, this, &SettingsDialog::refreshDetectedCompilers);
    layout->addWidget(refresh, 0, Qt::AlignLeft);
    auto* engine = new Card(nullptr, QStringLiteral("Trading engine"));
    engine->body()->addWidget(Ui::muted(QStringLiteral("%1 · %2")
                                           .arg(TradingEngineService::version(),
                                                TradingEngineService::available()
                                                    ? QStringLiteral("linked into the desktop")
                                                    : QStringLiteral("server simulator only"))));
    layout->addWidget(engine);
    layout->addStretch();
    refreshDetectedCompilers();
    addPage(QStringLiteral("Execution"), page);
}

void SettingsDialog::buildTrading()
{
    auto* page = new QWidget();
    auto* layout = new QVBoxLayout(page);
    layout->setContentsMargins(0, 0, 12, 0);
    layout->addWidget(Ui::label(QStringLiteral("Trading"), QStringLiteral("h2")));
    auto* form = new QFormLayout();
    m_commission = new QDoubleSpinBox();
    m_commission->setRange(0.0, 100.0);
    m_commission->setDecimals(2);
    m_commission->setValue(m_context.settings->defaultCommission());
    form->addRow(QStringLiteral("Default commission"), m_commission);
    m_interval = new QComboBox();
    m_interval->addItems({QStringLiteral("1m"), QStringLiteral("5m"), QStringLiteral("15m"),
                          QStringLiteral("1h"), QStringLiteral("1D")});
    m_interval->setCurrentText(m_context.settings->defaultInterval());
    form->addRow(QStringLiteral("Default chart interval"), m_interval);
    layout->addLayout(form);
    auto* note = new Card(nullptr, QStringLiteral("Order handling"));
    note->body()->addWidget(Ui::muted(QStringLiteral(
        "Live paper orders and account state are computed by the Quanta server using the same C++17 engine. "
        "The desktop never implements a second execution engine. Offline chart data is generated locally by "
        "that engine for research only; order entry requires the server.")));
    layout->addWidget(note);
    layout->addStretch();
    addPage(QStringLiteral("Trading"), page);
}

void SettingsDialog::buildStorage()
{
    auto* page = new QWidget();
    auto* layout = new QVBoxLayout(page);
    layout->setContentsMargins(0, 0, 12, 0);
    layout->addWidget(Ui::label(QStringLiteral("Storage"), QStringLiteral("h2")));
    auto* form = new QFormLayout();
    form->addRow(QStringLiteral("Workspace"), Ui::muted(Paths::displayPath(m_context.workspace->root())));
    form->addRow(QStringLiteral("Offline cache"), Ui::muted(Paths::displayPath(m_context.offline->databasePath())));
    form->addRow(QStringLiteral("Datasets"), Ui::muted(Paths::displayPath(Paths::datasetsDir(m_context.workspace->root()))));
    form->addRow(QStringLiteral("Logs"), Ui::muted(Paths::displayPath(Logger::logDirectory())));
    layout->addLayout(form);
    auto* buttons = new QHBoxLayout();
    auto* openWorkspace = Ui::button(QStringLiteral("Open workspace"));
    auto* openLogs = Ui::button(QStringLiteral("Open logs"));
    auto* backup = Ui::button(QStringLiteral("Back up workspace"));
    connect(openWorkspace, &QPushButton::clicked, this, [this]() {
        QDesktopServices::openUrl(QUrl::fromLocalFile(m_context.workspace->root()));
    });
    connect(openLogs, &QPushButton::clicked, this, [this]() {
        QDesktopServices::openUrl(QUrl::fromLocalFile(Logger::logDirectory()));
    });
    connect(backup, &QPushButton::clicked, this, [this]() {
        QString error;
        const QString path = m_context.workspace->backup(&error);
        if (path.isEmpty())
            QMessageBox::warning(this, QStringLiteral("Backup"), error);
        else
            QMessageBox::information(this, QStringLiteral("Backup"), QStringLiteral("Saved %1").arg(path));
    });
    buttons->addWidget(openWorkspace);
    buttons->addWidget(openLogs);
    buttons->addWidget(backup);
    buttons->addStretch();
    layout->addLayout(buttons);
    layout->addStretch();
    addPage(QStringLiteral("Storage"), page);
}

void SettingsDialog::buildNotifications()
{
    auto* page = new QWidget();
    auto* layout = new QVBoxLayout(page);
    layout->setContentsMargins(0, 0, 12, 0);
    layout->addWidget(Ui::label(QStringLiteral("Notifications and diagnostics"), QStringLiteral("h2")));
    m_notifications = new QCheckBox(QStringLiteral("Desktop notifications"), page);
    m_notifications->setChecked(m_context.settings->notificationsEnabled());
    m_jobNotifications = new QCheckBox(QStringLiteral("Notify when long-running jobs finish"), page);
    m_jobNotifications->setChecked(m_context.settings->jobNotifications());
    m_updateCheck = new QCheckBox(QStringLiteral("Check for desktop updates"), page);
    m_updateCheck->setChecked(m_context.settings->updateCheckEnabled());
    m_verboseLogs = new QCheckBox(QStringLiteral("Verbose diagnostic logging"), page);
    m_verboseLogs->setChecked(m_context.settings->diagnosticLogging());
    layout->addWidget(m_notifications);
    layout->addWidget(m_jobNotifications);
    layout->addWidget(m_updateCheck);
    layout->addWidget(m_verboseLogs);
    auto* note = Ui::muted(QStringLiteral("No telemetry is collected. Logs redact credentials, cookies, tokens, "
                                          "and API keys. Course content, source code, and research results are "
                                          "not included unless you explicitly copy them."));
    note->setWordWrap(true);
    layout->addWidget(note);
    layout->addStretch();
    addPage(QStringLiteral("Notifications"), page);
}

void SettingsDialog::buildAbout()
{
    auto* page = new QWidget();
    auto* layout = new QVBoxLayout(page);
    layout->setContentsMargins(0, 0, 12, 0);
    layout->addWidget(Ui::label(QStringLiteral("About Quanta Desktop"), QStringLiteral("h2")));
    auto* logo = new QLabel();
    logo->setPixmap(IconFactory::logo(64));
    layout->addWidget(logo);
    layout->addWidget(Ui::muted(QStringLiteral("Quanta Desktop %1 · Qt %2 · C++20")
                                    .arg(QStringLiteral(QUANTA_DESKTOP_VERSION), QString::fromLatin1(qVersion()))));
    layout->addWidget(Ui::muted(QStringLiteral("Native quantitative learning and research workspace. The web and "
                                               "desktop platforms share the same account, curriculum, progress, "
                                               "certificates, and research registry.")));
    layout->addWidget(Ui::muted(QStringLiteral("Trading engine: %1").arg(TradingEngineService::version())));
    layout->addWidget(Ui::muted(QStringLiteral("Server: %1").arg(m_context.api->baseUrl().toString())));
    auto* openDocs = Ui::button(QStringLiteral("Open documentation"));
    connect(openDocs, &QPushButton::clicked, this, []() {
        QDesktopServices::openUrl(QUrl(QStringLiteral("https://github.com/thirza258/quanta")));
    });
    layout->addWidget(openDocs, 0, Qt::AlignLeft);
    auto* check = Ui::button(QStringLiteral("Check for updates"));
    connect(check, &QPushButton::clicked, this, [this]() { m_context.updates->checkNow(); });
    layout->addWidget(check, 0, Qt::AlignLeft);
    layout->addStretch();
    addPage(QStringLiteral("About"), page);
}

void SettingsDialog::chooseWorkspace()
{
    const QString path = QFileDialog::getExistingDirectory(this, QStringLiteral("Choose workspace"),
                                                           m_workspace->text());
    if (!path.isEmpty())
        m_workspace->setText(Paths::displayPath(path));
}

void SettingsDialog::choosePython()
{
    const QString path = QFileDialog::getOpenFileName(this, QStringLiteral("Python executable"));
    if (!path.isEmpty())
        m_python->setText(path);
}

void SettingsDialog::chooseCCompiler()
{
    const QString path = QFileDialog::getOpenFileName(this, QStringLiteral("C compiler"));
    if (!path.isEmpty())
        m_cCompiler->setText(path);
}

void SettingsDialog::chooseCppCompiler()
{
    const QString path = QFileDialog::getOpenFileName(this, QStringLiteral("C++ compiler"));
    if (!path.isEmpty())
        m_cppCompiler->setText(path);
}

void SettingsDialog::refreshDetectedCompilers()
{
    if (!m_detectedCompilers)
        return;
    m_detectedCompilers->setText(QStringLiteral("Detecting compilers…"));
    CompilerDetector detector;
    const QPointer<SettingsDialog> guard(this);
    detector.detect([guard](const QVector<CompilerInfo>& compilers) {
        if (!guard || !guard->m_detectedCompilers)
            return;
        QStringList lines;
        for (const CompilerInfo& compiler : compilers) {
            if (!compiler.available)
                continue;
            lines.append(QStringLiteral("%1 — %2%3")
                             .arg(compiler.displayName, compiler.path,
                                  compiler.version.isEmpty() ? QString()
                                                             : QStringLiteral(" (%1)").arg(compiler.version)));
        }
        guard->m_detectedCompilers->setText(lines.isEmpty()
                                         ? QStringLiteral("No native compilers were found on PATH. Python "
                                                          "projects still work; set compiler paths manually.")
                                         : QStringLiteral("Detected:\n") + lines.join(QLatin1Char('\n')));
    });
}

void SettingsDialog::testConnection()
{
    QString error;
    const QString url = m_server->text().trimmed();
    if (!m_context.api->setBaseUrl(url, &error)) {
        m_connectionStatus->setText(error);
        return;
    }
    m_connectionStatus->setText(QStringLiteral("Testing…"));
    m_testButton->setEnabled(false);
    const QPointer<SettingsDialog> guard(this);
    m_context.api->get(ApiEndpoints::health(), [guard](const ApiResponse& response) {
        if (!guard)
            return;
        guard->m_testButton->setEnabled(true);
        if (response.ok()) {
            guard->m_connectionStatus->setText(QStringLiteral("Connected. API %1 · sandbox %2 · %3 datasets")
                                            .arg(guard->m_context.api->apiVersion(),
                                                 JsonUtil::stringOr(response.object().value(QStringLiteral("sandbox"))),
                                                 QString::number(response.object().value(QStringLiteral("historical_datasets")).toInt())));
            guard->m_apiVersion->setText(QStringLiteral("Detected API: %1 · %2")
                                      .arg(guard->m_context.api->apiVersion(),
                                           guard->m_context.api->apiCompatible() ? QStringLiteral("compatible")
                                                                          : QStringLiteral("incompatible")));
        } else {
            guard->m_connectionStatus->setText(response.actionableMessage());
        }
    }, QStringLiteral("settings-test"));
}

void SettingsDialog::apply()
{
    QString error;
    const QString server = m_server->text().trimmed();
    if (!ApiClient::isAllowedServerUrl(QUrl(Settings::normalizedServerUrl(server)), &error)) {
        QMessageBox::warning(this, QStringLiteral("Server URL"), error);
        return;
    }
    QString typedWorkspace = m_workspace->text().trimmed();
    if (typedWorkspace.startsWith(QLatin1Char('~')))
        typedWorkspace.replace(0, 1, QDir::homePath());
    const QString workspace = QDir(typedWorkspace).absolutePath();
    if (workspace.isEmpty() || !QDir().mkpath(workspace)) {
        QMessageBox::warning(this, QStringLiteral("Workspace"),
                             QStringLiteral("Choose a folder for the workspace."));
        return;
    }
    if (!m_python->text().trimmed().isEmpty() && !QFileInfo::exists(m_python->text().trimmed())) {
        QMessageBox::warning(this, QStringLiteral("Python"), QStringLiteral("The Python path does not exist."));
        return;
    }
    m_context.settings->setServerUrl(server);
    m_context.api->setBaseUrl(server);
    m_context.settings->setThemeName(m_theme->currentData().toString());
    m_context.settings->setLanguage(m_language->currentData().toString());
    m_context.settings->setApiTimeoutMs(m_timeout->value() * 1000);
    m_context.settings->setPythonPath(m_python->text().trimmed());
    m_context.settings->setCCompilerPath(m_cCompiler->text().trimmed());
    m_context.settings->setCppCompilerPath(m_cppCompiler->text().trimmed());
    m_context.settings->setSandboxModeName(m_sandbox->currentData().toString());
    m_context.settings->setExecutionTimeoutMs(m_executionTimeout->value() * 1000);
    m_context.settings->setMemoryLimitMb(m_memoryLimit->value());
    m_context.settings->setDefaultCommission(m_commission->value());
    m_context.settings->setDefaultInterval(m_interval->currentText());
    m_context.settings->setNotificationsEnabled(m_notifications->isChecked());
    m_context.settings->setJobNotifications(m_jobNotifications->isChecked());
    m_context.settings->setUpdateCheckEnabled(m_updateCheck->isChecked());
    m_context.settings->setDiagnosticLogging(m_verboseLogs->isChecked());
    Logger::setDiagnosticLogging(m_verboseLogs->isChecked());
    m_context.settings->setAiContext(m_aiLesson->isChecked(), m_aiEditor->isChecked(),
                                     m_aiErrors->isChecked(), false, false);
    if (QDir(m_context.workspace->root()).absolutePath() != workspace) {
        emit workspaceChangeRequested(workspace);
    }
    emit themeChanged();
    accept();
}

} // namespace quanta::desktop