#pragma once

#include <QByteArray>
#include <QString>
#include <QStringList>

namespace quanta::desktop {

class Archive
{
public:
    static bool createZip(const QString& zipPath, const QString& sourceDirectory,
                          QStringList* skipped = nullptr, QString* error = nullptr);
    static bool extractZip(const QString& zipPath, const QString& destinationDirectory,
                           QString* error = nullptr, qint64 maxTotalBytes = 1024LL * 1024 * 1024);
    static QStringList entries(const QString& zipPath, QString* error = nullptr);
    static bool readEntry(const QString& zipPath, const QString& entry, QByteArray* data,
                          QString* error = nullptr, qint64 maxBytes = 4 * 1024 * 1024);

    static bool isSafeEntryPath(const QString& entry, QString* reason = nullptr);
};

} // namespace quanta::desktop