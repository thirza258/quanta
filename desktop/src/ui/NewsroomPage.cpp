#include "ui/NewsroomPage.h"

#include "simulator/SimulatorService.h"
#include "ui/Widgets.h"

#include <QComboBox>
#include <QDateTime>
#include <QFrame>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QJsonObject>
#include <QJsonValue>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPointer>
#include <QPushButton>
#include <QSignalBlocker>
#include <QSplitter>
#include <QTextBrowser>
#include <QVBoxLayout>

namespace quanta::desktop {
namespace {

constexpr auto kAnyValue = "__any__";

// The news route caps a read at 200 items; ask for all of them, because this
// page is the one place a reader goes looking for an older headline.
constexpr int kFeedLimit = 200;

QString text(const QJsonValue& value)
{
    return value.isString() ? value.toString() : QString();
}

QString stamp(const QJsonValue& value)
{
    const qint64 seconds = static_cast<qint64>(value.toDouble());
    if (seconds <= 0)
        return {};
    const QDateTime time = seconds > 1000000000LL
                               ? QDateTime::fromSecsSinceEpoch(seconds)
                               : QDateTime::fromSecsSinceEpoch(seconds * 60);
    return time.toLocalTime().toString(QStringLiteral("d MMM HH:mm"));
}

QString impactLabel(const QString& impact)
{
    if (impact == QLatin1String("high"))
        return QStringLiteral("High impact");
    if (impact == QLatin1String("medium"))
        return QStringLiteral("Medium impact");
    if (impact == QLatin1String("low"))
        return QStringLiteral("Low impact");
    return QStringLiteral("No modelled impact");
}

QString pointsLabel(int points)
{
    if (points == 0)
        return QStringLiteral("0 bp (this item moves no price)");
    return QStringLiteral("%1%2 bp").arg(points > 0 ? QStringLiteral("+") : QString()).arg(points);
}

QColor sentimentColor(const QString& sentiment)
{
    if (sentiment == QLatin1String("positive"))
        return QColor(QStringLiteral("#22a06b"));
    if (sentiment == QLatin1String("negative"))
        return QColor(QStringLiteral("#c05667"));
    return QColor(QStringLiteral("#8a8f98"));
}

/// Every string here may have come from a model, so it is escaped before it
/// reaches a rich-text widget. Nothing generated is ever interpreted as markup.
QString escaped(const QString& value)
{
    return value.toHtmlEscaped();
}

void addFilterValues(QComboBox* box, const QString& anyLabel, QStringList values)
{
    values.removeDuplicates();
    values.sort(Qt::CaseInsensitive);
    const QString previous = box->currentData().toString();
    box->clear();
    box->addItem(anyLabel, QString::fromLatin1(kAnyValue));
    for (const QString& value : values) {
        if (value.isEmpty())
            continue;
        box->addItem(value, value);
    }
    const int index = box->findData(previous);
    box->setCurrentIndex(index >= 0 ? index : 0);
}

bool filterMatches(const QComboBox* box, const QString& value)
{
    const QString wanted = box->currentData().toString();
    return wanted.isEmpty() || wanted == QLatin1String(kAnyValue) || wanted == value;
}

} // namespace

NewsroomPage::NewsroomPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(24, 20, 24, 20);
    layout->setSpacing(12);

    layout->addWidget(Ui::heading(QStringLiteral("Newsroom")));
    layout->addWidget(Ui::muted(QStringLiteral(
        "The headlines this run has released, newest first, up to the most recent 200. "
        "Companies, wires and figures are simulated. The engine decided each item's market "
        "effect before it was printed; nothing written here changes it.")));

    m_notice = Ui::muted(QString());
    m_notice->setWordWrap(true);
    m_notice->hide();
    layout->addWidget(m_notice);

    layout->addWidget(buildFilters());

    auto* splitter = new QSplitter(Qt::Horizontal);
    splitter->setChildrenCollapsible(false);

    auto* left = new QWidget;
    auto* leftLayout = new QVBoxLayout(left);
    leftLayout->setContentsMargins(0, 0, 0, 0);
    leftLayout->setSpacing(6);
    m_count = Ui::muted(QStringLiteral("No headlines yet."));
    leftLayout->addWidget(m_count);
    m_list = new QListWidget;
    m_list->setObjectName(QStringLiteral("NewsList"));
    m_list->setAlternatingRowColors(true);
    leftLayout->addWidget(m_list, 1);
    splitter->addWidget(left);

