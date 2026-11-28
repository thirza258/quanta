#include "api/ApiClient.h"
#include "api/ApiRequest.h"
#include "api/ApiResponse.h"
#include "datasets/CsvReader.h"
#include "projects/ProjectManager.h"
#include "research/Backtester.h"
#include "research/ResearchService.h"
#include "settings/Settings.h"
#include "system/DeepLink.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "system/UpdateChecker.h"
#include "workspace/Archive.h"
#include "workspace/OfflineStore.h"
#include "workspace/SyncManager.h"
#include "workspace/WorkspaceManager.h"

#include <QDir>
#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSqlDatabase>
#include <QTemporaryDir>
#include <QTest>

using namespace quanta::desktop;

class TestCore : public QObject
{
    Q_OBJECT

private slots:
    void apiRequestAndErrors();
    void jsonUtilities();
    void loggerRedactsSecrets();
    void archiveRejectsTraversal();
    void archiveRoundTrip();
    void workspacePersistsAndMigrates();
    void workspaceZipRoundTrip();
    void syncMergeKeepsBothSides();
    void offlineStoreQueuesSubmissions();
    void csvInspectionHandlesQuotes();
    void deepLinksParse();
    void deepLinkFileValidation();
    void projectPathsRejectTraversal();
    void versionsCompare();
    void backtesterRunsOnEngineSeries();
};

void TestCore::apiRequestAndErrors()
{
    const ApiRequest get = ApiRequest::get(QStringLiteral("/courses"), QStringLiteral("courses"));
    QCOMPARE(get.methodName(), QStringLiteral("GET"));
    QVERIFY(get.retryable);
    QVERIFY(!get.hasBody());
    const ApiRequest post = ApiRequest::post(QStringLiteral("/auth/login"),
                                             QJsonDocument(QJsonObject{{QStringLiteral("email"),
                                                                        QStringLiteral("a@b.c")}}));
    QCOMPARE(post.methodName(), QStringLiteral("POST"));
    QVERIFY(post.hasBody());
    QVERIFY(ApiClient::isAllowedServerUrl(QUrl(QStringLiteral("https://quant.nevatal.id"))));
    QVERIFY(ApiClient::isAllowedServerUrl(QUrl(QStringLiteral("http://localhost:8000"))));
    QVERIFY(!ApiClient::isAllowedServerUrl(QUrl(QStringLiteral("http://example.com"))));

    ApiResponse response;
    response.status = 0;
    response.networkError = QStringLiteral("Connection refused");
    QVERIFY(response.offline());
    QVERIFY(response.actionableMessage().contains(QStringLiteral("Unable to connect")));
    response.status = 422;
    response.networkError.clear();
    response.json = QJsonDocument(QJsonObject{
        {QStringLiteral("detail"),
         QJsonArray{QJsonObject{{QStringLiteral("loc"), QJsonArray{QStringLiteral("body"),
                                                                  QStringLiteral("email")}},
                                {QStringLiteral("msg"), QStringLiteral("invalid email")}}}}});
    QVERIFY(response.actionableMessage().contains(QStringLiteral("email")));
}

void TestCore::jsonUtilities()
{
    bool ok = false;
    const QJsonDocument document = JsonUtil::parse(QByteArrayLiteral("{\"ok\":true}"), &ok);
    QVERIFY(ok);
    QVERIFY(document.object().value(QStringLiteral("ok")).toBool());
    QVERIFY(!JsonUtil::parse(QByteArrayLiteral("{oops"), &ok).isObject());
    QVERIFY(!ok);
    QVERIFY(JsonUtil::safeFileName(QStringLiteral("../bad:name")) != QLatin1String("../bad:name"));
    QCOMPARE(JsonUtil::formatBytes(1024), QStringLiteral("1.0 KB"));
    QCOMPARE(JsonUtil::uuid().size(), 36);
}

void TestCore::loggerRedactsSecrets()
{
    const QString redacted = Logger::redact(
        QStringLiteral("password=hunter2 token:abc123 Authorization: Bearer abc.def quanta_session=secret"));
    QVERIFY(!redacted.contains(QStringLiteral("hunter2")));
    QVERIFY(!redacted.contains(QStringLiteral("abc123")));
    QVERIFY(!redacted.contains(QStringLiteral("abc.def")));
    QVERIFY(!redacted.contains(QStringLiteral("quanta_session=secret")));
    QVERIFY(redacted.contains(QStringLiteral("[redacted]")));
    const QJsonObject fields = Logger::redactFields({{QStringLiteral("password"), QStringLiteral("x")},
                                                      {QStringLiteral("safe"), QStringLiteral("value")}});
    QCOMPARE(fields.value(QStringLiteral("password")).toString(), QStringLiteral("[redacted]"));
    QCOMPARE(fields.value(QStringLiteral("safe")).toString(), QStringLiteral("value"));
}

