#include "ui/Dialogs.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "app/Paths.h"
#include "assistant/AssistantService.h"
#include "auth/AuthManager.h"
#include "certificates/CertificateService.h"
#include "courses/CourseService.h"
#include "datasets/DatasetManager.h"
#include "execution/ExecutionManager.h"
#include "projects/CompilerDetector.h"
#include "projects/ProjectManager.h"
#include "research/ResearchService.h"
#include "settings/Settings.h"
#include "simulator/SimulatorService.h"
#include "system/EnvironmentDoctor.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "ui/IconFactory.h"
#include "ui/Widgets.h"
#include "workspace/WorkspaceManager.h"

#include <QApplication>
#include <QCheckBox>
#include <QClipboard>
#include <QComboBox>
#include <QDateTime>
#include <QDesktopServices>
#include <QDialogButtonBox>
#include <QDir>
#include <QFileDialog>
#include <QFormLayout>
#include <QFrame>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonDocument>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMessageBox>
#include <QPointer>
#include <QPushButton>
#include <QRegularExpression>
#include <QScrollArea>
#include <QSpinBox>
#include <QStandardPaths>
#include <QStyle>
#include <QTextBrowser>
#include <QTimer>
#include <QTextEdit>
#include <QToolButton>
#include <QUuid>
#include <QUrl>
#include <QVBoxLayout>

