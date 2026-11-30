#include "ai/AiService.h"

#include "ai/AiJson.h"
#include "ai/AiProviders.h"
#include "auth/CredentialStore.h"
#include "settings/Settings.h"
#include "system/Logger.h"

#include <QDateTime>
#include <QJsonArray>

namespace quanta::desktop::ai {
namespace {

QString originName(Origin origin)
{
    switch (origin) {
    case Origin::Model:
        return QStringLiteral("model");
    case Origin::Cache:
        return QStringLiteral("cache");
    case Origin::Deterministic:
        break;
    }
    return QStringLiteral("deterministic");
}

} // namespace

QJsonObject Narrative::toJson() const
{
    QJsonArray points;
    for (const QString& point : keyPoints)
        points.append(point);
    QJsonObject object{{QStringLiteral("origin"), originName(origin)},
                       {QStringLiteral("article"), article},
                       {QStringLiteral("key_points"), points},
                       {QStringLiteral("what_to_watch"), whatToWatch},
                       {QStringLiteral("quality"), quality}};
    if (!provenance.model.isEmpty())
        object.insert(QStringLiteral("provenance"), provenance.toJson());
    if (!fallbackReason.isEmpty())
        object.insert(QStringLiteral("fallback_reason"), fallbackReason);
    return object;
}

AiService::AiService(Settings& settings, QObject* parent)
    : QObject(parent)
    , m_settings(settings)
{
    m_config.id = QStringLiteral("mock");
    m_config.displayName = QStringLiteral("Built-in (no model, nothing sent)");
    m_config.model = QStringLiteral("deterministic");
}

AiService::~AiService() = default;

void AiService::setTransport(Transport* transport)
{
    m_transport = transport;
}

bool AiService::openCache(const QString& path, QString* error)
{
    return m_cache.open(path, error);
}

void AiService::setEnabled(bool enabled)
{
    if (m_enabled == enabled)
        return;
    m_enabled = enabled;
    emit statusChanged();
}

void AiService::setProviderConfig(const ProviderConfig& config)
{
    m_config = config;
    emit statusChanged();
}

void AiService::setLimits(const Limits& limits)
{
    m_limits = limits;
    emit statusChanged();
}

void AiService::setSharing(Sharing sharing)
{
    m_sharing = sharing;
    emit statusChanged();
}

std::unique_ptr<Provider> AiService::makeProvider() const
{
    if (m_config.id == QLatin1String("ollama") && m_transport)
        return std::make_unique<OllamaProvider>(m_config, *m_transport);
    if (m_config.id == QLatin1String("openai") && m_transport)
        return std::make_unique<OpenAiCompatibleProvider>(m_config, *m_transport);
    return std::make_unique<MockProvider>();
}

QString AiService::apiKey() const
{
    if (m_config.credentialKey.isEmpty())
        return {};
    // The key lives only in the OS credential store and only in a local for the
    // length of one request. It is never written to settings, the cache, a log
    // or an export.
    const auto secret = CredentialStore::load(m_config.credentialKey);
    return secret ? QString::fromUtf8(*secret) : QString();
}

Narrative AiService::deterministic(const NewsEvent& event)
{
    Narrative narrative;
    narrative.origin = Origin::Deterministic;
    narrative.article = event.summary;
    narrative.quality = qualityForSource(event);
    return narrative;
}

QString AiService::budgetBlock() const
{
    const UsageTotals totals = m_cache.totals();
    if (totals.cost >= m_limits.maxCostPerSimulation) {
        return QStringLiteral("The cost limit of %1 for this simulation has been reached.")
            .arg(m_limits.maxCostPerSimulation, 0, 'f', 2);
    }
    if (m_eventsThisSession >= m_limits.maxEventsPerSession) {
        return QStringLiteral("The limit of %1 generated items this session has been reached.")
            .arg(m_limits.maxEventsPerSession);
    }
    if (m_cache.requestsInLastHour() >= m_limits.maxRequestsPerHour) {
        return QStringLiteral("The limit of %1 requests an hour has been reached.")
            .arg(m_limits.maxRequestsPerHour);
    }
    return {};
}

void AiService::narrate(const QString& runId, const NewsEvent& event, const UniverseFacts& facts,
                        std::function<void(const Narrative&)> done)
{
    auto fallback = [event, done](const QString& reason) {
        Narrative narrative = deterministic(event);
        narrative.fallbackReason = reason;
        if (done)
            done(narrative);
    };

    if (!m_enabled) {
        fallback(QString());
        return;
    }

    const QJsonObject input = narrativeInput(event, facts, m_sharing);
    const QString hash = AiJson::hashInput(input);

    // A cached artifact is the reproducible one. Never regenerate over it: a
    // replay has to show the same words the run showed the first time.
    if (auto cached = m_cache.find(runId, event.id, m_config.id, m_config.model, promptVersion(),
                                   hash)) {
        m_cache.recordCacheHit();
        Narrative narrative;
        narrative.origin = Origin::Cache;
        narrative.article =
            cached->value.value(QStringLiteral("article")).toString();
        for (const QJsonValue& point :
             cached->value.value(QStringLiteral("key_points")).toArray())
            narrative.keyPoints.append(point.toString());
        narrative.whatToWatch =
            cached->value.value(QStringLiteral("what_to_watch")).toString();
        narrative.quality = qualityForSource(event);
        narrative.provenance = cached->provenance;
        emit statusChanged();
        if (done)
            done(narrative);
        return;
    }

    const QString blocked = budgetBlock();
    if (!blocked.isEmpty()) {
        // Over budget disables generation and keeps the simulation running on
        // the engine's own text, which is section 7's requirement.
        setEnabled(false);
        emit budgetExhausted(blocked);
        fallback(blocked);
        return;
    }

    auto provider = makeProvider();
    GenerationRequest request;
    request.systemPrompt = narrativeSystemPrompt();
    request.userPrompt = narrativeUserPrompt(event, facts, m_sharing);
    request.schemaName = QStringLiteral("news_narrative");
    request.schema = narrativeSchema();

    const ProviderConfig config = m_config;
    const QString version = promptVersion();
    // Keep the provider alive for the duration of the asynchronous call.
    auto held = std::shared_ptr<Provider>(provider.release());
    held->generate(
        request, apiKey(),
        [this, held, runId, event, facts, config, version, hash, done,
         fallback](const GenerationResult& result) {
            m_eventsThisSession += 1;
            if (!result.ok) {
                m_cache.recordFailure();
                Logger::warning(QStringLiteral("ai"), QStringLiteral("Generation failed; using engine text"),
                                {{QStringLiteral("reason"), result.error}});
                emit statusChanged();
                fallback(result.error);
                return;
            }
            m_cache.recordRequest(result.usage, result.usage.cost(config));

            const Validation check = validateNarrative(result.value, event, facts);
            if (!check.ok) {
                // A rejected narrative is not an outage. The engine's own text
                // was always correct, so the reader simply gets that.
                m_cache.recordFailure();
                Logger::warning(QStringLiteral("ai"), QStringLiteral("Narrative rejected by validator"),
                                {{QStringLiteral("reason"), check.reason},
                                 {QStringLiteral("event"), event.id}});
                emit statusChanged();
                fallback(check.reason);
                return;
            }

            Provenance provenance;
            provenance.provider = config.id;
            provenance.model = config.model;
            provenance.promptVersion = version;
            provenance.inputHash = hash;
            provenance.temperature = config.temperature;
            provenance.generatedAt =
                QDateTime::currentDateTimeUtc().toString(Qt::ISODate);
            m_cache.store(runId, event.id, result.value, provenance);

            Narrative narrative;
            narrative.origin = Origin::Model;
            narrative.article = result.value.value(QStringLiteral("article")).toString();
            for (const QJsonValue& point :
                 result.value.value(QStringLiteral("key_points")).toArray())
                narrative.keyPoints.append(point.toString());
            narrative.whatToWatch =
                result.value.value(QStringLiteral("what_to_watch")).toString();
            narrative.quality = qualityForSource(event);
            narrative.provenance = provenance;
            emit statusChanged();
            if (done)
                done(narrative);
        });
}

void AiService::listModels(std::function<void(bool, const QStringList&, const QString&)> done)
{
    auto provider = makeProvider();
    auto held = std::shared_ptr<Provider>(provider.release());
    held->listModels(apiKey(),
                     [held, done](bool ok, const QStringList& models, const QString& error) {
                         if (done)
                             done(ok, models, error);
                     });
}

QJsonObject AiService::status() const
{
    const UsageTotals totals = m_cache.totals();
    return QJsonObject{
        {QStringLiteral("enabled"), m_enabled},
        {QStringLiteral("provider"), m_config.id},
        {QStringLiteral("provider_name"), m_config.displayName},
        {QStringLiteral("model"), m_config.model},
        {QStringLiteral("cloud"), m_config.cloud()},
        {QStringLiteral("sharing"), static_cast<int>(m_sharing)},
        {QStringLiteral("prompt_version"), promptVersion()},
        {QStringLiteral("usage"), totals.toJson()},
        {QStringLiteral("limits"), m_limits.toJson()},
        {QStringLiteral("cached_artifacts"), m_cache.count()},
        {QStringLiteral("events_this_session"), m_eventsThisSession},
        {QStringLiteral("blocked"), budgetBlock()}};
}

bool AiService::clearCache()
{
    const bool ok = m_cache.clearAll();
    emit statusChanged();
    return ok;
}

} // namespace quanta::desktop::ai
