#include "notifications/NotificationCenter.h"

#include "settings/Settings.h"
#include "system/Logger.h"

#include <QApplication>
#include <QStyle>
#include <QSystemTrayIcon>

namespace quanta::desktop {

NotificationCenter::NotificationCenter(Settings& settings, QObject* parent)
    : QObject(parent)
    , m_settings(settings)
{
    if (QSystemTrayIcon::isSystemTrayAvailable() && qobject_cast<QApplication*>(QCoreApplication::instance())) {
        QIcon icon = QApplication::windowIcon();
        if (icon.isNull())
            icon = QApplication::style()->standardIcon(QStyle::SP_ComputerIcon);
        m_tray = new QSystemTrayIcon(icon, this);
        m_tray->setToolTip(QStringLiteral("Quanta Desktop"));
        m_tray->show();
    }
}

void NotificationCenter::notify(const QString& title, const QString& body,
                                const QString& actionId, bool jobNotification)
{
    if (!m_settings.notificationsEnabled())
        return;
    if (jobNotification && !m_settings.jobNotifications())
        return;
    emit notification(title, body, actionId);
    if (m_tray && m_tray->isVisible())
        m_tray->showMessage(title, body, QSystemTrayIcon::Information, 6000);
    Logger::info(QStringLiteral("notifications"), QStringLiteral("Notification shown."),
                 {{QStringLiteral("title"), title}});
}

bool NotificationCenter::systemTrayAvailable() const
{
    return m_tray != nullptr;
}

} // namespace quanta::desktop