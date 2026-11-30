#include "ui/SimulatorPage.h"

#include "api/ApiClient.h"
#include "settings/Settings.h"
#include "simulator/SimulatorService.h"
#include "simulator/TradingEngineService.h"
#include "system/JsonUtil.h"
#include <QApplication>
#include <QPalette>
#include <QPointer>
#include <QStyle>

#include "ui/Charts.h"
#include "ui/Dialogs.h"
#include "ui/IconFactory.h"
#include "ui/Widgets.h"

#include <QCheckBox>
#include <QComboBox>
#include <QDateTime>
#include <QDoubleSpinBox>
#include <QDoubleValidator>
#include <QFormLayout>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QInputDialog>
#include <QJsonArray>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMessageBox>
#include <QPushButton>
#include <QSpinBox>
#include <QSplitter>
#include <QTableWidget>
#include <QTabWidget>
#include <QTimer>
#include <QVBoxLayout>

namespace quanta::desktop {

namespace {

double number(const QJsonValue& value)
{
    if (value.isDouble())
        return value.toDouble();
    if (value.isString()) {
        bool ok = false;
        const double parsed = value.toString().toDouble(&ok);
        if (ok)
            return parsed;
    }
    return 0.0;
}

QString text(const QJsonValue& value)
{
    if (value.isString())
        return value.toString();
    if (value.isDouble())
        return QString::number(value.toDouble());
    return {};
}

QString timeLabel(const QJsonValue& value)
{
    const qint64 stamp = static_cast<qint64>(number(value));
    if (stamp <= 0)
        return {};
    QDateTime time;
    if (stamp > 1000000000000LL)
        time = QDateTime::fromMSecsSinceEpoch(stamp);
    else if (stamp > 1000000000LL)
        time = QDateTime::fromSecsSinceEpoch(stamp);
    else
        time = QDateTime::fromSecsSinceEpoch(stamp * 60);
    return time.toLocalTime().toString(QStringLiteral("d MMM HH:mm"));
}

void setCell(QTableWidget* table, int row, int column, const QString& value, const QColor& color = {})
{
    auto* item = new QTableWidgetItem(value);
    if (color.isValid())
        item->setForeground(color);
    table->setItem(row, column, item);
}

QString sideLabel(const QString& side)
{
    return side.compare(QLatin1String("buy"), Qt::CaseInsensitive) == 0 ? QStringLiteral("BUY")
                                                                         : QStringLiteral("SELL");
}

} // namespace

SimulatorPage::SimulatorPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    setObjectName(QStringLiteral("Page"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(24, 20, 24, 20);
    layout->setSpacing(12);

    auto* header = new PageHeader();
    header->setTitle(QStringLiteral("Simulator"));
    header->setSubtitle(QStringLiteral("A paper-trading terminal over the generated market. Orders and account "
                                       "state are authoritative on the Quanta server."));
    auto* newAccount = Ui::button(QStringLiteral("New paper account"), QStringLiteral("Primary"));
    newAccount->setIcon(IconFactory::icon(AppIcon::Plus, QColor(Qt::white), 14));
    connect(newAccount, &QPushButton::clicked, this, &SimulatorPage::createAccount);
    header->actions()->addWidget(newAccount);
    auto* refreshButton = Ui::button(QStringLiteral("Refresh"), QStringLiteral("Ghost"));
    refreshButton->setIcon(IconFactory::icon(AppIcon::Sync, 15));
    connect(refreshButton, &QPushButton::clicked, this, [this]() {
        m_context.simulator->bootstrap();
    });
    header->actions()->addWidget(refreshButton);
    layout->addWidget(header);

    m_offlineLabel = Ui::muted(QStringLiteral("Offline · showing a locally generated engine chart. Trading "
                                              "requires the Quanta server."));
    m_offlineLabel->setProperty("role", QStringLiteral("warning"));
    m_offlineLabel->hide();
    layout->addWidget(m_offlineLabel);

    m_interruptBanner = new QFrame();
    m_interruptBanner->setProperty("role", QStringLiteral("panel"));
    auto* interruptLayout = new QHBoxLayout(m_interruptBanner);
    m_interruptLabel = Ui::label(QString(), QStringLiteral("warning"));
    m_interruptLabel->setWordWrap(true);
    interruptLayout->addWidget(m_interruptLabel, 1);
    auto* hold = Ui::button(QStringLiteral("Hold"));
    auto* traded = Ui::button(QStringLiteral("I traded"), QStringLiteral("Primary"));
    connect(hold, &QPushButton::clicked, this, [this]() { handleInterruption(); });
    connect(traded, &QPushButton::clicked, this, [this]() { handleInterruption(); });
    interruptLayout->addWidget(hold);
    interruptLayout->addWidget(traded);
    m_interruptBanner->hide();
    layout->addWidget(m_interruptBanner);

    auto* accountCard = new Card();
    auto* accountRow = new QHBoxLayout();
    m_cash = Ui::label(QString(), QStringLiteral("metric"));
    m_equity = Ui::label(QString(), QStringLiteral("metric"));
    m_pnl = Ui::label(QString(), QStringLiteral("metric"));
    m_buyingPower = Ui::label(QString(), QStringLiteral("metric"));
    auto addMetric = [&](const QString& label, QLabel* value, const QString& detail) {
        auto* column = new QVBoxLayout();
        column->setSpacing(0);
        column->addWidget(Ui::muted(label));
        column->addWidget(value);
        auto* detailLabel = Ui::muted(detail);
        column->addWidget(detailLabel);
        accountRow->addLayout(column, 1);
    };
    addMetric(QStringLiteral("Cash"), m_cash, QStringLiteral("Available to deploy"));
    addMetric(QStringLiteral("Equity"), m_equity, QStringLiteral("Cash + positions at mark"));
    addMetric(QStringLiteral("P&L"), m_pnl, QStringLiteral("Since account open"));
    addMetric(QStringLiteral("Buying power"), m_buyingPower, QStringLiteral("Margin-aware"));
    accountCard->body()->addLayout(accountRow);
    m_accountState = Ui::muted(QStringLiteral("No paper account loaded."));
    accountCard->body()->addWidget(m_accountState);
    layout->addWidget(accountCard);

    auto* toolbar = new QHBoxLayout();
    m_playButton = Ui::button(QStringLiteral("Auto-advance"), QStringLiteral("Ghost"));
    m_playButton->setCheckable(true);
    m_playButton->setIcon(IconFactory::icon(AppIcon::Play, 14));
    auto advanceButton = [&](const QString& label, int steps) {
        auto* button = Ui::button(label);
        connect(button, &QPushButton::clicked, this, [this, steps]() { advance(steps); });
        return button;
    };
    toolbar->addWidget(m_playButton);
    toolbar->addWidget(advanceButton(QStringLiteral("+1 bar"), 1));
    toolbar->addWidget(advanceButton(QStringLiteral("+5 bars"), 5));
    toolbar->addWidget(advanceButton(QStringLiteral("+30 bars"), 30));
    toolbar->addWidget(advanceButton(QStringLiteral("+1 day"), 390));
    // Five modeled sessions is the advance endpoint's ceiling, and the stop
    // lands on the event long before it in any run that has one.
    m_nextEvent = Ui::button(QStringLiteral("Next event"));
    connect(m_nextEvent, &QPushButton::clicked, this, [this]() { advance(1950, true); });
    toolbar->addWidget(m_nextEvent);
    m_stopOnFill = new QCheckBox(QStringLiteral("Stop on fills"));
    m_stopOnFill->setChecked(true);
    m_stopOnFill->setToolTip(QStringLiteral(
        "Cut a jump short when a working order fills, so you decide what to do next with the "
        "position actually open."));
    toolbar->addWidget(m_stopOnFill);
    m_stopOnNews = new QCheckBox(QStringLiteral("Pause on high-impact news"));
    m_stopOnNews->setToolTip(QStringLiteral(
        "Stop the clock on a headline the simulation scored as high impact for a watched "
        "symbol, its sector, or the whole market."));
    toolbar->addWidget(m_stopOnNews);
    m_stopOnEarnings = new QCheckBox(QStringLiteral("Pause at earnings"));
    m_stopOnEarnings->setToolTip(QStringLiteral(
        "Stop the clock when a watched company reports a quarter."));
    toolbar->addWidget(m_stopOnEarnings);
    toolbar->addStretch();
    auto* privacy = Ui::badge(QStringLiteral("Server-authoritative"), true);
    privacy->setToolTip(QStringLiteral("Live orders, fills, and account state are computed by the Quanta API "
                                       "using the C++ engine. The desktop never sends credentials with market data."));
    toolbar->addWidget(privacy);
    layout->addLayout(toolbar);

    auto* upper = new QSplitter(Qt::Horizontal);
    upper->setChildrenCollapsible(false);
    auto* watchCard = new Card();
    watchCard->setMinimumWidth(220);
    watchCard->setMaximumWidth(330);
    auto* watchHeader = new QHBoxLayout();
    watchHeader->addWidget(Ui::label(QStringLiteral("Symbols"), QStringLiteral("h3")));
    watchHeader->addStretch();
    m_symbolFilter = new QLineEdit();
    m_symbolFilter->setPlaceholderText(QStringLiteral("Filter"));
    m_symbolFilter->setFixedWidth(110);
    watchHeader->addWidget(m_symbolFilter);
    watchCard->body()->addLayout(watchHeader);
    m_watchlist = Ui::table({QStringLiteral("Symbol"), QStringLiteral("Last"), QStringLiteral("Chg")});
    m_watchlist->horizontalHeader()->setSectionResizeMode(0, QHeaderView::Stretch);
    m_watchlist->setColumnWidth(1, 74);
    m_watchlist->setColumnWidth(2, 58);
    watchCard->body()->addWidget(m_watchlist, 1);
    upper->addWidget(watchCard);

    auto* chartCard = new Card();
    auto* chartHeader = new QHBoxLayout();
    m_chartTitle = Ui::label(QStringLiteral("Market"), QStringLiteral("h3"));
    chartHeader->addWidget(m_chartTitle);
    chartHeader->addStretch();
    m_interval = new QComboBox();
    m_interval->addItems({QStringLiteral("1m"), QStringLiteral("5m"), QStringLiteral("15m"),
                          QStringLiteral("1h"), QStringLiteral("1D")});
    chartHeader->addWidget(m_interval);
    chartCard->body()->addLayout(chartHeader);
    m_chart = new PriceChart();
    chartCard->body()->addWidget(m_chart, 1);
    upper->addWidget(chartCard);

    auto* orderPanel = new QFrame();
    orderPanel->setObjectName(QStringLiteral("OrderPanel"));
    orderPanel->setMinimumWidth(260);
    orderPanel->setMaximumWidth(320);
    auto* orderLayout = new QVBoxLayout(orderPanel);
    orderLayout->setContentsMargins(14, 12, 14, 12);
    orderLayout->setSpacing(8);
    orderLayout->addWidget(Ui::label(QStringLiteral("Order entry"), QStringLiteral("h3")));
    m_side = new QComboBox();
    m_side->addItem(QStringLiteral("Buy"), QStringLiteral("buy"));
    m_side->addItem(QStringLiteral("Sell"), QStringLiteral("sell"));
    m_kind = new QComboBox();
    m_kind->addItem(QStringLiteral("Market"), QStringLiteral("market"));
    m_kind->addItem(QStringLiteral("Limit"), QStringLiteral("limit"));
    m_kind->addItem(QStringLiteral("Stop"), QStringLiteral("stop"));
    m_kind->addItem(QStringLiteral("Stop limit"), QStringLiteral("stop_limit"));
    m_kind->addItem(QStringLiteral("Trailing stop"), QStringLiteral("trailing_stop"));
    m_quantity = new QSpinBox();
    m_quantity->setRange(1, 1000000);
    m_quantity->setValue(10);
    m_limit = new QDoubleSpinBox();
    m_limit->setRange(0.0, 100000000.0);
    m_limit->setDecimals(2);
    m_stop = new QDoubleSpinBox();
    m_stop->setRange(0.0, 100000000.0);
    m_stop->setDecimals(2);
    m_trail = new QDoubleSpinBox();
    m_trail->setRange(0.1, 50.0);
    m_trail->setDecimals(2);
    m_trail->setSuffix(QStringLiteral(" %"));
    m_tif = new QComboBox();
    m_tif->addItem(QStringLiteral("GTC"));
    m_tif->addItem(QStringLiteral("DAY"));
    m_orderNote = new QLineEdit();
    m_orderNote->setPlaceholderText(QStringLiteral("Why this trade?"));
    auto* form = new QFormLayout();
    form->setSpacing(6);
    form->addRow(QStringLiteral("Side"), m_side);
    form->addRow(QStringLiteral("Type"), m_kind);
    form->addRow(QStringLiteral("Quantity"), m_quantity);
    form->addRow(QStringLiteral("Limit"), m_limit);
    form->addRow(QStringLiteral("Stop"), m_stop);
    form->addRow(QStringLiteral("Trail"), m_trail);
    form->addRow(QStringLiteral("Time in force"), m_tif);
    form->addRow(QStringLiteral("Note"), m_orderNote);
    orderLayout->addLayout(form);
    m_submitOrder = Ui::button(QStringLiteral("Submit order"), QStringLiteral("Primary"));
    connect(m_submitOrder, &QPushButton::clicked, this, &SimulatorPage::submitOrder);
    orderLayout->addWidget(m_submitOrder);
    m_orderStatus = Ui::muted(QStringLiteral("Select a symbol and submit a paper order."));
    m_orderStatus->setWordWrap(true);
    orderLayout->addWidget(m_orderStatus);
    orderLayout->addStretch();
    upper->addWidget(orderPanel);
    upper->setStretchFactor(1, 1);
    layout->addWidget(upper, 3);

    m_tabs = new QTabWidget();
    m_positions = Ui::table({QStringLiteral("Symbol"), QStringLiteral("Qty"), QStringLiteral("Average"),
                             QStringLiteral("Mark"), QStringLiteral("Value"), QStringLiteral("Unrealized")});
    m_orders = Ui::table({QStringLiteral("Time"), QStringLiteral("Symbol"), QStringLiteral("Side"),
                          QStringLiteral("Type"), QStringLiteral("Qty"), QStringLiteral("Filled"),
                          QStringLiteral("Limit"), QStringLiteral("Status"), QStringLiteral("")});
    m_fills = Ui::table({QStringLiteral("Time"), QStringLiteral("Symbol"), QStringLiteral("Side"),
                         QStringLiteral("Qty"), QStringLiteral("Price"), QStringLiteral("Fee"),
                         QStringLiteral("Realized")});
    m_journal = Ui::table({QStringLiteral("Symbol"), QStringLiteral("Side"), QStringLiteral("Qty"),
                           QStringLiteral("Status"), QStringLiteral("Note")});
    m_news = new QListWidget();
    m_tabs->addTab(m_positions, QStringLiteral("Positions"));
    m_tabs->addTab(m_orders, QStringLiteral("Orders"));
    m_tabs->addTab(m_fills, QStringLiteral("Fills"));
    m_tabs->addTab(m_journal, QStringLiteral("Journal"));
    m_tabs->addTab(m_news, QStringLiteral("News"));
    layout->addWidget(m_tabs, 2);
    m_disclosure = Ui::muted(QString());
    m_disclosure->setWordWrap(true);
    layout->addWidget(m_disclosure);

    m_autoTimer = new QTimer(this);
    m_autoTimer->setInterval(1300);
    connect(m_autoTimer, &QTimer::timeout, this, [this]() {
        const QJsonObject interrupted = m_context.simulator->run().value(QStringLiteral("interrupted")).toObject();
        if (!interrupted.isEmpty() || !m_context.api->online()) {
            m_playButton->setChecked(false);
            m_autoTimer->stop();
            refreshInterruption();
            return;
        }
        advance(1);
    });
    connect(m_playButton, &QPushButton::toggled, this, [this](bool checked) {
        if (checked && m_context.api->online() && m_context.simulator->hasRun())
            m_autoTimer->start();
        else
            m_autoTimer->stop();
    });

    connect(m_watchlist, &QTableWidget::cellClicked, this, [this](int row, int) {
        const QTableWidgetItem* item = m_watchlist->item(row, 0);
        if (!item)
            return;
        selectSymbol(item->text());
    });
    connect(m_symbolFilter, &QLineEdit::textChanged, this, [this](const QString&) { refreshWatchlist(); });
    connect(m_interval, &QComboBox::currentTextChanged, this, [this](const QString& interval) {
        if (m_context.simulator->hasRun())
            m_context.simulator->refreshMarket(m_context.simulator->selectedSymbol(), interval);
    });
    connect(m_kind, &QComboBox::currentIndexChanged, this, [this](int) { updateOrderFields(); });
    connect(m_context.simulator, &SimulatorService::runChanged, this, &SimulatorPage::refresh);
    connect(m_context.simulator, &SimulatorService::bootstrapChanged, this, &SimulatorPage::refresh);
    connect(m_context.simulator, &SimulatorService::marketChanged, this, &SimulatorPage::refreshChart);
    connect(m_context.simulator, &SimulatorService::newsChanged, this, &SimulatorPage::refreshNews);
    connect(m_context.simulator, &SimulatorService::orderRejected, this, [this](const QString& message) {
        m_orderStatus->setText(message);
        m_orderStatus->setProperty("role", QStringLiteral("negative"));
        m_orderStatus->style()->unpolish(m_orderStatus);
        m_orderStatus->style()->polish(m_orderStatus);
    });
    connect(m_context.simulator, &SimulatorService::notice, this, [this](const QString& message) {
        if (m_orderStatus)
            m_orderStatus->setText(message);
    });
    connect(m_context.simulator, &SimulatorService::errorOccurred, this, [this](const QString& message) {
        m_orderStatus->setText(message);
        m_orderStatus->setProperty("role", QStringLiteral("warning"));
        m_orderStatus->style()->unpolish(m_orderStatus);
        m_orderStatus->style()->polish(m_orderStatus);
    });
    connect(m_context.api, &ApiClient::onlineChanged, this, [this](bool online) {
        m_offlineLabel->setVisible(!online && !m_context.simulator->hasRun());
        if (online)
            m_context.simulator->bootstrap();
        else
            showOfflineSeries();
    });
    connect(m_orders, &QTableWidget::cellDoubleClicked, this, [this](int row, int) {
        QTableWidgetItem* item = m_orders->item(row, 0);
        if (!item)
            return;
        const QString orderId = item->data(Qt::UserRole).toString();
        const QString note = QInputDialog::getMultiLineText(this, QStringLiteral("Trade journal"),
                                                            QStringLiteral("Note for this order:"), QString());
        if (note.isEmpty())
            return;
        m_context.simulator->journal(orderId, note);
    });
    connect(m_journal, &QTableWidget::cellDoubleClicked, this, [this](int row, int) {
        QTableWidgetItem* item = m_journal->item(row, 0);
        if (!item)
            return;
        const QString orderId = item->data(Qt::UserRole).toString();
        const QString existing = m_journal->item(row, 4) ? m_journal->item(row, 4)->text() : QString();
        const QString note = QInputDialog::getMultiLineText(this, QStringLiteral("Trade journal"),
                                                            QStringLiteral("Update note:"), existing);
        if (note.isEmpty())
            return;
        m_context.simulator->journal(orderId, note);
    });

    updateOrderFields();
    refresh();
    if (!m_context.api->online())
        showOfflineSeries();
}

void SimulatorPage::refresh()
{
    m_populating = true;
    refreshAccount();
    refreshWatchlist();
    refreshChart();
    refreshPositions();
    refreshOrders();
    refreshFills();
    refreshJournal();
    refreshNews();
    updateEventControls();
    m_populating = false;
    refreshInterruption();
    m_offlineLabel->setVisible(!m_context.api->online() && !m_context.simulator->hasRun());
    if (!m_context.simulator->hasRun())
        m_chartTitle->setText(QStringLiteral("Market"));
}

void SimulatorPage::selectSymbol(const QString& symbol)
{
    if (symbol.isEmpty())
        return;
    m_context.simulator->setSelectedSymbol(symbol);
    m_chartTitle->setText(QStringLiteral("%1 · %2")
                              .arg(symbol, m_interval->currentText()));
    refreshChart();
}

void SimulatorPage::refreshAccount()
{
    const QJsonObject run = m_context.simulator->run();
    if (run.isEmpty()) {
        m_cash->setText(QStringLiteral("—"));
        m_equity->setText(QStringLiteral("—"));
        m_pnl->setText(QStringLiteral("—"));
        m_buyingPower->setText(QStringLiteral("—"));
        m_accountState->setText(QStringLiteral("No paper account loaded. Create one to begin."));
        m_disclosure->clear();
        m_submitOrder->setEnabled(false);
        return;
    }
    const double cash = number(run.value(QStringLiteral("cash")));
    const double equity = number(run.value(QStringLiteral("equity")));
    const double pnl = equity - 100000.0;
    m_cash->setText(Ui::money(cash));
    m_equity->setText(Ui::money(equity));
    m_pnl->setText(Ui::money(pnl));
    m_pnl->setProperty("role", pnl >= 0 ? QStringLiteral("positive") : QStringLiteral("negative"));
    m_pnl->style()->unpolish(m_pnl);
    m_pnl->style()->polish(m_pnl);
    m_buyingPower->setText(Ui::money(number(run.value(QStringLiteral("buying_power")))));
    m_accountState->setText(QStringLiteral("%1 account · version %2 · cursor %3 · %4 positions")
                                .arg(text(run.value(QStringLiteral("account"))).isEmpty()
                                         ? QStringLiteral("cash")
                                         : text(run.value(QStringLiteral("account"))))
                                .arg(run.value(QStringLiteral("version")).toInt())
                                .arg(run.value(QStringLiteral("cursor")).toInt())
                                .arg(run.value(QStringLiteral("positions")).toArray().size()));
    m_disclosure->setText(text(run.value(QStringLiteral("disclosure"))));
    m_submitOrder->setEnabled(true);
}

void SimulatorPage::refreshWatchlist()
{
    const QJsonObject run = m_context.simulator->run();
    QJsonArray quotes = run.value(QStringLiteral("quotes")).toArray();
    if (quotes.isEmpty()) {
        quotes = m_context.simulator->bootstrapInfo().value(QStringLiteral("symbols")).toArray();
    }
    const QString filter = m_symbolFilter->text().trimmed();
    m_watchlist->setRowCount(0);
    for (const QJsonValue& value : quotes) {
        const QJsonObject quote = value.toObject();
        const QString symbol = text(quote.value(QStringLiteral("symbol")));
        const QString name = text(quote.value(QStringLiteral("name")));
        if (!filter.isEmpty() && !symbol.contains(filter, Qt::CaseInsensitive)
            && !name.contains(filter, Qt::CaseInsensitive))
            continue;
        const int row = m_watchlist->rowCount();
        m_watchlist->insertRow(row);
        const double close = number(quote.value(QStringLiteral("close")));
        const double changePct = number(quote.value(QStringLiteral("change_pct")));
        setCell(m_watchlist, row, 0, symbol);
        m_watchlist->item(row, 0)->setToolTip(name);
        setCell(m_watchlist, row, 1, close > 0 ? QString::number(close, 'f', 2) : QStringLiteral("—"));
        setCell(m_watchlist, row, 2,
                close > 0 ? QStringLiteral("%1%").arg(changePct, 0, 'f', 2) : QString(),
                changePct >= 0 ? QColor(QStringLiteral("#22a06b")) : QColor(QStringLiteral("#c05667")));
        if (symbol == m_context.simulator->selectedSymbol())
            m_watchlist->selectRow(row);
    }
}

void SimulatorPage::refreshChart()
{
    const QJsonObject market = m_context.simulator->market();
    if (market.isEmpty()) {
        if (!m_context.simulator->hasRun())
            showOfflineSeries();
        return;
    }
    const QString symbol = text(market.value(QStringLiteral("symbol")));
    const QString interval = text(market.value(QStringLiteral("interval")));
    m_chartTitle->setText(QStringLiteral("%1 · %2").arg(symbol, interval));
    m_chart->setBars(market.value(QStringLiteral("bars")).toArray());
    m_chart->setTitle(symbol, QStringLiteral("Cursor %1").arg(market.value(QStringLiteral("cursor")).toInt()));
}

void SimulatorPage::refreshPositions()
{
    const QJsonArray positions = m_context.simulator->run().value(QStringLiteral("positions")).toArray();
    m_positions->setRowCount(positions.size());
    for (int row = 0; row < positions.size(); ++row) {
        const QJsonObject position = positions.at(row).toObject();
        setCell(m_positions, row, 0, text(position.value(QStringLiteral("symbol"))));
        setCell(m_positions, row, 1, QString::number(position.value(QStringLiteral("quantity")).toInt()));
        setCell(m_positions, row, 2, text(position.value(QStringLiteral("average"))));
        setCell(m_positions, row, 3, text(position.value(QStringLiteral("mark"))));
        setCell(m_positions, row, 4, text(position.value(QStringLiteral("market_value"))));
        const double unrealized = number(position.value(QStringLiteral("unrealized")));
        setCell(m_positions, row, 5, text(position.value(QStringLiteral("unrealized"))),
                unrealized >= 0 ? QColor(QStringLiteral("#22a06b")) : QColor(QStringLiteral("#c05667")));
    }
}

void SimulatorPage::refreshOrders()
{
    const QJsonArray orders = m_context.simulator->run().value(QStringLiteral("orders")).toArray();
    m_orders->setRowCount(orders.size());
    for (int row = 0; row < orders.size(); ++row) {
        const QJsonObject order = orders.at(row).toObject();
        const QString orderId = text(order.value(QStringLiteral("id")));
        setCell(m_orders, row, 0, timeLabel(order.value(QStringLiteral("time"))));
        m_orders->item(row, 0)->setData(Qt::UserRole, orderId);
        setCell(m_orders, row, 1, text(order.value(QStringLiteral("symbol"))));
        setCell(m_orders, row, 2, sideLabel(text(order.value(QStringLiteral("side")))),
                text(order.value(QStringLiteral("side"))) == QLatin1String("buy")
                    ? QColor(QStringLiteral("#22a06b")) : QColor(QStringLiteral("#c05667")));
        setCell(m_orders, row, 3, text(order.value(QStringLiteral("kind"))));
        setCell(m_orders, row, 4, QString::number(order.value(QStringLiteral("quantity")).toInt()));
        setCell(m_orders, row, 5, QString::number(order.value(QStringLiteral("filled")).toInt()));
        setCell(m_orders, row, 6, text(order.value(QStringLiteral("limit_price"))));
        const QString status = text(order.value(QStringLiteral("status")));
        setCell(m_orders, row, 7, status, status == QLatin1String("working")
                    ? QColor(QStringLiteral("#9a6700")) : QColor());
        const bool working = status == QLatin1String("working") || status == QLatin1String("pending");
        if (working) {
            auto* cancel = new QPushButton(QStringLiteral("Cancel"));
            cancel->setObjectName(QStringLiteral("Ghost"));
            connect(cancel, &QPushButton::clicked, this, [this, orderId]() {
                m_context.simulator->cancelOrder(orderId);
            });
            m_orders->setCellWidget(row, 8, cancel);
        }
    }
}

void SimulatorPage::refreshFills()
{
    const QJsonArray fills = m_context.simulator->run().value(QStringLiteral("fills")).toArray();
    m_fills->setRowCount(fills.size());
    for (int row = 0; row < fills.size(); ++row) {
        const QJsonObject fill = fills.at(row).toObject();
        setCell(m_fills, row, 0, timeLabel(fill.value(QStringLiteral("time"))));
        setCell(m_fills, row, 1, text(fill.value(QStringLiteral("symbol"))));
        setCell(m_fills, row, 2, sideLabel(text(fill.value(QStringLiteral("side")))));
        setCell(m_fills, row, 3, QString::number(fill.value(QStringLiteral("quantity")).toInt()));
        setCell(m_fills, row, 4, text(fill.value(QStringLiteral("price"))));
        setCell(m_fills, row, 5, text(fill.value(QStringLiteral("fee"))));
        const double realized = number(fill.value(QStringLiteral("realized")));
        setCell(m_fills, row, 6, text(fill.value(QStringLiteral("realized"))),
                realized >= 0 ? QColor(QStringLiteral("#22a06b")) : QColor(QStringLiteral("#c05667")));
    }
}

void SimulatorPage::refreshJournal()
{
    const QJsonArray orders = m_context.simulator->run().value(QStringLiteral("orders")).toArray();
    QVector<QJsonObject> relevant;
    for (const QJsonValue& value : orders) {
        const QJsonObject order = value.toObject();
        if (!text(order.value(QStringLiteral("note"))).isEmpty()
            || text(order.value(QStringLiteral("status"))) == QLatin1String("filled"))
            relevant.append(order);
    }
    m_journal->setRowCount(relevant.size());
    for (int row = 0; row < relevant.size(); ++row) {
        const QJsonObject order = relevant.at(row);
        setCell(m_journal, row, 0, text(order.value(QStringLiteral("symbol"))));
        m_journal->item(row, 0)->setData(Qt::UserRole, text(order.value(QStringLiteral("id"))));
        setCell(m_journal, row, 1, sideLabel(text(order.value(QStringLiteral("side")))));
        setCell(m_journal, row, 2, QString::number(order.value(QStringLiteral("quantity")).toInt()));
        setCell(m_journal, row, 3, text(order.value(QStringLiteral("status"))));
        setCell(m_journal, row, 4, text(order.value(QStringLiteral("note"))));
    }
}

void SimulatorPage::refreshNews()
{
    const QJsonObject news = m_context.simulator->news();
    const QJsonArray items = news.value(QStringLiteral("items")).toArray();
    m_news->clear();
    if (items.isEmpty()) {
        const QString notice = text(news.value(QStringLiteral("notice")));
        auto* item = new QListWidgetItem(notice.isEmpty() ? QStringLiteral("No headlines yet.")
                                                          : notice);
        item->setForeground(QApplication::palette().color(QPalette::PlaceholderText));
        m_news->addItem(item);
        return;
    }
    for (const QJsonValue& value : items) {
        const QJsonObject headline = value.toObject();
        const QString title = text(headline.value(QStringLiteral("headline")));
        const QString source = text(headline.value(QStringLiteral("source")));
        const QString symbol = text(headline.value(QStringLiteral("symbol")));
        // The feed reports the modelled move in basis points, signed by direction.
        // There is no separate tone field: points carry both size and sign.
        const int points = static_cast<int>(number(headline.value(QStringLiteral("points"))));
        auto* item = new QListWidgetItem(QStringLiteral("%1  %2%3 bp\n%4 · %5")
                                             .arg(timeLabel(headline.value(QStringLiteral("time"))),
                                                  points > 0 ? QStringLiteral("+") : QString(),
                                                  QString::number(points),
                                                  title,
                                                  symbol.isEmpty() ? source : symbol + QStringLiteral(" · ") + source));
        if (points != 0) {
            item->setForeground(points > 0 ? QColor(QStringLiteral("#22a06b"))
                                           : QColor(QStringLiteral("#c05667")));
        }
        item->setSizeHint(QSize(0, 44));
        m_news->addItem(item);
    }
}

void SimulatorPage::refreshInterruption()
{
    const QJsonObject interrupted = m_context.simulator->run().value(QStringLiteral("interrupted")).toObject();
    if (interrupted.isEmpty()) {
        m_interruptBanner->hide();
        m_handledInterruption.clear();
        return;
    }
    const QString reason = text(interrupted.value(QStringLiteral("reason")));
    m_interruptLabel->setText(QStringLiteral("The clock stopped: %1. Record whether you held or traded, "
                                             "then continue.").arg(reason));
    m_interruptBanner->show();
}

void SimulatorPage::handleInterruption()
{
    const QJsonObject interrupted = m_context.simulator->run().value(QStringLiteral("interrupted")).toObject();
    if (interrupted.isEmpty())
        return;
    const QString reason = text(interrupted.value(QStringLiteral("reason")));
    QMessageBox box(this);
    box.setWindowTitle(QStringLiteral("Clock stopped"));
    box.setText(QStringLiteral("The market stopped because: %1").arg(reason));
    auto* hold = box.addButton(QStringLiteral("I held"), QMessageBox::AcceptRole);
    auto* traded = box.addButton(QStringLiteral("I traded"), QMessageBox::ActionRole);
    box.addButton(QMessageBox::Cancel);
    box.exec();
    if (box.clickedButton() != hold && box.clickedButton() != traded)
        return;
    const bool held = box.clickedButton() == hold;
    const QString note = QInputDialog::getMultiLineText(this, QStringLiteral("Decision note"),
                                                        QStringLiteral("Why did you %1?")
                                                            .arg(held ? QStringLiteral("hold")
                                                                      : QStringLiteral("trade")),
                                                        QString());
    const QPointer<SimulatorPage> guard(this);
    m_context.simulator->submitDecision(held ? QStringLiteral("hold") : QStringLiteral("traded"), note,
                                        [guard](bool ok, const QString& error) {
        if (!guard)
            return;
        if (!ok) {
            guard->m_orderStatus->setText(error);
            return;
        }
        guard->m_interruptBanner->hide();
        guard->m_handledInterruption.clear();
        guard->refresh();
    });
}

void SimulatorPage::updateOrderFields()
{
    const QString kind = m_kind->currentData().toString();
    m_limit->setEnabled(kind == QLatin1String("limit") || kind == QLatin1String("stop_limit"));
    m_stop->setEnabled(kind == QLatin1String("stop") || kind == QLatin1String("stop_limit"));
    m_trail->setEnabled(kind == QLatin1String("trailing_stop"));
}

void SimulatorPage::submitOrder()
{
    if (!m_context.simulator->hasRun()) {
        m_orderStatus->setText(QStringLiteral("Create a paper account first."));
        return;
    }
    const QString side = m_side->currentData().toString();
    const QString kind = m_kind->currentData().toString();
    const QString symbol = m_context.simulator->selectedSymbol();
    if (symbol.isEmpty()) {
        m_orderStatus->setText(QStringLiteral("Select a symbol."));
        return;
    }
    QJsonObject order{
        {QStringLiteral("symbol"), symbol},
        {QStringLiteral("side"), side},
        {QStringLiteral("kind"), kind},
        {QStringLiteral("quantity"), m_quantity->value()},
        {QStringLiteral("tif"), m_tif->currentText()},
        {QStringLiteral("note"), m_orderNote->text()},
        {QStringLiteral("lesson"), QString()},
    };
    if (kind == QLatin1String("limit") || kind == QLatin1String("stop_limit"))
        order.insert(QStringLiteral("limit_price"), QString::number(m_limit->value(), 'f', 2));
    if (kind == QLatin1String("stop") || kind == QLatin1String("stop_limit"))
        order.insert(QStringLiteral("stop_price"), QString::number(m_stop->value(), 'f', 2));
    if (kind == QLatin1String("trailing_stop"))
        order.insert(QStringLiteral("trail_percent"), QString::number(m_trail->value(), 'f', 2));
    m_submitOrder->setEnabled(false);
    m_orderStatus->setText(QStringLiteral("Submitting…"));
    const QPointer<SimulatorPage> guard(this);
    m_context.simulator->placeOrder(order, [guard](bool ok, const QString& error) {
        if (!guard)
            return;
        guard->m_submitOrder->setEnabled(true);
        if (!ok) {
            guard->m_orderStatus->setText(error);
            return;
        }
        guard->m_orderStatus->setText(QStringLiteral("Order accepted."));
        guard->m_orderNote->clear();
        guard->refresh();
    });
}

void SimulatorPage::updateEventControls()
{
    if (!m_nextEvent)
        return;
    // The server schedules news and earnings stops only for symbols the learner
    // is exposed to. With nothing held and nothing working, asking to stop at the
    // next event would quietly run the clock on for five sessions instead.
    const QJsonObject run = m_context.simulator->run();
    bool exposed = false;
    const QJsonArray positions = run.value(QStringLiteral("positions")).toArray();
    for (const QJsonValue& value : positions) {
        if (value.toObject().value(QStringLiteral("quantity")).toInt() != 0) {
            exposed = true;
            break;
        }
    }
    if (!exposed) {
        const QJsonArray orders = run.value(QStringLiteral("orders")).toArray();
        for (const QJsonValue& value : orders) {
            const QString status = text(value.toObject().value(QStringLiteral("status")));
            // The statuses the engine counts as exposure: OPEN plus HELD.
            if (status == QLatin1String("working") || status == QLatin1String("partially_filled")
                || status == QLatin1String("held")) {
                exposed = true;
                break;
            }
        }
    }
    m_nextEvent->setEnabled(exposed && m_context.simulator->hasRun());
    m_nextEvent->setToolTip(
        exposed ? QStringLiteral("Run the clock forward to the next high-impact headline or "
                                 "earnings report for a symbol you are exposed to, or to the end "
                                 "of five sessions if none arrives.")
                : QStringLiteral("These stops follow the symbols you hold or have orders working "
                                 "in. Take a position or place an order first."));
    if (m_stopOnNews) {
        m_stopOnNews->setEnabled(exposed);
        m_stopOnNews->setToolTip(
            exposed ? QStringLiteral("Stop the clock on a headline the simulation scored as high "
                                     "impact for a symbol you are exposed to, its sector, or the "
                                     "whole market.")
                    : QStringLiteral("These stops follow the symbols you hold or have orders "
                                     "working in."));
    }
    if (m_stopOnEarnings) {
        m_stopOnEarnings->setEnabled(exposed);
        m_stopOnEarnings->setToolTip(
            exposed ? QStringLiteral("Stop the clock when a company you are exposed to reports a "
                                     "quarter.")
                    : QStringLiteral("These stops follow the symbols you hold or have orders "
                                     "working in."));
    }
}

void SimulatorPage::advance(int steps, bool stopAtNextEvent)
{
    if (m_advancing || !m_context.simulator->hasRun())
        return;
    const QJsonObject interrupted = m_context.simulator->run().value(QStringLiteral("interrupted")).toObject();
    if (!interrupted.isEmpty()) {
        refreshInterruption();
        return;
    }
    setAdvancing(true);
    QStringList stops;
    // A fill stop is only meaningful while something is working, so the box
    // asks for it and the open orders decide whether it can happen.
    if (m_stopOnFill && m_stopOnFill->isChecked()
        && m_context.simulator->run().value(QStringLiteral("orders")).toArray().size() > 0) {
        stops.append(QStringLiteral("fill"));
    }
    // "Next event" exists to land on the event, so it asks for those stops
    // whatever the boxes say.
    if (stopAtNextEvent || (m_stopOnNews && m_stopOnNews->isChecked()))
        stops.append(QStringLiteral("news"));
    if (stopAtNextEvent || (m_stopOnEarnings && m_stopOnEarnings->isChecked()))
        stops.append(QStringLiteral("earnings"));
    const QPointer<SimulatorPage> guard(this);
    m_context.simulator->advance(steps, stops, [guard](bool ok, const QString& error) {
        if (!guard)
            return;
        guard->setAdvancing(false);
        if (!ok) {
            guard->m_orderStatus->setText(error);
            return;
        }
        guard->refresh();
    });
}

void SimulatorPage::setAdvancing(bool advancing)
{
    m_advancing = advancing;
    m_submitOrder->setEnabled(!advancing && m_context.simulator->hasRun());
}

void SimulatorPage::newAccount()
{
    createAccount();
}

void SimulatorPage::createAccount()
{
    NewSimulatorRunDialog dialog(m_context, this);
    if (dialog.exec() != QDialog::Accepted)
        return;
    const double commission = dialog.commission();
    m_context.settings->setDefaultCommission(commission);
    const QPointer<SimulatorPage> guard(this);
    m_context.simulator->createRun(dialog.mode(), dialog.account(), dialog.seed(), dialog.symbol(),
                                   commission, [guard](bool ok, const QString& error) {
        if (!guard)
            return;
        if (!ok) {
            QMessageBox::warning(guard, QStringLiteral("Paper account"), error);
            return;
        }
        guard->refresh();
    });
}

void SimulatorPage::showOfflineSeries()
{
    if (!m_context.simulator->hasRun()) {
        m_offlineLabel->show();
        m_chartTitle->setText(QStringLiteral("Offline engine chart · QX-001"));
        EngineSeries series;
        QString error;
        if (TradingEngineService::generateDailySeries(QStringLiteral("QX-001"), 1, 42, &series, &error)) {
            QVector<ChartCandle> candles;
            double previous = series.close.isEmpty() ? 100.0 : series.close.first();
            for (int index = 0; index < series.close.size(); ++index) {
                ChartCandle candle;
                candle.open = previous;
                candle.close = series.close.at(index);
                candle.high = qMax(candle.open, candle.close) * 1.004;
                candle.low = qMin(candle.open, candle.close) * 0.996;
                candle.volume = series.volume.value(index);
                candle.time = index;
                candles.append(candle);
                previous = candle.close;
            }
            m_chart->setSeries(candles);
            m_chart->setTitle(QStringLiteral("QX-001"), QStringLiteral("Offline · engine-generated sessions"));
        } else {
            m_chart->clear();
            m_chart->setTitle(QStringLiteral("Offline"), error);
        }
    }
}

} // namespace quanta::desktop