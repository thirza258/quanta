#pragma once

#include <QObject>
#include <QStringList>

#include "app/AppContext.h"

namespace quanta::desktop {

class MainWindow;

class AppController : public QObject
{
    Q_OBJECT
public:
    explicit AppController(const AppContext& context, QObject* parent = nullptr);
    ~AppController() override;

    void start(const QStringList& arguments = {});
    void shutdown();
    void handleArguments(const QStringList& arguments);

private:
    void initializeServices();
    void connectSignals();
    void showLogin();
    void applyFirstRun();
    void changeWorkspace(const QString& path);
    void openQuantaFile(const QString& path);
    void checkRecovery();
    void checkForUpdates();

    AppContext m_context;
    MainWindow* m_window = nullptr;
    bool m_started = false;
};

} // namespace quanta::desktop