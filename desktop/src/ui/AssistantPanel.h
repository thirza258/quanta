#pragma once

#include <QJsonArray>
#include <QJsonObject>
#include <QWidget>

#include "app/AppContext.h"

class QCheckBox;
class QComboBox;
class QLabel;
class QListWidget;
class QPushButton;
class QTextBrowser;
class QTextEdit;

namespace quanta::desktop {

class AssistantPanel : public QWidget
{
    Q_OBJECT
public:
    explicit AssistantPanel(const AppContext& context, QWidget* parent = nullptr);

    void setContext(const QString& courseId, const QString& lessonId, const QString& title,
                    const QString& code, const QString& compileError);
    void clearConversation();

signals:
    void applyFile(const QString& path, const QString& content);

private:
    void send();
    void appendMessage(const QString& role, const QString& text);
    void showContextPreview();
    void updatePrivacy();
    void updateContextLabel();
    QJsonArray contextHistory() const;
    QString effectiveCourse() const;

    AppContext m_context;
    QTextBrowser* m_chat = nullptr;
    QTextEdit* m_input = nullptr;
    QComboBox* m_mode = nullptr;
    QPushButton* m_send = nullptr;
    QLabel* m_provider = nullptr;
    QLabel* m_contextLabel = nullptr;
    QLabel* m_status = nullptr;
    QCheckBox* m_lessonContext = nullptr;
    QCheckBox* m_editorContext = nullptr;
    QCheckBox* m_errorContext = nullptr;
    QListWidget* m_files = nullptr;
    QPushButton* m_applyFiles = nullptr;
    QString m_courseId;
    QString m_lessonId;
    QString m_title;
    QString m_code;
    QString m_compileError;
    QJsonArray m_history;
    QJsonArray m_pendingFiles;
    bool m_busy = false;
};

} // namespace quanta::desktop