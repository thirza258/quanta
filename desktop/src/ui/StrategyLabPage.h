#pragma once

#include <QWidget>
#include <QFutureWatcher>
#include <memory>

#include "app/AppContext.h"
#include "research/Backtester.h"

class QComboBox;
class QDoubleSpinBox;
class QLabel;
class QProgressBar;
class QPushButton;
class QSpinBox;
class QTabWidget;
class QTableWidget;
class QTextBrowser;

namespace quanta::desktop {

class EquityChart;
class StatTile;

class StrategyLabPage : public QWidget
{
    Q_OBJECT
public:
    explicit StrategyLabPage(const AppContext& context, QWidget* parent = nullptr);

    void refresh();
    void runCurrent();

private:
    BacktestConfig config() const;
    void runBacktest();
    void cancelBacktest();
    void applyResult(const BacktestResult& result);
    void updateParameterFields();
    void saveExperiment();
    void exportResult();
    void updateMetrics();
    QString reportMarkdown() const;

    AppContext m_context;
    QComboBox* m_strategy = nullptr;
    QComboBox* m_symbol = nullptr;
    QSpinBox* m_fast = nullptr;
    QSpinBox* m_slow = nullptr;
    QSpinBox* m_lookback = nullptr;
    QDoubleSpinBox* m_threshold = nullptr;
    QSpinBox* m_years = nullptr;
    QDoubleSpinBox* m_capital = nullptr;
    QDoubleSpinBox* m_commission = nullptr;
    QDoubleSpinBox* m_slippage = nullptr;
    QSpinBox* m_seed = nullptr;
    QPushButton* m_run = nullptr;
    QPushButton* m_cancel = nullptr;
    QPushButton* m_save = nullptr;
    QPushButton* m_export = nullptr;
    QProgressBar* m_progress = nullptr;
    QLabel* m_status = nullptr;
    QLabel* m_dataSource = nullptr;
    QTableWidget* m_metrics = nullptr;
    QTableWidget* m_trades = nullptr;
    QTableWidget* m_configTable = nullptr;
    QTextBrowser* m_report = nullptr;
    EquityChart* m_chart = nullptr;
    StatTile* m_returnTile = nullptr;
    StatTile* m_sharpeTile = nullptr;
    StatTile* m_drawdownTile = nullptr;
    StatTile* m_tradesTile = nullptr;
    StatTile* m_equityTile = nullptr;
    QTabWidget* m_tabs = nullptr;
    BacktestResult m_result;
    QFutureWatcher<BacktestResult>* m_watcher = nullptr;
    std::shared_ptr<std::atomic_bool> m_cancelFlag;
    bool m_running = false;
};

} // namespace quanta::desktop