namespace quanta::desktop {

namespace {

QString severityPrefix(DoctorCheck::Status status)
{
    if (status == DoctorCheck::Status::Ok)
        return QStringLiteral("✓");
    if (status == DoctorCheck::Status::Warning)
        return QStringLiteral("!");
    return QStringLiteral("✕");
}

} // namespace

CommandPalette::CommandPalette(const QVector<CommandItem>& commands, QWidget* parent)
    : QDialog(parent, Qt::Popup | Qt::FramelessWindowHint)
    , m_commands(commands)
{
    setFixedSize(560, 430);
    setProperty("role", QStringLiteral("panel"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(10, 10, 10, 10);
    layout->setSpacing(6);
    m_search = new QLineEdit(this);
    m_search->setPlaceholderText(QStringLiteral("Type a command…"));
    m_search->setClearButtonEnabled(true);
    layout->addWidget(m_search);
    m_list = new QListWidget(this);
    m_list->setFrameShape(QFrame::NoFrame);
    layout->addWidget(m_list, 1);
    for (const CommandItem& command : m_commands) {
        auto* item = new QListWidgetItem(QStringLiteral("%1    %2").arg(command.title, command.shortcut));
        item->setData(Qt::UserRole, command.id);
        item->setToolTip(command.category);
        m_list->addItem(item);
    }
    connect(m_search, &QLineEdit::textChanged, this, [this](const QString& text) {
        for (int row = 0; row < m_list->count(); ++row) {
            QListWidgetItem* item = m_list->item(row);
            item->setHidden(!text.isEmpty() && !item->text().contains(text, Qt::CaseInsensitive));
        }
        for (int row = 0; row < m_list->count(); ++row) {
            if (!m_list->item(row)->isHidden()) {
                m_list->setCurrentRow(row);
                break;
            }
        }
    });
    connect(m_list, &QListWidget::itemActivated, this, &QDialog::accept);
    connect(m_list, &QListWidget::itemClicked, this, &QDialog::accept);
    m_search->installEventFilter(this);
    m_search->setFocus();
    m_list->setCurrentRow(0);
}

QString CommandPalette::selectedCommand() const
{
    const QListWidgetItem* item = m_list->currentItem();
    return item ? item->data(Qt::UserRole).toString() : QString();
}

bool CommandPalette::eventFilter(QObject* watched, QEvent* event)
{
    if (watched == m_search && event->type() == QEvent::KeyPress) {
        auto* key = static_cast<QKeyEvent*>(event);
        if (key->key() == Qt::Key_Down || key->key() == Qt::Key_Up) {
            const int direction = key->key() == Qt::Key_Down ? 1 : -1;
            int row = m_list->currentRow();
            for (int step = 0; step < m_list->count(); ++step) {
                row = (row + direction + m_list->count()) % m_list->count();
                if (!m_list->item(row)->isHidden()) {
                    m_list->setCurrentRow(row);
                    break;
                }
            }
            return true;
        }
        if (key->key() == Qt::Key_Return || key->key() == Qt::Key_Enter) {
            accept();
            return true;
        }
        if (key->key() == Qt::Key_Escape) {
            reject();
            return true;
        }
    }
    return QDialog::eventFilter(watched, event);
}

GlobalSearchDialog::GlobalSearchDialog(const AppContext& context, QWidget* parent)
    : QDialog(parent)
    , m_context(context)
{
    setWindowTitle(QStringLiteral("Search Quanta"));
    setMinimumSize(620, 470);
    auto* layout = new QVBoxLayout(this);
    m_search = new QLineEdit(this);
    m_search->setPlaceholderText(QStringLiteral("Search courses, lessons, datasets, projects, experiments…"));
    m_search->setClearButtonEnabled(true);
    layout->addWidget(m_search);
    m_results = new QListWidget(this);
    layout->addWidget(m_results, 1);
    auto* close = Ui::button(QStringLiteral("Close"));
    auto* buttons = new QHBoxLayout();
    buttons->addStretch();
    buttons->addWidget(close);
    layout->addLayout(buttons);
    connect(close, &QPushButton::clicked, this, &QDialog::reject);
    connect(m_search, &QLineEdit::textChanged, this, [this](const QString&) { rebuild(); });
    connect(m_results, &QListWidget::itemActivated, this, &QDialog::accept);
    connect(m_results, &QListWidget::itemClicked, this, &QDialog::accept);
    m_search->installEventFilter(this);
    rebuild();
    m_search->setFocus();
}

SearchHit GlobalSearchDialog::selectedHit() const
{
    const QListWidgetItem* item = m_results->currentItem();
    if (!item)
        return {};
    SearchHit hit;
    hit.type = item->data(Qt::UserRole).toString();
    hit.id = item->data(Qt::UserRole + 1).toString();
    hit.title = item->data(Qt::UserRole + 2).toString();
    hit.subtitle = item->toolTip();
    return hit;
}

bool GlobalSearchDialog::eventFilter(QObject* watched, QEvent* event)
{
    if (watched == m_search && event->type() == QEvent::KeyPress) {
        auto* key = static_cast<QKeyEvent*>(event);
        if (key->key() == Qt::Key_Down || key->key() == Qt::Key_Up) {
            const int row = m_results->currentRow() + (key->key() == Qt::Key_Down ? 1 : -1);
            if (row >= 0 && row < m_results->count())
                m_results->setCurrentRow(row);
            return true;
        }
        if (key->key() == Qt::Key_Return || key->key() == Qt::Key_Enter) {
            accept();
            return true;
        }
        if (key->key() == Qt::Key_Escape) {
            reject();
            return true;
        }
    }
    return QDialog::eventFilter(watched, event);
}

void GlobalSearchDialog::rebuild()
{
    if (!m_context.courses)
        return;
    const QString query = m_search->text().trimmed();
    m_hits.clear();
    auto add = [&](const QString& type, const QString& id, const QString& title,
                   const QString& subtitle) {
        if (!query.isEmpty()
            && !title.contains(query, Qt::CaseInsensitive)
            && !subtitle.contains(query, Qt::CaseInsensitive)
            && !type.contains(query, Qt::CaseInsensitive))
            return;
        m_hits.append({type, id, title, subtitle});
    };
    for (const QJsonValue& courseValue : m_context.courses->catalog()) {
        const QJsonObject course = courseValue.toObject();
        const QString courseId = JsonUtil::stringOr(course.value(QStringLiteral("id")));
        add(QStringLiteral("course"), courseId, JsonUtil::stringOr(course.value(QStringLiteral("title"))),
            QStringLiteral("Course · %1").arg(JsonUtil::stringOr(course.value(QStringLiteral("level")))));
        for (const QJsonValue& moduleValue : course.value(QStringLiteral("modules")).toArray()) {
            const QJsonObject module = moduleValue.toObject();
            add(QStringLiteral("lesson"), JsonUtil::stringOr(module.value(QStringLiteral("id"))),
                JsonUtil::stringOr(module.value(QStringLiteral("title"))),
                QStringLiteral("Lesson · %1 · %2")
                    .arg(JsonUtil::stringOr(course.value(QStringLiteral("title"))),
                         JsonUtil::stringOr(module.value(QStringLiteral("subtitle")))));
        }
    }
    if (m_context.datasets) {
        for (const DatasetInfo& dataset : m_context.datasets->datasets())
            add(QStringLiteral("dataset"), dataset.id, dataset.name,
                QStringLiteral("Dataset · %1 rows · %2").arg(dataset.rows).arg(dataset.format.toUpper()));
    }
    if (m_context.projects) {
        for (const ProjectInfo& project : m_context.projects->projects())
            add(QStringLiteral("project"), project.id, project.name,
                QStringLiteral("Project · %1").arg(project.language.toUpper()));
    }
    if (m_context.research) {
        for (const QJsonValue& value : m_context.research->experiments()) {
            const QJsonObject experiment = value.toObject();
            add(QStringLiteral("research"), JsonUtil::stringOr(experiment.value(QStringLiteral("id"))),
                JsonUtil::stringOr(experiment.value(QStringLiteral("title"))),
                QStringLiteral("Experiment · %1").arg(JsonUtil::stringOr(experiment.value(QStringLiteral("status")))));
        }
        for (const QJsonValue& value : m_context.research->localExperiments()) {
            const QJsonObject experiment = value.toObject();
            add(QStringLiteral("local-experiment"), JsonUtil::stringOr(experiment.value(QStringLiteral("id"))),
                JsonUtil::stringOr(experiment.value(QStringLiteral("title")), QStringLiteral("Local experiment")),
                QStringLiteral("Local research · strategy lab"));
        }
    }
    if (m_context.certificates) {
        for (const QJsonValue& value : m_context.certificates->certificates()) {
            const QJsonObject certificate = value.toObject();
            add(QStringLiteral("certificate"), JsonUtil::stringOr(certificate.value(QStringLiteral("id"))),
                JsonUtil::stringOr(certificate.value(QStringLiteral("courseTitle")), QStringLiteral("Certificate")),
                QStringLiteral("Certificate · %1").arg(JsonUtil::stringOr(certificate.value(QStringLiteral("id")))));
        }
    }
    if (m_context.simulator) {
        for (const QString& symbol : m_context.simulator->symbols())
            add(QStringLiteral("symbol"), symbol, symbol, QStringLiteral("Simulator symbol"));
    }
    m_results->clear();
    for (const SearchHit& hit : m_hits.mid(0, 80)) {
        auto* item = new QListWidgetItem(QStringLiteral("%1\n%2").arg(hit.title, hit.subtitle));
        item->setData(Qt::UserRole, hit.type);
        item->setData(Qt::UserRole + 1, hit.id);
        item->setData(Qt::UserRole + 2, hit.title);
        item->setToolTip(hit.subtitle);
        item->setSizeHint(QSize(0, 42));
        m_results->addItem(item);
    }
    if (m_results->count() > 0)
        m_results->setCurrentRow(0);
}

LoginDialog::LoginDialog(const AppContext& context, QWidget* parent)
    : QDialog(parent)
    , m_context(context)
{
    setWindowTitle(QStringLiteral("Quanta account"));
    setMinimumWidth(430);
    auto* layout = new QVBoxLayout(this);
    layout->setSpacing(12);
    layout->addWidget(Ui::label(QStringLiteral("Sign in to Quanta"), QStringLiteral("h1")));
    layout->addWidget(Ui::muted(QStringLiteral("Your account synchronizes progress, certificates, research, "
                                               "and simulator state across web and desktop.")));
    m_server = new QLineEdit(this);
    m_server->setText(context.settings->serverUrl());
    m_server->setPlaceholderText(QStringLiteral("https://quant.nevatal.id"));
    auto* test = Ui::button(QStringLiteral("Test"));
    auto* serverButtons = new QHBoxLayout();
    serverButtons->addWidget(m_server, 1);
    serverButtons->addWidget(test);
    layout->addWidget(Ui::muted(QStringLiteral("Server")));
    layout->addLayout(serverButtons);

    m_name = new QLineEdit(this);
    m_name->setPlaceholderText(QStringLiteral("Researcher"));
    m_email = new QLineEdit(this);
    m_email->setPlaceholderText(QStringLiteral("you@example.com"));
    m_email->setText(context.settings->cachedUserEmail());
    m_password = new QLineEdit(this);
    m_password->setEchoMode(QLineEdit::Password);
    m_password->setPlaceholderText(QStringLiteral("At least 10 characters"));
    layout->addWidget(Ui::row(QStringLiteral("Name"), m_name));
    layout->addWidget(Ui::row(QStringLiteral("Email"), m_email));
    layout->addWidget(Ui::row(QStringLiteral("Password"), m_password));
    m_name->setVisible(false);

    m_message = Ui::muted(QString());
    m_message->setWordWrap(true);
    m_message->hide();
    layout->addWidget(m_message);

    auto* signIn = Ui::button(QStringLiteral("Sign in"), QStringLiteral("Primary"));
    auto* create = Ui::button(QStringLiteral("Create account"));
    m_login = signIn;
    m_register = create;
    auto* switchMode = Ui::button(QStringLiteral("New here? Create an account"), QStringLiteral("Ghost"));
    auto* guest = Ui::button(QStringLiteral("Continue as guest"), QStringLiteral("Ghost"));
    m_guest = guest;
    auto* buttons = new QHBoxLayout();
    buttons->addWidget(guest);
    buttons->addWidget(switchMode);
    buttons->addStretch();
    buttons->addWidget(create);
    buttons->addWidget(signIn);
    layout->addLayout(buttons);

    connect(signIn, &QPushButton::clicked, this, [this]() { submit(false); });
    connect(create, &QPushButton::clicked, this, [this]() { submit(true); });
    connect(guest, &QPushButton::clicked, this, [this]() {
        m_context.auth->enterGuestMode();
        accept();
    });
    connect(switchMode, &QPushButton::clicked, this, [this, switchMode, create, signIn]() {
        m_registerMode = !m_registerMode;
        m_name->setVisible(m_registerMode);
        create->setVisible(m_registerMode);
        signIn->setVisible(!m_registerMode);
        switchMode->setText(m_registerMode ? QStringLiteral("Already have an account? Sign in")
                                           : QStringLiteral("New here? Create an account"));
        setWindowTitle(m_registerMode ? QStringLiteral("Create a Quanta account")
                                      : QStringLiteral("Sign in to Quanta"));
    });
    create->setVisible(false);
    connect(test, &QPushButton::clicked, this, [this]() {
        QString error;
        const QString url = m_server->text().trimmed();
        if (!m_context.api->setBaseUrl(url, &error)) {
            m_message->setText(error);
            m_message->setProperty("role", QStringLiteral("warning"));
            m_message->show();
            return;
        }
        m_message->setText(QStringLiteral("Testing connection…"));
        m_message->setProperty("role", QStringLiteral("muted"));
        m_message->show();
        const QPointer<LoginDialog> guard(this);
        m_context.api->get(ApiEndpoints::health(), [guard](const ApiResponse& response) {
            if (!guard)
                return;
            if (response.ok()) {
                guard->m_message->setText(QStringLiteral("Server reached. API %1 is compatible.")
                                       .arg(guard->m_context.api->apiVersion()));
            } else {
                guard->m_message->setText(response.actionableMessage());
            }
        }, QStringLiteral("login-test"));
    });
    connect(m_context.auth, &AuthManager::busyChanged, this, &LoginDialog::setBusy);
    connect(m_context.auth, &AuthManager::authenticated, this, [this](const UserProfile&) {
        m_context.settings->setServerUrl(m_server->text());
        accept();
    });
    connect(m_context.auth, &AuthManager::errorOccurred, this, [this](const QString& message) {
        setBusy(false);
        m_message->setText(message);
        m_message->setProperty("role", QStringLiteral("warning"));
        m_message->show();
    });
    m_email->setFocus();
}

void LoginDialog::showEvent(QShowEvent* event)
{
    QDialog::showEvent(event);
    m_server->setText(m_context.settings->serverUrl());
    m_email->setText(m_context.settings->cachedUserEmail());
}

void LoginDialog::setBusy(bool busy)
{
    m_busy = busy;
    m_login->setEnabled(!busy);
    m_register->setEnabled(!busy);
    m_guest->setEnabled(!busy);
    m_login->setText(busy ? QStringLiteral("Signing in…") : QStringLiteral("Sign in"));
    m_register->setText(busy ? QStringLiteral("Creating…") : QStringLiteral("Create account"));
}

void LoginDialog::submit(bool registering)
{
    if (m_busy)
        return;
    QString error;
    const QString server = m_server->text().trimmed();
    if (!m_context.api->setBaseUrl(server, &error)) {
        m_message->setText(error);
        m_message->setProperty("role", QStringLiteral("warning"));
        m_message->show();
        return;
    }
    m_context.settings->setServerUrl(server);
    const QString email = m_email->text().trimmed();
    const QString password = m_password->text();
    if (email.isEmpty() || password.isEmpty()) {
        m_message->setText(QStringLiteral("Enter your email and password."));
        m_message->show();
        return;
    }
    m_message->hide();
    if (registering)
        m_context.auth->registerAccount(m_name->text(), email, password);
    else
        m_context.auth->login(email, password);
}

FirstRunWizard::FirstRunWizard(const AppContext& context, QWidget* parent)
    : QDialog(parent)
    , m_context(context)
{
    setWindowTitle(QStringLiteral("Welcome to Quanta"));
    setMinimumWidth(560);
    auto* layout = new QVBoxLayout(this);
    layout->setSpacing(14);
    layout->addWidget(Ui::label(QStringLiteral("Welcome to Quanta"), QStringLiteral("h1")));
    layout->addWidget(Ui::muted(QStringLiteral("A native quantitative learning and research workspace. "
                                               "Everything you run locally stays on this device.")));
    auto* form = new QFormLayout();
    form->setSpacing(10);
    m_workspace = new QLineEdit(Paths::displayPath(context.settings->workspacePath()), this);
    auto* browse = Ui::button(QStringLiteral("Browse…"));
    auto* workspaceRow = new QHBoxLayout();
    workspaceRow->addWidget(m_workspace, 1);
    workspaceRow->addWidget(browse);
    form->addRow(QStringLiteral("Workspace"), workspaceRow);
    m_server = new QLineEdit(context.settings->serverUrl(), this);
    form->addRow(QStringLiteral("Server"), m_server);
    m_execution = new QComboBox(this);
    m_execution->addItem(QStringLiteral("Local · restricted process sandbox"), QStringLiteral("restricted"));
    m_execution->addItem(QStringLiteral("Local · native process (less isolation)"), QStringLiteral("native"));
    form->addRow(QStringLiteral("Execution"), m_execution);
    layout->addLayout(form);
    m_detected = Ui::muted(QStringLiteral("Detecting your environment…"));
    m_detected->setWordWrap(true);
    layout->addWidget(m_detected);
    auto* note = Ui::muted(QStringLiteral("Guest mode works offline. Sign in after setup to synchronize your "
                                          "progress with the web platform."));
    note->setWordWrap(true);
    layout->addWidget(note);
    auto* buttons = new QDialogButtonBox(QDialogButtonBox::Cancel | QDialogButtonBox::Ok, this);
    buttons->button(QDialogButtonBox::Ok)->setText(QStringLiteral("Start using Quanta"));
    buttons->button(QDialogButtonBox::Ok)->setObjectName(QStringLiteral("Primary"));
    layout->addWidget(buttons);
    connect(buttons, &QDialogButtonBox::accepted, this, [this]() {
        QString error;
        const QString workspace = QDir(m_workspace->text().trimmed()).absolutePath();
        if (!QDir().mkpath(workspace)) {
            QMessageBox::warning(this, QStringLiteral("Workspace"),
                                 QStringLiteral("Unable to create that workspace folder."));
            return;
        }
        QUrl server = QUrl(m_server->text().trimmed());
        if (!ApiClient::isAllowedServerUrl(server, &error)) {
            QMessageBox::warning(this, QStringLiteral("Server URL"), error);
            return;
        }
        accept();
    });
    connect(buttons, &QDialogButtonBox::rejected, this, &QDialog::reject);
    connect(browse, &QPushButton::clicked, this, [this]() {
        const QString path = QFileDialog::getExistingDirectory(this, QStringLiteral("Choose workspace"),
                                                               m_workspace->text());
        if (!path.isEmpty())
            m_workspace->setText(Paths::displayPath(path));
    });
    auto* watcher = context.execution;
    const QString python = watcher ? watcher->pythonPath() : QString();
    CompilerDetector detector;
    const QPointer<FirstRunWizard> guard(this);
    detector.detect([guard, python](const QVector<CompilerInfo>& compilers) {
        if (!guard)
            return;
        QStringList details;
        details.append(python.isEmpty() ? QStringLiteral("✕ Python not found")
                                        : QStringLiteral("✓ Python"));
        QStringList c;
        QStringList cpp;
        for (const CompilerInfo& compiler : compilers) {
            if (compiler.language == QLatin1String("c") || compiler.language == QLatin1String("both"))
                c.append(compiler.displayName);
            if (compiler.language == QLatin1String("cpp") || compiler.language == QLatin1String("both"))
                cpp.append(compiler.displayName);
        }
        details.append(c.isEmpty() ? QStringLiteral("✕ C compiler not found")
                                   : QStringLiteral("✓ C: %1").arg(c.first()));
        details.append(cpp.isEmpty() ? QStringLiteral("✕ C++ compiler not found")
                                     : QStringLiteral("✓ C++: %1").arg(cpp.first()));
        details.append(QStringLiteral("✓ Local workspace"));
        guard->m_detected->setText(QStringLiteral("Environment detected: %1").arg(details.join(QStringLiteral("   "))));
    });
}

QString FirstRunWizard::workspacePath() const
{
    return QDir(m_workspace->text().trimmed()).absolutePath();
}

QString FirstRunWizard::serverUrl() const
{
    return m_server->text().trimmed();
}

QString FirstRunWizard::sandboxMode() const
{
    return m_execution->currentData().toString();
}

bool FirstRunWizard::executeLocal() const
{
    return true;
}

EnvironmentDoctorDialog::EnvironmentDoctorDialog(const AppContext& context, QWidget* parent)
    : QDialog(parent)
    , m_context(context)
{
    setWindowTitle(QStringLiteral("Environment Doctor"));
    setMinimumSize(680, 520);
    auto* layout = new QVBoxLayout(this);
    layout->addWidget(Ui::label(QStringLiteral("Environment Doctor"), QStringLiteral("h2")));
    auto* subtitle = Ui::muted(QStringLiteral("Checks local toolchains, workspace permissions, the Quanta API, "
                                              "and the simulation engine."));
    subtitle->setWordWrap(true);
    layout->addWidget(subtitle);
    m_summary = Ui::muted(QString());
    layout->addWidget(m_summary);
    m_list = new QListWidget(this);
    m_list->setAlternatingRowColors(true);
    layout->addWidget(m_list, 1);
    auto* buttons = new QHBoxLayout();
    m_retry = Ui::button(QStringLiteral("Run checks again"));
    auto* close = Ui::button(QStringLiteral("Close"), QStringLiteral("Primary"));
    auto* copy = Ui::button(QStringLiteral("Copy report"));
    buttons->addWidget(copy);
    buttons->addStretch();
    buttons->addWidget(m_retry);
    buttons->addWidget(close);
    layout->addLayout(buttons);
    connect(close, &QPushButton::clicked, this, &QDialog::accept);
    connect(m_retry, &QPushButton::clicked, this, &EnvironmentDoctorDialog::runChecks);
    connect(copy, &QPushButton::clicked, this, [this]() {
        QStringList lines;
        for (int index = 0; index < m_list->count(); ++index)
            lines.append(m_list->item(index)->text());
        QApplication::clipboard()->setText(lines.join(QLatin1Char('\n')));
    });
    QTimer::singleShot(0, this, &EnvironmentDoctorDialog::runChecks);
}

void EnvironmentDoctorDialog::runChecks()
{
    if (!m_context.doctor)
        return;
    m_list->clear();
    m_summary->setText(QStringLiteral("Running checks…"));
    m_retry->setEnabled(false);
    const QPointer<EnvironmentDoctorDialog> guard(this);
    m_context.doctor->run([guard](const QVector<DoctorCheck>& checks) {
        if (!guard)
            return;
        guard->m_retry->setEnabled(true);
        guard->render(checks);
    });
}

void EnvironmentDoctorDialog::render(const QVector<DoctorCheck>& checks)
{
    m_list->clear();
    int failures = 0;
    int warnings = 0;
    for (const DoctorCheck& check : checks) {
        if (check.status == DoctorCheck::Status::Fail)
            ++failures;
        else if (check.status == DoctorCheck::Status::Warning)
            ++warnings;
        auto* item = new QListWidgetItem(QStringLiteral("%1  %2\n     %3%4")
                                             .arg(severityPrefix(check.status), check.name, check.detail,
                                                  check.action.isEmpty()
                                                      ? QString()
                                                      : QStringLiteral("\n     → %1").arg(check.action)));
        item->setForeground(check.status == DoctorCheck::Status::Ok
                                ? QColor(QStringLiteral("#22a06b"))
                                : check.status == DoctorCheck::Status::Warning
                                      ? QColor(QStringLiteral("#b58200"))
                                      : QColor(QStringLiteral("#c05667")));
        item->setSizeHint(QSize(0, check.action.isEmpty() ? 44 : 60));
        m_list->addItem(item);
    }
    m_summary->setText(failures == 0 && warnings == 0
                           ? QStringLiteral("Everything needed for local work is ready.")
                           : QStringLiteral("%1 issue(s), %2 warning(s).").arg(failures).arg(warnings));
}

ConflictDialog::ConflictDialog(const QString& reason, const QJsonObject& local,
                               const QJsonObject& remote, QWidget* parent)
    : QDialog(parent)
{
    setWindowTitle(QStringLiteral("Workspace conflict"));
    setMinimumWidth(520);
    auto* layout = new QVBoxLayout(this);
    layout->addWidget(Ui::label(QStringLiteral("Your workspace changed in two places"), QStringLiteral("h2")));
    auto* explanation = Ui::muted(reason + QStringLiteral(" Nothing has been overwritten. Choose how to continue."));
    explanation->setWordWrap(true);
    layout->addWidget(explanation);
    auto counts = [](const QJsonObject& state) {
        return QStringLiteral("%1 lessons · %2 notes · %3 drafts")
            .arg(state.value(QStringLiteral("completed")).toArray().size())
            .arg(state.value(QStringLiteral("notes")).toArray().size())
            .arg(state.value(QStringLiteral("drafts")).toObject().size());
    };
    auto* cards = new QHBoxLayout();
    auto* localCard = new Card(this, QStringLiteral("This device"));
    localCard->body()->addWidget(Ui::muted(counts(local)));
    auto* remoteCard = new Card(this, QStringLiteral("Your account"));
    remoteCard->body()->addWidget(Ui::muted(counts(remote)));
    cards->addWidget(localCard);
    cards->addWidget(remoteCard);
    layout->addLayout(cards);
    auto* merge = Ui::button(QStringLiteral("Merge safely (recommended)"), QStringLiteral("Primary"));
    auto* keepLocal = Ui::button(QStringLiteral("Keep this device"));
    auto* keepServer = Ui::button(QStringLiteral("Use account copy"));
    auto* later = Ui::button(QStringLiteral("Review later"), QStringLiteral("Ghost"));
    layout->addWidget(merge);
    auto* row = new QHBoxLayout();
    row->addWidget(keepLocal);
    row->addWidget(keepServer);
    row->addStretch();
    row->addWidget(later);
    layout->addLayout(row);
    connect(merge, &QPushButton::clicked, this, [this]() { m_choice = Choice::Merge; accept(); });
    connect(keepLocal, &QPushButton::clicked, this, [this]() { m_choice = Choice::KeepLocal; accept(); });
    connect(keepServer, &QPushButton::clicked, this, [this]() { m_choice = Choice::KeepServer; accept(); });
    connect(later, &QPushButton::clicked, this, [this]() { m_choice = Choice::Later; reject(); });
}

ExamDialog::ExamDialog(const AppContext& context, const QJsonObject& exam, QWidget* parent)
    : QDialog(parent)
    , m_context(context)
    , m_exam(exam)
    , m_attemptId(JsonUtil::uuid())
    , m_startedAt(JsonUtil::nowIso())
{
    setWindowTitle(QStringLiteral("Checkpoint"));
    setMinimumSize(640, 540);
    auto* layout = new QVBoxLayout(this);
    layout->addWidget(Ui::label(JsonUtil::stringOr(exam.value(QStringLiteral("title")),
                                                   QStringLiteral("Checkpoint")),
                                QStringLiteral("h2")));
    auto* description = Ui::muted(JsonUtil::stringOr(exam.value(QStringLiteral("description"))));
    description->setWordWrap(true);
    layout->addWidget(description);
    auto* scroll = new QScrollArea(this);
    scroll->setWidgetResizable(true);
    auto* content = new QWidget();
    auto* questionsLayout = new QVBoxLayout(content);
    questionsLayout->setSpacing(14);
    const QJsonArray questions = exam.value(QStringLiteral("questions")).toArray();
    for (const QJsonValue& questionValue : questions) {
        const QJsonObject question = questionValue.toObject();
        auto* card = new Card(content, JsonUtil::stringOr(question.value(QStringLiteral("question"))));
        auto* selector = new QComboBox(card);
        for (const QJsonValue& option : question.value(QStringLiteral("options")).toArray())
            selector->addItem(option.toString());
        selector->setCurrentIndex(-1);
        selector->setPlaceholderText(QStringLiteral("Choose an answer"));
        card->body()->addWidget(selector);
        questionsLayout->addWidget(card);
        m_selectors.append(selector);
    }
    questionsLayout->addStretch();
    scroll->setWidget(content);
    layout->addWidget(scroll, 1);
    m_resultLabel = Ui::muted(QString());
    m_resultLabel->setWordWrap(true);
    layout->addWidget(m_resultLabel);
    auto* buttons = new QHBoxLayout();
    auto* close = Ui::button(QStringLiteral("Close"));
    m_submit = Ui::button(QStringLiteral("Submit checkpoint"), QStringLiteral("Primary"));
    buttons->addStretch();
    buttons->addWidget(close);
    buttons->addWidget(m_submit);
    layout->addLayout(buttons);
    connect(close, &QPushButton::clicked, this, &QDialog::reject);
    connect(m_submit, &QPushButton::clicked, this, &ExamDialog::submit);
}

void ExamDialog::submit()
{
    const QJsonArray questions = m_exam.value(QStringLiteral("questions")).toArray();
    QJsonObject answers;
    for (int index = 0; index < questions.size(); ++index) {
        if (index >= m_selectors.size() || m_selectors.at(index)->currentIndex() < 0) {
            m_resultLabel->setText(QStringLiteral("Answer every question before submitting."));
            return;
        }
        answers.insert(JsonUtil::stringOr(questions.at(index).toObject().value(QStringLiteral("id"))),
                       m_selectors.at(index)->currentIndex());
    }
    m_submit->setEnabled(false);
    m_submit->setText(QStringLiteral("Submitting…"));
    const QPointer<ExamDialog> guard(this);
    m_context.courses->submitExam(m_exam, answers, m_attemptId, m_startedAt,
                                  [guard](bool passed, const QString& explanation, bool pending) {
        if (!guard)
            return;
        guard->showResult(passed, explanation, pending);
        if (!pending) {
            for (QComboBox* selector : guard->m_selectors)
                selector->setEnabled(false);
        }
    });
}

void ExamDialog::showResult(bool passed, const QString& explanation, bool pending)
{
    m_submit->setText(QStringLiteral("Submitted"));
    m_resultLabel->setText(pending ? explanation
                                   : QStringLiteral("%1  %2").arg(passed ? QStringLiteral("Passed.")
                                                                        : QStringLiteral("Not passed."),
                                                                 explanation));
    m_resultLabel->setProperty("role", pending ? QStringLiteral("muted")
                                                : (passed ? QStringLiteral("positive")
                                                          : QStringLiteral("negative")));
    m_resultLabel->style()->unpolish(m_resultLabel);
    m_resultLabel->style()->polish(m_resultLabel);
}

RecoveryDialog::RecoveryDialog(const QVector<RecoveryItem>& items, QWidget* parent)
    : QDialog(parent)
{
    setWindowTitle(QStringLiteral("Recovered work"));
    setMinimumWidth(480);
    auto* layout = new QVBoxLayout(this);
    layout->addWidget(Ui::label(QStringLiteral("Quanta recovered unsaved work"), QStringLiteral("h2")));
    layout->addWidget(Ui::muted(QStringLiteral("The previous session closed before these drafts were saved.")));
    for (const RecoveryItem& item : items) {
        auto* card = new Card(this, item.title.isEmpty() ? item.kind : item.title);
        card->body()->addWidget(Ui::muted(QStringLiteral("Last updated %1").arg(Ui::timeAgo(item.updatedAt))));
        layout->addWidget(card);
    }
    auto* buttons = new QHBoxLayout();
    auto* discard = Ui::button(QStringLiteral("Discard all"));
    auto* restore = Ui::button(QStringLiteral("Restore"), QStringLiteral("Primary"));
    buttons->addStretch();
    buttons->addWidget(discard);
    buttons->addWidget(restore);
    layout->addLayout(buttons);
    connect(discard, &QPushButton::clicked, this, [this]() { m_restore = false; reject(); });
    connect(restore, &QPushButton::clicked, this, [this]() { m_restore = true; accept(); });
}

ErrorDialog::ErrorDialog(const QString& title, const QString& message, const QString& details,
                         bool networkError, QWidget* parent)
    : QDialog(parent)
{
    setWindowTitle(title);
    setMinimumWidth(520);
    auto* layout = new QVBoxLayout(this);
    layout->addWidget(Ui::label(title, QStringLiteral("h2")));
    auto* text = Ui::muted(message);
    text->setWordWrap(true);
    layout->addWidget(text);
    auto* technical = new QToolButton(this);
    technical->setText(QStringLiteral("Technical details"));
    technical->setCheckable(true);
    technical->setArrowType(Qt::RightArrow);
    layout->addWidget(technical);
    auto* detailsView = new QTextEdit(this);
    detailsView->setReadOnly(true);
    detailsView->setPlainText(details);
    detailsView->setMaximumHeight(160);
    detailsView->hide();
    layout->addWidget(detailsView);
    connect(technical, &QToolButton::toggled, this, [technical, detailsView](bool checked) {
        detailsView->setVisible(checked);
        technical->setArrowType(checked ? Qt::DownArrow : Qt::RightArrow);
    });
    auto* buttons = new QHBoxLayout();
    auto* log = Ui::button(QStringLiteral("Open log folder"));
    auto* close = Ui::button(networkError ? QStringLiteral("Work offline") : QStringLiteral("Close"));
    auto* settings = Ui::button(QStringLiteral("Open settings"));
    auto* retry = Ui::button(QStringLiteral("Retry"), QStringLiteral("Primary"));
    buttons->addWidget(log);
    buttons->addStretch();
    buttons->addWidget(close);
    if (networkError) {
        buttons->addWidget(settings);
        buttons->addWidget(retry);
    }
    layout->addLayout(buttons);
    connect(log, &QPushButton::clicked, this, []() {
        QDesktopServices::openUrl(QUrl::fromLocalFile(Logger::logDirectory()));
    });
    connect(close, &QPushButton::clicked, this, [this, networkError]() {
        m_action = networkError ? Action::Offline : Action::None;
        reject();
    });
    connect(settings, &QPushButton::clicked, this, [this]() { m_action = Action::Settings; accept(); });
    connect(retry, &QPushButton::clicked, this, [this]() { m_action = Action::Retry; accept(); });
}

NewSimulatorRunDialog::NewSimulatorRunDialog(const AppContext& context, QWidget* parent)
    : QDialog(parent)
{
    setWindowTitle(QStringLiteral("New paper account"));
    setMinimumWidth(420);
    auto* layout = new QVBoxLayout(this);
    layout->addWidget(Ui::label(QStringLiteral("Open a paper trading account"), QStringLiteral("h2")));
    layout->addWidget(Ui::muted(QStringLiteral("The market is simulated by the Quanta engine. Orders and "
                                               "account state stay authoritative on the server.")));
    auto* form = new QFormLayout();
    m_mode = new QComboBox(this);
    m_mode->addItem(QStringLiteral("Generated synthetic market"), QStringLiteral("synthetic"));
    if (!context.simulator->bootstrapInfo().value(QStringLiteral("historical")).toArray().isEmpty())
        m_mode->addItem(QStringLiteral("Historical dataset"), QStringLiteral("historical"));
    m_account = new QComboBox(this);
    m_account->addItem(QStringLiteral("Cash account"), QStringLiteral("cash"));
    m_account->addItem(QStringLiteral("Margin account"), QStringLiteral("margin"));
    m_seed = new QLineEdit(this);
    m_seed->setPlaceholderText(QStringLiteral("Random"));
    m_symbol = new QComboBox(this);
    const QJsonArray historical = context.simulator->bootstrapInfo()
                                      .value(QStringLiteral("historical")).toArray();
    for (const QJsonValue& value : historical) {
        const QJsonObject item = value.toObject();
        m_symbol->addItem(JsonUtil::stringOr(item.value(QStringLiteral("symbol"))));
    }
    const QJsonArray symbols = context.simulator->bootstrapInfo().value(QStringLiteral("symbols")).toArray();
    if (m_symbol->count() == 0) {
        for (const QJsonValue& value : symbols) {
            const QJsonObject item = value.toObject();
            m_symbol->addItem(JsonUtil::stringOr(item.value(QStringLiteral("symbol"))));
        }
    }
    m_commission = new QLineEdit(QString::number(context.settings->defaultCommission(), 'f', 2), this);
    form->addRow(QStringLiteral("Market"), m_mode);
    form->addRow(QStringLiteral("Account type"), m_account);
    form->addRow(QStringLiteral("Seed"), m_seed);
    form->addRow(QStringLiteral("Symbol"), m_symbol);
    form->addRow(QStringLiteral("Commission"), m_commission);
    layout->addLayout(form);
    auto* buttons = new QHBoxLayout();
    auto* cancel = Ui::button(QStringLiteral("Cancel"));
    auto* create = Ui::button(QStringLiteral("Create account"), QStringLiteral("Primary"));
    buttons->addStretch();
    buttons->addWidget(cancel);
    buttons->addWidget(create);
    layout->addLayout(buttons);
    m_symbol->setEnabled(m_mode->currentData().toString() == QLatin1String("historical"));
    connect(m_mode, &QComboBox::currentIndexChanged, this, [this]() {
        m_symbol->setEnabled(m_mode->currentData().toString() == QLatin1String("historical"));
    });
    connect(cancel, &QPushButton::clicked, this, &QDialog::reject);
    connect(create, &QPushButton::clicked, this, [this]() {
        bool ok = true;
        m_commission->text().toDouble(&ok);
        if (!ok) {
            QMessageBox::warning(this, QStringLiteral("Commission"),
                                 QStringLiteral("Enter a numeric commission."));
            return;
        }
        if (!m_seed->text().trimmed().isEmpty()) {
            m_seed->text().toLongLong(&ok);
            if (!ok) {
                QMessageBox::warning(this, QStringLiteral("Seed"),
                                     QStringLiteral("Enter a whole-number seed or leave it blank."));
                return;
            }
        }
        accept();
    });
}

QString NewSimulatorRunDialog::mode() const
{
    return m_mode->currentData().toString();
}
QString NewSimulatorRunDialog::account() const
{
    return m_account->currentData().toString();
}
qint64 NewSimulatorRunDialog::seed() const
{
    const QString text = m_seed->text().trimmed();
    return text.isEmpty() ? -1 : text.toLongLong();
}
QString NewSimulatorRunDialog::symbol() const
{
    return mode() == QLatin1String("historical") ? m_symbol->currentText() : QString();
}
double NewSimulatorRunDialog::commission() const
{
    return m_commission->text().toDouble();
}

NewExperimentDialog::NewExperimentDialog(const AppContext& context, QWidget* parent)
    : QDialog(parent)
    , m_defaultSpec(context.research->defaultSpec())
    , m_templates(context.research->options().value(QStringLiteral("templates")).toArray())
{
    setWindowTitle(QStringLiteral("New research experiment"));
    setMinimumWidth(560);
    auto* layout = new QVBoxLayout(this);
    layout->addWidget(Ui::label(QStringLiteral("New experiment"), QStringLiteral("h2")));
    layout->addWidget(Ui::muted(QStringLiteral("The hypothesis is registered before the first run and becomes "
                                               "part of the experiment's provenance.")));
    auto* form = new QFormLayout();
    m_title = new QLineEdit(this);
    m_title->setPlaceholderText(QStringLiteral("Momentum across regimes"));
    m_hypothesis = new QLineEdit(this);
    m_hypothesis->setPlaceholderText(QStringLiteral("At least 12 characters: what do you expect, and why?"));
    m_template = new QComboBox(this);
    for (const QJsonValue& value : m_templates)
        m_template->addItem(JsonUtil::stringOr(value.toObject().value(QStringLiteral("label"))));
    m_dataset = new QComboBox(this);
    m_dataset->addItem(QStringLiteral("Synthetic market"));
    for (const QJsonValue& value : context.research->options()
                                        .value(QStringLiteral("historical")).toArray()) {
        const QJsonObject item = value.toObject();
        if (!item.value(QStringLiteral("versions")).toArray().isEmpty())
            m_dataset->addItem(JsonUtil::stringOr(item.value(QStringLiteral("symbol"))));
    }
    m_symbol = new QLineEdit(this);
    m_symbol->setPlaceholderText(QStringLiteral("Optional symbol override"));
    m_runNow = new QCheckBox(QStringLiteral("Start the first run immediately"), this);
    m_runNow->setChecked(true);
    form->addRow(QStringLiteral("Title"), m_title);
    form->addRow(QStringLiteral("Hypothesis"), m_hypothesis);
    form->addRow(QStringLiteral("Strategy template"), m_template);
    form->addRow(QStringLiteral("Dataset"), m_dataset);
    form->addRow(QStringLiteral("Symbol"), m_symbol);
    layout->addLayout(form);
    layout->addWidget(m_runNow);
    auto* buttons = new QHBoxLayout();
    auto* cancel = Ui::button(QStringLiteral("Cancel"));
    auto* create = Ui::button(QStringLiteral("Create experiment"), QStringLiteral("Primary"));
    buttons->addStretch();
    buttons->addWidget(cancel);
    buttons->addWidget(create);
    layout->addLayout(buttons);
    connect(cancel, &QPushButton::clicked, this, &QDialog::reject);
    connect(create, &QPushButton::clicked, this, [this]() {
        if (m_title->text().trimmed().isEmpty() || m_hypothesis->text().trimmed().size() < 12) {
            QMessageBox::warning(this, QStringLiteral("Experiment"),
                                 QStringLiteral("Add a title and a hypothesis of at least 12 characters."));
            return;
        }
        accept();
    });
}

QString NewExperimentDialog::title() const
{
    return m_title->text().trimmed();
}

QString NewExperimentDialog::hypothesis() const
{
    return m_hypothesis->text().trimmed();
}

QJsonObject NewExperimentDialog::spec() const
{
    QJsonObject spec = m_defaultSpec;
    const int templateIndex = m_template->currentIndex();
    if (templateIndex >= 0 && templateIndex < m_templates.size()) {
        const QJsonObject source = m_templates.at(templateIndex).toObject();
        QJsonObject strategy = spec.value(QStringLiteral("strategy")).toObject();
        strategy.insert(QStringLiteral("name"),
                        JsonUtil::stringOr(source.value(QStringLiteral("label")),
                                           QStringLiteral("Trend rule")));
        strategy.insert(QStringLiteral("code"), source.value(QStringLiteral("code")));
        strategy.insert(QStringLiteral("parameters"), source.value(QStringLiteral("parameters")));
        strategy.insert(QStringLiteral("base"), source.value(QStringLiteral("base")));
        spec.insert(QStringLiteral("strategy"), strategy);
    }
    QJsonObject dataset = spec.value(QStringLiteral("dataset")).toObject();
    const QString selection = m_dataset->currentText();
    if (m_dataset->currentIndex() > 0 && !selection.isEmpty()) {
        dataset.insert(QStringLiteral("kind"), QStringLiteral("historical"));
        QJsonObject params = dataset.value(QStringLiteral("params")).toObject();
        params.insert(QStringLiteral("symbol"), selection);
        dataset.insert(QStringLiteral("params"), params);
    } else {
        dataset.insert(QStringLiteral("kind"), QStringLiteral("synthetic"));
        if (!m_symbol->text().trimmed().isEmpty()) {
            QJsonObject params = dataset.value(QStringLiteral("params")).toObject();
            params.insert(QStringLiteral("symbol"), m_symbol->text().trimmed());
            dataset.insert(QStringLiteral("params"), params);
        }
    }
    spec.insert(QStringLiteral("dataset"), dataset);
    return spec;
}

bool NewExperimentDialog::runNow() const
{
    return m_runNow->isChecked();
}

} // namespace quanta::desktop