    splitter->addWidget(buildReader());
    splitter->addWidget(buildInspector());
    splitter->setStretchFactor(0, 3);
    splitter->setStretchFactor(1, 5);
    splitter->setStretchFactor(2, 3);
    layout->addWidget(splitter, 1);

    connect(m_list, &QListWidget::currentItemChanged, this, [this](QListWidgetItem* current) {
        if (m_rebuilding)
            return;
        m_selectedId = current ? current->data(Qt::UserRole).toString() : QString();
        showSelected();
    });

    if (m_context.simulator) {
        // The desk's own news read tells us the clock moved; this page then
        // takes its own, so neither view can filter the other's feed. A page
        // nobody is looking at asks for nothing: navigation calls refresh()
        // when it is shown.
        auto onTick = [this]() {
            if (isVisible())
                reload();
        };
        connect(m_context.simulator, &SimulatorService::newsChanged, this, onTick);
        connect(m_context.simulator, &SimulatorService::runChanged, this, onTick);
    }
    if (m_context.ai) {
        connect(m_context.ai, &ai::AiService::statusChanged, this,
                &NewsroomPage::updateExpandButton);
    }
    updateExpandButton();
}

QWidget* NewsroomPage::buildFilters()
{
    auto* bar = new QWidget;
    auto* layout = new QHBoxLayout(bar);
    layout->setContentsMargins(0, 0, 0, 0);
    layout->setSpacing(8);

    m_symbol = new QComboBox;
    m_symbol->setMinimumWidth(130);
    m_sector = new QComboBox;
    m_sector->setMinimumWidth(140);
    m_sentiment = new QComboBox;
    m_impact = new QComboBox;
    m_source = new QComboBox;
    m_source->setMinimumWidth(150);
    m_search = new QLineEdit;
    m_search->setPlaceholderText(QStringLiteral("Search headlines"));
    m_search->setClearButtonEnabled(true);

    m_sentiment->addItem(QStringLiteral("Any tone"), QString::fromLatin1(kAnyValue));
    m_sentiment->addItem(QStringLiteral("Positive"), QStringLiteral("positive"));
    m_sentiment->addItem(QStringLiteral("Negative"), QStringLiteral("negative"));
    m_sentiment->addItem(QStringLiteral("Neutral"), QStringLiteral("neutral"));

    m_impact->addItem(QStringLiteral("Any impact"), QString::fromLatin1(kAnyValue));
    m_impact->addItem(QStringLiteral("High"), QStringLiteral("high"));
    m_impact->addItem(QStringLiteral("Medium"), QStringLiteral("medium"));
    m_impact->addItem(QStringLiteral("Low"), QStringLiteral("low"));
    m_impact->addItem(QStringLiteral("None"), QStringLiteral("none"));

    layout->addWidget(m_symbol);
    layout->addWidget(m_sector);
    layout->addWidget(m_sentiment);
    layout->addWidget(m_impact);
    layout->addWidget(m_source);
    layout->addWidget(m_search, 1);

    auto* refreshButton = Ui::button(QStringLiteral("Refresh"), QStringLiteral("ghost"));
    connect(refreshButton, &QPushButton::clicked, this, &NewsroomPage::reload);
    layout->addWidget(refreshButton);

    // The symbol filter is the one the server applies, because a company's feed
    // includes the sector and macro items that move it. The rest are local.
    connect(m_symbol, &QComboBox::currentIndexChanged, this, [this]() {
        if (m_rebuilding)
            return;
        reload();
    });
    for (QComboBox* box : {m_sector, m_sentiment, m_impact, m_source}) {
        connect(box, &QComboBox::currentIndexChanged, this, [this]() {
            if (!m_rebuilding)
                rebuildList();
        });
    }
    connect(m_search, &QLineEdit::textChanged, this, [this]() {
        if (!m_rebuilding)
            rebuildList();
    });
    return bar;
}

