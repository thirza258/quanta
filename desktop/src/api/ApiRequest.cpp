#include "api/ApiRequest.h"

namespace quanta::desktop {

ApiRequest ApiRequest::get(const QString& path, const QString& tag)
{
    ApiRequest request;
    request.method = ApiMethod::Get;
    request.path = path;
    request.requestTag = tag;
    request.retryable = true;
    request.retries = 1;
    return request;
}

ApiRequest ApiRequest::post(const QString& path, const QJsonDocument& body, const QString& tag)
{
    ApiRequest request;
    request.method = ApiMethod::Post;
    request.path = path;
    request.body = body;
    request.requestTag = tag;
    return request;
}

ApiRequest ApiRequest::put(const QString& path, const QJsonDocument& body, const QString& tag)
{
    ApiRequest request;
    request.method = ApiMethod::Put;
    request.path = path;
    request.body = body;
    request.requestTag = tag;
    return request;
}

ApiRequest ApiRequest::patch(const QString& path, const QJsonDocument& body, const QString& tag)
{
    ApiRequest request;
    request.method = ApiMethod::Patch;
    request.path = path;
    request.body = body;
    request.requestTag = tag;
    return request;
}

ApiRequest ApiRequest::remove(const QString& path, const QString& tag)
{
    ApiRequest request;
    request.method = ApiMethod::Delete;
    request.path = path;
    request.requestTag = tag;
    return request;
}

QString ApiRequest::methodName() const
{
    switch (method) {
    case ApiMethod::Get:
        return QStringLiteral("GET");
    case ApiMethod::Post:
        return QStringLiteral("POST");
    case ApiMethod::Put:
        return QStringLiteral("PUT");
    case ApiMethod::Patch:
        return QStringLiteral("PATCH");
    case ApiMethod::Delete:
        return QStringLiteral("DELETE");
    }
    return QStringLiteral("GET");
}

bool ApiRequest::hasBody() const
{
    return method == ApiMethod::Post || method == ApiMethod::Put || method == ApiMethod::Patch;
}

} // namespace quanta::desktop