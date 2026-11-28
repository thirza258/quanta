#pragma once

#include <QJsonObject>
#include <QObject>
#include <QString>
#include <QStringList>
#include <QVector>
#include <functional>

namespace quanta::desktop {

class Settings;
class WorkspaceManager;

struct DatasetInfo
{
    QString id;
    QString name;
    QString format;
    QString path;
    qint64 sizeBytes = 0;
    qint64 rows = 0;
    QStringList columns;
    QString startDate;
    QString endDate;
    QString sha256;
    QString importedAt;
    QStringList warnings;
    QJsonObject quality;
    QJsonObject raw;
};

class DatasetManager : public QObject
{
    Q_OBJECT
public:
    struct Preview
    {
        QStringList headers;
        QVector<QStringList> rows;
        QString warning;
    };

    explicit DatasetManager(Settings& settings, WorkspaceManager& workspace, QObject* parent = nullptr);

    void refresh();
    QVector<DatasetInfo> datasets() const;
    DatasetInfo dataset(const QString& id) const;
    void importFile(const QString& path, const QString& name,
                    std::function<void(bool, const QString&, const QString&)> done = {});
    bool exportFile(const QString& id, const QString& destination, QString* error = nullptr);
    bool removeDataset(const QString& id, QString* error = nullptr);
    Preview preview(const QString& id, int maxRows = 200);
    bool verifyFingerprint(const QString& id, bool* matches, QString* error = nullptr);

signals:
    void datasetsChanged();
    void importStarted(const QString& path);
    void importFinished(const QString& id, bool success, const QString& error);
    void errorOccurred(const QString& message);

private:
    DatasetInfo parseMetadata(const QString& path, bool* ok = nullptr) const;
    void writeMetadata(const DatasetInfo& info, const QString& directory, const QString& file,
                       QString* error);
    bool insideDatasetsRoot(const QString& path) const;

    Settings& m_settings;
    WorkspaceManager& m_workspace;
    QVector<DatasetInfo> m_datasets;
};

} // namespace quanta::desktop