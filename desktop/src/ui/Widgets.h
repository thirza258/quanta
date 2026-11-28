#pragma once

#include <QFrame>
#include <QLabel>
#include <QPushButton>
#include <QString>
#include <QTableWidget>
#include <QWidget>

class QVBoxLayout;
class QHBoxLayout;

namespace quanta::desktop {

class Card : public QFrame
{
    Q_OBJECT
public:
    explicit Card(QWidget* parent = nullptr, const QString& heading = {});

    QVBoxLayout* body() const;
    void setHeading(const QString& heading);

private:
    QVBoxLayout* m_layout = nullptr;
    QLabel* m_heading = nullptr;
};

class PageHeader : public QWidget
{
    Q_OBJECT
public:
    explicit PageHeader(QWidget* parent = nullptr);

    void setTitle(const QString& title);
    void setSubtitle(const QString& subtitle);
    QHBoxLayout* actions() const;

private:
    QLabel* m_title = nullptr;
    QLabel* m_subtitle = nullptr;
    QHBoxLayout* m_actions = nullptr;
};

class StatTile : public QFrame
{
    Q_OBJECT
public:
    explicit StatTile(const QString& label, QWidget* parent = nullptr);

    void setValue(const QString& value, const QString& detail = {}, const QString& role = {});
    void setIndicator(const QString& text, const QString& role);

private:
    QLabel* m_value = nullptr;
    QLabel* m_detail = nullptr;
    QLabel* m_indicator = nullptr;
};

class EmptyState : public QWidget
{
    Q_OBJECT
public:
    explicit EmptyState(QWidget* parent = nullptr);

    void setContent(const QString& title, const QString& text, const QString& action = {});
    void setIcon(const QString& iconText);

signals:
    void actionClicked();

private:
    QLabel* m_icon = nullptr;
    QLabel* m_title = nullptr;
    QLabel* m_text = nullptr;
    QPushButton* m_action = nullptr;
};

namespace Ui {

QLabel* label(const QString& text, const QString& role = {});
QLabel* heading(const QString& text);
QLabel* muted(const QString& text);
QLabel* badge(const QString& text, bool muted = false);
QPushButton* button(const QString& text, const QString& kind = {});
QFrame* separator();
QTableWidget* table(const QStringList& headers);
QString money(double value);
QString percent(double value, int decimals = 2);
QString number(double value, int decimals = 0);
QString timeAgo(const QString& iso);
QColor valueColor(double value);
void setRole(QWidget* widget, const QString& role);
QWidget* row(const QString& label, QWidget* field);

} // namespace Ui

} // namespace quanta::desktop