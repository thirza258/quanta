#pragma once

#include <QWidget>

#include <memory>

#include "app/AppContext.h"

class QUrl;

namespace quanta::desktop {

/// Read-only views of the labs' research objects (PRD §11.3, milestone M13):
/// research experiments, runs and studies; the model registry; the financial
/// data lab; risk reports; and market simulations. Each lab has a filterable,
/// sortable list and a detail view with the web's labels and an "Open on the
/// web" action. Nothing here creates, edits, runs or deletes: those workflows
/// stay on the web.
class LabsPage : public QWidget
{
    Q_OBJECT
public:
    explicit LabsPage(const AppContext& context, QWidget* parent = nullptr);
    ~LabsPage() override;

    /// Reloads the visible lab's list and selection; the other labs reload when next shown.
    void refresh();

signals:
    void loginRequested();

protected:
    void showEvent(QShowEvent* event) override;

private:
    struct Views;

    void buildResearch();
    void buildModels();
    void buildData();
    void buildRisk();
    void buildMarket();

    void loadTab(int index);
    void loadExperiments();
    void showExperiment(const QString& id);
    void showRun(const QString& runId, const QString& kind);
    void loadModels();
    void showModel(const QString& id);
    void showModelVersion(const QString& versionId);
    void loadDatasets();
    void showDataset(const QString& id);
    void showSeries(const QString& securityId);
    void loadRiskReports();
    void showRiskReport(const QString& id);
    void loadMarkets();
    void showMarket(const QString& id);
    void loadTape(qint64 offset);
    void openWeb(const QUrl& url);
    void updateTopUrls();
    QString serverUrl() const;

    AppContext m_context;
    std::unique_ptr<Views> m_views;
};

} // namespace quanta::desktop
