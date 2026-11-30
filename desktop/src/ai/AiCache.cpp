#include "ai/AiCache.h"

#include "system/Logger.h"

#include <QDateTime>
#include <QFileInfo>
#include <QDir>
#include <QJsonDocument>
#include <QSqlError>
#include <QSqlQuery>
#include <QUuid>
#include <QVariant>

namespace quanta::desktop::ai {

QJsonObject UsageTotals::toJson() const
{
    return QJsonObject{{QStringLiteral("requests"), requests},
                       {QStringLiteral("cached_requests"), cachedRequests},
                       {QStringLiteral("failed_requests"), failedRequests},
                       {QStringLiteral("prompt_tokens"), promptTokens},
                       {QStringLiteral("completion_tokens"), completionTokens},
                       {QStringLiteral("total_tokens"), promptTokens + completionTokens},
                       {QStringLiteral("cost"), cost}};
}

QJsonObject Limits::toJson() const
{
    return QJsonObject{{QStringLiteral("max_cost_per_simulation"), maxCostPerSimulation},
                       {QStringLiteral("max_requests_per_hour"), maxRequestsPerHour},
                       {QStringLiteral("max_events_per_session"), maxEventsPerSession}};
}

Limits Limits::fromJson(const QJsonObject& object)
{
    Limits limits;
    if (object.contains(QStringLiteral("max_cost_per_simulation")))
        limits.maxCostPerSimulation =
            object.value(QStringLiteral("max_cost_per_simulation")).toDouble(1.0);
    if (object.contains(QStringLiteral("max_requests_per_hour")))
        limits.maxRequestsPerHour =
            object.value(QStringLiteral("max_requests_per_hour")).toInt(120);
    if (object.contains(QStringLiteral("max_events_per_session")))
        limits.maxEventsPerSession =
            object.value(QStringLiteral("max_events_per_session")).toInt(40);
    return limits;
}

AiCache::~AiCache()
{
    close();
}

bool AiCache::exec(const QString& statement)
{
    QSqlQuery query(m_db);
    if (!query.exec(statement)) {
        Logger::warning(QStringLiteral("ai"), QStringLiteral("AI cache statement failed"),
                        {{QStringLiteral("error"), query.lastError().text()}});
        return false;
    }
    return true;
}

bool AiCache::open(const QString& path, QString* error)
{
    close();
    if (!QSqlDatabase::isDriverAvailable(QStringLiteral("QSQLITE"))) {
        if (error)
            *error = QStringLiteral("SQLite is unavailable in this build.");
        return false;
    }
    QDir().mkpath(QFileInfo(path).absolutePath());
    m_connectionName = QStringLiteral("quanta_ai_cache_%1")
                           .arg(QUuid::createUuid().toString(QUuid::WithoutBraces));
    m_db = QSqlDatabase::addDatabase(QStringLiteral("QSQLITE"), m_connectionName);
    m_db.setDatabaseName(path);
    if (!m_db.open()) {
        if (error)
            *error = m_db.lastError().text();
        m_db = QSqlDatabase();
        QSqlDatabase::removeDatabase(m_connectionName);
        m_connectionName.clear();
        return false;
    }
    const bool ready =
        exec(QStringLiteral("PRAGMA journal_mode=WAL"))
        && exec(QStringLiteral("PRAGMA busy_timeout=5000"))
        // No API key, prompt text or account data is stored here: only the
        // generated artifact and what identifies it.
        && exec(QStringLiteral(
            "CREATE TABLE IF NOT EXISTS narratives ("
            "run_id TEXT NOT NULL, event_id TEXT NOT NULL, provider TEXT NOT NULL,"
            "model TEXT NOT NULL, prompt_version TEXT NOT NULL, input_hash TEXT NOT NULL,"
            "value TEXT NOT NULL, generated_at TEXT NOT NULL, temperature REAL NOT NULL,"
            "PRIMARY KEY (run_id, event_id, provider, model, prompt_version, input_hash))"))
        && exec(QStringLiteral("CREATE TABLE IF NOT EXISTS requests ("
                               "id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL)"))
        && exec(QStringLiteral("CREATE TABLE IF NOT EXISTS totals ("
                               "key TEXT PRIMARY KEY, value TEXT NOT NULL)"));
    if (!ready) {
        if (error)
            *error = QStringLiteral("The AI cache schema could not be created.");
        close();
        return false;
    }
    loadTotals();
    return true;
}

void AiCache::close()
{
    if (m_db.isValid()) {
        if (m_db.isOpen())
            m_db.close();
        m_db = QSqlDatabase();
    }
    if (!m_connectionName.isEmpty()) {
        QSqlDatabase::removeDatabase(m_connectionName);
        m_connectionName.clear();
    }
}

std::optional<CachedNarrative> AiCache::find(const QString& runId, const QString& eventId,
                                             const QString& provider, const QString& model,
                                             const QString& promptVersion,
                                             const QString& inputHash)
{
    if (!isOpen())
        return std::nullopt;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral(
        "SELECT value, generated_at, temperature FROM narratives WHERE run_id=? AND event_id=?"
        " AND provider=? AND model=? AND prompt_version=? AND input_hash=?"));
    query.addBindValue(runId);
    query.addBindValue(eventId);
    query.addBindValue(provider);
    query.addBindValue(model);
    query.addBindValue(promptVersion);
    query.addBindValue(inputHash);
    if (!query.exec() || !query.next())
        return std::nullopt;
    CachedNarrative cached;
    cached.value = QJsonDocument::fromJson(query.value(0).toString().toUtf8()).object();
    cached.provenance.provider = provider;
    cached.provenance.model = model;
    cached.provenance.promptVersion = promptVersion;
    cached.provenance.inputHash = inputHash;
    cached.provenance.generatedAt = query.value(1).toString();
    cached.provenance.temperature = query.value(2).toDouble();
    return cached;
}

