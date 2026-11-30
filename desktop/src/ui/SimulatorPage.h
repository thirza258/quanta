#pragma once

#include <QWidget>

#include "app/AppContext.h"

class QCheckBox;
class QComboBox;
class QDoubleSpinBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QSpinBox;
class QTableWidget;
class QTabWidget;
class QTimer;

namespace quanta::desktop {

class PriceChart;

class SimulatorPage : public QWidget
{
    Q_OBJECT
public:
    explicit SimulatorPage(const AppContext& context, QWidget* parent = nullptr);

    void refresh();
    void selectSymbol(const QString& symbol);
    void newAccount();

private:
    void refreshAccount();
    void refreshWatchlist();
    void refreshChart();
    void refreshPositions();
    void refreshOrders();
    void refreshFills();
    void refreshJournal();
    void refreshNews();
    void refreshInterruption();
    void handleInterruption();
    void updateOrderFields();
    void submitOrder();
    void advance(int steps, bool stopAtNextEvent = false);
    void updateEventControls();
    void createAccount();
    void showOfflineSeries();
    void setAdvancing(bool advancing);

    AppContext m_context;
    QLabel* m_cash = nullptr;
    QLabel* m_equity = nullptr;
    QLabel* m_pnl = nullptr;
    QLabel* m_buyingPower = nullptr;
    QLabel* m_accountState = nullptr;
    QLabel* m_chartTitle = nullptr;
    QLabel* m_orderStatus = nullptr;
    QLabel* m_disclosure = nullptr;
    QLabel* m_offlineLabel = nullptr;
    QWidget* m_interruptBanner = nullptr;
    QLabel* m_interruptLabel = nullptr;
    QTableWidget* m_watchlist = nullptr;
    QTableWidget* m_positions = nullptr;
    QTableWidget* m_orders = nullptr;
    QTableWidget* m_fills = nullptr;
    QTableWidget* m_journal = nullptr;
    QListWidget* m_news = nullptr;
    QTabWidget* m_tabs = nullptr;
    PriceChart* m_chart = nullptr;
    QComboBox* m_interval = nullptr;
    QComboBox* m_side = nullptr;
    QComboBox* m_kind = nullptr;
    QSpinBox* m_quantity = nullptr;
    QDoubleSpinBox* m_limit = nullptr;
    QDoubleSpinBox* m_stop = nullptr;
    QDoubleSpinBox* m_trail = nullptr;
    QComboBox* m_tif = nullptr;
    QLineEdit* m_orderNote = nullptr;
    QPushButton* m_submitOrder = nullptr;
    QPushButton* m_playButton = nullptr;
    QCheckBox* m_stopOnFill = nullptr;
    QCheckBox* m_stopOnNews = nullptr;
    QCheckBox* m_stopOnEarnings = nullptr;
    QPushButton* m_nextEvent = nullptr;
    QLineEdit* m_symbolFilter = nullptr;
    QTimer* m_autoTimer = nullptr;
    QString m_handledInterruption;
    bool m_advancing = false;
    bool m_populating = false;
};

} // namespace quanta::desktop