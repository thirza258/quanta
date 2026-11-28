#pragma once

#include "api/ApiRequest.h"
#include "api/ApiResponse.h"

#include <QNetworkRequest>
#include <QObject>
#include <QPointer>
#include <QUrl>
#include <functional>

class QNetworkAccessManager;
class QNetworkReply;

namespace quanta::desktop {

class Settings;
class ApiClient;
class PersistentCookieJar;

class ApiClient : public QObject
{
    Q_OBJECT
public:
    using Handler = std::function<void(const ApiResponse&)>;

    explicit ApiClient(Settings& settings, QObject* parent = nullptr);
    ~ApiClient() override;

    QUrl baseUrl() const;
    bool setBaseUrl(const QString& url, QString* error = nullptr);
    static bool isAllowedServerUrl(const QUrl& url, QString* error = nullptr);

    void request(const ApiRequest& request, Handler handler);
    void get(const QString& path, Handler handler, const QString& tag = {});
    void post(const QString& path, const QJsonDocument& body, Handler handler,
              const QString& tag = {});
    void put(const QString& path, const QJsonDocument& body, Handler handler,
             const QString& tag = {});
    void patch(const QString& path, const QJsonDocument& body, Handler handler,
               const QString& tag = {});
    void remove(const QString& path, Handler handler, const QString& tag = {});

    void checkHealth(bool emitSignal = true);
    bool online() const;
    QString apiVersion() const;
    bool apiCompatible() const;

    void setSessionPersistence(bool enabled);
    bool sessionPersistence() const;
    void clearSessionCookies();

signals:
    void onlineChanged(bool online);
    void unauthorized();
    void apiVersionDetected(const QString& version, bool compatible);
    void healthChecked(bool ok);
    void requestCompleted(const QString& tag, const QString& method, int status, qint64 durationMs);

private:
    friend class PersistentCookieJar;
    QNetworkReply* dispatch(const ApiRequest& request, Handler handler, int attempt);
    QNetworkRequest makeRequest(const ApiRequest& request) const;
    void finish(QNetworkReply* reply, const ApiRequest& request, Handler handler, int attempt,
                qint64 startedAt);
    void setOnline(bool online);
    void inspectVersion(QNetworkReply* reply, const ApiResponse& response);

    Settings& m_settings;
    QNetworkAccessManager* m_manager = nullptr;
    PersistentCookieJar* m_cookieJar = nullptr;
    QUrl m_baseUrl;
    bool m_online = false;
    bool m_apiCompatible = true;
    QString m_apiVersion = QStringLiteral("1.0");
    QString m_lastHealthError;
};

} // namespace quanta::desktop