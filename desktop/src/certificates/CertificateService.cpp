#include "certificates/CertificateService.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "app/Paths.h"
#include "auth/AuthManager.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "workspace/OfflineStore.h"
#include "workspace/WorkspaceManager.h"

#include <QDir>
#include <QFile>
#include <QSaveFile>

namespace quanta::desktop {

CertificateService::CertificateService(ApiClient& api, AuthManager& auth, OfflineStore& offline,
                                       WorkspaceManager& workspace, QObject* parent)
    : QObject(parent)
    , m_api(api)
    , m_auth(auth)
    , m_offline(offline)
    , m_workspace(workspace)
{
    connect(&m_auth, &AuthManager::signedOut, this, [this]() {
        m_certificates = m_offline.certificates();
        emit certificatesChanged();
    });
    connect(&m_auth, &AuthManager::authenticated, this, [this](const UserProfile&) {
        refresh();
    });
}

void CertificateService::refresh()
{
    m_certificates = m_offline.certificates();
    if (!m_certificates.isEmpty())
        emit certificatesChanged();
    if (!m_auth.signedIn() || m_auth.user().id == QLatin1String("offline")) {
        m_lastError = QStringLiteral("Sign in to load the certificates issued to your account.");
        emit certificatesChanged();
        return;
    }
    if (m_loading)
        return;
    m_loading = true;
    emit loadingChanged(true);
    m_api.get(ApiEndpoints::certificates(), [this](const ApiResponse& response) {
        m_loading = false;
        emit loadingChanged(false);
        if (!response.ok()) {
            m_lastError = response.actionableMessage();
            if (m_certificates.isEmpty())
                emit errorOccurred(m_lastError);
            emit certificatesChanged();
            return;
        }
        m_certificates = response.object().value(QStringLiteral("certificates")).toArray();
        m_offline.cacheCertificates(m_certificates);
        m_lastError.clear();
        emit certificatesChanged();
        Logger::info(QStringLiteral("certificates"), QStringLiteral("Certificates refreshed."),
                     {{QStringLiteral("count"), m_certificates.size()}});
    }, QStringLiteral("certificates"));
}

QJsonArray CertificateService::certificates() const { return m_certificates; }
bool CertificateService::loading() const { return m_loading; }
QString CertificateService::lastError() const { return m_lastError; }

void CertificateService::verify(const QString& identifier,
                                std::function<void(bool, const QJsonObject&, const QString&)> done)
{
    const QString clean = identifier.trimmed();
    if (clean.isEmpty()) {
        if (done)
            done(false, {}, QStringLiteral("Enter a certificate identifier."));
        return;
    }
    m_api.get(ApiEndpoints::certificateVerify(clean), [done](const ApiResponse& response) {
        if (!response.ok()) {
            if (done)
                done(false, {}, response.actionableMessage());
            return;
        }
        if (done)
            done(true, response.object().value(QStringLiteral("certificate")).toObject(), QString());
    }, QStringLiteral("certificate-verify"));
}

void CertificateService::downloadPdf(const QString& identifier,
                                     std::function<void(bool, const QString&)> done)
{
    const QString clean = identifier.trimmed();
    m_api.get(ApiEndpoints::certificatePdf(clean), [this, clean, done](const ApiResponse& response) {
        if (!response.ok() || response.raw.isEmpty()) {
            if (done)
                done(false, response.actionableMessage());
            return;
        }
        if (response.raw.left(5) != QByteArrayLiteral("%PDF-")) {
            if (done)
                done(false, QStringLiteral("The server did not return a valid PDF."));
            return;
        }
        QString dirError;
        if (!Paths::ensureDir(pdfDirectory(), &dirError)) {
            if (done)
                done(false, dirError);
            return;
        }
        const QString path = cachedPdfPath(clean);
        QSaveFile file(path);
        if (!file.open(QIODevice::WriteOnly) || file.write(response.raw) != response.raw.size()
            || !file.commit()) {
            if (done)
                done(false, QStringLiteral("Unable to save the certificate PDF."));
            return;
        }
        emit pdfDownloaded(clean, path);
        if (done)
            done(true, path);
    }, QStringLiteral("certificate-pdf"));
}

QString CertificateService::cachedPdfPath(const QString& identifier) const
{
    return QDir(pdfDirectory()).filePath(
        QStringLiteral("%1.pdf").arg(JsonUtil::safeFileName(identifier, QStringLiteral("certificate"))));
}

QString CertificateService::pdfDirectory() const
{
    const QString root = m_workspace.isOpen() ? m_workspace.root() : Paths::defaultWorkspace();
    return QDir(Paths::exportsDir(root)).filePath(QStringLiteral("certificates"));
}

} // namespace quanta::desktop