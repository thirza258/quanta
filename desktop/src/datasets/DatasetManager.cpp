#include "datasets/DatasetManager.h"

#include "app/Paths.h"
#include "datasets/CsvReader.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "workspace/WorkspaceManager.h"

#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QFutureWatcher>
#include <QJsonArray>
#include <QJsonDocument>
#include <QProcess>
#include <QStandardPaths>
#include <QtConcurrent>

namespace quanta::desktop {

namespace {

constexpr qint64 kMaxDatasetBytes = 8LL * 1024 * 1024 * 1024;

QString parquetScript()
{
    return QStringLiteral(
        "import json, sys\n"
        "try:\n"
        "    import pyarrow.parquet as pq\n"
        "    f = pq.ParquetFile(sys.argv[1])\n"
        "    md = f.metadata\n"
        "    print(json.dumps({'rows': md.num_rows, 'row_groups': md.num_row_groups,\n"
        "                      'columns': [str(n) for n in f.schema_arrow.names],\n"
        "                      'created_by': md.created_by or ''}))\n"
        "except Exception as e:\n"
        "    print(json.dumps({'error': str(e)}))\n");
}

QString parquetPreviewScript()
{
    return QStringLiteral(
        "import json, sys\n"
        "try:\n"
        "    import pyarrow.parquet as pq\n"
        "    t = pq.read_table(sys.argv[1]).slice(0, int(sys.argv[2]))\n"
        "    cols = [str(n) for n in t.column_names]\n"
        "    rows = []\n"
        "    for r in t.to_pylist():\n"
        "        rows.append([str(r[c]) for c in cols])\n"
        "    print(json.dumps({'columns': cols, 'rows': rows}))\n"
        "except Exception as e:\n"
        "    print(json.dumps({'error': str(e)}))\n");
}

QJsonObject runPythonJson(const QString& script, const QStringList& arguments)
{
    const QString python = QStandardPaths::findExecutable(QStringLiteral("python3")).isEmpty()
        ? QStandardPaths::findExecutable(QStringLiteral("python"))
        : QStandardPaths::findExecutable(QStringLiteral("python3"));
    if (python.isEmpty())
        return {{QStringLiteral("error"), QStringLiteral("Python is not available for Parquet inspection.")}};
    QProcess process;
    QStringList command{QStringLiteral("-I"), QStringLiteral("-c"), script};
    command += arguments;
    process.setProgram(python);
    process.setArguments(command);
    process.setProcessChannelMode(QProcess::SeparateChannels);
    process.start();
    if (!process.waitForStarted(3000))
        return {{QStringLiteral("error"), QStringLiteral("Python could not be started.")}};
    if (!process.waitForFinished(15000)) {
        process.kill();
        process.waitForFinished(500);
        return {{QStringLiteral("error"), QStringLiteral("Parquet inspection timed out.")}};
    }
    if (process.exitCode() != 0)
        return {{QStringLiteral("error"), QString::fromUtf8(process.readAllStandardError()).trimmed()}};
    bool ok = false;
    const QJsonDocument document = JsonUtil::parse(QString::fromUtf8(process.readAllStandardOutput()), &ok);
    if (!ok || !document.isObject())
        return {{QStringLiteral("error"), QStringLiteral("Parquet inspection returned no data.")}};
    return document.object();
}

} // namespace

DatasetManager::DatasetManager(Settings& settings, WorkspaceManager& workspace, QObject* parent)
    : QObject(parent)
    , m_settings(settings)
    , m_workspace(workspace)
{
}

void DatasetManager::refresh()
{
    m_datasets.clear();
    if (!m_workspace.isOpen())
        return;
    const QDir root(Paths::datasetsDir(m_workspace.root()));
    const QFileInfoList directories = root.entryInfoList(QDir::Dirs | QDir::NoDotAndDotDot, QDir::Name);
    for (const QFileInfo& directory : directories) {
        const QString metadataPath = QDir(directory.absoluteFilePath()).filePath(QStringLiteral("meta.json"));
        if (!QFileInfo::exists(metadataPath))
            continue;
        bool ok = false;
        const DatasetInfo info = parseMetadata(metadataPath, &ok);
        if (ok && !info.id.isEmpty())
            m_datasets.append(info);
    }
    emit datasetsChanged();
}

QVector<DatasetInfo> DatasetManager::datasets() const
{
    return m_datasets;
}

DatasetInfo DatasetManager::dataset(const QString& id) const
{
    for (const DatasetInfo& info : m_datasets) {
        if (info.id == id)
            return info;
    }
    return {};
}

void DatasetManager::importFile(const QString& path, const QString& name,
                                std::function<void(bool, const QString&, const QString&)> done)
{
    const QFileInfo source(path);
    if (!source.exists() || !source.isFile()) {
        if (done)
            done(false, QString(), QStringLiteral("The selected dataset file does not exist."));
        return;
    }
    const QString extension = source.suffix().toLower();
    if (extension != QLatin1String("csv") && extension != QLatin1String("parquet")) {
        if (done)
            done(false, QString(), QStringLiteral("Quanta imports CSV and Parquet datasets."));
        return;
    }
    if (source.size() > kMaxDatasetBytes) {
        if (done)
            done(false, QString(), QStringLiteral("Datasets larger than 8 GB must be split before import."));
        return;
    }
    if (!m_workspace.isOpen()) {
        if (done)
            done(false, QString(), QStringLiteral("Open a workspace before importing datasets."));
        return;
    }
    const QString root = Paths::datasetsDir(m_workspace.root());
    const QString displayName = name.trimmed().isEmpty() ? source.completeBaseName() : name.trimmed();
    const QString id = JsonUtil::uuid();
    const QString directory = QDir(root).filePath(
        QStringLiteral("%1-%2").arg(JsonUtil::safeFileName(displayName, QStringLiteral("dataset")),
                                    id.left(8)));
    const QString destination = QDir(directory).filePath(QStringLiteral("data.%1").arg(extension));

    emit importStarted(path);
    Logger::info(QStringLiteral("datasets"), QStringLiteral("Dataset import started."),
                 {{QStringLiteral("size"), source.size()}, {QStringLiteral("format"), extension}});

    struct Outcome
    {
        bool ok = false;
        QString error;
        DatasetInfo info;
    };

    auto* watcher = new QFutureWatcher<Outcome>(this);
    connect(watcher, &QFutureWatcher<Outcome>::finished, this,
            [this, watcher, done, id]() {
                const Outcome outcome = watcher->result();
                watcher->deleteLater();
                if (outcome.ok) {
                    refresh();
                    emit importFinished(id, true, QString());
                    Logger::info(QStringLiteral("datasets"), QStringLiteral("Dataset imported."),
                                 {{QStringLiteral("id"), id},
                                  {QStringLiteral("rows"), outcome.info.rows},
                                  {QStringLiteral("bytes"), outcome.info.sizeBytes}});
                    if (done)
                        done(true, id, QString());
                } else {
                    emit importFinished(id, false, outcome.error);
                    emit errorOccurred(outcome.error);
                    Logger::warning(QStringLiteral("datasets"), QStringLiteral("Dataset import failed."),
                                    {{QStringLiteral("reason"), outcome.error}});
                    if (done)
                        done(false, QString(), outcome.error);
                }
            });

    watcher->setFuture(QtConcurrent::run([root, directory, destination, source, displayName, id,
                                          extension]() {
        Outcome outcome;
        if (!QDir().mkpath(directory)) {
            outcome.error = QStringLiteral("Unable to create the dataset folder.");
            return outcome;
        }
        const QString sourcePath = source.absoluteFilePath();
        if (!QFile::copy(sourcePath, destination)) {
            QDir(directory).removeRecursively();
            outcome.error = QStringLiteral("Unable to copy the dataset into the workspace. Check free disk space.");
            return outcome;
        }
        DatasetInfo info;
        info.id = id;
        info.name = displayName;
        info.format = extension;
        info.path = destination;
        info.sizeBytes = QFileInfo(destination).size();
        info.importedAt = JsonUtil::nowIso();
        QString hashError;
        info.sha256 = JsonUtil::sha256File(destination, &hashError);
        if (info.sha256.isEmpty()) {
            QDir(directory).removeRecursively();
            outcome.error = hashError;
            return outcome;
        }
        QJsonObject quality;
        if (extension == QLatin1String("csv")) {
            CsvInspection inspection;
            QString error;
            if (!CsvReader::inspect(destination, 100, &inspection, &error)) {
                QDir(directory).removeRecursively();
                outcome.error = error;
                return outcome;
            }
            info.rows = inspection.rows;
            info.columns = inspection.headers;
            info.startDate = inspection.startDate;
            info.endDate = inspection.endDate;
            info.warnings = inspection.warnings;
            quality.insert(QStringLiteral("max_columns"), inspection.maxColumns);
            quality.insert(QStringLiteral("ragged_rows"), inspection.raggedRows);
            quality.insert(QStringLiteral("duplicate_headers"), inspection.duplicateHeaders);
            quality.insert(QStringLiteral("empty_headers"), inspection.emptyHeaders);
        } else {
            const QJsonObject metadata = runPythonJson(parquetScript(), {destination});
            if (metadata.contains(QStringLiteral("error"))) {
                info.warnings.append(QStringLiteral("Parquet metadata could not be read: %1")
                                         .arg(JsonUtil::stringOr(metadata.value(QStringLiteral("error")))));
            } else {
                info.rows = metadata.value(QStringLiteral("rows")).toVariant().toLongLong();
                for (const QJsonValue& value : metadata.value(QStringLiteral("columns")).toArray())
                    info.columns.append(value.toString());
                quality.insert(QStringLiteral("row_groups"), metadata.value(QStringLiteral("row_groups")));
                quality.insert(QStringLiteral("created_by"), metadata.value(QStringLiteral("created_by")));
            }
        }
        info.quality = quality;
        const QJsonObject metadata{
            {QStringLiteral("format"), QStringLiteral("quanta-dataset")},
            {QStringLiteral("version"), 1},
            {QStringLiteral("id"), info.id},
            {QStringLiteral("name"), info.name},
            {QStringLiteral("kind"), info.format},
            {QStringLiteral("file"), QFileInfo(destination).fileName()},
            {QStringLiteral("size_bytes"), info.sizeBytes},
            {QStringLiteral("rows"), info.rows},
            {QStringLiteral("columns"), QJsonArray::fromStringList(info.columns)},
            {QStringLiteral("start_date"), info.startDate},
            {QStringLiteral("end_date"), info.endDate},
            {QStringLiteral("sha256"), info.sha256},
            {QStringLiteral("imported_at"), info.importedAt},
            {QStringLiteral("quality"), quality},
            {QStringLiteral("warnings"), QJsonArray::fromStringList(info.warnings)},
        };
        QString error;
        if (!JsonUtil::writeFile(QDir(directory).filePath(QStringLiteral("meta.json")), metadata, &error)) {
            QDir(directory).removeRecursively();
            outcome.error = error;
            return outcome;
        }
        outcome.ok = true;
        outcome.info = info;
        return outcome;
    }));
}

bool DatasetManager::exportFile(const QString& id, const QString& destination, QString* error)
{
    const DatasetInfo info = dataset(id);
    if (info.id.isEmpty()) {
        if (error)
            *error = QStringLiteral("The dataset could not be found.");
        return false;
    }
    if (QFileInfo::exists(destination))
        QFile::remove(destination);
    if (!QFile::copy(info.path, destination)) {
        if (error)
            *error = QStringLiteral("Unable to export the dataset to that location.");
        return false;
    }
    return true;
}

bool DatasetManager::removeDataset(const QString& id, QString* error)
{
    const DatasetInfo info = dataset(id);
    if (info.id.isEmpty()) {
        if (error)
            *error = QStringLiteral("The dataset could not be found.");
        return false;
    }
    const QString directory = QFileInfo(info.path).absolutePath();
    if (!insideDatasetsRoot(directory)) {
        if (error)
            *error = QStringLiteral("Refusing to delete a folder outside the dataset library.");
        return false;
    }
    if (!QDir(directory).removeRecursively()) {
        if (error)
            *error = QStringLiteral("Unable to delete the dataset.");
        return false;
    }
    refresh();
    return true;
}

DatasetManager::Preview DatasetManager::preview(const QString& id, int maxRows)
{
    Preview preview;
    const DatasetInfo info = dataset(id);
    if (info.id.isEmpty()) {
        preview.warning = QStringLiteral("The dataset could not be found.");
        return preview;
    }
    if (info.format == QLatin1String("csv")) {
        QString error;
        if (!CsvReader::readRows(info.path, maxRows, &preview.headers, &preview.rows, &error))
            preview.warning = error;
        return preview;
    }
    const QJsonObject result = runPythonJson(parquetPreviewScript(),
                                             {info.path, QString::number(qMax(1, maxRows))});
    if (result.contains(QStringLiteral("error"))) {
        preview.warning = QStringLiteral("Install pyarrow to preview Parquet rows: %1")
                              .arg(JsonUtil::stringOr(result.value(QStringLiteral("error"))));
        return preview;
    }
    for (const QJsonValue& value : result.value(QStringLiteral("columns")).toArray())
        preview.headers.append(value.toString());
    for (const QJsonValue& rowValue : result.value(QStringLiteral("rows")).toArray()) {
        QStringList row;
        for (const QJsonValue& cell : rowValue.toArray())
            row.append(cell.toString());
        preview.rows.append(row);
    }
    return preview;
}

bool DatasetManager::verifyFingerprint(const QString& id, bool* matches, QString* error)
{
    const DatasetInfo info = dataset(id);
    if (info.id.isEmpty()) {
        if (error)
            *error = QStringLiteral("The dataset could not be found.");
        return false;
    }
    const QString hash = JsonUtil::sha256File(info.path, error);
    if (hash.isEmpty())
        return false;
    if (matches)
        *matches = hash.compare(info.sha256, Qt::CaseInsensitive) == 0;
    return true;
}

DatasetInfo DatasetManager::parseMetadata(const QString& path, bool* ok) const
{
    if (ok)
        *ok = false;
    QJsonDocument document;
    if (!JsonUtil::readFile(path, &document))
        return {};
    const QJsonObject object = document.object();
    if (JsonUtil::stringOr(object.value(QStringLiteral("format"))) != QLatin1String("quanta-dataset")
        || object.value(QStringLiteral("version")).toInt(0) != 1) {
        return {};
    }
    DatasetInfo info;
    info.id = JsonUtil::stringOr(object.value(QStringLiteral("id")));
    info.name = JsonUtil::stringOr(object.value(QStringLiteral("name")));
    info.format = JsonUtil::stringOr(object.value(QStringLiteral("kind")));
    info.path = QDir(QFileInfo(path).absolutePath())
                    .filePath(JsonUtil::stringOr(object.value(QStringLiteral("file"))));
    info.sizeBytes = object.value(QStringLiteral("size_bytes")).toVariant().toLongLong();
    info.rows = object.value(QStringLiteral("rows")).toVariant().toLongLong();
    info.columns = JsonUtil::strings(object.value(QStringLiteral("columns")).toArray());
    info.startDate = JsonUtil::stringOr(object.value(QStringLiteral("start_date")));
    info.endDate = JsonUtil::stringOr(object.value(QStringLiteral("end_date")));
    info.sha256 = JsonUtil::stringOr(object.value(QStringLiteral("sha256")));
    info.importedAt = JsonUtil::stringOr(object.value(QStringLiteral("imported_at")));
    info.warnings = JsonUtil::strings(object.value(QStringLiteral("warnings")).toArray());
    info.quality = object.value(QStringLiteral("quality")).toObject();
    info.raw = object;
    if (!QFileInfo::exists(info.path)) {
        info.warnings.append(QStringLiteral("The dataset file is missing from the workspace."));
    }
    if (ok)
        *ok = true;
    return info;
}

void DatasetManager::writeMetadata(const DatasetInfo& info, const QString& directory,
                                   const QString& file, QString* error)
{
    Q_UNUSED(directory)
    Q_UNUSED(file)
    Q_UNUSED(error)
    Q_UNUSED(info)
}

bool DatasetManager::insideDatasetsRoot(const QString& path) const
{
    if (!m_workspace.isOpen())
        return false;
    const QString root = QFileInfo(Paths::datasetsDir(m_workspace.root())).absoluteFilePath();
    const QString target = QFileInfo(path).absoluteFilePath();
    return target == root || target.startsWith(root + QLatin1Char('/'));
}

} // namespace quanta::desktop