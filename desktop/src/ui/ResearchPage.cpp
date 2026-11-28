#include "ui/ResearchPage.h"

#include "api/ApiClient.h"
#include "auth/AuthManager.h"
#include "notifications/NotificationCenter.h"
#include "research/ResearchService.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "ui/Dialogs.h"
#include "ui/IconFactory.h"
#include "ui/Widgets.h"
#include "workspace/WorkspaceManager.h"

#include <QApplication>
#include <QColor>
#include <QDateTime>
#include <QDialog>
#include <QDir>
#include <QFileDialog>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonArray>
#include <QLabel>
#include <QListWidget>
#include <QMessageBox>
#include <QPalette>
#include <QPushButton>
#include <QSplitter>
#include <QTabWidget>
#include <QTableWidget>
#include <QTextBrowser>
#include <QVBoxLayout>

namespace quanta::desktop {

namespace {

QString metricText(const QJsonObject& metrics, const QString& key, bool percent = false)
{
    const QJsonValue value = metrics.value(key);
    if (value.isNull() || value.isUndefined())
        return QStringLiteral("—");
    if (value.isDouble()) {
        if (percent)
            return QStringLiteral("%1%").arg(value.toDouble() * 100.0, 0, 'f', 2);
        return QString::number(value.toDouble(), 'f', 2);
    }
    return value.toVariant().toString();
}

QColor statusColor(const QString& status)
{
    if (status == QLatin1String("running") || status == QLatin1String("queued")
        || status == QLatin1String("active"))
        return QColor(QStringLiteral("#b58200"));
    if (status == QLatin1String("completed") || status == QLatin1String("validated"))
        return QColor(QStringLiteral("#22a06b"));
    if (status == QLatin1String("failed") || status == QLatin1String("interrupted"))
        return QColor(QStringLiteral("#c05667"));
    return {};
}

QString complexityLabel(const QJsonObject& experiment)
{
    const QJsonObject metrics = experiment.value(QStringLiteral("metrics")).toObject();
    if (metrics.isEmpty()) {
        const bool active = experiment.value(QStringLiteral("active")).toBool();
        return active ? QStringLiteral("Running") : QStringLiteral("—");
    }
    return metricText(metrics, QStringLiteral("sharpe"));
}

} // namespace

ResearchPage::ResearchPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    setObjectName(QStringLiteral("Page"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(24, 20, 24, 20);
    layout->setSpacing(12);
    auto* header = new PageHeader();
    header->setTitle(QStringLiteral("Research"));
    header->setSubtitle(QStringLiteral("Register hypotheses, sweep parameters, validate robustness, and keep "
                                       "provenance for every result."));
    auto* newButton = Ui::button(QStringLiteral("New experiment"), QStringLiteral("Primary"));
    newButton->setIcon(IconFactory::icon(AppIcon::Plus, QColor(Qt::white), 14));
    connect(newButton, &QPushButton::clicked, this, &ResearchPage::createExperiment);
    header->actions()->addWidget(newButton);
    auto* refreshButton = Ui::button(QStringLiteral("Refresh"), QStringLiteral("Ghost"));
    refreshButton->setIcon(IconFactory::icon(AppIcon::Sync, 15));
    connect(refreshButton, &QPushButton::clicked, m_context.research, &ResearchService::refreshExperiments);
    header->actions()->addWidget(refreshButton);
    layout->addWidget(header);

    m_tabs = new QTabWidget();
    auto* registryTab = new QWidget();
    auto* registryLayout = new QHBoxLayout(registryTab);
    registryLayout->setContentsMargins(8, 8, 8, 8);
    auto* registrySplitter = new QSplitter(Qt::Vertical);
    m_registry = Ui::table({QStringLiteral("Experiment"), QStringLiteral("Status"), QStringLiteral("Sharpe"),
                            QStringLiteral("Return"), QStringLiteral("Runs"), QStringLiteral("Updated")});
    m_registry->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
    registrySplitter->addWidget(m_registry);
    auto* lower = new QWidget();
    auto* lowerLayout = new QHBoxLayout(lower);
    lowerLayout->setContentsMargins(0, 0, 0, 0);
    auto* detailCard = new Card(nullptr, QStringLiteral("Details"));
    m_detail = new QTextBrowser();
    m_detail->setMinimumHeight(180);
    m_detail->setMarkdown(QStringLiteral("Select an experiment to inspect its hypothesis, metrics, and run "
                                         "history."));
    detailCard->body()->addWidget(m_detail, 1);
    auto* actionRow = new QHBoxLayout();
    m_start = Ui::button(QStringLiteral("Run experiment"));
    m_rerun = Ui::button(QStringLiteral("Reproduce last run"));
    m_report = Ui::button(QStringLiteral("Export report"));
    m_delete = Ui::button(QStringLiteral("Delete"), QStringLiteral("Danger"));
    m_start->setEnabled(false);
    m_rerun->setEnabled(false);
    m_report->setEnabled(false);
    m_delete->setEnabled(false);
    actionRow->addWidget(m_start);
    actionRow->addWidget(m_rerun);
    actionRow->addWidget(m_report);
    actionRow->addStretch();
    actionRow->addWidget(m_delete);
    detailCard->body()->addLayout(actionRow);
    connect(m_start, &QPushButton::clicked, this, &ResearchPage::startSelectedRun);
    connect(m_rerun, &QPushButton::clicked, this, &ResearchPage::rerunSelected);
    connect(m_report, &QPushButton::clicked, this, &ResearchPage::exportSelectedReport);
    connect(m_delete, &QPushButton::clicked, this, &ResearchPage::deleteSelected);
    lowerLayout->addWidget(detailCard, 3);
    auto* queueCard = new Card(nullptr, QStringLiteral("Run queue"));
    m_queue = new QListWidget();
    m_queue->setMaximumHeight(200);
    queueCard->body()->addWidget(m_queue);
    queueCard->body()->addWidget(Ui::muted(QStringLiteral("Polling updates every 2.5 seconds while server runs "
                                                          "are active.")));
    lowerLayout->addWidget(queueCard, 2);
    registrySplitter->addWidget(lower);
    registrySplitter->setSizes({260, 330});
    registryLayout->addWidget(registrySplitter);
    m_tabs->addTab(registryTab, QStringLiteral("Registry"));

    auto* localTab = new QWidget();
    auto* localLayout = new QVBoxLayout(localTab);
    localLayout->setContentsMargins(8, 8, 8, 8);
    m_local = Ui::table({QStringLiteral("Title"), QStringLiteral("Strategy"), QStringLiteral("Symbol"),
                         QStringLiteral("Sharpe"), QStringLiteral("Created")});
    m_local->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
    localLayout->addWidget(m_local);
    auto* localActions = new QHBoxLayout();
    auto* openLocal = Ui::button(QStringLiteral("Open report"));
    auto* deleteLocal = Ui::button(QStringLiteral("Delete"), QStringLiteral("Danger"));
    auto* runLab = Ui::button(QStringLiteral("Open Strategy Lab"));
    localActions->addWidget(openLocal);
    localActions->addWidget(deleteLocal);
    localActions->addStretch();
    localActions->addWidget(runLab);
    localLayout->addLayout(localActions);
    m_tabs->addTab(localTab, QStringLiteral("Local research"));
    layout->addWidget(m_tabs, 1);

    connect(m_registry, &QTableWidget::itemSelectionChanged, this, [this]() {
        const int row = m_registry->currentRow();
        if (row < 0)
            return;
        QTableWidgetItem* item = m_registry->item(row, 0);
        if (item)
            showDetail(item->data(Qt::UserRole).toString());
    });
    connect(openLocal, &QPushButton::clicked, this, [this]() {
        const int row = m_local->currentRow();
        if (row < 0)
            return;
        showLocalReport(m_local->item(row, 0)->data(Qt::UserRole).toString());
    });
    connect(deleteLocal, &QPushButton::clicked, this, [this]() {
        const int row = m_local->currentRow();
        if (row < 0)
            return;
        const QString id = m_local->item(row, 0)->data(Qt::UserRole).toString();
        m_context.research->removeLocalExperiment(id);
        rebuildLocal();
    });
    connect(runLab, &QPushButton::clicked, this, &ResearchPage::openStrategyLab);
    connect(m_context.research, &ResearchService::experimentsChanged, this, &ResearchPage::refresh);
    connect(m_context.research, &ResearchService::localExperimentsChanged, this, &ResearchPage::rebuildLocal);
    connect(m_context.research, &ResearchService::loadingChanged, this, [this](bool loading) {
        m_start->setEnabled(!loading && !m_selectedId.isEmpty());
    });
    connect(m_context.research, &ResearchService::runCompleted, this, [this](const QJsonObject& experiment) {
        const QString title = JsonUtil::stringOr(experiment.value(QStringLiteral("title")));
        m_context.notifications->notify(QStringLiteral("Research experiment completed"), title,
                                        QStringLiteral("research-complete"), true);
        refresh();
    });
    connect(m_context.research, &ResearchService::errorOccurred, this, [this](const QString& message) {
        m_detail->setMarkdown(QStringLiteral("**Unable to refresh research.**\n\n%1").arg(message));
    });

    refresh();
}

void ResearchPage::refresh()
{
    rebuildRegistry();
    rebuildLocal();
    refreshQueue();
    if (!m_selectedId.isEmpty())
        showDetail(m_selectedId);
}

void ResearchPage::openExperiment(const QString& experimentId)
{
    if (experimentId.isEmpty())
        return;
    m_tabs->setCurrentIndex(0);
    showDetail(experimentId);
    for (int row = 0; row < m_registry->rowCount(); ++row) {
        if (m_registry->item(row, 0)
            && m_registry->item(row, 0)->data(Qt::UserRole).toString() == experimentId) {
            m_registry->selectRow(row);
            break;
        }
    }
}

void ResearchPage::rebuildRegistry()
{
    const QString selected = m_selectedId;
    m_registry->setRowCount(0);
    const QJsonArray experiments = m_context.research->experiments();
    for (const QJsonValue& value : experiments) {
        const QJsonObject experiment = value.toObject();
        const int row = m_registry->rowCount();
        m_registry->insertRow(row);
        auto* title = new QTableWidgetItem(JsonUtil::stringOr(experiment.value(QStringLiteral("title"))));
        title->setData(Qt::UserRole, JsonUtil::stringOr(experiment.value(QStringLiteral("id"))));
        m_registry->setItem(row, 0, title);
        const QString status = JsonUtil::stringOr(experiment.value(QStringLiteral("status")));
        auto* statusItem = new QTableWidgetItem(status);
        statusItem->setForeground(statusColor(status));
        m_registry->setItem(row, 1, statusItem);
        const QJsonObject metrics = experiment.value(QStringLiteral("metrics")).toObject();
        m_registry->setItem(row, 2, new QTableWidgetItem(metricText(metrics, QStringLiteral("sharpe"))));
        m_registry->setItem(row, 3,
                            new QTableWidgetItem(metricText(metrics, QStringLiteral("cagr"), true)));
        m_registry->setItem(row, 4,
                            new QTableWidgetItem(QString::number(experiment.value(QStringLiteral("run_count")).toInt())));
        m_registry->setItem(row, 5,
                            new QTableWidgetItem(Ui::timeAgo(JsonUtil::stringOr(experiment.value(QStringLiteral("updated_at"))))));
        if (JsonUtil::stringOr(experiment.value(QStringLiteral("id"))) == selected)
            m_registry->selectRow(row);
    }
    if (m_registry->rowCount() == 0) {
        m_registry->setRowCount(1);
        auto* empty = new QTableWidgetItem(m_context.api->online()
                                               ? QStringLiteral("No experiments yet. Create one to register "
                                                                "a hypothesis and start a run.")
                                               : QStringLiteral("Research requires the Quanta server. Your local "
                                                                "Strategy Lab experiments remain available."));
        empty->setForeground(QApplication::palette().color(QPalette::PlaceholderText));
        m_registry->setItem(0, 0, empty);
        m_registry->setSpan(0, 0, 1, 6);
    }
    if (selected.isEmpty() && m_registry->rowCount() > 0 && !m_registry->item(0, 0)->data(Qt::UserRole).toString().isEmpty()) {
        m_registry->selectRow(0);
    }
}

void ResearchPage::rebuildLocal()
{
    m_local->setRowCount(0);
    for (const QJsonValue& value : m_context.research->localExperiments()) {
        const QJsonObject experiment = value.toObject();
        const int row = m_local->rowCount();
        m_local->insertRow(row);
        auto* title = new QTableWidgetItem(JsonUtil::stringOr(experiment.value(QStringLiteral("title")),
                                                             QStringLiteral("Local experiment")));
        title->setData(Qt::UserRole, JsonUtil::stringOr(experiment.value(QStringLiteral("id"))));
        m_local->setItem(row, 0, title);
        const QJsonObject config = experiment.value(QStringLiteral("config")).toObject();
        m_local->setItem(row, 1, new QTableWidgetItem(JsonUtil::stringOr(config.value(QStringLiteral("strategy")))));
        m_local->setItem(row, 2, new QTableWidgetItem(JsonUtil::stringOr(config.value(QStringLiteral("symbol")))));
        m_local->setItem(row, 3, new QTableWidgetItem(metricText(experiment.value(QStringLiteral("metrics")).toObject(),
                                                                 QStringLiteral("sharpe"))));
        m_local->setItem(row, 4, new QTableWidgetItem(Ui::timeAgo(JsonUtil::stringOr(experiment.value(QStringLiteral("created_at"))))));
    }
}

void ResearchPage::refreshQueue()
{
    m_queue->clear();
    bool any = false;
    for (const QJsonValue& value : m_context.research->experiments()) {
        const QJsonObject experiment = value.toObject();
        const QString status = JsonUtil::stringOr(experiment.value(QStringLiteral("status")));
        if (status != QLatin1String("running") && status != QLatin1String("queued")
            && !experiment.value(QStringLiteral("active")).toBool())
            continue;
        any = true;
        auto* item = new QListWidgetItem(QStringLiteral("%1\n%2 · %3")
                                             .arg(JsonUtil::stringOr(experiment.value(QStringLiteral("title"))),
                                                  status,
                                                  JsonUtil::stringOr(experiment.value(QStringLiteral("dataset")))));
        item->setForeground(statusColor(status));
        m_queue->addItem(item);
    }
    if (!any) {
        auto* item = new QListWidgetItem(QStringLiteral("No active runs. Completed results stay registered "
                                                        "with their provenance."));
        item->setForeground(QApplication::palette().color(QPalette::PlaceholderText));
        m_queue->addItem(item);
    }
}

void ResearchPage::showDetail(const QString& experimentId)
{
    if (experimentId.isEmpty())
        return;
    m_selectedId = experimentId;
    m_selectedRunId.clear();
    m_start->setEnabled(!experimentId.isEmpty() && m_context.api->online());
    m_rerun->setEnabled(false);
    m_report->setEnabled(!experimentId.isEmpty());
    m_delete->setEnabled(!experimentId.isEmpty());
    m_detail->setMarkdown(QStringLiteral("Loading experiment…"));
    m_context.research->fetchExperiment(experimentId, [this, experimentId](bool ok, const QJsonObject& detail,
                                                                         const QString& error) {
        if (experimentId != m_selectedId)
            return;
        if (!ok) {
            m_detail->setMarkdown(QStringLiteral("**Unable to load this experiment.**\n\n%1").arg(error));
            return;
        }
        m_selectedDetail = detail;
        const QJsonObject metrics = detail.value(QStringLiteral("metrics")).toObject();
        QString markdown;
        markdown += QStringLiteral("# %1\n\n").arg(JsonUtil::stringOr(detail.value(QStringLiteral("title"))));
        markdown += QStringLiteral("**Hypothesis.** %1\n\n")
                        .arg(JsonUtil::stringOr(detail.value(QStringLiteral("hypothesis"))));
        markdown += QStringLiteral("**Status.** %1  \n**Strategy.** %2  \n**Dataset.** %3\n\n")
                        .arg(JsonUtil::stringOr(detail.value(QStringLiteral("status"))),
                             JsonUtil::stringOr(detail.value(QStringLiteral("strategy"))),
                             JsonUtil::stringOr(detail.value(QStringLiteral("dataset"))));
        if (!metrics.isEmpty()) {
            markdown += QStringLiteral("## Metrics\n\n| Metric | Value |\n| --- | --- |\n");
            for (const QString& key : {QStringLiteral("total_return"), QStringLiteral("cagr"),
                                       QStringLiteral("sharpe"), QStringLiteral("max_drawdown"),
                                       QStringLiteral("turnover"), QStringLiteral("trades")}) {
                if (metrics.contains(key))
                    markdown += QStringLiteral("| %1 | %2 |\n").arg(key, metricText(metrics, key, key.contains(QStringLiteral("return")) || key.contains(QStringLiteral("drawdown"))));
            }
            markdown += QLatin1Char('\n');
        }
        const QJsonObject active = detail.value(QStringLiteral("active_run")).toObject();
        if (!active.isEmpty()) {
            const QJsonObject progress = active.value(QStringLiteral("progress")).toObject();
            markdown += QStringLiteral("## Active run\n\n%1 · %2 / %3 configurations\n\n")
                            .arg(JsonUtil::stringOr(active.value(QStringLiteral("status"))),
                                 QString::number(progress.value(QStringLiteral("done")).toInt()),
                                 progress.value(QStringLiteral("total")).isNull()
                                     ? QStringLiteral("?")
                                     : QString::number(progress.value(QStringLiteral("total")).toInt()));
        }
        const QJsonObject quality = detail.value(QStringLiteral("quality")).toObject();
        if (!quality.isEmpty()) {
            markdown += QStringLiteral("## Quality checks\n\n");
            for (auto it = quality.constBegin(); it != quality.constEnd(); ++it)
                markdown += QStringLiteral("- **%1:** %2\n").arg(it.key(), it.value().toVariant().toString());
            markdown += QLatin1Char('\n');
        }
        const QJsonArray runs = detail.value(QStringLiteral("runs")).toArray();
        if (!runs.isEmpty()) {
            markdown += QStringLiteral("## Runs\n\n");
            for (const QJsonValue& value : runs) {
                const QJsonObject run = value.toObject();
                markdown += QStringLiteral("- #%1 · %2 · %3\n")
                                .arg(run.value(QStringLiteral("number")).toInt())
                                .arg(JsonUtil::stringOr(run.value(QStringLiteral("status"))),
                                     JsonUtil::stringOr(run.value(QStringLiteral("kind"))));
                if (JsonUtil::stringOr(run.value(QStringLiteral("status"))) == QLatin1String("completed")
                    && m_selectedRunId.isEmpty())
                    m_selectedRunId = JsonUtil::stringOr(run.value(QStringLiteral("id")));
            }
        }
        const QJsonObject reproduction = detail.value(QStringLiteral("reproduction")).toObject();
        if (!reproduction.isEmpty()) {
            markdown += QStringLiteral("\n**Reproduction.** %1\n")
                            .arg(JsonUtil::stringOr(reproduction.value(QStringLiteral("status")),
                                                    QStringLiteral("available")));
        }
        m_detail->setMarkdown(markdown);
        m_rerun->setEnabled(!m_selectedRunId.isEmpty());
        m_start->setEnabled(m_context.api->online()
                            && detail.value(QStringLiteral("active_run")).toObject().isEmpty());
    });
}

void ResearchPage::newExperiment()
{
    createExperiment();
}

void ResearchPage::createExperiment()
{
    NewExperimentDialog dialog(m_context, this);
    if (dialog.exec() != QDialog::Accepted)
        return;
    m_detail->setMarkdown(QStringLiteral("Creating experiment and queuing the first run…"));
    m_context.research->createExperiment(
        dialog.title(), dialog.hypothesis(), dialog.spec(), dialog.runNow(),
        [this](bool ok, const QJsonObject& experiment, const QString& error) {
            if (!ok) {
                QMessageBox::warning(this, QStringLiteral("Experiment"), error);
                return;
            }
            const QString id = JsonUtil::stringOr(experiment.value(QStringLiteral("id")));
            m_context.notifications->notify(QStringLiteral("Research experiment queued"),
                                            JsonUtil::stringOr(experiment.value(QStringLiteral("title"))),
                                            QStringLiteral("research-queued"), true);
            refresh();
            if (!id.isEmpty())
                openExperiment(id);
        });
}

void ResearchPage::startSelectedRun()
{
    if (m_selectedId.isEmpty())
        return;
    m_context.research->startRun(m_selectedId, [this](bool ok, const QString& error) {
        if (!ok) {
            QMessageBox::warning(this, QStringLiteral("Research run"), error);
            return;
        }
        m_context.notifications->notify(QStringLiteral("Research run started"),
                                        QStringLiteral("The queue is processing this experiment."),
                                        QStringLiteral("research-started"), true);
        refresh();
    });
}

void ResearchPage::rerunSelected()
{
    if (m_selectedRunId.isEmpty())
        return;
    m_context.research->rerun(m_selectedRunId, [this](bool ok, const QString& error) {
        if (!ok) {
            QMessageBox::warning(this, QStringLiteral("Reproduce run"), error);
            return;
        }
        refresh();
    });
}

void ResearchPage::deleteSelected()
{
    if (m_selectedId.isEmpty())
        return;
    if (QMessageBox::question(this, QStringLiteral("Delete experiment"),
                              QStringLiteral("Delete this experiment and its runs? This cannot be undone."))
        != QMessageBox::Yes)
        return;
    m_context.research->removeExperiment(m_selectedId, [this](bool ok, const QString& error) {
        if (!ok) {
            QMessageBox::warning(this, QStringLiteral("Delete experiment"), error);
            return;
        }
        m_selectedId.clear();
        m_selectedRunId.clear();
        m_detail->setMarkdown(QStringLiteral("Select an experiment to inspect it."));
        refresh();
    });
}

void ResearchPage::exportSelectedReport()
{
    if (m_selectedId.isEmpty())
        return;
    const QString path = QFileDialog::getSaveFileName(
        this, QStringLiteral("Export research report"),
        QDir(m_context.workspace->root()).filePath(QStringLiteral("reports/experiment.md")),
        QStringLiteral("Markdown (*.md);;HTML (*.html)"));
    if (path.isEmpty())
        return;
    const QString format = path.endsWith(QLatin1String(".html"), Qt::CaseInsensitive)
        ? QStringLiteral("html")
        : QStringLiteral("markdown");
    m_context.research->downloadReport(m_selectedId, format, path,
                                       [this, path](bool ok, const QString& error) {
        if (!ok) {
            QMessageBox::warning(this, QStringLiteral("Export report"), error);
            return;
        }
        m_context.notifications->notify(QStringLiteral("Research report exported"), path,
                                        QStringLiteral("report-export"), true);
    });
}

void ResearchPage::showLocalReport(const QString& id)
{
    for (const QJsonValue& value : m_context.research->localExperiments()) {
        const QJsonObject experiment = value.toObject();
        if (JsonUtil::stringOr(experiment.value(QStringLiteral("id"))) != id)
            continue;
        QDialog dialog(this);
        dialog.setWindowTitle(JsonUtil::stringOr(experiment.value(QStringLiteral("title"))));
        dialog.resize(760, 620);
        auto* layout = new QVBoxLayout(&dialog);
        auto* browser = new QTextBrowser(&dialog);
        browser->setMarkdown(JsonUtil::stringOr(experiment.value(QStringLiteral("report_markdown")),
                                                QStringLiteral("No report body was stored.")));
        layout->addWidget(browser);
        auto* close = Ui::button(QStringLiteral("Close"), QStringLiteral("Primary"));
        connect(close, &QPushButton::clicked, &dialog, &QDialog::accept);
        layout->addWidget(close, 0, Qt::AlignRight);
        dialog.exec();
        return;
    }
}

} // namespace quanta::desktop