QWidget* NewsroomPage::buildReader()
{
    auto* reader = new QWidget;
    auto* layout = new QVBoxLayout(reader);
    layout->setContentsMargins(12, 0, 12, 0);
    layout->setSpacing(8);

    m_headline = Ui::label(QStringLiteral("Select a headline"), QStringLiteral("h3"));
    m_headline->setWordWrap(true);
    layout->addWidget(m_headline);

    m_meta = Ui::muted(QString());
    m_meta->setWordWrap(true);
    layout->addWidget(m_meta);

    m_origin = Ui::badge(QStringLiteral("No article open"), true);
    m_origin->setWordWrap(true);
    layout->addWidget(m_origin);

    m_article = new QTextBrowser;
    m_article->setOpenExternalLinks(false);
    m_article->setOpenLinks(false);
    layout->addWidget(m_article, 1);

    m_expand = Ui::button(QStringLiteral("Write the full article"));
    connect(m_expand, &QPushButton::clicked, this, &NewsroomPage::expandSelected);
    layout->addWidget(m_expand);
    return reader;
}

QWidget* NewsroomPage::buildInspector()
{
    auto* panel = new QWidget;
    auto* layout = new QVBoxLayout(panel);
    layout->setContentsMargins(0, 0, 0, 0);
    layout->setSpacing(8);

    auto* box = new QGroupBox(QStringLiteral("Event inspector"));
    auto* boxLayout = new QVBoxLayout(box);
    m_inspector = new QLabel(QStringLiteral("Nothing selected."));
    m_inspector->setTextFormat(Qt::RichText);
    m_inspector->setWordWrap(true);
    m_inspector->setTextInteractionFlags(Qt::TextSelectableByMouse);
    m_inspector->setAlignment(Qt::AlignTop);
    boxLayout->addWidget(m_inspector);
    layout->addWidget(box);

    auto* relatedBox = new QGroupBox(QStringLiteral("Related events"));
    auto* relatedLayout = new QVBoxLayout(relatedBox);
    m_related = new QListWidget;
    relatedLayout->addWidget(m_related);
    layout->addWidget(relatedBox, 1);

    connect(m_related, &QListWidget::itemActivated, this, [this](QListWidgetItem* item) {
        if (!item)
            return;
        const QString id = item->data(Qt::UserRole).toString();
        for (int row = 0; row < m_list->count(); ++row) {
            if (m_list->item(row)->data(Qt::UserRole).toString() == id) {
                m_list->setCurrentRow(row);
                return;
            }
        }
    });
    return panel;
}

void NewsroomPage::refresh()
{
    reload();
}

void NewsroomPage::reload()
{
    if (!m_context.simulator || !m_context.simulator->hasRun())
        return;
    if (m_loading) {
        // A tick that lands mid-read is not dropped: the read is repeated once
        // the one in flight returns, so the page cannot sit a bar behind.
        m_pending = true;
        return;
    }
    m_pending = false;
    const QString chosen = m_symbol->currentData().toString();
    const QString symbol = chosen == QLatin1String(kAnyValue) ? QString() : chosen;
    m_loading = true;
    const QPointer<NewsroomPage> guard(this);
    m_context.simulator->fetchNewsFeed(
        symbol, kFeedLimit, [guard](bool ok, const QJsonObject& feed, const QString& error) {
            if (!guard)
                return;
            guard->m_loading = false;
            if (!ok) {
                guard->m_notice->setText(error);
                guard->m_notice->setVisible(!error.isEmpty());
            } else {
                guard->m_feed = feed;
                guard->rebuildList();
            }
            if (guard->m_pending)
                guard->reload();
        });
}

QJsonArray NewsroomPage::feedItems() const
{
    return m_feed.value(QStringLiteral("items")).toArray();
}

ai::Narrative NewsroomPage::narrativeFor(const ai::NewsEvent& event) const
{
    const auto found = m_narratives.constFind(event.id);
    if (found != m_narratives.constEnd())
        return *found;
    return ai::AiService::deterministic(event);
}

ai::UniverseFacts NewsroomPage::universeFacts() const
{
    ai::UniverseFacts facts;
    if (m_context.simulator) {
        const QStringList symbols = m_context.simulator->symbols();
        for (const QString& symbol : symbols)
            facts.symbols.insert(symbol);
    }
    const QJsonArray items = feedItems();
    for (const QJsonValue& value : items) {
        const QJsonObject item = value.toObject();
        const QString symbol = text(item.value(QStringLiteral("symbol")));
        const QString sector = text(item.value(QStringLiteral("sector")));
        const QString source = text(item.value(QStringLiteral("source")));
        if (!symbol.isEmpty())
            facts.symbols.insert(symbol);
        if (!sector.isEmpty())
            facts.sectors.insert(sector);
        if (!source.isEmpty())
            facts.sources.insert(source);
    }
    return facts;
}

