#pragma once

#include <QByteArray>
#include <QJsonObject>
#include <QString>
#include <QStringList>

namespace quanta::desktop::ai {

/// How much simulation context may leave the machine (PRD section 65).
enum class Sharing { Minimal, Contextual, Full };

/// How much of the newsroom is written by a model (PRD section 67).
enum class Budget { Free, Efficient, Realistic, Maximum };

/// Where a narrative came from. The inspector shows this verbatim, so a
/// reader can always tell a generated article from the engine's own text.
enum class Origin { Deterministic, Model, Cache };

struct ProviderConfig
{
    QString id;                 ///< "mock", "openai", "ollama"
    QString displayName;
    QString baseUrl;
    QString model;
    QString credentialKey;      ///< CredentialStore key; never the key itself.
    double temperature = 0.2;
    int maxTokens = 700;
    int timeoutMs = 45000;
    bool requestJsonMode = true;
    /// Cost per million tokens, user-supplied. Local models stay at zero, and
    /// nothing is hardcoded: published prices go stale and a wrong number here
    /// would be shown to the user as if it were fact.
    double inputCostPerMillion = 0.0;
    double outputCostPerMillion = 0.0;

    bool cloud() const { return id != QLatin1String("mock") && id != QLatin1String("ollama"); }
};

struct Usage
{
    int promptTokens = 0;
    int completionTokens = 0;

    int total() const { return promptTokens + completionTokens; }
    double cost(const ProviderConfig& config) const
    {
        return promptTokens / 1e6 * config.inputCostPerMillion
             + completionTokens / 1e6 * config.outputCostPerMillion;
    }
};

/// One structured generation. `schema` is advisory: the reply is parsed and
/// validated locally whatever the provider claims to support.
struct GenerationRequest
{
    QString systemPrompt;
    QString userPrompt;
    QString schemaName;
    QJsonObject schema;
};

struct GenerationResult
{
    bool ok = false;
    QJsonObject value;          ///< Parsed object, when ok.
    QString raw;                ///< Text as returned, after think/fence stripping.
    QString error;
    Usage usage;
    int latencyMs = 0;
    bool retryable = false;     ///< Timeout or 5xx, as opposed to a bad reply.
};

/// Everything needed to reproduce a generation (PRD section 36).
struct Provenance
{
    QString provider;
    QString model;
    QString promptVersion;
    QString inputHash;
    QString generatedAt;
    double temperature = 0.0;

    QJsonObject toJson() const
    {
        return QJsonObject{{QStringLiteral("provider"), provider},
                           {QStringLiteral("model"), model},
                           {QStringLiteral("prompt_version"), promptVersion},
                           {QStringLiteral("input_hash"), inputHash},
                           {QStringLiteral("generated_at"), generatedAt},
                           {QStringLiteral("temperature"), temperature}};
    }
};

} // namespace quanta::desktop::ai
