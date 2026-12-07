#include "ui/StrategyLabPage.h"

#include "courses/CourseService.h"
#include "research/Backtester.h"
#include "notifications/NotificationCenter.h"
#include "research/ResearchService.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "ui/Charts.h"
#include "ui/IconFactory.h"
#include "ui/Theme.h"
#include "ui/Widgets.h"
#include "workspace/WorkspaceManager.h"

#include <QComboBox>
#include <QDir>
#include <QFile>
#include <QDateTime>
#include <QDoubleSpinBox>
#include <QFileDialog>
#include <QFormLayout>
#include <QFutureWatcher>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonArray>
#include <QJsonDocument>
#include <QLabel>
#include <QMessageBox>
#include <QProgressBar>
#include <QPushButton>
#include <QSpinBox>
#include <QSplitter>
#include <QTabWidget>
#include <QTableWidget>
#include <QTextBrowser>
#include <QTextStream>
#include <QTimer>
#include <QVBoxLayout>
#include <QtConcurrent>

namespace quanta::desktop {

StrategyLabPage::StrategyLabPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    setObjectName(QStringLiteral("Page"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(24, 20, 24, 20);
    layout->setSpacing(12);

    auto* header = new PageHeader();
    header->setTitle(QStringLiteral("Strategy Lab"));
    header->setSubtitle(QStringLiteral("Deterministic backtests over the native C++ market engine. "
                                       "No server connection is required."));
    m_save = Ui::button(QStringLiteral("Save to workspace"));
    m_save->setEnabled(false);
    connect(m_save, &QPushButton::clicked, this, &StrategyLabPage::saveExperiment);
    header->actions()->addWidget(m_save);
    m_export = Ui::button(QStringLiteral("Export result"));
    m_export->setEnabled(false);
    connect(m_export, &QPushButton::clicked, this, &StrategyLabPage::exportResult);
    header->actions()->addWidget(m_export);
    layout->addWidget(header);

    auto* splitter = new QSplitter(Qt::Horizontal);
    splitter->setChildrenCollapsible(false);
    auto* configCard = new Card(nullptr, QStringLiteral("Configuration"));
    configCard->setMinimumWidth(260);
    configCard->setMaximumWidth(360);
    auto* form = new QFormLayout();
    form->setSpacing(7);
    m_strategy = new QComboBox();
    for (const QString& strategy : Backtester::strategies())
        m_strategy->addItem(Backtester::strategyLabel(strategy), strategy);
    m_symbol = new QComboBox();
    for (int index = 1; index <= 6; ++index)
        m_symbol->addItem(QStringLiteral("QX-%1").arg(index, 3, 10, QLatin1Char('0')));
    m_fast = new QSpinBox();
    m_fast->setRange(2, 400);
    m_fast->setValue(20);
    m_slow = new QSpinBox();
    m_slow->setRange(3, 800);
    m_slow->setValue(100);
    m_lookback = new QSpinBox();
    m_lookback->setRange(5, 500);
    m_lookback->setValue(63);
    m_threshold = new QDoubleSpinBox();
    m_threshold->setRange(-10.0, 20.0);
    m_threshold->setDecimals(2);
    m_threshold->setSuffix(QStringLiteral(" %"));
    m_years = new QSpinBox();
    m_years->setRange(1, 5);
    m_years->setValue(2);
    m_capital = new QDoubleSpinBox();
    m_capital->setRange(1000.0, 10000000.0);
    m_capital->setDecimals(0);
    m_capital->setValue(100000.0);
    m_commission = new QDoubleSpinBox();
    m_commission->setRange(0.0, 50.0);
    m_commission->setDecimals(1);
    m_commission->setSuffix(QStringLiteral(" bps"));
    m_commission->setValue(5.0);
    m_slippage = new QDoubleSpinBox();
    m_slippage->setRange(0.0, 50.0);
    m_slippage->setDecimals(1);
    m_slippage->setSuffix(QStringLiteral(" bps"));
    m_slippage->setValue(3.0);
    m_seed = new QSpinBox();
    m_seed->setRange(0, 1000000);
    m_seed->setValue(42);
    form->addRow(QStringLiteral("Strategy"), m_strategy);
    form->addRow(QStringLiteral("Symbol"), m_symbol);
    form->addRow(QStringLiteral("Fast window"), m_fast);
    form->addRow(QStringLiteral("Slow window"), m_slow);
    form->addRow(QStringLiteral("Lookback"), m_lookback);
    form->addRow(QStringLiteral("Threshold"), m_threshold);
    form->addRow(QStringLiteral("Years"), m_years);
    form->addRow(QStringLiteral("Capital"), m_capital);
    form->addRow(QStringLiteral("Commission"), m_commission);
    form->addRow(QStringLiteral("Slippage"), m_slippage);
    form->addRow(QStringLiteral("Seed"), m_seed);
    configCard->body()->addLayout(form);
    m_run = Ui::button(QStringLiteral("Run backtest"), QStringLiteral("Primary"));
    m_run->setIcon(IconFactory::icon(AppIcon::Play, QColor(Qt::white), 14));
    m_cancel = Ui::button(QStringLiteral("Cancel"));
    m_cancel->setEnabled(false);
    connect(m_run, &QPushButton::clicked, this, &StrategyLabPage::runBacktest);
    connect(m_cancel, &QPushButton::clicked, this, &StrategyLabPage::cancelBacktest);
    auto* runRow = new QHBoxLayout();
    runRow->addWidget(m_run);
    runRow->addWidget(m_cancel);
    configCard->body()->addLayout(runRow);
    m_progress = new QProgressBar();
    m_progress->setRange(0, 100);
    m_progress->setValue(0);
    m_progress->setTextVisible(false);
    m_progress->setFixedHeight(7);
    configCard->body()->addWidget(m_progress);
    m_status = Ui::muted(QStringLiteral("Ready."));
    m_status->setWordWrap(true);
    configCard->body()->addWidget(m_status);
    auto* note = Ui::muted(QStringLiteral("Signals are evaluated on close and executed on the next bar. "
                                          "Commission and slippage are applied per fill. "
                                          "Synthetic minute sessions are generated by the same engine "
                                          "that powers the simulator."));
    note->setWordWrap(true);
    configCard->body()->addWidget(note);
    configCard->body()->addStretch();
    splitter->addWidget(configCard);

    auto* resultWidget = new QWidget();
    auto* resultLayout = new QVBoxLayout(resultWidget);
    resultLayout->setContentsMargins(0, 0, 0, 0);
    resultLayout->setSpacing(10);
    auto* metricRow = new QHBoxLayout();
    auto makeTile = [&](const QString& label) {
        auto* tile = new StatTile(label);
        metricRow->addWidget(tile, 1);
        return tile;
    };
    m_returnTile = makeTile(QStringLiteral("Total return"));
    m_sharpeTile = makeTile(QStringLiteral("Sharpe"));
    m_drawdownTile = makeTile(QStringLiteral("Max drawdown"));
    m_tradesTile = makeTile(QStringLiteral("Trades"));
    m_equityTile = makeTile(QStringLiteral("Final equity"));
    resultLayout->addLayout(metricRow);
    m_chart = new EquityChart();
    auto* chartCard = new Card();
    chartCard->body()->addWidget(m_chart);
    chartCard->body()->addWidget(Ui::muted(QStringLiteral("Strategy equity versus buy-and-hold benchmark. "
                                                          "Drawdown shown below.")));
    resultLayout->addWidget(chartCard, 2);
    m_tabs = new QTabWidget();
    m_metrics = Ui::table({QStringLiteral("Metric"), QStringLiteral("Value")});
    m_metrics->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
    m_trades = Ui::table({QStringLiteral("Entry"), QStringLiteral("Exit"), QStringLiteral("Qty"),
                          QStringLiteral("Entry price"), QStringLiteral("Exit price"), QStringLiteral("P&L")});
    m_configTable = Ui::table({QStringLiteral("Setting"), QStringLiteral("Value")});
    m_configTable->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
    m_report = new QTextBrowser();
    m_report->setOpenExternalLinks(true);
    m_tabs->addTab(m_metrics, QStringLiteral("Metrics"));
    m_tabs->addTab(m_trades, QStringLiteral("Trades"));
    m_tabs->addTab(m_configTable, QStringLiteral("Configuration"));
    m_tabs->addTab(m_report, QStringLiteral("Report"));
    resultLayout->addWidget(m_tabs, 2);
    m_dataSource = Ui::muted(QStringLiteral("Data source: not run yet."));
    resultLayout->addWidget(m_dataSource);
    splitter->addWidget(resultWidget);
    splitter->setStretchFactor(0, 0);
    splitter->setStretchFactor(1, 1);
    splitter->setSizes({320, 1100});
    layout->addWidget(splitter, 1);

    m_watcher = new QFutureWatcher<BacktestResult>(this);
    connect(m_watcher, &QFutureWatcher<BacktestResult>::finished, this, [this]() {
        const BacktestResult result = m_watcher->result();
        m_running = false;
        m_run->setEnabled(true);
        m_cancel->setEnabled(false);
        m_progress->setValue(result.cancelled ? 0 : 100);
        m_status->setText(result.cancelled ? QStringLiteral("Backtest cancelled.")
                                           : (result.ok ? QStringLiteral("Completed in %1 ms.")
                                                              .arg(result.durationMs)
                                                        : result.error));
        if (!result.ok) {
            m_status->setProperty("role", QStringLiteral("warning"));
            return;
        }
        m_status->setProperty("role", QStringLiteral("positive"));
        applyResult(result);
    });
    connect(m_strategy, &QComboBox::currentIndexChanged, this, [this](int) {
        updateParameterFields();
        m_result = {};
        m_save->setEnabled(false);
        m_export->setEnabled(false);
        m_chart->clear();
        m_trades->setRowCount(0);
        m_metrics->setRowCount(0);
        m_report->clear();
        m_dataSource->setText(QStringLiteral("Data source: not run yet."));
    });
    updateParameterFields();

}

void StrategyLabPage::refresh()
{
    updateParameterFields();
}

BacktestConfig StrategyLabPage::config() const
{
    BacktestConfig config;
    config.strategy = m_strategy->currentData().toString();
    config.symbol = m_symbol->currentText();
    config.fast = m_fast->value();
    config.slow = qMax(m_fast->value() + 1, m_slow->value());
    config.lookback = m_lookback->value();
    config.threshold = m_threshold->value() / 100.0;
    config.years = m_years->value();
    config.capital = m_capital->value();
    config.commissionBps = m_commission->value();
    config.slippageBps = m_slippage->value();
    config.seed = static_cast<quint64>(m_seed->value());
    return config;
}

void StrategyLabPage::runCurrent()
{
    runBacktest();
}

void StrategyLabPage::runBacktest()
{
    if (m_running)
        return;
    m_running = true;
    m_run->setEnabled(false);
    m_cancel->setEnabled(true);
    m_save->setEnabled(false);
    m_export->setEnabled(false);
    m_progress->setValue(0);
    m_status->setText(QStringLiteral("Starting engine…"));
    m_status->setProperty("role", QStringLiteral("muted"));
    m_cancelFlag = std::make_shared<std::atomic_bool>(false);
    const BacktestConfig settings = config();
    auto cancelFlag = m_cancelFlag;
    m_watcher->setFuture(QtConcurrent::run([this, settings, cancelFlag]() {
        const BacktestResult result = Backtester::run(
            settings,
            [this](int percent, const QString& stage) {
                QMetaObject::invokeMethod(this, [this, percent, stage]() {
                    if (!m_running)
                        return;
                    m_progress->setValue(percent);
                    m_status->setText(stage + QStringLiteral("…"));
                }, Qt::QueuedConnection);
            },
            cancelFlag.get());
        return result;
    }));
}

void StrategyLabPage::cancelBacktest()
{
    if (m_cancelFlag)
        m_cancelFlag->store(true);
    m_status->setText(QStringLiteral("Cancelling…"));
    m_cancel->setEnabled(false);
}

void StrategyLabPage::applyResult(const BacktestResult& result)
{
    m_result = result;
    m_save->setEnabled(true);
    m_export->setEnabled(true);
    updateMetrics();
    m_chart->setCurve(result.toJson().value(QStringLiteral("equity_curve")).toArray());
    m_trades->setRowCount(result.trades.size());
    for (int row = 0; row < result.trades.size(); ++row) {
        const BacktestTrade& trade = result.trades.at(row);
        auto set = [this, row](int column, const QString& text, const QColor& color = {}) {
            auto* item = new QTableWidgetItem(text);
            if (color.isValid())
                item->setForeground(color);
            m_trades->setItem(row, column, item);
        };
        set(0, QString::number(trade.entryIndex));
        set(1, QString::number(trade.exitIndex));
        set(2, QString::number(trade.quantity));
        set(3, QString::number(trade.entryPrice, 'f', 2));
        set(4, QString::number(trade.exitPrice, 'f', 2));
        set(5, QString::number(trade.pnl, 'f', 2),
            trade.pnl >= 0 ? Theme::current().positive : Theme::current().negative);
    }

    m_configTable->setRowCount(0);
    auto addRow = [this](const QString& name, const QString& value) {
        const int row = m_configTable->rowCount();
        m_configTable->insertRow(row);
        m_configTable->setItem(row, 0, new QTableWidgetItem(name));
        m_configTable->setItem(row, 1, new QTableWidgetItem(value));
    };
    addRow(QStringLiteral("Strategy"), Backtester::strategyLabel(result.config.strategy));
    addRow(QStringLiteral("Symbol"), result.config.symbol);
    addRow(QStringLiteral("Years"), QString::number(result.config.years));
    addRow(QStringLiteral("Capital"), Ui::money(result.config.capital));
    addRow(QStringLiteral("Commission"), QStringLiteral("%1 bps").arg(result.config.commissionBps));
    addRow(QStringLiteral("Slippage"), QStringLiteral("%1 bps").arg(result.config.slippageBps));
    addRow(QStringLiteral("Seed"), QString::number(result.config.seed));
    addRow(QStringLiteral("Fast window"), QString::number(result.config.fast));
    addRow(QStringLiteral("Slow window"), QString::number(result.config.slow));
    addRow(QStringLiteral("Lookback"), QString::number(result.config.lookback));
    addRow(QStringLiteral("Data source"), result.dataSource);
    m_report->setMarkdown(reportMarkdown());
    m_dataSource->setText(QStringLiteral("Data source: %1 · %2 bars · engine duration %3 ms")
                              .arg(result.dataSource)
                              .arg(result.curve.size())
                              .arg(result.durationMs));
}

void StrategyLabPage::updateMetrics()
{
    if (!m_result.ok)
        return;
    const QJsonObject metrics = m_result.metrics;
    const double totalReturn = metrics.value(QStringLiteral("total_return")).toDouble();
    const double sharpe = metrics.value(QStringLiteral("sharpe")).toDouble();
    const double drawdown = metrics.value(QStringLiteral("max_drawdown")).toDouble();
    const int trades = metrics.value(QStringLiteral("trades")).toInt();
    const double equity = metrics.value(QStringLiteral("final_equity")).toDouble();
    m_returnTile->setValue(QStringLiteral("%1%").arg(totalReturn * 100.0, 0, 'f', 2),
                           QStringLiteral("Benchmark comparison below"),
                           totalReturn >= 0 ? QStringLiteral("positive") : QStringLiteral("negative"));
    m_sharpeTile->setValue(QString::number(sharpe, 'f', 2), QStringLiteral("Annualized"));
    m_drawdownTile->setValue(QStringLiteral("%1%").arg(drawdown * 100.0, 0, 'f', 2),
                             QStringLiteral("Peak to trough"));
    m_tradesTile->setValue(QString::number(trades), QStringLiteral("Round trips"));
    m_equityTile->setValue(Ui::money(equity),
                           QStringLiteral("From %1").arg(Ui::money(m_result.config.capital)));
    m_metrics->setRowCount(0);
    QStringList keys = metrics.keys();
    keys.sort();
    for (const QString& key : keys) {
        const int row = m_metrics->rowCount();
        m_metrics->insertRow(row);
        m_metrics->setItem(row, 0, new QTableWidgetItem(key));
        const QJsonValue value = metrics.value(key);
        QString display;
        if (value.isDouble()) {
            const QString lower = key;
            if (lower.contains(QStringLiteral("return")) || lower.contains(QStringLiteral("drawdown"))
                || lower.contains(QStringLiteral("rate")) || lower.contains(QStringLiteral("ratio"))
                || lower == QLatin1String("volatility") || lower == QLatin1String("var_95"))
                display = QStringLiteral("%1%").arg(value.toDouble() * 100.0, 0, 'f', 2);
            else
                display = QString::number(value.toDouble(), 'f', 4);
        } else {
            display = value.toVariant().toString();
        }
        m_metrics->setItem(row, 1, new QTableWidgetItem(display));
        if (key == QLatin1String("sharpe") || key == QLatin1String("sortino")
            || key == QLatin1String("profit_factor") || key == QLatin1String("trades"))
            m_metrics->setItem(row, 1, new QTableWidgetItem(value.toVariant().toString()));
    }
}

QString StrategyLabPage::reportMarkdown() const
{
    if (!m_result.ok)
        return {};
    const QJsonObject metrics = m_result.metrics;
    QString report = QStringLiteral("# Strategy Lab report\n\n");
    report += QStringLiteral("**Strategy:** %1  \n**Symbol:** %2  \n**Generated:** %3\n\n")
                  .arg(Backtester::strategyLabel(m_result.config.strategy), m_result.config.symbol,
                       QDateTime::currentDateTime().toString(Qt::ISODate));
    report += QStringLiteral("## Metrics\n\n| Metric | Value |\n| --- | --- |\n");
    QStringList keys = metrics.keys();
    keys.sort();
    for (const QString& key : keys) {
        const QJsonValue value = metrics.value(key);
        report += QStringLiteral("| %1 | %2 |\n")
                      .arg(key, value.isDouble() ? QString::number(value.toDouble(), 'f', 6)
                                                 : value.toVariant().toString());
    }
    report += QStringLiteral("\n## Configuration\n\n");
    report += QStringLiteral("- Capital: %1\n- Commission: %2 bps\n- Slippage: %3 bps\n"
                             "- Fast window: %4\n- Slow window: %5\n- Lookback: %6\n- Seed: %7\n"
                             "- Data source: %8\n\n")
                  .arg(Ui::money(m_result.config.capital))
                  .arg(m_result.config.commissionBps)
                  .arg(m_result.config.slippageBps)
                  .arg(m_result.config.fast)
                  .arg(m_result.config.slow)
                  .arg(m_result.config.lookback)
                  .arg(m_result.config.seed)
                  .arg(m_result.dataSource);
    report += QStringLiteral("## Trades\n\n| Entry | Exit | Quantity | Entry price | Exit price | P&L |\n"
                             "| --- | --- | --- | --- | --- | --- |\n");
    for (const BacktestTrade& trade : m_result.trades.mid(0, 200)) {
        report += QStringLiteral("| %1 | %2 | %3 | %4 | %5 | %6 |\n")
                      .arg(trade.entryIndex)
                      .arg(trade.exitIndex)
                      .arg(trade.quantity)
                      .arg(trade.entryPrice, 0, 'f', 2)
                      .arg(trade.exitPrice, 0, 'f', 2)
                      .arg(trade.pnl, 0, 'f', 2);
    }
    report += QStringLiteral("\n> Results are simulated on synthetic data. Synthetic performance is not "
                             "evidence of future returns. Execution and data assumptions are intentionally "
                             "simplified for research practice.\n");
    return report;
}

void StrategyLabPage::saveExperiment()
{
    if (!m_result.ok)
        return;
    const QString strategy = Backtester::strategyLabel(m_result.config.strategy);
    QJsonObject experiment{
        {QStringLiteral("title"), QStringLiteral("%1 · %2").arg(strategy, m_result.config.symbol)},
        {QStringLiteral("kind"), QStringLiteral("local")},
        {QStringLiteral("status"), QStringLiteral("completed")},
        {QStringLiteral("source"), QStringLiteral("strategy-lab")},
        {QStringLiteral("config"), m_result.toJson().value(QStringLiteral("config"))},
        {QStringLiteral("metrics"), m_result.metrics},
        {QStringLiteral("data_source"), m_result.dataSource},
        {QStringLiteral("report_markdown"), reportMarkdown()},
        {QStringLiteral("created_at"), JsonUtil::nowIso()},
    };
    const QString id = m_context.research->saveLocalExperiment(experiment);
    m_context.notifications->notify(QStringLiteral("Experiment saved"),
                                    QStringLiteral("%1 was saved to the local research library.").arg(strategy),
                                    QStringLiteral("save-local"));
    QMessageBox::information(this, QStringLiteral("Saved"),
                             QStringLiteral("Experiment saved locally with id %1. It will appear in Research "
                                            "and the dashboard.").arg(id));
}

void StrategyLabPage::exportResult()
{
    if (!m_result.ok)
        return;
    const QString filter = QStringLiteral("Markdown (*.md);;JSON (*.json);;CSV (*.csv)");
    QString selectedFilter;
    const QString path = QFileDialog::getSaveFileName(
        this, QStringLiteral("Export backtest"),
        QDir(m_context.workspace->root()).filePath(QStringLiteral("exports/strategy-lab.md")),
        filter, &selectedFilter);
    if (path.isEmpty())
        return;
    QString error;
    if (path.endsWith(QLatin1String(".json"), Qt::CaseInsensitive)) {
        QJsonObject object = m_result.toJson();
        object.insert(QStringLiteral("format"), QStringLiteral("quanta-report"));
        object.insert(QStringLiteral("version"), 1);
        JsonUtil::writeFile(path, object, &error);
    } else if (path.endsWith(QLatin1String(".csv"), Qt::CaseInsensitive)) {
        QFile file(path);
        if (file.open(QIODevice::WriteOnly | QIODevice::Text)) {
            QTextStream stream(&file);
            stream << "index,equity,benchmark,drawdown\n";
            for (const EquityPoint& point : m_result.curve)
                stream << point.index << ',' << point.equity << ',' << point.benchmark << ','
                       << point.drawdown << '\n';
            file.close();
        } else {
            error = QStringLiteral("Unable to write the CSV export.");
        }
    } else {
        QFile file(path);
        if (file.open(QIODevice::WriteOnly | QIODevice::Text)) {
            file.write(reportMarkdown().toUtf8());
            file.close();
        } else {
            error = QStringLiteral("Unable to write the report.");
        }
    }
    if (!error.isEmpty()) {
        QMessageBox::warning(this, QStringLiteral("Export"), error);
        return;
    }
    m_context.notifications->notify(QStringLiteral("Backtest exported"), path,
                                    QStringLiteral("export-backtest"), true);
}

void StrategyLabPage::updateParameterFields()
{
    const QString strategy = m_strategy->currentData().toString();
    const bool trend = strategy == QLatin1String("trend");
    const bool momentum = strategy == QLatin1String("momentum");
    const bool reversion = strategy == QLatin1String("reversion");
    m_fast->setEnabled(trend);
    m_slow->setEnabled(trend);
    m_lookback->setEnabled(momentum || reversion);
    m_threshold->setEnabled(momentum);
}

} // namespace quanta::desktop