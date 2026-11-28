#pragma once

#include <QJsonObject>
#include <QWidget>

#include "app/AppContext.h"

class QLabel;
class QListWidget;
class QTableWidget;
class QTabWidget;
class QTextBrowser;
class QPushButton;

namespace quanta::desktop {

class ResearchPage : public QWidget
{
    Q_OBJECT
public:
    explicit ResearchPage(const AppContext& context, QWidget* parent = nullptr);

    void refresh();
    void openExperiment(const QString& experimentId);
    void newExperiment();

signals:
    void openStrategyLab();

private:
    void rebuildRegistry();
    void rebuildLocal();
    void showDetail(const QString& experimentId);
    void createExperiment();
    void startSelectedRun();
    void rerunSelected();
    void deleteSelected();
    void exportSelectedReport();
    void showLocalReport(const QString& id);
    void refreshQueue();

    AppContext m_context;
    QTabWidget* m_tabs = nullptr;
    QTableWidget* m_registry = nullptr;
    QTableWidget* m_local = nullptr;
    QTextBrowser* m_detail = nullptr;
    QListWidget* m_queue = nullptr;
    QLabel* m_emptyHint = nullptr;
    QPushButton* m_start = nullptr;
    QPushButton* m_rerun = nullptr;
    QPushButton* m_report = nullptr;
    QPushButton* m_delete = nullptr;
    QString m_selectedId;
    QJsonObject m_selectedDetail;
    QString m_selectedRunId;
};

} // namespace quanta::desktop