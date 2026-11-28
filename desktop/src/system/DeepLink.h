#pragma once

#include <QObject>
#include <QString>
#include <QStringList>

namespace quanta::desktop {

struct DeepLinkTarget
{
    bool valid = false;
    QString type;
    QString id;
    QString raw;
    QString error;

    static DeepLinkTarget parse(const QString& url);
    static bool isQuantaUrl(const QString& url);
};

class DeepLink : public QObject
{
    Q_OBJECT
public:
    explicit DeepLink(QObject* parent = nullptr);

    static bool registerUrlScheme(QString* error = nullptr);
    static bool registerFileAssociations(QString* error = nullptr);
    static QString fileType(const QString& path);
    static bool validateFileType(const QString& path, QString* error = nullptr);

signals:
    void opened(const DeepLinkTarget& target);
};

} // namespace quanta::desktop