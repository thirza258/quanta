#include "ui/IconFactory.h"

#include "ui/Theme.h"

#include <QApplication>
#include <QHash>
#include <QPainter>
#include <QPainterPath>
#include <QPalette>
#include <QPen>
#include <QPolygonF>

namespace quanta::desktop {

namespace {

void drawGlyph(QPainter& painter, AppIcon icon, const QRectF& r, const QColor& color)
{
    QPen pen(color, 1.6, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin);
    painter.setPen(pen);
    painter.setBrush(Qt::NoBrush);
    const qreal x = r.x();
    const qreal y = r.y();
    const qreal s = r.width();
    switch (icon) {
    case AppIcon::Dashboard:
        painter.drawRoundedRect(QRectF(x + s * 0.14, y + s * 0.14, s * 0.3, s * 0.3), 1.5, 1.5);
        painter.drawRoundedRect(QRectF(x + s * 0.56, y + s * 0.14, s * 0.3, s * 0.3), 1.5, 1.5);
        painter.drawRoundedRect(QRectF(x + s * 0.14, y + s * 0.56, s * 0.3, s * 0.3), 1.5, 1.5);
        painter.drawRoundedRect(QRectF(x + s * 0.56, y + s * 0.56, s * 0.3, s * 0.3), 1.5, 1.5);
        break;
    case AppIcon::Curriculum: {
        QPainterPath path;
        path.moveTo(x + s * 0.18, y + s * 0.22);
        path.quadTo(x + s * 0.36, y + s * 0.16, x + s * 0.5, y + s * 0.26);
        path.quadTo(x + s * 0.64, y + s * 0.16, x + s * 0.82, y + s * 0.22);
        path.lineTo(x + s * 0.82, y + s * 0.78);
        path.quadTo(x + s * 0.64, y + s * 0.72, x + s * 0.5, y + s * 0.82);
        path.quadTo(x + s * 0.36, y + s * 0.72, x + s * 0.18, y + s * 0.78);
        path.closeSubpath();
        painter.drawPath(path);
        painter.drawLine(QPointF(x + s * 0.5, y + s * 0.28), QPointF(x + s * 0.5, y + s * 0.8));
        break;
    }
    case AppIcon::Simulator:
        painter.drawLine(QPointF(x + s * 0.16, y + s * 0.78), QPointF(x + s * 0.16, y + s * 0.2));
        painter.drawLine(QPointF(x + s * 0.16, y + s * 0.78), QPointF(x + s * 0.84, y + s * 0.78));
        painter.drawPolyline(QPolygonF({QPointF(x + s * 0.24, y + s * 0.62),
                                        QPointF(x + s * 0.38, y + s * 0.44),
                                        QPointF(x + s * 0.52, y + s * 0.54),
                                        QPointF(x + s * 0.72, y + s * 0.28)}));
        break;
    case AppIcon::StrategyLab:
        painter.drawEllipse(QRectF(x + s * 0.17, y + s * 0.17, s * 0.66, s * 0.66));
        painter.drawEllipse(QRectF(x + s * 0.33, y + s * 0.33, s * 0.34, s * 0.34));
        painter.drawLine(QPointF(x + s * 0.5, y + s * 0.5), QPointF(x + s * 0.78, y + s * 0.22));
        break;
    case AppIcon::Research: {
        QPainterPath flask;
        flask.moveTo(x + s * 0.4, y + s * 0.15);
        flask.lineTo(x + s * 0.6, y + s * 0.15);
        flask.lineTo(x + s * 0.58, y + s * 0.42);
        flask.lineTo(x + s * 0.8, y + s * 0.8);
        flask.quadTo(x + s * 0.84, y + s * 0.87, x + s * 0.74, y + s * 0.87);
        flask.lineTo(x + s * 0.26, y + s * 0.87);
        flask.quadTo(x + s * 0.16, y + s * 0.87, x + s * 0.2, y + s * 0.8);
        flask.lineTo(x + s * 0.42, y + s * 0.42);
        flask.closeSubpath();
        painter.drawPath(flask);
        painter.drawLine(QPointF(x + s * 0.32, y + s * 0.63), QPointF(x + s * 0.68, y + s * 0.63));
        break;
    }
    case AppIcon::Datasets:
        painter.drawEllipse(QRectF(x + s * 0.2, y + s * 0.14, s * 0.6, s * 0.24));
        painter.drawArc(QRectF(x + s * 0.2, y + s * 0.38, s * 0.6, s * 0.24), 180 * 16, 180 * 16);
        painter.drawArc(QRectF(x + s * 0.2, y + s * 0.6, s * 0.6, s * 0.24), 180 * 16, 180 * 16);
        painter.drawLine(QPointF(x + s * 0.2, y + s * 0.26), QPointF(x + s * 0.2, y + s * 0.72));
        painter.drawLine(QPointF(x + s * 0.8, y + s * 0.26), QPointF(x + s * 0.8, y + s * 0.72));
        break;
    case AppIcon::Projects: {
        QPainterPath folder;
        folder.moveTo(x + s * 0.14, y + s * 0.3);
        folder.lineTo(x + s * 0.4, y + s * 0.3);
        folder.lineTo(x + s * 0.47, y + s * 0.2);
        folder.lineTo(x + s * 0.82, y + s * 0.2);
        folder.lineTo(x + s * 0.82, y + s * 0.78);
        folder.lineTo(x + s * 0.14, y + s * 0.78);
        folder.closeSubpath();
        painter.drawPath(folder);
        break;
    }
    case AppIcon::Certificates:
        painter.drawEllipse(QRectF(x + s * 0.27, y + s * 0.13, s * 0.46, s * 0.46));
        painter.drawLine(QPointF(x + s * 0.38, y + s * 0.5), QPointF(x + s * 0.32, y + s * 0.84));
        painter.drawLine(QPointF(x + s * 0.62, y + s * 0.5), QPointF(x + s * 0.68, y + s * 0.84));
        painter.drawLine(QPointF(x + s * 0.32, y + s * 0.84), QPointF(x + s * 0.43, y + s * 0.75));
        painter.drawLine(QPointF(x + s * 0.68, y + s * 0.84), QPointF(x + s * 0.57, y + s * 0.75));
        break;
    case AppIcon::Assistant: {
        QPainterPath sparkle;
        sparkle.moveTo(x + s * 0.5, y + s * 0.14);
        sparkle.lineTo(x + s * 0.58, y + s * 0.42);
        sparkle.lineTo(x + s * 0.86, y + s * 0.5);
        sparkle.lineTo(x + s * 0.58, y + s * 0.58);
        sparkle.lineTo(x + s * 0.5, y + s * 0.86);
        sparkle.lineTo(x + s * 0.42, y + s * 0.58);
        sparkle.lineTo(x + s * 0.14, y + s * 0.5);
        sparkle.lineTo(x + s * 0.42, y + s * 0.42);
        sparkle.closeSubpath();
        painter.drawPath(sparkle);
        break;
    }
    case AppIcon::Settings:
        painter.drawEllipse(QRectF(x + s * 0.38, y + s * 0.38, s * 0.24, s * 0.24));
        for (int index = 0; index < 8; ++index) {
            const double angle = index * M_PI / 4.0;
            painter.drawLine(QPointF(x + s * 0.5 + std::cos(angle) * s * 0.25,
                                     y + s * 0.5 + std::sin(angle) * s * 0.25),
                             QPointF(x + s * 0.5 + std::cos(angle) * s * 0.36,
                                     y + s * 0.5 + std::sin(angle) * s * 0.36));
        }
        break;
    case AppIcon::Search:
        painter.drawEllipse(QRectF(x + s * 0.18, y + s * 0.18, s * 0.46, s * 0.46));
        painter.drawLine(QPointF(x + s * 0.6, y + s * 0.6), QPointF(x + s * 0.84, y + s * 0.84));
        break;
    case AppIcon::Sync:
        painter.drawArc(QRectF(x + s * 0.18, y + s * 0.18, s * 0.64, s * 0.64), 40 * 16, 130 * 16);
        painter.drawArc(QRectF(x + s * 0.18, y + s * 0.18, s * 0.64, s * 0.64), 220 * 16, 130 * 16);
        painter.drawPolyline(QPolygonF({QPointF(x + s * 0.72, y + s * 0.18),
                                        QPointF(x + s * 0.82, y + s * 0.32),
                                        QPointF(x + s * 0.66, y + s * 0.33)}));
        painter.drawPolyline(QPolygonF({QPointF(x + s * 0.28, y + s * 0.82),
                                        QPointF(x + s * 0.18, y + s * 0.68),
                                        QPointF(x + s * 0.34, y + s * 0.67)}));
        break;
    case AppIcon::Back:
        painter.drawPolyline(QPolygonF({QPointF(x + s * 0.62, y + s * 0.22),
                                        QPointF(x + s * 0.34, y + s * 0.5),
                                        QPointF(x + s * 0.62, y + s * 0.78)}));
        break;
    case AppIcon::Forward:
        painter.drawPolyline(QPolygonF({QPointF(x + s * 0.38, y + s * 0.22),
                                        QPointF(x + s * 0.66, y + s * 0.5),
                                        QPointF(x + s * 0.38, y + s * 0.78)}));
        break;
    case AppIcon::Play:
        painter.setBrush(color);
        painter.drawPolygon(QPolygonF({QPointF(x + s * 0.32, y + s * 0.2),
                                       QPointF(x + s * 0.8, y + s * 0.5),
                                       QPointF(x + s * 0.32, y + s * 0.8)}));
        break;
    case AppIcon::Build:
        painter.drawLine(QPointF(x + s * 0.2, y + s * 0.8), QPointF(x + s * 0.5, y + s * 0.5));
        painter.drawLine(QPointF(x + s * 0.52, y + s * 0.2), QPointF(x + s * 0.8, y + s * 0.48));
        painter.drawRect(QRectF(x + s * 0.58, y + s * 0.58, s * 0.22, s * 0.22));
        break;
    case AppIcon::Plus:
        painter.drawLine(QPointF(x + s * 0.5, y + s * 0.2), QPointF(x + s * 0.5, y + s * 0.8));
        painter.drawLine(QPointF(x + s * 0.2, y + s * 0.5), QPointF(x + s * 0.8, y + s * 0.5));
        break;
    case AppIcon::Download:
        painter.drawLine(QPointF(x + s * 0.5, y + s * 0.18), QPointF(x + s * 0.5, y + s * 0.62));
        painter.drawPolyline(QPolygonF({QPointF(x + s * 0.32, y + s * 0.46),
                                        QPointF(x + s * 0.5, y + s * 0.64),
                                        QPointF(x + s * 0.68, y + s * 0.46)}));
        painter.drawLine(QPointF(x + s * 0.2, y + s * 0.8), QPointF(x + s * 0.8, y + s * 0.8));
        break;
    case AppIcon::Close:
        painter.drawLine(QPointF(x + s * 0.24, y + s * 0.24), QPointF(x + s * 0.76, y + s * 0.76));
        painter.drawLine(QPointF(x + s * 0.76, y + s * 0.24), QPointF(x + s * 0.24, y + s * 0.76));
        break;
    case AppIcon::Check:
        painter.drawPolyline(QPolygonF({QPointF(x + s * 0.2, y + s * 0.52),
                                        QPointF(x + s * 0.42, y + s * 0.72),
                                        QPointF(x + s * 0.8, y + s * 0.28)}));
        break;
    case AppIcon::Offline:
        painter.drawEllipse(QRectF(x + s * 0.16, y + s * 0.16, s * 0.68, s * 0.68));
        painter.drawLine(QPointF(x + s * 0.32, y + s * 0.32), QPointF(x + s * 0.68, y + s * 0.68));
        painter.drawLine(QPointF(x + s * 0.68, y + s * 0.32), QPointF(x + s * 0.32, y + s * 0.68));
        break;
    case AppIcon::Cloud: {
        QPainterPath cloud;
        cloud.moveTo(x + s * 0.28, y + s * 0.68);
        cloud.quadTo(x + s * 0.14, y + s * 0.66, x + s * 0.16, y + s * 0.52);
        cloud.quadTo(x + s * 0.17, y + s * 0.4, x + s * 0.32, y + s * 0.4);
        cloud.quadTo(x + s * 0.38, y + s * 0.22, x + s * 0.56, y + s * 0.28);
        cloud.quadTo(x + s * 0.72, y + s * 0.32, x + s * 0.72, y + s * 0.46);
        cloud.quadTo(x + s * 0.86, y + s * 0.48, x + s * 0.84, y + s * 0.6);
        cloud.quadTo(x + s * 0.82, y + s * 0.7, x + s * 0.68, y + s * 0.68);
        cloud.closeSubpath();
        painter.drawPath(cloud);
        break;
    }
    case AppIcon::Warning:
        painter.drawPolygon(QPolygonF({QPointF(x + s * 0.5, y + s * 0.16),
                                       QPointF(x + s * 0.88, y + s * 0.84),
                                       QPointF(x + s * 0.12, y + s * 0.84)}));
        painter.drawLine(QPointF(x + s * 0.5, y + s * 0.4), QPointF(x + s * 0.5, y + s * 0.62));
        painter.drawPoint(QPointF(x + s * 0.5, y + s * 0.72));
        break;
    case AppIcon::Command:
        painter.drawEllipse(QRectF(x + s * 0.12, y + s * 0.12, s * 0.22, s * 0.22));
        painter.drawEllipse(QRectF(x + s * 0.66, y + s * 0.12, s * 0.22, s * 0.22));
        painter.drawEllipse(QRectF(x + s * 0.12, y + s * 0.66, s * 0.22, s * 0.22));
        painter.drawEllipse(QRectF(x + s * 0.66, y + s * 0.66, s * 0.22, s * 0.22));
        painter.drawLine(QPointF(x + s * 0.34, y + s * 0.23), QPointF(x + s * 0.66, y + s * 0.77));
        painter.drawLine(QPointF(x + s * 0.23, y + s * 0.34), QPointF(x + s * 0.77, y + s * 0.66));
        break;
    case AppIcon::External:
        painter.drawRect(QRectF(x + s * 0.18, y + s * 0.3, s * 0.5, s * 0.5));
        painter.drawLine(QPointF(x + s * 0.46, y + s * 0.54), QPointF(x + s * 0.82, y + s * 0.18));
        painter.drawPolyline(QPolygonF({QPointF(x + s * 0.62, y + s * 0.18),
                                        QPointF(x + s * 0.82, y + s * 0.18),
                                        QPointF(x + s * 0.82, y + s * 0.38)}));
        break;
    case AppIcon::Trash:
        painter.drawLine(QPointF(x + s * 0.2, y + s * 0.28), QPointF(x + s * 0.8, y + s * 0.28));
        painter.drawLine(QPointF(x + s * 0.28, y + s * 0.28), QPointF(x + s * 0.32, y + s * 0.82));
        painter.drawLine(QPointF(x + s * 0.72, y + s * 0.28), QPointF(x + s * 0.68, y + s * 0.82));
        painter.drawLine(QPointF(x + s * 0.32, y + s * 0.82), QPointF(x + s * 0.68, y + s * 0.82));
        painter.drawLine(QPointF(x + s * 0.4, y + s * 0.18), QPointF(x + s * 0.6, y + s * 0.18));
        break;
    case AppIcon::Stop:
        painter.setBrush(color);
        painter.drawRoundedRect(QRectF(x + s * 0.28, y + s * 0.28, s * 0.44, s * 0.44), 2, 2);
        break;
    case AppIcon::Newsroom:
        painter.drawRoundedRect(QRectF(x + s * 0.14, y + s * 0.22, s * 0.72, s * 0.56), 2, 2);
        painter.drawRect(QRectF(x + s * 0.22, y + s * 0.32, s * 0.24, s * 0.18));
        painter.drawLine(QPointF(x + s * 0.54, y + s * 0.34), QPointF(x + s * 0.78, y + s * 0.34));
        painter.drawLine(QPointF(x + s * 0.54, y + s * 0.46), QPointF(x + s * 0.78, y + s * 0.46));
        painter.drawLine(QPointF(x + s * 0.22, y + s * 0.60), QPointF(x + s * 0.78, y + s * 0.60));
        painter.drawLine(QPointF(x + s * 0.22, y + s * 0.70), QPointF(x + s * 0.62, y + s * 0.70));
        break;
    case AppIcon::Ai:
        painter.drawLine(QPointF(x + s * 0.5, y + s * 0.14), QPointF(x + s * 0.5, y + s * 0.86));
        painter.drawLine(QPointF(x + s * 0.14, y + s * 0.5), QPointF(x + s * 0.86, y + s * 0.5));
        painter.drawLine(QPointF(x + s * 0.25, y + s * 0.25), QPointF(x + s * 0.75, y + s * 0.75));
        painter.drawLine(QPointF(x + s * 0.75, y + s * 0.25), QPointF(x + s * 0.25, y + s * 0.75));
        break;
    }
}

} // namespace

QIcon IconFactory::icon(AppIcon icon, const QColor& color, int size)
{
    static QHash<QString, QIcon> cache;
    const QString key = QStringLiteral("%1-%2-%3").arg(static_cast<int>(icon)).arg(color.rgba()).arg(size);
    if (cache.contains(key))
        return cache.value(key);
    const int scale = 2;
    QPixmap pixmap(size * scale, size * scale);
    pixmap.setDevicePixelRatio(scale);
    pixmap.fill(Qt::transparent);
    QPainter painter(&pixmap);
    painter.setRenderHint(QPainter::Antialiasing);
    drawGlyph(painter, icon, QRectF(2, 2, size - 4, size - 4), color);
    painter.end();
    const QIcon result(pixmap);
    cache.insert(key, result);
    return result;
}

QIcon IconFactory::icon(AppIcon icon, int size)
{
    QColor color = QApplication::palette().color(QPalette::WindowText);
    return IconFactory::icon(icon, color, size);
}

QPixmap IconFactory::logo(int size)
{
    QPixmap pixmap(size, size);
    pixmap.fill(Qt::transparent);
    QPainter painter(&pixmap);
    painter.setRenderHint(QPainter::Antialiasing);
    const ThemeColors colors = Theme::colors(Settings::Theme::Dark);
    QPainterPath background;
    background.addRoundedRect(QRectF(1, 1, size - 2, size - 2), size * 0.24, size * 0.24);
    painter.fillPath(background, colors.accent);
    painter.setPen(QPen(colors.dark ? QColor(QStringLiteral("#101114")) : QColor(QStringLiteral("#ffffff")),
                        qMax(1.4, size * 0.055), Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    painter.setBrush(Qt::NoBrush);
    QPainterPath stroke;
    stroke.moveTo(size * 0.28, size * 0.68);
    stroke.lineTo(size * 0.42, size * 0.48);
    stroke.lineTo(size * 0.55, size * 0.58);
    stroke.lineTo(size * 0.74, size * 0.3);
    painter.drawPath(stroke);
    painter.setBrush(colors.dark ? QColor(QStringLiteral("#101114")) : QColor(QStringLiteral("#ffffff")));
    painter.drawEllipse(QPointF(size * 0.74, size * 0.3), size * 0.055, size * 0.055);
    painter.end();
    return pixmap;
}

QIcon IconFactory::appIcon()
{
    QIcon result;
    for (int size : {16, 24, 32, 48, 64, 128, 256})
        result.addPixmap(logo(size));
    return result;
}

QString IconFactory::iconName(AppIcon icon)
{
    switch (icon) {
    case AppIcon::Dashboard: return QStringLiteral("Dashboard");
    case AppIcon::Curriculum: return QStringLiteral("Curriculum");
    case AppIcon::Simulator: return QStringLiteral("Simulator");
    case AppIcon::StrategyLab: return QStringLiteral("Strategy Lab");
    case AppIcon::Research: return QStringLiteral("Research");
    case AppIcon::Datasets: return QStringLiteral("Datasets");
    case AppIcon::Projects: return QStringLiteral("Projects");
    case AppIcon::Certificates: return QStringLiteral("Certificates");
    case AppIcon::Newsroom: return QStringLiteral("Newsroom");
    case AppIcon::Ai: return QStringLiteral("AI");
    case AppIcon::Assistant: return QStringLiteral("AI Assistant");
    case AppIcon::Settings: return QStringLiteral("Settings");
    default: return QStringLiteral("Action");
    }
}

} // namespace quanta::desktop