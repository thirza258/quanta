#pragma once

#include <QWidget>

#include "app/AppContext.h"

class QVBoxLayout;

namespace quanta::desktop {

class DashboardPage : public QWidget
{
    Q_OBJECT
public:
    explicit DashboardPage(const AppContext& context, QWidget* parent = nullptr);

    void refresh();

signals:
    void openLesson(const QString& lessonId);
    void openCourse(const QString& courseId);
    void openSimulator();
    void openStrategyLab();
    void openResearch(const QString& experimentId);
    void openDatasets();
    void openProjects();
    void openCertificates();
    void openAssistant();

private:
    void rebuild();
    QWidget* buildContinueCard();
    QWidget* buildResearchCard();
    QWidget* buildSimulatorCard();
    QWidget* buildWorkspaceCard();

    AppContext m_context;
    QVBoxLayout* m_layout = nullptr;
};

} // namespace quanta::desktop