#include "ui/Theme.h"

#include <QApplication>
#include <QFont>
#include <QPalette>
#include <QStyleFactory>

namespace quanta::desktop {

bool Theme::systemPrefersDark()
{
    const QPalette palette = QApplication::palette();
    return palette.color(QPalette::Window).lightness() < 128;
}

ThemeColors Theme::colors(Settings::Theme theme)
{
    const bool dark = theme == Settings::Theme::Dark
        || (theme == Settings::Theme::System && systemPrefersDark());
    ThemeColors result;
    result.dark = dark;
    if (dark) {
        result.background = QColor(QStringLiteral("#141518"));
        result.surface = QColor(QStringLiteral("#1c1d22"));
        result.surfaceAlt = QColor(QStringLiteral("#22242a"));
        result.sidebar = QColor(QStringLiteral("#101114"));
        result.text = QColor(QStringLiteral("#f0f1f3"));
        result.muted = QColor(QStringLiteral("#9ea3ac"));
        result.border = QColor(QStringLiteral("#2a2d34"));
        result.accent = QColor(QStringLiteral("#3ec893"));
        result.accentHover = QColor(QStringLiteral("#56d69e"));
        result.accentSoft = QColor(QStringLiteral("#1b2621"));
        result.negative = QColor(QStringLiteral("#e69ca7"));
        result.warning = QColor(QStringLiteral("#e3b341"));
        result.positive = result.accent;
    } else {
        result.background = QColor(QStringLiteral("#ffffff"));
        result.surface = QColor(QStringLiteral("#f8faf8"));
        result.surfaceAlt = QColor(QStringLiteral("#f1f5ed"));
        result.sidebar = QColor(QStringLiteral("#f8f9f7"));
        result.text = QColor(QStringLiteral("#28342f"));
        result.muted = QColor(QStringLiteral("#6d776f"));
        result.border = QColor(QStringLiteral("#e7eae5"));
        result.accent = QColor(QStringLiteral("#295b48"));
        result.accentHover = QColor(QStringLiteral("#1e4939"));
        result.accentSoft = QColor(QStringLiteral("#eaf0e9"));
        result.negative = QColor(QStringLiteral("#b76070"));
        result.warning = QColor(QStringLiteral("#9a6700"));
        result.positive = result.accent;
    }
    return result;
}

void Theme::apply(QApplication* application, Settings::Theme theme)
{
    if (!application)
        return;
    const ThemeColors c = colors(theme);
    application->setStyle(QStyleFactory::create(QStringLiteral("Fusion")));
    QPalette palette;
    palette.setColor(QPalette::Window, c.background);
    palette.setColor(QPalette::WindowText, c.text);
    palette.setColor(QPalette::Base, c.background);
    palette.setColor(QPalette::AlternateBase, c.surface);
    palette.setColor(QPalette::ToolTipBase, c.surface);
    palette.setColor(QPalette::ToolTipText, c.text);
    palette.setColor(QPalette::Text, c.text);
    palette.setColor(QPalette::Button, c.surface);
    palette.setColor(QPalette::ButtonText, c.text);
    palette.setColor(QPalette::BrightText, c.negative);
    palette.setColor(QPalette::Link, c.accent);
    palette.setColor(QPalette::Highlight, c.accent);
    palette.setColor(QPalette::HighlightedText, c.dark ? QColor(QStringLiteral("#101114")) : QColor(QStringLiteral("#ffffff")));
    palette.setColor(QPalette::PlaceholderText, c.muted);
    palette.setColor(QPalette::Disabled, QPalette::Text, c.muted);
    palette.setColor(QPalette::Disabled, QPalette::ButtonText, c.muted);
    application->setPalette(palette);

    QFont font = application->font();
#if defined(Q_OS_WIN)
    font.setFamily(QStringLiteral("Segoe UI"));
#elif defined(Q_OS_MACOS)
    font.setFamily(QStringLiteral("SF Pro Text"));
#else
    font.setFamily(QStringLiteral("Inter"));
#endif
    font.setPointSizeF(10.0);
    application->setFont(font);
    application->setStyleSheet(styleSheet(c));
}

QString Theme::styleSheet(const ThemeColors& c)
{
    const QString bg = c.background.name();
    const QString surface = c.surface.name();
    const QString alt = c.surfaceAlt.name();
    const QString sidebar = c.sidebar.name();
    const QString text = c.text.name();
    const QString muted = c.muted.name();
    const QString border = c.border.name();
    const QString accent = c.accent.name();
    const QString accentHover = c.accentHover.name();
    const QString accentSoft = c.accentSoft.name();
    const QString negative = c.negative.name();
    const QString warning = c.warning.name();
    const QString selection = c.dark ? QStringLiteral("#142c23") : QStringLiteral("#eaf0e9");

    return QStringLiteral(R"QSS(
* { outline: none; }
QWidget { color: %TEXT%; }
QMainWindow, QDialog { background: %BG%; }
QWidget#Sidebar { background: %SIDEBAR%; border-right: 1px solid %BORDER%; }
QWidget#TopBar { background: %BG%; border-bottom: 1px solid %BORDER%; }
QWidget#BreadcrumbBar { background: %BG%; border-bottom: 1px solid %BORDER%; }
QWidget#StatusBar { background: %SURFACE%; border-top: 1px solid %BORDER%; }
QWidget#Page { background: %BG%; }
QFrame[role="card"] { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: 10px; }
QFrame[role="panel"] { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: 8px; }
QFrame[role="separator"] { background: %BORDER%; max-height: 1px; min-height: 1px; border: none; }
QLabel { background: transparent; }
QLabel[role="h1"] { font-size: 25px; font-weight: 650; color: %TEXT%; }
QLabel[role="h2"] { font-size: 18px; font-weight: 600; color: %TEXT%; }
QLabel[role="h3"] { font-size: 14px; font-weight: 600; color: %TEXT%; }
QLabel[role="muted"] { color: %MUTED%; }
QLabel[role="metric"] { font-size: 26px; font-weight: 650; color: %TEXT%; }
QLabel[role="mono"] { font-family: "JetBrains Mono", "Cascadia Mono", "Menlo", "DejaVu Sans Mono", monospace; font-size: 11px; }
QLabel[role="positive"] { color: %ACCENT%; font-weight: 600; }
QLabel[role="negative"] { color: %NEGATIVE%; font-weight: 600; }
QLabel[role="warning"] { color: %WARNING%; }
QLabel[role="badge"] { background: %ACCENTSOFT%; color: %ACCENT%; border-radius: 9px; padding: 2px 9px; font-size: 10px; font-weight: 600; }
QLabel[role="badgeMuted"] { background: %ALT%; color: %MUTED%; border-radius: 9px; padding: 2px 9px; font-size: 10px; }
QPushButton { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: 7px; padding: 6px 13px; color: %TEXT%; }
QPushButton:hover { background: %ALT%; border-color: %MUTED%; }
QPushButton:pressed { background: %ACCENTSOFT%; }
QPushButton:disabled { color: %MUTED%; background: %SURFACE%; }
QPushButton#Primary { background: %ACCENT%; border: 1px solid %ACCENT%; color: %ONDARK%; font-weight: 600; }
QPushButton#Primary:hover { background: %ACCENTHOVER%; border-color: %ACCENTHOVER%; }
QPushButton#Danger { color: %NEGATIVE%; border-color: %NEGATIVE%; background: transparent; }
QPushButton#Ghost { background: transparent; border-color: transparent; color: %MUTED%; padding: 5px 9px; }
QPushButton#Ghost:hover { color: %TEXT%; background: %ALT%; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: 7px; padding: 5px; color: %MUTED%; }
QToolButton:hover { background: %ALT%; color: %TEXT%; }
QToolButton:checked { background: %ACCENTSOFT%; color: %ACCENT%; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QPlainTextEdit, QTextEdit {
    background: %BG%; border: 1px solid %BORDER%; border-radius: 7px; padding: 5px 8px; color: %TEXT%; selection-background-color: %ACCENT%; selection-color: %ONDARK%;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus { border-color: %ACCENT%; }
QLineEdit:disabled, QComboBox:disabled { color: %MUTED%; background: %SURFACE%; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: %SURFACE%; border: 1px solid %BORDER%; selection-background-color: %ACCENTSOFT%; selection-color: %TEXT%; }
QCheckBox, QRadioButton { spacing: 7px; color: %TEXT%; }
QCheckBox::indicator, QRadioButton::indicator { width: 15px; height: 15px; border: 1px solid %BORDER%; background: %BG%; border-radius: 3px; }
QCheckBox::indicator:checked { background: %ACCENT%; border-color: %ACCENT%; }
QRadioButton::indicator { border-radius: 8px; }
QRadioButton::indicator:checked { background: %ACCENT%; border: 3px solid %BG%; }
QTabWidget::pane { border: 1px solid %BORDER%; border-radius: 8px; background: %SURFACE%; top: -1px; }
QTabBar::tab { background: transparent; color: %MUTED%; padding: 7px 14px; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: %TEXT%; border-bottom: 2px solid %ACCENT%; }
QTabBar::tab:hover { color: %TEXT%; }
QTableWidget, QTableView, QTreeView, QListView { background: %SURFACE%; alternate-background-color: %BG%; border: 1px solid %BORDER%; border-radius: 8px; gridline-color: %BORDER%; selection-background-color: %ACCENTSOFT%; selection-color: %TEXT%; }
QHeaderView::section { background: %SURFACE%; color: %MUTED%; border: none; border-bottom: 1px solid %BORDER%; padding: 5px 7px; font-size: 10px; font-weight: 600; }
QTableWidget::item { padding: 3px 5px; }
QTreeView::item, QListView::item { padding: 4px 6px; }
QListWidget#NavList { background: transparent; border: none; outline: none; }
QListWidget#NavList::item { border-radius: 7px; padding: 8px 9px; margin: 1px 7px; color: %MUTED%; }
QListWidget#NavList::item:hover { background: %ALT%; color: %TEXT%; }
QListWidget#NavList::item:selected { background: %ACCENTSOFT%; color: %ACCENT%; font-weight: 600; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: %BORDER%; min-height: 28px; border-radius: 5px; }
QScrollBar::handle:vertical:hover { background: %MUTED%; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: %BORDER%; min-width: 28px; border-radius: 5px; }
QProgressBar { background: %ALT%; border: none; border-radius: 4px; height: 8px; text-align: center; color: transparent; }
QProgressBar::chunk { background: %ACCENT%; border-radius: 4px; }
QMenu { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: 8px; padding: 5px; }
QMenu::item { padding: 6px 22px 6px 12px; border-radius: 5px; }
QMenu::item:selected { background: %ACCENTSOFT%; color: %TEXT%; }
QMenu::separator { height: 1px; background: %BORDER%; margin: 4px 8px; }
QToolTip { background: %SURFACE%; color: %TEXT%; border: 1px solid %BORDER%; padding: 5px 8px; border-radius: 5px; }
QSplitter::handle { background: %BORDER%; width: 1px; height: 1px; }
QDockWidget { color: %TEXT%; titlebar-close-icon: none; titlebar-normal-icon: none; }
QDockWidget::title { background: %SURFACE%; padding: 6px 9px; border-bottom: 1px solid %BORDER%; }
QTextBrowser, QTextEdit#Reader { background: %BG%; border: none; }
QTextBrowser a { color: %ACCENT%; }
QStatusBar { background: %SURFACE%; border-top: 1px solid %BORDER%; color: %MUTED%; }
QStatusBar::item { border: none; }
QGroupBox { border: 1px solid %BORDER%; border-radius: 8px; margin-top: 10px; padding-top: 12px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: %MUTED%; }
QTextEdit#Chat { background: %BG%; border: 1px solid %BORDER%; border-radius: 8px; }
QFrame#AssistantHeader { background: %SURFACE%; border-bottom: 1px solid %BORDER%; }
QFrame#OrderPanel { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: 9px; }
QFrame#Toast { background: %SURFACE%; border: 1px solid %BORDER%; border-radius: 9px; }
QLabel#Link { color: %ACCENT%; }
)QSS")
        .replace(QStringLiteral("%BG%"), bg)
        .replace(QStringLiteral("%SURFACE%"), surface)
        .replace(QStringLiteral("%ALT%"), alt)
        .replace(QStringLiteral("%SIDEBAR%"), sidebar)
        .replace(QStringLiteral("%TEXT%"), text)
        .replace(QStringLiteral("%MUTED%"), muted)
        .replace(QStringLiteral("%BORDER%"), border)
        .replace(QStringLiteral("%ACCENT%"), accent)
        .replace(QStringLiteral("%ACCENTHOVER%"), accentHover)
        .replace(QStringLiteral("%ACCENTSOFT%"), accentSoft)
        .replace(QStringLiteral("%NEGATIVE%"), negative)
        .replace(QStringLiteral("%WARNING%"), warning)
        .replace(QStringLiteral("%SELECTION%"), selection)
        .replace(QStringLiteral("%ONDARK%"), c.dark ? QStringLiteral("#101114") : QStringLiteral("#ffffff"));
}

} // namespace quanta::desktop