void TestCore::archiveRejectsTraversal()
{
    QString reason;
    QVERIFY(Archive::isSafeEntryPath(QStringLiteral("lessons/0.1.md"), &reason));
    QVERIFY(!Archive::isSafeEntryPath(QStringLiteral("../evil.txt"), &reason));
    QVERIFY(!Archive::isSafeEntryPath(QStringLiteral("a/../../evil"), &reason));
    QVERIFY(!Archive::isSafeEntryPath(QStringLiteral("/etc/passwd"), &reason));
    QVERIFY(!Archive::isSafeEntryPath(QStringLiteral("C:/Windows/file"), &reason));
    QVERIFY(!Archive::isSafeEntryPath(QStringLiteral("a\\..\\b"), &reason));
}

void TestCore::archiveRoundTrip()
{
    QTemporaryDir dir;
    QVERIFY(dir.isValid());
    const QString source = dir.filePath(QStringLiteral("source"));
    QVERIFY(QDir().mkpath(source + QStringLiteral("/nested")));
    QFile file(source + QStringLiteral("/nested/data.txt"));
    QVERIFY(file.open(QIODevice::WriteOnly));
    file.write("quanta");
    file.close();
    const QString zip = dir.filePath(QStringLiteral("test.zip"));
    QString error;
    QVERIFY2(Archive::createZip(zip, source, nullptr, &error), qPrintable(error));
    QVERIFY(Archive::entries(zip, &error).contains(QStringLiteral("nested/data.txt")));
    const QString target = dir.filePath(QStringLiteral("target"));
    QVERIFY2(Archive::extractZip(zip, target, &error), qPrintable(error));
    QFile read(target + QStringLiteral("/nested/data.txt"));
    QVERIFY(read.open(QIODevice::ReadOnly));
    QCOMPARE(read.readAll(), QByteArrayLiteral("quanta"));
    QByteArray entry;
    QVERIFY(Archive::readEntry(zip, QStringLiteral("nested/data.txt"), &entry, &error));
    QCOMPARE(entry, QByteArrayLiteral("quanta"));
}

void TestCore::workspacePersistsAndMigrates()
{
    QTemporaryDir dir;
    QVERIFY(dir.isValid());
    Settings settings(nullptr, dir.filePath(QStringLiteral("config.ini")));
    const QString workspace = dir.filePath(QStringLiteral("Quanta"));
    settings.setWorkspacePath(workspace);
    WorkspaceManager manager(settings);
    QString error;
    QVERIFY2(manager.initialize(&error), qPrintable(error));
    QVERIFY(QFileInfo::exists(workspace + QStringLiteral("/workspace.json")));
    manager.markLessonComplete(QStringLiteral("0.1"));
    manager.markLessonComplete(QStringLiteral("0.1"));
    manager.setDraft(QStringLiteral("0.1"), QStringLiteral("my notes"));
    manager.updateState([](QJsonObject& state) {
        state.insert(QStringLiteral("runs"), 2);
        state.insert(QStringLiteral("notes"),
                     QJsonArray{QJsonObject{{QStringLiteral("id"), QStringLiteral("n1")},
                                            {QStringLiteral("text"), QStringLiteral("hello")}}});
    }, true);
    QVERIFY(manager.dirty());
    QCOMPARE(manager.state().value(QStringLiteral("completed")).toArray().size(), 1);
    QCOMPARE(manager.lastLesson(), QStringLiteral("0.1"));
    QCOMPARE(manager.draft(QStringLiteral("0.1")), QStringLiteral("my notes"));

    WorkspaceManager reopened(settings);
    QVERIFY2(reopened.initialize(&error), qPrintable(error));
    QVERIFY(reopened.isLessonComplete(QStringLiteral("0.1")));
    QCOMPARE(reopened.state().value(QStringLiteral("runs")).toInt(), 2);

    // Older workspace without a manifest is adopted, not destroyed.
    const QString legacy = dir.filePath(QStringLiteral("legacy"));
    QVERIFY(QDir().mkpath(legacy));
    QFile legacyState(legacy + QStringLiteral("/state.json"));
    QVERIFY(legacyState.open(QIODevice::WriteOnly));
    legacyState.write("{\"completed\":[\"1.1\"],\"lastLesson\":\"1.1\",\"runs\":4}");
    legacyState.close();
    WorkspaceManager legacyManager(settings);
    QVERIFY2(legacyManager.openWorkspace(legacy, true, &error), qPrintable(error));
    QVERIFY(legacyManager.isLessonComplete(QStringLiteral("1.1")));
}

