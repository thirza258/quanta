#include "ui/Widgets.h"

#include "ui/Theme.h"

#include <QApplication>
#include <QDateTime>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLocale>
#include <QPalette>
#include <QStyle>
#include <QVBoxLayout>

namespace quanta::desktop {

Card::Card(QWidget* parent, const QString& heading)
    : QFrame(parent)
{
    setProperty("role", QStringLiteral("card"));
    m_layout = new QVBoxLayout(this);
    m_layout->setContentsMargins(16, 14, 16, 14);
    m_layout->setSpacing(10);
    if (!heading.isEmpty()) {
        m_heading = Ui::label(heading, QStringLiteral("h3"));
        m_layout->addWidget(m_heading);
    }
}

QVBoxLayout* Card::body() const
{
    return m_layout;
}

void Card::setHeading(const QString& heading)
{
    if (!m_heading) {
        m_heading = Ui::label(heading, QStringLiteral("h3"));
        m_layout->insertWidget(0, m_heading);
    } else {
        m_heading->setText(heading);
    }
}

PageHeader::PageHeader(QWidget* parent)
    : QWidget(parent)
{
    auto* layout = new QHBoxLayout(this);
    layout->setContentsMargins(0, 0, 0, 0);
    layout->setSpacing(12);
    auto* text = new QVBoxLayout();
    text->setSpacing(2);
    m_title = Ui::label(QString(), QStringLiteral("h1"));
    m_subtitle = Ui::label(QString(), QStringLiteral("muted"));
    m_subtitle->setWordWrap(true);
    text->addWidget(m_title);
    text->addWidget(m_subtitle);
    layout->addLayout(text, 1);
    m_actions = new QHBoxLayout();
    m_actions->setSpacing(8);
    layout->addLayout(m_actions);
}

void PageHeader::setTitle(const QString& title) { m_title->setText(title); }
void PageHeader::setSubtitle(const QString& subtitle) { m_subtitle->setText(subtitle); }
QHBoxLayout* PageHeader::actions() const { return m_actions; }

StatTile::StatTile(const QString& label, QWidget* parent)
    : QFrame(parent)
{
    setProperty("role", QStringLiteral("card"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(14, 12, 14, 12);
    layout->setSpacing(4);
    auto* top = new QHBoxLayout();
    top->setSpacing(6);
    top->addWidget(Ui::label(label, QStringLiteral("muted")));
    top->addStretch();
    m_indicator = Ui::badge(QString(), true);
    m_indicator->hide();
    top->addWidget(m_indicator);
    layout->addLayout(top);
    m_value = Ui::label(QString(), QStringLiteral("metric"));
    m_detail = Ui::label(QString(), QStringLiteral("muted"));
    layout->addWidget(m_value);
    layout->addWidget(m_detail);
}

void StatTile::setValue(const QString& value, const QString& detail, const QString& role)
{
    m_value->setText(value);
    if (!role.isEmpty())
        m_value->setProperty("role", role);
    m_value->style()->unpolish(m_value);
    m_value->style()->polish(m_value);
    m_detail->setText(detail);
    m_detail->setVisible(!detail.isEmpty());
}

void StatTile::setIndicator(const QString& text, const QString& role)
{
    m_indicator->setText(text);
    m_indicator->setProperty("role", role);
    m_indicator->style()->unpolish(m_indicator);
    m_indicator->style()->polish(m_indicator);
    m_indicator->setVisible(!text.isEmpty());
}

EmptyState::EmptyState(QWidget* parent)
    : QWidget(parent)
{
    auto* layout = new QVBoxLayout(this);
    layout->setAlignment(Qt::AlignCenter);
    layout->setSpacing(8);
    m_icon = Ui::label(QStringLiteral("◇"), QStringLiteral("h1"));
    m_icon->setAlignment(Qt::AlignCenter);
    m_title = Ui::label(QString(), QStringLiteral("h2"));
    m_title->setAlignment(Qt::AlignCenter);
    m_text = Ui::label(QString(), QStringLiteral("muted"));
    m_text->setAlignment(Qt::AlignCenter);
    m_text->setWordWrap(true);
    m_text->setMaximumWidth(430);
    m_action = Ui::button(QString(), QStringLiteral("Primary"));
    m_action->hide();
    layout->addStretch();
    layout->addWidget(m_icon);
    layout->addWidget(m_title);
    layout->addWidget(m_text, 0, Qt::AlignHCenter);
    layout->addWidget(m_action, 0, Qt::AlignHCenter);
    layout->addStretch();
    connect(m_action, &QPushButton::clicked, this, &EmptyState::actionClicked);
}

void EmptyState::setContent(const QString& title, const QString& text, const QString& action)
{
    m_title->setText(title);
    m_text->setText(text);
    m_action->setText(action);
    m_action->setVisible(!action.isEmpty());
}

void EmptyState::setIcon(const QString& iconText)
{
    m_icon->setText(iconText);
}

namespace Ui {

QLabel* label(const QString& text, const QString& role)
{
    auto* widget = new QLabel(text);
    if (!role.isEmpty())
        widget->setProperty("role", role);
    return widget;
}

QLabel* heading(const QString& text)
{
    return label(text, QStringLiteral("h2"));
}

QLabel* muted(const QString& text)
{
    return label(text, QStringLiteral("muted"));
}

QLabel* badge(const QString& text, bool mutedStyle)
{
    auto* widget = label(text, mutedStyle ? QStringLiteral("badgeMuted") : QStringLiteral("badge"));
    widget->setAlignment(Qt::AlignCenter);
    return widget;
}

QPushButton* button(const QString& text, const QString& kind)
{
    auto* widget = new QPushButton(text);
    if (!kind.isEmpty())
        widget->setObjectName(kind);
    widget->setCursor(Qt::PointingHandCursor);
    return widget;
}

QFrame* separator()
{
    auto* line = new QFrame();
    line->setProperty("role", QStringLiteral("separator"));
    line->setFrameShape(QFrame::NoFrame);
    return line;
}

QTableWidget* table(const QStringList& headers)
{
    auto* view = new QTableWidget(0, headers.size());
    view->setHorizontalHeaderLabels(headers);
    view->verticalHeader()->setVisible(false);
    view->setShowGrid(false);
    view->setAlternatingRowColors(true);
    view->setSelectionBehavior(QAbstractItemView::SelectRows);
    view->setSelectionMode(QAbstractItemView::SingleSelection);
    view->setEditTriggers(QAbstractItemView::NoEditTriggers);
    view->horizontalHeader()->setHighlightSections(false);
    view->horizontalHeader()->setStretchLastSection(true);
    view->verticalHeader()->setDefaultSectionSize(28);
    view->setWordWrap(false);
    return view;
}

QString money(double value)
{
    return QLocale(QLocale::English, QLocale::UnitedStates).toCurrencyString(value, QStringLiteral("$"));
}

QString percent(double value, int decimals)
{
    return QStringLiteral("%1%2%").arg(value >= 0 ? QStringLiteral("+") : QString())
        .arg(value * 100.0, 0, 'f', decimals);
}

QString number(double value, int decimals)
{
    return QLocale(QLocale::English, QLocale::UnitedStates).toString(value, 'f', decimals);
}

QString timeAgo(const QString& iso)
{
    const QDateTime date = QDateTime::fromString(iso, Qt::ISODateWithMs);
    const QDateTime fallback = QDateTime::fromString(iso, Qt::ISODate);
    const QDateTime when = date.isValid() ? date : fallback;
    if (!when.isValid())
        return iso;
    const qint64 seconds = when.secsTo(QDateTime::currentDateTimeUtc());
    if (seconds < 60)
        return QStringLiteral("just now");
    if (seconds < 3600)
        return QStringLiteral("%1m ago").arg(seconds / 60);
    if (seconds < 86400)
        return QStringLiteral("%1h ago").arg(seconds / 3600);
    if (seconds < 604800)
        return QStringLiteral("%1d ago").arg(seconds / 86400);
    return when.toLocalTime().toString(QStringLiteral("d MMM yyyy"));
}

QColor valueColor(double value)
{
    if (value > 0.0)
        return Theme::current().positive;
    if (value < 0.0)
        return Theme::current().negative;
    return QApplication::palette().color(QPalette::WindowText);
}

void setRole(QWidget* widget, const QString& role)
{
    widget->setProperty("role", role);
    widget->style()->unpolish(widget);
    widget->style()->polish(widget);
}

QWidget* row(const QString& labelText, QWidget* field)
{
    auto* container = new QWidget();
    auto* layout = new QHBoxLayout(container);
    layout->setContentsMargins(0, 0, 0, 0);
    layout->setSpacing(12);
    auto* text = label(labelText, QStringLiteral("muted"));
    text->setMinimumWidth(150);
    layout->addWidget(text);
    layout->addWidget(field, 1);
    return container;
}

} // namespace Ui

} // namespace quanta::desktop