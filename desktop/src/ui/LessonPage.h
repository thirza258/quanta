#pragma once

#include <QWidget>

#include "app/AppContext.h"

class QListWidget;
class QLabel;
class QPlainTextEdit;
class QScrollArea;
class QVBoxLayout;
class QPushButton;
class QTextBrowser;
class QTextEdit;

namespace quanta::desktop {

class LessonPage : public QWidget
{
    Q_OBJECT
public:
    explicit LessonPage(const AppContext& context, QWidget* parent = nullptr);

    void loadLesson(const QString& lessonId);
    QString currentLessonId() const { return m_lessonId; }

signals:
    void openLesson(const QString& lessonId);
    void backToCourse(const QString& courseId);
    void openAssistant();

private:
    void rebuild();
    void refreshNavigation();
    void runExample(const QString& code);
    void submitExercise(int question, int answer);
    void saveNotes();
    QWidget* buildExerciseCard(const QJsonObject& exercise, int index);
    QString renderMarkdown(const QJsonObject& lesson) const;

    AppContext m_context;
    QString m_lessonId;
    QListWidget* m_navigation = nullptr;
    QScrollArea* m_scroll = nullptr;
    QWidget* m_content = nullptr;
    QVBoxLayout* m_contentLayout = nullptr;
    QLabel* m_courseLabel = nullptr;
    QLabel* m_progressLabel = nullptr;
    QPushButton* m_completeButton = nullptr;
    QPushButton* m_downloadButton = nullptr;
    QTextBrowser* m_reader = nullptr;
    QTextEdit* m_notes = nullptr;
    QPlainTextEdit* m_output = nullptr;
    QPushButton* m_runButton = nullptr;
    QPushButton* m_cancelButton = nullptr;
    QLabel* m_executionStatus = nullptr;
    QString m_executionJob;
    QString m_code;
    bool m_loadingNotes = false;
};

} // namespace quanta::desktop