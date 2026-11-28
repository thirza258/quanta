#include "workspace/SyncManager.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "auth/AuthManager.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "workspace/OfflineStore.h"
#include "workspace/WorkspaceManager.h"

#include <QDateTime>
#include <QJsonArray>
#include <QJsonDocument>
#include <QSet>
#include <QTimer>

namespace quanta::desktop {

namespace {

QString idOf(const QJsonObject& object)
{
    const QString id = JsonUtil::stringOr(object.value(QStringLiteral("id")));
    if (!id.isEmpty())
        return id;
    return JsonUtil::stringOr(object.value(QStringLiteral("lessonId")));
}

QString updatedOf(const QJsonObject& object)
{
    for (const QString& key : {QStringLiteral("updatedAt"), QStringLiteral("updated_at"),
                               QStringLiteral("createdAt"), QStringLiteral("created_at")}) {
        const QString value = JsonUtil::stringOr(object.value(key));
        if (!value.isEmpty())
            return value;
    }
    return {};
}

QJsonArray unionArray(const QJsonArray& local, const QJsonArray& remote, bool preferLocal,
                      bool objects)
{
    QJsonArray result;
    QHash<QString, int> positions;
    auto add = [&](const QJsonValue& value, bool localValue) {
        if (objects && value.isObject()) {
            const QJsonObject object = value.toObject();
            const QString id = idOf(object);
            if (!id.isEmpty() && positions.contains(id)) {
                const int position = positions.value(id);
                const QJsonObject existing = result.at(position).toObject();
                const QString incomingUpdated = updatedOf(object);
                const QString existingUpdated = updatedOf(existing);
                bool takeNew = false;
                if (incomingUpdated.isEmpty() && existingUpdated.isEmpty())
                    takeNew = localValue == preferLocal;
                else if (incomingUpdated.isEmpty())
                    takeNew = false;
                else if (existingUpdated.isEmpty())
                    takeNew = true;
                else
                    takeNew = incomingUpdated > existingUpdated;
                if (takeNew)
                    result.replace(position, object);
                return;
            }
            if (!id.isEmpty())
                positions.insert(id, result.size());
        } else if (!objects) {
            if (result.contains(value))
                return;
        }
        result.append(value);
    };
    for (const QJsonValue& value : local)
        add(value, true);
    for (const QJsonValue& value : remote)
        add(value, false);
    return result;
}

QJsonObject unionObject(const QJsonObject& local, const QJsonObject& remote, bool preferLocal)
{
    QJsonObject result = remote;
    for (auto it = local.constBegin(); it != local.constEnd(); ++it) {
        QJsonValue value = it.value();
        if (value.isObject() && result.value(it.key()).isObject()) {
            const QJsonObject localObject = value.toObject();
            const QJsonObject remoteObject = result.value(it.key()).toObject();
            const QString localUpdated = updatedOf(localObject);
            const QString remoteUpdated = updatedOf(remoteObject);
            if (!localUpdated.isEmpty() && !remoteUpdated.isEmpty() && remoteUpdated > localUpdated)
                continue;
        }
        result.insert(it.key(), value);
    }
    return result;
}

} // namespace

SyncManager::SyncManager(ApiClient& api, AuthManager& auth, WorkspaceManager& workspace,
                         OfflineStore& offline, Settings& settings, QObject* parent)
    : QObject(parent)
    , m_api(api)
    , m_auth(auth)
    , m_workspace(workspace)
    , m_offline(offline)
    , m_settings(settings)
{
    m_healthTimer = new QTimer(this);
    m_healthTimer->setInterval(45000);
    connect(m_healthTimer, &QTimer::timeout, this, &SyncManager::checkHealth);

    m_syncTimer = new QTimer(this);
    m_syncTimer->setSingleShot(true);
    connect(m_syncTimer, &QTimer::timeout, this, &SyncManager::beginWorkspaceSync);

    m_submissionTimer = new QTimer(this);
    m_submissionTimer->setSingleShot(true);
    connect(m_submissionTimer, &QTimer::timeout, this, &SyncManager::syncSubmissions);

    connect(&m_api, &ApiClient::onlineChanged, this, [this](bool online) {
        updateStatus();
        emit onlineChanged(online);
        if (online && canSyncAccount())
            scheduleSync(300);
    });
    connect(&m_api, &ApiClient::apiVersionDetected, this, [this](const QString& version, bool compatible) {
        if (!compatible)
            emit notice(QStringLiteral("This desktop build is not compatible with API %1. Update Quanta Desktop.")
                            .arg(version));
    });
    connect(&m_workspace, &WorkspaceManager::stateChanged, this, [this]() {
        if (canSyncAccount() && m_api.online())
            scheduleSync(1800);
    });
    connect(&m_workspace, &WorkspaceManager::dirtyChanged, this, [this]() { updateStatus(); });
    connect(&m_auth, &AuthManager::authenticated, this, [this](const UserProfile&) {
        m_remoteFetched = false;
        updateStatus();
        scheduleSync(500);
    });
    connect(&m_auth, &AuthManager::signedOut, this, [this]() {
        m_remoteFetched = false;
        m_conflict = false;
        updateStatus();
    });
    connect(&m_offline, &OfflineStore::submissionsChanged, this, [this](int) {
        updateStatus();
        if (canSyncAccount() && m_api.online())
            m_submissionTimer->start(800);
    });
}

void SyncManager::start()
{
    if (m_started)
        return;
    m_started = true;
    m_healthTimer->start();
    checkHealth();
    updateStatus();
}

void SyncManager::stop()
{
    m_started = false;
    m_healthTimer->stop();
    m_syncTimer->stop();
    m_submissionTimer->stop();
}

void SyncManager::requestSync()
{
    if (!m_api.online()) {
        m_api.checkHealth(false);
        emit notice(QStringLiteral("You are offline. Changes are saved locally and will sync when the connection returns."));
        return;
    }
    scheduleSync(0);
}

bool SyncManager::online() const { return m_api.online(); }
bool SyncManager::syncing() const { return m_syncing; }
bool SyncManager::conflictPending() const { return m_conflict; }

QString SyncManager::statusText() const
{
    if (m_conflict)
        return QStringLiteral("Sync paused · conflict needs review");
    if (!canSyncAccount())
        return m_auth.signedIn() ? QStringLiteral("Sign in to sync") : QStringLiteral("Guest · saved locally");
    if (m_syncing)
        return QStringLiteral("Syncing…");
    if (!m_api.online())
        return QStringLiteral("Offline · changes saved locally");
    if (m_workspace.dirty() || m_offline.pendingSubmissionCount() > 0)
        return QStringLiteral("Local changes pending");
    return QStringLiteral("Synced");
}

int SyncManager::pendingChanges() const
{
    return (m_workspace.dirty() ? 1 : 0) + m_offline.pendingSubmissionCount();
}

void SyncManager::checkHealth()
{
    if (!m_started)
        return;
    m_api.checkHealth(false);
}

void SyncManager::scheduleSync(int delayMs)
{
    if (!m_started || !canSyncAccount() || m_conflict)
        return;
    m_syncTimer->start(qMax(0, delayMs));
}

QString SyncManager::accountId() const
{
    return m_auth.signedIn() ? m_auth.user().id : QString();
}

bool SyncManager::canSyncAccount() const
{
    return m_auth.signedIn() && !accountId().isEmpty() && accountId() != QLatin1String("offline");
}

void SyncManager::beginWorkspaceSync()
{
    if (!m_started || m_syncing || !canSyncAccount())
        return;
    if (!m_api.online()) {
        updateStatus();
        return;
    }
    m_syncing = true;
    updateStatus();
    fetchRemote();
}

void SyncManager::fetchRemote()
{
    const QString account = accountId();
    m_api.get(ApiEndpoints::workspace(), [this, account](const ApiResponse& response) {
        if (!response.ok()) {
            m_syncing = false;
            updateStatus();
            if (response.offline())
                emit notice(QStringLiteral("Unable to reach the server. Your work remains saved locally."));
            else
                emit notice(response.actionableMessage());
            return;
        }
        const QJsonObject object = response.object();
        const QJsonValue stateValue = object.value(QStringLiteral("state"));
        const QJsonObject remote = stateValue.isObject() ? stateValue.toObject() : QJsonObject();
        const int version = object.value(QStringLiteral("version")).toInt(0);
        m_remoteState = remote;
        m_remoteVersion = version;
        m_remoteFetched = true;

        const QJsonObject local = m_workspace.state();
        const QString previousAccount = m_workspace.syncAccountId();
        const bool accountChanged = !previousAccount.isEmpty() && previousAccount != account;
        const bool localHasWork = !local.value(QStringLiteral("completed")).toArray().isEmpty()
            || !local.value(QStringLiteral("notes")).toArray().isEmpty()
            || !local.value(QStringLiteral("drafts")).toObject().isEmpty();
        const bool remoteHasWork = version > 0
            || !remote.value(QStringLiteral("completed")).toArray().isEmpty();

        if (accountChanged && localHasWork) {
            m_syncing = false;
            raiseConflict(QStringLiteral("This workspace contains local work from another account."), remote);
            return;
        }
        if (m_workspace.dirty() && remoteHasWork && version != m_workspace.remoteVersion()) {
            m_syncing = false;
            raiseConflict(QStringLiteral("Both this device and your account have changed since the last sync."),
                          remote);
            return;
        }
        if (!m_workspace.dirty()) {
            if (remoteHasWork) {
                adoptRemote(remote, version);
            } else if (localHasWork) {
                m_workspace.markDirty(true);
                pushLocal();
                return;
            } else {
                m_workspace.markSynced(version, account, remote);
            }
            m_syncing = false;
            updateStatus();
            syncSubmissions();
            return;
        }
        // Local changes only, or the server copy was empty.
        if (!remoteHasWork && version == 0) {
            // First sync of local/guest work into an empty account: safe to upload.
        }
        pushLocal();
    }, QStringLiteral("workspace-fetch"));
}

void SyncManager::pushLocal()
{
    if (!canSyncAccount())
        return;
    const int version = qMax(m_workspace.remoteVersion(), m_remoteVersion);
    const QJsonObject local = m_workspace.state();
    const QJsonObject payload{
        {QStringLiteral("version"), m_remoteFetched ? m_remoteVersion : version},
        {QStringLiteral("state"), local},
    };
    m_api.put(ApiEndpoints::workspace(), QJsonDocument(payload), [this, local](const ApiResponse& response) {
        if (response.ok()) {
            const int newVersion = response.object().value(QStringLiteral("version")).toInt();
            m_workspace.markSynced(newVersion, accountId(), local);
            m_remoteVersion = newVersion;
            m_remoteState = local;
            m_syncing = false;
            m_conflict = false;
            updateStatus();
            emit notice(QStringLiteral("Workspace synced."));
            syncSubmissions();
            return;
        }
        if (response.conflict()) {
            m_api.get(ApiEndpoints::workspace(), [this](const ApiResponse& remoteResponse) {
                m_syncing = false;
                if (!remoteResponse.ok()) {
                    updateStatus();
                    emit notice(remoteResponse.actionableMessage());
                    return;
                }
                const QJsonObject object = remoteResponse.object();
                const QJsonObject remote = object.value(QStringLiteral("state")).toObject();
                m_remoteVersion = object.value(QStringLiteral("version")).toInt(0);
                m_remoteState = remote;
                if (remote == m_workspace.state()) {
                    m_workspace.markSynced(m_remoteVersion, accountId(), remote);
                    updateStatus();
                    return;
                }
                raiseConflict(QStringLiteral("The workspace changed in another session before this device could save."),
                              remote);
            }, QStringLiteral("workspace-conflict-refresh"));
            return;
        }
        m_syncing = false;
        updateStatus();
        emit notice(response.actionableMessage());
    }, QStringLiteral("workspace-push"));
}

void SyncManager::adoptRemote(const QJsonObject& state, int version)
{
    m_workspace.setStateFromServer(state, version);
    m_workspace.markSynced(version, accountId(), state);
    Logger::info(QStringLiteral("sync"), QStringLiteral("Adopted the account workspace."),
                 {{QStringLiteral("version"), version}});
}

void SyncManager::raiseConflict(const QString& reason, const QJsonObject& remote)
{
    m_conflict = true;
    m_conflictReason = reason;
    updateStatus();
    Logger::warning(QStringLiteral("sync"), QStringLiteral("Workspace conflict detected."),
                    {{QStringLiteral("reason"), reason}});
    emit conflictDetected(reason, m_workspace.state(), remote);
}

void SyncManager::resolveConflict(Resolution resolution)
{
    if (!m_conflict)
        return;
    const QJsonObject remote = m_remoteState;
    const int version = m_remoteVersion;
    m_conflict = false;
    m_conflictReason.clear();
    if (resolution == Resolution::KeepServer) {
        adoptRemote(remote, version);
        m_syncing = false;
        updateStatus();
        return;
    }
    if (resolution == Resolution::MergeSafely) {
        const QJsonObject merged = mergeStates(m_workspace.state(), remote);
        m_workspace.setStateFromServer(merged, version);
        m_workspace.markDirty(true);
        ++m_merges;
    } else {
        // Keep local: the server version is only used for optimistic concurrency.
    }
    m_remoteFetched = true;
    m_remoteState = remote;
    m_remoteVersion = version;
    m_syncing = true;
    updateStatus();
    pushLocal();
}

void SyncManager::syncSubmissions()
{
    if (!m_api.online() || m_offline.pendingSubmissionCount() == 0)
        return;
    const QVector<OfflineSubmission> pending = m_offline.pendingSubmissions(20);
    if (pending.isEmpty())
        return;
    auto processNext = std::make_shared<std::function<void(int)>>();
    auto synced = std::make_shared<int>(0);
    *processNext = [this, pending, processNext, synced](int index) {
        if (index >= pending.size()) {
            if (*synced > 0) {
                emit submissionsSynced(*synced);
                emit notice(QStringLiteral("%1 queued submission%2 synced.")
                                .arg(*synced)
                                .arg(*synced == 1 ? QString() : QStringLiteral("s")));
            }
            updateStatus();
            return;
        }
        const OfflineSubmission item = pending.at(index);
        QString path;
        if (item.kind == QLatin1String("exercise"))
            path = ApiEndpoints::exercise(item.entityId);
        else if (item.kind == QLatin1String("exam"))
            path = ApiEndpoints::exam(item.entityId);
        else if (item.kind == QLatin1String("capstone"))
            path = ApiEndpoints::capstone(item.entityId);
        else if (item.kind == QLatin1String("analytics"))
            path = ApiEndpoints::analyticsEvent();
        if (path.isEmpty()) {
            m_offline.removeSubmission(item.id);
            (*processNext)(index + 1);
            return;
        }
        m_api.post(path, QJsonDocument(item.payload), [this, item, processNext, synced, index](const ApiResponse& response) {
            if (response.ok() || response.status == 409) {
                m_offline.markSubmissionSynced(item.id);
                ++(*synced);
            } else if (response.offline() || response.status == 429 || response.status >= 500) {
                m_offline.markSubmissionFailed(item.id, response.actionableMessage());
            } else {
                // A permanent validation failure would never succeed on retry.
                m_offline.markSubmissionFailed(item.id, response.actionableMessage());
                m_offline.removeSubmission(item.id);
                Logger::warning(QStringLiteral("sync"), QStringLiteral("Dropped an invalid queued submission."),
                                {{QStringLiteral("kind"), item.kind},
                                 {QStringLiteral("status"), response.status}});
            }
            (*processNext)(index + 1);
        }, QStringLiteral("queued-submission"));
    };
    (*processNext)(0);
}

void SyncManager::updateStatus()
{
    const QString next = statusText();
    if (next == m_status)
        return;
    m_status = next;
    emit syncStateChanged();
}

QJsonObject SyncManager::mergeStates(const QJsonObject& local, const QJsonObject& remote)
{
    QJsonObject merged = remote;
    merged.insert(QStringLiteral("completed"),
                  unionArray(local.value(QStringLiteral("completed")).toArray(),
                             remote.value(QStringLiteral("completed")).toArray(), true, false));
    merged.insert(QStringLiteral("notes"),
                  unionArray(local.value(QStringLiteral("notes")).toArray(),
                             remote.value(QStringLiteral("notes")).toArray(), true, true));
    merged.insert(QStringLiteral("experiments"),
                  unionArray(local.value(QStringLiteral("experiments")).toArray(),
                             remote.value(QStringLiteral("experiments")).toArray(), true, true));
    merged.insert(QStringLiteral("drafts"),
                  unionObject(local.value(QStringLiteral("drafts")).toObject(),
                              remote.value(QStringLiteral("drafts")).toObject(), true));
    merged.insert(QStringLiteral("submissions"),
                  unionObject(local.value(QStringLiteral("submissions")).toObject(),
                              remote.value(QStringLiteral("submissions")).toObject(), true));
    merged.insert(QStringLiteral("examDrafts"),
                  unionObject(local.value(QStringLiteral("examDrafts")).toObject(),
                              remote.value(QStringLiteral("examDrafts")).toObject(), true));
    merged.insert(QStringLiteral("examAttempts"),
                  unionObject(local.value(QStringLiteral("examAttempts")).toObject(),
                              remote.value(QStringLiteral("examAttempts")).toObject(), true));
    const QString localLast = JsonUtil::stringOr(local.value(QStringLiteral("lastLesson")));
    const QString remoteLast = JsonUtil::stringOr(remote.value(QStringLiteral("lastLesson")));
    merged.insert(QStringLiteral("lastLesson"), localLast.isEmpty() ? remoteLast : localLast);
    const int localRuns = local.value(QStringLiteral("runs")).toInt(0);
    const int remoteRuns = remote.value(QStringLiteral("runs")).toInt(0);
    merged.insert(QStringLiteral("runs"), qMax(localRuns, remoteRuns));
    return merged;
}

} // namespace quanta::desktop