void TestCore::workspaceZipRoundTrip()
{
    QTemporaryDir dir;
    Settings settings(nullptr, dir.filePath(QStringLiteral("config.ini")));
    const QString workspace = dir.filePath(QStringLiteral("Quanta"));
    settings.setWorkspacePath(workspace);
    WorkspaceManager manager(settings);
    QString error;
    QVERIFY2(manager.initialize(&error), qPrintable(error));
    manager.markLessonComplete(QStringLiteral("2.3"));
    manager.updateState([](QJsonObject& state) {
        state.insert(QStringLiteral("notes"),
                     QJsonArray{QJsonObject{{QStringLiteral("id"), QStringLiteral("note-1")},
                                            {QStringLiteral("text"), QStringLiteral("keep me")}}});
    }, true);
    const QString zip = dir.filePath(QStringLiteral("workspace.zip"));
    QVERIFY2(manager.exportZip(zip, &error), qPrintable(error));
    const QString restored = dir.filePath(QStringLiteral("Restored"));
    WorkspaceManager target(settings);
    QVERIFY2(target.importZip(zip, restored, &error), qPrintable(error));
    QVERIFY(target.isLessonComplete(QStringLiteral("2.3")));
    QCOMPARE(target.state().value(QStringLiteral("notes")).toArray().size(), 1);
    QCOMPARE(target.root(), QDir(restored).absolutePath());
}

void TestCore::syncMergeKeepsBothSides()
{
    const QJsonObject local{
        {QStringLiteral("completed"), QJsonArray{QStringLiteral("0.1"), QStringLiteral("0.2")}},
        {QStringLiteral("lastLesson"), QStringLiteral("0.2")},
        {QStringLiteral("drafts"), QJsonObject{{QStringLiteral("0.2"), QStringLiteral("local draft")}}},
        {QStringLiteral("notes"),
         QJsonArray{QJsonObject{{QStringLiteral("id"), QStringLiteral("n1")},
                                {QStringLiteral("updatedAt"), QStringLiteral("2025-01-02T00:00:00Z")},
                                {QStringLiteral("text"), QStringLiteral("newer")}}}},
        {QStringLiteral("runs"), 3},
    };
    const QJsonObject remote{
        {QStringLiteral("completed"), QJsonArray{QStringLiteral("0.2"), QStringLiteral("0.3")}},
        {QStringLiteral("lastLesson"), QStringLiteral("0.1")},
        {QStringLiteral("drafts"), QJsonObject{{QStringLiteral("0.1"), QStringLiteral("remote draft")}}},
        {QStringLiteral("notes"),
         QJsonArray{QJsonObject{{QStringLiteral("id"), QStringLiteral("n1")},
                                {QStringLiteral("updatedAt"), QStringLiteral("2025-01-01T00:00:00Z")},
                                {QStringLiteral("text"), QStringLiteral("older")}},
                    QJsonObject{{QStringLiteral("id"), QStringLiteral("n2")},
                                {QStringLiteral("text"), QStringLiteral("remote only")}}}},
        {QStringLiteral("runs"), 5},
    };
    const QJsonObject merged = SyncManager::mergeStates(local, remote);
    QCOMPARE(merged.value(QStringLiteral("completed")).toArray().size(), 3);
    QCOMPARE(merged.value(QStringLiteral("lastLesson")).toString(), QStringLiteral("0.2"));
    QCOMPARE(merged.value(QStringLiteral("drafts")).toObject().size(), 2);
    QCOMPARE(merged.value(QStringLiteral("notes")).toArray().size(), 2);
    QCOMPARE(merged.value(QStringLiteral("runs")).toInt(), 5);
    const QJsonArray notes = merged.value(QStringLiteral("notes")).toArray();
    for (const QJsonValue& note : notes) {
        if (note.toObject().value(QStringLiteral("id")).toString() == QLatin1String("n1"))
            QCOMPARE(note.toObject().value(QStringLiteral("text")).toString(), QStringLiteral("newer"));
    }
}

