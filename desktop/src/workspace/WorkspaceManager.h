#pragma once

#include <QJsonObject>
#include <QObject>
#include <QString>
#include <functional>

class QTimer;

namespace quanta::desktop {

class Settings;

class WorkspaceManager : public QObject
{
    Q_OBJECT
public:
    explicit WorkspaceManager(Settings& settings, QObject* parent = nullptr);

    bool initialize(QString* error = nullptr);
    bool openWorkspace(const QString& path, bool createIfMissing, QString* error = nullptr);
    bool createWorkspace(const QString& path, const QString& name, QString* error = nullptr);
    bool changeWorkspace(const QString& path, QString* error = nullptr);

    QString root() const;
    QString name() const;
    QString id() const;
    bool isOpen() const;
    bool isWritable() const;

    QJsonObject state() const;
    void updateState(const std::function<void(QJsonObject&)>& update, bool saveImmediately = false);
    void setStateFromServer(const QJsonObject& state, int version);
    bool saveNow(QString* error = nullptr);

    bool dirty() const;
    int remoteVersion() const;
    QString syncAccountId() const;
    void markSynced(int version, const QString& accountId, const QJsonObject& state);
    void markDirty(bool dirty);

    void markLessonComplete(const QString& lessonId);
    void setLastLesson(const QString& lessonId);
    void setDraft(const QString& lessonId, const QString& draft);
    void recordSubmission(const QString& key, const QJsonObject& submission);
    bool isLessonComplete(const QString& lessonId) const;
    QString lastLesson() const;
    QString draft(const QString& lessonId) const;

    bool exportZip(const QString& destination, QString* error = nullptr);
    bool importZip(const QString& archivePath, const QString& destination, QString* error = nullptr);
    QString backup(QString* error = nullptr);
    bool exportStateJson(const QString& destination, QString* error = nullptr);

    static QJsonObject emptyState();

signals:
    void workspaceChanged();
    void stateChanged();
    void dirtyChanged(bool dirty);
    void saved();
    void errorOccurred(const QString& message);

private:
    bool validateManifest(const QJsonObject& manifest, QString* error) const;
    bool writeManifest(QString* error = nullptr);
    void scheduleSave();
    void loadSyncMetadata();
    void writeSyncMetadata() const;
    QJsonObject normalizedState(const QJsonObject& raw) const;

    Settings& m_settings;
    QString m_root;
    QString m_name;
    QString m_id;
    QString m_createdAt;
    QJsonObject m_state;
    QTimer* m_saveTimer = nullptr;
    int m_remoteVersion = 0;
    bool m_dirty = false;
    bool m_open = false;
    bool m_loading = false;
    QString m_syncAccountId;
};

} // namespace quanta::desktop