#include "ai/AiProvider.h"

#include <QElapsedTimer>
#include <QJsonArray>
#include <QJsonDocument>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPointer>
#include <QTimer>
#include <QUrl>

namespace quanta::desktop::ai {

NetworkTransport::NetworkTransport(QObject* parent)
    : QObject(parent)
    , m_network(new QNetworkAccessManager(this))
{
}

void NetworkTransport::send(const HttpRequest& request,
                            std::function<void(const HttpReply&)> done)
{
    QNetworkRequest network{QUrl(request.url)};
    network.setTransferTimeout(request.timeoutMs);
    for (const auto& header : request.headers)
        network.setRawHeader(header.first.toUtf8(), header.second.toUtf8());

    auto* timer = new QElapsedTimer;
    timer->start();
    QNetworkReply* reply = request.body.isEmpty()
                               ? m_network->get(network)
                               : m_network->post(network, request.body);

    QObject::connect(reply, &QNetworkReply::finished, reply,
                     [reply, timer, done = std::move(done)]() {
                         HttpReply out;
                         out.status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute)
                                          .toInt();
                         out.body = reply->readAll();
                         if (reply->error() != QNetworkReply::NoError && out.status == 0)
                             out.networkError = reply->errorString();
                         delete timer;
                         reply->deleteLater();
                         if (done)
                             done(out);
                     });
}

ProviderConfig MockProvider::config() const
{
    ProviderConfig config;
    config.id = QStringLiteral("mock");
    config.displayName = QStringLiteral("Built-in (no model, nothing sent)");
    config.model = QStringLiteral("deterministic");
    return config;
}

void MockProvider::generate(const GenerationRequest& request, const QString& apiKey,
                            std::function<void(const GenerationResult&)> done)
{
    Q_UNUSED(apiKey);
    GenerationResult result;
    result.ok = true;
    // Shaped like a real reply so the parser, the validator and the cache are
    // all exercised, but written from the prompt rather than invented.
    QJsonObject value;
    const QJsonObject properties = request.schema.value(QStringLiteral("properties")).toObject();
    for (auto it = properties.constBegin(); it != properties.constEnd(); ++it) {
        const QString type = it.value().toObject().value(QStringLiteral("type")).toString();
        if (type == QLatin1String("array"))
            value.insert(it.key(), QJsonArray{});
        else
            value.insert(it.key(), QString());
    }
    result.value = value;
    result.raw = QString::fromUtf8(QJsonDocument(value).toJson(QJsonDocument::Compact));
    if (done)
        done(result);
}

void MockProvider::listModels(const QString& apiKey,
                              std::function<void(bool, const QStringList&, const QString&)> done)
{
    Q_UNUSED(apiKey);
    if (done)
        done(true, QStringList{QStringLiteral("deterministic")}, QString());
}

} // namespace quanta::desktop::ai
