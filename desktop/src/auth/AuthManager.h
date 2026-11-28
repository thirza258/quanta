#pragma once

#include <QJsonObject>
#include <QObject>
#include <QString>

namespace quanta::desktop {

class ApiClient;
class Settings;

struct UserProfile
{
    QString id;
    QString name;
    QString email;

    bool isValid() const { return !id.isEmpty(); }
    QJsonObject toJson() const;
    static UserProfile fromJson(const QJsonObject& object);
};

class AuthManager : public QObject
{
    Q_OBJECT
public:
    explicit AuthManager(ApiClient& api, Settings& settings, QObject* parent = nullptr);

    void restoreSession();
    void login(const QString& email, const QString& password);
    void registerAccount(const QString& name, const QString& email, const QString& password);
    void logout();
    void enterGuestMode();

    bool signedIn() const;
    bool guestMode() const;
    bool busy() const;
    bool offlineSession() const;
    UserProfile user() const;
    QString displayName() const;
    QString statusText() const;

signals:
    void changed();
    void busyChanged(bool busy);
    void errorOccurred(const QString& message);
    void authenticated(const UserProfile& profile);
    void signedOut();
    void sessionRestored(bool signedIn);

private:
    void setBusy(bool busy);
    void applyProfile(const QJsonObject& object);
    void fail(const QString& message);
    void finishSignOut(bool remote);

    ApiClient& m_api;
    Settings& m_settings;
    UserProfile m_user;
    bool m_signedIn = false;
    bool m_guest = false;
    bool m_busy = false;
    bool m_offlineSession = false;
};

} // namespace quanta::desktop