bool NewsroomPage::matchesFilters(const ai::NewsEvent& event) const
{
    if (!filterMatches(m_sector, event.sector))
        return false;
    if (!filterMatches(m_sentiment, event.sentiment))
        return false;
    if (!filterMatches(m_impact, event.impact))
        return false;
    if (!filterMatches(m_source, event.source))
        return false;
    const QString needle = m_search->text().trimmed();
    if (needle.isEmpty())
        return true;
    return event.headline.contains(needle, Qt::CaseInsensitive)
           || event.summary.contains(needle, Qt::CaseInsensitive)
           || event.symbol.contains(needle, Qt::CaseInsensitive);
}

bool NewsroomPage::findEvent(const QString& id, ai::NewsEvent* out) const
{
    if (id.isEmpty())
        return false;
    const QJsonArray items = feedItems();
    for (const QJsonValue& value : items) {
        const QJsonObject item = value.toObject();
        if (text(item.value(QStringLiteral("id"))) != id)
            continue;
        if (out)
            *out = ai::NewsEvent::fromJson(item);
        return true;
    }
    return false;
}

void NewsroomPage::rebuildFilterOptions()
{
    QStringList symbols;
    if (m_context.simulator)
        symbols = m_context.simulator->symbols();
    QStringList sectors;
    QStringList sources;
    const QJsonArray items = feedItems();
    for (const QJsonValue& value : items) {
        const QJsonObject item = value.toObject();
        sectors.append(text(item.value(QStringLiteral("sector"))));
        sources.append(text(item.value(QStringLiteral("source"))));
    }
    addFilterValues(m_symbol, QStringLiteral("Whole market"), symbols);
    addFilterValues(m_sector, QStringLiteral("Any sector"), sectors);
    addFilterValues(m_source, QStringLiteral("Any source"), sources);
}

void NewsroomPage::rebuildList()
{
    m_rebuilding = true;
    rebuildFilterOptions();

    const QString notice = text(m_feed.value(QStringLiteral("notice")));
    m_notice->setText(notice);
    m_notice->setVisible(!notice.isEmpty());

    const QJsonArray items = feedItems();
    m_list->clear();
    int shown = 0;
    int selectedRow = -1;
    for (const QJsonValue& value : items) {
        const ai::NewsEvent event = ai::NewsEvent::fromJson(value.toObject());
        if (!matchesFilters(event))
            continue;
        const QString when = stamp(value.toObject().value(QStringLiteral("time")));
        const QString tag = event.symbol.isEmpty()
                                ? (event.scope.isEmpty() ? QStringLiteral("market") : event.scope)
                                : event.symbol;
        auto* item = new QListWidgetItem(QStringLiteral("%1  ·  %2  ·  %3\n%4")
                                             .arg(when, tag, impactLabel(event.impact),
                                                  event.headline));
        item->setData(Qt::UserRole, event.id);
        item->setForeground(sentimentColor(event.sentiment));
        item->setSizeHint(QSize(0, 52));
        m_list->addItem(item);
        if (event.id == m_selectedId)
            selectedRow = shown;
        ++shown;
    }
    m_count->setText(shown == items.size()
                         ? QStringLiteral("%1 headlines").arg(shown)
                         : QStringLiteral("%1 of %2 headlines").arg(shown).arg(items.size()));
    if (selectedRow >= 0) {
        // Same item, same article. Re-rendering here would discard an expansion
        // that has been paid for, or one still arriving.
        const QSignalBlocker blocker(m_list);
        m_list->setCurrentRow(selectedRow);
        m_rebuilding = false;
        updateExpandButton();
        return;
    }
    m_rebuilding = false;
    if (m_list->count() > 0) {
        m_list->setCurrentRow(0);
    } else {
        m_selectedId.clear();
        showSelected();
    }
}

