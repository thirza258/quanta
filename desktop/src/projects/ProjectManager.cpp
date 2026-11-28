#include "projects/ProjectManager.h"

#include "app/Paths.h"
#include "execution/ExecutionManager.h"
#include "projects/CompilerDetector.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "workspace/WorkspaceManager.h"

#include <QDateTime>
#include <QDir>
#include <QDirIterator>
#include <QFile>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QRegularExpression>
#include <QSaveFile>
#include <QSet>

namespace quanta::desktop {

namespace {

constexpr int kProjectFormatVersion = 1;
constexpr auto kManifest = ".qproject";

QString templateFor(const QString& language)
{
    if (language == QLatin1String("python")) {
        return QStringLiteral(
            "\"\"\"Quanta strategy workspace.\n\n"
            "Run this file from the desktop editor. Execution is isolated from the\n"
            "main application process.\n\"\"\"\n\n"
            "from statistics import mean\n\n\n"
            "prices = [100.0, 101.2, 100.4, 102.1, 103.4, 102.8, 104.2, 105.0]\n"
            "returns = [(b - a) / a for a, b in zip(prices, prices[1:])]\n"
            "volatility = (mean([abs(r) for r in returns]) * (252 ** 0.5)) * 100\n"
            "print(f\"Observed annualized volatility: {volatility:.2f}%\")\n");
    }
    if (language == QStringLiteral("c")) {
        return QStringLiteral(
            "#include <math.h>\n"
            "#include <stdio.h>\n\n"
            "int main(void) {\n"
            "    const double returns[] = {0.012, -0.004, 0.008, 0.021, -0.009};\n"
            "    double sum = 0.0;\n"
            "    for (size_t i = 0; i < sizeof(returns) / sizeof(returns[0]); ++i)\n"
            "        sum += returns[i] * returns[i];\n"
            "    const double rms = sqrt(sum / (sizeof(returns) / sizeof(returns[0])));\n"
            "    printf(\"RMS return: %.4f\\n\", rms);\n"
            "    return 0;\n"
            "}\n");
    }
    return QStringLiteral(
        "#include <cmath>\n"
        "#include <cstdio>\n"
        "#include <vector>\n\n"
        "int main() {\n"
        "    const std::vector<double> returns{0.012, -0.004, 0.008, 0.021, -0.009};\n"
        "    double sum = 0.0;\n"
        "    for (double value : returns)\n"
        "        sum += value * value;\n"
        "    std::printf(\"RMS return: %.4f\\n\", std::sqrt(sum / returns.size()));\n"
        "    return 0;\n"
        "}\n");
}

QString entryFor(const QString& language)
{
    if (language == QLatin1String("python"))
        return QStringLiteral("main.py");
    if (language == QLatin1String("c"))
        return QStringLiteral("main.c");
    return QStringLiteral("main.cpp");
}

QString slugFor(const QString& name)
{
    QString slug = JsonUtil::safeFileName(name.toLower(), QStringLiteral("project"));
    slug.replace(QRegularExpression(QStringLiteral("[^a-z0-9._-]+")), QStringLiteral("-"));
    while (slug.contains(QStringLiteral("--")))
        slug.replace(QStringLiteral("--"), QStringLiteral("-"));
    slug = slug.left(48).trimmed();
    if (slug.isEmpty())
        slug = QStringLiteral("project");
    return slug;
}

} // namespace

ProjectManager::ProjectManager(Settings& settings, WorkspaceManager& workspace,
                               ExecutionManager& execution, QObject* parent)
    : QObject(parent)
    , m_settings(settings)
    , m_workspace(workspace)
    , m_execution(execution)
{
    connect(&m_execution, &ExecutionManager::jobOutput, this, &ProjectManager::onJobOutput);
    connect(&m_execution, &ExecutionManager::jobFinished, this, &ProjectManager::onJobFinished);
}

void ProjectManager::refresh()
{
    m_workspaceProjects.clear();
    if (m_workspace.isOpen()) {
        const QDir root(Paths::projectsDir(m_workspace.root()));
        const QFileInfoList directories =
            root.entryInfoList(QDir::Dirs | QDir::NoDotAndDotDot, QDir::Name);
        for (const QFileInfo& directory : directories) {
            const QString manifest = QDir(directory.absoluteFilePath()).filePath(QString::fromLatin1(kManifest));
            if (!QFileInfo::exists(manifest))
                continue;
            QString error;
            const ProjectInfo info = parseProject(manifest, false, &error);
            if (info.id.isEmpty()) {
                Logger::warning(QStringLiteral("projects"), QStringLiteral("Skipped an invalid project."),
                                {{QStringLiteral("path"), manifest}, {QStringLiteral("reason"), error}});
                continue;
            }
            m_workspaceProjects.append(info);
        }
    }
    if (!m_currentId.isEmpty() && project(m_currentId).id.isEmpty()) {
        m_currentId.clear();
        emit currentChanged(QString());
    }
    emit projectsChanged();
}

QVector<ProjectInfo> ProjectManager::projects() const
{
    QVector<ProjectInfo> result = m_workspaceProjects;
    for (const ProjectInfo& external : m_externalProjects)
        result.append(external);
    return result;
}

ProjectInfo ProjectManager::project(const QString& id) const
{
    for (const ProjectInfo& info : m_workspaceProjects) {
        if (info.id == id)
            return info;
    }
    return m_externalProjects.value(id);
}

QStringList ProjectManager::projectFiles(const QString& id) const
{
    const ProjectInfo info = project(id);
    if (info.directory.isEmpty())
        return {};
    QStringList files;
    QDirIterator iterator(info.directory, QDir::Files | QDir::NoDotAndDotDot | QDir::Hidden,
                          QDirIterator::Subdirectories);
    while (iterator.hasNext()) {
        const QString path = iterator.next();
        const QString relative = QDir(info.directory).relativeFilePath(path);
        if (relative.startsWith(QStringLiteral("build/")) || relative.startsWith(QStringLiteral(".git/")))
            continue;
        if (relative == QLatin1String(kManifest))
            continue;
        if (QFileInfo(path).size() > 5 * 1024 * 1024)
            continue;
        files.append(relative);
        if (files.size() > 2000)
            break;
    }
    files.sort(Qt::CaseInsensitive);
    return files;
}

QString ProjectManager::currentProjectId() const { return m_currentId; }

void ProjectManager::setCurrentProject(const QString& id)
{
    if (m_currentId == id)
        return;
    m_currentId = id;
    emit currentChanged(id);
}

bool ProjectManager::createProject(const QString& name, const QString& language,
                                   const QString& templateId, QString* error)
{
    QString normalized = language.toLower();
    if (normalized == QLatin1String("c++"))
        normalized = QStringLiteral("cpp");
    if (normalized != QLatin1String("python") && normalized != QLatin1String("c")
        && normalized != QLatin1String("cpp")) {
        if (error)
            *error = QStringLiteral("Choose Python, C, or C++ for the project.");
        return false;
    }
    if (!m_workspace.isOpen()) {
        if (error)
            *error = QStringLiteral("Open a workspace before creating a project.");
        return false;
    }
    const QString base = Paths::projectsDir(m_workspace.root());
    QString slug = slugFor(name);
    QString directory = QDir(base).filePath(slug);
    int suffix = 2;
    while (QFileInfo::exists(directory)) {
        directory = QDir(base).filePath(QStringLiteral("%1-%2").arg(slug).arg(suffix++));
    }
    if (!QDir().mkpath(directory)) {
        if (error)
            *error = QStringLiteral("Unable to create the project folder.");
        return false;
    }
    ProjectInfo info;
    info.id = JsonUtil::uuid();
    info.name = name.trimmed().isEmpty() ? QStringLiteral("Untitled project") : name.trimmed();
    info.language = normalized;
    info.directory = directory;
    info.entry = entryFor(normalized);
    info.createdAt = JsonUtil::nowIso();
    info.updatedAt = info.createdAt;

    QString entryContent = templateFor(normalized);
    Q_UNUSED(templateId)
    QFile entry(QDir(directory).filePath(info.entry));
    if (!entry.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        if (error)
            *error = QStringLiteral("Unable to write the project entry file.");
        return false;
    }
    entry.write(entryContent.toUtf8());
    entry.close();

    QFile readme(QDir(directory).filePath(QStringLiteral("README.md")));
    if (readme.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        readme.write(QStringLiteral("# %1\n\nA Quanta Desktop %2 project.\n\n"
                                    "Build and run it with the desktop workspace. Native code is compiled "
                                    "and executed outside the main application process.\n")
                         .arg(info.name, normalized.toUpper())
                         .toUtf8());
        readme.close();
    }
    if (!writeManifest(info, error)) {
        QDir(directory).removeRecursively();
        return false;
    }
    refresh();
    setCurrentProject(info.id);
    Logger::info(QStringLiteral("projects"), QStringLiteral("Project created."),
                 {{QStringLiteral("id"), info.id}, {QStringLiteral("language"), info.language}});
    return true;
}

bool ProjectManager::openProjectFile(const QString& path, QString* error)
{
    QJsonObject metadata;
    if (!validateProjectFile(path, &metadata, error))
        return false;
    const ProjectInfo info = parseProject(path, true, error);
    if (info.id.isEmpty())
        return false;
    m_externalProjects.insert(info.id, info);
    setCurrentProject(info.id);
    emit projectsChanged();
    return true;
}

bool ProjectManager::validateProjectFile(const QString& path, QJsonObject* metadata, QString* error) const
{
    QFileInfo fileInfo(path);
    if (!fileInfo.exists() || !fileInfo.isFile()) {
        if (error)
            *error = QStringLiteral("The project file does not exist.");
        return false;
    }
    if (fileInfo.suffix().compare(QLatin1String("qproject"), Qt::CaseInsensitive) != 0) {
        if (error)
            *error = QStringLiteral("Quanta projects use the .qproject extension.");
        return false;
    }
    if (fileInfo.size() > 1024 * 1024) {
        if (error)
            *error = QStringLiteral("The project file is unexpectedly large.");
        return false;
    }
    QJsonDocument document;
    if (!JsonUtil::readFile(path, &document, error))
        return false;
    if (!document.isObject()) {
        if (error)
            *error = QStringLiteral("The project file is not valid JSON.");
        return false;
    }
    const QJsonObject object = document.object();
    if (JsonUtil::stringOr(object.value(QStringLiteral("format"))) != QLatin1String("quanta-project")) {
        if (error)
            *error = QStringLiteral("This file is not a Quanta project.");
        return false;
    }
    const int version = object.value(QStringLiteral("version")).toInt(-1);
    if (version < 1 || version > kProjectFormatVersion) {
        if (error)
            *error = QStringLiteral("This project uses format version %1; this build supports version %2.")
                         .arg(version)
                         .arg(kProjectFormatVersion);
        return false;
    }
    const QString entry = JsonUtil::stringOr(object.value(QStringLiteral("entry")));
    if (!isValidRelativePath(entry)
        || !QFileInfo::exists(QDir(fileInfo.absolutePath()).filePath(entry))) {
        if (error)
            *error = QStringLiteral("The project entry file is missing or unsafe.");
        return false;
    }
    const QString language = JsonUtil::stringOr(object.value(QStringLiteral("language")));
    if (language != QLatin1String("python") && language != QLatin1String("c")
        && language != QLatin1String("cpp")) {
        if (error)
            *error = QStringLiteral("The project declares an unsupported language.");
        return false;
    }
    if (metadata)
        *metadata = object;
    return true;
}

bool ProjectManager::deleteProject(const QString& id, QString* error)
{
    const ProjectInfo info = project(id);
    if (info.id.isEmpty()) {
        if (error)
            *error = QStringLiteral("The project could not be found.");
        return false;
    }
    if (info.external) {
        m_externalProjects.remove(id);
    } else {
        const QString projectsRoot = QDir(Paths::projectsDir(m_workspace.root())).absolutePath();
        const QString directory = QFileInfo(info.directory).absoluteFilePath();
        if (!directory.startsWith(projectsRoot + QLatin1Char('/'))) {
            if (error)
                *error = QStringLiteral("Refusing to delete a folder outside the workspace.");
            return false;
        }
        if (!QDir(directory).removeRecursively()) {
            if (error)
                *error = QStringLiteral("Unable to delete the project folder.");
            return false;
        }
    }
    if (m_currentId == id) {
        m_currentId.clear();
        emit currentChanged(QString());
    }
    refresh();
    return true;
}

QString ProjectManager::readFile(const QString& projectId, const QString& relativePath,
                                 QString* error, qint64 maxBytes) const
{
    const ProjectInfo info = project(projectId);
    if (!isValidRelativePath(relativePath)) {
        if (error)
            *error = QStringLiteral("The file path is not safe.");
        return {};
    }
    const QString path = QDir(info.directory).filePath(relativePath);
    const QFileInfo fileInfo(path);
    if (!fileInfo.exists() || !fileInfo.isFile()) {
        if (error)
            *error = QStringLiteral("The file could not be found.");
        return {};
    }
    if (fileInfo.size() > maxBytes) {
        if (error)
            *error = QStringLiteral("The file is too large to open in the editor.");
        return {};
    }
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        if (error)
            *error = QStringLiteral("Unable to read the file.");
        return {};
    }
    const QByteArray data = file.readAll();
    if (data.contains('\0')) {
        if (error)
            *error = QStringLiteral("Binary files cannot be opened in the code editor.");
        return {};
    }
    return QString::fromUtf8(data);
}

