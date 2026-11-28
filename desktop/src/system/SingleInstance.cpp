#include "system/SingleInstance.h"

#include "system/JsonUtil.h"

#include <QCoreApplication>
#include <QDataStream>
#include <QJsonDocument>
#include <QLocalServer>
#include <QLocalSocket>

namespace quanta::desktop {

SingleInstance::SingleInstance(QObject* parent)
    : QObject(parent)
{
}

SingleInstance::~SingleInstance()
{
    if (m_server)
        m_server->close();
}

bool SingleInstance::acquire(const QString& key, const QStringList& arguments, QString* error)
{
    QLocalSocket socket;
    socket.connectToServer(key);
    if (socket.waitForConnected(300)) {
        QJsonArray array;
        for (const QString& argument : arguments)
            array.append(argument);
        socket.write(JsonUtil::compact(QJsonDocument(array)));
        socket.flush();
        socket.waitForBytesWritten(500);
        socket.disconnectFromServer();
        m_primary = false;
        return false;
    }
    QLocalServer::removeServer(key);
    m_server = new QLocalServer(this);
    if (!m_server->listen(key)) {
        if (error)
            *error = QStringLiteral("Unable to start the single-instance channel: %1")
                         .arg(m_server->errorString());
        return true; // Continue as primary even without the channel.
    }
    connect(m_server, &QLocalServer::newConnection, this, [this]() {
        while (m_server->hasPendingConnections()) {
            QLocalSocket* client = m_server->nextPendingConnection();
            connect(client, &QLocalSocket::readyRead, this, [this, client]() {
                const QByteArray data = client->readAll();
                bool ok = false;
                const QJsonDocument document = JsonUtil::parse(data, &ok);
                if (ok && document.isArray()) {
                    QStringList arguments;
                    for (const QJsonValue& value : document.array()) {
                        if (value.isString())
                            arguments.append(value.toString());
                    }
                    emit argumentsReceived(arguments);
                }
                client->disconnectFromServer();
                client->deleteLater();
            });
            connect(client, &QLocalSocket::disconnected, client, &QLocalSocket::deleteLater);
        }
    });
    m_primary = true;
    return true;
}

bool SingleInstance::isPrimary() const
{
    return m_primary;
}

} // namespace quanta::desktop