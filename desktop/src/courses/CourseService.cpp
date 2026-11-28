#include "courses/CourseService.h"

#include "api/ApiClient.h"
#include "api/ApiEndpoints.h"
#include "api/ApiResponse.h"
#include "system/JsonUtil.h"
#include "system/Logger.h"
#include "workspace/OfflineStore.h"
#include "workspace/WorkspaceManager.h"

#include <QJsonDocument>
#include <QSet>
#include <QUuid>

namespace quanta::desktop {

CourseService::CourseService(ApiClient& api, OfflineStore& offline, WorkspaceManager& workspace,
                             QObject* parent)
    : QObject(parent)
    , m_api(api)
    , m_offline(offline)
    , m_workspace(workspace)
{
}

void CourseService::initialize()
{
    const QJsonArray cached = m_offline.courses();
    if (!cached.isEmpty()) {
        m_catalog = cached;
        emit catalogChanged();
    }
    refresh();
}

void CourseService::refresh()
{
    if (m_loading)
        return;
    m_loading = true;
    emit loadingChanged(true);
    m_api.get(ApiEndpoints::courses(), [this](const ApiResponse& response) {
        m_loading = false;
        emit loadingChanged(false);
        if (response.ok() && response.json.isArray()) {
            m_catalog = response.array();
            m_offline.saveCourses(m_catalog);
            emit catalogChanged();
            emit refreshFinished(true);
            Logger::info(QStringLiteral("courses"), QStringLiteral("Course catalog refreshed."),
                         {{QStringLiteral("courses"), m_catalog.size()}});
            return;
        }
        emit refreshFinished(false);
        if (m_catalog.isEmpty())
            emit errorOccurred(response.actionableMessage());
        else
            emit errorOccurred(QStringLiteral("Showing the downloaded course catalog. %1")
                                   .arg(response.actionableMessage()));
    }, QStringLiteral("courses"));
}

QJsonArray CourseService::catalog() const { return m_catalog; }
bool CourseService::hasCatalog() const { return !m_catalog.isEmpty(); }
bool CourseService::loading() const { return m_loading; }

QJsonObject CourseService::course(const QString& courseId) const
{
    for (const QJsonValue& value : m_catalog) {
        const QJsonObject candidate = value.toObject();
        if (JsonUtil::stringOr(candidate.value(QStringLiteral("id"))) == courseId)
            return candidate;
        if (JsonUtil::stringOr(candidate.value(QStringLiteral("slug"))) == courseId)
            return candidate;
    }
    return {};
}

QJsonObject CourseService::findModule(const QString& lessonId, QJsonObject* course) const
{
    for (const QJsonValue& courseValue : m_catalog) {
        const QJsonObject candidate = courseValue.toObject();
        for (const QJsonValue& moduleValue : candidate.value(QStringLiteral("modules")).toArray()) {
            const QJsonObject module = moduleValue.toObject();
            if (JsonUtil::stringOr(module.value(QStringLiteral("id"))) == lessonId) {
                if (course)
                    *course = candidate;
                return module;
            }
        }
    }
    return {};
}

QJsonObject CourseService::enrichLesson(const QJsonObject& module, const QJsonObject& course) const
{
    QJsonObject lesson = module;
    lesson.insert(QStringLiteral("courseId"), course.value(QStringLiteral("id")));
    lesson.insert(QStringLiteral("courseTitle"), course.value(QStringLiteral("title")));
    lesson.insert(QStringLiteral("courseSlug"), course.value(QStringLiteral("slug")));
    return lesson;
}

QJsonObject CourseService::lesson(const QString& lessonId) const
{
    QJsonObject owningCourse;
    const QJsonObject module = findModule(lessonId, &owningCourse);
    if (!module.isEmpty())
        return enrichLesson(module, owningCourse);
    const QJsonObject cached = m_offline.lesson(lessonId);
    return cached;
}

QJsonArray CourseService::lessons(const QString& courseId) const
{
    const QJsonObject owningCourse = course(courseId);
    QJsonArray result;
    for (const QJsonValue& value : owningCourse.value(QStringLiteral("modules")).toArray()) {
        const QJsonObject module = value.toObject();
        if (!module.isEmpty())
            result.append(enrichLesson(module, owningCourse));
    }
    return result;
}

QJsonArray CourseService::exams(const QString& courseId) const
{
    const QJsonObject owningCourse = course(courseId);
    QJsonArray result;
    for (const QJsonValue& value : owningCourse.value(QStringLiteral("exams")).toArray()) {
        QJsonObject exam = value.toObject();
        exam.insert(QStringLiteral("courseId"), owningCourse.value(QStringLiteral("id")));
        exam.insert(QStringLiteral("courseTitle"), owningCourse.value(QStringLiteral("title")));
        result.append(exam);
    }
    return result;
}

QJsonObject CourseService::exam(const QString& examId) const
{
    for (const QJsonValue& courseValue : m_catalog) {
        const QJsonObject owningCourse = courseValue.toObject();
        for (const QJsonValue& examValue : owningCourse.value(QStringLiteral("exams")).toArray()) {
            QJsonObject exam = examValue.toObject();
            if (JsonUtil::stringOr(exam.value(QStringLiteral("id"))) == examId) {
                exam.insert(QStringLiteral("courseId"), owningCourse.value(QStringLiteral("id")));
                exam.insert(QStringLiteral("courseTitle"), owningCourse.value(QStringLiteral("title")));
                return exam;
            }
        }
    }
    return {};
}

QString CourseService::courseIdForLesson(const QString& lessonId) const
{
    QJsonObject owningCourse;
    findModule(lessonId, &owningCourse);
    return JsonUtil::stringOr(owningCourse.value(QStringLiteral("id")));
}

QStringList CourseService::allLessonIds() const
{
    QStringList ids;
    for (const QJsonValue& courseValue : m_catalog) {
        for (const QJsonValue& moduleValue :
             courseValue.toObject().value(QStringLiteral("modules")).toArray()) {
            const QString id = JsonUtil::stringOr(moduleValue.toObject().value(QStringLiteral("id")));
            if (!id.isEmpty())
                ids.append(id);
        }
    }
    return ids;
}

QJsonObject CourseService::nextLesson(const QString& lessonId) const
{
    QJsonObject owningCourse;
    findModule(lessonId, &owningCourse);
    const QJsonArray modules = owningCourse.value(QStringLiteral("modules")).toArray();
    for (int index = 0; index < modules.size(); ++index) {
        if (JsonUtil::stringOr(modules.at(index).toObject().value(QStringLiteral("id"))) == lessonId) {
            if (index + 1 < modules.size())
                return enrichLesson(modules.at(index + 1).toObject(), owningCourse);
            return {};
        }
    }
    return {};
}

QJsonObject CourseService::previousLesson(const QString& lessonId) const
{
    QJsonObject owningCourse;
    findModule(lessonId, &owningCourse);
    const QJsonArray modules = owningCourse.value(QStringLiteral("modules")).toArray();
    for (int index = 0; index < modules.size(); ++index) {
        if (JsonUtil::stringOr(modules.at(index).toObject().value(QStringLiteral("id"))) == lessonId) {
            if (index > 0)
                return enrichLesson(modules.at(index - 1).toObject(), owningCourse);
            return {};
        }
    }
    return {};
}

QString CourseService::continueLessonId() const
{
    const QString last = m_workspace.lastLesson();
    if (!lesson(last).isEmpty())
        return last;
    const QStringList all = allLessonIds();
    return all.isEmpty() ? QString() : all.first();
}

int CourseService::completedLessons() const
{
    const QStringList completed = completedIds();
    const QStringList all = allLessonIds();
    int count = 0;
    for (const QString& id : all) {
        if (completed.contains(id))
            ++count;
    }
    return count;
}

int CourseService::totalLessons() const
{
    return allLessonIds().size();
}

double CourseService::courseProgress(const QString& courseId) const
{
    const QJsonArray courseLessons = lessons(courseId);
    if (courseLessons.isEmpty())
        return 0.0;
    const QStringList completed = completedIds();
    int count = 0;
    for (const QJsonValue& value : courseLessons) {
        if (completed.contains(JsonUtil::stringOr(value.toObject().value(QStringLiteral("id")))))
            ++count;
    }
    return 100.0 * count / courseLessons.size();
}

bool CourseService::isLessonComplete(const QString& lessonId) const
{
    return completedIds().contains(lessonId);
}

int CourseService::completedInCourse(const QString& courseId) const
{
    const QJsonArray courseLessons = lessons(courseId);
    int count = 0;
    const QStringList completed = completedIds();
    for (const QJsonValue& value : courseLessons) {
        if (completed.contains(JsonUtil::stringOr(value.toObject().value(QStringLiteral("id")))))
            ++count;
    }
    return count;
}

QStringList CourseService::completedIds() const
{
    return JsonUtil::strings(m_workspace.state().value(QStringLiteral("completed")).toArray());
}

void CourseService::downloadLesson(const QString& lessonId,
                                   std::function<void(bool, const QString&)> done)
{
    const QJsonObject existing = lesson(lessonId);
    if (!existing.isEmpty()) {
        m_offline.saveLesson(lessonId, existing);
        if (done)
            done(true, QString());
        emit lessonDownloaded(lessonId);
        return;
    }
    m_api.get(ApiEndpoints::lesson(lessonId), [this, lessonId, done](const ApiResponse& response) {
        if (!response.ok() || !response.json.isObject()) {
            if (done)
                done(false, response.actionableMessage());
            return;
        }
        m_offline.saveLesson(lessonId, response.object());
        emit lessonDownloaded(lessonId);
        if (done)
            done(true, QString());
    }, QStringLiteral("lesson-download"));
}

void CourseService::submitExercise(const QString& lessonId, int question, int answer,
                                   GradeHandler handler)
{
    const QJsonObject payload{{QStringLiteral("answer"), answer},
                              {QStringLiteral("question"), question}};
    const QString key = question == 0 ? lessonId : QStringLiteral("%1:q%2").arg(lessonId).arg(question + 1);
    m_api.post(ApiEndpoints::exercise(lessonId), QJsonDocument(payload),
               [this, lessonId, key, answer, handler, payload](const ApiResponse& response) {
                   if (response.ok()) {
                       const bool correct = response.object().value(QStringLiteral("correct")).toBool();
                       const QString explanation =
                           JsonUtil::stringOr(response.object().value(QStringLiteral("explanation")));
                       m_workspace.recordSubmission(
                           key, {{QStringLiteral("answer"), answer}, {QStringLiteral("correct"), correct}});
                       if (handler)
                           handler(correct, explanation, false);
                       return;
                   }
                   if (response.offline()) {
                       m_offline.addSubmission(QStringLiteral("exercise"), lessonId, payload);
                       m_workspace.recordSubmission(
                           key, {{QStringLiteral("answer"), answer},
                                 {QStringLiteral("correct"), false},
                                 {QStringLiteral("pending"), true}});
                       if (handler)
                           handler(false, QStringLiteral("Your answer is saved on this device and will be "
                                                         "graded when the connection returns."),
                                   true);
                       return;
                   }
                   if (handler)
                       handler(false, response.actionableMessage(), false);
               },
               QStringLiteral("exercise-submit"));
}

void CourseService::submitExam(const QJsonObject& exam, const QJsonObject& answers,
                               const QString& attemptId, const QString& startedAt,
                               GradeHandler handler)
{
    const QJsonObject payload{{QStringLiteral("id"), attemptId},
                              {QStringLiteral("version"), exam.value(QStringLiteral("version")).toInt(1)},
                              {QStringLiteral("startedAt"), startedAt},
                              {QStringLiteral("answers"), answers}};
    const QString examId = JsonUtil::stringOr(exam.value(QStringLiteral("id")));
    m_api.post(ApiEndpoints::exam(examId), QJsonDocument(payload), [this, examId, payload, handler](const ApiResponse& response) {
        if (response.ok()) {
            const double score = response.object().value(QStringLiteral("score")).toDouble();
            const int correct = response.object().value(QStringLiteral("correctCount")).toInt();
            const int total = response.object().value(QStringLiteral("total")).toInt();
            const bool passed = response.object().value(QStringLiteral("passed")).toBool();
            m_workspace.updateState([&](QJsonObject& state) {
                QJsonObject attempts = state.value(QStringLiteral("examAttempts")).toObject();
                QJsonArray list = attempts.value(examId).toArray();
                list.append(response.object());
                attempts.insert(examId, list);
                state.insert(QStringLiteral("examAttempts"), attempts);
            });
            if (handler)
                handler(passed, QStringLiteral("Score: %1% (%2 / %3 correct)")
                                     .arg(score, 0, 'f', score == static_cast<int>(score) ? 0 : 1)
                                     .arg(correct)
                                     .arg(total),
                        false);
            return;
        }
        if (response.offline()) {
            m_offline.addSubmission(QStringLiteral("exam"), examId, payload);
            if (handler)
                handler(false, QStringLiteral("Your exam answers are saved and will be graded when the "
                                              "connection returns."),
                        true);
            return;
        }
        if (handler)
            handler(false, response.actionableMessage(), false);
    }, QStringLiteral("exam-submit"));
}

void CourseService::fetchExamAttempts(const QString& examId,
                                      std::function<void(const QJsonArray&, const QString&)> done)
{
    m_api.get(ApiEndpoints::examAttempts(examId), [done](const ApiResponse& response) {
        if (!response.ok()) {
            if (done)
                done({}, response.actionableMessage());
            return;
        }
        if (done)
            done(response.object().value(QStringLiteral("attempts")).toArray(), QString());
    }, QStringLiteral("exam-attempts"));
}

} // namespace quanta::desktop