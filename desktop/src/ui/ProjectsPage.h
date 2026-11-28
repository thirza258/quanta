#pragma once

#include <QVector>
#include <QWidget>

#include "app/AppContext.h"
#include "projects/CompilerDetector.h"
#include "projects/ProjectManager.h"
#include "system/CrashRecovery.h"

class QComboBox;
class QLabel;
class QListWidget;
class QPlainTextEdit;
class QPushButton;
class QTabWidget;
class QTreeWidget;
class QTreeWidgetItem;
class QTimer;
class QCheckBox;

namespace quanta::desktop {

class CodeEditor;

class ProjectsPage : public QWidget
{
    Q_OBJECT
public:
    explicit ProjectsPage(const AppContext& context, QWidget* parent = nullptr);

    void refresh();
    void openProject(const QString& projectId, const QString& file = {});
    void saveCurrent();
    void buildCurrent(bool runAfter);
    void newProjectDialog();
    bool restoreRecovery(const RecoveryItem& item);
    void applyAssistantFile(const QString& relativePath, const QString& content);
    QString currentCode() const;
    QString currentDiagnosticsText() const;

signals:
    void statusMessage(const QString& message);

private:
    struct OpenTab
    {
        CodeEditor* editor = nullptr;
        QString relativePath;
    };

    void rebuildProjectList();
    void openProjectInternal(const QString& projectId);
    void refreshFiles();
    void openFile(const QString& relativePath);
    void saveTab(CodeEditor* editor);
    void closeTab(int index);
    void newProject();
    void openExternalProject();
    void deleteProject();
    void newFile();
    void build(bool runAfter);
    void stopBuild();
    void appendOutput(const QString& text);
    void showDiagnostics(const QVector<ProjectDiagnostic>& diagnostics);
    void stashEditor(CodeEditor* editor);
    void refreshCompilerChoices();
    CodeEditor* currentEditor() const;
    QString languageFor(const QString& projectId) const;

    AppContext m_context;
    QListWidget* m_projectList = nullptr;
    QTreeWidget* m_fileTree = nullptr;
    QTabWidget* m_editorTabs = nullptr;
    QPlainTextEdit* m_console = nullptr;
    QTreeWidget* m_problems = nullptr;
    QLabel* m_projectTitle = nullptr;
    QLabel* m_buildStatus = nullptr;
    QComboBox* m_compiler = nullptr;
    QCheckBox* m_sanitizer = nullptr;
    QPushButton* m_buildButton = nullptr;
    QPushButton* m_runButton = nullptr;
    QPushButton* m_stopButton = nullptr;
    QTimer* m_recoveryTimer = nullptr;
    QVector<OpenTab> m_tabs;
    QVector<CompilerInfo> m_compilers;
    QString m_projectId;
    QString m_activeBuildJob;
    QString m_activeRunJob;
    bool m_loading = false;
};

} // namespace quanta::desktop