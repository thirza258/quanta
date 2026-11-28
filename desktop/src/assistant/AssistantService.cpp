#include "assistant/AssistantService.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"

#include <QJsonDocument>

namespace quanta::desktop {

ServerAIProvider::ServerAIProvider(ApiClient& api)
    : m_api(api)
{
}

void ServerAIProvider::chat(const AIRequest& request,
                            std::function<void(const AIResponse&)> done)
{
    QJsonArray history;
    int total = 0;
    for (const QJsonValue& value : request.history) {
        if (!value.isObject())
            continue;
        const QJsonObject message = value.toObject();
        const QString role = JsonUtil::stringOr(message.value(QStringLiteral("role")));
        const QString content = JsonUtil::stringOr(message.value(QStringLiteral("content")));
        if (role != QLatin1String("user") && role != QLatin1String("assistant"))
            continue;
        if (content.isEmpty())
            continue;
        total += content.size();
        if (total > 60000 || history.size() >= 10)
            break;
        history.append(QJsonObject{{QStringLiteral("role"), role},
                                   {QStringLiteral("content"), content.left(16000)}});
    }
    QJsonObject payload{
        {QStringLiteral("course_id"), request.courseId.isEmpty() ? QStringLiteral("trading-fundamentals")
                                                                 : request.courseId},
        {QStringLiteral("message"), request.message},
        {QStringLiteral("mode"), request.mode},
        {QStringLiteral("platform"), request.platform.isEmpty() ? AssistantService::platformName()
                                                                 : request.platform},
        {QStringLiteral("history"), history},
    };
    if (!request.lessonId.isEmpty())
        payload.insert(QStringLiteral("lesson_id"), request.lessonId);
    if (!request.code.isEmpty())
        payload.insert(QStringLiteral("code"), request.code.left(20000));
    if (!request.error.isEmpty())
        payload.insert(QStringLiteral("error"), request.error.left(4000));

    m_api.post(ApiEndpoints::assistantChat(), QJsonDocument(payload), [this, done](const ApiResponse& response) {
        AIResponse result;
        result.provider = QStringLiteral("server");
        result.cloud = true;
        if (!response.ok()) {
            result.error = response.actionableMessage();
            if (done)
                done(result);
            return;
        }
        result.ok = true;
        result.message = JsonUtil::stringOr(response.object().value(QStringLiteral("message")));
        result.files = response.object().value(QStringLiteral("files")).toArray();
        if (done)
            done(result);
    }, QStringLiteral("assistant-chat"));
}

void MockAIProvider::chat(const AIRequest& request,
                          std::function<void(const AIResponse&)> done)
{
    AIResponse result;
    result.ok = true;
    result.cloud = false;
    result.provider = QStringLiteral("mock");
    result.message = QStringLiteral(
        "The cloud assistant is not enabled in this build. Your question stays on this device:\n\n"
        "“%1”\n\n"
        "Use the lesson, compiler diagnostics, and local research tools while offline. "
        "Connect to the Quanta server to ask the course assistant.")
                         .arg(request.message.left(280));
    if (done)
        done(result);
}

AssistantService::AssistantService(ApiClient& api, QObject* parent)
    : QObject(parent)
    , m_api(api)
    , m_provider(std::make_unique<ServerAIProvider>(api))
{
}

void AssistantService::refreshStatus()
{
    m_api.get(ApiEndpoints::assistantStatus(), [this](const ApiResponse& response) {
        if (response.ok()) {
            m_status = response.object();
            auto* provider = static_cast<ServerAIProvider*>(m_provider.get());
            provider->setAvailable(m_status.value(QStringLiteral("enabled")).toBool(false));
        } else {
            m_status = {{QStringLiteral("enabled"), false},
                        {QStringLiteral("provider"), QStringLiteral("unavailable")}};
            auto* provider = static_cast<ServerAIProvider*>(m_provider.get());
            provider->setAvailable(false);
        }
        emit statusChanged();
    }, QStringLiteral("assistant-status"));
}

void AssistantService::send(const AIRequest& request, std::function<void(const AIResponse&)> done)
{
    if (request.message.trimmed().isEmpty()) {
        AIResponse response;
        response.error = QStringLiteral("Describe what you need help with.");
        if (done)
            done(response);
        return;
    }
    emit requestStarted();
    Logger::info(QStringLiteral("assistant"), QStringLiteral("Assistant request sent."),
                 {{QStringLiteral("mode"), request.mode},
                  {QStringLiteral("has_code"), !request.code.isEmpty()},
                  {QStringLiteral("has_error"), !request.error.isEmpty()},
                  {QStringLiteral("provider"), m_provider->id()}});
    m_provider->chat(request, [this, done](const AIResponse& response) {
        emit requestFinished();
        if (!response.ok)
            Logger::warning(QStringLiteral("assistant"), QStringLiteral("Assistant request failed."));
        if (done)
            done(response);
    });
}

QJsonObject AssistantService::status() const { return m_status; }
bool AssistantService::available() const { return m_provider && m_provider->available(); }
bool AssistantService::cloud() const { return m_provider && m_provider->cloud(); }

QString AssistantService::providerName() const
{
    return m_provider ? m_provider->displayName() : QStringLiteral("Unavailable");
}

QString AssistantService::privacyLabel() const
{
    if (!m_provider)
        return QStringLiteral("Assistant unavailable");
    if (m_provider->cloud()) {
        const QString provider = JsonUtil::stringOr(m_status.value(QStringLiteral("provider")),
                                                    QStringLiteral("server provider"));
        return QStringLiteral("Cloud · %1").arg(provider);
    }
    return QStringLiteral("Local only");
}

QString AssistantService::platformName()
{
#if defined(Q_OS_WIN)
    return QStringLiteral("windows");
#elif defined(Q_OS_MACOS)
    return QStringLiteral("macos");
#else
    return QStringLiteral("linux");
#endif
}

} // namespace quanta::desktop