#include "ui/Charts.h"

#include "ui/DesignTokens.h"
#include "ui/Theme.h"

#include <QApplication>
#include <QColor>
#include <QDateTime>
#include <QJsonObject>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QPalette>
#include <QtMath>

#include <limits>

namespace quanta::desktop {

namespace {

/// Read at paint time, not held in a constant: these colours belong to the
/// theme the user is running, and a file-scope QColor would be fixed at static
/// initialisation, long before any theme is installed.
QColor positive()
{
    return Theme::current().positive;
}

QColor negative()
{
    return Theme::current().negative;
}

QColor accent()
{
    return Theme::current().accent;
}

QColor translucent(const QColor& color, int alpha)
{
    return QColor(color.red(), color.green(), color.blue(), alpha);
}

double jsonNumber(const QJsonValue& value)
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

void drawEmpty(QPainter& painter, const QRect& rect, const QString& text)
{
    painter.setPen(QApplication::palette().color(QPalette::PlaceholderText));
    painter.drawText(rect, Qt::AlignCenter, text);
}

QString compactNumber(double value)
{
    if (qAbs(value) >= 1e9)
        return QStringLiteral("%1B").arg(value / 1e9, 0, 'f', 1);
    if (qAbs(value) >= 1e6)
        return QStringLiteral("%1M").arg(value / 1e6, 0, 'f', 1);
    if (qAbs(value) >= 1e3)
        return QStringLiteral("%1K").arg(value / 1e3, 0, 'f', 1);
    return QString::number(value, 'f', qAbs(value) < 10 ? 2 : 0);
}

} // namespace

PriceChart::PriceChart(QWidget* parent)
    : QWidget(parent)
{
    setMouseTracking(true);
    setMinimumHeight(260);
}

void PriceChart::setBars(const QJsonArray& bars)
{
    QVector<ChartCandle> parsed;
    parsed.reserve(bars.size());
    for (const QJsonValue& value : bars) {
        const QJsonObject object = value.toObject();
        ChartCandle candle;
        const QJsonValue time = object.value(QStringLiteral("time"));
        candle.time = time.isDouble() ? static_cast<qint64>(time.toDouble())
                                      : object.value(QStringLiteral("t")).toVariant().toLongLong();
        candle.open = jsonNumber(object.value(QStringLiteral("open")));
        candle.high = jsonNumber(object.value(QStringLiteral("high")));
        candle.low = jsonNumber(object.value(QStringLiteral("low")));
        candle.close = jsonNumber(object.value(QStringLiteral("close")));
        candle.volume = jsonNumber(object.value(QStringLiteral("volume")));
        if (candle.high <= 0.0 && candle.close > 0.0) {
            candle.high = qMax(candle.open, candle.close);
            candle.low = qMin(candle.open, candle.close);
        }
        parsed.append(candle);
    }
    setSeries(parsed);
}

void PriceChart::setSeries(const QVector<ChartCandle>& bars)
{
    m_bars = bars;
    m_hoverIndex = -1;
    update();
}

void PriceChart::setTitle(const QString& title, const QString& subtitle)
{
    m_title = title;
    m_subtitle = subtitle;
    update();
}

void PriceChart::clear()
{
    m_bars.clear();
    update();
}

QSize PriceChart::minimumSizeHint() const
{
    return QSize(480, 280);
}

QString PriceChart::formatTime(qint64 stamp) const
{
    if (stamp <= 0)
        return {};
    QDateTime when;
    if (stamp > 1000000000000LL)
        when = QDateTime::fromMSecsSinceEpoch(stamp);
    else if (stamp > 1000000000LL)
        when = QDateTime::fromSecsSinceEpoch(stamp);
    else
        when = QDateTime::fromSecsSinceEpoch(stamp * 60);
    return when.toLocalTime().toString(QStringLiteral("d MMM HH:mm"));
}

void PriceChart::paintEvent(QPaintEvent*)
{
    QPainter painter(this);
    painter.setRenderHint(QPainter::Antialiasing);
    const QPalette palette = QApplication::palette();
    const QColor textColor = palette.color(QPalette::WindowText);
    const QColor muted = palette.color(QPalette::PlaceholderText);
    const QColor border = palette.color(QPalette::Mid);
    const QColor surface = palette.color(QPalette::Base);
    const QRectF fullRect = rect().adjusted(0, 0, -1, -1);

    QFont headerFont = font();
    headerFont.setPixelSize(tokens::kTextBase);
    headerFont.setWeight(QFont::DemiBold);
    painter.setFont(headerFont);
    painter.setPen(textColor);
    painter.drawText(QRectF(12, 8, width() - 24, 22), Qt::AlignLeft | Qt::AlignVCenter,
                     m_title.isEmpty() ? QStringLiteral("Price chart") : m_title);
    painter.setFont(font());
    painter.setPen(muted);
    painter.drawText(QRectF(12, 8, width() - 24, 22), Qt::AlignRight | Qt::AlignVCenter, m_subtitle);

    const QRectF plot(8, 38, width() - 76, height() - 38 - 30);
    if (m_bars.isEmpty() || plot.width() <= 10 || plot.height() <= 10) {
        drawEmpty(painter, rect(), QStringLiteral("No market data yet."));
        return;
    }
    double minPrice = std::numeric_limits<double>::max();
    double maxPrice = std::numeric_limits<double>::lowest();
    double maxVolume = 0.0;
    for (const ChartCandle& candle : m_bars) {
        minPrice = qMin(minPrice, candle.low);
        maxPrice = qMax(maxPrice, candle.high);
        maxVolume = qMax(maxVolume, candle.volume);
    }
    if (!(maxPrice > minPrice)) {
        maxPrice = minPrice + 1.0;
    }
    const double padding = (maxPrice - minPrice) * 0.08;
    minPrice -= padding;
    maxPrice += padding;
    const double priceRange = qMax(1e-9, maxPrice - minPrice);

    const double volumeHeight = plot.height() * 0.16;
    const QRectF pricePlot(plot.left(), plot.top(), plot.width(), plot.height() - volumeHeight - 6);
    const QRectF volumePlot(plot.left(), pricePlot.bottom() + 6, plot.width(), volumeHeight);

    painter.setPen(QPen(border, 1, Qt::SolidLine));
    QFont axisFont = font();
    axisFont.setPixelSize(tokens::kTextXs);
    painter.setFont(axisFont);
    for (int step = 0; step <= 4; ++step) {
        const double ratio = step / 4.0;
        const double y = pricePlot.bottom() - ratio * pricePlot.height();
        painter.setPen(QPen(border, 1, Qt::DotLine));
        painter.drawLine(QPointF(pricePlot.left(), y), QPointF(pricePlot.right(), y));
        painter.setPen(muted);
        const double price = minPrice + ratio * priceRange;
        painter.drawText(QRectF(pricePlot.right() + 6, y - 8, 60, 16), Qt::AlignLeft | Qt::AlignVCenter,
                         QString::number(price, 'f', price >= 100 ? 2 : 3));
    }
    const int labelCount = qMin(6, m_bars.size());
    for (int index = 0; index < labelCount; ++index) {
        const int barIndex = labelCount == 1 ? 0
                                             : qRound(index * (m_bars.size() - 1.0) / (labelCount - 1));
        const double x = pricePlot.left() + (barIndex + 0.5) * pricePlot.width() / m_bars.size();
        painter.setPen(QPen(border, 1, Qt::DotLine));
        painter.drawLine(QPointF(x, pricePlot.top()), QPointF(x, pricePlot.bottom()));
        painter.setPen(muted);
        painter.drawText(QRectF(x - 52, plot.bottom() + 12, 104, 16), Qt::AlignCenter,
                         formatTime(m_bars.at(barIndex).time));
    }

    const double stepWidth = pricePlot.width() / m_bars.size();
    const double candleWidth = qMax(1.0, stepWidth * 0.62);
    painter.save();
    painter.setClipRect(pricePlot);
    for (int index = 0; index < m_bars.size(); ++index) {
        const ChartCandle& candle = m_bars.at(index);
        const double x = pricePlot.left() + (index + 0.5) * stepWidth;
        const double openY = pricePlot.bottom() - (candle.open - minPrice) / priceRange * pricePlot.height();
        const double closeY = pricePlot.bottom() - (candle.close - minPrice) / priceRange * pricePlot.height();
        const double highY = pricePlot.bottom() - (candle.high - minPrice) / priceRange * pricePlot.height();
        const double lowY = pricePlot.bottom() - (candle.low - minPrice) / priceRange * pricePlot.height();
        const QColor color = candle.close >= candle.open ? positive() : negative();
        painter.setPen(QPen(color, qMax(0.8, candleWidth * 0.18)));
        painter.drawLine(QPointF(x, highY), QPointF(x, lowY));
        painter.setPen(Qt::NoPen);
        painter.setBrush(color);
        const double bodyTop = qMin(openY, closeY);
        const double bodyHeight = qMax(1.0, qAbs(closeY - openY));
        painter.drawRect(QRectF(x - candleWidth / 2.0, bodyTop, candleWidth, bodyHeight));
    }
    painter.restore();

    painter.setPen(Qt::NoPen);
    painter.setBrush(translucent(positive(), 90));
    for (int index = 0; index < m_bars.size(); ++index) {
        if (maxVolume <= 0.0)
            break;
        const ChartCandle& candle = m_bars.at(index);
        const double x = volumePlot.left() + (index + 0.5) * stepWidth;
        const double h = volumePlot.height() * candle.volume / maxVolume;
        painter.setBrush(translucent(candle.close >= candle.open ? positive() : negative(), 100));
        painter.drawRect(QRectF(x - candleWidth / 2.0, volumePlot.bottom() - h, candleWidth, h));
    }

    const ChartCandle& last = m_bars.last();
    const double lastY = pricePlot.bottom() - (last.close - minPrice) / priceRange * pricePlot.height();
    const QColor lastColor = last.close >= last.open ? positive() : negative();
    painter.setPen(QPen(lastColor, 1, Qt::DashLine));
    painter.drawLine(QPointF(pricePlot.left(), lastY), QPointF(pricePlot.right(), lastY));
    painter.setPen(Qt::NoPen);
    painter.setBrush(lastColor);
    painter.drawRoundedRect(QRectF(pricePlot.right() + 4, lastY - 9, 62, 18), 3, 3);
    painter.setPen(QApplication::palette().color(QPalette::Base));
    painter.drawText(QRectF(pricePlot.right() + 4, lastY - 9, 62, 18), Qt::AlignCenter,
                     QString::number(last.close, 'f', 2));

    if (m_hoverIndex >= 0 && m_hoverIndex < m_bars.size()) {
        const ChartCandle& candle = m_bars.at(m_hoverIndex);
        const double x = pricePlot.left() + (m_hoverIndex + 0.5) * stepWidth;
        painter.setPen(QPen(muted, 1, Qt::DashLine));
        painter.drawLine(QPointF(x, pricePlot.top()), QPointF(x, plot.bottom()));
        const QString details = QStringLiteral("%1   O %2  H %3  L %4  C %5")
                                    .arg(formatTime(candle.time))
                                    .arg(candle.open, 0, 'f', 2)
                                    .arg(candle.high, 0, 'f', 2)
                                    .arg(candle.low, 0, 'f', 2)
                                    .arg(candle.close, 0, 'f', 2);
        painter.setFont(axisFont);
        const QRectF tooltip(pricePlot.left() + 8, plot.top() + 4,
                             qMin<qreal>(pricePlot.width() - 16, 320), 22);
        painter.setPen(QPen(border, 1));
        painter.setBrush(surface);
        painter.drawRoundedRect(tooltip, 4, 4);
        painter.setPen(textColor);
        painter.drawText(tooltip.adjusted(8, 0, -8, 0), Qt::AlignLeft | Qt::AlignVCenter, details);
    }
}

void PriceChart::mouseMoveEvent(QMouseEvent* event)
{
    if (m_bars.isEmpty()) {
        QWidget::mouseMoveEvent(event);
        return;
    }
    const QRectF plot(8, 38, width() - 76, height() - 38 - 30);
    if (!plot.contains(event->position())) {
        if (m_hoverIndex != -1) {
            m_hoverIndex = -1;
            update();
        }
        return;
    }
    const double ratio = (event->position().x() - plot.left()) / plot.width();
    const int index = qBound(0, static_cast<int>(ratio * m_bars.size()), m_bars.size() - 1);
    if (index != m_hoverIndex) {
        m_hoverIndex = index;
        update();
    }
}

void PriceChart::leaveEvent(QEvent* event)
{
    m_hoverIndex = -1;
    update();
    QWidget::leaveEvent(event);
}

EquityChart::EquityChart(QWidget* parent)
    : QWidget(parent)
{
    setMinimumHeight(220);
}

void EquityChart::setCurve(const QJsonArray& curve)
{
    QVector<EquityPointView> points;
    points.reserve(curve.size());
    for (const QJsonValue& value : curve) {
        const QJsonObject object = value.toObject();
        EquityPointView point;
        point.equity = jsonNumber(object.value(QStringLiteral("equity")));
        point.benchmark = jsonNumber(object.value(QStringLiteral("benchmark")));
        point.drawdown = jsonNumber(object.value(QStringLiteral("drawdown")));
        points.append(point);
    }
    setSeries(points);
}

void EquityChart::setSeries(const QVector<EquityPointView>& points, const QString& benchmarkLabel)
{
    m_points = points;
    m_benchmarkLabel = benchmarkLabel;
    update();
}

void EquityChart::setDrawdownVisible(bool visible)
{
    m_showDrawdown = visible;
    update();
}

void EquityChart::clear()
{
    m_points.clear();
    update();
}

QSize EquityChart::minimumSizeHint() const
{
    return QSize(420, 220);
}

void EquityChart::paintEvent(QPaintEvent*)
{
    QPainter painter(this);
    painter.setRenderHint(QPainter::Antialiasing);
    const QPalette palette = QApplication::palette();
    const QColor textColor = palette.color(QPalette::WindowText);
    const QColor muted = palette.color(QPalette::PlaceholderText);
    const QColor border = palette.color(QPalette::Mid);
    if (m_points.size() < 2) {
        drawEmpty(painter, rect(), QStringLiteral("Run a backtest to draw the equity curve."));
        return;
    }
    QFont axisFont = font();
    axisFont.setPixelSize(tokens::kTextXs);
    painter.setFont(axisFont);

    double minValue = std::numeric_limits<double>::max();
    double maxValue = std::numeric_limits<double>::lowest();
    for (const EquityPointView& point : m_points) {
        minValue = qMin(minValue, qMin(point.equity, point.benchmark));
        maxValue = qMax(maxValue, qMax(point.equity, point.benchmark));
    }
    const double range = qMax(1e-9, maxValue - minValue);
    minValue -= range * 0.06;
    maxValue += range * 0.06;
    const double drawdownHeight = m_showDrawdown ? 40.0 : 0.0;
    const QRectF plot(10, 30, width() - 82, height() - 30 - 22 - drawdownHeight);
    const QRectF drawdownPlot(plot.left(), plot.bottom() + 8, plot.width(), drawdownHeight - 10);

    for (int step = 0; step <= 4; ++step) {
        const double ratio = step / 4.0;
        const double y = plot.bottom() - ratio * plot.height();
        painter.setPen(QPen(border, 1, Qt::DotLine));
        painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y));
        painter.setPen(muted);
        painter.drawText(QRectF(plot.right() + 6, y - 8, 74, 16), Qt::AlignLeft | Qt::AlignVCenter,
                         compactNumber(minValue + ratio * (maxValue - minValue)));
    }

    auto pointFor = [&](int index, double value) {
        const double x = plot.left() + plot.width() * index / (m_points.size() - 1.0);
        const double y = plot.bottom() - (value - minValue) / (maxValue - minValue) * plot.height();
        return QPointF(x, y);
    };

    QPainterPath benchmark;
    benchmark.moveTo(pointFor(0, m_points.first().benchmark));
    for (int index = 1; index < m_points.size(); ++index)
        benchmark.lineTo(pointFor(index, m_points.at(index).benchmark));
    painter.setPen(QPen(muted, 1.2, Qt::DashLine));
    painter.setBrush(Qt::NoBrush);
    painter.drawPath(benchmark);

    QPainterPath equity;
    equity.moveTo(pointFor(0, m_points.first().equity));
    for (int index = 1; index < m_points.size(); ++index)
        equity.lineTo(pointFor(index, m_points.at(index).equity));
    QPainterPath area = equity;
    area.lineTo(QPointF(plot.right(), plot.bottom()));
    area.lineTo(QPointF(plot.left(), plot.bottom()));
    area.closeSubpath();
    QColor fill = accent();
    fill.setAlpha(28);
    painter.setPen(Qt::NoPen);
    painter.setBrush(fill);
    painter.drawPath(area);
    painter.setBrush(Qt::NoBrush);
    painter.setPen(QPen(accent(), 2.0));
    painter.drawPath(equity);

    painter.setPen(muted);
    painter.setBrush(muted);
    painter.drawRect(QRectF(plot.left(), 6, 14, 3));
    painter.drawText(QRectF(plot.left() + 18, 0, 120, 16), Qt::AlignLeft | Qt::AlignVCenter,
                     QStringLiteral("Strategy"));
    painter.setPen(negative());
    painter.drawRect(QRectF(plot.left() + 100, 6, 14, 3));
    painter.setPen(muted);
    painter.drawText(QRectF(plot.left() + 118, 0, 180, 16), Qt::AlignLeft | Qt::AlignVCenter,
                     m_benchmarkLabel.isEmpty() ? QStringLiteral("Benchmark") : m_benchmarkLabel);

    if (m_showDrawdown) {
        QPainterPath drawdown;
        const double maxDrawdown = [&]() {
            double value = 0.01;
            for (const EquityPointView& point : m_points)
                value = qMax(value, point.drawdown);
            return value;
        }();
        drawdown.moveTo(QPointF(drawdownPlot.left(), drawdownPlot.top()));
        for (int index = 0; index < m_points.size(); ++index) {
            const double x = drawdownPlot.left() + drawdownPlot.width() * index / (m_points.size() - 1.0);
            const double y = drawdownPlot.top() + m_points.at(index).drawdown / maxDrawdown * drawdownPlot.height();
            drawdown.lineTo(QPointF(x, y));
        }
        drawdown.lineTo(QPointF(drawdownPlot.right(), drawdownPlot.top()));
        drawdown.closeSubpath();
        QColor drawdownFill = negative();
        drawdownFill.setAlpha(60);
        painter.setPen(Qt::NoPen);
        painter.setBrush(drawdownFill);
        painter.drawPath(drawdown);
        painter.setPen(muted);
        painter.drawText(QRectF(drawdownPlot.left(), drawdownPlot.bottom() - 2, 80, 14),
                         Qt::AlignLeft | Qt::AlignVCenter,
                         QStringLiteral("Drawdown %1%").arg(maxDrawdown * 100.0, 0, 'f', 1));
    }
}

