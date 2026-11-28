#pragma once

#include <QDialog>

#include "app/AppContext.h"

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QSpinBox;
class QStackedWidget;
class QDoubleSpinBox;

namespace quanta::desktop {

class SettingsDialog : public QDialog
{
    Q_OBJECT
public:
    explicit SettingsDialog(const AppContext& context, QWidget* parent = nullptr);

    void selectPage(const QString& title);

signals:
    void workspaceChangeRequested(const QString& path);
    void accountRequested();
    void signOutRequested();
    void themeChanged();

private:
    void buildGeneral();
    void buildAccount();
    void buildApi();
    void buildAi();
    void buildExecution();
    void buildTrading();
    void buildStorage();
    void buildNotifications();
    void buildAbout();
    void addPage(const QString& title, QWidget* page);
    void testConnection();
    void chooseWorkspace();
    void choosePython();
    void chooseCCompiler();
    void chooseCppCompiler();
    void refreshDetectedCompilers();
    void apply();

    AppContext m_context;
    QListWidget* m_categories = nullptr;
    QStackedWidget* m_pages = nullptr;
    QLineEdit* m_workspace = nullptr;
    QComboBox* m_theme = nullptr;
    QComboBox* m_language = nullptr;
    QLineEdit* m_server = nullptr;
    QSpinBox* m_timeout = nullptr;
    QLabel* m_connectionStatus = nullptr;
    QLabel* m_apiVersion = nullptr;
    QLabel* m_accountLabel = nullptr;
    QLabel* m_syncLabel = nullptr;
    QSpinBox* m_executionTimeout = nullptr;
    QSpinBox* m_memoryLimit = nullptr;
    QComboBox* m_sandbox = nullptr;
    QLineEdit* m_python = nullptr;
    QLineEdit* m_cCompiler = nullptr;
    QLineEdit* m_cppCompiler = nullptr;
    QLabel* m_detectedCompilers = nullptr;
    QDoubleSpinBox* m_commission = nullptr;
    QComboBox* m_interval = nullptr;
    QCheckBox* m_notifications = nullptr;
    QCheckBox* m_jobNotifications = nullptr;
    QCheckBox* m_updateCheck = nullptr;
    QCheckBox* m_verboseLogs = nullptr;
    QCheckBox* m_aiLesson = nullptr;
    QCheckBox* m_aiEditor = nullptr;
    QCheckBox* m_aiErrors = nullptr;
    QLabel* m_aiStatus = nullptr;
    QPushButton* m_testButton = nullptr;
};

} // namespace quanta::desktop