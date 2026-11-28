#pragma once

#include <QJsonArray>
#include <QJsonObject>
#include <QObject>
#include <QString>
#include <functional>

namespace quanta::desktop {

class ApiClient;
class AuthManager;
class OfflineStore;
class WorkspaceManager;

class CertificateService : public QObject
{
    Q_OBJECT
public:
    explicit CertificateService(ApiClient& api, AuthManager& auth, OfflineStore& offline,
                                WorkspaceManager& workspace, QObject* parent = nullptr);

    void refresh();
    QJsonArray certificates() const;
    bool loading() const;
    QString lastError() const;

    void verify(const QString& identifier,
                std::function<void(bool, const QJsonObject&, const QString&)> done);
    void downloadPdf(const QString& identifier,
                     std::function<void(bool, const QString&)> done);
    QString cachedPdfPath(const QString& identifier) const;

signals:
    void certificatesChanged();
    void loadingChanged(bool loading);
    void errorOccurred(const QString& message);
    void pdfDownloaded(const QString& identifier, const QString& path);

private:
    QString pdfDirectory() const;
    ApiClient& m_api;
    AuthManager& m_auth;
    OfflineStore& m_offline;
    WorkspaceManager& m_workspace;
    QJsonArray m_certificates;
    bool m_loading = false;
    QString m_lastError;
};

} // namespace quanta::desktop