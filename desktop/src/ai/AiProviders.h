#pragma once

#include "ai/AiProvider.h"

namespace quanta::desktop::ai {

/// Any server speaking /v1/chat/completions: OpenAI, OpenRouter, LM Studio,
/// llama.cpp's server, and Gemini's compatibility endpoint.
///
/// Structured output is requested as {"type":"json_object"} rather than the
/// stricter json_schema form. Third-party servers vary in whether they accept
/// json_schema, and a request a server rejects outright is worse than one it
/// honours loosely: the reply is parsed and validated here either way.
class OpenAiCompatibleProvider : public Provider
{
public:
    OpenAiCompatibleProvider(ProviderConfig config, Transport& transport);
    QString id() const override { return m_config.id; }
    ProviderConfig config() const override { return m_config; }
    void generate(const GenerationRequest& request, const QString& apiKey,
                  std::function<void(const GenerationResult&)> done) override;
    void listModels(const QString& apiKey,
                    std::function<void(bool, const QStringList&, const QString&)> done) override;

    /// Exposed for tests: the exact body this provider would post.
    QByteArray buildBody(const GenerationRequest& request) const;

private:
    ProviderConfig m_config;
    Transport& m_transport;
};

/// Ollama's native API. Uses /api/chat with "stream": false and the top-level
/// "format" field, which accepts a JSON schema object directly.
class OllamaProvider : public Provider
{
public:
    OllamaProvider(ProviderConfig config, Transport& transport);
    QString id() const override { return m_config.id; }
    ProviderConfig config() const override { return m_config; }
    void generate(const GenerationRequest& request, const QString& apiKey,
                  std::function<void(const GenerationResult&)> done) override;
    void listModels(const QString& apiKey,
                    std::function<void(bool, const QStringList&, const QString&)> done) override;

    QByteArray buildBody(const GenerationRequest& request) const;

private:
    ProviderConfig m_config;
    Transport& m_transport;
};

} // namespace quanta::desktop::ai