bool AiCache::store(const QString& runId, const QString& eventId, const QJsonObject& value,
                    const Provenance& provenance)
{
    if (!isOpen())
        return false;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral(
        "INSERT OR REPLACE INTO narratives (run_id, event_id, provider, model, prompt_version,"
        " input_hash, value, generated_at, temperature) VALUES (?,?,?,?,?,?,?,?,?)"));
    query.addBindValue(runId);
    query.addBindValue(eventId);
    query.addBindValue(provenance.provider);
    query.addBindValue(provenance.model);
    query.addBindValue(provenance.promptVersion);
    query.addBindValue(provenance.inputHash);
    query.addBindValue(QString::fromUtf8(QJsonDocument(value).toJson(QJsonDocument::Compact)));
    query.addBindValue(provenance.generatedAt);
    query.addBindValue(provenance.temperature);
    if (!query.exec()) {
        Logger::warning(QStringLiteral("ai"), QStringLiteral("AI narrative could not be cached"),
                        {{QStringLiteral("error"), query.lastError().text()}});
        return false;
    }
    return true;
}

bool AiCache::clearRun(const QString& runId)
{
    if (!isOpen())
        return false;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("DELETE FROM narratives WHERE run_id=?"));
    query.addBindValue(runId);
    return query.exec();
}

bool AiCache::clearAll()
{
    return isOpen() && exec(QStringLiteral("DELETE FROM narratives"));
}

int AiCache::count() const
{
    if (!m_db.isValid() || !m_db.isOpen())
        return 0;
    QSqlQuery query(m_db);
    if (!query.exec(QStringLiteral("SELECT COUNT(*) FROM narratives")) || !query.next())
        return 0;
    return query.value(0).toInt();
}

void AiCache::recordRequest(const Usage& usage, double cost)
{
    m_totals.requests += 1;
    m_totals.promptTokens += usage.promptTokens;
    m_totals.completionTokens += usage.completionTokens;
    m_totals.cost += cost;
    if (isOpen()) {
        QSqlQuery query(m_db);
        query.prepare(QStringLiteral("INSERT INTO requests (at) VALUES (?)"));
        query.addBindValue(QDateTime::currentDateTimeUtc().toString(Qt::ISODate));
        query.exec();
    }
    saveTotals();
}

void AiCache::recordCacheHit()
{
    m_totals.cachedRequests += 1;
    saveTotals();
}

void AiCache::recordFailure()
{
    m_totals.failedRequests += 1;
    saveTotals();
}

bool AiCache::loadTotals()
{
    if (!isOpen())
        return false;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("SELECT value FROM totals WHERE key=?"));
    query.addBindValue(QStringLiteral("usage"));
    if (!query.exec() || !query.next())
        return false;
    const QJsonObject stored =
        QJsonDocument::fromJson(query.value(0).toString().toUtf8()).object();
    m_totals.requests = stored.value(QStringLiteral("requests")).toInt();
    m_totals.cachedRequests = stored.value(QStringLiteral("cached_requests")).toInt();
    m_totals.failedRequests = stored.value(QStringLiteral("failed_requests")).toInt();
    m_totals.promptTokens = stored.value(QStringLiteral("prompt_tokens")).toInt();
    m_totals.completionTokens = stored.value(QStringLiteral("completion_tokens")).toInt();
    m_totals.cost = stored.value(QStringLiteral("cost")).toDouble();
    return true;
}

bool AiCache::saveTotals()
{
    if (!isOpen())
        return false;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("INSERT OR REPLACE INTO totals (key, value) VALUES (?,?)"));
    query.addBindValue(QStringLiteral("usage"));
    query.addBindValue(
        QString::fromUtf8(QJsonDocument(m_totals.toJson()).toJson(QJsonDocument::Compact)));
    return query.exec();
}

int AiCache::requestsInLastHour() const
{
    if (!m_db.isValid() || !m_db.isOpen())
        return 0;
    QSqlQuery query(m_db);
    query.prepare(QStringLiteral("SELECT COUNT(*) FROM requests WHERE at >= ?"));
    query.addBindValue(
        QDateTime::currentDateTimeUtc().addSecs(-3600).toString(Qt::ISODate));
    if (!query.exec() || !query.next())
        return 0;
    return query.value(0).toInt();
}

} // namespace quanta::desktop::ai
