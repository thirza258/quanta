#include "api/ApiClient.h"

#include "api/ApiEndpoints.h"
#include "auth/CredentialStore.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"

#include <QDateTime>
#include <QJsonArray>
#include <QJsonObject>
#include <QNetworkAccessManager>
#include <QNetworkCookie>
#include <QNetworkCookieJar>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QPointer>
#include <QSettings>
#include <QTimer>
#include <QUuid>

#include <algorithm>

namespace quanta::desktop {

namespace {
constexpr auto kCookieStorageKey = "quanta.session.cookies";
constexpr auto kClientId = "Quanta-Desktop";
constexpr qint64 kMaxResponseBytes = 32LL * 1024 * 1024;

QString majorVersion(const QString& version)
{
    return version.section(QLatin1Char('.'), 0, 0);
}
} // namespace

class PersistentCookieJar : public QNetworkCookieJar
{
public:
    explicit PersistentCookieJar(ApiClient* client)
        : QNetworkCookieJar(client)
        , m_client(client)
    {
        CredentialStore::initialize();
        loadCookies();
    }

    void setPersistence(bool enabled)
    {
        m_persistence = enabled;
        if (enabled)
            saveCookies();
    }

    bool persistence() const { return m_persistence; }

    void clearAll()
    {
        setAllCookies({});
        CredentialStore::remove(QString::fromLatin1(kCookieStorageKey));
    }

    bool setCookiesFromUrl(const QList<QNetworkCookie>& cookies, const QUrl& url) override
    {
        const bool changed = QNetworkCookieJar::setCookiesFromUrl(cookies, url);
        if (changed)
            saveCookies();
        return changed;
    }

    void saveCookies()
    {
        if (!m_persistence)
            return;
        QList<QNetworkCookie> cookies = allCookies();
        const QDateTime now = QDateTime::currentDateTimeUtc();
        cookies.erase(std::remove_if(cookies.begin(), cookies.end(),
                                     [&](const QNetworkCookie& cookie) {
                                         return cookie.isSessionCookie() ? false
                                                                         : cookie.expirationDate() < now;
                                     }),
                      cookies.end());
        QByteArray payload;
        for (const QNetworkCookie& cookie : cookies) {
            if (!payload.isEmpty())
                payload.append('\n');
            payload.append(cookie.toRawForm());
        }
        QString error;
        if (!CredentialStore::persist(QString::fromLatin1(kCookieStorageKey), payload, &error)) {
            if (!error.isEmpty())
                Logger::warning(QStringLiteral("api"), QStringLiteral("Unable to persist the session cookie securely."),
                                {{QStringLiteral("reason"), error}});
        }
    }

private:
    void loadCookies()
    {
        const auto stored = CredentialStore::load(QString::fromLatin1(kCookieStorageKey));
        if (!stored || stored->isEmpty())
            return;
        QList<QNetworkCookie> cookies;
        const QDateTime now = QDateTime::currentDateTimeUtc();
        for (const QByteArray& line : stored->split('\n')) {
            const QList<QNetworkCookie> parsed = QNetworkCookie::parseCookies(line);
            for (QNetworkCookie cookie : parsed) {
                if (!cookie.isSessionCookie() && cookie.expirationDate() < now)
                    continue;
                cookies.append(cookie);
            }
        }
        setAllCookies(cookies);
    }

