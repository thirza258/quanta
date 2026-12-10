#include "ui/LabsPage.h"

#include "labs/LabsLabels.h"
#include "labs/LabsMarkdown.h"
#include "labs/LabsService.h"
#include "settings/Settings.h"
#include "ui/Charts.h"
#include "ui/IconFactory.h"
#include "ui/Theme.h"
#include "ui/Widgets.h"

#include <QComboBox>
#include <QDesktopServices>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QLineEdit>
#include <QPointer>
#include <QPushButton>
#include <QSignalBlocker>
#include <QSplitter>
#include <QStackedWidget>
#include <QTabWidget>
#include <QTableWidget>
#include <QTextBrowser>
#include <QUrl>
#include <QVBoxLayout>

#include <array>
#include <functional>
#include <limits>

namespace quanta::desktop {

using namespace labs;

namespace {

constexpr int kIdRole = Qt::UserRole;
constexpr int kSortRole = Qt::UserRole + 1;
constexpr int kStatusRole = Qt::UserRole + 2;
constexpr int kSearchRole = Qt::UserRole + 3;

enum TabIndex { ResearchTab, ModelsTab, DataTab, RiskTab, MarketTab, TabCount };

// ---------------------------------------------------------------- table cells

struct Cell
{
    QString text;
    QVariant key; // sort key; the text when not set
    bool numeric = false;
    Tone tone = Tone::Neutral;
    QString tip;
};

Cell textCell(const QString& value, Tone tone = Tone::Neutral, const QString& tip = {})
{
    return {Format::text(value), value.toLower(), false, tone, tip};
}

Cell numberCell(std::optional<double> value, const QString& shown)
{
    // Unreported values sort below every number.
    return {shown, value ? QVariant(*value) : QVariant(-std::numeric_limits<double>::max()), true, Tone::Neutral, {}};
}

Cell countCell(qint64 value)
{
    return {Format::integer(value), QVariant(static_cast<double>(value)), true, Tone::Neutral, {}};
}

Cell timeCell(const QString& iso)
{
    return {Format::instant(iso), iso, false, Tone::Neutral, iso};
}

Cell statusCell(const QString& status)
{
    return textCell(humanize(status), statusTone(status));
}

std::optional<double> metricValue(const Metrics& metrics, const QString& key)
{
    return metrics.contains(key) ? std::optional<double>(metrics.value(key)) : std::nullopt;
}

/// Sorts by the cell's key: numbers as numbers, text without case.
class SortItem : public QTableWidgetItem
{
public:
    using QTableWidgetItem::QTableWidgetItem;

    bool operator<(const QTableWidgetItem& other) const override
    {
        const QVariant left = data(kSortRole);
        const QVariant right = other.data(kSortRole);
        if (left.typeId() == QMetaType::Double && right.typeId() == QMetaType::Double)
            return left.toDouble() < right.toDouble();
        return left.toString().compare(right.toString(), Qt::CaseInsensitive) < 0;
    }
};

QColor toneColor(Tone tone)
{
    switch (tone) {
    case Tone::Positive: return Theme::current().positive;
    case Tone::Negative: return Theme::current().negative;
    case Tone::Warning: return Theme::current().warning;
    case Tone::Info:
    case Tone::Neutral: break;
    }
    return {};
}

/// Replaces a table's rows. Column 0 keeps each row's id, status and search text.
void fill(QTableWidget* table, const QVector<QVector<Cell>>& rows, const QStringList& ids = {},
          const QStringList& statuses = {})
{
    const bool sorting = table->isSortingEnabled();
    const QSignalBlocker blocker(table);
    table->setSortingEnabled(false);
    table->clearContents();
    table->setRowCount(static_cast<int>(rows.size()));
    for (int row = 0; row < rows.size(); ++row) {
        QStringList search;
        for (int column = 0; column < rows.at(row).size() && column < table->columnCount(); ++column) {
            const Cell& cell = rows.at(row).at(column);
            auto* item = new SortItem(cell.text);
            item->setData(kSortRole, cell.key.isValid() ? cell.key : QVariant(cell.text));
            if (cell.numeric)
                item->setTextAlignment(Qt::AlignRight | Qt::AlignVCenter);
            if (const QColor color = toneColor(cell.tone); color.isValid())
                item->setForeground(color);
            if (!cell.tip.isEmpty())
                item->setToolTip(cell.tip);
            search.append(cell.text);
            table->setItem(row, column, item);
        }
        if (QTableWidgetItem* first = table->item(row, 0)) {
            if (row < ids.size())
                first->setData(kIdRole, ids.at(row));
            if (row < statuses.size())
                first->setData(kStatusRole, statuses.at(row));
            first->setData(kSearchRole, search.join(QLatin1Char(' ')));
        }
    }
    table->setSortingEnabled(sorting);
    table->resizeColumnsToContents();
}

QString selectedId(const QTableWidget* table)
{
    const QList<QTableWidgetItem*> items = table->selectedItems();
    if (items.isEmpty())
        return {};
    const QTableWidgetItem* first = table->item(items.first()->row(), 0);
    return first ? first->data(kIdRole).toString() : QString();
}

void selectRowWithId(QTableWidget* table, const QString& id)
{
    const QSignalBlocker blocker(table);
    for (int row = 0; row < table->rowCount(); ++row) {
        const QTableWidgetItem* first = table->item(row, 0);
        if (first && first->data(kIdRole).toString() == id) {
            table->selectRow(row);
            table->scrollToItem(first);
            return;
        }
    }
    table->clearSelection();
}

QTableWidget* sortableTable(const QStringList& headers)
{
    QTableWidget* table = Ui::table(headers);
    // Rows keep the API's order (newest first) until a header is clicked.
    table->horizontalHeader()->setSortIndicator(-1, Qt::AscendingOrder);
    table->setSortingEnabled(true);
    table->horizontalHeader()->setSectionResizeMode(QHeaderView::Interactive);
    table->horizontalHeader()->setStretchLastSection(true);
    return table;
}

QTextBrowser* markdownView()
{
    auto* view = new QTextBrowser();
    // The documents hold no links; nothing in them may navigate the view.
    view->setOpenLinks(false);
    view->setOpenExternalLinks(false);
    view->setMinimumHeight(120);
    return view;
}

QWidget* splitSection(QWidget* top, QWidget* bottom, int topStretch, int bottomStretch)
{
    auto* splitter = new QSplitter(Qt::Vertical);
    splitter->setChildrenCollapsible(false);
    splitter->addWidget(top);
    splitter->addWidget(bottom);
    splitter->setStretchFactor(0, topStretch);
    splitter->setStretchFactor(1, bottomStretch);
    return splitter;
}

/// The data-lab web page that matches a section of the dataset view.
WebTarget dataSectionTarget(int section)
{
    switch (section) {
    case 1: return WebTarget::DatasetVersions;
    case 2: return WebTarget::DatasetQuality;
    case 3: return WebTarget::DatasetExplorer;
    default: return WebTarget::Dataset;
    }
}

QString yesNo(std::optional<bool> value)
{
    if (!value)
        return QStringLiteral("—");
    return *value ? QStringLiteral("Yes") : QStringLiteral("No");
}

QString aggressorLabel(int aggressor)
{
    // MARKET_SIMULATOR.md: auction prints have aggressor 0; continuous prints the aggressor's side.
    switch (aggressor) {
    case 1: return QStringLiteral("Buy");
    case 2: return QStringLiteral("Sell");
    default: return QStringLiteral("Auction");
    }
}

QString methodLabel(const QString& method)
{
    static const QMap<QString, QString> names = {
        {QStringLiteral("historical"), QStringLiteral("Historical simulation")},
        {QStringLiteral("parametric"), QStringLiteral("Parametric normal")},
        {QStringLiteral("cornish_fisher"), QStringLiteral("Cornish–Fisher")},
        {QStringLiteral("student_t"), QStringLiteral("Student t")},
        {QStringLiteral("monte_carlo"), QStringLiteral("Monte Carlo")},
    };
    return names.value(method, humanize(method));
}

// ---------------------------------------------------------------- one lab: a list and a detail

struct TabSpec
{
    QString noun;        // "experiment"
    QString plural;      // "experiments"
    QString notice;      // the lab's standing label, shown above the list
    QString statusLabel; // "All statuses"; empty hides the status filter
    QStringList columns;
};

class LabTab : public QWidget
{
public:
    explicit LabTab(const TabSpec& spec)
        : m_spec(spec)
    {
        auto* layout = new QVBoxLayout(this);
        layout->setContentsMargins(8, 10, 8, 8);
        layout->setSpacing(8);
        auto* notice = Ui::label(spec.notice, QStringLiteral("warning"));
        notice->setWordWrap(true);
        layout->addWidget(notice);

        auto* splitter = new QSplitter(Qt::Horizontal);
        splitter->setChildrenCollapsible(false);

        auto* left = new QWidget();
        auto* leftLayout = new QVBoxLayout(left);
        leftLayout->setContentsMargins(0, 0, 0, 0);
        leftLayout->setSpacing(6);
        auto* filters = new QHBoxLayout();
        filter = new QLineEdit();
        filter->setPlaceholderText(QStringLiteral("Filter %1").arg(spec.plural));
        filter->setClearButtonEnabled(true);
        filters->addWidget(filter, 1);
        status = new QComboBox();
        status->setSizeAdjustPolicy(QComboBox::AdjustToContents);
        status->setVisible(!spec.statusLabel.isEmpty());
        filters->addWidget(status);
        count = Ui::muted(QString());
        filters->addWidget(count);
        leftLayout->addLayout(filters);
        listStack = new QStackedWidget();
        list = sortableTable(spec.columns);
        listState = new EmptyState();
        listStack->addWidget(list);
        listStack->addWidget(listState);
        leftLayout->addWidget(listStack, 1);
        splitter->addWidget(left);

        detailStack = new QStackedWidget();
        detailState = new EmptyState();
        detailStack->addWidget(detailState);
        auto* content = new QWidget();
        auto* contentLayout = new QVBoxLayout(content);
        contentLayout->setContentsMargins(4, 0, 0, 0);
        contentLayout->setSpacing(6);
        auto* titleRow = new QHBoxLayout();
        title = Ui::label(QString(), QStringLiteral("h2"));
        title->setWordWrap(true);
        title->setTextFormat(Qt::PlainText);
        title->setTextInteractionFlags(Qt::TextSelectableByMouse);
        titleRow->addWidget(title, 1);
        web = Ui::button(QStringLiteral("Open on the web"));
        web->setIcon(IconFactory::icon(AppIcon::External, 14));
        titleRow->addWidget(web, 0, Qt::AlignTop);
        contentLayout->addLayout(titleRow);
        badgeRow = new QHBoxLayout();
        badgeRow->setSpacing(6);
        contentLayout->addLayout(badgeRow);
        labelDetail = Ui::muted(QString());
        labelDetail->setWordWrap(true);
        labelDetail->setTextFormat(Qt::PlainText);
        contentLayout->addWidget(labelDetail);
        sections = new QTabWidget();
        sections->setDocumentMode(true);
        contentLayout->addWidget(sections, 1);
        detailStack->addWidget(content);
        splitter->addWidget(detailStack);
        splitter->setStretchFactor(0, 2);
        splitter->setStretchFactor(1, 3);
        layout->addWidget(splitter, 1);

        QObject::connect(filter, &QLineEdit::textChanged, this, [this]() { applyFilter(); });
        QObject::connect(status, &QComboBox::currentIndexChanged, this, [this]() { applyFilter(); });
        QObject::connect(list, &QTableWidget::itemSelectionChanged, this, [this]() {
            const QString id = selectedId(list);
            if (id.isEmpty() || id == selected)
                return;
            selected = id;
            if (select)
                select(id);
        });
        QObject::connect(web, &QPushButton::clicked, this, [this]() {
            if (open && webUrl.isValid())
                open(webUrl);
        });
        QObject::connect(listState, &EmptyState::actionClicked, this, [this]() {
            if (m_listAction)
                m_listAction();
        });
        QObject::connect(detailState, &EmptyState::actionClicked, this, [this]() {
            if (m_detailAction)
                m_detailAction();
        });
        showPlaceholder();
    }

