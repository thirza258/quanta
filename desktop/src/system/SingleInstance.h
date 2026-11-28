#pragma once

#include <QObject>
#include <QString>
#include <QStringList>

class QLocalServer;

namespace quanta::desktop {

class SingleInstance : public QObject
{
    Q_OBJECT
public:
    explicit SingleInstance(QObject* parent = nullptr);
    ~SingleInstance() override;

    bool acquire(const QString& key, const QStringList& arguments, QString* error = nullptr);
    bool isPrimary() const;

signals:
    void argumentsReceived(const QStringList& arguments);

private:
    QLocalServer* m_server = nullptr;
    bool m_primary = false;
};

} // namespace quanta::desktop