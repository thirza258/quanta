#pragma once

#include <QJsonObject>
#include <QString>
#include <QStringList>
#include <QVector>

namespace quanta::desktop {

struct CsvInspection
{
    QStringList headers;
    QVector<QStringList> sample;
    qint64 rows = 0;
    qint64 bytes = 0;
    QString dateColumn;
    QString startDate;
    QString endDate;
    int raggedRows = 0;
    int duplicateHeaders = 0;
    int emptyHeaders = 0;
    int maxColumns = 0;
    QJsonObject numericSummary;
    QStringList warnings;
};

class CsvReader
{
public:
    static bool inspect(const QString& path, int sampleLimit, CsvInspection* result,
                        QString* error = nullptr);
    static bool readRows(const QString& path, int limit, QStringList* headers,
                         QVector<QStringList>* rows, QString* error = nullptr);
    static QStringList parseLine(const QString& line);
};

} // namespace quanta::desktop