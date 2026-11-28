#pragma once

#include <QWidget>

#include "app/AppContext.h"

class QLabel;
class QLineEdit;
class QPushButton;
class QTableWidget;
class QTextBrowser;

namespace quanta::desktop {

class CertificatesPage : public QWidget
{
    Q_OBJECT
public:
    explicit CertificatesPage(const AppContext& context, QWidget* parent = nullptr);

    void refresh();

private:
    void rebuild();
    void showSelection();
    void downloadSelected();
    void openSelectedPdf();
    void copyVerificationLink();
    void verify(const QString& identifier);
    QString selectedId() const;

    AppContext m_context;
    QTableWidget* m_table = nullptr;
    QTextBrowser* m_details = nullptr;
    QLabel* m_status = nullptr;
    QLineEdit* m_verifyInput = nullptr;
    QPushButton* m_download = nullptr;
    QPushButton* m_openPdf = nullptr;
    QPushButton* m_copyLink = nullptr;
};

} // namespace quanta::desktop