    ApiClient* m_client = nullptr;
    bool m_persistence = true;
};

ApiClient::ApiClient(Settings& settings, QObject* parent)
    : QObject(parent)
    , m_settings(settings)
{
    m_manager = new QNetworkAccessManager(this);
    m_cookieJar = new PersistentCookieJar(this);
    m_manager->setCookieJar(m_cookieJar);
    m_manager->setAutoDeleteReplies(false);
    m_manager->setTransferTimeout(m_settings.apiTimeoutMs());

    QString error;
    if (!setBaseUrl(m_settings.serverUrl(), &error))
        Logger::warning(QStringLiteral("api"), QStringLiteral("Configured server URL is invalid."),
                        {{QStringLiteral("url"), m_settings.serverUrl()},
                         {QStringLiteral("reason"), error}});
}

ApiClient::~ApiClient() = default;

QUrl ApiClient::baseUrl() const
{
    return m_baseUrl;
}

bool ApiClient::isAllowedServerUrl(const QUrl& url, QString* error)
{
    if (!url.isValid() || url.host().isEmpty()) {
        if (error)
            *error = QStringLiteral("Enter a valid server URL, for example https://quant.nevatal.id.");
        return false;
    }
    if (url.scheme() == QLatin1String("https"))
        return true;
    const QString host = url.host().toLower();
    const bool loopback = host == QLatin1String("localhost") || host == QLatin1String("127.0.0.1")
        || host == QLatin1String("::1") || host == QLatin1String("[::1]");
    if (url.scheme() == QLatin1String("http") && loopback)
        return true;
    if (error)
        *error = QStringLiteral("Use HTTPS. Plain HTTP is accepted only for localhost development servers.");
    return false;
}

bool ApiClient::setBaseUrl(const QString& urlText, QString* error)
{
    const QString normalized = Settings::normalizedServerUrl(urlText);
    QUrl url(normalized);
    if (!isAllowedServerUrl(url, error))
        return false;
    if (url == m_baseUrl)
        return true;
    m_baseUrl = url;
    m_manager->setTransferTimeout(m_settings.apiTimeoutMs());
    Logger::info(QStringLiteral("api"), QStringLiteral("API base URL set."),
                 {{QStringLiteral("host"), url.host()}, {QStringLiteral("scheme"), url.scheme()}});
    return true;
}

QNetworkRequest ApiClient::makeRequest(const ApiRequest& request) const
{
    const QUrl relative(request.path);
    QUrl url = m_baseUrl;
    url.setPath(ApiEndpoints::Root + relative.path());
    url.setQuery(relative.query(QUrl::FullyEncoded));
    QNetworkRequest networkRequest(url);
    networkRequest.setHeader(QNetworkRequest::ContentTypeHeader, QStringLiteral("application/json"));
    networkRequest.setRawHeader("Accept", "application/json");
    networkRequest.setRawHeader("Accept-Language", "en");
    networkRequest.setRawHeader("X-Quanta-Client",
                                QStringLiteral("%1/%2").arg(QString::fromLatin1(kClientId),
                                                             QStringLiteral(QUANTA_DESKTOP_VERSION)).toUtf8());
    networkRequest.setRawHeader("X-Request-ID", JsonUtil::uuid().toUtf8());
    networkRequest.setTransferTimeout(request.timeoutMs > 0 ? request.timeoutMs : m_settings.apiTimeoutMs());
    networkRequest.setAttribute(QNetworkRequest::RedirectPolicyAttribute,
                               QNetworkRequest::NoLessSafeRedirectPolicy);
    networkRequest.setMaximumRedirectsAllowed(3);
    if (request.hasBody())
        networkRequest.setRawHeader("Content-Type", "application/json; charset=utf-8");
    return networkRequest;
}

void ApiClient::request(const ApiRequest& request, Handler handler)
{
    if (!m_baseUrl.isValid()) {
        ApiResponse response;
        response.networkError = QStringLiteral("No valid Quanta server URL is configured.");
        if (handler)
            handler(response);
        return;
    }
    dispatch(request, std::move(handler), 0);
}

QNetworkReply* ApiClient::dispatch(const ApiRequest& request, Handler handler, int attempt)
{
    const QPointer<ApiClient> guard(this);
    QNetworkRequest networkRequest = makeRequest(request);
    QByteArray verb = request.methodName().toUtf8();
    QNetworkReply* reply = nullptr;
    if (request.hasBody()) {
        const QByteArray payload = request.body.isNull() ? QByteArrayLiteral("{}")
                                                         : JsonUtil::compact(request.body);
        reply = m_manager->sendCustomRequest(networkRequest, verb, payload);
    } else if (request.method == ApiMethod::Get) {
        reply = m_manager->get(networkRequest);
    } else {
        reply = m_manager->sendCustomRequest(networkRequest, verb);
    }

    auto* timer = new QTimer(reply);
    timer->setSingleShot(true);
    const int timeout = request.timeoutMs > 0 ? request.timeoutMs : m_settings.apiTimeoutMs();
    timer->setInterval(timeout + 500);
    connect(timer, &QTimer::timeout, reply, [reply]() {
        reply->setProperty("quantaTimedOut", true);
        reply->abort();
    });
    timer->start();

    const qint64 startedAt = QDateTime::currentMSecsSinceEpoch();
    connect(reply, &QNetworkReply::finished, this,
            [guard, reply, request, handler = std::move(handler), attempt, startedAt]() mutable {
                if (guard)
                    guard->finish(reply, request, std::move(handler), attempt, startedAt);
                else
                    reply->deleteLater();
            });
    return reply;
}

void ApiClient::finish(QNetworkReply* reply, const ApiRequest& request, Handler handler, int attempt,
                       qint64 startedAt)
{
    reply->deleteLater();
    ApiResponse response;
    response.durationMs = QDateTime::currentMSecsSinceEpoch() - startedAt;
    response.requestId = QString::fromUtf8(reply->rawHeader("X-Request-ID"));
    if (response.requestId.isEmpty())
        response.requestId = QString::fromUtf8(reply->request().rawHeader("X-Request-ID"));

    const QVariant status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute);
    response.status = status.isValid() ? status.toInt() : 0;
    response.raw = reply->readAll();
    if (response.raw.size() > kMaxResponseBytes) {
        response.raw.truncate(static_cast<int>(kMaxResponseBytes));
        response.networkError = QStringLiteral("The server response was unexpectedly large.");
    }
    response.contentType = reply->header(QNetworkRequest::ContentTypeHeader).toString().toUtf8();

    if (reply->error() != QNetworkReply::NoError && response.status == 0) {
        if (reply->property("quantaTimedOut").toBool())
            response.networkError = QStringLiteral("The server did not respond in time.");
        else if (reply->error() == QNetworkReply::SslHandshakeFailedError)
            response.networkError = QStringLiteral("The server's TLS certificate could not be verified.");
        else
            response.networkError = reply->errorString();
    }