Sparkline::Sparkline(QWidget* parent)
    : QWidget(parent)
    , m_color(Theme::current().accent)
{
    setMinimumHeight(34);
}

void Sparkline::setValues(const QVector<double>& values)
{
    m_values = values;
    update();
}

void Sparkline::setColor(const QColor& color)
{
    m_color = color;
    update();
}

QSize Sparkline::minimumSizeHint() const
{
    return QSize(100, 34);
}

void Sparkline::paintEvent(QPaintEvent*)
{
    if (m_values.size() < 2) {
        QPainter painter(this);
        drawEmpty(painter, rect(), QString());
        return;
    }
    QPainter painter(this);
    painter.setRenderHint(QPainter::Antialiasing);
    double minValue = std::numeric_limits<double>::max();
    double maxValue = std::numeric_limits<double>::lowest();
    for (double value : m_values) {
        minValue = qMin(minValue, value);
        maxValue = qMax(maxValue, value);
    }
    const double range = qMax(1e-9, maxValue - minValue);
    const QRectF plot(1, 3, width() - 2, height() - 6);
    QPainterPath path;
    for (int index = 0; index < m_values.size(); ++index) {
        const QPointF point(plot.left() + plot.width() * index / (m_values.size() - 1.0),
                            plot.bottom() - (m_values.at(index) - minValue) / range * plot.height());
        if (index == 0)
            path.moveTo(point);
        else
            path.lineTo(point);
    }
    QPainterPath area = path;
    area.lineTo(plot.right(), plot.bottom());
    area.lineTo(plot.left(), plot.bottom());
    area.closeSubpath();
    QColor fill = m_color;
    fill.setAlpha(35);
    painter.fillPath(area, fill);
    painter.setPen(QPen(m_color, 1.5));
    painter.drawPath(path);
}

} // namespace quanta::desktop