bool ProjectManager::saveFile(const QString& projectId, const QString& relativePath,
                              const QString& content, QString* error)
{
    const ProjectInfo info = project(projectId);
    if (info.id.isEmpty()) {
        if (error)
            *error = QStringLiteral("The project could not be found.");
        return false;
    }
    if (!isValidRelativePath(relativePath)) {
        if (error)
            *error = QStringLiteral("Use a relative path inside the project.");
        return false;
    }
    const QString path = QDir(info.directory).filePath(relativePath);
    QString parent = QFileInfo(path).absolutePath();
    if (!QDir().mkpath(parent)) {
        if (error)
            *error = QStringLiteral("Unable to create the file folder.");
        return false;
    }
    QSaveFile file(path);
    if (!file.open(QIODevice::WriteOnly)) {
        if (error)
            *error = QStringLiteral("Unable to write the file.");
        return false;
    }
    file.write(content.toUtf8());
    if (!file.commit()) {
        if (error)
            *error = QStringLiteral("Unable to save the file.");
        return false;
    }
    if (!info.external)
        m_workspace.markDirty(true);
    return true;
}

QString ProjectManager::build(const QString& projectId, bool sanitize, QString* error)
{
    const ProjectInfo info = project(projectId);
    if (info.id.isEmpty()) {
        if (error)
            *error = QStringLiteral("Open a project before building.");
        return {};
    }
    const QString buildDirectory = QDir(info.directory).filePath(QStringLiteral("build"));
    if (!QDir().mkpath(buildDirectory)) {
        if (error)
            *error = QStringLiteral("Unable to create the build folder.");
        return {};
    }
    const QString binary = binaryPath(info);

    BuildContext context;
    context.projectId = projectId;
    context.binary = binary;
    context.projectDirectory = info.directory;
    context.sanitize = sanitize;
    context.startedAt = QDateTime::currentMSecsSinceEpoch();

    if (info.language == QLatin1String("python")) {
        const QString python = m_execution.pythonPath();
        if (python.isEmpty()) {
            if (error)
                *error = QStringLiteral("No Python runtime was found. Set it in Settings → Execution.");
            return {};
        }
        ExecutionOptions options;
        options.workingDirectory = info.directory;
        options.limits.timeoutMs = 15000;
        options.limits.memoryBytes = 512LL * 1024 * 1024;
        options.limits.restricted = true;
        options.isolateEnvironment = true;
        options.label = QStringLiteral("Check %1").arg(info.name);
        const QString jobId = m_execution.runProgram(
            python, {QStringLiteral("-I"), QStringLiteral("-B"), QStringLiteral("-m"),
                     QStringLiteral("py_compile"), info.entry},
            options, nullptr);
        context.pendingRun = false;
        m_builds.insert(jobId, context);
        emit buildStarted(projectId, jobId);
        return jobId;
    }

    const QString compiler = CompilerDetector::findCompiler(
        info.language, info.language == QLatin1String("c") ? m_settings.cCompilerPath()
                                                            : m_settings.cppCompilerPath());
    if (compiler.isEmpty()) {
        if (error)
            *error = QStringLiteral("No %1 compiler was found. Install one or set its path in Settings → Execution.")
                         .arg(info.language == QLatin1String("c") ? QStringLiteral("C") : QStringLiteral("C++"));
        return {};
    }
    QStringList sources;
    const QStringList extensions = supportedExtensions(info.language);
    QDirIterator iterator(info.directory, QDir::Files | QDir::NoDotAndDotDot | QDir::Hidden,
                          QDirIterator::Subdirectories);
    while (iterator.hasNext()) {
        const QString path = iterator.next();
        const QString relative = QDir(info.directory).relativeFilePath(path);
        if (relative.startsWith(QStringLiteral("build/")) || relative.startsWith(QStringLiteral(".git/")))
            continue;
        if (extensions.contains(QFileInfo(path).suffix().toLower()))
            sources.append(QFileInfo(path).absoluteFilePath());
    }
    sources.removeDuplicates();
    sources.sort(Qt::CaseInsensitive);
    const QString entryPath = QDir(info.directory).filePath(info.entry);
    if (sources.contains(entryPath)) {
        sources.removeAll(entryPath);
        sources.prepend(entryPath);
    }
    if (sources.isEmpty()) {
        if (error)
            *error = QStringLiteral("The project contains no %1 source files.")
                         .arg(info.language == QLatin1String("c") ? QStringLiteral("C") : QStringLiteral("C++"));
        return {};
    }

    const QStringList arguments =
        CompilerDetector::compileArguments(compiler, info.language, sources, binary, sanitize);
    ExecutionOptions options;
    options.workingDirectory = info.directory;
    options.limits.timeoutMs = 180000;
    options.limits.memoryBytes = 2LL * 1024 * 1024 * 1024;
    options.limits.restricted = true;
    options.isolateEnvironment = false;
    options.label = QStringLiteral("Build %1").arg(info.name);

    const QString jobId = m_execution.runProgram(compiler, arguments, options, nullptr);
    m_builds.insert(jobId, context);
    emit buildStarted(projectId, jobId);
    Logger::info(QStringLiteral("projects"), QStringLiteral("Build started."),
                 {{QStringLiteral("project"), projectId}, {QStringLiteral("compiler"), compiler}});
    return jobId;
}

