#pragma once

#include <QDialog>
#include <QJsonArray>
#include <QJsonObject>
#include <QStringList>
#include <QVector>

#include "app/AppContext.h"
#include "system/CrashRecovery.h"

class QCheckBox;
class QLineEdit;
class QListWidget;
class QPushButton;
class QLabel;
class QComboBox;

namespace quanta::desktop {

struct CommandItem
{
    QString id;
    QString title;
    QString shortcut;
    QString category;
};

class CommandPalette : public QDialog
{
    Q_OBJECT
public:
    explicit CommandPalette(const QVector<CommandItem>& commands, QWidget* parent = nullptr);
    QString selectedCommand() const;

protected:
    bool eventFilter(QObject* watched, QEvent* event) override;

private:
    QLineEdit* m_search = nullptr;
    QListWidget* m_list = nullptr;
    QVector<CommandItem> m_commands;
};

struct SearchHit
{
    QString type;
    QString id;
    QString title;
    QString subtitle;
};

class GlobalSearchDialog : public QDialog
{
    Q_OBJECT
public:
    explicit GlobalSearchDialog(const AppContext& context, QWidget* parent = nullptr);

    SearchHit selectedHit() const;

protected:
    bool eventFilter(QObject* watched, QEvent* event) override;

private:
    void rebuild();
    QLineEdit* m_search = nullptr;
    QListWidget* m_results = nullptr;
    QVector<SearchHit> m_hits;
    AppContext m_context;
};

class LoginDialog : public QDialog
{
    Q_OBJECT
public:
    explicit LoginDialog(const AppContext& context, QWidget* parent = nullptr);

protected:
    void showEvent(QShowEvent* event) override;

private:
    void setBusy(bool busy);
    void updateServerLabel();
    void submit(bool registering);

    AppContext m_context;
    QLineEdit* m_email = nullptr;
    QLineEdit* m_password = nullptr;
    QLineEdit* m_name = nullptr;
    QLineEdit* m_server = nullptr;
    QLabel* m_message = nullptr;
    QPushButton* m_login = nullptr;
    QPushButton* m_register = nullptr;
    QPushButton* m_guest = nullptr;
    bool m_registerMode = false;
    bool m_busy = false;
};

class FirstRunWizard : public QDialog
{
    Q_OBJECT
public:
    explicit FirstRunWizard(const AppContext& context, QWidget* parent = nullptr);

    QString workspacePath() const;
    QString serverUrl() const;
    QString sandboxMode() const;
    bool executeLocal() const;

private:
    AppContext m_context;
    QLineEdit* m_workspace = nullptr;
    QLineEdit* m_server = nullptr;
    QComboBox* m_execution = nullptr;
    QLabel* m_detected = nullptr;
};

class EnvironmentDoctorDialog : public QDialog
{
    Q_OBJECT
public:
    explicit EnvironmentDoctorDialog(const AppContext& context, QWidget* parent = nullptr);

private:
    void runChecks();
    void render(const QVector<struct DoctorCheck>& checks);
    AppContext m_context;
    QListWidget* m_list = nullptr;
    QLabel* m_summary = nullptr;
    QPushButton* m_retry = nullptr;
};

class ConflictDialog : public QDialog
{
    Q_OBJECT
public:
    enum class Choice { Merge, KeepLocal, KeepServer, Later };
    explicit ConflictDialog(const QString& reason, const QJsonObject& local,
                            const QJsonObject& remote, QWidget* parent = nullptr);

    Choice choice() const { return m_choice; }

private:
    Choice m_choice = Choice::Later;
};

class ExamDialog : public QDialog
{
    Q_OBJECT
public:
    explicit ExamDialog(const AppContext& context, const QJsonObject& exam,
                        QWidget* parent = nullptr);

private:
    void submit();
    void showResult(bool passed, const QString& explanation, bool pending);

    AppContext m_context;
    QJsonObject m_exam;
    QJsonObject m_answers;
    QVector<QComboBox*> m_selectors;
    QPushButton* m_submit = nullptr;
    QLabel* m_resultLabel = nullptr;
    QString m_attemptId;
    QString m_startedAt;
};

class RecoveryDialog : public QDialog
{
    Q_OBJECT
public:
    explicit RecoveryDialog(const QVector<RecoveryItem>& items, QWidget* parent = nullptr);
    bool restoreRequested() const { return m_restore; }

private:
    bool m_restore = false;
};

class ErrorDialog : public QDialog
{
    Q_OBJECT
public:
    enum class Action { None, Retry, Settings, Offline };
    explicit ErrorDialog(const QString& title, const QString& message, const QString& details,
                         bool networkError, QWidget* parent = nullptr);
    Action action() const { return m_action; }

private:
    Action m_action = Action::None;
};

class NewSimulatorRunDialog : public QDialog
{
    Q_OBJECT
public:
    explicit NewSimulatorRunDialog(const AppContext& context, QWidget* parent = nullptr);

    QString mode() const;
    QString account() const;
    qint64 seed() const;
    QString symbol() const;
    double commission() const;

private:
    QComboBox* m_mode = nullptr;
    QComboBox* m_account = nullptr;
    QLineEdit* m_seed = nullptr;
    QComboBox* m_symbol = nullptr;
    QLineEdit* m_commission = nullptr;
};

class NewExperimentDialog : public QDialog
{
    Q_OBJECT
public:
    explicit NewExperimentDialog(const AppContext& context, QWidget* parent = nullptr);

    QString title() const;
    QString hypothesis() const;
    QJsonObject spec() const;
    bool runNow() const;

private:
    QJsonObject m_defaultSpec;
    QJsonArray m_templates;
    QLineEdit* m_title = nullptr;
    QLineEdit* m_hypothesis = nullptr;
    QComboBox* m_template = nullptr;
    QComboBox* m_dataset = nullptr;
    QLineEdit* m_symbol = nullptr;
    QCheckBox* m_runNow = nullptr;
};

} // namespace quanta::desktop