#include "workspace/OfflineStore.h"

#include "app/Paths.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"

#include <QDateTime>
#include <QDir>
#include <QJsonDocument>
#include <QMutexLocker>
#include <QSqlError>
#include <QSqlQuery>
#include <QVariant>

namespace quanta::desktop {

namespace {

QString databaseError(const QSqlQuery& query)
{
    return query.lastError().text().trimmed();
}

} // namespace

OfflineStore::OfflineStore(QObject* parent)
    : QObject(parent)
    , m_connectionName(QStringLiteral("quanta-offline-%1").arg(JsonUtil::uuid()))
{
}

OfflineStore::~OfflineStore()
{
    close();
}

bool OfflineStore::open(const QString& workspaceRoot, QString* error)
{
    close();
    QMutexLocker locker(&m_mutex);
    QString dirError;
    if (!Paths::ensureDir(Paths::cacheSubdir(workspaceRoot), &dirError)) {
        if (error)
            *error = dirError;
        return false;
    }
    m_path = QDir(Paths::cacheSubdir(workspaceRoot)).filePath(QStringLiteral("offline.db"));
    if (!QSqlDatabase::isDriverAvailable(QStringLiteral("QSQLITE"))) {
        if (error)
            *error = QStringLiteral("The Qt SQLite driver is not installed. Offline caching is unavailable.");
        return false;
    }
    m_db = QSqlDatabase::addDatabase(QStringLiteral("QSQLITE"), m_connectionName);
    m_db.setDatabaseName(m_path);
    if (!m_db.open()) {
        if (error)
            *error = QStringLiteral("Unable to open the offline cache: %1").arg(m_db.lastError().text());
        m_db = QSqlDatabase();
        QSqlDatabase::removeDatabase(m_connectionName);
        return false;
    }
    if (!exec(QStringLiteral("PRAGMA journal_mode=WAL"))
        || !exec(QStringLiteral("PRAGMA busy_timeout=5000"))
        || !createSchema(error)) {
        m_db.close();
        m_db = QSqlDatabase();
        QSqlDatabase::removeDatabase(m_connectionName);
        return false;
    }
    Logger::info(QStringLiteral("offline"), QStringLiteral("Offline cache opened."),
                 {{QStringLiteral("path"), m_path}});
    return true;
}

void OfflineStore::close()
{
    QMutexLocker locker(&m_mutex);
    if (m_db.isValid()) {
        m_db.close();
        m_db = QSqlDatabase();
        QSqlDatabase::removeDatabase(m_connectionName);
    }
    m_path.clear();
}

bool OfflineStore::isOpen() const
{
    return m_db.isValid() && m_db.isOpen();
}

QString OfflineStore::databasePath() const
{
    return m_path;
}

bool OfflineStore::exec(const QString& statement)
{
    QSqlQuery query(m_db);
    if (!query.exec(statement)) {
        Logger::warning(QStringLiteral("offline"), QStringLiteral("SQLite statement failed."),
                        {{QStringLiteral("error"), databaseError(query)}});
        return false;
    }
    return true;
}

bool OfflineStore::createSchema(QString* error)
{
    const QStringList statements = {
        QStringLiteral("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"),
        QStringLiteral("CREATE TABLE IF NOT EXISTS courses (id INTEGER PRIMARY KEY CHECK (id = 1), "
                       "json TEXT NOT NULL, fetched_at TEXT NOT NULL)"),
        QStringLiteral("CREATE TABLE IF NOT EXISTS lessons (id TEXT PRIMARY KEY, json TEXT NOT NULL, "
                       "fetched_at TEXT NOT NULL)"),
        QStringLiteral("CREATE TABLE IF NOT EXISTS submissions (id TEXT PRIMARY KEY, kind TEXT NOT NULL, "
                       "entity_id TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL, "
                       "synced INTEGER NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0, error TEXT)"),
        QStringLiteral("CREATE TABLE IF NOT EXISTS certificates (id INTEGER PRIMARY KEY CHECK (id = 1), "
                       "json TEXT NOT NULL, updated_at TEXT NOT NULL)"),
        QStringLiteral("CREATE TABLE IF NOT EXISTS local_experiments (id TEXT PRIMARY KEY, json TEXT NOT NULL, "
                       "updated_at TEXT NOT NULL)"),
    };
    for (const QString& statement : statements) {
        QSqlQuery query(m_db);
        if (!query.exec(statement)) {
            if (error)
                *error = QStringLiteral("Unable to prepare the offline cache: %1").arg(databaseError(query));
            return false;
        }
    }
    setMeta(QStringLiteral("schema_version"), QStringLiteral("1"));
    return true;
}

void OfflineStore::saveCourses(const QJsonArray& courses)
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("INSERT INTO courses (id, json, fetched_at) VALUES (1, ?, ?) "
                                 "ON CONFLICT(id) DO UPDATE SET json = excluded.json, "
                                 "fetched_at = excluded.fetched_at"));
    query.addBindValue(QString::fromUtf8(JsonUtil::compact(QJsonDocument(courses))));
    query.addBindValue(JsonUtil::nowIso());
    if (!query.exec())
        Logger::warning(QStringLiteral("offline"), QStringLiteral("Unable to cache the course catalog."),
                        {{QStringLiteral("error"), databaseError(query)}});
}

