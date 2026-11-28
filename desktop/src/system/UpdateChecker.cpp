#include "system/UpdateChecker.h"

#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"

#include <QJsonObject>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QRegularExpression>

namespace quanta::desktop {

UpdateChecker::UpdateChecker(Settings& settings, QObject* parent)
    : QObject(parent)
    , m_settings(settings)
{
    m_manager = new QNetworkAccessManager(this);
    m_manager->setAutoDeleteReplies(true);
}

void UpdateChecker::checkNow()
{
    if (!m_settings.updateCheckEnabled() || m_checking)
        return;
    m_checking = true;
    QNetworkRequest request(
        QUrl(QStringLiteral("https://api.github.com/repos/thirza258/quanta/releases/latest")));
    request.setRawHeader("Accept", "application/vnd.github+json");
    request.setRawHeader("User-Agent", "Quanta-Desktop-Updater");
    request.setTransferTimeout(15000);
    request.setAttribute(QNetworkRequest::RedirectPolicyAttribute,
                         QNetworkRequest::NoLessSafeRedirectPolicy);
    QNetworkReply* reply = m_manager->get(request);
    connect(reply, &QNetworkReply::finished, this, [this, reply]() {
        m_checking = false;
        if (reply->error() != QNetworkReply::NoError) {
            emit checkFailed(QStringLiteral("Unable to check for updates."));
            return;
        }
        bool ok = false;
        const QJsonDocument document = JsonUtil::parse(reply->readAll(), &ok);
        if (!ok || !document.isObject()) {
            emit checkFailed(QStringLiteral("The update service returned an unexpected response."));
            return;
        }
        const QJsonObject release = document.object();
        const QString tag = JsonUtil::stringOr(release.value(QStringLiteral("tag_name")));
        const QString version = tag.startsWith(QLatin1Char('v')) ? tag.mid(1) : tag;
        const QString url = JsonUtil::stringOr(release.value(QStringLiteral("html_url")));
        const QString notes = JsonUtil::stringOr(release.value(QStringLiteral("body")));
        if (version.isEmpty()) {
            emit checkFailed(QStringLiteral("The latest release has no version tag."));
            return;
        }
        if (isNewer(version, QStringLiteral(QUANTA_DESKTOP_VERSION))) {
            emit updateAvailable(version, url, notes);
            Logger::info(QStringLiteral("updates"), QStringLiteral("A newer release is available."),
                         {{QStringLiteral("version"), version}});
        } else {
            emit upToDate(QStringLiteral(QUANTA_DESKTOP_VERSION));
        }
    });
}

bool UpdateChecker::isNewer(const QString& candidate, const QString& current)
{
    const auto parse = [](const QString& value) {
        QVector<int> parts;
        const QString clean = value.section(QLatin1Char('-'), 0, 0);
        for (const QString& part : clean.split(QLatin1Char('.')))
            parts.append(part.toInt());
        while (parts.size() < 3)
            parts.append(0);
        return parts;
    };
    const QVector<int> next = parse(candidate);
    const QVector<int> now = parse(current);
    for (int index = 0; index < qMax(next.size(), now.size()); ++index) {
        const int a = index < next.size() ? next.at(index) : 0;
        const int b = index < now.size() ? now.at(index) : 0;
        if (a != b)
            return a > b;
    }
    return false;
}

} // namespace quanta::desktop