#include "datasets/CsvReader.h"

#include <QDate>
#include <QDateTime>
#include <QFile>
#include <QFileInfo>
#include <QSet>

namespace quanta::desktop {

namespace {

constexpr qint64 kMaxFieldBytes = 1024 * 1024;
constexpr int kMaxColumns = 512;

class Parser
{
public:
    explicit Parser(QFile* file)
        : m_file(file)
    {
    }

    // Returns false at end of file.
    bool nextRow(QStringList* row, QString* error)
    {
        row->clear();
        QByteArray fieldBytes;
        bool quoted = false;
        bool any = false;
        auto appendField = [&]() {
            row->append(QString::fromUtf8(fieldBytes));
            fieldBytes.clear();
        };
        while (true) {
            const char character = readChar();
            const bool eof = m_file->atEnd() && character == '\0';
            if (eof) {
                break;
            }
            if (quoted) {
                if (character == '"') {
                    if (peek() == '"') {
                        readChar();
                        fieldBytes.append('"');
                    } else {
                        quoted = false;
                    }
                } else {
                    fieldBytes.append(character);
                }
                if (fieldBytes.size() > kMaxFieldBytes) {
                    if (error)
                        *error = QStringLiteral("A CSV field is unreasonably large.");
                    return false;
                }
                any = true;
                continue;
            }
            if (character == '"' && fieldBytes.isEmpty()) {
                quoted = true;
                any = true;
                continue;
            }
            if (character == ',') {
                appendField();
                any = true;
                if (row->size() > kMaxColumns) {
                    if (error)
                        *error = QStringLiteral("The CSV file has too many columns.");
                    return false;
                }
                continue;
            }
            if (character == '\n' || character == '\r') {
                if (character == '\r' && peek() == '\n')
                    readChar();
                appendField();
                any = true;
                return true;
            }
            fieldBytes.append(character);
            any = true;
        }
        if (quoted) {
            if (error)
                *error = QStringLiteral("The CSV file ends inside a quoted field.");
            return false;
        }
        if (!fieldBytes.isEmpty() || !row->isEmpty()) {
            appendField();
            return true;
        }
        return any;
    }

private:
    char readChar()
    {
        char buffer[1];
        if (m_file->read(buffer, 1) != 1)
            return '\0';
        return buffer[0];
    }
    char peek()
    {
        char buffer[1];
        const qint64 position = m_file->pos();
        if (m_file->read(buffer, 1) != 1)
            return '\0';
        m_file->seek(position);
        return buffer[0];
    }

    QFile* m_file;
};

bool parseDate(const QString& raw, QDate* date)
{
    const QString value = raw.trimmed();
    if (value.isEmpty())
        return false;
    const QString datePart = value.left(10);
    QDate parsed = QDate::fromString(datePart, Qt::ISODate);
    if (!parsed.isValid())
        parsed = QDate::fromString(datePart, QStringLiteral("yyyy/MM/dd"));
    if (!parsed.isValid())
        parsed = QDate::fromString(datePart, QStringLiteral("MM/dd/yyyy"));
    if (!parsed.isValid())
        return false;
    *date = parsed;
    return true;
}

bool looksNumeric(const QString& value)
{
    if (value.trimmed().isEmpty())
        return false;
    bool ok = false;
    value.trimmed().toDouble(&ok);
    return ok;
}

} // namespace

bool CsvReader::inspect(const QString& path, int sampleLimit, CsvInspection* result, QString* error)
{
    QFileInfo info(path);
    if (!info.exists() || !info.isFile()) {
        if (error)
            *error = QStringLiteral("The CSV file does not exist.");
        return false;
    }
    if (info.size() <= 0) {
        if (error)
            *error = QStringLiteral("The CSV file is empty.");
        return false;
    }
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        if (error)
            *error = QStringLiteral("Unable to read the CSV file.");
        return false;
    }
    CsvInspection inspection;
    inspection.bytes = info.size();
    Parser parser(&file);
    QStringList first;
    if (!parser.nextRow(&first, error))
        return false;
    if (first.isEmpty()) {
        if (error)
            *error = QStringLiteral("The CSV file has no header row.");
        return false;
    }
    inspection.headers = first;
    inspection.maxColumns = first.size();
    QSet<QString> seen;
    for (const QString& header : first) {
        if (header.trimmed().isEmpty())
            ++inspection.emptyHeaders;
        const QString key = header.trimmed().toLower();
        if (seen.contains(key))
            ++inspection.duplicateHeaders;
        seen.insert(key);
    }
    if (inspection.emptyHeaders > 0)
        inspection.warnings.append(QStringLiteral("%1 column header(s) are empty.").arg(inspection.emptyHeaders));
    if (inspection.duplicateHeaders > 0)
        inspection.warnings.append(QStringLiteral("%1 column header(s) appear more than once.")
                                       .arg(inspection.duplicateHeaders));

