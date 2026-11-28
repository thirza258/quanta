#pragma once

#include <QObject>
#include <QString>

class QNetworkAccessManager;

namespace quanta::desktop {

class Settings;

class UpdateChecker : public QObject
{
    Q_OBJECT
public:
    explicit UpdateChecker(Settings& settings, QObject* parent = nullptr);

    void checkNow();
    static bool isNewer(const QString& candidate, const QString& current);

signals:
    void updateAvailable(const QString& version, const QString& url, const QString& notes);
    void upToDate(const QString& version);
    void checkFailed(const QString& message);

private:
    Settings& m_settings;
    QNetworkAccessManager* m_manager = nullptr;
    bool m_checking = false;
};

} // namespace quanta::desktop