QString ProjectManager::run(const QString& projectId, bool sanitize, QString* error)
{
    const ProjectInfo info = project(projectId);
    if (info.id.isEmpty()) {
        if (error)
            *error = QStringLiteral("Open a project before running it.");
        return {};
    }
    if (info.language == QLatin1String("python")) {
        const QString jobId = build(projectId, sanitize, error);
        if (jobId.isEmpty())
            return {};
        m_builds[jobId].pendingRun = true;
        return jobId;
    }
    const QString jobId = build(projectId, sanitize, error);
    if (jobId.isEmpty())
        return {};
    m_builds[jobId].pendingRun = true;
    return jobId;
}

QString ProjectManager::runBuilt(const QString& projectId, QString* error)
{
    const ProjectInfo info = project(projectId);
    if (info.id.isEmpty()) {
        if (error)
            *error = QStringLiteral("Open a project before running it.");
        return {};
    }
    return startRun(info, error);
}

QString ProjectManager::startRun(const ProjectInfo& project, QString* error)
{
    const QString binary = binaryPath(project);
    ExecutionOptions options;
    options.workingDirectory = project.directory;
    options.limits.timeoutMs = m_settings.executionTimeoutMs();
    options.limits.memoryBytes = static_cast<qint64>(m_settings.memoryLimitMb()) * 1024 * 1024;
    options.limits.restricted = m_settings.sandboxMode() != Settings::SandboxMode::Native;
    options.isolateEnvironment = true;
    options.label = QStringLiteral("Run %1").arg(project.name);

    QString program;
    QStringList arguments;
    if (project.language == QLatin1String("python")) {
        program = m_execution.pythonPath();
        if (program.isEmpty()) {
            if (error)
                *error = QStringLiteral("No Python runtime was found.");
            return {};
        }
        arguments = {QStringLiteral("-I"), QStringLiteral("-B"), QDir(project.directory).filePath(project.entry)};
    } else {
        if (!QFileInfo::exists(binary)) {
            if (error)
                *error = QStringLiteral("Build the project before running it.");
            return {};
        }
        program = binary;
    }
    const QString jobId = m_execution.runProgram(program, arguments, options, nullptr);
    m_runJobs.insert(jobId, project.id);
    emit runStarted(project.id, jobId);
    return jobId;
}