    // Wired by the page.
    std::function<void()> reload;
    std::function<void(const QString&)> select;
    std::function<void()> signIn;
    std::function<void(const QUrl&)> open;
    QUrl topUrl; // the lab's page on the web

    QString selected;
    bool stale = true;
    int generation = 0;
    QUrl webUrl;

    QLineEdit* filter = nullptr;
    QComboBox* status = nullptr;
    QLabel* count = nullptr;
    QStackedWidget* listStack = nullptr;
    QTableWidget* list = nullptr;
    EmptyState* listState = nullptr;
    QStackedWidget* detailStack = nullptr;
    EmptyState* detailState = nullptr;
    QLabel* title = nullptr;
    QHBoxLayout* badgeRow = nullptr;
    QLabel* labelDetail = nullptr;
    QPushButton* web = nullptr;
    QTabWidget* sections = nullptr;

    void loading() { count->setText(QStringLiteral("Loading…")); }

    void setRows(const QVector<QVector<Cell>>& rows, const QStringList& ids, const QStringList& statuses)
    {
        fill(list, rows, ids, statuses);
        const QString current = status->currentText();
        {
            const QSignalBlocker blocker(status);
            status->clear();
            status->addItem(m_spec.statusLabel);
            QStringList unique;
            for (const QString& value : statuses) {
                if (!value.isEmpty() && !unique.contains(value))
                    unique.append(value);
            }
            unique.sort(Qt::CaseInsensitive);
            status->addItems(unique);
            const int index = status->findText(current);
            status->setCurrentIndex(index > 0 ? index : 0);
        }
        listStack->setCurrentWidget(list);
        status->setVisible(!m_spec.statusLabel.isEmpty());
        applyFilter();
        if (!selected.isEmpty()) {
            selectRowWithId(list, selected);
            if (selectedId(list) == selected) {
                if (select)
                    select(selected); // the list was reloaded, and so is the open object
                return;
            }
            selected.clear();
        }
        showPlaceholder();
    }

    void showListFailure(const LabStatus& result)
    {
        count->clear();
        status->hide();
        fill(list, {});
        listStack->setCurrentWidget(listState);
        selected.clear();
        showPlaceholder();
        switch (result.state) {
        case LoadState::Ready:
        case LoadState::Empty:
            listState->setContent(QStringLiteral("No %1 yet").arg(m_spec.plural),
                                  QStringLiteral("%1 you create on the web appear here, read-only.")
                                      .arg(capitalized(m_spec.plural)),
                                  QStringLiteral("Open on the web"));
            m_listAction = [this]() {
                if (open)
                    open(topUrl);
            };
            return;
        case LoadState::SignIn:
            listState->setContent(QStringLiteral("Sign in to see your %1").arg(m_spec.plural), result.message,
                                  QStringLiteral("Sign in"));
            m_listAction = signIn;
            return;
        case LoadState::Offline:
            listState->setContent(QStringLiteral("Quanta is not reachable"), result.message, QStringLiteral("Retry"));
            m_listAction = reload;
            return;
        case LoadState::NotFound:
        case LoadState::Error:
            listState->setContent(QStringLiteral("Could not load %1").arg(m_spec.plural), result.message,
                                  QStringLiteral("Retry"));
            m_listAction = reload;
            return;
        }
    }

    void showPlaceholder()
    {
        detailState->setContent(QStringLiteral("Select %1 %2").arg(article(m_spec.noun), m_spec.noun),
                                QStringLiteral("Choose one in the list to see its details. %1").arg(LabelText::ReadOnly),
                                QString());
        m_detailAction = {};
        detailStack->setCurrentWidget(detailState);
    }

    void showDetailLoading()
    {
        detailState->setContent(QStringLiteral("Loading %1…").arg(m_spec.noun), QString(), QString());
        m_detailAction = {};
        detailStack->setCurrentWidget(detailState);
    }

    void showDetailFailure(const LabStatus& result, const std::function<void()>& retry)
    {
        switch (result.state) {
        case LoadState::Ready:
        case LoadState::Empty:
            return;
        case LoadState::SignIn:
            detailState->setContent(QStringLiteral("Sign in to see this %1").arg(m_spec.noun), result.message,
                                    QStringLiteral("Sign in"));
            m_detailAction = signIn;
            break;
        case LoadState::NotFound:
            detailState->setContent(QStringLiteral("This %1 was not found").arg(m_spec.noun),
                                    QStringLiteral("%1 It may have been deleted on the web.").arg(result.message),
                                    QStringLiteral("Reload the list"));
            m_detailAction = reload;
            break;
        case LoadState::Offline:
            detailState->setContent(QStringLiteral("Quanta is not reachable"), result.message, QStringLiteral("Retry"));
            m_detailAction = retry;
            break;
        case LoadState::Error:
            detailState->setContent(QStringLiteral("Could not load this %1").arg(m_spec.noun), result.message,
                                    QStringLiteral("Retry"));
            m_detailAction = retry;
            break;
        }
        detailStack->setCurrentWidget(detailState);
    }

