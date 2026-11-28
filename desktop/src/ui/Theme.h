#pragma once

#include "settings/Settings.h"

#include <QColor>
#include <QString>

class QApplication;

namespace quanta::desktop {

struct ThemeColors
{
    QColor background;
    QColor surface;
    QColor surfaceAlt;
    QColor sidebar;
    QColor text;
    QColor muted;
    QColor border;
    QColor accent;
    QColor accentHover;
    QColor accentSoft;
    QColor negative;
    QColor warning;
    QColor positive;
    bool dark = false;
};

class Theme
{
public:
    static ThemeColors colors(Settings::Theme theme);
    static void apply(QApplication* application, Settings::Theme theme);
    static QString styleSheet(const ThemeColors& colors);
    static bool systemPrefersDark();
};

} // namespace quanta::desktop