#pragma once

#include <QJsonObject>
#include <QObject>
#include <QString>

class QTimer;

namespace quanta::desktop {

class ApiClient;
class AuthManager;
class OfflineStore;
class Settings;
class WorkspaceManager;

class SyncManager : public QObject
{
    Q_OBJECT
public:
    enum class Resolution { MergeSafely, KeepLocal, KeepServer };

    explicit SyncManager(ApiClient& api, AuthManager& auth, WorkspaceManager& workspace,
                         OfflineStore& offline, Settings& settings, QObject* parent = nullptr);

    void start();
    void stop();
    void requestSync();

    bool online() const;
    bool syncing() const;
    bool conflictPending() const;
    QString statusText() const;
    int pendingChanges() const;

    void resolveConflict(Resolution resolution);

    static QJsonObject mergeStates(const QJsonObject& local, const QJsonObject& remote);

signals:
    void onlineChanged(bool online);
    void syncStateChanged();
    void conflictDetected(const QString& reason, const QJsonObject& local, const QJsonObject& remote);
    void notice(const QString& message);
    void submissionsSynced(int count);

private:
    void checkHealth();
    void beginWorkspaceSync();
    void fetchRemote();
    void pushLocal();
    void adoptRemote(const QJsonObject& state, int version);
    void raiseConflict(const QString& reason, const QJsonObject& remote);
    void syncSubmissions();
    void scheduleSync(int delayMs);
    void updateStatus();
    QString accountId() const;
    bool canSyncAccount() const;

    ApiClient& m_api;
    AuthManager& m_auth;
    WorkspaceManager& m_workspace;
    OfflineStore& m_offline;
    Settings& m_settings;
    QTimer* m_healthTimer = nullptr;
    QTimer* m_syncTimer = nullptr;
    QTimer* m_submissionTimer = nullptr;
    bool m_started = false;
    bool m_syncing = false;
    bool m_conflict = false;
    bool m_remoteFetched = false;
    int m_remoteVersion = 0;
    QJsonObject m_remoteState;
    QString m_conflictReason;
    QString m_status;
    int m_merges = 0;
};

} // namespace quanta::desktop