#include "ui/AssistantPanel.h"

#include "api/ApiClient.h"
#include "courses/CourseService.h"
#include "assistant/AssistantService.h"
#include "auth/AuthManager.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "ui/IconFactory.h"
#include "ui/DesignTokens.h"
#include "ui/Widgets.h"

#include <QApplication>
#include <QCheckBox>
#include <QComboBox>
#include <QDialog>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QListWidget>
#include <QMessageBox>
#include <QPointer>
#include <QPushButton>
#include <QScrollBar>
#include <QTextBrowser>
#include <QTextEdit>
#include <QVBoxLayout>

namespace quanta::desktop {

namespace {

QString escaped(const QString& text)
{
    return text.toHtmlEscaped();
}

QString roleLabel(const QString& role)
{
    return role == QLatin1String("user") ? QStringLiteral("You") : QStringLiteral("Quanta");
}

} // namespace

AssistantPanel::AssistantPanel(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    setMinimumWidth(320);
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(12, 10, 12, 10);
    layout->setSpacing(8);

    auto* header = new QHBoxLayout();
    auto* title = Ui::label(QStringLiteral("AI Assistant"), QStringLiteral("h3"));
    header->addWidget(title);
    header->addStretch();
    m_provider = Ui::badge(QStringLiteral("Cloud"), true);
    header->addWidget(m_provider);
    auto* clear = Ui::button(QStringLiteral("Clear"), QStringLiteral("Ghost"));
    connect(clear, &QPushButton::clicked, this, &AssistantPanel::clearConversation);
    header->addWidget(clear);
    layout->addLayout(header);

    m_contextLabel = Ui::muted(QStringLiteral("Context: none"));
    m_contextLabel->setWordWrap(true);
    layout->addWidget(m_contextLabel);

    auto* contextRow = new QHBoxLayout();
    m_lessonContext = new QCheckBox(QStringLiteral("Lesson"));
    m_editorContext = new QCheckBox(QStringLiteral("Editor"));
    m_errorContext = new QCheckBox(QStringLiteral("Compiler errors"));
    m_lessonContext->setChecked(m_context.settings->aiContextLesson());
    m_editorContext->setChecked(m_context.settings->aiContextEditor());
    m_errorContext->setChecked(m_context.settings->aiContextErrors());
    contextRow->addWidget(m_lessonContext);
    contextRow->addWidget(m_editorContext);
    contextRow->addWidget(m_errorContext);
    contextRow->addStretch();
    auto* preview = Ui::button(QStringLiteral("Preview"), QStringLiteral("Ghost"));
    connect(preview, &QPushButton::clicked, this, &AssistantPanel::showContextPreview);
    contextRow->addWidget(preview);
    layout->addLayout(contextRow);
    connect(m_lessonContext, &QCheckBox::toggled, this, [this]() {
        m_context.settings->setAiContext(m_lessonContext->isChecked(), m_editorContext->isChecked(),
                                         m_errorContext->isChecked(), false, false);
        updateContextLabel();
    });
    connect(m_editorContext, &QCheckBox::toggled, this, [this]() {
        m_context.settings->setAiContext(m_lessonContext->isChecked(), m_editorContext->isChecked(),
                                         m_errorContext->isChecked(), false, false);
        updateContextLabel();
    });
    connect(m_errorContext, &QCheckBox::toggled, this, [this]() {
        m_context.settings->setAiContext(m_lessonContext->isChecked(), m_editorContext->isChecked(),
                                         m_errorContext->isChecked(), false, false);
        updateContextLabel();
    });

    m_chat = new QTextBrowser();
    m_chat->setOpenExternalLinks(true);
    m_chat->document()->setDefaultStyleSheet(
        QStringLiteral(
            "body { color: palette(text); font-size: %1px; }"
            ".msg { margin: 8px 0; padding: 8px 10px; border-radius: %2px; background: palette(alternate-base); }"
            ".user { background: palette(highlight); color: palette(highlighted-text); }"
            // The speaker's name is read, so it sits on the type floor rather
            // than the 10px it used to be set in.
            ".role { font-size: %3px; font-weight: %4; opacity: 0.7; }"
            "pre { white-space: pre-wrap; font-family: monospace; }")
            .arg(tokens::kTextDense)
            .arg(tokens::kRadius)
            .arg(tokens::kTextXs)
            .arg(tokens::kWeightSemibold));
    layout->addWidget(m_chat, 1);

    m_files = new QListWidget();
    m_files->setMaximumHeight(110);
    m_files->hide();
    layout->addWidget(m_files);
    m_applyFiles = Ui::button(QStringLiteral("Apply generated file"));
    m_applyFiles->hide();
    connect(m_applyFiles, &QPushButton::clicked, this, [this]() {
        const int row = m_files->currentRow();
        if (row < 0 || row >= m_pendingFiles.size())
            return;
        const QJsonObject file = m_pendingFiles.at(row).toObject();
        emit applyFile(JsonUtil::stringOr(file.value(QStringLiteral("path"))),
                       JsonUtil::stringOr(file.value(QStringLiteral("content"))));
    });
    layout->addWidget(m_applyFiles);

    auto* inputRow = new QHBoxLayout();
    m_input = new QTextEdit();
    m_input->setPlaceholderText(QStringLiteral("Ask about the lesson, your code, or an error…"));
    m_input->setMaximumHeight(92);
    m_input->setTabChangesFocus(true);
    m_mode = new QComboBox();
    m_mode->addItem(QStringLiteral("Hint"), QStringLiteral("hint"));
    m_mode->addItem(QStringLiteral("Environment"), QStringLiteral("environment"));
    m_mode->addItem(QStringLiteral("Code"), QStringLiteral("code"));
    auto* inputColumn = new QVBoxLayout();
    inputColumn->addWidget(m_input);
    inputColumn->addWidget(m_mode);
    inputRow->addLayout(inputColumn, 1);
    m_send = Ui::button(QStringLiteral("Ask"), QStringLiteral("Primary"));
    connect(m_send, &QPushButton::clicked, this, &AssistantPanel::send);
    inputRow->addWidget(m_send, 0, Qt::AlignBottom);
    layout->addLayout(inputRow);
    m_status = Ui::muted(QStringLiteral("Context is sent only when you ask. Credentials and workspace files "
                                        "are never included automatically."));
    m_status->setWordWrap(true);
    layout->addWidget(m_status);

    connect(m_context.assistant, &AssistantService::statusChanged, this, &AssistantPanel::updatePrivacy);
    connect(m_context.assistant, &AssistantService::requestStarted, this, [this]() {
        m_busy = true;
        m_send->setEnabled(false);
        m_send->setText(QStringLiteral("Thinking…"));
    });
    connect(m_context.assistant, &AssistantService::requestFinished, this, [this]() {
        m_busy = false;
        m_send->setEnabled(m_context.api->online());
        m_send->setText(QStringLiteral("Ask"));
    });
    connect(m_context.api, &ApiClient::onlineChanged, this, [this](bool online) {
        m_send->setEnabled(online);
        m_status->setText(online ? QStringLiteral("Cloud request · course context only. "
                                                  "Preview exactly what will be sent.")
                                 : QStringLiteral("The cloud assistant requires a server connection. "
                                                  "Local lessons and tools remain available."));
    });
    m_context.assistant->refreshStatus();
    updatePrivacy();
    updateContextLabel();
    m_send->setEnabled(m_context.api->online());
}

void AssistantPanel::setContext(const QString& courseId, const QString& lessonId,
                                const QString& title, const QString& code, const QString& compileError)
{
    m_courseId = courseId;
    m_lessonId = lessonId;
    m_title = title;
    m_code = code;
    m_compileError = compileError;
    updateContextLabel();
}

void AssistantPanel::clearConversation()
{
    m_history = QJsonArray();
    m_chat->clear();
    m_files->clear();
    m_files->hide();
    m_applyFiles->hide();
    m_pendingFiles = QJsonArray();
}

void AssistantPanel::updateContextLabel()
{
    QStringList parts;
    if (m_lessonContext->isChecked() && !m_title.isEmpty())
        parts.append(QStringLiteral("Lesson: %1").arg(m_title));
    else if (!m_title.isEmpty())
        parts.append(QStringLiteral("Lesson: not sent"));
    if (m_editorContext->isChecked() && !m_code.isEmpty())
        parts.append(QStringLiteral("Editor code: %1 chars").arg(m_code.size()));
    if (m_errorContext->isChecked() && !m_compileError.isEmpty())
        parts.append(QStringLiteral("Compiler errors"));
    m_contextLabel->setText(parts.isEmpty() ? QStringLiteral("Context: none")
                                            : QStringLiteral("Context: %1").arg(parts.join(QStringLiteral(" · "))));
}

void AssistantPanel::updatePrivacy()
{
    m_provider->setText(m_context.assistant->available()
                            ? (m_context.assistant->cloud() ? QStringLiteral("CLOUD") : QStringLiteral("LOCAL"))
                            : QStringLiteral("UNAVAILABLE"));
    m_provider->setToolTip(m_context.assistant->providerName() + QLatin1Char('\n')
                           + m_context.assistant->privacyLabel());
    m_status->setText(QStringLiteral("%1 · requests leave this device only when you press Ask.")
                          .arg(m_context.assistant->privacyLabel()));
}

void AssistantPanel::showContextPreview()
{
    QJsonObject preview;
    if (m_lessonContext->isChecked() && !m_lessonId.isEmpty()) {
        preview.insert(QStringLiteral("course_id"), m_courseId);
        preview.insert(QStringLiteral("lesson_id"), m_lessonId);
    }
    if (m_editorContext->isChecked() && !m_code.isEmpty()) {
        preview.insert(QStringLiteral("code"),
                       m_code.left(4000) + (m_code.size() > 4000 ? QStringLiteral("\n…") : QString()));
    }
    if (m_errorContext->isChecked() && !m_compileError.isEmpty())
        preview.insert(QStringLiteral("error"), m_compileError.left(4000));
    QDialog dialog(this);
    dialog.setWindowTitle(QStringLiteral("AI context preview"));
    dialog.resize(620, 480);
    auto* layout = new QVBoxLayout(&dialog);
    layout->addWidget(Ui::muted(QStringLiteral("This is the exact local context that will accompany your next "
                                               "question. Account credentials, cookies, and other workspace "
                                               "files are not included.")));
    auto* view = new QTextBrowser(&dialog);
    view->setPlainText(QString::fromUtf8(JsonUtil::pretty(QJsonDocument(preview))));
    layout->addWidget(view);
    auto* close = Ui::button(QStringLiteral("Close"), QStringLiteral("Primary"));
    connect(close, &QPushButton::clicked, &dialog, &QDialog::accept);
    layout->addWidget(close, 0, Qt::AlignRight);
    dialog.exec();
}

void AssistantPanel::send()
{
    if (m_busy)
        return;
    const QString message = m_input->toPlainText().trimmed();
    if (message.isEmpty())
        return;
    if (!m_context.api->online()) {
        m_status->setText(QStringLiteral("The cloud assistant is unavailable offline. Your question was not sent."));
        return;
    }
    appendMessage(QStringLiteral("user"), message);
    m_input->clear();
    AIRequest request;
    request.courseId = effectiveCourse();
    request.message = message;
    request.mode = m_mode->currentData().toString();
    request.platform = AssistantService::platformName();
    request.history = contextHistory();
    if (m_lessonContext->isChecked())
        request.lessonId = m_lessonId;
    if (m_editorContext->isChecked())
        request.code = m_code;
    if (m_errorContext->isChecked())
        request.error = m_compileError;
    const QPointer<AssistantPanel> guard(this);
    m_context.assistant->send(request, [guard, message](const AIResponse& response) {
        if (!guard)
            return;
        if (!response.ok) {
            guard->appendMessage(QStringLiteral("assistant"),
                          QStringLiteral("I could not complete that request.\n\n%1").arg(response.error));
            guard->m_status->setText(response.error);
            return;
        }
        guard->appendMessage(QStringLiteral("assistant"), response.message);
        guard->m_history.append(QJsonObject{{QStringLiteral("role"), QStringLiteral("user")},
                                     {QStringLiteral("content"), message.left(16000)}});
        guard->m_history.append(QJsonObject{{QStringLiteral("role"), QStringLiteral("assistant")},
                                     {QStringLiteral("content"), response.message.left(16000)}});
        while (guard->m_history.size() > 10)
            guard->m_history.removeFirst();
        guard->m_pendingFiles = response.files;
        guard->m_files->clear();
        for (const QJsonValue& value : response.files) {
            const QJsonObject file = value.toObject();
            guard->m_files->addItem(QStringLiteral("%1  ·  %2")
                                 .arg(JsonUtil::stringOr(file.value(QStringLiteral("path"))),
                                      JsonUtil::stringOr(file.value(QStringLiteral("language")))));
        }
        const bool hasFiles = !response.files.isEmpty();
        guard->m_files->setVisible(hasFiles);
        guard->m_applyFiles->setVisible(hasFiles);
        if (hasFiles)
            guard->m_files->setCurrentRow(0);
    });
}

QJsonArray AssistantPanel::contextHistory() const
{
    return m_history;
}

QString AssistantPanel::effectiveCourse() const
{
    if (!m_courseId.isEmpty())
        return m_courseId;
    if (m_context.courses->hasCatalog()) {
        const QJsonObject course = m_context.courses->catalog().first().toObject();
        const QString id = JsonUtil::stringOr(course.value(QStringLiteral("id")));
        if (!id.isEmpty())
            return id;
    }
    return QStringLiteral("trading-fundamentals");
}

void AssistantPanel::appendMessage(const QString& role, const QString& text)
{
    const QString html = QStringLiteral(
                             "<div class=\"msg %1\"><div class=\"role\">%2</div><pre>%3</pre></div>")
                             .arg(role == QLatin1String("user") ? QStringLiteral("user") : QString(),
                                  roleLabel(role), escaped(text));
    m_chat->append(html);
    m_chat->verticalScrollBar()->setValue(m_chat->verticalScrollBar()->maximum());
}

} // namespace quanta::desktop