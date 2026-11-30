#include "ai/AiProviders.h"

#include "ai/AiJson.h"
#include "system/JsonUtil.h"

#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>

namespace quanta::desktop::ai {
namespace {

QString joinUrl(const QString& base, const QString& path)
{
    QString out = base;
    while (out.endsWith(QLatin1Char('/')))
        out.chop(1);
    return out + path;
}

QJsonArray chatMessages(const GenerationRequest& request)
{
    QJsonArray messages;
    if (!request.systemPrompt.isEmpty())
        messages.append(QJsonObject{{QStringLiteral("role"), QStringLiteral("system")},
                                    {QStringLiteral("content"), request.systemPrompt}});
    messages.append(QJsonObject{{QStringLiteral("role"), QStringLiteral("user")},
                                {QStringLiteral("content"), request.userPrompt}});
    return messages;
}

} // namespace

// ---------------------------------------------------------------- OpenAI

OpenAiCompatibleProvider::OpenAiCompatibleProvider(ProviderConfig config, Transport& transport)
    : m_config(std::move(config))
    , m_transport(transport)
{
}

QByteArray OpenAiCompatibleProvider::buildBody(const GenerationRequest& request) const
{
    QJsonObject body{{QStringLiteral("model"), m_config.model},
                     {QStringLiteral("messages"), chatMessages(request)},
                     {QStringLiteral("temperature"), m_config.temperature},
                     {QStringLiteral("max_tokens"), m_config.maxTokens},
                     {QStringLiteral("stream"), false}};
    if (m_config.requestJsonMode) {
        body.insert(QStringLiteral("response_format"),
                    QJsonObject{{QStringLiteral("type"), QStringLiteral("json_object")}});
    }
    return QJsonDocument(body).toJson(QJsonDocument::Compact);
}

void OpenAiCompatibleProvider::generate(const GenerationRequest& request, const QString& apiKey,
                                        std::function<void(const GenerationResult&)> done)
{
    HttpRequest http;
    http.url = joinUrl(m_config.baseUrl, QStringLiteral("/chat/completions"));
    http.body = buildBody(request);
    http.timeoutMs = m_config.timeoutMs;
    http.headers.append({QStringLiteral("Content-Type"), QStringLiteral("application/json")});
    if (!apiKey.isEmpty())
        http.headers.append({QStringLiteral("Authorization"), QStringLiteral("Bearer ") + apiKey});

    m_transport.send(http, [done = std::move(done)](const HttpReply& reply) {
        GenerationResult result;
        if (!reply.ok()) {
            result.error = reply.networkError.isEmpty()
                               ? QStringLiteral("The provider returned HTTP %1.").arg(reply.status)
                               : reply.networkError;
            result.retryable = reply.retryable();
            if (done)
                done(result);
            return;
        }
        const QJsonObject payload = QJsonDocument::fromJson(reply.body).object();
        const QJsonArray choices = payload.value(QStringLiteral("choices")).toArray();
        if (choices.isEmpty()) {
            result.error = QStringLiteral("The provider returned no choices.");
            if (done)
                done(result);
            return;
        }
        const QJsonObject choice = choices.first().toObject();
        const QJsonObject message = choice.value(QStringLiteral("message")).toObject();
        // Check the refusal and the stop reason before trusting the content: a
        // reply cut off at the token limit parses as truncated JSON, and a
        // refusal carries no content at all.
        const QString refusal = JsonUtil::stringOr(message.value(QStringLiteral("refusal")));
        if (!refusal.isEmpty()) {
            result.error = QStringLiteral("The model declined: %1").arg(refusal);
            if (done)
                done(result);
            return;
        }
        const QString finish = JsonUtil::stringOr(choice.value(QStringLiteral("finish_reason")));
        if (finish == QLatin1String("length")) {
            result.error = QStringLiteral("The reply hit the token limit and is incomplete.");
            result.retryable = true;
            if (done)
                done(result);
            return;
        }
        if (finish == QLatin1String("content_filter")) {
            result.error = QStringLiteral("The provider filtered the reply.");
            if (done)
                done(result);
            return;
        }
        const QJsonObject usage = payload.value(QStringLiteral("usage")).toObject();
        result.usage.promptTokens = usage.value(QStringLiteral("prompt_tokens")).toInt();
        result.usage.completionTokens = usage.value(QStringLiteral("completion_tokens")).toInt();
        const QString content = JsonUtil::stringOr(message.value(QStringLiteral("content")));
        result.raw = AiJson::stripFences(AiJson::stripThinking(content));
        QString error;
        result.ok = AiJson::parseObject(content, &result.value, &error);
        if (!result.ok)
            result.error = error;
        if (done)
            done(result);
    });
}

void OpenAiCompatibleProvider::listModels(
    const QString& apiKey, std::function<void(bool, const QStringList&, const QString&)> done)
{
    HttpRequest http;
    http.url = joinUrl(m_config.baseUrl, QStringLiteral("/models"));
    http.timeoutMs = m_config.timeoutMs;
    if (!apiKey.isEmpty())
        http.headers.append({QStringLiteral("Authorization"), QStringLiteral("Bearer ") + apiKey});

    m_transport.send(http, [done = std::move(done)](const HttpReply& reply) {
        if (!reply.ok()) {
            if (done)
                done(false, {},
                     reply.networkError.isEmpty()
                         ? QStringLiteral("HTTP %1").arg(reply.status)
                         : reply.networkError);
            return;
        }
        QStringList models;
        const QJsonArray data =
            QJsonDocument::fromJson(reply.body).object().value(QStringLiteral("data")).toArray();
        for (const QJsonValue& value : data) {
            const QString id = JsonUtil::stringOr(value.toObject().value(QStringLiteral("id")));
            if (!id.isEmpty())
                models.append(id);
        }
        models.sort();
        if (done)
            done(true, models, QString());
    });
}

// ---------------------------------------------------------------- Ollama

OllamaProvider::OllamaProvider(ProviderConfig config, Transport& transport)
    : m_config(std::move(config))
    , m_transport(transport)
{
}

QByteArray OllamaProvider::buildBody(const GenerationRequest& request) const
{
    QJsonObject options{{QStringLiteral("temperature"), m_config.temperature},
                        {QStringLiteral("num_predict"), m_config.maxTokens}};
    QJsonObject body{{QStringLiteral("model"), m_config.model},
                     {QStringLiteral("messages"), chatMessages(request)},
                     {QStringLiteral("stream"), false},
                     {QStringLiteral("options"), options}};
    if (m_config.requestJsonMode) {
        // Ollama's "format" takes a JSON schema object directly, which is
        // stricter than the OpenAI-compatible json_object mode, so the schema
        // is sent when one was supplied.
        if (request.schema.isEmpty())
            body.insert(QStringLiteral("format"), QStringLiteral("json"));
        else
            body.insert(QStringLiteral("format"), request.schema);
    }
    return QJsonDocument(body).toJson(QJsonDocument::Compact);
}

void OllamaProvider::generate(const GenerationRequest& request, const QString& apiKey,
                              std::function<void(const GenerationResult&)> done)
{
    Q_UNUSED(apiKey); // A local daemon has no key, and none is ever sent to it.
    HttpRequest http;
    http.url = joinUrl(m_config.baseUrl, QStringLiteral("/api/chat"));
    http.body = buildBody(request);
    http.timeoutMs = m_config.timeoutMs;
    http.headers.append({QStringLiteral("Content-Type"), QStringLiteral("application/json")});

    m_transport.send(http, [done = std::move(done)](const HttpReply& reply) {
        GenerationResult result;
        if (!reply.ok()) {
            result.error = reply.networkError.isEmpty()
                               ? QStringLiteral("Ollama returned HTTP %1.").arg(reply.status)
                               : reply.networkError;
            result.retryable = reply.retryable();
            if (done)
                done(result);
            return;
        }
        const QJsonObject payload = QJsonDocument::fromJson(reply.body).object();
        result.usage.promptTokens = payload.value(QStringLiteral("prompt_eval_count")).toInt();
        result.usage.completionTokens = payload.value(QStringLiteral("eval_count")).toInt();
        const QString content = JsonUtil::stringOr(
            payload.value(QStringLiteral("message")).toObject().value(QStringLiteral("content")));
        result.raw = AiJson::stripFences(AiJson::stripThinking(content));
        QString error;
        result.ok = AiJson::parseObject(content, &result.value, &error);
        if (!result.ok)
            result.error = error;
        if (done)
            done(result);
    });
}

void OllamaProvider::listModels(const QString& apiKey,
                                std::function<void(bool, const QStringList&, const QString&)> done)
{
    Q_UNUSED(apiKey);
    HttpRequest http;
    http.url = joinUrl(m_config.baseUrl, QStringLiteral("/api/tags"));
    http.timeoutMs = m_config.timeoutMs;

    m_transport.send(http, [done = std::move(done)](const HttpReply& reply) {
        if (!reply.ok()) {
            if (done)
                done(false, {},
                     reply.networkError.isEmpty()
                         ? QStringLiteral("HTTP %1").arg(reply.status)
                         : reply.networkError);
            return;
        }
        QStringList models;
        const QJsonArray entries =
            QJsonDocument::fromJson(reply.body).object().value(QStringLiteral("models")).toArray();
        for (const QJsonValue& value : entries) {
            const QString name =
                JsonUtil::stringOr(value.toObject().value(QStringLiteral("model")));
            if (!name.isEmpty())
                models.append(name);
        }
        models.sort();
        if (done)
            done(true, models, QString());
    });
}

} // namespace quanta::desktop::ai
