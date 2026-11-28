#include "api/ApiResponse.h"

#include <QJsonArray>
#include <QStringList>

namespace quanta::desktop {

QString ApiResponse::detail() const
{
    if (!networkError.isEmpty())
        return networkError;
    if (!json.isObject())
        return {};
    const QJsonValue value = json.object().value(QStringLiteral("detail"));
    if (value.isString())
        return value.toString();
    if (value.isArray()) {
        QStringList lines;
        for (const QJsonValue& item : value.toArray()) {
            if (!item.isObject())
                continue;
            const QJsonObject error = item.toObject();
            QString location;
            const QJsonArray loc = error.value(QStringLiteral("loc")).toArray();
            for (int index = 1; index < loc.size(); ++index)
                location += (location.isEmpty() ? QString() : QStringLiteral(".")) + loc.at(index).toVariant().toString();
            const QString message = error.value(QStringLiteral("msg")).toString();
            lines.append(location.isEmpty() ? message : QStringLiteral("%1: %2").arg(location, message));
        }
        return lines.join(QStringLiteral("; "));
    }
    return {};
}

QString ApiResponse::actionableMessage() const
{
    const QString serverDetail = detail();
    if (status == 0) {
        return QStringLiteral("Unable to connect to the Quanta API.\n\n"
                              "Possible causes:\n"
                              "• The internet connection is unavailable\n"
                              "• The server is down or unreachable\n"
                              "• The API URL is incorrect\n\n"
                              "Your local work is saved. You can continue offline and sync later.");
    }
    if (status == 401)
        return QStringLiteral("Your session has expired or you are not signed in. Sign in again to sync your account.");
    if (status == 403)
        return QStringLiteral("This account does not have access to that resource.");
    if (status == 404)
        return serverDetail.isEmpty() ? QStringLiteral("The requested resource was not found.") : serverDetail;
    if (status == 409)
        return serverDetail.isEmpty() ? QStringLiteral("This item changed in another session. Reload before retrying.")
                                      : serverDetail;
    if (status == 413)
        return serverDetail.isEmpty() ? QStringLiteral("The request is larger than the server allows.") : serverDetail;
    if (status == 422)
        return serverDetail.isEmpty() ? QStringLiteral("Some values in the request are not valid. Review them and try again.")
                                      : serverDetail;
    if (status == 429)
        return QStringLiteral("The server is receiving too many requests. Wait a moment and try again.");
    if (status >= 500)
        return QStringLiteral("The Quanta server reported an internal error. Your local work is safe. Try again shortly.");
    if (!serverDetail.isEmpty())
        return serverDetail;
    return QStringLiteral("The request could not be completed (HTTP %1).").arg(status);
}

QString ApiResponse::technicalDetails() const
{
    QStringList lines;
    lines.append(QStringLiteral("HTTP status: %1").arg(status));
    if (!requestId.isEmpty())
        lines.append(QStringLiteral("Request ID: %1").arg(requestId));
    lines.append(QStringLiteral("Duration: %1 ms").arg(durationMs));
    if (!networkError.isEmpty())
        lines.append(QStringLiteral("Transport error: %1").arg(networkError));
    if (!raw.isEmpty()) {
        const QByteArray truncated = raw.left(4000);
        lines.append(QStringLiteral("Response: %1").arg(QString::fromUtf8(truncated)));
    }
    return lines.join(QLatin1Char('\n'));
}

} // namespace quanta::desktop