#include "ui/Theme.h"

#include "ui/DesignTokens.h"

#include <QApplication>
#include <QFont>
#include <QFontDatabase>
#include <QPalette>
#include <QStringList>
#include <QStyleFactory>

#include <cstddef>

namespace quanta::desktop {

namespace {

QColor token(const char* value)
{
    return QColor(QLatin1String(value));
}

ThemeColors fromPalette(const tokens::Palette& palette, bool dark)
{
    ThemeColors result;
    result.dark = dark;
    result.background = token(palette.bg);
    result.surface = token(palette.surface);
    result.surfaceAlt = token(palette.surfaceSunken);
    result.surfaceRaised = token(palette.surfaceRaised);
    result.sidebar = token(palette.sidebar);
    result.text = token(palette.text);
    result.secondary = token(palette.secondary);
    result.muted = token(palette.muted);
    result.textOnPrimary = token(palette.textOnPrimary);
    result.border = token(palette.border);
    result.borderStrong = token(palette.borderStrong);
    result.hover = token(palette.hover);
    result.hoverStrong = token(palette.hoverStrong);
    result.selected = token(palette.selected);
    result.focusRing = token(palette.focusRing);
    result.accent = token(palette.primary);
    result.accentHover = token(palette.primaryHover);
    result.accentActive = token(palette.primaryActive);
    result.accentSoft = token(palette.primarySoft);
    result.accentSoftBorder = token(palette.primarySoftBorder);
    result.positive = token(palette.positive);
    result.positiveSoft = token(palette.positiveSoft);
    result.negative = token(palette.negative);
    result.negativeSoft = token(palette.negativeSoft);
    result.warning = token(palette.warning);
    result.warningSoft = token(palette.warningSoft);
    result.info = token(palette.info);
    return result;
}

/// Light until `apply()` says otherwise, so that anything painted before the
/// first theme is installed still uses token colours rather than Qt defaults.
ThemeColors& liveColors()
{
    static ThemeColors value = fromPalette(tokens::kLight, false);
    return value;
}

template <std::size_t N>
QStringList familyList(const char* const (&families)[N])
{
    QStringList result;
    for (const char* family : families)
        result << QString::fromLatin1(family);
    return result;
}

QString px(int value)
{
    return QStringLiteral("%1px").arg(value);
}

/// The pill token is 999px, which is how the web asks for "fully rounded".
/// Qt instead drops a radius that overflows its box back to zero, so a badge
/// asking for 999px comes out square. Cap it at half the badge's own height.
QString pillRadius(int textPx, int verticalPadding)
{
    const int height = qRound(textPx * tokens::kLeadingSnug) + 2 * verticalPadding;
    return px(qMin(tokens::kRadiusPill, height / 2));
}

} // namespace

bool Theme::systemPrefersDark()
{
    const QPalette palette = QApplication::palette();
    return palette.color(QPalette::Window).lightness() < 128;
}

ThemeColors Theme::colors(Settings::Theme theme)
{
    const bool dark = theme == Settings::Theme::Dark
        || (theme == Settings::Theme::System && systemPrefersDark());
    return fromPalette(dark ? tokens::kDark : tokens::kLight, dark);
}

const ThemeColors& Theme::current()
{
    return liveColors();
}

QFont Theme::monoFont(int pixelSize)
{
    QFont font;
    QStringList families = familyList(tokens::kFontMono);
    // Last resort: whatever this machine calls its fixed-pitch face. Neither
    // IBM Plex Mono nor the web's fallbacks are bundled with the desktop.
    families << QFontDatabase::systemFont(QFontDatabase::FixedFont).family();
    font.setFamilies(families);
    font.setStyleHint(QFont::Monospace);
    font.setFixedPitch(true);
    font.setPixelSize(qMax(pixelSize, tokens::kMinimumTextPx));
    return font;
}

void Theme::apply(QApplication* application, Settings::Theme theme)
{
    if (!application)
        return;
    const ThemeColors c = colors(theme);
    liveColors() = c;
    application->setStyle(QStyleFactory::create(QStringLiteral("Fusion")));
    QPalette palette;
    palette.setColor(QPalette::Window, c.background);
    palette.setColor(QPalette::WindowText, c.text);
    palette.setColor(QPalette::Base, c.surface);
    palette.setColor(QPalette::AlternateBase, c.surfaceAlt);
    palette.setColor(QPalette::ToolTipBase, c.surfaceRaised);
    palette.setColor(QPalette::ToolTipText, c.text);
    palette.setColor(QPalette::Text, c.text);
    palette.setColor(QPalette::Button, c.surface);
    palette.setColor(QPalette::ButtonText, c.text);
    palette.setColor(QPalette::BrightText, c.negative);
    palette.setColor(QPalette::Mid, c.border);
    palette.setColor(QPalette::Link, c.accent);
    palette.setColor(QPalette::Highlight, c.accent);
    palette.setColor(QPalette::HighlightedText, c.textOnPrimary);
    palette.setColor(QPalette::PlaceholderText, c.muted);
    palette.setColor(QPalette::Disabled, QPalette::Text, c.muted);
    palette.setColor(QPalette::Disabled, QPalette::ButtonText, c.muted);
    application->setPalette(palette);

    QFont font = application->font();
    QStringList families = familyList(tokens::kFontSans);
#if defined(Q_OS_MACOS)
    // Inter is not bundled, and the web's remaining fallbacks are Windows
    // faces, so macOS would otherwise land on Qt's default rather than the
    // system interface font.
    families << QStringLiteral("SF Pro Text");
#endif
    font.setFamilies(families);
    // Sizes are set in pixels throughout, because the type scale is defined in
    // pixels and a point size would land somewhere else on every DPI.
    font.setPixelSize(tokens::kTextSm);
    application->setFont(font);
    application->setStyleSheet(styleSheet(c));
}

QString Theme::styleSheet(const ThemeColors& c)
{
    return QStringLiteral(R"QSS(
* { outline: none; }
QWidget { color: %TEXT%; }
QMainWindow, QDialog { background: %BG%; }
QWidget#Sidebar { background: %SIDEBAR%; border-right: 1px solid %BORDER%; }
QWidget#TopBar { background: %BG%; border-bottom: 1px solid %BORDER%; }
QWidget#BreadcrumbBar { background: %BG%; border-bottom: 1px solid %BORDER%; }
QWidget#StatusBar { background: %SURFACE%; border-top: 1px solid %BORDER%; }
QWidget#Page { background: %BG%; }
QFrame[role="card"] { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: %RADIUSLG%; }
QFrame[role="panel"] { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: %RADIUSLG%; }
QFrame[role="separator"] { background: %BORDER%; max-height: 1px; min-height: 1px; border: none; }
QLabel { background: transparent; }
QLabel[role="h1"] { font-size: %TEXT2XL%; font-weight: %WTITLE%; color: %TEXT%; }
QLabel[role="h2"] { font-size: %TEXTLG%; font-weight: %WSEMIBOLD%; color: %TEXT%; }
QLabel[role="h3"] { font-size: %TEXTSM%; font-weight: %WSEMIBOLD%; color: %TEXT%; }
QLabel[role="muted"] { color: %MUTED%; }
QLabel[role="metric"] { font-family: %FONTMONO%; font-size: %TEXT2XL%; font-weight: %WTITLE%; color: %TEXT%; }
QLabel[role="mono"] { font-family: %FONTMONO%; font-size: %TEXTXS%; font-weight: %WNUMERIC%; }
QLabel[role="positive"] { color: %POSITIVE%; font-weight: %WSEMIBOLD%; }
QLabel[role="negative"] { color: %NEGATIVE%; font-weight: %WSEMIBOLD%; }
QLabel[role="warning"] { color: %WARNING%; }
/* A QLabel rounds its background only when it also has a border, so these two
   carry the web's soft border rather than losing their pill shape. */
QLabel[role="badge"] { background-color: %ACCENTSOFT%; color: %ACCENT%; border: 1px solid %ACCENTSOFTBORDER%; border-radius: %RADIUSPILL%; padding: 2px 9px; font-size: %TEXTXS%; font-weight: %WSEMIBOLD%; }
QLabel[role="badgeMuted"] { background-color: %ALT%; color: %SECONDARY%; border: 1px solid %BORDER%; border-radius: %RADIUSPILL%; padding: 2px 9px; font-size: %TEXTXS%; }
QPushButton { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: %RADIUS%; padding: 6px %SPACE3%; color: %TEXT%; }
QPushButton:hover { background: %HOVER%; border-color: %BORDERSTRONG%; }
QPushButton:pressed { background: %HOVERSTRONG%; }
QPushButton:disabled { color: %MUTED%; background: %SURFACE%; }
QPushButton#Primary { background: %ACCENT%; border: 1px solid %ACCENT%; color: %ONPRIMARY%; font-weight: %WSEMIBOLD%; }
QPushButton#Primary:hover { background: %ACCENTHOVER%; border-color: %ACCENTHOVER%; }
QPushButton#Primary:pressed { background: %ACCENTACTIVE%; border-color: %ACCENTACTIVE%; }
QPushButton#Danger { color: %NEGATIVE%; border-color: %NEGATIVE%; background: transparent; }
QPushButton#Danger:hover { background: %NEGATIVESOFT%; }
QPushButton#Ghost { background: transparent; border-color: transparent; color: %SECONDARY%; padding: 5px 9px; }
QPushButton#Ghost:hover { color: %TEXT%; background: %HOVER%; }
QPushButton:focus { border-color: %FOCUS%; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: %RADIUS%; padding: 5px; color: %SECONDARY%; }
QToolButton:hover { background: %HOVER%; color: %TEXT%; }
QToolButton:checked { background: %ACCENTSOFT%; color: %ACCENT%; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QPlainTextEdit, QTextEdit {
    background: %SURFACE%; border: 1px solid %BORDER%; border-radius: %RADIUS%; padding: 5px %SPACE2%; color: %TEXT%; selection-background-color: %ACCENT%; selection-color: %ONPRIMARY%;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus { border-color: %FOCUS%; }
QLineEdit:disabled, QComboBox:disabled { color: %MUTED%; background: %ALT%; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: %RAISED%; border: 1px solid %BORDER%; selection-background-color: %SELECTED%; selection-color: %TEXT%; }
QCheckBox, QRadioButton { spacing: 7px; color: %TEXT%; }
QCheckBox::indicator, QRadioButton::indicator { width: 15px; height: 15px; border: 1px solid %BORDERSTRONG%; background: %SURFACE%; border-radius: %RADIUSSM%; }
QCheckBox::indicator:checked { background: %ACCENT%; border-color: %ACCENT%; }
QRadioButton::indicator { border-radius: 8px; }
QRadioButton::indicator:checked { background: %ACCENT%; border: 3px solid %SURFACE%; }
QTabWidget::pane { border: 1px solid %BORDER%; border-radius: %RADIUSLG%; background: %SURFACE%; top: -1px; }
QTabBar::tab { background: transparent; color: %SECONDARY%; padding: 7px 14px; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: %TEXT%; border-bottom: 2px solid %ACCENT%; }
QTabBar::tab:hover { color: %TEXT%; }
QTableWidget, QTableView, QTreeView, QListView { background: %SURFACE%; alternate-background-color: %ALT%; border: 1px solid %BORDER%; border-radius: %RADIUSLG%; gridline-color: %BORDER%; selection-background-color: %SELECTED%; selection-color: %TEXT%; }
QHeaderView::section { background: %ALT%; color: %SECONDARY%; border: none; border-bottom: 1px solid %BORDER%; padding: 5px 7px; font-size: %TEXTXS%; font-weight: %WSEMIBOLD%; }
QTableWidget::item { padding: 3px 5px; }
QTreeView::item, QListView::item { padding: 4px 6px; }
QListWidget#NavList { background: transparent; border: none; outline: none; }
QListWidget#NavList::item { border-radius: %RADIUS%; padding: 8px 9px; margin: 1px 7px; color: %SECONDARY%; }
QListWidget#NavList::item:hover { background: %HOVER%; color: %TEXT%; }
QListWidget#NavList::item:selected { background: %SELECTED%; color: %ACCENT%; font-weight: %WSEMIBOLD%; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: %BORDERSTRONG%; min-height: 28px; border-radius: %RADIUS%; }
QScrollBar::handle:vertical:hover { background: %MUTED%; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: %BORDERSTRONG%; min-width: 28px; border-radius: %RADIUS%; }
QProgressBar { background: %ALT%; border: none; border-radius: %RADIUSSM%; height: 8px; text-align: center; color: transparent; }
QProgressBar::chunk { background: %ACCENT%; border-radius: %RADIUSSM%; }
QMenu { background: %RAISED%; border: 1px solid %BORDER%; border-radius: %RADIUSLG%; padding: 5px; }
QMenu::item { padding: 6px 22px 6px 12px; border-radius: %RADIUSSM%; }
QMenu::item:selected { background: %SELECTED%; color: %TEXT%; }
QMenu::separator { height: 1px; background: %BORDER%; margin: 4px 8px; }
QToolTip { background: %RAISED%; color: %TEXT%; border: 1px solid %BORDER%; padding: 5px 8px; border-radius: %RADIUS%; }
QSplitter::handle { background: %BORDER%; width: 1px; height: 1px; }
QDockWidget { color: %TEXT%; titlebar-close-icon: none; titlebar-normal-icon: none; }
QDockWidget::title { background: %SURFACE%; padding: 6px 9px; border-bottom: 1px solid %BORDER%; }
QTextBrowser, QTextEdit#Reader { background: %SURFACE%; border: none; }
QTextBrowser a { color: %ACCENT%; }
QStatusBar { background: %SURFACE%; border-top: 1px solid %BORDER%; color: %SECONDARY%; }
QStatusBar::item { border: none; }
QGroupBox { border: 1px solid %BORDER%; border-radius: %RADIUSLG%; margin-top: 10px; padding-top: 12px; font-weight: %WSEMIBOLD%; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: %SECONDARY%; }
QTextEdit#Chat { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: %RADIUSLG%; }
QFrame#AssistantHeader { background: %SURFACE%; border-bottom: 1px solid %BORDER%; }
QFrame#OrderPanel { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: %RADIUSLG%; }
QFrame#Toast { background: %RAISED%; border: 1px solid %BORDER%; border-radius: %RADIUSLG%; }
QLabel#Link { color: %ACCENT%; }
)QSS")
        .replace(QStringLiteral("%BG%"), c.background.name())
        .replace(QStringLiteral("%SURFACE%"), c.surface.name())
        .replace(QStringLiteral("%ALT%"), c.surfaceAlt.name())
        .replace(QStringLiteral("%RAISED%"), c.surfaceRaised.name())
        .replace(QStringLiteral("%SIDEBAR%"), c.sidebar.name())
        .replace(QStringLiteral("%TEXT2XL%"), px(tokens::kText2xl))
        .replace(QStringLiteral("%TEXTXS%"), px(tokens::kTextXs))
        .replace(QStringLiteral("%TEXTSM%"), px(tokens::kTextSm))
        .replace(QStringLiteral("%TEXTLG%"), px(tokens::kTextLg))
        .replace(QStringLiteral("%TEXT%"), c.text.name())
        .replace(QStringLiteral("%SECONDARY%"), c.secondary.name())
        .replace(QStringLiteral("%MUTED%"), c.muted.name())
        .replace(QStringLiteral("%ONPRIMARY%"), c.textOnPrimary.name())
        .replace(QStringLiteral("%BORDERSTRONG%"), c.borderStrong.name())
        .replace(QStringLiteral("%BORDER%"), c.border.name())
        .replace(QStringLiteral("%HOVERSTRONG%"), c.hoverStrong.name())
        .replace(QStringLiteral("%HOVER%"), c.hover.name())
        .replace(QStringLiteral("%SELECTED%"), c.selected.name())
        .replace(QStringLiteral("%FOCUS%"), c.focusRing.name())
        .replace(QStringLiteral("%ACCENTHOVER%"), c.accentHover.name())
        .replace(QStringLiteral("%ACCENTACTIVE%"), c.accentActive.name())
        .replace(QStringLiteral("%ACCENTSOFTBORDER%"), c.accentSoftBorder.name())
        .replace(QStringLiteral("%ACCENTSOFT%"), c.accentSoft.name())
        .replace(QStringLiteral("%ACCENT%"), c.accent.name())
        .replace(QStringLiteral("%POSITIVE%"), c.positive.name())
        .replace(QStringLiteral("%NEGATIVESOFT%"), c.negativeSoft.name())
        .replace(QStringLiteral("%NEGATIVE%"), c.negative.name())
        .replace(QStringLiteral("%WARNING%"), c.warning.name())
        .replace(QStringLiteral("%RADIUSSM%"), px(tokens::kRadiusSm))
        .replace(QStringLiteral("%RADIUSLG%"), px(tokens::kRadiusLg))
        .replace(QStringLiteral("%RADIUSPILL%"), pillRadius(tokens::kTextXs, 2))
        .replace(QStringLiteral("%RADIUS%"), px(tokens::kRadius))
        .replace(QStringLiteral("%SPACE2%"), px(tokens::kSpace2))
        .replace(QStringLiteral("%SPACE3%"), px(tokens::kSpace3))
        .replace(QStringLiteral("%WTITLE%"), QString::number(tokens::kWeightTitle))
        .replace(QStringLiteral("%WSEMIBOLD%"), QString::number(tokens::kWeightSemibold))
        .replace(QStringLiteral("%WNUMERIC%"), QString::number(tokens::kWeightNumeric))
        .replace(QStringLiteral("%FONTMONO%"),
                 QStringLiteral("\"%1\"").arg(familyList(tokens::kFontMono).join(QStringLiteral("\", \""))));
}

} // namespace quanta::desktop
