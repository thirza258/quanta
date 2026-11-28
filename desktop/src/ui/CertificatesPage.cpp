#include "ui/CertificatesPage.h"

#include "api/ApiClient.h"
#include "auth/AuthManager.h"
#include "certificates/CertificateService.h"
#include "notifications/NotificationCenter.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "ui/IconFactory.h"
#include "ui/Widgets.h"

#include <QApplication>
#include <QClipboard>
#include <QDesktopServices>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QMessageBox>
#include <QPushButton>
#include <QSplitter>
#include <QTableWidget>
#include <QTextBrowser>
#include <QUrl>
#include <QVBoxLayout>

namespace quanta::desktop {

CertificatesPage::CertificatesPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    setObjectName(QStringLiteral("Page"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(24, 20, 24, 20);
    layout->setSpacing(12);
    auto* header = new PageHeader();
    header->setTitle(QStringLiteral("Certificates"));
    header->setSubtitle(QStringLiteral("Issued credentials, verification, and offline copies."));
    auto* refresh = Ui::button(QStringLiteral("Refresh"), QStringLiteral("Ghost"));
    refresh->setIcon(IconFactory::icon(AppIcon::Sync, 15));
    connect(refresh, &QPushButton::clicked, m_context.certificates, &CertificateService::refresh);
    header->actions()->addWidget(refresh);
    layout->addWidget(header);

    auto* verifyRow = new QHBoxLayout();
    m_verifyInput = new QLineEdit();
    m_verifyInput->setPlaceholderText(QStringLiteral("Verify a certificate ID, e.g. QTA-…"));
    auto* verifyButton = Ui::button(QStringLiteral("Verify online"));
    connect(verifyButton, &QPushButton::clicked, this, [this]() { verify(m_verifyInput->text()); });
    verifyRow->addWidget(m_verifyInput, 1);
    verifyRow->addWidget(verifyButton);
    layout->addLayout(verifyRow);

    m_status = Ui::muted(QStringLiteral("Certificates are issued by the Quanta server. Downloaded PDFs remain "
                                        "available offline."));
    m_status->setWordWrap(true);
    layout->addWidget(m_status);

    auto* splitter = new QSplitter(Qt::Vertical);
    m_table = Ui::table({QStringLiteral("Course"), QStringLiteral("Recipient"),
                         QStringLiteral("Issued"), QStringLiteral("Identifier")});
    m_table->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
    splitter->addWidget(m_table);
    auto* detailCard = new Card(nullptr, QStringLiteral("Certificate"));
    m_details = new QTextBrowser();
    m_details->setMarkdown(QStringLiteral("Sign in to load your certificates, or verify any certificate ID "
                                          "above. Downloaded certificates stay viewable offline."));
    detailCard->body()->addWidget(m_details);
    auto* actions = new QHBoxLayout();
    m_download = Ui::button(QStringLiteral("Download PDF"), QStringLiteral("Primary"));
    m_download->setIcon(IconFactory::icon(AppIcon::Download, QColor(Qt::white), 14));
    m_openPdf = Ui::button(QStringLiteral("Open PDF"));
    m_copyLink = Ui::button(QStringLiteral("Copy verification link"));
    m_download->setEnabled(false);
    m_openPdf->setEnabled(false);
    m_copyLink->setEnabled(false);
    connect(m_download, &QPushButton::clicked, this, &CertificatesPage::downloadSelected);
    connect(m_openPdf, &QPushButton::clicked, this, &CertificatesPage::openSelectedPdf);
    connect(m_copyLink, &QPushButton::clicked, this, &CertificatesPage::copyVerificationLink);
    actions->addWidget(m_download);
    actions->addWidget(m_openPdf);
    actions->addStretch();
    actions->addWidget(m_copyLink);
    detailCard->body()->addLayout(actions);
    splitter->addWidget(detailCard);
    splitter->setSizes({260, 320});
    layout->addWidget(splitter, 1);

    connect(m_table, &QTableWidget::itemSelectionChanged, this, &CertificatesPage::showSelection);
    connect(m_context.certificates, &CertificateService::certificatesChanged, this, &CertificatesPage::rebuild);
    connect(m_context.certificates, &CertificateService::pdfDownloaded, this,
            [this](const QString& identifier, const QString& path) {
                m_status->setText(QStringLiteral("PDF saved to %1").arg(path));
                m_context.notifications->notify(QStringLiteral("Certificate downloaded"),
                                                QFileInfo(path).fileName(),
                                                QStringLiteral("certificate-pdf"), true);
                Q_UNUSED(identifier)
            });
    connect(m_context.certificates, &CertificateService::errorOccurred, this, [this](const QString& message) {
        m_status->setText(message);
    });
    connect(m_context.auth, &AuthManager::authenticated, this, [this](const UserProfile&) {
        m_context.certificates->refresh();
    });

    rebuild();
}

void CertificatesPage::refresh()
{
    m_context.certificates->refresh();
    rebuild();
}

void CertificatesPage::rebuild()
{
    const QString previous = selectedId();
    m_table->setRowCount(0);
    for (const QJsonValue& value : m_context.certificates->certificates()) {
        const QJsonObject certificate = value.toObject();
        const int row = m_table->rowCount();
        m_table->insertRow(row);
        m_table->setItem(row, 0,
                         new QTableWidgetItem(JsonUtil::stringOr(certificate.value(QStringLiteral("courseTitle")))));
        m_table->setItem(row, 1,
                         new QTableWidgetItem(JsonUtil::stringOr(certificate.value(QStringLiteral("recipientName")))));
        m_table->setItem(row, 2,
                         new QTableWidgetItem(Ui::timeAgo(JsonUtil::stringOr(certificate.value(QStringLiteral("issuedAt"))))));
        auto* id = new QTableWidgetItem(JsonUtil::stringOr(certificate.value(QStringLiteral("id"))));
        id->setData(Qt::UserRole, JsonUtil::stringOr(certificate.value(QStringLiteral("id"))));
        m_table->setItem(row, 3, id);
        if (id->data(Qt::UserRole).toString() == previous)
            m_table->selectRow(row);
    }
    if (m_table->rowCount() == 0) {
        if (!m_context.auth->signedIn())
            m_status->setText(QStringLiteral("Sign in to load certificates issued to your account. "
                                             "Verification of a known ID is still available."));
        else
            m_status->setText(QStringLiteral("No certificates issued yet. Complete a course and pass its "
                                             "checkpoints to claim one on the web platform."));
    }
    if (!m_context.auth->signedIn())
        m_download->setEnabled(false);
}

QString CertificatesPage::selectedId() const
{
    const int row = m_table->currentRow();
    if (row < 0 || !m_table->item(row, 3))
        return {};
    return m_table->item(row, 3)->data(Qt::UserRole).toString();
}

void CertificatesPage::showSelection()
{
    const QString id = selectedId();
    if (id.isEmpty())
        return;
    for (const QJsonValue& value : m_context.certificates->certificates()) {
        const QJsonObject certificate = value.toObject();
        if (JsonUtil::stringOr(certificate.value(QStringLiteral("id"))) != id)
            continue;
        QString markdown = QStringLiteral("# %1\n\n").arg(
            JsonUtil::stringOr(certificate.value(QStringLiteral("courseTitle")), QStringLiteral("Certificate")));
        markdown += QStringLiteral("**Awarded to** %1\n\n")
                        .arg(JsonUtil::stringOr(certificate.value(QStringLiteral("recipientName"))));
        markdown += QStringLiteral("**Identifier** `%1`  \n**Issued** %2  \n**Study time** %3 minutes\n")
                        .arg(id, JsonUtil::stringOr(certificate.value(QStringLiteral("issuedAt"))),
                             QString::number(certificate.value(QStringLiteral("studyMinutes")).toInt()));
        if (certificate.contains(QStringLiteral("scoreBand")))
            markdown += QStringLiteral("**Score band** %1\n")
                            .arg(JsonUtil::stringOr(certificate.value(QStringLiteral("scoreBand"))));
        if (certificate.value(QStringLiteral("publicVerificationOptOut")).toBool())
            markdown += QStringLiteral("\n> Public verification withholds your name by your privacy choice.\n");
        markdown += QStringLiteral("\nThe server verifies this certificate by identifier. Downloaded PDFs "
                                   "remain available offline.");
        m_details->setMarkdown(markdown);
        m_download->setEnabled(true);
        m_openPdf->setEnabled(QFileInfo(m_context.certificates->cachedPdfPath(id)).exists());
        m_copyLink->setEnabled(true);
        return;
    }
}

void CertificatesPage::downloadSelected()
{
    const QString id = selectedId();
    if (id.isEmpty())
        return;
    m_download->setEnabled(false);
    m_status->setText(QStringLiteral("Downloading certificate PDF…"));
    m_context.certificates->downloadPdf(id, [this](bool ok, const QString& detail) {
        m_download->setEnabled(true);
        if (!ok) {
            m_status->setText(detail);
            return;
        }
        m_openPdf->setEnabled(true);
        m_status->setText(QStringLiteral("Certificate saved offline: %1").arg(detail));
    });
}

void CertificatesPage::openSelectedPdf()
{
    const QString id = selectedId();
    if (id.isEmpty())
        return;
    const QString path = m_context.certificates->cachedPdfPath(id);
    if (!QFileInfo::exists(path)) {
        m_status->setText(QStringLiteral("Download the PDF first to open it offline."));
        return;
    }
    QDesktopServices::openUrl(QUrl::fromLocalFile(path));
}

void CertificatesPage::copyVerificationLink()
{
    const QString id = selectedId();
    if (id.isEmpty())
        return;
    const QString base = m_context.settings->serverUrl();
    const QString link = QStringLiteral("%1/verify/%2").arg(base, id);
    QApplication::clipboard()->setText(link);
    m_status->setText(QStringLiteral("Verification link copied: %1").arg(link));
}

void CertificatesPage::verify(const QString& identifier)
{
    if (identifier.trimmed().isEmpty()) {
        m_status->setText(QStringLiteral("Enter a certificate ID to verify."));
        return;
    }
    m_status->setText(QStringLiteral("Verifying…"));
    m_context.certificates->verify(identifier.trimmed(),
                                   [this](bool ok, const QJsonObject& certificate, const QString& error) {
        if (!ok) {
            QMessageBox::warning(this, QStringLiteral("Certificate verification"), error);
            m_status->setText(error);
            return;
        }
        const QString recipient = JsonUtil::stringOr(certificate.value(QStringLiteral("recipientName")));
        const QString course = JsonUtil::stringOr(certificate.value(QStringLiteral("courseTitle")));
        const QString issued = JsonUtil::stringOr(certificate.value(QStringLiteral("issuedAt")));
        QMessageBox box(this);
        box.setWindowTitle(QStringLiteral("Certificate verified"));
        box.setIcon(QMessageBox::Information);
        box.setText(QStringLiteral("This certificate is valid."));
        box.setInformativeText(QStringLiteral("%1\nAwarded to %2\nIssued %3")
                                   .arg(course, recipient, issued));
        box.exec();
        m_status->setText(QStringLiteral("Certificate verified."));
    });
}

} // namespace quanta::desktop