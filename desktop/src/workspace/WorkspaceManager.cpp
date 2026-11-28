#include "workspace/WorkspaceManager.h"

#include "app/Paths.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "workspace/Archive.h"

#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QSaveFile>
#include <QSet>
#include <QTimer>
#include <QUuid>

namespace quanta::desktop {

namespace {
constexpr int kWorkspaceFormatVersion = 1;
constexpr auto kManifestName = "workspace.json";
constexpr auto kStateName = "state.json";
constexpr auto kSyncName = ".sync.json";
}

WorkspaceManager::WorkspaceManager(Settings& settings, QObject* parent)
    : QObject(parent)
    , m_settings(settings)
{
    m_saveTimer = new QTimer(this);
    m_saveTimer->setSingleShot(true);
    m_saveTimer->setInterval(350);
    connect(m_saveTimer, &QTimer::timeout, this, [this]() {
        QString error;
        if (!saveNow(&error) && !error.isEmpty())
            emit errorOccurred(error);
    });
}

bool WorkspaceManager::initialize(QString* error)
{
    QString path = m_settings.workspacePath();
    if (path.trimmed().isEmpty())
        path = Paths::defaultWorkspace();
    return openWorkspace(path, true, error);
}

bool WorkspaceManager::openWorkspace(const QString& path, bool createIfMissing, QString* error)
{
    const QString absolute = QDir(path).absolutePath();
    QFileInfo info(absolute);
    if (!info.exists()) {
        if (!createIfMissing) {
            if (error)
                *error = QStringLiteral("The workspace folder does not exist: %1").arg(Paths::displayPath(absolute));
            return false;
        }
        if (!QDir().mkpath(absolute)) {
            if (error)
                *error = QStringLiteral("Unable to create the workspace folder at %1.").arg(Paths::displayPath(absolute));
            return false;
        }
    }
    if (!QFileInfo(absolute).isDir() || !QFileInfo(absolute).isWritable()) {
        if (error)
            *error = QStringLiteral("The workspace folder is not writable: %1").arg(Paths::displayPath(absolute));
        return false;
    }

    const QStringList directories = {
        Paths::projectsDir(absolute), Paths::datasetsDir(absolute), Paths::experimentsDir(absolute),
        Paths::exportsDir(absolute), Paths::reportsDir(absolute), Paths::notebooksDir(absolute),
        Paths::cacheSubdir(absolute), Paths::recoveryDir(absolute), Paths::executionsDir(absolute),
    };
    for (const QString& directory : directories) {
        QString dirError;
        if (!Paths::ensureDir(directory, &dirError)) {
            if (error)
                *error = dirError;
            return false;
        }
    }

    m_root = absolute;
    const QString manifestPath = QDir(absolute).filePath(QString::fromLatin1(kManifestName));
    QJsonObject manifest;
    if (QFileInfo::exists(manifestPath)) {
        QJsonDocument document;
        if (!JsonUtil::readFile(manifestPath, &document, error))
            return false;
        manifest = document.object();
        if (!validateManifest(manifest, error))
            return false;
        m_id = JsonUtil::stringOr(manifest.value(QStringLiteral("id")));
        m_name = JsonUtil::stringOr(manifest.value(QStringLiteral("name")), QFileInfo(absolute).fileName());
        m_createdAt = JsonUtil::stringOr(manifest.value(QStringLiteral("created_at")), JsonUtil::nowIso());
    } else {
        m_id = JsonUtil::uuid();
        m_name = QFileInfo(absolute).fileName();
        if (m_name.isEmpty())
            m_name = QStringLiteral("Quanta workspace");
        m_createdAt = JsonUtil::nowIso();
        if (!writeManifest(error))
            return false;
    }
    if (m_id.isEmpty())
        m_id = JsonUtil::uuid();
    if (m_name.isEmpty())
        m_name = QStringLiteral("Quanta workspace");

    const QString statePath = QDir(absolute).filePath(QString::fromLatin1(kStateName));
    if (QFileInfo::exists(statePath)) {
        QJsonDocument document;
        if (!JsonUtil::readFile(statePath, &document, error))
            return false;
        if (!document.isObject()) {
            if (error)
                *error = QStringLiteral("The workspace state file is not a JSON object.");
            return false;
        }
        m_state = normalizedState(document.object());
    } else {
        m_state = emptyState();
    }

    m_root = absolute;
    m_open = true;
    m_loading = true;
    loadSyncMetadata();
    m_loading = false;
    m_settings.setWorkspacePath(absolute);
    saveNow(nullptr);
    Logger::info(QStringLiteral("workspace"), QStringLiteral("Workspace opened."),
                 {{QStringLiteral("workspace"), m_id}, {QStringLiteral("root"), absolute}});
    emit workspaceChanged();
    emit stateChanged();
    emit dirtyChanged(m_dirty);
    return true;
}

bool WorkspaceManager::createWorkspace(const QString& path, const QString& name, QString* error)
{
    const QString absolute = QDir(path).absolutePath();
    QDir dir(absolute);
    if (dir.exists()) {
        const QStringList entries = dir.entryList(QDir::AllEntries | QDir::NoDotAndDotDot | QDir::Hidden);
        if (!entries.isEmpty()) {
            if (error)
                *error = QStringLiteral("Choose an empty folder for the new workspace.");
            return false;
        }
    } else if (!QDir().mkpath(absolute)) {
        if (error)
            *error = QStringLiteral("Unable to create the workspace folder.");
        return false;
    }
    m_name = name.trimmed().isEmpty() ? QFileInfo(absolute).fileName() : name.trimmed();
    m_id = JsonUtil::uuid();
    m_createdAt = JsonUtil::nowIso();
    m_state = emptyState();
    m_remoteVersion = 0;
    m_dirty = false;
    m_syncAccountId.clear();
    if (!openWorkspace(absolute, true, error))
        return false;
    if (!m_name.isEmpty()) {
        // openWorkspace adopts the folder name; preserve the user's chosen name.
        m_name = name.trimmed().isEmpty() ? m_name : name.trimmed();
        writeManifest();
    }
    return true;
}

bool WorkspaceManager::changeWorkspace(const QString& path, QString* error)
{
    if (m_open)
        saveNow();
    return openWorkspace(path, true, error);
}

QString WorkspaceManager::root() const { return m_root; }
QString WorkspaceManager::name() const { return m_name; }
QString WorkspaceManager::id() const { return m_id; }
bool WorkspaceManager::isOpen() const { return m_open; }

bool WorkspaceManager::isWritable() const
{
    return m_open && Paths::isWritable(m_root);
}

QJsonObject WorkspaceManager::state() const { return m_state; }

void WorkspaceManager::updateState(const std::function<void(QJsonObject&)>& update, bool saveImmediately)
{
    if (!m_open)
        return;
    QJsonObject next = m_state;
    update(next);
    m_state = normalizedState(next);
    if (!m_loading) {
        m_dirty = true;
        writeSyncMetadata();
        emit stateChanged();
        emit dirtyChanged(true);
    }
    if (saveImmediately) {
        m_saveTimer->stop();
        QString error;
        if (!saveNow(&error) && !error.isEmpty())
            emit errorOccurred(error);
    } else {
        scheduleSave();
    }
}

void WorkspaceManager::setStateFromServer(const QJsonObject& state, int version)
{
    if (!m_open)
        return;
    m_loading = true;
    m_state = normalizedState(state);
    m_remoteVersion = version;
    m_dirty = false;
    m_loading = false;
    saveNow(nullptr);
    writeSyncMetadata();
    emit stateChanged();
    emit dirtyChanged(false);
}

bool WorkspaceManager::saveNow(QString* error)
{
    if (!m_open)
        return true;
    const QString statePath = QDir(m_root).filePath(QString::fromLatin1(kStateName));
    if (!JsonUtil::writeFile(statePath, m_state, error))
        return false;
    if (!writeManifest(error))
        return false;
    emit saved();
    return true;
}

bool WorkspaceManager::dirty() const { return m_dirty; }
int WorkspaceManager::remoteVersion() const { return m_remoteVersion; }
QString WorkspaceManager::syncAccountId() const { return m_syncAccountId; }

void WorkspaceManager::markSynced(int version, const QString& accountId, const QJsonObject& state)
{
    m_remoteVersion = version;
    m_syncAccountId = accountId;
    m_dirty = false;
    if (state != m_state) {
        m_state = normalizedState(state);
        saveNow(nullptr);
        emit stateChanged();
    }
    writeSyncMetadata();
    emit dirtyChanged(false);
}

void WorkspaceManager::markDirty(bool dirty)
{
    if (m_dirty == dirty)
        return;
    m_dirty = dirty;
    writeSyncMetadata();
    emit dirtyChanged(dirty);
}

void WorkspaceManager::markLessonComplete(const QString& lessonId)
{
    if (lessonId.isEmpty())
        return;
    updateState([&](QJsonObject& state) {
        QJsonArray completed = state.value(QStringLiteral("completed")).toArray();
        QJsonArray next;
        bool present = false;
        for (const QJsonValue& value : completed) {
            if (!value.isString())
                continue;
            if (value.toString() == lessonId)
                present = true;
            next.append(value);
        }
        if (!present)
            next.append(lessonId);
        state.insert(QStringLiteral("completed"), next);
        state.insert(QStringLiteral("lastLesson"), lessonId);
    });
}

void WorkspaceManager::setLastLesson(const QString& lessonId)
{
    if (lessonId.isEmpty())
        return;
    updateState([&](QJsonObject& state) { state.insert(QStringLiteral("lastLesson"), lessonId); });
}

void WorkspaceManager::setDraft(const QString& lessonId, const QString& draft)
{
    if (lessonId.isEmpty())
        return;
    updateState([&](QJsonObject& state) {
        QJsonObject drafts = state.value(QStringLiteral("drafts")).toObject();
        if (draft.isEmpty())
            drafts.remove(lessonId);
        else
            drafts.insert(lessonId, draft);
        state.insert(QStringLiteral("drafts"), drafts);
    });
}

void WorkspaceManager::recordSubmission(const QString& key, const QJsonObject& submission)
{
    if (key.isEmpty())
        return;
    updateState([&](QJsonObject& state) {
        QJsonObject submissions = state.value(QStringLiteral("submissions")).toObject();
        submissions.insert(key, submission);
        state.insert(QStringLiteral("submissions"), submissions);
    });
}

bool WorkspaceManager::isLessonComplete(const QString& lessonId) const
{
    const QJsonArray completed = m_state.value(QStringLiteral("completed")).toArray();
    for (const QJsonValue& value : completed) {
        if (value.toString() == lessonId)
            return true;
    }
    return false;
}

QString WorkspaceManager::lastLesson() const
{
    return JsonUtil::stringOr(m_state.value(QStringLiteral("lastLesson")), QStringLiteral("0.1"));
}

QString WorkspaceManager::draft(const QString& lessonId) const
{
    return JsonUtil::stringOr(m_state.value(QStringLiteral("drafts")).toObject().value(lessonId));
}

bool WorkspaceManager::exportZip(const QString& destination, QString* error)
{
    if (!m_open) {
        if (error)
            *error = QStringLiteral("No workspace is open.");
        return false;
    }
    saveNow(error);
    return Archive::createZip(destination, m_root, nullptr, error);
}

bool WorkspaceManager::importZip(const QString& archivePath, const QString& destination, QString* error)
{
    const QString target = QDir(destination).absolutePath();
    QFileInfo targetInfo(target);
    if (targetInfo.exists()) {
        const QDir dir(target);
        if (!dir.entryList(QDir::AllEntries | QDir::NoDotAndDotDot | QDir::Hidden).isEmpty()) {
            if (error)
                *error = QStringLiteral("Choose an empty folder to import the workspace into.");
            return false;
        }
    }
    const QString parent = targetInfo.absolutePath();
    if (!QDir().mkpath(parent)) {
        if (error)
            *error = QStringLiteral("Unable to prepare the import destination.");
        return false;
    }
    const QString temporary = parent + QStringLiteral("/.quanta-import-%1").arg(JsonUtil::uuid());
    if (!Archive::extractZip(archivePath, temporary, error, 2LL * 1024 * 1024 * 1024)) {
        QDir(temporary).removeRecursively();
        return false;
    }
    QJsonDocument manifest;
    if (!JsonUtil::readFile(QDir(temporary).filePath(QString::fromLatin1(kManifestName)), &manifest, error)
        || !validateManifest(manifest.object(), error)) {
        QDir(temporary).removeRecursively();
        if (error && error->isEmpty())
            *error = QStringLiteral("The archive is not a Quanta workspace.");
        return false;
    }
    if (targetInfo.exists())
        QDir(target).removeRecursively();
    if (!QDir().rename(temporary, target)) {
        QDir(temporary).removeRecursively();
        if (error)
            *error = QStringLiteral("Unable to move the imported workspace into place.");
        return false;
    }
    return openWorkspace(target, true, error);
}

QString WorkspaceManager::backup(QString* error)
{
    if (!m_open) {
        if (error)
            *error = QStringLiteral("No workspace is open.");
        return {};
    }
    const QString stamp = QDateTime::currentDateTime().toString(QStringLiteral("yyyyMMdd-HHmmss"));
    const QString path = QDir(Paths::exportsDir(m_root))
                             .filePath(QStringLiteral("workspace-backup-%1.zip").arg(stamp));
    if (!exportZip(path, error))
        return {};
    return path;
}

bool WorkspaceManager::exportStateJson(const QString& destination, QString* error)
{
    return JsonUtil::writeFile(destination, m_state, error);
}

QJsonObject WorkspaceManager::emptyState()
{
    return {
        {QStringLiteral("completed"), QJsonArray()},
        {QStringLiteral("lastLesson"), QStringLiteral("0.1")},
        {QStringLiteral("drafts"), QJsonObject()},
        {QStringLiteral("notes"), QJsonArray()},
        {QStringLiteral("experiments"), QJsonArray()},
        {QStringLiteral("submissions"), QJsonObject()},
        {QStringLiteral("examDrafts"), QJsonObject()},
        {QStringLiteral("examAttempts"), QJsonObject()},
        {QStringLiteral("runs"), 0},
    };
}

bool WorkspaceManager::validateManifest(const QJsonObject& manifest, QString* error) const
{
    const QString format = JsonUtil::stringOr(manifest.value(QStringLiteral("format")));
    if (format != QLatin1String("quanta-workspace")) {
        if (error)
            *error = QStringLiteral("This folder does not contain a Quanta workspace manifest.");
        return false;
    }
    const int version = manifest.value(QStringLiteral("version")).toInt(-1);
    if (version < 1 || version > kWorkspaceFormatVersion) {
        if (error)
            *error = QStringLiteral("This workspace uses format version %1, but this build supports up to version %2.")
                         .arg(version)
                         .arg(kWorkspaceFormatVersion);
        return false;
    }
    return true;
}

bool WorkspaceManager::writeManifest(QString* error)
{
    if (m_root.isEmpty())
        return false;
    const QJsonObject manifest{
        {QStringLiteral("format"), QStringLiteral("quanta-workspace")},
        {QStringLiteral("version"), kWorkspaceFormatVersion},
        {QStringLiteral("id"), m_id},
        {QStringLiteral("name"), m_name},
        {QStringLiteral("created_at"), m_createdAt},
        {QStringLiteral("updated_at"), JsonUtil::nowIso()},
        {QStringLiteral("app_version"), QStringLiteral(QUANTA_DESKTOP_VERSION)},
    };
    return JsonUtil::writeFile(QDir(m_root).filePath(QString::fromLatin1(kManifestName)), manifest, error);
}

void WorkspaceManager::scheduleSave()
{
    m_saveTimer->start();
}

void WorkspaceManager::loadSyncMetadata()
{
    m_remoteVersion = 0;
    m_dirty = false;
    m_syncAccountId.clear();
    const QString path = QDir(m_root).filePath(QString::fromLatin1(kSyncName));
    QJsonDocument document;
    if (!JsonUtil::readFile(path, &document))
        return;
    const QJsonObject object = document.object();
    m_remoteVersion = object.value(QStringLiteral("remote_version")).toInt(0);
    m_dirty = object.value(QStringLiteral("dirty")).toBool(false);
    m_syncAccountId = JsonUtil::stringOr(object.value(QStringLiteral("account_id")));
}

void WorkspaceManager::writeSyncMetadata() const
{
    if (m_root.isEmpty())
        return;
    const QJsonObject object{
        {QStringLiteral("account_id"), m_syncAccountId},
        {QStringLiteral("remote_version"), m_remoteVersion},
        {QStringLiteral("dirty"), m_dirty},
        {QStringLiteral("updated_at"), JsonUtil::nowIso()},
    };
    JsonUtil::writeFile(QDir(m_root).filePath(QString::fromLatin1(kSyncName)), object);
}

QJsonObject WorkspaceManager::normalizedState(const QJsonObject& raw) const
{
    QJsonObject state = emptyState();
    if (raw.value(QStringLiteral("completed")).isArray()) {
        QJsonArray completed;
        QSet<QString> seen;
        for (const QJsonValue& value : raw.value(QStringLiteral("completed")).toArray()) {
            if (value.isString() && !seen.contains(value.toString())) {
                seen.insert(value.toString());
                completed.append(value);
            }
        }
        state.insert(QStringLiteral("completed"), completed);
    }
    if (raw.value(QStringLiteral("lastLesson")).isString())
        state.insert(QStringLiteral("lastLesson"), raw.value(QStringLiteral("lastLesson")));
    for (const QString& key : {QStringLiteral("drafts"), QStringLiteral("submissions"),
                               QStringLiteral("examDrafts"), QStringLiteral("examAttempts")}) {
        if (raw.value(key).isObject())
            state.insert(key, raw.value(key));
    }
    for (const QString& key : {QStringLiteral("notes"), QStringLiteral("experiments")}) {
        if (raw.value(key).isArray())
            state.insert(key, raw.value(key));
    }
    if (raw.value(QStringLiteral("runs")).isDouble())
        state.insert(QStringLiteral("runs"), raw.value(QStringLiteral("runs")));
    return state;
}

} // namespace quanta::desktop