void ProjectManager::onJobOutput(const QString& jobId, const QString& channel, const QString& text)
{
    Q_UNUSED(channel)
    if (m_builds.contains(jobId)) {
        m_builds[jobId].output += text;
        emit buildOutput(m_builds.value(jobId).projectId, text);
    } else if (m_runJobs.contains(jobId)) {
        emit runOutput(m_runJobs.value(jobId), text);
    }
}

void ProjectManager::onJobFinished(const QString& jobId, const ExecutionResult& result)
{
    if (m_builds.contains(jobId)) {
        const BuildContext context = m_builds.take(jobId);
        const QVector<ProjectDiagnostic> foundDiagnostics =
            parseDiagnostics(context.output + result.stdErr + result.stdOut, context.projectDirectory);
        emit diagnostics(context.projectId, foundDiagnostics);
        const bool success = result.success;
        const qint64 duration = result.durationMs;
        emit buildFinished(context.projectId, success, context.output, duration);
        if (!success) {
            if (!result.error.isEmpty() && result.error != QLatin1String("Execution cancelled."))
                emit errorOccurred(result.error);
            return;
        }
        if (context.pendingRun) {
            const ProjectInfo info = project(context.projectId);
            if (!info.id.isEmpty()) {
                QString error;
                if (startRun(info, &error).isEmpty() && !error.isEmpty())
                    emit errorOccurred(error);
            }
        }
        return;
    }
    if (m_runJobs.contains(jobId)) {
        const QString projectId = m_runJobs.take(jobId);
        emit runFinished(projectId, result.success, result.exitCode);
        if (!result.error.isEmpty() && !result.cancelled)
            emit errorOccurred(result.error);
    }
}