    /// Shows the detail with its labels; badges without text are skipped.
    void showDetail(const QString& heading, const QVector<Badge>& badges, const QUrl& url)
    {
        title->setText(heading);
        while (QLayoutItem* item = badgeRow->takeAt(0)) {
            delete item->widget();
            delete item;
        }
        QStringList details;
        for (const Badge& badge : badges) {
            if (badge.text.isEmpty())
                continue;
            QLabel* label = Ui::badge(badge.text, badge.tone == Tone::Neutral);
            label->setToolTip(badge.detail);
            badgeRow->addWidget(label);
            if (!badge.detail.isEmpty() && !details.contains(badge.detail))
                details.append(badge.detail);
        }
        badgeRow->addStretch();
        labelDetail->setText(details.join(QLatin1Char('\n')));
        setWeb(url);
        detailStack->setCurrentIndex(1);
    }

    void setWeb(const QUrl& url)
    {
        webUrl = url;
        web->setEnabled(url.isValid());
        web->setToolTip(url.isValid() ? url.toString()
                                      : QStringLiteral("Set the server address in Settings to open the web."));
    }

private:
    static QString capitalized(const QString& text)
    {
        return text.isEmpty() ? text : text.at(0).toUpper() + text.mid(1);
    }

    static QString article(const QString& noun)
    {
        return QStringLiteral("aeiou").contains(noun.left(1)) ? QStringLiteral("an") : QStringLiteral("a");
    }

    void applyFilter()
    {
        const QString text = filter->text().trimmed();
        const QString wanted = status->currentIndex() > 0 ? status->currentText() : QString();
        int shown = 0;
        for (int row = 0; row < list->rowCount(); ++row) {
            const QTableWidgetItem* first = list->item(row, 0);
            bool visible = first != nullptr;
            if (visible && !wanted.isEmpty())
                visible = first->data(kStatusRole).toString() == wanted;
            if (visible && !text.isEmpty())
                visible = first->data(kSearchRole).toString().contains(text, Qt::CaseInsensitive);
            list->setRowHidden(row, !visible);
            shown += visible ? 1 : 0;
        }
        if (shown == list->rowCount())
            count->setText(QStringLiteral("%1 %2").arg(shown).arg(shown == 1 ? m_spec.noun : m_spec.plural));
        else
            count->setText(QStringLiteral("%1 of %2").arg(shown).arg(list->rowCount()));
    }

    TabSpec m_spec;
    std::function<void()> m_listAction;
    std::function<void()> m_detailAction;
};

} // namespace

// ---------------------------------------------------------------- the page

struct LabsPage::Views
{
    QTabWidget* tabs = nullptr;
    std::array<LabTab*, TabCount> tab{};

    // Research
    QTextBrowser* experimentOverview = nullptr;
    QTableWidget* runs = nullptr;
    QTextBrowser* runView = nullptr;
    QWidget* trialsBox = nullptr;
    QTableWidget* trials = nullptr;
    ExperimentDetail experiment;
    QString run;

    // Model registry
    QTextBrowser* modelOverview = nullptr;
    QTableWidget* modelVersions = nullptr;
    QTextBrowser* modelVersion = nullptr;
    QTableWidget* modelHistory = nullptr;
    ModelDetail model;

    // Financial data lab
    QTextBrowser* datasetOverview = nullptr;
    QTableWidget* datasetVersions = nullptr;
    QTextBrowser* datasetVersion = nullptr;
    QTableWidget* quality = nullptr;
    QTextBrowser* qualityView = nullptr;
    QComboBox* security = nullptr;
    QLabel* seriesNote = nullptr;
    PriceChart* chart = nullptr;
    DatasetDetail dataset;
    QVector<QualityResult> qualityResults;

    // Risk lab
    QTextBrowser* riskSummary = nullptr;
    QTableWidget* var = nullptr;
    QTextBrowser* scenario = nullptr;
    QTableWidget* positions = nullptr;
    QTextBrowser* methodology = nullptr;
    QMap<QString, QString> portfolioNames;

