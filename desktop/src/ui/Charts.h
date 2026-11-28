#pragma once

#include <QColor>
#include <QJsonArray>
#include <QVector>
#include <QWidget>

namespace quanta::desktop {

struct ChartCandle
{
    qint64 time = 0;
    double open = 0.0;
    double high = 0.0;
    double low = 0.0;
    double close = 0.0;
    double volume = 0.0;
};

class PriceChart : public QWidget
{
    Q_OBJECT
public:
    explicit PriceChart(QWidget* parent = nullptr);

    void setBars(const QJsonArray& bars);
    void setSeries(const QVector<ChartCandle>& bars);
    void setTitle(const QString& title, const QString& subtitle = {});
    void clear();

    QSize minimumSizeHint() const override;

protected:
    void paintEvent(QPaintEvent* event) override;
    void mouseMoveEvent(QMouseEvent* event) override;
    void leaveEvent(QEvent* event) override;

private:
    QString formatTime(qint64 stamp) const;
    QVector<ChartCandle> m_bars;
    QString m_title;
    QString m_subtitle;
    int m_hoverIndex = -1;
};

struct EquityPointView
{
    double equity = 0.0;
    double benchmark = 0.0;
    double drawdown = 0.0;
};

class EquityChart : public QWidget
{
    Q_OBJECT
public:
    explicit EquityChart(QWidget* parent = nullptr);

    void setCurve(const QJsonArray& curve);
    void setSeries(const QVector<EquityPointView>& points, const QString& benchmarkLabel = {});
    void setDrawdownVisible(bool visible);
    void clear();
    QSize minimumSizeHint() const override;

protected:
    void paintEvent(QPaintEvent* event) override;

private:
    QVector<EquityPointView> m_points;
    QString m_benchmarkLabel;
    bool m_showDrawdown = true;
};

class Sparkline : public QWidget
{
    Q_OBJECT
public:
    explicit Sparkline(QWidget* parent = nullptr);
    void setValues(const QVector<double>& values);
    void setColor(const QColor& color);
    QSize minimumSizeHint() const override;

protected:
    void paintEvent(QPaintEvent* event) override;

private:
    QVector<double> m_values;
    QColor m_color;
};

} // namespace quanta::desktop