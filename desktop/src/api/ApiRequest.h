#pragma once

#include <QJsonDocument>
#include <QString>

namespace quanta::desktop {

enum class ApiMethod { Get, Post, Put, Patch, Delete };

struct ApiRequest
{
    ApiMethod method = ApiMethod::Get;
    QString path;
    QJsonDocument body;
    QString requestTag;
    int timeoutMs = 0;
    int retries = 0;
    bool retryable = false;

    static ApiRequest get(const QString& path, const QString& tag = {});
    static ApiRequest post(const QString& path, const QJsonDocument& body, const QString& tag = {});
    static ApiRequest put(const QString& path, const QJsonDocument& body, const QString& tag = {});
    static ApiRequest patch(const QString& path, const QJsonDocument& body, const QString& tag = {});
    static ApiRequest remove(const QString& path, const QString& tag = {});

    QString methodName() const;
    bool hasBody() const;
};

} // namespace quanta::desktop