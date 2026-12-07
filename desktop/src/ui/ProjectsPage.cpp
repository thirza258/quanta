#include "ui/ProjectsPage.h"

#include "execution/ExecutionManager.h"
#include "notifications/NotificationCenter.h"
#include "projects/ProjectManager.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "ui/CodeEditor.h"
#include "ui/IconFactory.h"
#include "ui/Theme.h"
#include "ui/Widgets.h"
#include "workspace/WorkspaceManager.h"

#include <QApplication>
#include <QCheckBox>
#include <QColor>
#include <QComboBox>
#include <QDialog>
#include <QDialogButtonBox>
#include <QFileDialog>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QInputDialog>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMessageBox>
#include <QPalette>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSplitter>
#include <QStyle>
#include <QTabWidget>
#include <QTextCursor>
#include <QTimer>
#include <QTreeWidget>
#include <QVBoxLayout>

#include <algorithm>

namespace quanta::desktop {

namespace {

QString languageName(const QString& code)
{
    if (code == QLatin1String("python"))
        return QStringLiteral("Python");
    if (code == QLatin1String("c"))
        return QStringLiteral("C");
    return QStringLiteral("C++");
}

} // namespace

ProjectsPage::ProjectsPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    setObjectName(QStringLiteral("Page"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(24, 20, 24, 20);
    layout->setSpacing(10);
    auto* header = new PageHeader();
    header->setTitle(QStringLiteral("Projects"));
    header->setSubtitle(QStringLiteral("Native code workspaces with compiler detection, isolated builds, and "
                                       "diagnostics."));
    auto* newProjectButton = Ui::button(QStringLiteral("New project"), QStringLiteral("Primary"));
    newProjectButton->setIcon(IconFactory::icon(AppIcon::Plus, QColor(Qt::white), 14));
    connect(newProjectButton, &QPushButton::clicked, this, &ProjectsPage::newProject);
    header->actions()->addWidget(newProjectButton);
    auto* openButton = Ui::button(QStringLiteral("Open .qproject"));
    connect(openButton, &QPushButton::clicked, this, &ProjectsPage::openExternalProject);
    header->actions()->addWidget(openButton);
    layout->addWidget(header);

    auto* toolbar = new QHBoxLayout();
    m_buildButton = Ui::button(QStringLiteral("Build"));
    m_buildButton->setIcon(IconFactory::icon(AppIcon::Build, 15));
    m_runButton = Ui::button(QStringLiteral("Run"), QStringLiteral("Primary"));
    m_runButton->setIcon(IconFactory::icon(AppIcon::Play, QColor(Qt::white), 14));
    m_stopButton = Ui::button(QStringLiteral("Stop"));
    m_stopButton->setIcon(IconFactory::icon(AppIcon::Stop, 14));
    m_stopButton->setEnabled(false);
    m_sanitizer = new QCheckBox(QStringLiteral("Sanitizers"));
    m_compiler = new QComboBox();
    m_compiler->setMinimumWidth(190);
    connect(m_buildButton, &QPushButton::clicked, this, [this]() { build(false); });
    connect(m_runButton, &QPushButton::clicked, this, [this]() { build(true); });
    connect(m_stopButton, &QPushButton::clicked, this, &ProjectsPage::stopBuild);
    connect(m_compiler, &QComboBox::currentIndexChanged, this, [this](int index) {
        if (m_loading || index < 0)
            return;
        const QString path = m_compiler->currentData().toString();
        const QString language = languageFor(m_projectId);
        if (language == QLatin1String("c"))
            m_context.settings->setCCompilerPath(path);
        else
            m_context.settings->setCppCompilerPath(path);
    });
    toolbar->addWidget(m_buildButton);
    toolbar->addWidget(m_runButton);
    toolbar->addWidget(m_stopButton);
    toolbar->addWidget(m_sanitizer);
    toolbar->addStretch();
    toolbar->addWidget(Ui::muted(QStringLiteral("Compiler")));
    toolbar->addWidget(m_compiler);
    layout->addLayout(toolbar);

    auto* splitter = new QSplitter(Qt::Horizontal);
    splitter->setChildrenCollapsible(false);
    auto* left = new QWidget();
    auto* leftLayout = new QVBoxLayout(left);
    leftLayout->setContentsMargins(0, 0, 0, 0);
    leftLayout->setSpacing(6);
    auto* projectsLabel = Ui::label(QStringLiteral("Projects"), QStringLiteral("h3"));
    leftLayout->addWidget(projectsLabel);
    m_projectList = new QListWidget();
    m_projectList->setMaximumHeight(150);
    leftLayout->addWidget(m_projectList);
    auto* filesLabel = Ui::label(QStringLiteral("Files"), QStringLiteral("h3"));
    leftLayout->addWidget(filesLabel);
    m_fileTree = new QTreeWidget();
    m_fileTree->setHeaderHidden(true);
    leftLayout->addWidget(m_fileTree, 1);
    auto* fileActions = new QHBoxLayout();
    auto* newFileButton = Ui::button(QStringLiteral("New file"), QStringLiteral("Ghost"));
    auto* deleteButton = Ui::button(QStringLiteral("Delete project"), QStringLiteral("Ghost"));
    fileActions->addWidget(newFileButton);
    fileActions->addStretch();
    fileActions->addWidget(deleteButton);
    leftLayout->addLayout(fileActions);
    connect(newFileButton, &QPushButton::clicked, this, &ProjectsPage::newFile);
    connect(deleteButton, &QPushButton::clicked, this, &ProjectsPage::deleteProject);
    splitter->addWidget(left);

    auto* right = new QSplitter(Qt::Vertical);
    right->setChildrenCollapsible(false);
    auto* editorContainer = new QWidget();
    auto* editorLayout = new QVBoxLayout(editorContainer);
    editorLayout->setContentsMargins(0, 0, 0, 0);
    editorLayout->setSpacing(4);
    m_projectTitle = Ui::label(QStringLiteral("No project open"), QStringLiteral("h3"));
    editorLayout->addWidget(m_projectTitle);
    m_editorTabs = new QTabWidget();
    m_editorTabs->setTabsClosable(true);
    m_editorTabs->setMovable(false);
    editorLayout->addWidget(m_editorTabs, 1);
    right->addWidget(editorContainer);
    auto* bottom = new QTabWidget();
    auto* consoleTab = new QWidget();
    auto* consoleLayout = new QVBoxLayout(consoleTab);
    consoleLayout->setContentsMargins(4, 4, 4, 4);
    m_console = new QPlainTextEdit();
    m_console->setReadOnly(true);
    m_console->setPlaceholderText(QStringLiteral("Build and run output appears here."));
    consoleLayout->addWidget(m_console);
    auto* problemsTab = new QWidget();
    auto* problemsLayout = new QVBoxLayout(problemsTab);
    problemsLayout->setContentsMargins(4, 4, 4, 4);
    m_problems = new QTreeWidget();
    m_problems->setHeaderLabels({QStringLiteral("Severity"), QStringLiteral("File"), QStringLiteral("Line"),
                                 QStringLiteral("Message")});
    m_problems->header()->setSectionResizeMode(3, QHeaderView::Stretch);
    problemsLayout->addWidget(m_problems);
    bottom->addTab(consoleTab, QStringLiteral("Output"));
    bottom->addTab(problemsTab, QStringLiteral("Problems"));
    m_buildStatus = Ui::muted(QStringLiteral("No builds yet."));
    bottom->setCornerWidget(m_buildStatus);
    right->addWidget(bottom);
    right->setSizes({620, 240});
    splitter->addWidget(right);
    splitter->setStretchFactor(0, 0);
    splitter->setStretchFactor(1, 1);
    splitter->setSizes({240, 1000});
    layout->addWidget(splitter, 1);

    m_recoveryTimer = new QTimer(this);
    m_recoveryTimer->setSingleShot(true);
    m_recoveryTimer->setInterval(1200);
    connect(m_recoveryTimer, &QTimer::timeout, this, [this]() {
        if (auto* editor = currentEditor())
            stashEditor(editor);
    });

    connect(m_projectList, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
        if (item)
            openProjectInternal(item->data(Qt::UserRole).toString());
    });
    connect(m_fileTree, &QTreeWidget::itemClicked, this, [this](QTreeWidgetItem* item, int) {
        if (item && !item->data(0, Qt::UserRole).toString().isEmpty())
            openFile(item->data(0, Qt::UserRole).toString());
    });
    connect(m_editorTabs, &QTabWidget::tabCloseRequested, this, &ProjectsPage::closeTab);
    connect(m_editorTabs, &QTabWidget::currentChanged, this, [this](int) {
        CodeEditor* editor = currentEditor();
        if (editor)
            editor->setFocus();
    });
    connect(m_problems, &QTreeWidget::itemClicked, this, [this](QTreeWidgetItem* item, int) {
        if (!item)
            return;
        const QString file = item->data(1, Qt::UserRole).toString();
        const int line = item->data(2, Qt::UserRole).toInt();
        if (!file.isEmpty()) {
            openFile(file);
            if (auto* editor = currentEditor())
                editor->gotoLine(line);
        }
    });
    connect(m_context.projects, &ProjectManager::projectsChanged, this, &ProjectsPage::rebuildProjectList);
    connect(m_context.projects, &ProjectManager::buildStarted, this, [this](const QString&, const QString& jobId) {
        m_activeBuildJob = jobId;
        m_stopButton->setEnabled(true);
        m_buildButton->setEnabled(false);
        m_runButton->setEnabled(false);
        m_buildStatus->setText(QStringLiteral("Building…"));
        m_console->clear();
        appendOutput(QStringLiteral("— build started —\n"));
    });
    connect(m_context.projects, &ProjectManager::buildOutput, this, [this](const QString&, const QString& text) {
        appendOutput(text);
    });
    connect(m_context.projects, &ProjectManager::buildFinished, this,
            [this](const QString& projectId, bool success, const QString&, qint64 duration) {
                Q_UNUSED(projectId)
                m_activeBuildJob.clear();
                m_buildButton->setEnabled(true);
                m_runButton->setEnabled(true);
                m_buildStatus->setText(success ? QStringLiteral("Build finished in %1 ms").arg(duration)
                                               : QStringLiteral("Build failed"));
                m_buildStatus->setProperty("role", success ? QStringLiteral("positive")
                                                            : QStringLiteral("negative"));
                m_buildStatus->style()->unpolish(m_buildStatus);
                m_buildStatus->style()->polish(m_buildStatus);
                appendOutput(success ? QStringLiteral("\n— build succeeded —\n")
                                     : QStringLiteral("\n— build failed —\n"));
                m_context.notifications->notify(success ? QStringLiteral("Build completed")
                                                        : QStringLiteral("Build failed"),
                                                m_context.projects->project(projectId).name,
                                                QStringLiteral("build-complete"), true);
            });
    connect(m_context.projects, &ProjectManager::runStarted, this, [this](const QString&, const QString& jobId) {
        m_activeRunJob = jobId;
        m_stopButton->setEnabled(true);
        appendOutput(QStringLiteral("\n— running —\n"));
    });
    connect(m_context.projects, &ProjectManager::runOutput, this, [this](const QString&, const QString& text) {
        appendOutput(text);
    });
    connect(m_context.projects, &ProjectManager::runFinished, this,
            [this](const QString& projectId, bool success, int exitCode) {
                m_activeRunJob.clear();
                m_stopButton->setEnabled(!m_activeBuildJob.isEmpty());
                appendOutput(QStringLiteral("\n— process exited with code %1 —\n").arg(exitCode));
                m_buildStatus->setText(success ? QStringLiteral("Run finished")
                                                : QStringLiteral("Run exited (%1)").arg(exitCode));
                m_context.notifications->notify(success ? QStringLiteral("Run completed")
                                                        : QStringLiteral("Run exited"),
                                                m_context.projects->project(projectId).name,
                                                QStringLiteral("run-complete"), true);
            });
    connect(m_context.projects, &ProjectManager::diagnostics, this,
            [this](const QString&, const QVector<ProjectDiagnostic>& diagnostics) {
                showDiagnostics(diagnostics);
            });
    connect(m_context.projects, &ProjectManager::errorOccurred, this, [this](const QString& message) {
        appendOutput(message + QLatin1Char('\n'));
        emit statusMessage(message);
    });

    refreshCompilerChoices();
    refresh();
}

void ProjectsPage::refresh()
{
    m_context.projects->refresh();
    rebuildProjectList();
    if (!m_projectId.isEmpty())
        openProjectInternal(m_projectId);
}

void ProjectsPage::rebuildProjectList()
{
    m_projectList->clear();
    for (const ProjectInfo& project : m_context.projects->projects()) {
        auto* item = new QListWidgetItem(QStringLiteral("%1\n%2").arg(project.name,
                                                                      languageName(project.language)));
        item->setData(Qt::UserRole, project.id);
        item->setToolTip(project.directory);
        m_projectList->addItem(item);
        if (project.id == m_projectId)
            m_projectList->setCurrentItem(item);
    }
    if (!m_projectId.isEmpty())
        return;
    const QVector<ProjectInfo> projects = m_context.projects->projects();
    if (!projects.isEmpty())
        openProjectInternal(projects.first().id);
}

void ProjectsPage::openProject(const QString& projectId, const QString& file)
{
    openProjectInternal(projectId);
    if (!file.isEmpty())
        openFile(file);
}

void ProjectsPage::openProjectInternal(const QString& projectId)
{
    if (projectId.isEmpty())
        return;
    if (projectId != m_projectId) {
        while (m_tabs.size() > 0) {
            const int count = m_tabs.size();
            closeTab(count - 1);
            if (m_tabs.size() == count)
                return; // user cancelled
        }
        m_projectId = projectId;
    }
    const ProjectInfo project = m_context.projects->project(projectId);
    if (project.id.isEmpty())
        return;
    m_context.projects->setCurrentProject(projectId);
    m_projectTitle->setText(QStringLiteral("%1  ·  %2  ·  %3")
                                .arg(project.name, languageName(project.language), project.directory));
    refreshFiles();
    refreshCompilerChoices();
    if (m_tabs.isEmpty() && !project.entry.isEmpty())
        openFile(project.entry);
    for (int row = 0; row < m_projectList->count(); ++row) {
        if (m_projectList->item(row)->data(Qt::UserRole).toString() == projectId) {
            m_projectList->setCurrentRow(row);
            break;
        }
    }
}

void ProjectsPage::refreshFiles()
{
    m_fileTree->clear();
    const ProjectInfo project = m_context.projects->project(m_projectId);
    if (project.id.isEmpty())
        return;
    QHash<QString, QTreeWidgetItem*> directories;
    for (const QString& path : m_context.projects->projectFiles(m_projectId)) {
        QStringList parts = path.split(QLatin1Char('/'));
        const QString file = parts.takeLast();
        QTreeWidgetItem* parent = nullptr;
        QString prefix;
        for (const QString& part : parts) {
            prefix += (prefix.isEmpty() ? QString() : QStringLiteral("/")) + part;
            if (!directories.contains(prefix)) {
                auto* directory = parent ? new QTreeWidgetItem(parent) : new QTreeWidgetItem(m_fileTree);
                directory->setText(0, part);
                directory->setIcon(0, IconFactory::icon(AppIcon::Projects, 14));
                directories.insert(prefix, directory);
            }
            parent = directories.value(prefix);
        }
        auto* item = parent ? new QTreeWidgetItem(parent) : new QTreeWidgetItem(m_fileTree);
        item->setText(0, file);
        item->setData(0, Qt::UserRole, path);
        item->setIcon(0, IconFactory::icon(AppIcon::Projects, 14));
    }
    m_fileTree->expandAll();
}

QString ProjectsPage::languageFor(const QString& projectId) const
{
    return m_context.projects->project(projectId).language;
}

void ProjectsPage::openFile(const QString& relativePath)
{
    if (m_projectId.isEmpty() || relativePath.isEmpty())
        return;
    for (int index = 0; index < m_tabs.size(); ++index) {
        if (m_tabs.at(index).relativePath == relativePath) {
            m_editorTabs->setCurrentIndex(index);
            return;
        }
    }
    QString error;
    const QString content = m_context.projects->readFile(m_projectId, relativePath, &error);
    if (!error.isEmpty()) {
        QMessageBox::warning(this, QStringLiteral("Open file"), error);
        return;
    }
    auto* editor = new CodeEditor();
    editor->setLanguage(languageFor(m_projectId));
    editor->setFilePath(relativePath);
    m_loading = true;
    editor->setPlainText(content);
    editor->setModified(false);
    m_loading = false;
    connect(editor, &QPlainTextEdit::modificationChanged, this, [this, editor](bool modified) {
        const int index = m_editorTabs->indexOf(editor);
        if (index >= 0) {
            QString title = m_tabs.at(index).relativePath.section(QLatin1Char('/'), -1);
            if (modified)
                title.prepend(QStringLiteral("● "));
            m_editorTabs->setTabText(index, title);
        }
        if (modified && !m_loading)
            m_recoveryTimer->start();
        const bool anyModified = std::any_of(m_tabs.begin(), m_tabs.end(), [](const OpenTab& tab) {
            return tab.editor && tab.editor->document()->isModified();
        });
        Q_UNUSED(anyModified)
    });
    connect(editor, &CodeEditor::saveRequested, this, [this, editor]() { saveTab(editor); });
    connect(editor, &CodeEditor::runRequested, this, [this]() { build(true); });
    connect(editor, &QPlainTextEdit::textChanged, this, [this, editor]() {
        if (!m_loading)
            m_recoveryTimer->start();
        Q_UNUSED(editor)
    });
    connect(editor, &QPlainTextEdit::destroyed, this, [this, editor]() {
        for (int index = m_tabs.size() - 1; index >= 0; --index) {
            if (m_tabs.at(index).editor == editor)
                m_tabs.removeAt(index);
        }
    });
    const int index = m_editorTabs->addTab(editor, relativePath.section(QLatin1Char('/'), -1));
    m_tabs.append({editor, relativePath});
    m_editorTabs->setCurrentIndex(index);
    editor->setFocus();
    m_context.recovery->remove(QStringLiteral("editor-%1-%2")
                                   .arg(m_projectId, relativePath));
}

CodeEditor* ProjectsPage::currentEditor() const
{
    return qobject_cast<CodeEditor*>(m_editorTabs->currentWidget());
}

void ProjectsPage::saveCurrent()
{
    if (auto* editor = currentEditor())
        saveTab(editor);
}

void ProjectsPage::buildCurrent(bool runAfter)
{
    build(runAfter);
}

void ProjectsPage::newProjectDialog()
{
    newProject();
}

void ProjectsPage::saveTab(CodeEditor* editor)
{
    if (!editor || m_projectId.isEmpty())
        return;
    int index = -1;
    for (int i = 0; i < m_tabs.size(); ++i) {
        if (m_tabs.at(i).editor == editor) {
            index = i;
            break;
        }
    }
    if (index < 0)
        return;
    QString error;
    if (!m_context.projects->saveFile(m_projectId, m_tabs.at(index).relativePath, editor->toPlainText(),
                                      &error)) {
        QMessageBox::warning(this, QStringLiteral("Save file"), error);
        return;
    }
    editor->setModified(false);
    m_context.recovery->remove(QStringLiteral("editor-%1-%2")
                                   .arg(m_projectId, m_tabs.at(index).relativePath));
    m_editorTabs->setTabText(index, m_tabs.at(index).relativePath.section(QLatin1Char('/'), -1));
    emit statusMessage(QStringLiteral("Saved %1").arg(m_tabs.at(index).relativePath));
}

void ProjectsPage::closeTab(int index)
{
    if (index < 0 || index >= m_tabs.size())
        return;
    CodeEditor* editor = m_tabs.at(index).editor;
    if (editor->document()->isModified()) {
        const auto answer = QMessageBox::question(
            this, QStringLiteral("Unsaved changes"),
            QStringLiteral("%1 has unsaved changes. Save before closing?").arg(m_tabs.at(index).relativePath),
            QMessageBox::Save | QMessageBox::Discard | QMessageBox::Cancel);
        if (answer == QMessageBox::Cancel)
            return;
        if (answer == QMessageBox::Save) {
            saveTab(editor);
            if (editor->document()->isModified())
                return;
        }
    }
    m_editorTabs->removeTab(index);
    m_tabs.removeAt(index);
    editor->deleteLater();
}

void ProjectsPage::newProject()
{
    QDialog dialog(this);
    dialog.setWindowTitle(QStringLiteral("New project"));
    dialog.setMinimumWidth(400);
    auto* layout = new QVBoxLayout(&dialog);
    layout->addWidget(Ui::label(QStringLiteral("Create a Quanta project"), QStringLiteral("h2")));
    auto* form = new QFormLayout();
    auto* name = new QLineEdit(&dialog);
    name->setPlaceholderText(QStringLiteral("Momentum study"));
    auto* language = new QComboBox(&dialog);
    language->addItem(QStringLiteral("Python"), QStringLiteral("python"));
    language->addItem(QStringLiteral("C"), QStringLiteral("c"));
    language->addItem(QStringLiteral("C++"), QStringLiteral("cpp"));
    auto* description = Ui::muted(QStringLiteral("Projects live inside the selected workspace. Native code is "
                                                 "compiled and executed in a separate sandboxed process."));
    description->setWordWrap(true);
    form->addRow(QStringLiteral("Name"), name);
    form->addRow(QStringLiteral("Language"), language);
    layout->addLayout(form);
    layout->addWidget(description);
    auto* buttons = new QDialogButtonBox(QDialogButtonBox::Cancel | QDialogButtonBox::Ok, &dialog);
    buttons->button(QDialogButtonBox::Ok)->setText(QStringLiteral("Create"));
    buttons->button(QDialogButtonBox::Ok)->setObjectName(QStringLiteral("Primary"));
    layout->addWidget(buttons);
    connect(buttons, &QDialogButtonBox::accepted, &dialog, &QDialog::accept);
    connect(buttons, &QDialogButtonBox::rejected, &dialog, &QDialog::reject);
    if (dialog.exec() != QDialog::Accepted)
        return;
    QString error;
    if (!m_context.projects->createProject(name->text(), language->currentData().toString(),
                                          QStringLiteral("starter"), &error)) {
        QMessageBox::warning(this, QStringLiteral("New project"), error);
        return;
    }
    refresh();
    const ProjectInfo project = m_context.projects->project(m_context.projects->currentProjectId());
    if (!project.id.isEmpty())
        openProjectInternal(project.id);
}

void ProjectsPage::openExternalProject()
{
    const QString path = QFileDialog::getOpenFileName(this, QStringLiteral("Open Quanta project"), QString(),
                                                      QStringLiteral("Quanta project (*.qproject)"));
    if (path.isEmpty())
        return;
    QString error;
    if (!m_context.projects->openProjectFile(path, &error)) {
        QMessageBox::warning(this, QStringLiteral("Open project"), error);
        return;
    }
    refresh();
    openProjectInternal(m_context.projects->currentProjectId());
}

void ProjectsPage::deleteProject()
{
    if (m_projectId.isEmpty())
        return;
    const ProjectInfo project = m_context.projects->project(m_projectId);
    if (QMessageBox::question(this, QStringLiteral("Delete project"),
                              QStringLiteral("Delete %1 and every file in it? This cannot be undone.")
                                  .arg(project.name))
        != QMessageBox::Yes)
        return;
    QString error;
    if (!m_context.projects->deleteProject(m_projectId, &error)) {
        QMessageBox::warning(this, QStringLiteral("Delete project"), error);
        return;
    }
    while (!m_tabs.isEmpty())
        closeTab(0);
    m_projectId.clear();
    m_projectTitle->setText(QStringLiteral("No project open"));
    m_fileTree->clear();
    refresh();
}

void ProjectsPage::newFile()
{
    if (m_projectId.isEmpty())
        return;
    bool ok = false;
    const QString path = QInputDialog::getText(this, QStringLiteral("New file"),
                                               QStringLiteral("Relative path:"), QLineEdit::Normal,
                                               QStringLiteral("src/main.py"), &ok);
    if (!ok || path.isEmpty())
        return;
    if (!ProjectManager::isValidRelativePath(path.trimmed())) {
        QMessageBox::warning(this, QStringLiteral("New file"),
                             QStringLiteral("Use a safe relative path inside the project."));
        return;
    }
    QString error;
    if (!m_context.projects->saveFile(m_projectId, path.trimmed(), QString(), &error)) {
        QMessageBox::warning(this, QStringLiteral("New file"), error);
        return;
    }
    refreshFiles();
    openFile(path.trimmed());
}

void ProjectsPage::build(bool runAfter)
{
    if (m_projectId.isEmpty())
        return;
    if (!m_activeBuildJob.isEmpty() || !m_activeRunJob.isEmpty())
        return;
    for (OpenTab& tab : m_tabs) {
        if (tab.editor && tab.editor->document()->isModified())
            saveTab(tab.editor);
    }
    QString error;
    const QString jobId = runAfter
        ? m_context.projects->run(m_projectId, m_sanitizer->isChecked(), &error)
        : m_context.projects->build(m_projectId, m_sanitizer->isChecked(), &error);
    if (jobId.isEmpty()) {
        m_console->setPlainText(error);
        m_buildStatus->setText(QStringLiteral("Unable to start"));
        m_buildStatus->setProperty("role", QStringLiteral("warning"));
        m_buildStatus->style()->unpolish(m_buildStatus);
        m_buildStatus->style()->polish(m_buildStatus);
        return;
    }
}

void ProjectsPage::stopBuild()
{
    if (!m_activeBuildJob.isEmpty())
        m_context.execution->cancel(m_activeBuildJob);
    if (!m_activeRunJob.isEmpty())
        m_context.execution->cancel(m_activeRunJob);
}

void ProjectsPage::appendOutput(const QString& text)
{
    m_console->moveCursor(QTextCursor::End);
    m_console->insertPlainText(text);
    m_console->moveCursor(QTextCursor::End);
}

void ProjectsPage::showDiagnostics(const QVector<ProjectDiagnostic>& diagnostics)
{
    m_problems->clear();
    for (const ProjectDiagnostic& diagnostic : diagnostics) {
        auto* item = new QTreeWidgetItem(m_problems);
        item->setText(0, diagnostic.severity);
        item->setText(1, diagnostic.file);
        item->setText(2, QString::number(diagnostic.line));
        item->setText(3, diagnostic.message);
        item->setData(1, Qt::UserRole, diagnostic.file);
        item->setData(2, Qt::UserRole, diagnostic.line);
        item->setForeground(0, diagnostic.severity == QLatin1String("warning")
                                   ? Theme::current().warning
                                   : Theme::current().negative);
    }
    m_problems->resizeColumnToContents(0);
    m_problems->resizeColumnToContents(1);
    m_problems->resizeColumnToContents(2);
    if (!diagnostics.isEmpty()) {
        m_buildStatus->setText(QStringLiteral("%1 diagnostic(s)").arg(diagnostics.size()));
        m_context.notifications->notify(QStringLiteral("Build diagnostics"),
                                        QStringLiteral("%1 issue(s) found.").arg(diagnostics.size()),
                                        QStringLiteral("build-diagnostics"), true);
    }
    for (const ProjectDiagnostic& diagnostic : diagnostics) {
        for (OpenTab& tab : m_tabs) {
            if (tab.editor && tab.relativePath == diagnostic.file) {
                QVector<ProjectDiagnostic> filtered;
                for (const ProjectDiagnostic& candidate : diagnostics) {
                    if (candidate.file == diagnostic.file)
                        filtered.append(candidate);
                }
                tab.editor->setDiagnostics(filtered);
            }
        }
    }
}

void ProjectsPage::stashEditor(CodeEditor* editor)
{
    if (!editor)
        return;
    for (const OpenTab& tab : m_tabs) {
        if (tab.editor != editor)
            continue;
        if (!editor->document()->isModified())
            return;
        m_context.recovery->stash(
            QStringLiteral("editor-%1-%2").arg(m_projectId, tab.relativePath),
            QStringLiteral("%1 — %2").arg(m_context.projects->project(m_projectId).name,
                                           tab.relativePath),
            QStringLiteral("editor"),
            {{QStringLiteral("projectId"), m_projectId},
             {QStringLiteral("path"), tab.relativePath},
             {QStringLiteral("content"), editor->toPlainText()}});
        return;
    }
}

void ProjectsPage::refreshCompilerChoices()
{
    CompilerDetector detector;
    detector.detect([this](const QVector<CompilerInfo>& compilers) {
        m_compilers = compilers;
        m_loading = true;
        m_compiler->clear();
        m_compiler->addItem(QStringLiteral("Auto-detect"), QString());
        const QString language = languageFor(m_projectId);
        for (const CompilerInfo& compiler : compilers) {
            if (compiler.language != language && compiler.language != QLatin1String("both"))
                continue;
            m_compiler->addItem(QStringLiteral("%1 — %2")
                                    .arg(compiler.displayName, compiler.path.section(QLatin1Char('/'), -1)),
                                compiler.path);
        }
        const QString configured = language == QLatin1String("c") ? m_context.settings->cCompilerPath()
                                                                 : m_context.settings->cppCompilerPath();
        const int index = m_compiler->findData(configured);
        m_compiler->setCurrentIndex(index >= 0 ? index : 0);
        m_loading = false;
        if (language == QLatin1String("python")) {
            m_compiler->setEnabled(false);
            m_compiler->setToolTip(QStringLiteral("Python projects use the interpreter from Settings → Execution."));
        } else {
            m_compiler->setEnabled(true);
        }
    });
}

bool ProjectsPage::restoreRecovery(const RecoveryItem& item)
{
    if (item.kind != QLatin1String("editor"))
        return false;
    const QString projectId = JsonUtil::stringOr(item.payload.value(QStringLiteral("projectId")));
    const QString path = JsonUtil::stringOr(item.payload.value(QStringLiteral("path")));
    const QString content = JsonUtil::stringOr(item.payload.value(QStringLiteral("content")));
    if (projectId.isEmpty() || path.isEmpty())
        return false;
    openProjectInternal(projectId);
    openFile(path);
    if (auto* editor = currentEditor()) {
        m_loading = true;
        editor->setPlainText(content);
        editor->setModified(true);
        m_loading = false;
        m_context.recovery->remove(item.key);
        return true;
    }
    return false;
}


void ProjectsPage::applyAssistantFile(const QString& relativePath, const QString& content)
{
    if (m_projectId.isEmpty()) {
        QMessageBox::information(this, QStringLiteral("Apply generated file"),
                                 QStringLiteral("Open or create a project first, then ask the assistant to "
                                                "generate a file."));
        return;
    }
    if (!ProjectManager::isValidRelativePath(relativePath)) {
        QMessageBox::warning(this, QStringLiteral("Apply generated file"),
                             QStringLiteral("The assistant returned an unsafe file path."));
        return;
    }
    openFile(relativePath);
    CodeEditor* editor = currentEditor();
    if (!editor) {
        QString error;
        if (!m_context.projects->saveFile(m_projectId, relativePath, content, &error)) {
            QMessageBox::warning(this, QStringLiteral("Apply generated file"), error);
            return;
        }
        refreshFiles();
        openFile(relativePath);
        return;
    }
    editor->setFocus();
    QTextCursor cursor(editor->document());
    cursor.select(QTextCursor::Document);
    cursor.beginEditBlock();
    cursor.insertText(content);
    cursor.endEditBlock();
    editor->setModified(true);
    saveTab(editor);
    emit statusMessage(QStringLiteral("Applied assistant file %1").arg(relativePath));
}

QString ProjectsPage::currentCode() const
{
    CodeEditor* editor = currentEditor();
    return editor ? editor->toPlainText() : QString();
}

QString ProjectsPage::currentDiagnosticsText() const
{
    QStringList lines;
    for (int row = 0; row < m_problems->topLevelItemCount(); ++row) {
        const QTreeWidgetItem* item = m_problems->topLevelItem(row);
        lines.append(QStringLiteral("%1:%2: %3 %4")
                         .arg(item->text(1), item->text(2), item->text(0), item->text(3)));
        if (lines.size() >= 20)
            break;
    }
    return lines.join(QLatin1Char('\n'));
}

} // namespace quanta::desktop