    QStringList dateCandidates;
    for (int index = 0; index < first.size(); ++index) {
        const QString header = first.at(index).trimmed().toLower();
        if (header.contains(QLatin1String("date")) || header.contains(QLatin1String("time"))
            || header == QLatin1String("timestamp") || header == QLatin1String("dt"))
            dateCandidates.append(first.at(index));
    }
    if (dateCandidates.isEmpty() && !first.isEmpty())
        dateCandidates.append(first.first());

    QDate earliest;
    QDate latest;
    int dateIndex = -1;
    qint64 rowCount = 0;
    int sampleCount = qMax(1, sampleLimit);
    QStringList row;
    while (!file.atEnd()) {
        if (!parser.nextRow(&row, error)) {
            file.close();
            return false;
        }
        if (row.isEmpty())
            continue;
        ++rowCount;
        if (row.size() > inspection.maxColumns)
            inspection.maxColumns = row.size();
        if (row.size() != first.size())
            ++inspection.raggedRows;
        if (inspection.sample.size() < sampleCount)
            inspection.sample.append(row);
        if (inspection.dateColumn.isEmpty()) {
            for (int index = 0; index < qMin(row.size(), first.size()); ++index) {
                if (!dateCandidates.contains(first.at(index)))
                    continue;
                QDate date;
                if (parseDate(row.at(index), &date)) {
                    inspection.dateColumn = first.at(index);
                    dateIndex = index;
                    break;
                }
            }
        }
        if (dateIndex >= 0 && dateIndex < row.size()) {
            QDate date;
            if (parseDate(row.at(dateIndex), &date)) {
                if (!earliest.isValid() || date < earliest)
                    earliest = date;
                if (!latest.isValid() || date > latest)
                    latest = date;
            }
        }
        if (rowCount > 100000000) {
            if (error)
                *error = QStringLiteral("The CSV file is too large to index.");
            file.close();
            return false;
        }
    }
    if (inspection.raggedRows > 0)
        inspection.warnings.append(QStringLiteral("%1 row(s) do not match the header column count.")
                                       .arg(inspection.raggedRows));
    inspection.rows = rowCount;
    if (earliest.isValid())
        inspection.startDate = earliest.toString(Qt::ISODate);
    if (latest.isValid())
        inspection.endDate = latest.toString(Qt::ISODate);

    for (int index = 0; index < first.size(); ++index) {
        int numeric = 0;
        int nonEmpty = 0;
        for (const QStringList& sampleRow : inspection.sample) {
            if (index >= sampleRow.size())
                continue;
            const QString value = sampleRow.at(index).trimmed();
            if (value.isEmpty())
                continue;
            ++nonEmpty;
            if (looksNumeric(value))
                ++numeric;
        }
        if (nonEmpty > 0) {
            inspection.numericSummary.insert(
                first.at(index),
                QJsonObject{{QStringLiteral("numeric_sample"), numeric},
                            {QStringLiteral("nonempty_sample"), nonEmpty}});
        }
    }
    if (result)
        *result = inspection;
    return true;
}

bool CsvReader::readRows(const QString& path, int limit, QStringList* headers,
                         QVector<QStringList>* rows, QString* error)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        if (error)
            *error = QStringLiteral("Unable to read the CSV file.");
        return false;
    }
    Parser parser(&file);
    QStringList header;
    if (!parser.nextRow(&header, error))
        return false;
    if (headers)
        *headers = header;
    QStringList row;
    while (!file.atEnd() && rows && rows->size() < limit) {
        if (!parser.nextRow(&row, error))
            return false;
        if (!row.isEmpty())
            rows->append(row);
    }
    return true;
}

QStringList CsvReader::parseLine(const QString& line)
{
    QStringList fields;
    QString field;
    bool quoted = false;
    for (int index = 0; index < line.size(); ++index) {
        const QChar character = line.at(index);
        if (quoted) {
            if (character == QLatin1Char('"')) {
                if (index + 1 < line.size() && line.at(index + 1) == QLatin1Char('"')) {
                    field.append(QLatin1Char('"'));
                    ++index;
                } else {
                    quoted = false;
                }
            } else {
                field.append(character);
            }
        } else if (character == QLatin1Char('"') && field.isEmpty()) {
            quoted = true;
        } else if (character == QLatin1Char(',')) {
            fields.append(field);
            field.clear();
        } else {
            field.append(character);
        }
    }
    fields.append(field);
    return fields;
}

} // namespace quanta::desktop