ProjectInfo ProjectManager::parseProject(const QString& projectFile, bool external, QString* error) const
{
    QJsonObject metadata;
    if (!validateProjectFile(projectFile, &metadata, error))
        return {};
    ProjectInfo info;
    info.raw = metadata;
    info.external = external;
    info.directory = QFileInfo(projectFile).absolutePath();
    info.id = JsonUtil::stringOr(metadata.value(QStringLiteral("id")));
    if (info.id.isEmpty())
        info.id = JsonUtil::uuid();
    info.name = JsonUtil::stringOr(metadata.value(QStringLiteral("name")), QFileInfo(info.directory).fileName());
    info.language = JsonUtil::stringOr(metadata.value(QStringLiteral("language")));
    info.entry = JsonUtil::stringOr(metadata.value(QStringLiteral("entry")));
    info.createdAt = JsonUtil::stringOr(metadata.value(QStringLiteral("created_at")));
    info.updatedAt = JsonUtil::stringOr(metadata.value(QStringLiteral("updated_at")), info.createdAt);
    return info;
}

bool ProjectManager::writeManifest(const ProjectInfo& project, QString* error)
{
    const QJsonObject metadata{
        {QStringLiteral("format"), QStringLiteral("quanta-project")},
        {QStringLiteral("version"), kProjectFormatVersion},
        {QStringLiteral("id"), project.id},
        {QStringLiteral("name"), project.name},
        {QStringLiteral("language"), project.language},
        {QStringLiteral("entry"), project.entry},
        {QStringLiteral("created_at"), project.createdAt},
        {QStringLiteral("updated_at"), JsonUtil::nowIso()},
        {QStringLiteral("app_version"), QStringLiteral(QUANTA_DESKTOP_VERSION)},
    };
    return JsonUtil::writeFile(QDir(project.directory).filePath(QString::fromLatin1(kManifest)), metadata, error);
}

