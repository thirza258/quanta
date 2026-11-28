#pragma once

#include <QJsonArray>
#include <QJsonObject>
#include <QObject>
#include <QString>
#include <functional>
#include <memory>

namespace quanta::desktop {

class ApiClient;

struct AIRequest
{
    QString courseId = QStringLiteral("trading-fundamentals");
    QString lessonId;
    QString message;
    QString mode = QStringLiteral("hint");
    QString code;
    QString error;
    QJsonArray history;
    QString platform;
};

struct AIResponse
{
    bool ok = false;
    QString message;
    QJsonArray files;
    QString provider;
    QString error;
    bool cloud = true;
};

class AIProvider
{
public:
    virtual ~AIProvider() = default;
    virtual QString id() const = 0;
    virtual QString displayName() const = 0;
    virtual bool cloud() const = 0;
    virtual bool available() const = 0;
    virtual void chat(const AIRequest& request,
                      std::function<void(const AIResponse&)> done) = 0;
};

class ServerAIProvider : public AIProvider
{
public:
    explicit ServerAIProvider(ApiClient& api);
    QString id() const override { return QStringLiteral("server"); }
    QString displayName() const override { return QStringLiteral("Quanta cloud assistant"); }
    bool cloud() const override { return true; }
    bool available() const override { return m_available; }
    void setAvailable(bool available) { m_available = available; }
    void chat(const AIRequest& request, std::function<void(const AIResponse&)> done) override;

private:
    ApiClient& m_api;
    bool m_available = false;
};

class MockAIProvider : public AIProvider
{
public:
    QString id() const override { return QStringLiteral("mock"); }
    QString displayName() const override { return QStringLiteral("Offline assistant (not sent)"); }
    bool cloud() const override { return false; }
    bool available() const override { return true; }
    void chat(const AIRequest& request, std::function<void(const AIResponse&)> done) override;
};

class AssistantService : public QObject
{
    Q_OBJECT
public:
    explicit AssistantService(ApiClient& api, QObject* parent = nullptr);

    void refreshStatus();
    void send(const AIRequest& request, std::function<void(const AIResponse&)> done);
    QJsonObject status() const;
    bool available() const;
    bool cloud() const;
    QString providerName() const;
    QString privacyLabel() const;
    static QString platformName();

signals:
    void statusChanged();
    void requestStarted();
    void requestFinished();

private:
    ApiClient& m_api;
    std::unique_ptr<AIProvider> m_provider;
    QJsonObject m_status;
};

} // namespace quanta::desktop