#pragma once

#include <QColor>
#include <QIcon>
#include <QPixmap>
#include <QString>

namespace quanta::desktop {

enum class AppIcon {
    Dashboard,
    Curriculum,
    Simulator,
    StrategyLab,
    Research,
    Datasets,
    Projects,
    Certificates,
    Newsroom,
    Ai,
    Assistant,
    Settings,
    Search,
    Sync,
    Back,
    Forward,
    Play,
    Build,
    Plus,
    Download,
    Close,
    Check,
    Offline,
    Cloud,
    Warning,
    Command,
    External,
    Trash,
    Stop,
};

class IconFactory
{
public:
    static QIcon icon(AppIcon icon, const QColor& color, int size = 20);
    static QIcon icon(AppIcon icon, int size = 20);
    static QPixmap logo(int size);
    static QIcon appIcon();
    static QString iconName(AppIcon icon);
};

} // namespace quanta::desktop