QVector<ProjectDiagnostic> ProjectManager::parseDiagnostics(const QString& output,
                                                            const QString& projectDirectory) const
{
    QVector<ProjectDiagnostic> diagnostics;
    const QStringList lines = output.split(QLatin1Char('\n'));
    const QRegularExpression gcc(
        QStringLiteral("^(.*?):(\\d+):(\\d+):\\s*(fatal error|error|warning|note):\\s*(.*)$"));
    const QRegularExpression msvc(
        QStringLiteral("^(.*?)\\((\\d+)(?:,(\\d+))?\\):\\s*(fatal error|error|warning|note)\\s*[A-Z]*\\d*:?\\s*(.*)$"),
        QRegularExpression::CaseInsensitiveOption);
    QSet<QString> seen;
    for (const QString& raw : lines) {
        const QString line = raw.trimmed();
        if (line.isEmpty())
            continue;
        QRegularExpressionMatch match = gcc.match(line);
        QString file;
        int lineNumber = 0;
        int column = 0;
        QString severity;
        QString message;
        if (match.hasMatch()) {
            file = match.captured(1);
            lineNumber = match.captured(2).toInt();
            column = match.captured(3).toInt();
            severity = match.captured(4);
            message = match.captured(5);
        } else {
            match = msvc.match(line);
            if (!match.hasMatch())
                continue;
            file = match.captured(1);
            lineNumber = match.captured(2).toInt();
            column = match.captured(3).toInt();
            severity = match.captured(4);
            message = match.captured(5);
        }
        QString relative = file;
        if (file.startsWith(projectDirectory))
            relative = QDir(projectDirectory).relativeFilePath(file);
        const QString key = QStringLiteral("%1:%2:%3:%4").arg(relative).arg(lineNumber).arg(column).arg(message);
        if (seen.contains(key))
            continue;
        seen.insert(key);
        ProjectDiagnostic diagnostic;
        diagnostic.file = relative;
        diagnostic.line = lineNumber;
        diagnostic.column = column;
        diagnostic.severity = severity.toLower();
        diagnostic.message = message;
        diagnostics.append(diagnostic);
        if (diagnostics.size() >= 200)
            break;
    }
    return diagnostics;
}