    // Market simulator
    QTextBrowser* marketSummary = nullptr;
    QTextBrowser* marketAnalytics = nullptr;
    QTableWidget* tape = nullptr;
    QLabel* tapeRange = nullptr;
    QPushButton* tapePrevious = nullptr;
    QPushButton* tapeNext = nullptr;
    MarketDetail market;
    qint64 tapeOffset = 0;
    QMap<int, QString> participants;
};

LabsPage::LabsPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
    , m_views(std::make_unique<Views>())
{
    setObjectName(QStringLiteral("Page"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(24, 20, 24, 20);
    layout->setSpacing(10);
    auto* header = new PageHeader();
    header->setTitle(QStringLiteral("Labs"));
    header->setSubtitle(QStringLiteral("Your research experiments, models, datasets, risk reports and market "
                                       "simulations, read-only. Create, edit, run and delete them on the web."));
    auto* openLab = Ui::button(QStringLiteral("Open this lab on the web"), QStringLiteral("Ghost"));
    openLab->setIcon(IconFactory::icon(AppIcon::External, 15));
    header->actions()->addWidget(openLab);
    auto* refreshButton = Ui::button(QStringLiteral("Refresh"), QStringLiteral("Ghost"));
    refreshButton->setIcon(IconFactory::icon(AppIcon::Sync, 15));
    header->actions()->addWidget(refreshButton);
    layout->addWidget(header);

    m_views->tabs = new QTabWidget();
    layout->addWidget(m_views->tabs, 1);
    buildResearch();
    buildModels();
    buildData();
    buildRisk();
    buildMarket();

    QPointer<LabsPage> self(this);
    for (int index = 0; index < TabCount; ++index) {
        LabTab* tab = m_views->tab.at(index);
        tab->reload = [self, index]() {
            if (self)
                self->loadTab(index);
        };
        tab->signIn = [self]() {
            if (self)
                emit self->loginRequested();
        };
        tab->open = [self](const QUrl& url) {
            if (self)
                self->openWeb(url);
        };
    }
    connect(m_views->tabs, &QTabWidget::currentChanged, this, [this](int index) {
        if (index >= 0 && index < TabCount && m_views->tab.at(index)->stale)
            loadTab(index);
    });
    connect(refreshButton, &QPushButton::clicked, this, &LabsPage::refresh);
    connect(openLab, &QPushButton::clicked, this, [this]() {
        const int index = m_views->tabs->currentIndex();
        if (index >= 0 && index < TabCount)
            openWeb(m_views->tab.at(index)->topUrl);
    });
    updateTopUrls();
}

LabsPage::~LabsPage() = default;

QString LabsPage::serverUrl() const
{
    return m_context.settings ? m_context.settings->serverUrl() : QString();
}

void LabsPage::updateTopUrls()
{
    // The server address can change in Settings; the web links follow it.
    const QString server = serverUrl();
    m_views->tab[ResearchTab]->topUrl = webUrl(server, WebTarget::ResearchHome);
    m_views->tab[ModelsTab]->topUrl = webUrl(server, WebTarget::ModelRegistry);
    m_views->tab[DataTab]->topUrl = webUrl(server, WebTarget::DataLab);
    m_views->tab[RiskTab]->topUrl = webUrl(server, WebTarget::RiskLab);
    m_views->tab[MarketTab]->topUrl = webUrl(server, WebTarget::MarketLab);
}

void LabsPage::refresh()
{
    for (LabTab* tab : m_views->tab)
        tab->stale = true;
    if (isVisible())
        loadTab(m_views->tabs->currentIndex());
}

void LabsPage::showEvent(QShowEvent* event)
{
    QWidget::showEvent(event);
    const int index = m_views->tabs->currentIndex();
    if (index >= 0 && index < TabCount && m_views->tab.at(index)->stale)
        loadTab(index);
}

void LabsPage::loadTab(int index)
{
    if (!m_context.labs || index < 0 || index >= TabCount)
        return;
    updateTopUrls();
    LabTab* tab = m_views->tab.at(index);
    tab->stale = false;
    ++tab->generation;
    tab->loading();
    switch (index) {
    case ResearchTab: loadExperiments(); break;
    case ModelsTab: loadModels(); break;
    case DataTab: loadDatasets(); break;
    case RiskTab: loadRiskReports(); break;
    case MarketTab: loadMarkets(); break;
    default: break;
    }
}

void LabsPage::openWeb(const QUrl& url)
{
    // webUrl() only builds http(s) addresses; this check keeps any other scheme out.
    if (url.isValid() && (url.scheme() == QLatin1String("https") || url.scheme() == QLatin1String("http")))
        QDesktopServices::openUrl(url);
}

// ---------------------------------------------------------------- research

void LabsPage::buildResearch()
{
    Views& v = *m_views;
    auto* tab = new LabTab({QStringLiteral("experiment"), QStringLiteral("experiments"),
                            QStringLiteral("%1. Metrics in this list are full-period figures of each experiment's "
                                           "current run.")
                                .arg(LabelText::SimulatedBacktest),
                            QStringLiteral("All statuses"),
                            {QStringLiteral("#"), QStringLiteral("Experiment"), QStringLiteral("Status"),
                             QStringLiteral("Research risk"), QStringLiteral("Sharpe (full period)"),
                             QStringLiteral("Total return"), QStringLiteral("Runs"), QStringLiteral("Updated")}});
    v.tab[ResearchTab] = tab;
    v.tabs->addTab(tab, IconFactory::icon(AppIcon::Research, 16), QStringLiteral("Research"));

    v.experimentOverview = markdownView();
    tab->sections->addTab(v.experimentOverview, QStringLiteral("Overview"));

    v.runs = sortableTable({QStringLiteral("#"), QStringLiteral("Kind"), QStringLiteral("Status"),
                            QStringLiteral("Research risk"), QStringLiteral("Valid evidence"), QStringLiteral("Sharpe"),
                            QStringLiteral("Configurations"), QStringLiteral("Started"), QStringLiteral("Duration")});
    auto* lower = new QWidget();
    auto* lowerLayout = new QVBoxLayout(lower);
    lowerLayout->setContentsMargins(0, 0, 0, 0);
    v.runView = markdownView();
    lowerLayout->addWidget(v.runView, 3);
    v.trialsBox = new QWidget();
    auto* trialsLayout = new QVBoxLayout(v.trialsBox);
    trialsLayout->setContentsMargins(0, 0, 0, 0);
    trialsLayout->addWidget(Ui::label(QStringLiteral("Trials · metrics are %1").arg(LabelText::StudyInSample.toLower()),
                                      QStringLiteral("h3")));
    v.trials = sortableTable({QStringLiteral("Trial"), QStringLiteral("Status"), QStringLiteral("Objective"),
                              QStringLiteral("Parameters"), QStringLiteral("Sharpe"), QStringLiteral("Total return"),
                              QStringLiteral("Max drawdown"), QStringLiteral("Feasible")});
    trialsLayout->addWidget(v.trials);
    v.trialsBox->hide();
    lowerLayout->addWidget(v.trialsBox, 2);
    tab->sections->addTab(splitSection(v.runs, lower, 1, 3), QStringLiteral("Runs and studies"));

    connect(v.runs, &QTableWidget::itemSelectionChanged, this, [this]() {
        const QString id = selectedId(m_views->runs);
        if (id.isEmpty() || id == m_views->run)
            return;
        for (const RunSummary& run : m_views->experiment.runs) {
            if (run.id == id) {
                showRun(run.id, run.kind);
                return;
            }
        }
    });
    QPointer<LabsPage> self(this);
    tab->select = [self](const QString& id) {
        if (self)
            self->showExperiment(id);
    };
}

void LabsPage::loadExperiments()
{
    LabTab* tab = m_views->tab[ResearchTab];
    const int generation = tab->generation;
    QPointer<LabsPage> self(this);
    m_context.labs->experiments([self, tab, generation](const QVector<ExperimentSummary>& list, const LabStatus& status) {
        if (!self || tab->generation != generation)
            return;
        if (list.isEmpty()) {
            tab->showListFailure(status);
            return;
        }
        QVector<QVector<Cell>> rows;
        QStringList ids;
        QStringList statuses;
        for (const ExperimentSummary& experiment : list) {
            const std::optional<double> sharpe = metricValue(experiment.metrics, QStringLiteral("sharpe"));
            const std::optional<double> total = metricValue(experiment.metrics, QStringLiteral("total_return"));
            rows.append({countCell(experiment.number), textCell(experiment.title, Tone::Neutral, experiment.dataset),
                         statusCell(experiment.status),
                         textCell(experiment.risk.isEmpty() ? QStringLiteral("Not assessed") : humanize(experiment.risk),
                                  statusTone(experiment.risk)),
                         numberCell(sharpe, Format::decimal(sharpe)), numberCell(total, Format::percent(total)),
                         countCell(experiment.runCount), timeCell(experiment.updatedAt)});
            ids.append(experiment.id);
            statuses.append(humanize(experiment.status));
        }
        tab->setRows(rows, ids, statuses);
    });
}

void LabsPage::showExperiment(const QString& id)
{
    LabTab* tab = m_views->tab[ResearchTab];
    tab->showDetailLoading();
    QPointer<LabsPage> self(this);
    m_context.labs->experiment(id, [self, tab, id](const ExperimentDetail& detail, const LabStatus& status) {
        if (!self || tab->selected != id)
            return;
        if (!status.ok()) {
            tab->showDetailFailure(status, [self, id]() {
                if (self)
                    self->showExperiment(id);
            });
            return;
        }
        Views& v = *self->m_views;
        v.experiment = detail;
        v.run.clear();
        v.experimentOverview->setMarkdown(experimentMarkdown(detail));
        QVector<QVector<Cell>> rows;
        QStringList ids;
        for (const RunSummary& run : detail.runs) {
            const std::optional<double> sharpe = metricValue(run.metrics, QStringLiteral("sharpe"));
            rows.append({countCell(run.number), textCell(humanize(run.kind)), statusCell(run.status),
                         textCell(humanize(run.risk), statusTone(run.risk)), textCell(yesNo(run.valid)),
                         numberCell(sharpe, Format::decimal(sharpe)), countCell(run.configurations),
                         timeCell(run.startedAt),
                         numberCell(run.durationMs >= 0 ? std::optional<double>(run.durationMs) : std::nullopt,
                                    Format::duration(run.durationMs))});
            ids.append(run.id);
        }
        fill(v.runs, rows, ids);
        v.trialsBox->hide();
        if (detail.hasCurrent) {
            v.run = detail.current.summary.id;
            selectRowWithId(v.runs, v.run);
            v.runView->setMarkdown(runMarkdown(detail.current));
        } else {
            v.runView->setMarkdown(QStringLiteral("No run has completed yet. Select a run to see its progress."));
        }
        const Badge data = detail.hasCurrent && detail.current.provenance.present
            ? researchDataBadge(detail.current.provenance.dataset)
            : researchDataBadge(detail.specDatasetKind);
        tab->showDetail(QStringLiteral("#%1 %2").arg(detail.summary.number).arg(detail.summary.title),
                        {simulatedBacktestBadge(), data},
                        webUrl(self->serverUrl(), WebTarget::Experiment, detail.summary.id));
    });
}

void LabsPage::showRun(const QString& runId, const QString& kind)
{
    Views& v = *m_views;
    v.run = runId;
    if (kind != QLatin1String("study") && v.experiment.hasCurrent && v.experiment.current.summary.id == runId) {
        v.trialsBox->hide();
        v.runView->setMarkdown(runMarkdown(v.experiment.current));
        return;
    }
    v.runView->setMarkdown(QStringLiteral("Loading run…"));
    QPointer<LabsPage> self(this);
    // The message says what to do; on a 401 the list's own Sign in action follows on reload.
    const auto failed = [self](const LabStatus& status) {
        self->m_views->trialsBox->hide();
        self->m_views->runView->setMarkdown(Markdown::escape(status.message));
    };
    if (kind == QLatin1String("study")) {
        m_context.labs->studyTrials(runId, [self, runId, failed](const StudyTrials& study, const LabStatus& status) {
            if (!self || self->m_views->run != runId)
                return;
            if (!status.ok()) {
                failed(status);
                return;
            }
            Views& views = *self->m_views;
            views.runView->setMarkdown(studyMarkdown(study));
            QVector<QVector<Cell>> rows;
            for (const Trial& trial : study.trials) {
                const QString sharpe = QStringLiteral("sharpe");
                const QString total = QStringLiteral("total_return");
                const QString drawdown = QStringLiteral("max_drawdown");
                rows.append({countCell(trial.number), statusCell(trial.status),
                             numberCell(trial.value, Format::decimal(trial.value, 3)), textCell(trial.params),
                             numberCell(metricValue(trial.metrics, sharpe), Format::metric(trial.metrics, sharpe)),
                             numberCell(metricValue(trial.metrics, total), Format::metric(trial.metrics, total)),
                             numberCell(metricValue(trial.metrics, drawdown), Format::metric(trial.metrics, drawdown)),
                             textCell(trial.feasible ? QStringLiteral("Yes") : QStringLiteral("No"))});
            }
            fill(views.trials, rows);
            views.trialsBox->setVisible(!rows.isEmpty());
        });
        return;
    }
    m_context.labs->run(runId, [self, runId, failed](const RunDetail& run, const LabStatus& status) {
        if (!self || self->m_views->run != runId)
            return;
        if (!status.ok()) {
            failed(status);
            return;
        }
        self->m_views->trialsBox->hide();
        self->m_views->runView->setMarkdown(runMarkdown(run));
    });
}

// ---------------------------------------------------------------- model registry

void LabsPage::buildModels()
{
    Views& v = *m_views;
    auto* tab = new LabTab({QStringLiteral("model"), QStringLiteral("models"), LabelText::ModelNotice,
                            QStringLiteral("All stages"),
                            {QStringLiteral("Model"), QStringLiteral("Versions"), QStringLiteral("Latest"),
                             QStringLiteral("Latest stage"), QStringLiteral("Staging"),
                             QStringLiteral("Production-ready"), QStringLiteral("Data"), QStringLiteral("Created")}});
    v.tab[ModelsTab] = tab;
    v.tabs->addTab(tab, IconFactory::icon(AppIcon::Projects, 16), QStringLiteral("Model registry"));

    v.modelOverview = markdownView();
    tab->sections->addTab(v.modelOverview, QStringLiteral("Overview"));
    v.modelVersions = sortableTable({QStringLiteral("Version"), QStringLiteral("Stage"), QStringLiteral("Selection"),
                                     QStringLiteral("Parameters"), QStringLiteral("In-sample Sharpe"),
                                     QStringLiteral("Out-of-sample Sharpe"), QStringLiteral("Out-of-sample bars"),
                                     QStringLiteral("Approval")});
    v.modelVersion = markdownView();
    tab->sections->addTab(splitSection(v.modelVersions, v.modelVersion, 1, 3), QStringLiteral("Versions"));
    v.modelHistory = sortableTable({QStringLiteral("#"), QStringLiteral("Version"), QStringLiteral("Event"),
                                    QStringLiteral("From"), QStringLiteral("To"), QStringLiteral("By"),
                                    QStringLiteral("Reason"), QStringLiteral("When")});
    tab->sections->addTab(v.modelHistory, QStringLiteral("Stage history"));

    connect(v.modelVersions, &QTableWidget::itemSelectionChanged, this, [this]() {
        const QString id = selectedId(m_views->modelVersions);
        if (!id.isEmpty())
            showModelVersion(id);
    });
    QPointer<LabsPage> self(this);
    tab->select = [self](const QString& id) {
        if (self)
            self->showModel(id);
    };
}

void LabsPage::loadModels()
{
    LabTab* tab = m_views->tab[ModelsTab];
    const int generation = tab->generation;
    QPointer<LabsPage> self(this);
    m_context.labs->models([self, tab, generation](const QVector<ModelSummary>& list, const LabStatus& status) {
        if (!self || tab->generation != generation)
            return;
        if (list.isEmpty()) {
            tab->showListFailure(status);
            return;
        }
        const auto holder = [](int version) {
            return version > 0 ? Cell{QStringLiteral("v%1").arg(version), QVariant(double(version)), true, Tone::Neutral, {}}
                               : Cell{QStringLiteral("—"), QVariant(0.0), true, Tone::Neutral, {}};
        };
        QVector<QVector<Cell>> rows;
        QStringList ids;
        QStringList stages;
        for (const ModelSummary& model : list) {
            const Badge data = modelDataBadge(model.synthetic);
            rows.append({textCell(model.name, Tone::Neutral, model.description), countCell(model.versions),
                         holder(model.latestVersion),
                         textCell(stageLabel(model.latestStage), statusTone(model.latestStage)),
                         holder(model.stagingVersion), holder(model.productionReadyVersion),
                         textCell(data.text, Tone::Neutral, data.detail), timeCell(model.createdAt)});
            ids.append(model.id);
            stages.append(stageLabel(model.latestStage));
        }
        tab->setRows(rows, ids, stages);
    });
}

void LabsPage::showModel(const QString& id)
{
    LabTab* tab = m_views->tab[ModelsTab];
    tab->showDetailLoading();
    QPointer<LabsPage> self(this);
    m_context.labs->model(id, [self, tab, id](const ModelDetail& model, const LabStatus& status) {
        if (!self || tab->selected != id)
            return;
        if (!status.ok()) {
            tab->showDetailFailure(status, [self, id]() {
                if (self)
                    self->showModel(id);
            });
            return;
        }
        Views& v = *self->m_views;
        v.model = model;
        v.modelOverview->setMarkdown(modelMarkdown(model));
        QVector<QVector<Cell>> rows;
        QStringList ids;
        bool synthetic = false;
        const QString sharpe = QStringLiteral("sharpe");
        for (auto it = model.versions.crbegin(); it != model.versions.crend(); ++it) {
            const ModelVersion& version = *it;
            synthetic = synthetic || version.synthetic;
            const std::optional<double> inSample = metricValue(version.inSample, sharpe);
            const std::optional<double> outOfSample = metricValue(version.outOfSample.metrics, sharpe);
            rows.append({countCell(version.version), textCell(stageLabel(version.stage), statusTone(version.stage)),
                         textCell(humanize(version.selection)), textCell(version.parameters),
                         numberCell(inSample, Format::decimal(inSample)),
                         numberCell(outOfSample, Format::decimal(outOfSample)),
                         countCell(version.hasOutOfSample ? version.outOfSample.bars : 0),
                         textCell(version.approvalReady ? QStringLiteral("Ready") : QStringLiteral("Not ready"),
                                  version.approvalReady ? Tone::Positive : Tone::Warning,
                                  version.approvalReasons.join(QStringLiteral("; ")))});
            ids.append(version.id);
        }
        fill(v.modelVersions, rows, ids);
        if (!ids.isEmpty()) {
            selectRowWithId(v.modelVersions, ids.first());
            self->showModelVersion(ids.first());
        } else {
            v.modelVersion->setMarkdown(QStringLiteral("This model has no versions."));
        }
        QVector<QVector<Cell>> history;
        for (const StageEvent& event : model.history) {
            history.append({countCell(event.number), countCell(event.version), textCell(humanize(event.kind)),
                            textCell(stageLabel(event.from)), textCell(stageLabel(event.to)), textCell(event.actor),
                            textCell(event.reason, Tone::Neutral, event.reason), timeCell(event.createdAt)});
        }
        fill(v.modelHistory, history);
        tab->showDetail(model.name, {modelDataBadge(synthetic), simulatedBacktestBadge()},
                        webUrl(self->serverUrl(), WebTarget::Model, model.id));
    });
}

void LabsPage::showModelVersion(const QString& versionId)
{
    for (const ModelVersion& version : m_views->model.versions) {
        if (version.id == versionId) {
            m_views->modelVersion->setMarkdown(modelVersionMarkdown(version));
            return;
        }
    }
}

// ---------------------------------------------------------------- financial data lab

void LabsPage::buildData()
{
    Views& v = *m_views;
    auto* tab = new LabTab({QStringLiteral("dataset"), QStringLiteral("datasets"),
                            QStringLiteral("Every dataset is labelled with its origin: %1 or %2. Neither is "
                                           "verified market history.")
                                .arg(LabelText::Synthetic, LabelText::UserSupplied),
                            QStringLiteral("All kinds"),
                            {QStringLiteral("Dataset"), QStringLiteral("Kind"), QStringLiteral("Origin"),
                             QStringLiteral("Version"), QStringLiteral("Size"), QStringLiteral("Sessions"),
                             QStringLiteral("Quality"), QStringLiteral("Created")}});
    v.tab[DataTab] = tab;
    v.tabs->addTab(tab, IconFactory::icon(AppIcon::Datasets, 16), QStringLiteral("Data lab"));

    v.datasetOverview = markdownView();
    tab->sections->addTab(v.datasetOverview, QStringLiteral("Overview"));
    v.datasetVersions = sortableTable({QStringLiteral("Version"), QStringLiteral("Checksum"), QStringLiteral("Rows"),
                                       QStringLiteral("Size"), QStringLiteral("Sessions"),
                                       QStringLiteral("Lineage steps"), QStringLiteral("Created")});
    v.datasetVersion = markdownView();
    tab->sections->addTab(splitSection(v.datasetVersions, v.datasetVersion, 1, 3),
                          QStringLiteral("Versions and lineage"));
    v.quality = sortableTable({QStringLiteral("Checked"), QStringLiteral("Status"), QStringLiteral("Trigger"),
                               QStringLiteral("Rules"), QStringLiteral("Not passing")});
    v.qualityView = markdownView();
    tab->sections->addTab(splitSection(v.quality, v.qualityView, 1, 3), QStringLiteral("Quality"));
    auto* series = new QWidget();
    auto* seriesLayout = new QVBoxLayout(series);
    seriesLayout->setContentsMargins(0, 6, 0, 0);
    auto* seriesRow = new QHBoxLayout();
    seriesRow->addWidget(Ui::label(QStringLiteral("Security"), QStringLiteral("h3")));
    v.security = new QComboBox();
    v.security->setMinimumWidth(220);
    seriesRow->addWidget(v.security);
    v.seriesNote = Ui::muted(QString());
    v.seriesNote->setWordWrap(true);
    seriesRow->addWidget(v.seriesNote, 1);
    seriesLayout->addLayout(seriesRow);
    v.chart = new PriceChart();
    seriesLayout->addWidget(v.chart, 1);
    tab->sections->addTab(series, QStringLiteral("Security series"));

    connect(v.datasetVersions, &QTableWidget::itemSelectionChanged, this, [this]() {
        const QString id = selectedId(m_views->datasetVersions);
        for (const DatasetVersion& version : m_views->dataset.versions) {
            if (QString::number(version.number) == id)
                m_views->datasetVersion->setMarkdown(datasetVersionMarkdown(version));
        }
    });
    connect(v.quality, &QTableWidget::itemSelectionChanged, this, [this]() {
        const QString id = selectedId(m_views->quality);
        for (const QualityResult& result : m_views->qualityResults) {
            if (result.id == id)
                m_views->qualityView->setMarkdown(qualityMarkdown(result));
        }
    });
    connect(v.security, &QComboBox::currentIndexChanged, this, [this](int index) {
        if (index >= 0)
            showSeries(m_views->security->itemData(index).toString());
    });
    // Each section opens the matching data-lab page on the web.
    connect(tab->sections, &QTabWidget::currentChanged, this, [this](int index) {
        LabTab* dataTab = m_views->tab[DataTab];
        if (!dataTab->selected.isEmpty() && dataTab->webUrl.isValid())
            dataTab->setWeb(webUrl(serverUrl(), dataSectionTarget(index), dataTab->selected));
    });
    QPointer<LabsPage> self(this);
    tab->select = [self](const QString& id) {
        if (self)
            self->showDataset(id);
    };
}

void LabsPage::loadDatasets()
{
    LabTab* tab = m_views->tab[DataTab];
    const int generation = tab->generation;
    QPointer<LabsPage> self(this);
    m_context.labs->datasets([self, tab, generation](const QVector<DatasetSummary>& list, const LabStatus& status) {
        if (!self || tab->generation != generation)
            return;
        if (list.isEmpty()) {
            tab->showListFailure(status);
            return;
        }
        QVector<QVector<Cell>> rows;
        QStringList ids;
        QStringList kinds;
        for (const DatasetSummary& dataset : list) {
            const Badge origin = dataOriginBadge(dataset.data);
            const QString kind = humanize(dataset.kind);
            rows.append({textCell(dataset.name, Tone::Neutral, dataset.source), textCell(kind),
                         textCell(origin.text, Tone::Neutral, origin.detail), countCell(dataset.latestVersion),
                         numberCell(dataset.size >= 0 ? std::optional<double>(dataset.size) : std::nullopt,
                                    Format::bytes(dataset.size)),
                         textCell(dataset.start.isEmpty() ? QString()
                                                          : QStringLiteral("%1 to %2").arg(dataset.start, dataset.end)),
                         statusCell(dataset.quality), timeCell(dataset.createdAt)});
            ids.append(dataset.id);
            kinds.append(kind);
        }
        tab->setRows(rows, ids, kinds);
    });
}

void LabsPage::showDataset(const QString& id)
{
    LabTab* tab = m_views->tab[DataTab];
    tab->showDetailLoading();
    QPointer<LabsPage> self(this);
    m_context.labs->dataset(id, [self, tab, id](const DatasetDetail& dataset, const LabStatus& status) {
        if (!self || tab->selected != id)
            return;
        if (!status.ok()) {
            tab->showDetailFailure(status, [self, id]() {
                if (self)
                    self->showDataset(id);
            });
            return;
        }
        Views& v = *self->m_views;
        v.dataset = dataset;
        v.datasetOverview->setMarkdown(datasetMarkdown(dataset));
        QVector<QVector<Cell>> rows;
        QStringList ids;
        for (auto it = dataset.versions.crbegin(); it != dataset.versions.crend(); ++it) {
            const DatasetVersion& version = *it;
            rows.append({countCell(version.number),
                         textCell(Format::shortHash(version.sha256), Tone::Neutral, version.sha256),
                         numberCell(version.rows >= 0 ? std::optional<double>(version.rows) : std::nullopt,
                                    version.rows >= 0 ? Format::integer(version.rows) : QStringLiteral("—")),
                         numberCell(version.size >= 0 ? std::optional<double>(version.size) : std::nullopt,
                                    Format::bytes(version.size)),
                         textCell(version.start.isEmpty() ? QString()
                                                          : QStringLiteral("%1 to %2").arg(version.start, version.end)),
                         countCell(version.steps.size()), timeCell(version.createdAt)});
            ids.append(QString::number(version.number));
        }
        fill(v.datasetVersions, rows, ids);
        if (!dataset.versions.isEmpty()) {
            selectRowWithId(v.datasetVersions, ids.first());
            v.datasetVersion->setMarkdown(datasetVersionMarkdown(dataset.versions.last()));
        } else {
            v.datasetVersion->setMarkdown(QStringLiteral("This dataset has no versions."));
        }
        fill(v.quality, {});
        v.qualityResults.clear();
        v.qualityView->setMarkdown(QStringLiteral("Loading quality checks…"));
        {
            const QSignalBlocker blocker(v.security);
            v.security->clear();
        }
        v.chart->clear();
        v.seriesNote->setText(QStringLiteral("Loading securities…"));
        tab->showDetail(dataset.summary.name, {dataOriginBadge(dataset.summary.data)},
                        webUrl(self->serverUrl(), dataSectionTarget(tab->sections->currentIndex()), dataset.summary.id));

        self->m_context.labs->datasetQuality(id, [self, tab, id](const QVector<QualityResult>& results,
                                                                 const LabStatus& qualityStatus) {
            if (!self || tab->selected != id)
                return;
            Views& views = *self->m_views;
            views.qualityResults = results;
            if (results.isEmpty()) {
                views.qualityView->setMarkdown(qualityStatus.ok() ? QStringLiteral("No quality checks have run.")
                                                                  : Markdown::escape(qualityStatus.message));
                return;
            }
            QVector<QVector<Cell>> qualityRows;
            QStringList qualityIds;
            for (const QualityResult& result : results) {
                int failing = 0;
                for (const QualityRule& rule : result.rules)
                    failing += rule.status == QLatin1String("pass") ? 0 : 1;
                qualityRows.append({timeCell(result.createdAt), statusCell(result.status),
                                    textCell(humanize(result.trigger)), countCell(result.rules.size()),
                                    countCell(failing)});
                qualityIds.append(result.id);
            }
            fill(views.quality, qualityRows, qualityIds);
            selectRowWithId(views.quality, qualityIds.first());
            views.qualityView->setMarkdown(qualityMarkdown(results.first()));
        });

        self->m_context.labs->securities(id, [self, tab, id](const QVector<Security>& securities,
                                                             const LabStatus& securitiesStatus) {
            if (!self || tab->selected != id)
                return;
            Views& views = *self->m_views;
            if (securities.isEmpty()) {
                // Only security stores have securities; other datasets answer with an error or nothing.
                views.seriesNote->setText(securitiesStatus.state == LoadState::SignIn
                                              ? securitiesStatus.message
                                              : QStringLiteral("This dataset has no security series to chart."));
                return;
            }
            {
                const QSignalBlocker blocker(views.security);
                for (const Security& security : securities) {
                    const QString label = security.ticker.isEmpty()
                        ? security.id
                        : QStringLiteral("%1 · %2").arg(security.ticker, security.name);
                    views.security->addItem(label, security.id);
                }
                views.security->setCurrentIndex(0);
            }
            self->showSeries(securities.first().id);
        });
    });
}

void LabsPage::showSeries(const QString& securityId)
{
    LabTab* tab = m_views->tab[DataTab];
    const QString datasetId = tab->selected;
    if (datasetId.isEmpty() || securityId.isEmpty())
        return;
    m_views->seriesNote->setText(QStringLiteral("Loading bars…"));
    QPointer<LabsPage> self(this);
    m_context.labs->series(datasetId, securityId, [self, tab, datasetId, securityId](const SecuritySeries& series,
                                                                                     const LabStatus& status) {
        if (!self || tab->selected != datasetId || self->m_views->security->currentData().toString() != securityId)
            return;
        Views& v = *self->m_views;
        if (!status.ok() || series.bars.isEmpty()) {
            v.chart->clear();
            v.seriesNote->setText(status.ok() ? QStringLiteral("No bars for this security.") : status.message);
            return;
        }
        QVector<ChartCandle> candles;
        candles.reserve(series.bars.size());
        for (const SeriesBar& bar : series.bars)
            candles.append({bar.time, bar.open, bar.high, bar.low, bar.close, bar.volume});
        v.chart->setSeries(candles);
        const Badge origin = dataOriginBadge(series.data);
        v.chart->setTitle(v.security->currentText(),
                          QStringLiteral("%1 · %2 view · %3 bars").arg(origin.text, series.view).arg(series.bars.size()));
        v.seriesNote->setText(QStringLiteral("%1. Daily bars as stored, without adjustment.").arg(origin.text));
    });
}

// ---------------------------------------------------------------- risk lab

void LabsPage::buildRisk()
{
    Views& v = *m_views;
    auto* tab = new LabTab({QStringLiteral("risk report"), QStringLiteral("risk reports"),
                            QStringLiteral("%1. %2").arg(LabelText::SimulatedHypothetical, LabelText::RiskDisclaimer),
                            QString(),
                            {QStringLiteral("Created"), QStringLiteral("Portfolio"),
                             QStringLiteral("Historical VaR 95%"), QStringLiteral("Historical ES 95%"),
                             QStringLiteral("Monte Carlo VaR 99%"), QStringLiteral("Scenario return"),
                             QStringLiteral("Seed")}});
    v.tab[RiskTab] = tab;
    v.tabs->addTab(tab, IconFactory::icon(AppIcon::Warning, 16), QStringLiteral("Risk"));

    v.riskSummary = markdownView();
    tab->sections->addTab(v.riskSummary, QStringLiteral("Summary"));
    auto* varBox = new QWidget();
    auto* varLayout = new QVBoxLayout(varBox);
    varLayout->setContentsMargins(0, 6, 0, 0);
    auto* varNote = Ui::muted(QStringLiteral("Losses are positive shares of NAV over the report's horizon. %1 "
                                             "figures, computed from the portfolio's stated history.")
                                  .arg(LabelText::SimulatedHypothetical));
    varNote->setWordWrap(true);
    varLayout->addWidget(varNote);
    v.var = sortableTable({QStringLiteral("Method"), QStringLiteral("Confidence"), QStringLiteral("VaR"),
                           QStringLiteral("ES"), QStringLiteral("VaR amount"), QStringLiteral("ES amount"),
                           QStringLiteral("Status")});
    varLayout->addWidget(v.var, 1);
    tab->sections->addTab(varBox, QStringLiteral("VaR and ES"));
    v.scenario = markdownView();
    v.positions = sortableTable({QStringLiteral("Position"), QStringLiteral("Market value"),
                                 QStringLiteral("Shocked return"), QStringLiteral("Profit and loss")});
    tab->sections->addTab(splitSection(v.scenario, v.positions, 3, 2), QStringLiteral("Scenario"));
    v.methodology = markdownView();
    tab->sections->addTab(v.methodology, QStringLiteral("Methodology"));

    QPointer<LabsPage> self(this);
    tab->select = [self](const QString& id) {
        if (self)
            self->showRiskReport(id);
    };
}

void LabsPage::loadRiskReports()
{
    LabTab* tab = m_views->tab[RiskTab];
    const int generation = tab->generation;
    QPointer<LabsPage> self(this);
    // Portfolio names first, so the list can show them; a failure only costs the names.
    m_context.labs->riskPortfolios([self, tab, generation](const QVector<RiskPortfolio>& portfolios, const LabStatus&) {
        if (!self || tab->generation != generation)
            return;
        for (const RiskPortfolio& portfolio : portfolios)
            self->m_views->portfolioNames.insert(portfolio.id, portfolio.name);
        self->m_context.labs->riskReports([self, tab, generation](const QVector<RiskReportSummary>& list,
                                                                  const LabStatus& status) {
            if (!self || tab->generation != generation)
                return;
            if (list.isEmpty()) {
                tab->showListFailure(status);
                return;
            }
            QVector<QVector<Cell>> rows;
            QStringList ids;
            for (const RiskReportSummary& report : list) {
                const std::optional<double> var95 = metricValue(report.headline, QStringLiteral("historical.var.0.95"));
                const std::optional<double> es95 = metricValue(report.headline, QStringLiteral("historical.es.0.95"));
                const std::optional<double> mc99 = metricValue(report.headline, QStringLiteral("monte_carlo.var.0.99"));
                const std::optional<double> scenario =
                    metricValue(report.headline, QStringLiteral("scenario.return_on_nav"));
                const QString name =
                    self->m_views->portfolioNames.value(report.portfolioId, Format::shortHash(report.portfolioId, 8));
                rows.append({timeCell(report.createdAt), textCell(name), numberCell(var95, Format::percent(var95)),
                             numberCell(es95, Format::percent(es95)), numberCell(mc99, Format::percent(mc99)),
                             numberCell(scenario, Format::signedPercent(scenario)),
                             numberCell(report.seed >= 0 ? std::optional<double>(report.seed) : std::nullopt,
                                        report.seed >= 0 ? QString::number(report.seed) : QStringLiteral("—"))});
                ids.append(report.id);
            }
            tab->setRows(rows, ids, {});
        });
    });
}

void LabsPage::showRiskReport(const QString& id)
{
    LabTab* tab = m_views->tab[RiskTab];
    tab->showDetailLoading();
    QPointer<LabsPage> self(this);
    m_context.labs->riskReport(id, [self, tab, id](const RiskReportDetail& report, const LabStatus& status) {
        if (!self || tab->selected != id)
            return;
        if (!status.ok()) {
            tab->showDetailFailure(status, [self, id]() {
                if (self)
                    self->showRiskReport(id);
            });
            return;
        }
        Views& v = *self->m_views;
        v.riskSummary->setMarkdown(riskReportMarkdown(report));
        QVector<QVector<Cell>> rows;
        for (const VarRow& row : report.var) {
            rows.append({textCell(methodLabel(row.method)),
                         numberCell(row.confidence, Format::percent(row.confidence, 0)),
                         numberCell(row.var, Format::percent(row.var)), numberCell(row.es, Format::percent(row.es)),
                         numberCell(row.varAmount, Format::money(row.varAmount, report.baseCurrency)),
                         numberCell(row.esAmount, Format::money(row.esAmount, report.baseCurrency)),
                         statusCell(row.status)});
        }
        fill(v.var, rows);
        v.scenario->setMarkdown(riskScenarioMarkdown(report));
        QVector<QVector<Cell>> positions;
        for (const ScenarioPosition& position : report.scenario.positions) {
            positions.append({textCell(position.id),
                              numberCell(position.marketValue, Format::money(position.marketValue, report.baseCurrency)),
                              numberCell(position.ret, Format::signedPercent(position.ret)),
                              numberCell(position.pnl, Format::money(position.pnl, report.baseCurrency))});
        }
        fill(v.positions, positions);
        v.methodology->setMarkdown(riskMethodologyMarkdown(report));
        const QString name =
            report.portfolioName.isEmpty() ? Format::instant(report.summary.createdAt) : report.portfolioName;
        tab->showDetail(QStringLiteral("Risk report · %1").arg(name),
                        {riskNatureBadge(report.summary.nature, report.summary.disclaimer),
                         dataOriginBadge(report.summary.data)},
                        webUrl(self->serverUrl(), WebTarget::RiskReport, report.summary.id, report.summary.portfolioId));
    });
}

// ---------------------------------------------------------------- market simulator

void LabsPage::buildMarket()
{
    Views& v = *m_views;
    auto* tab = new LabTab({QStringLiteral("market simulation"), QStringLiteral("market simulations"),
                            LabelText::MarketDisclaimer, QStringLiteral("All runs"),
                            {QStringLiteral("Created"), QStringLiteral("Seed"), QStringLiteral("Agents"),
                             QStringLiteral("Events"), QStringLiteral("Trades"), QStringLiteral("Volume"),
                             QStringLiteral("Auctions"), QStringLiteral("Run")}});
    v.tab[MarketTab] = tab;
    v.tabs->addTab(tab, IconFactory::icon(AppIcon::Simulator, 16), QStringLiteral("Market simulations"));

    v.marketSummary = markdownView();
    tab->sections->addTab(v.marketSummary, QStringLiteral("Summary"));
    v.marketAnalytics = markdownView();
    tab->sections->addTab(v.marketAnalytics, QStringLiteral("Analytics"));
    auto* tapeBox = new QWidget();
    auto* tapeLayout = new QVBoxLayout(tapeBox);
    tapeLayout->setContentsMargins(0, 6, 0, 0);
    auto* pager = new QHBoxLayout();
    v.tapeRange = Ui::muted(QString());
    pager->addWidget(v.tapeRange, 1);
    v.tapePrevious = Ui::button(QStringLiteral("Previous"), QStringLiteral("Ghost"));
    v.tapeNext = Ui::button(QStringLiteral("Next"), QStringLiteral("Ghost"));
    pager->addWidget(v.tapePrevious);
    pager->addWidget(v.tapeNext);
    tapeLayout->addLayout(pager);
    v.tape = sortableTable({QStringLiteral("Time"), QStringLiteral("Price"), QStringLiteral("Quantity"),
                            QStringLiteral("Buyer"), QStringLiteral("Seller"), QStringLiteral("Aggressor"),
                            QStringLiteral("Venue")});
    tapeLayout->addWidget(v.tape, 1);
    tab->sections->addTab(tapeBox, QStringLiteral("Trade tape"));

    connect(v.tapePrevious, &QPushButton::clicked, this, [this]() {
        loadTape(qMax<qint64>(0, m_views->tapeOffset - LabsService::TapePageSize));
    });
    connect(v.tapeNext, &QPushButton::clicked, this, [this]() {
        loadTape(m_views->tapeOffset + LabsService::TapePageSize);
    });
    QPointer<LabsPage> self(this);
    tab->select = [self](const QString& id) {
        if (self)
            self->showMarket(id);
    };
}

void LabsPage::loadMarkets()
{
    LabTab* tab = m_views->tab[MarketTab];
    const int generation = tab->generation;
    QPointer<LabsPage> self(this);
    m_context.labs->marketSimulations([self, tab, generation](const QVector<MarketSummary>& list,
                                                              const LabStatus& status) {
        if (!self || tab->generation != generation)
            return;
        if (list.isEmpty()) {
            tab->showListFailure(status);
            return;
        }
        QVector<QVector<Cell>> rows;
        QStringList ids;
        QStringList runs;
        for (const MarketSummary& market : list) {
            const QString run = market.stopped.isEmpty() ? QStringLiteral("Completed") : QStringLiteral("Stopped");
            rows.append({timeCell(market.createdAt),
                         numberCell(market.seed >= 0 ? std::optional<double>(market.seed) : std::nullopt,
                                    market.seed >= 0 ? QString::number(market.seed) : QStringLiteral("—")),
                         countCell(market.agents), countCell(market.events), countCell(market.trades),
                         countCell(market.volume), countCell(market.auctions),
                         textCell(run, market.stopped.isEmpty() ? Tone::Positive : Tone::Warning, market.stopped)});
            ids.append(market.id);
            runs.append(run);
        }
        tab->setRows(rows, ids, runs);
    });
}

void LabsPage::showMarket(const QString& id)
{
    LabTab* tab = m_views->tab[MarketTab];
    tab->showDetailLoading();
    QPointer<LabsPage> self(this);
    m_context.labs->marketSimulation(id, [self, tab, id](const MarketDetail& market, const LabStatus& status) {
        if (!self || tab->selected != id)
            return;
        if (!status.ok()) {
            tab->showDetailFailure(status, [self, id]() {
                if (self)
                    self->showMarket(id);
            });
            return;
        }
        Views& v = *self->m_views;
        v.market = market;
        v.participants.clear();
        for (const MarketAccount& account : market.accounts)
            v.participants.insert(account.participant, account.name);
        v.marketSummary->setMarkdown(marketMarkdown(market));
        v.marketAnalytics->setMarkdown(QStringLiteral("Loading analytics…"));
        fill(v.tape, {});
        tab->showDetail(QStringLiteral("Market simulation · %1").arg(Format::instant(market.summary.createdAt)),
                        {marketBadge(market.summary.label)},
                        webUrl(self->serverUrl(), WebTarget::MarketSimulation, market.summary.id));
        self->m_context.labs->marketAnalytics(id, [self, tab, id](const MarketAnalytics& analytics,
                                                                  const LabStatus& analyticsStatus) {
            if (!self || tab->selected != id)
                return;
            Views& views = *self->m_views;
            views.marketAnalytics->setMarkdown(analyticsStatus.ok()
                                                   ? marketAnalyticsMarkdown(analytics, views.market.priceScale)
                                                   : Markdown::escape(analyticsStatus.message));
        });
        self->loadTape(0);
    });
}

void LabsPage::loadTape(qint64 offset)
{
    LabTab* tab = m_views->tab[MarketTab];
    const QString id = tab->selected;
    if (id.isEmpty())
        return;
    m_views->tapeOffset = offset;
    m_views->tapePrevious->setEnabled(false);
    m_views->tapeNext->setEnabled(false);
    m_views->tapeRange->setText(QStringLiteral("Loading trades…"));
    QPointer<LabsPage> self(this);
    m_context.labs->marketTape(id, offset, LabsService::TapePageSize,
                               [self, tab, id, offset](const TapePage& page, const LabStatus& status) {
        if (!self || tab->selected != id || self->m_views->tapeOffset != offset)
            return;
        Views& v = *self->m_views;
        if (!status.ok()) {
            v.tapeRange->setText(status.message);
            v.tapePrevious->setEnabled(offset > 0);
            return;
        }
        const double scale = v.market.priceScale;
        const auto participant = [&v](int number) {
            return v.participants.value(number, QStringLiteral("#%1").arg(number));
        };
        QVector<QVector<Cell>> rows;
        rows.reserve(page.rows.size());
        for (const TradeRow& trade : page.rows) {
            rows.append({numberCell(double(trade.timeMs), Format::clock(trade.timeMs)),
                         numberCell(trade.price, Format::price(trade.price, scale)), countCell(trade.quantity),
                         textCell(participant(trade.buyer)), textCell(participant(trade.seller)),
                         textCell(aggressorLabel(trade.aggressor)), textCell(humanize(trade.venue))});
        }
        fill(v.tape, rows);
        const qint64 last = offset + page.rows.size();
        v.tapeRange->setText(page.rows.isEmpty()
                                 ? QStringLiteral("No simulated trades.")
                                 : QStringLiteral("Simulated trades %1–%2 of %3")
                                       .arg(Format::integer(offset + 1), Format::integer(last),
                                            Format::integer(page.total)));
        v.tapePrevious->setEnabled(offset > 0);
        v.tapeNext->setEnabled(last < page.total);
    });
}

} // namespace quanta::desktop
