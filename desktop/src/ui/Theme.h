#pragma once

#include "settings/Settings.h"

#include <QColor>
#include <QString>

class QApplication;
class QFont;

namespace quanta::desktop {

/// The palette of one theme, taken from the generated `DesignTokens.h` so the
/// desktop and the web product cannot drift apart. Field names follow the web's
/// semantic token names; `accent` keeps its older name because many pages read
/// it, and it maps to the web's `--primary`.
struct ThemeColors
{
    QColor background;
    QColor surface;
    QColor surfaceAlt;
    QColor surfaceRaised;
    QColor sidebar;
    QColor text;
    QColor secondary;
    QColor muted;
    QColor textOnPrimary;
    QColor border;
    QColor borderStrong;
    QColor hover;
    QColor hoverStrong;
    QColor selected;
    QColor focusRing;
    QColor accent;
    QColor accentHover;
    QColor accentActive;
    QColor accentSoft;
    QColor accentSoftBorder;
    QColor positive;
    QColor positiveSoft;
    QColor negative;
    QColor negativeSoft;
    QColor warning;
    QColor warningSoft;
    QColor info;
    bool dark = false;
};

class Theme
{
public:
    static ThemeColors colors(Settings::Theme theme);
    static void apply(QApplication* application, Settings::Theme theme);
    static QString styleSheet(const ThemeColors& colors);
    static bool systemPrefersDark();

    /// The palette of the theme `apply()` last installed. Painted widgets and
    /// item colours need the live theme but have no route to Settings, and a
    /// value captured at static-initialisation time would be the wrong theme.
    static const ThemeColors& current();

    /// Figures and code: the web sets these in a monospace face with the same
    /// scale, and tables only line up if the digits are the same width.
    static QFont monoFont(int pixelSize);
};

} // namespace quanta::desktop