QStringList ProjectManager::supportedExtensions(const QString& language)
{
    if (language == QLatin1String("python"))
        return {QStringLiteral("py")};
    if (language == QLatin1String("c"))
        return {QStringLiteral("c")};
    return {QStringLiteral("cpp"), QStringLiteral("cc"), QStringLiteral("cxx"),
            QStringLiteral("c++")};
}

bool ProjectManager::isValidRelativePath(const QString& path)
{
    if (path.isEmpty() || path.startsWith(QLatin1Char('/')) || path.startsWith(QLatin1Char('\\')))
        return false;
    if (path.contains(QLatin1Char('\\')) || path.contains(QChar(0)))
        return false;
    if (path.size() > 1 && path.at(1) == QLatin1Char(':'))
        return false;
    const QStringList parts = path.split(QLatin1Char('/'));
    for (const QString& part : parts) {
        if (part.isEmpty() || part == QLatin1String(".") || part == QLatin1String(".."))
            return false;
        if (part.endsWith(QLatin1Char('.')) || part.endsWith(QLatin1Char(' ')))
            return false;
    }
    return true;
}

QString ProjectManager::binaryPath(const ProjectInfo& project)
{
    const QString name = project.language == QLatin1String("python")
        ? QStringLiteral("main")
        : QStringLiteral("quanta-app");
#if defined(Q_OS_WIN)
    return QDir(project.directory).filePath(QStringLiteral("build/%1.exe").arg(name));
#else
    return QDir(project.directory).filePath(QStringLiteral("build/%1").arg(name));
#endif
}

} // namespace quanta::desktop