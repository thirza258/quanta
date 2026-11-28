#include "system/CrashRecovery.h"

#include "app/Paths.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"

#include <QDir>
#include <QFile>
#include <QFileInfo>

namespace quanta::desktop {

CrashRecovery::CrashRecovery(QObject* parent)
    : QObject(parent)
{
}

void CrashRecovery::setWorkspaceRoot(const QString& root)
{
    m_root = root;
    Paths::ensureDir(directory());
    emit changed();
}

QString CrashRecovery::directory() const
{
    if (m_root.isEmpty())
        return Paths::recoveryDir(Paths::defaultWorkspace());
    return Paths::recoveryDir(m_root);
}

bool CrashRecovery::stash(const QString& key, const QString& title, const QString& kind,
                          const QJsonObject& payload)
{
    const QString safe = JsonUtil::safeFileName(key, QStringLiteral("draft"));
    const QJsonObject record{
        {QStringLiteral("key"), safe},
        {QStringLiteral("title"), title},
        {QStringLiteral("kind"), kind},
        {QStringLiteral("updated_at"), JsonUtil::nowIso()},
        {QStringLiteral("payload"), payload},
    };
    QString error;
    const bool ok = JsonUtil::writeFile(QDir(directory()).filePath(safe + QStringLiteral(".recovery.json")),
                                        record, &error);
    if (!ok)
        Logger::warning(QStringLiteral("recovery"), QStringLiteral("Unable to stash a recovery draft."),
                        {{QStringLiteral("reason"), error}});
    return ok;
}

bool CrashRecovery::remove(const QString& key)
{
    const QString safe = JsonUtil::safeFileName(key, QStringLiteral("draft"));
    const bool removed = QFile::remove(QDir(directory()).filePath(safe + QStringLiteral(".recovery.json")));
    if (removed)
        emit changed();
    return removed;
}

QVector<RecoveryItem> CrashRecovery::items() const
{
    QVector<RecoveryItem> result;
    const QDir dir(directory());
    const QFileInfoList files = dir.entryInfoList({QStringLiteral("*.recovery.json")}, QDir::Files,
                                                  QDir::Time);
    for (const QFileInfo& file : files) {
        QJsonDocument document;
        if (!JsonUtil::readFile(file.absoluteFilePath(), &document))
            continue;
        const QJsonObject object = document.object();
        RecoveryItem item;
        item.key = JsonUtil::stringOr(object.value(QStringLiteral("key")));
        item.title = JsonUtil::stringOr(object.value(QStringLiteral("title")));
        item.kind = JsonUtil::stringOr(object.value(QStringLiteral("kind")));
        item.updatedAt = JsonUtil::stringOr(object.value(QStringLiteral("updated_at")));
        item.payload = object.value(QStringLiteral("payload")).toObject();
        if (!item.key.isEmpty())
            result.append(item);
    }
    return result;
}

void CrashRecovery::clearAll()
{
    const QDir dir(directory());
    const QFileInfoList files = dir.entryInfoList({QStringLiteral("*.recovery.json")}, QDir::Files);
    for (const QFileInfo& file : files)
        QFile::remove(file.absoluteFilePath());
    emit changed();
}

} // namespace quanta::desktop