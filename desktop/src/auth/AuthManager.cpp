#include "auth/AuthManager.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"

#include <QJsonDocument>
#include <QJsonObject>

namespace quanta::desktop {

QJsonObject UserProfile::toJson() const
{
    return {{QStringLiteral("id"), id},
            {QStringLiteral("name"), name},
            {QStringLiteral("email"), email}};
}

UserProfile UserProfile::fromJson(const QJsonObject& object)
{
    UserProfile profile;
    profile.id = JsonUtil::stringOr(object.value(QStringLiteral("id")));
    profile.email = JsonUtil::stringOr(object.value(QStringLiteral("email")));
    profile.name = JsonUtil::stringOr(object.value(QStringLiteral("name")));
    if (profile.name.isEmpty() && !profile.email.isEmpty())
        profile.name = profile.email.section(QLatin1Char('@'), 0, 0);
    return profile;
}

AuthManager::AuthManager(ApiClient& api, Settings& settings, QObject* parent)
    : QObject(parent)
    , m_api(api)
    , m_settings(settings)
{
    connect(&m_api, &ApiClient::unauthorized, this, [this]() {
        if (m_signedIn) {
            m_signedIn = false;
            m_offlineSession = false;
            m_settings.clearCachedUser();
            emit changed();
            emit signedOut();
            emit errorOccurred(QStringLiteral("Your session expired. Sign in again to sync your account. "
                                              "Local progress remains on this device."));
        }
    });
}

void AuthManager::restoreSession()
{
    if (m_signedIn || m_guest) {
        emit sessionRestored(m_signedIn);
        return;
    }
    setBusy(true);
    m_api.get(ApiEndpoints::me(), [this](const ApiResponse& response) {
        setBusy(false);
        if (response.ok()) {
            if (response.json.isObject() && !response.object().isEmpty()) {
                applyProfile(response.object());
                Logger::info(QStringLiteral("auth"), QStringLiteral("Session restored."),
                             {{QStringLiteral("user"), m_user.id}});
                emit sessionRestored(true);
                return;
            }
            m_signedIn = false;
            m_offlineSession = false;
            emit changed();
            emit sessionRestored(false);
            return;
        }
        if (response.offline() && !m_settings.cachedUserEmail().isEmpty()) {
            m_user.id = m_settings.cachedUserId();
            m_user.name = m_settings.cachedUserName();
            m_user.email = m_settings.cachedUserEmail();
            m_signedIn = true;
            m_offlineSession = true;
            emit changed();
            emit sessionRestored(true);
            Logger::info(QStringLiteral("auth"), QStringLiteral("Using a cached profile while offline."));
            return;
        }
        m_signedIn = false;
        emit changed();
        emit sessionRestored(false);
    }, QStringLiteral("auth-restore"));
}

void AuthManager::login(const QString& email, const QString& password)
{
    if (m_busy)
        return;
    setBusy(true);
    const QJsonObject payload{{QStringLiteral("email"), email.trimmed()},
                              {QStringLiteral("password"), password},
                              {QStringLiteral("name"), QStringLiteral("Researcher")}};
    m_api.post(ApiEndpoints::login(), QJsonDocument(payload), [this](const ApiResponse& response) {
        setBusy(false);
        if (!response.ok()) {
            fail(response.actionableMessage());
            return;
        }
        applyProfile(response.object());
        Logger::info(QStringLiteral("auth"), QStringLiteral("Signed in."),
                     {{QStringLiteral("user"), m_user.id}});
        emit authenticated(m_user);
    }, QStringLiteral("auth-login"));
}

void AuthManager::registerAccount(const QString& name, const QString& email, const QString& password)
{
    if (m_busy)
        return;
    setBusy(true);
    const QJsonObject payload{{QStringLiteral("email"), email.trimmed()},
                              {QStringLiteral("password"), password},
                              {QStringLiteral("name"), name.trimmed().isEmpty() ? QStringLiteral("Researcher")
                                                                               : name.trimmed()}};
    m_api.post(ApiEndpoints::registerAccount(), QJsonDocument(payload), [this](const ApiResponse& response) {
        setBusy(false);
        if (!response.ok()) {
            fail(response.actionableMessage());
            return;
        }
        applyProfile(response.object());
        Logger::info(QStringLiteral("auth"), QStringLiteral("Account registered."),
                     {{QStringLiteral("user"), m_user.id}});
        emit authenticated(m_user);
    }, QStringLiteral("auth-register"));
}

void AuthManager::logout()
{
    if (m_busy)
        return;
    setBusy(true);
    m_api.post(ApiEndpoints::logout(), QJsonDocument(QJsonObject()), [this](const ApiResponse&) {
        setBusy(false);
        finishSignOut(true);
    }, QStringLiteral("auth-logout"));
}

void AuthManager::enterGuestMode()
{
    m_guest = true;
    m_signedIn = false;
    m_user = {};
    m_offlineSession = false;
    emit changed();
    emit signedOut();
    Logger::info(QStringLiteral("auth"), QStringLiteral("Entered guest mode."));
}

bool AuthManager::signedIn() const
{
    return m_signedIn;
}

bool AuthManager::guestMode() const
{
    return m_guest;
}

bool AuthManager::busy() const
{
    return m_busy;
}

bool AuthManager::offlineSession() const
{
    return m_offlineSession;
}

UserProfile AuthManager::user() const
{
    return m_user;
}

QString AuthManager::displayName() const
{
    if (m_signedIn)
        return m_user.name.isEmpty() ? m_user.email : m_user.name;
    return QStringLiteral("Guest");
}

QString AuthManager::statusText() const
{
    if (!m_signedIn)
        return QStringLiteral("Guest mode");
    if (m_offlineSession)
        return QStringLiteral("Offline · %1").arg(displayName());
    return displayName();
}

void AuthManager::setBusy(bool busy)
{
    if (m_busy == busy)
        return;
    m_busy = busy;
    emit busyChanged(busy);
}

void AuthManager::applyProfile(const QJsonObject& object)
{
    m_user = UserProfile::fromJson(object);
    if (!m_user.isValid()) {
        // Some deployments wrap the profile; accept the nested object if present.
        for (const QString& key : {QStringLiteral("user"), QStringLiteral("profile")}) {
            if (object.value(key).isObject()) {
                m_user = UserProfile::fromJson(object.value(key).toObject());
                if (m_user.isValid())
                    break;
            }
        }
    }
    m_signedIn = m_user.isValid();
    m_guest = false;
    m_offlineSession = false;
    if (m_signedIn)
        m_settings.setCachedUser(m_user.id, m_user.name, m_user.email);
    emit changed();
}

void AuthManager::fail(const QString& message)
{
    emit errorOccurred(message);
    Logger::warning(QStringLiteral("auth"), QStringLiteral("Authentication failed."));
}

void AuthManager::finishSignOut(bool remote)
{
    Q_UNUSED(remote)
    m_api.clearSessionCookies();
    m_signedIn = false;
    m_guest = false;
    m_offlineSession = false;
    m_user = {};
    m_settings.clearCachedUser();
    emit changed();
    emit signedOut();
    Logger::info(QStringLiteral("auth"), QStringLiteral("Signed out."));
}

} // namespace quanta::desktop