void NewsroomPage::showSelected()
{
    ++m_requestToken; // Any reply still in flight is for an item nobody is reading.
    m_expanding = false;
    ai::NewsEvent event;
    // Falls through to the empty state below when the selection no longer exists.
    if (!findEvent(m_selectedId, &event)) {
        m_headline->setText(QStringLiteral("Select a headline"));
        m_meta->clear();
        m_origin->setText(QStringLiteral("No article open"));
        m_article->clear();
        m_inspector->setText(QStringLiteral("Nothing selected."));
        m_related->clear();
        updateExpandButton();
        return;
    }
    const ai::Narrative narrative = narrativeFor(event);
    renderArticle(event, narrative);
    renderInspector(event, narrative);
    renderRelated(event);
    updateExpandButton();
}

void NewsroomPage::expandSelected()
{
    ai::NewsEvent event;
    if (!m_context.ai || !m_context.simulator || !findEvent(m_selectedId, &event))
        return;
    const QString runId =
        m_context.simulator->run().value(QStringLiteral("id")).toString();
    const int token = ++m_requestToken;
    const QString eventId = event.id;
    m_expanding = true;
    m_expand->setEnabled(false);
    m_expand->setText(QStringLiteral("Writing…"));
    const QPointer<NewsroomPage> guard(this);
    m_context.ai->narrate(runId, event, universeFacts(),
                          [guard, token, eventId](const ai::Narrative& narrative) {
                              if (!guard || token != guard->m_requestToken)
                                  return;
                              guard->m_expanding = false;
                              ai::NewsEvent current;
                              if (!guard->findEvent(eventId, &current))
                                  return;
                              if (narrative.origin != ai::Origin::Deterministic)
                                  guard->m_narratives.insert(eventId, narrative);
                              guard->renderArticle(current, narrative);
                              guard->renderInspector(current, narrative);
                              guard->updateExpandButton();
                          });
}

void NewsroomPage::renderArticle(const ai::NewsEvent& event, const ai::Narrative& narrative)
{
    m_headline->setText(event.headline);
    QStringList meta;
    if (!event.source.isEmpty())
        meta << event.source;
    if (!event.symbol.isEmpty())
        meta << event.symbol;
    if (!event.sector.isEmpty())
        meta << event.sector;
    if (!event.category.isEmpty())
        meta << event.category;
    meta << impactLabel(event.impact);
    m_meta->setText(meta.join(QStringLiteral(" · ")));

    switch (narrative.origin) {
    case ai::Origin::Deterministic:
        m_origin->setText(QStringLiteral("Simulation text · written by the engine, not by a model"));
        break;
    case ai::Origin::Model:
        m_origin->setText(QStringLiteral("Generated by %1 · %2 · prompt %3")
                              .arg(narrative.provenance.provider, narrative.provenance.model,
                                   narrative.provenance.promptVersion));
        break;
    case ai::Origin::Cache:
        m_origin->setText(QStringLiteral("Generated earlier by %1 · %2 · prompt %3 · reused from "
                                         "this machine's cache")
                              .arg(narrative.provenance.provider, narrative.provenance.model,
                                   narrative.provenance.promptVersion));
        break;
    }

    QString html;
    html += QStringLiteral("<p>%1</p>").arg(escaped(narrative.article));
    if (!narrative.keyPoints.isEmpty()) {
        html += QStringLiteral("<p><b>Key points</b></p><ul>");
        for (const QString& point : narrative.keyPoints)
            html += QStringLiteral("<li>%1</li>").arg(escaped(point));
        html += QStringLiteral("</ul>");
    }
    if (!narrative.whatToWatch.isEmpty()) {
        html += QStringLiteral("<p><b>What to watch</b><br>%1</p>")
                    .arg(escaped(narrative.whatToWatch));
    }
    if (narrative.origin != ai::Origin::Deterministic) {
        html += QStringLiteral(
            "<p><i>This article was written by a language model from the event above. The event, "
            "its sentiment, its impact and its effect on prices were all decided by the "
            "simulation before any text was generated.</i></p>");
    }
    if (!narrative.fallbackReason.isEmpty()) {
        html += QStringLiteral("<p><i>The model's reply was not used: %1 The engine's own "
                               "summary is shown instead.</i></p>")
                    .arg(escaped(narrative.fallbackReason));
    }
    m_article->setHtml(html);
}

