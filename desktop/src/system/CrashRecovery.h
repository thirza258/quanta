#pragma once

#include <QJsonObject>
#include <QObject>
#include <QString>
#include <QVector>

namespace quanta::desktop {

struct RecoveryItem
{
    QString key;
    QString title;
    QString kind;
    QString updatedAt;
    QJsonObject payload;
};

class CrashRecovery : public QObject
{
    Q_OBJECT
public:
    explicit CrashRecovery(QObject* parent = nullptr);

    void setWorkspaceRoot(const QString& root);
    QString directory() const;
    bool stash(const QString& key, const QString& title, const QString& kind,
               const QJsonObject& payload);
    bool remove(const QString& key);
    QVector<RecoveryItem> items() const;
    void clearAll();

signals:
    void changed();

private:
    QString m_root;
};

} // namespace quanta::desktop