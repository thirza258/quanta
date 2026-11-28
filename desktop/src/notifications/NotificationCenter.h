#pragma once

#include <QObject>
#include <QString>

class QSystemTrayIcon;

namespace quanta::desktop {

class Settings;

class NotificationCenter : public QObject
{
    Q_OBJECT
public:
    explicit NotificationCenter(Settings& settings, QObject* parent = nullptr);

    void notify(const QString& title, const QString& body, const QString& actionId = {},
                bool jobNotification = false);
    bool systemTrayAvailable() const;

signals:
    void notification(const QString& title, const QString& body, const QString& actionId);

private:
    Settings& m_settings;
    QSystemTrayIcon* m_tray = nullptr;
};

} // namespace quanta::desktop