QJsonArray OfflineStore::courses() const
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return {};
    QSqlQuery query(m_db);
    if (!query.exec(QStringLiteral("SELECT json FROM courses WHERE id = 1")) || !query.next())
        return {};
    bool ok = false;
    const QJsonDocument document = JsonUtil::parse(query.value(0).toString(), &ok);
    return ok && document.isArray() ? document.array() : QJsonArray();
}

void OfflineStore::saveLesson(const QString& id, const QJsonObject& lesson)
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen() || id.isEmpty())
        return;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("INSERT INTO lessons (id, json, fetched_at) VALUES (?, ?, ?) "
                                 "ON CONFLICT(id) DO UPDATE SET json = excluded.json, "
                                 "fetched_at = excluded.fetched_at"));
    query.addBindValue(id);
    query.addBindValue(QString::fromUtf8(JsonUtil::compact(QJsonDocument(lesson))));
    query.addBindValue(JsonUtil::nowIso());
    if (!query.exec())
        Logger::warning(QStringLiteral("offline"), QStringLiteral("Unable to cache a lesson."),
                        {{QStringLiteral("error"), databaseError(query)}});
}

QJsonObject OfflineStore::lesson(const QString& id) const
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return {};
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("SELECT json FROM lessons WHERE id = ?"));
    query.addBindValue(id);
    if (!query.exec() || !query.next())
        return {};
    bool ok = false;
    const QJsonDocument document = JsonUtil::parse(query.value(0).toString(), &ok);
    return ok && document.isObject() ? document.object() : QJsonObject();
}

QString OfflineStore::addSubmission(const QString& kind, const QString& entityId,
                                    const QJsonObject& payload, QString* error)
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen()) {
        if (error)
            *error = QStringLiteral("The offline cache is not available.");
        return {};
    }
    const QString id = JsonUtil::uuid();
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("INSERT INTO submissions (id, kind, entity_id, payload, created_at) "
                                 "VALUES (?, ?, ?, ?, ?)"));
    query.addBindValue(id);
    query.addBindValue(kind);
    query.addBindValue(entityId);
    query.addBindValue(QString::fromUtf8(JsonUtil::compact(QJsonDocument(payload))));
    query.addBindValue(JsonUtil::nowIso());
    if (!query.exec()) {
        if (error)
            *error = databaseError(query);
        Logger::warning(QStringLiteral("offline"), QStringLiteral("Unable to queue an offline submission."));
        return {};
    }
    emit submissionsChanged(pendingSubmissionCount());
    return id;
}

QVector<OfflineSubmission> OfflineStore::pendingSubmissions(int limit) const
{
    QMutexLocker locker(&m_mutex);
    QVector<OfflineSubmission> result;
    if (!isOpen())
        return result;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("SELECT id, kind, entity_id, payload, created_at, attempts FROM submissions "
                                 "WHERE synced = 0 ORDER BY created_at LIMIT ?"));
    query.addBindValue(qMax(1, limit));
    if (!query.exec())
        return result;
    while (query.next()) {
        OfflineSubmission submission;
        submission.id = query.value(0).toString();
        submission.kind = query.value(1).toString();
        submission.entityId = query.value(2).toString();
        submission.createdAt = query.value(4).toString();
        submission.attempts = query.value(5).toInt();
        bool ok = false;
        const QJsonDocument document = JsonUtil::parse(query.value(3).toString(), &ok);
        if (ok && document.isObject())
            submission.payload = document.object();
        result.append(submission);
    }
    return result;
}

