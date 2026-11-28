#pragma once

#include <QHash>
#include <QJsonObject>
#include <QObject>
#include <QString>
#include <QStringList>
#include <QVector>

namespace quanta::desktop {

class Settings;
class WorkspaceManager;
class ExecutionManager;
struct ExecutionResult;

struct ProjectInfo
{
    QString id;
    QString name;
    QString language;
    QString directory;
    QString entry;
    QString createdAt;
    QString updatedAt;
    bool external = false;
    QJsonObject raw;
};

struct ProjectDiagnostic
{
    QString file;
    int line = 0;
    int column = 0;
    QString severity;
    QString message;
};

class ProjectManager : public QObject
{
    Q_OBJECT
public:
    explicit ProjectManager(Settings& settings, WorkspaceManager& workspace,
                            ExecutionManager& execution, QObject* parent = nullptr);

    void refresh();
    QVector<ProjectInfo> projects() const;
    ProjectInfo project(const QString& id) const;
    QStringList projectFiles(const QString& id) const;
    QString currentProjectId() const;
    void setCurrentProject(const QString& id);

    bool createProject(const QString& name, const QString& language, const QString& templateId,
                       QString* error = nullptr);
    bool openProjectFile(const QString& path, QString* error = nullptr);
    bool validateProjectFile(const QString& path, QJsonObject* metadata = nullptr,
                             QString* error = nullptr) const;
    bool deleteProject(const QString& id, QString* error = nullptr);

    QString readFile(const QString& projectId, const QString& relativePath,
                     QString* error = nullptr, qint64 maxBytes = 5 * 1024 * 1024) const;
    bool saveFile(const QString& projectId, const QString& relativePath, const QString& content,
                  QString* error = nullptr);

    QString build(const QString& projectId, bool sanitize, QString* error = nullptr);
    QString run(const QString& projectId, bool sanitize, QString* error = nullptr);
    QString runBuilt(const QString& projectId, QString* error = nullptr);

    static QStringList supportedExtensions(const QString& language);
    static bool isValidRelativePath(const QString& path);
    static QString binaryPath(const ProjectInfo& project);

signals:
    void projectsChanged();
    void currentChanged(const QString& projectId);
    void diagnostics(const QString& projectId, const QVector<ProjectDiagnostic>& diagnostics);
    void buildStarted(const QString& projectId, const QString& jobId);
    void buildFinished(const QString& projectId, bool success, const QString& output, qint64 durationMs);
    void buildOutput(const QString& projectId, const QString& text);
    void runStarted(const QString& projectId, const QString& jobId);
    void runOutput(const QString& projectId, const QString& text);
    void runFinished(const QString& projectId, bool success, int exitCode);
    void errorOccurred(const QString& message);

private:
    struct BuildContext
    {
        QString projectId;
        QString output;
        QString binary;
        QString projectDirectory;
        bool pendingRun = false;
        bool sanitize = false;
        qint64 startedAt = 0;
    };

    ProjectInfo parseProject(const QString& projectFile, bool external, QString* error) const;
    bool writeManifest(const ProjectInfo& project, QString* error);
    QVector<ProjectDiagnostic> parseDiagnostics(const QString& output, const QString& projectDirectory) const;
    QString startRun(const ProjectInfo& project, QString* error);
    void onJobOutput(const QString& jobId, const QString& channel, const QString& text);
    void onJobFinished(const QString& jobId, const ExecutionResult& result);

    Settings& m_settings;
    WorkspaceManager& m_workspace;
    ExecutionManager& m_execution;
    QVector<ProjectInfo> m_workspaceProjects;
    QHash<QString, ProjectInfo> m_externalProjects;
    QHash<QString, BuildContext> m_builds;
    QHash<QString, QString> m_runJobs;
    QString m_currentId;
};

} // namespace quanta::desktop