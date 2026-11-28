#include "ui/DatasetsPage.h"

#include "datasets/DatasetManager.h"
#include "notifications/NotificationCenter.h"
#include "system/JsonUtil.h"
#include "ui/IconFactory.h"
#include "ui/Widgets.h"
#include "workspace/WorkspaceManager.h"

#include <QApplication>
#include <QColor>
#include <QDesktopServices>
#include <QDir>
#include <QFileDialog>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonObject>
#include <QLabel>
#include <QLocale>
#include <QMessageBox>
#include <QProgressBar>
#include <QPushButton>
#include <QSplitter>
#include <QTableWidget>
#include <QTextBrowser>
#include <QUrl>
#include <QVBoxLayout>

namespace quanta::desktop {

DatasetsPage::DatasetsPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    setObjectName(QStringLiteral("Page"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(24, 20, 24, 20);
    layout->setSpacing(12);
    auto* header = new PageHeader();
    header->setTitle(QStringLiteral("Datasets"));
    header->setSubtitle(QStringLiteral("Import, validate, fingerprint, and manage local market data."));
    auto* import = Ui::button(QStringLiteral("Import dataset"), QStringLiteral("Primary"));
    import->setIcon(IconFactory::icon(AppIcon::Plus, QColor(Qt::white), 14));
    connect(import, &QPushButton::clicked, this, &DatasetsPage::importDataset);
    header->actions()->addWidget(import);
    auto* refreshButton = Ui::button(QStringLiteral("Refresh"), QStringLiteral("Ghost"));
    refreshButton->setIcon(IconFactory::icon(AppIcon::Sync, 15));
    connect(refreshButton, &QPushButton::clicked, this, &DatasetsPage::refresh);
    header->actions()->addWidget(refreshButton);
    layout->addWidget(header);

    m_status = Ui::muted(QStringLiteral("CSV and Parquet are supported. Imports are validated and hashed "
                                        "before entering the workspace."));
    layout->addWidget(m_status);
    m_progress = new QProgressBar();
    m_progress->setRange(0, 0);
    m_progress->setFixedHeight(5);
    m_progress->hide();
    layout->addWidget(m_progress);

    auto* splitter = new QSplitter(Qt::Vertical);
    auto* top = new QWidget();
    auto* topLayout = new QVBoxLayout(top);
    topLayout->setContentsMargins(0, 0, 0, 0);
    m_table = Ui::table({QStringLiteral("Dataset"), QStringLiteral("Format"), QStringLiteral("Rows"),
                         QStringLiteral("Range"), QStringLiteral("Size"), QStringLiteral("Imported")});
    m_table->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
    topLayout->addWidget(m_table);
    auto* actions = new QHBoxLayout();
    m_export = Ui::button(QStringLiteral("Export"));
    m_verify = Ui::button(QStringLiteral("Verify fingerprint"));
    m_delete = Ui::button(QStringLiteral("Delete"), QStringLiteral("Danger"));
    m_export->setEnabled(false);
    m_verify->setEnabled(false);
    m_delete->setEnabled(false);
    actions->addWidget(m_export);
    actions->addWidget(m_verify);
    actions->addStretch();
    actions->addWidget(m_delete);
    topLayout->addLayout(actions);
    splitter->addWidget(top);

    auto* detail = new QWidget();
    auto* detailLayout = new QHBoxLayout(detail);
    detailLayout->setContentsMargins(0, 0, 0, 0);
    auto* metadataCard = new Card(nullptr, QStringLiteral("Metadata and quality"));
    m_details = new QTextBrowser();
    m_details->setMarkdown(QStringLiteral("Select a dataset to inspect its columns, range, warnings, and "
                                          "SHA-256 fingerprint."));
    metadataCard->body()->addWidget(m_details);
    detailLayout->addWidget(metadataCard, 2);
    auto* previewCard = new Card(nullptr, QStringLiteral("Preview"));
    m_preview = Ui::table({});
    previewCard->body()->addWidget(m_preview);
    detailLayout->addWidget(previewCard, 3);
    splitter->addWidget(detail);
    splitter->setSizes({260, 320});
    layout->addWidget(splitter, 1);

    connect(m_table, &QTableWidget::itemSelectionChanged, this, &DatasetsPage::showSelection);
    connect(m_export, &QPushButton::clicked, this, &DatasetsPage::exportSelected);
    connect(m_verify, &QPushButton::clicked, this, &DatasetsPage::verifySelected);
    connect(m_delete, &QPushButton::clicked, this, &DatasetsPage::deleteSelected);
    connect(m_context.datasets, &DatasetManager::datasetsChanged, this, &DatasetsPage::refresh);
    connect(m_context.datasets, &DatasetManager::importStarted, this, [this](const QString& path) {
        m_status->setText(QStringLiteral("Importing %1…").arg(QFileInfo(path).fileName()));
        m_progress->show();
    });
    connect(m_context.datasets, &DatasetManager::importFinished, this,
            [this](const QString& id, bool success, const QString& error) {
                m_progress->hide();
                m_status->setText(success ? QStringLiteral("Dataset imported and fingerprinted.")
                                          : error);
                if (success)
                    openDataset(id);
            });

    refresh();
}

void DatasetsPage::refresh()
{
    const QString previous = m_selected;
    m_table->setRowCount(0);
    for (const DatasetInfo& dataset : m_context.datasets->datasets()) {
        const int row = m_table->rowCount();
        m_table->insertRow(row);
        auto* name = new QTableWidgetItem(dataset.name);
        name->setData(Qt::UserRole, dataset.id);
        m_table->setItem(row, 0, name);
        m_table->setItem(row, 1, new QTableWidgetItem(dataset.format.toUpper()));
        m_table->setItem(row, 2, new QTableWidgetItem(QLocale().toString(dataset.rows)));
        m_table->setItem(row, 3, new QTableWidgetItem(
            dataset.startDate.isEmpty() ? QStringLiteral("—")
                                        : QStringLiteral("%1 → %2").arg(dataset.startDate, dataset.endDate)));
        m_table->setItem(row, 4, new QTableWidgetItem(JsonUtil::formatBytes(dataset.sizeBytes)));
        m_table->setItem(row, 5, new QTableWidgetItem(Ui::timeAgo(dataset.importedAt)));
        if (dataset.id == previous)
            m_table->selectRow(row);
    }
    if (m_table->rowCount() == 0) {
        m_details->setMarkdown(QStringLiteral("No datasets yet.\n\nUse **Import dataset** to add a CSV or "
                                              "Parquet file. Large files are copied into the workspace and "
                                              "streamed for validation."));
        m_preview->setRowCount(0);
        m_preview->setColumnCount(0);
        m_selected.clear();
    }
    m_table->setSelectionBehavior(QAbstractItemView::SelectRows);
}

void DatasetsPage::openDataset(const QString& id)
{
    m_selected = id;
    for (int row = 0; row < m_table->rowCount(); ++row) {
        if (m_table->item(row, 0)->data(Qt::UserRole).toString() == id) {
            m_table->selectRow(row);
            break;
        }
    }
    showSelection();
}

QString DatasetsPage::selectedId() const
{
    const int row = m_table->currentRow();
    if (row < 0 || !m_table->item(row, 0))
        return {};
    return m_table->item(row, 0)->data(Qt::UserRole).toString();
}

void DatasetsPage::showSelection()
{
    const QString id = selectedId();
    if (id.isEmpty())
        return;
    m_selected = id;
    m_export->setEnabled(true);
    m_verify->setEnabled(true);
    m_delete->setEnabled(true);
    const DatasetInfo dataset = m_context.datasets->dataset(id);
    QString markdown = QStringLiteral("# %1\n\n").arg(dataset.name);
    markdown += QStringLiteral("| Field | Value |\n| --- | --- |\n");
    markdown += QStringLiteral("| Format | %1 |\n| Rows | %2 |\n| Columns | %3 |\n")
                    .arg(dataset.format.toUpper())
                    .arg(QLocale().toString(dataset.rows))
                    .arg(dataset.columns.size());
    markdown += QStringLiteral("| Date range | %1 → %2 |\n")
                    .arg(dataset.startDate.isEmpty() ? QStringLiteral("—") : dataset.startDate,
                         dataset.endDate.isEmpty() ? QStringLiteral("—") : dataset.endDate);
    markdown += QStringLiteral("| Size | %1 |\n| SHA-256 | `%2` |\n| Imported | %3 |\n| Location | `%4` |\n")
                    .arg(JsonUtil::formatBytes(dataset.sizeBytes), dataset.sha256, dataset.importedAt,
                         dataset.path);
    if (!dataset.columns.isEmpty()) {
        markdown += QStringLiteral("\n## Columns\n\n");
        QStringList names = dataset.columns;
        markdown += QStringLiteral("`%1`\n").arg(names.join(QStringLiteral("`, `")));
    }
    if (!dataset.warnings.isEmpty()) {
        markdown += QStringLiteral("\n## Warnings\n\n");
        for (const QString& warning : dataset.warnings)
            markdown += QStringLiteral("- %1\n").arg(warning);
    }
    if (!dataset.quality.isEmpty()) {
        markdown += QStringLiteral("\n## Quality\n\n");
        for (auto it = dataset.quality.constBegin(); it != dataset.quality.constEnd(); ++it)
            markdown += QStringLiteral("- **%1:** %2\n").arg(it.key(), it.value().toVariant().toString());
    }
    m_details->setMarkdown(markdown);
    refreshPreview(id);
}

void DatasetsPage::refreshPreview(const QString& id)
{
    QApplication::setOverrideCursor(Qt::WaitCursor);
    const DatasetManager::Preview preview = m_context.datasets->preview(id, 100);
    QApplication::restoreOverrideCursor();
    if (!preview.warning.isEmpty() && preview.rows.isEmpty()) {
        m_preview->setRowCount(0);
        m_preview->setColumnCount(0);
        m_status->setText(preview.warning);
        return;
    }
    m_preview->clear();
    m_preview->setColumnCount(preview.headers.size());
    m_preview->setHorizontalHeaderLabels(preview.headers);
    m_preview->setRowCount(preview.rows.size());
    for (int row = 0; row < preview.rows.size(); ++row) {
        const QStringList& values = preview.rows.at(row);
        for (int column = 0; column < preview.headers.size(); ++column)
            m_preview->setItem(row, column,
                               new QTableWidgetItem(column < values.size() ? values.at(column) : QString()));
    }
    m_preview->resizeColumnsToContents();
    if (!preview.warning.isEmpty())
        m_status->setText(preview.warning);
}

void DatasetsPage::importDatasetDialog()
{
    importDataset();
}

void DatasetsPage::importDataset()
{
    const QString path = QFileDialog::getOpenFileName(
        this, QStringLiteral("Import dataset"), QString(),
        QStringLiteral("Data files (*.csv *.parquet);;CSV (*.csv);;Parquet (*.parquet)"));
    if (path.isEmpty())
        return;
    m_context.datasets->importFile(path, QFileInfo(path).completeBaseName());
}

void DatasetsPage::exportSelected()
{
    const QString id = selectedId();
    if (id.isEmpty())
        return;
    const DatasetInfo dataset = m_context.datasets->dataset(id);
    const QString extension = dataset.format;
    const QString path = QFileDialog::getSaveFileName(
        this, QStringLiteral("Export dataset"),
        QDir(m_context.workspace->root()).filePath(QStringLiteral("exports/%1.%2")
                                                       .arg(JsonUtil::safeFileName(dataset.name), extension)),
        QStringLiteral("%1 (*.%2)").arg(extension.toUpper(), extension));
    if (path.isEmpty())
        return;
    QString error;
    if (!m_context.datasets->exportFile(id, path, &error)) {
        QMessageBox::warning(this, QStringLiteral("Export dataset"), error);
        return;
    }
    m_context.notifications->notify(QStringLiteral("Dataset exported"), path,
                                    QStringLiteral("dataset-export"), true);
}

void DatasetsPage::verifySelected()
{
    const QString id = selectedId();
    if (id.isEmpty())
        return;
    bool matches = false;
    QString error;
    if (!m_context.datasets->verifyFingerprint(id, &matches, &error)) {
        QMessageBox::warning(this, QStringLiteral("Verify dataset"), error);
        return;
    }
    QMessageBox::information(this, QStringLiteral("Dataset fingerprint"),
                             matches ? QStringLiteral("The file matches its recorded SHA-256 fingerprint.")
                                     : QStringLiteral("The file content no longer matches the recorded "
                                                      "fingerprint. Re-import it before using it in research."));
}

void DatasetsPage::deleteSelected()
{
    const QString id = selectedId();
    if (id.isEmpty())
        return;
    if (QMessageBox::question(this, QStringLiteral("Delete dataset"),
                              QStringLiteral("Delete this dataset from the workspace? This cannot be undone."))
        != QMessageBox::Yes)
        return;
    QString error;
    if (!m_context.datasets->removeDataset(id, &error)) {
        QMessageBox::warning(this, QStringLiteral("Delete dataset"), error);
        return;
    }
    m_selected.clear();
    m_details->setMarkdown(QStringLiteral("Dataset deleted."));
    m_preview->setRowCount(0);
    refresh();
}

} // namespace quanta::desktop