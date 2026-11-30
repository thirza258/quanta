#pragma once

#include "ai/AiTypes.h"

#include <QByteArray>
#include <QObject>
#include <QString>
#include <functional>
#include <memory>

class QNetworkAccessManager;

namespace quanta::desktop::ai {

/// One HTTP exchange, named so tests can answer without a network.
struct HttpRequest
{
    QString url;
    QByteArray body;            ///< Empty for GET.
    QList<QPair<QString, QString>> headers;
    int timeoutMs = 45000;
};

struct HttpReply
{
    int status = 0;
    QByteArray body;
    QString networkError;       ///< Non-empty when the request never completed.

    bool ok() const { return networkError.isEmpty() && status >= 200 && status < 300; }
    /// A timeout or a server fault is worth a fallback; a 400 is our own bug.
    bool retryable() const { return !networkError.isEmpty() || status == 429 || status >= 500; }
};

/// The seam. Production uses QNetworkAccessManager; tests substitute a stub so
/// every provider path is exercised offline and deterministically.
class Transport
{
public:
    virtual ~Transport() = default;
    virtual void send(const HttpRequest& request,
                      std::function<void(const HttpReply&)> done) = 0;
};

/// Asynchronous QNetworkAccessManager transport. Never blocks the UI thread.
class NetworkTransport : public QObject, public Transport
{
    Q_OBJECT
public:
    explicit NetworkTransport(QObject* parent = nullptr);
    void send(const HttpRequest& request, std::function<void(const HttpReply&)> done) override;

private:
    QNetworkAccessManager* m_network;
};

/// A provider turns a prompt into a validated JSON object.
///
/// Nothing here may reach the trading engine. A provider returns text; the
/// caller decides whether that text is allowed to become anything.
class Provider
{
public:
    virtual ~Provider() = default;
    virtual QString id() const = 0;
    virtual ProviderConfig config() const = 0;
    /// Generate one structured reply. `apiKey` is passed per call and never
    /// stored on the provider, so it cannot outlive the request in memory.
    virtual void generate(const GenerationRequest& request, const QString& apiKey,
                          std::function<void(const GenerationResult&)> done) = 0;
    /// List models the endpoint reports. Empty on providers that cannot.
    virtual void listModels(const QString& apiKey,
                            std::function<void(bool, const QStringList&, const QString&)> done) = 0;
};

/// Deterministic provider used offline, in tests, and as the visible default.
/// It echoes a schema-shaped object built from the request, so the pipeline can
/// be exercised end to end with no model and no network at all.
class MockProvider : public Provider
{
public:
    QString id() const override { return QStringLiteral("mock"); }
    ProviderConfig config() const override;
    void generate(const GenerationRequest& request, const QString& apiKey,
                  std::function<void(const GenerationResult&)> done) override;
    void listModels(const QString& apiKey,
                    std::function<void(bool, const QStringList&, const QString&)> done) override;
};

} // namespace quanta::desktop::ai
