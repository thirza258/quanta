#pragma once

#include <QWidget>

#include "app/AppContext.h"

class QLabel;
class QTableWidget;
class QTextBrowser;
class QPushButton;
class QProgressBar;

namespace quanta::desktop {

class DatasetsPage : public QWidget
{
    Q_OBJECT
public:
    explicit DatasetsPage(const AppContext& context, QWidget* parent = nullptr);

    void refresh();
    void openDataset(const QString& id);
    void importDatasetDialog();

private:
    void importDataset();
    void exportSelected();
    void verifySelected();
    void deleteSelected();
    void showSelection();
    void refreshPreview(const QString& id);
    QString selectedId() const;

    AppContext m_context;
    QTableWidget* m_table = nullptr;
    QTextBrowser* m_details = nullptr;
    QTableWidget* m_preview = nullptr;
    QLabel* m_status = nullptr;
    QLabel* m_empty = nullptr;
    QProgressBar* m_progress = nullptr;
    QPushButton* m_export = nullptr;
    QPushButton* m_verify = nullptr;
    QPushButton* m_delete = nullptr;
    QString m_selected;
};

} // namespace quanta::desktop