void TestCore::offlineStoreQueuesSubmissions()
{
    if (!QSqlDatabase::isDriverAvailable(QStringLiteral("QSQLITE")))
        QSKIP("Qt SQLite driver is not available in this environment.");
    QTemporaryDir dir;
    QVERIFY(dir.isValid());
    OfflineStore store;
    QString error;
    QVERIFY2(store.open(dir.path(), &error), qPrintable(error));
    store.saveCourses(QJsonArray{QJsonObject{{QStringLiteral("id"), QStringLiteral("course")}}});
    QCOMPARE(store.courses().size(), 1);
    store.saveLesson(QStringLiteral("0.1"), QJsonObject{{QStringLiteral("title"), QStringLiteral("Lesson")}});
    QCOMPARE(store.lesson(QStringLiteral("0.1")).value(QStringLiteral("title")).toString(),
             QStringLiteral("Lesson"));
    const QString submission = store.addSubmission(
        QStringLiteral("exercise"), QStringLiteral("0.1"),
        QJsonObject{{QStringLiteral("answer"), 1}, {QStringLiteral("question"), 0}}, &error);
    QVERIFY2(!submission.isEmpty(), qPrintable(error));
    QCOMPARE(store.pendingSubmissionCount(), 1);
    QCOMPARE(store.pendingSubmissions(10).first().kind, QStringLiteral("exercise"));
    store.markSubmissionSynced(submission);
    QCOMPARE(store.pendingSubmissionCount(), 0);
    store.cacheCertificates(QJsonArray{QJsonObject{{QStringLiteral("id"), QStringLiteral("QTA-1")}}});
    QCOMPARE(store.certificates().size(), 1);
    QJsonObject localExperiment{{QStringLiteral("id"), QStringLiteral("e1")},
                                {QStringLiteral("title"), QStringLiteral("Local")}};
    store.saveLocalExperiment(localExperiment);
    QCOMPARE(store.localExperiments().size(), 1);
    store.removeLocalExperiment(QStringLiteral("e1"));
    QCOMPARE(store.localExperiments().size(), 0);
}

void TestCore::csvInspectionHandlesQuotes()
{
    QTemporaryDir dir;
    QVERIFY(dir.isValid());
    const QString path = dir.filePath(QStringLiteral("data.csv"));
    QFile file(path);
    QVERIFY(file.open(QIODevice::WriteOnly));
    file.write("date,symbol,note,close\n"
               "2025-01-02,QX-001,\"a, quoted note\",101.50\n"
               "2025-01-03,QX-001,\"line\nbreak\",102.25\n"
               "2025-01-04,QX-001,plain,103.00\n");
    file.close();
    CsvInspection inspection;
    QString error;
    QVERIFY2(CsvReader::inspect(path, 10, &inspection, &error), qPrintable(error));
    QCOMPARE(inspection.headers.size(), 4);
    QCOMPARE(inspection.rows, 3);
    QCOMPARE(inspection.dateColumn, QStringLiteral("date"));
    QCOMPARE(inspection.startDate, QStringLiteral("2025-01-02"));
    QCOMPARE(inspection.endDate, QStringLiteral("2025-01-04"));
    QCOMPARE(inspection.sample.at(0).at(2), QStringLiteral("a, quoted note"));
    QCOMPARE(inspection.sample.at(1).at(2), QStringLiteral("line\nbreak"));
    QCOMPARE(inspection.raggedRows, 0);
    QStringList headers;
    QVector<QStringList> rows;
    QVERIFY(CsvReader::readRows(path, 5, &headers, &rows, &error));
    QCOMPARE(rows.size(), 3);
    QCOMPARE(CsvReader::parseLine(QStringLiteral("\"a,b\",c")),
             QStringList({QStringLiteral("a,b"), QStringLiteral("c")}));
}

void TestCore::deepLinksParse()
{
    const DeepLinkTarget lesson = DeepLinkTarget::parse(QStringLiteral("quanta://lesson/qa-4.2"));
    QVERIFY(lesson.valid);
    QCOMPARE(lesson.type, QStringLiteral("lesson"));
    QCOMPARE(lesson.id, QStringLiteral("qa-4.2"));
    const DeepLinkTarget experiment =
        DeepLinkTarget::parse(QStringLiteral("quanta://research/experiment/123"));
    QVERIFY(experiment.valid);
    QCOMPARE(experiment.type, QStringLiteral("research"));
    QCOMPARE(experiment.id, QStringLiteral("123"));
    const DeepLinkTarget simulator = DeepLinkTarget::parse(QStringLiteral("quanta://simulator"));
    QVERIFY(simulator.valid);
    QVERIFY(!DeepLinkTarget::parse(QStringLiteral("https://example.com")).valid);
    QVERIFY(!DeepLinkTarget::parse(QStringLiteral("quanta://lesson")).valid);
    QVERIFY(DeepLinkTarget::isQuantaUrl(QStringLiteral("quanta://dashboard")));
}

