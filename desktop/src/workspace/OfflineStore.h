#pragma once

#include <QJsonArray>
#include <QJsonObject>
#include <QMutex>
#include <QObject>
#include <QSqlDatabase>
#include <QString>
#include <QVector>

namespace quanta::desktop {

struct OfflineSubmission
{
    QString id;
    QString kind;
    QString entityId;
    QJsonObject payload;
    QString createdAt;
    int attempts = 0;
};

class OfflineStore : public QObject
{
    Q_OBJECT
public:
    explicit OfflineStore(QObject* parent = nullptr);
    ~OfflineStore() override;

    bool open(const QString& workspaceRoot, QString* error = nullptr);
    void close();
    bool isOpen() const;
    QString databasePath() const;

    void saveCourses(const QJsonArray& courses);
    QJsonArray courses() const;
    void saveLesson(const QString& id, const QJsonObject& lesson);
    QJsonObject lesson(const QString& id) const;

    QString addSubmission(const QString& kind, const QString& entityId, const QJsonObject& payload,
                          QString* error = nullptr);
    QVector<OfflineSubmission> pendingSubmissions(int limit = 50) const;
    void markSubmissionSynced(const QString& id);
    void markSubmissionFailed(const QString& id, const QString& error);
    void removeSubmission(const QString& id);
    int pendingSubmissionCount() const;

    void cacheCertificates(const QJsonArray& certificates);
    QJsonArray certificates() const;

    void saveLocalExperiment(const QJsonObject& experiment);
    QJsonArray localExperiments() const;
    void removeLocalExperiment(const QString& id);

    void setMeta(const QString& key, const QString& value);
    QString meta(const QString& key) const;
    void clearCache();

signals:
    void submissionsChanged(int pending);

private:
    bool createSchema(QString* error);
    bool exec(const QString& statement);
    mutable QMutex m_mutex;
    QSqlDatabase m_db;
    QString m_connectionName;
    QString m_path;
};

} // namespace quanta::desktop