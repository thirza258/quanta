#pragma once

#include <QWidget>

#include "app/AppContext.h"

class QLineEdit;
class QComboBox;
class QStackedWidget;
class QVBoxLayout;

namespace quanta::desktop {

class CurriculumPage : public QWidget
{
    Q_OBJECT
public:
    explicit CurriculumPage(const AppContext& context, QWidget* parent = nullptr);

    void refresh();
    void openCourse(const QString& courseId);
    void showCatalog();

signals:
    void openLesson(const QString& lessonId);
    void openExam(const QString& examId);

private:
    void rebuildCatalog();
    void rebuildCourse();
    void updateHeader();

    AppContext m_context;
    QStackedWidget* m_stack = nullptr;
    QWidget* m_catalogView = nullptr;
    QWidget* m_courseView = nullptr;
    QLineEdit* m_search = nullptr;
    QComboBox* m_level = nullptr;
    QComboBox* m_domain = nullptr;
    QString m_courseId;
    QVBoxLayout* m_catalogLayout = nullptr;
    QVBoxLayout* m_courseLayout = nullptr;
};

} // namespace quanta::desktop