void TestCore::deepLinkFileValidation()
{
    QTemporaryDir dir;
    QVERIFY(dir.isValid());
    const QString entry = dir.filePath(QStringLiteral("main.py"));
    QFile file(entry);
    QVERIFY(file.open(QIODevice::WriteOnly));
    file.write("print('hi')\n");
    file.close();
    const QString projectFile = dir.filePath(QStringLiteral("demo.qproject"));
    QJsonObject project{
        {QStringLiteral("format"), QStringLiteral("quanta-project")},
        {QStringLiteral("version"), 1},
        {QStringLiteral("id"), QStringLiteral("p1")},
        {QStringLiteral("name"), QStringLiteral("Demo")},
        {QStringLiteral("language"), QStringLiteral("python")},
        {QStringLiteral("entry"), QStringLiteral("main.py")},
    };
    QString error;
    QVERIFY(JsonUtil::writeFile(projectFile, project, &error));
    QVERIFY2(DeepLink::validateFileType(projectFile, &error), qPrintable(error));
    QCOMPARE(DeepLink::fileType(projectFile), QStringLiteral("project"));

    project.insert(QStringLiteral("version"), 99);
    QVERIFY(JsonUtil::writeFile(projectFile, project, &error));
    QVERIFY(!DeepLink::validateFileType(projectFile, &error));

    project.insert(QStringLiteral("version"), 1);
    project.insert(QStringLiteral("entry"), QStringLiteral("../evil.py"));
    QVERIFY(JsonUtil::writeFile(projectFile, project, &error));
    QVERIFY(!DeepLink::validateFileType(projectFile, &error));
}

void TestCore::projectPathsRejectTraversal()
{
    QVERIFY(ProjectManager::isValidRelativePath(QStringLiteral("src/main.cpp")));
    QVERIFY(ProjectManager::isValidRelativePath(QStringLiteral("main.py")));
    QVERIFY(!ProjectManager::isValidRelativePath(QStringLiteral("../main.py")));
    QVERIFY(!ProjectManager::isValidRelativePath(QStringLiteral("/etc/passwd")));
    QVERIFY(!ProjectManager::isValidRelativePath(QStringLiteral("C:/Windows/x")));
    QVERIFY(!ProjectManager::isValidRelativePath(QStringLiteral("a/../../b")));
    QVERIFY(!ProjectManager::isValidRelativePath(QStringLiteral("name.")));
    QVERIFY(!ProjectManager::isValidRelativePath(QString()));
}

void TestCore::versionsCompare()
{
    QVERIFY(UpdateChecker::isNewer(QStringLiteral("1.1.0"), QStringLiteral("1.0.0")));
    QVERIFY(UpdateChecker::isNewer(QStringLiteral("2.0"), QStringLiteral("1.9.9")));
    QVERIFY(!UpdateChecker::isNewer(QStringLiteral("1.0.0"), QStringLiteral("1.0.0")));
    QVERIFY(!UpdateChecker::isNewer(QStringLiteral("1.0.0-beta"), QStringLiteral("1.0.0")));
    QVERIFY(!UpdateChecker::isNewer(QStringLiteral("0.9.9"), QStringLiteral("1.0.0")));
}

void TestCore::backtesterRunsOnEngineSeries()
{
    BacktestConfig config;
    config.strategy = QStringLiteral("trend");
    config.symbol = QStringLiteral("QX-001");
    config.fast = 10;
    config.slow = 50;
    config.years = 1;
    config.capital = 100000.0;
    const BacktestResult result = Backtester::run(config);
    QVERIFY2(result.ok, qPrintable(result.error));
    QVERIFY(result.curve.size() > 100);
    QVERIFY(result.metrics.contains(QStringLiteral("sharpe")));
    QVERIFY(result.metrics.value(QStringLiteral("trades")).toInt() >= 0);
    QVERIFY(result.dataSource.contains(QStringLiteral("engine"), Qt::CaseInsensitive)
            || result.dataSource.contains(QStringLiteral("fallback"), Qt::CaseInsensitive));
}

QTEST_GUILESS_MAIN(TestCore)
#include "test_core.moc"