    if (!response.raw.isEmpty()) {
        bool parsed = false;
        const QJsonDocument document = JsonUtil::parse(response.raw, &parsed);
        if (parsed)
            response.json = document;
    }

    if (request.method == ApiMethod::Get && request.retryable
        && (response.status == 0 || response.status == 429 || response.status >= 500)
        && attempt < qMax(1, request.retries)) {
        const int delay = attempt == 0 ? 400 : 1200;
        Logger::info(QStringLiteral("api"), QStringLiteral("Retrying a safe request."),
                     {{QStringLiteral("tag"), request.requestTag},
                      {QStringLiteral("attempt"), attempt + 1},
                      {QStringLiteral("status"), response.status}});
        QTimer::singleShot(delay, this, [this, request, handler = std::move(handler), attempt]() mutable {
            dispatch(request, std::move(handler), attempt + 1);
        });
        return;
    }

    const bool reachable = response.transportOk();
    if (reachable && !m_online) {
        setOnline(true);
        if (request.requestTag != QLatin1String("health"))
            Logger::info(QStringLiteral("api"), QStringLiteral("Connection restored."));
    } else if (!reachable && m_online) {
        setOnline(false);
    }

    if (response.status == 401) {
        emit unauthorized();
    }
    inspectVersion(reply, response);

    Logger::info(QStringLiteral("api"), QStringLiteral("Request completed."),
                 {{QStringLiteral("tag"), request.requestTag},
                  {QStringLiteral("method"), request.methodName()},
                  {QStringLiteral("status"), response.status},
                  {QStringLiteral("duration_ms"), response.durationMs},
                  {QStringLiteral("request_id"), response.requestId}});
    emit requestCompleted(request.requestTag, request.methodName(), response.status, response.durationMs);

    if (handler)
        handler(response);
}

void ApiClient::inspectVersion(QNetworkReply* reply, const ApiResponse& response)
{
    QString version = QString::fromUtf8(reply->rawHeader("X-Quanta-Api-Version"));
    if (version.isEmpty() && response.json.isObject()) {
        const QJsonObject object = response.json.object();
        const QJsonValue value = object.value(QStringLiteral("api_version"));
        if (value.isString())
            version = value.toString();
        else if (object.contains(QStringLiteral("apiVersion")))
            version = object.value(QStringLiteral("apiVersion")).toVariant().toString();
    }
    if (version.isEmpty())
        return;
    const QString major = majorVersion(version);
    bool numeric = false;
    major.toInt(&numeric);
    if (!numeric)
        return;
    const bool compatible = major.toInt() == 1;
    if (version != m_apiVersion || compatible != m_apiCompatible) {
        m_apiVersion = version;
        m_apiCompatible = compatible;
        emit apiVersionDetected(version, compatible);
    }
}

void ApiClient::checkHealth(bool emitSignal)
{
    ApiRequest apiRequest = ApiRequest::get(ApiEndpoints::health(), QStringLiteral("health"));
    apiRequest.retries = 0;
    apiRequest.timeoutMs = qMin(m_settings.apiTimeoutMs(), 10000);
    request(apiRequest, [this, emitSignal](const ApiResponse& response) {
        const bool ok = response.ok();
        if (ok)
            setOnline(true);
        if (emitSignal)
            emit healthChecked(ok);
        if (!ok)
            m_lastHealthError = response.actionableMessage();
    });
}

bool ApiClient::online() const
{
    return m_online;
}

QString ApiClient::apiVersion() const
{
    return m_apiVersion;
}

bool ApiClient::apiCompatible() const
{
    return m_apiCompatible;
}

void ApiClient::setOnline(bool online)
{
    if (m_online == online)
        return;
    m_online = online;
    emit onlineChanged(online);
}

void ApiClient::setSessionPersistence(bool enabled)
{
    m_cookieJar->setPersistence(enabled);
}

bool ApiClient::sessionPersistence() const
{
    return m_cookieJar->persistence();
}

void ApiClient::clearSessionCookies()
{
    m_cookieJar->clearAll();
}

void ApiClient::get(const QString& path, Handler handler, const QString& tag)
{
    request(ApiRequest::get(path, tag), std::move(handler));
}

void ApiClient::post(const QString& path, const QJsonDocument& body, Handler handler,
                     const QString& tag)
{
    request(ApiRequest::post(path, body, tag), std::move(handler));
}

void ApiClient::put(const QString& path, const QJsonDocument& body, Handler handler,
                    const QString& tag)
{
    request(ApiRequest::put(path, body, tag), std::move(handler));
}

void ApiClient::patch(const QString& path, const QJsonDocument& body, Handler handler,
                      const QString& tag)
{
    request(ApiRequest::patch(path, body, tag), std::move(handler));
}

void ApiClient::remove(const QString& path, Handler handler, const QString& tag)
{
    request(ApiRequest::remove(path, tag), std::move(handler));
}

} // namespace quanta::desktop