void NewsroomPage::renderInspector(const ai::NewsEvent& event, const ai::Narrative& narrative)
{
    auto row = [](const QString& label, const QString& value) {
        return QStringLiteral("<tr><td style='padding-right:10px'><b>%1</b></td><td>%2</td></tr>")
            .arg(escaped(label), escaped(value.isEmpty() ? QStringLiteral("—") : value));
    };
    QString html = QStringLiteral("<table cellspacing='0' cellpadding='2'>");
    html += row(QStringLiteral("Event id"), event.id);
    html += row(QStringLiteral("Bar"), QString::number(event.index));
    html += row(QStringLiteral("Scope"), event.scope);
    html += row(QStringLiteral("Symbol"), event.symbol);
    html += row(QStringLiteral("Sector"), event.sector);
    html += row(QStringLiteral("Category"), event.category);
    html += row(QStringLiteral("Source"), event.source);
    html += row(QStringLiteral("Information quality"), ai::qualityForSource(event));
    html += row(QStringLiteral("Sentiment"), event.sentiment);
    html += row(QStringLiteral("Impact"), impactLabel(event.impact));
    html += row(QStringLiteral("Modelled move"), pointsLabel(event.points));
    switch (narrative.origin) {
    case ai::Origin::Deterministic:
        html += row(QStringLiteral("Article origin"), QStringLiteral("Simulation engine"));
        break;
    case ai::Origin::Model:
    case ai::Origin::Cache:
        html += row(QStringLiteral("Article origin"),
                    narrative.origin == ai::Origin::Cache ? QStringLiteral("Model (cached)")
                                                          : QStringLiteral("Model"));
        html += row(QStringLiteral("Provider"), narrative.provenance.provider);
        html += row(QStringLiteral("Model"), narrative.provenance.model);
        html += row(QStringLiteral("Prompt version"), narrative.provenance.promptVersion);
        html += row(QStringLiteral("Input hash"), narrative.provenance.inputHash.left(16));
        html += row(QStringLiteral("Generated"), narrative.provenance.generatedAt);
        break;
    }
    html += QStringLiteral("</table>");
    m_inspector->setText(html);
}

void NewsroomPage::renderRelated(const ai::NewsEvent& event)
{
    m_related->clear();
    const QJsonArray items = feedItems();
    int added = 0;
    for (const QJsonValue& value : items) {
        const QJsonObject object = value.toObject();
        const ai::NewsEvent other = ai::NewsEvent::fromJson(object);
        if (other.id == event.id)
            continue;
        const bool sameName = !event.symbol.isEmpty() && other.symbol == event.symbol;
        const bool nearbySector = !event.sector.isEmpty() && other.sector == event.sector
                                  && qAbs(other.index - event.index) <= 12;
        if (!sameName && !nearbySector)
            continue;
        auto* item = new QListWidgetItem(QStringLiteral("%1  ·  %2")
                                             .arg(stamp(object.value(QStringLiteral("time"))),
                                                  other.headline));
        item->setData(Qt::UserRole, other.id);
        item->setForeground(sentimentColor(other.sentiment));
        m_related->addItem(item);
        if (++added >= 8)
            break;
    }
    if (added == 0) {
        auto* item = new QListWidgetItem(QStringLiteral("No other item touches this company."));
        item->setFlags(Qt::NoItemFlags);
        m_related->addItem(item);
    }
}

void NewsroomPage::updateExpandButton()
{
    if (!m_expand)
        return;
    if (m_expanding) {
        // A request is out. Leave the button as it is rather than offering to
        // send a second one for the same item.
        m_expand->setEnabled(false);
        return;
    }
    m_expand->setText(QStringLiteral("Write the full article"));
    if (m_selectedId.isEmpty()) {
        m_expand->setEnabled(false);
        m_expand->setToolTip(QStringLiteral("Select a headline first."));
        return;
    }
    if (!m_context.ai || !m_context.ai->enabled()) {
        m_expand->setEnabled(false);
        m_expand->setToolTip(QStringLiteral(
            "Article generation is off. Turn it on in the AI control centre."));
        return;
    }
    if (m_narratives.contains(m_selectedId)) {
        m_expand->setText(QStringLiteral("Article written"));
        m_expand->setEnabled(false);
        m_expand->setToolTip(QStringLiteral("This item has already been expanded."));
        return;
    }
    const QString block = m_context.ai->budgetBlock();
    m_expand->setEnabled(block.isEmpty());
    m_expand->setToolTip(block.isEmpty()
                             ? QStringLiteral("Ask the configured model to expand this item.")
                             : block);
}

} // namespace quanta::desktop
