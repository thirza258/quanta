#pragma once

#include <QJsonArray>
#include <QJsonObject>
#include <QObject>
#include <QString>
#include <functional>

namespace quanta::desktop {

class ApiClient;
class OfflineStore;
class WorkspaceManager;

class CourseService : public QObject
{
    Q_OBJECT
public:
    using GradeHandler = std::function<void(bool correct, const QString& explanation, bool pending)>;

    explicit CourseService(ApiClient& api, OfflineStore& offline, WorkspaceManager& workspace,
                           QObject* parent = nullptr);

    void initialize();
    void refresh();

    QJsonArray catalog() const;
    bool hasCatalog() const;
    bool loading() const;
    QJsonObject course(const QString& courseId) const;
    QJsonObject lesson(const QString& lessonId) const;
    QJsonArray lessons(const QString& courseId) const;
    QJsonArray exams(const QString& courseId) const;
    QJsonObject exam(const QString& examId) const;
    QString courseIdForLesson(const QString& lessonId) const;
    QStringList allLessonIds() const;

    QJsonObject nextLesson(const QString& lessonId) const;
    QJsonObject previousLesson(const QString& lessonId) const;
    QString continueLessonId() const;

    int completedLessons() const;
    int totalLessons() const;
    double courseProgress(const QString& courseId) const;
    bool isLessonComplete(const QString& lessonId) const;
    int completedInCourse(const QString& courseId) const;

    void downloadLesson(const QString& lessonId, std::function<void(bool, const QString&)> done = {});
    void submitExercise(const QString& lessonId, int question, int answer, GradeHandler handler);
    void submitExam(const QJsonObject& exam, const QJsonObject& answers, const QString& attemptId,
                    const QString& startedAt, GradeHandler handler);
    void fetchExamAttempts(const QString& examId,
                           std::function<void(const QJsonArray&, const QString&)> done);

signals:
    void catalogChanged();
    void loadingChanged(bool loading);
    void lessonDownloaded(const QString& lessonId);
    void errorOccurred(const QString& message);
    void refreshFinished(bool online);

private:
    QJsonObject enrichLesson(const QJsonObject& module, const QJsonObject& course) const;
    QJsonObject findModule(const QString& lessonId, QJsonObject* course = nullptr) const;
    QStringList completedIds() const;

    ApiClient& m_api;
    OfflineStore& m_offline;
    WorkspaceManager& m_workspace;
    QJsonArray m_catalog;
    bool m_loading = false;
};

} // namespace quanta::desktop