void OfflineStore::markSubmissionSynced(const QString& id)
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("UPDATE submissions SET synced = 1, error = NULL WHERE id = ?"));
    query.addBindValue(id);
    query.exec();
    emit submissionsChanged(pendingSubmissionCount());
}

void OfflineStore::markSubmissionFailed(const QString& id, const QString& error)
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("UPDATE submissions SET attempts = attempts + 1, error = ? WHERE id = ?"));
    query.addBindValue(error.left(500));
    query.addBindValue(id);
    query.exec();
}

void OfflineStore::removeSubmission(const QString& id)
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("DELETE FROM submissions WHERE id = ?"));
    query.addBindValue(id);
    query.exec();
    emit submissionsChanged(pendingSubmissionCount());
}

int OfflineStore::pendingSubmissionCount() const
{
    if (!isOpen())
        return 0;
    QSqlQuery query(m_db);
    if (!query.exec(QStringLiteral("SELECT COUNT(*) FROM submissions WHERE synced = 0")) || !query.next())
        return 0;
    return query.value(0).toInt();
}

void OfflineStore::cacheCertificates(const QJsonArray& certificates)
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("INSERT INTO certificates (id, json, updated_at) VALUES (1, ?, ?) "
                                 "ON CONFLICT(id) DO UPDATE SET json = excluded.json, "
                                 "updated_at = excluded.updated_at"));
    query.addBindValue(QString::fromUtf8(JsonUtil::compact(QJsonDocument(certificates))));
    query.addBindValue(JsonUtil::nowIso());
    query.exec();
}

QJsonArray OfflineStore::certificates() const
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return {};
    QSqlQuery query(m_db);
    if (!query.exec(QStringLiteral("SELECT json FROM certificates WHERE id = 1")) || !query.next())
        return {};
    bool ok = false;
    const QJsonDocument document = JsonUtil::parse(query.value(0).toString(), &ok);
    return ok && document.isArray() ? document.array() : QJsonArray();
}

void OfflineStore::saveLocalExperiment(const QJsonObject& experiment)
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return;
    const QString id = JsonUtil::stringOr(experiment.value(QStringLiteral("id")));
    if (id.isEmpty())
        return;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("INSERT INTO local_experiments (id, json, updated_at) VALUES (?, ?, ?) "
                                 "ON CONFLICT(id) DO UPDATE SET json = excluded.json, "
                                 "updated_at = excluded.updated_at"));
    query.addBindValue(id);
    query.addBindValue(QString::fromUtf8(JsonUtil::compact(QJsonDocument(experiment))));
    query.addBindValue(JsonUtil::nowIso());
    query.exec();
}

QJsonArray OfflineStore::localExperiments() const
{
    QMutexLocker locker(&m_mutex);
    QJsonArray result;
    if (!isOpen())
        return result;
    QSqlQuery query(m_db);
    if (!query.exec(QStringLiteral("SELECT json FROM local_experiments ORDER BY updated_at DESC")))
        return result;
    while (query.next()) {
        bool ok = false;
        const QJsonDocument document = JsonUtil::parse(query.value(0).toString(), &ok);
        if (ok && document.isObject())
            result.append(document.object());
    }
    return result;
}

void OfflineStore::removeLocalExperiment(const QString& id)
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("DELETE FROM local_experiments WHERE id = ?"));
    query.addBindValue(id);
    query.exec();
}

void OfflineStore::setMeta(const QString& key, const QString& value)
{
    if (!isOpen())
        return;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("INSERT INTO meta (key, value) VALUES (?, ?) "
                                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value"));
    query.addBindValue(key);
    query.addBindValue(value);
    query.exec();
}

QString OfflineStore::meta(const QString& key) const
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return {};
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("SELECT value FROM meta WHERE key = ?"));
    query.addBindValue(key);
    if (!query.exec() || !query.next())
        return {};
    return query.value(0).toString();
}

void OfflineStore::clearCache()
{
    QMutexLocker locker(&m_mutex);
    if (!isOpen())
        return;
    for (const QString& table : {QStringLiteral("courses"), QStringLiteral("lessons"),
                                 QStringLiteral("certificates")}) {
        QSqlQuery query(m_db);
        query.exec(QStringLiteral("DELETE FROM %1").arg(table));
    }
}

} // namespace quanta::desktop