#pragma once

#include <QByteArray>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QString>

namespace quanta::desktop {

struct ApiResponse
{
    int status = 0;
    QJsonDocument json;
    QByteArray raw;
    QByteArray contentType;
    QString networkError;
    QString requestId;
    qint64 durationMs = 0;

    bool transportOk() const { return networkError.isEmpty(); }
    bool ok() const { return transportOk() && status >= 200 && status < 300; }
    bool unauthorized() const { return status == 401; }
    bool conflict() const { return status == 409; }
    bool offline() const { return status == 0 && !networkError.isEmpty(); }
    QJsonObject object() const { return json.object(); }
    QJsonArray array() const { return json.array(); }

    QString detail() const;
    QString actionableMessage() const;
    QString technicalDetails() const;
};

} // namespace quanta::desktop