#pragma once

#include "ai/AiTypes.h"

#include <QJsonObject>
#include <QSqlDatabase>
#include <QString>
#include <optional>

namespace quanta::desktop::ai {

struct CachedNarrative
{
    QJsonObject value;
    Provenance provenance;
};

/// Running totals for one session, persisted so a restart cannot reset a
/// budget the user set (PRD section 7).
struct UsageTotals
{
    int requests = 0;
    int cachedRequests = 0;
    int failedRequests = 0;
    int promptTokens = 0;
    int completionTokens = 0;
    double cost = 0.0;

    QJsonObject toJson() const;
};

struct Limits
{
    double maxCostPerSimulation = 1.0;
    int maxRequestsPerHour = 120;
    int maxEventsPerSession = 40;

    QJsonObject toJson() const;
    static Limits fromJson(const QJsonObject& object);
};

/// SQLite-backed artifact store. Caching is what makes a replay reproducible
/// without a provider: a cached narrative is the artifact, and a cache hit
/// never calls out.
class AiCache
{
public:
    ~AiCache();

    bool open(const QString& path, QString* error = nullptr);
    void close();
    bool isOpen() const { return m_db.isValid() && m_db.isOpen(); }

    std::optional<CachedNarrative> find(const QString& runId, const QString& eventId,
                                        const QString& provider, const QString& model,
                                        const QString& promptVersion, const QString& inputHash);
    bool store(const QString& runId, const QString& eventId, const QJsonObject& value,
               const Provenance& provenance);

    /// Drop everything for one run, for a user who wants a clean regeneration.
    bool clearRun(const QString& runId);
    bool clearAll();
    int count() const;

    UsageTotals totals() const { return m_totals; }
    void recordRequest(const Usage& usage, double cost);
    void recordCacheHit();
    void recordFailure();
    bool loadTotals();
    bool saveTotals();

    /// Requests in the last hour, for the rate limit.
    int requestsInLastHour() const;

private:
    bool exec(const QString& statement);

    QSqlDatabase m_db;
    QString m_connectionName;
    UsageTotals m_totals;
};

} // namespace quanta::desktop::ai
