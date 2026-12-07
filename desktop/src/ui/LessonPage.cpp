#include "ui/LessonPage.h"

#include "assistant/AssistantService.h"
#include "courses/CourseService.h"
#include "execution/ExecutionManager.h"
#include "settings/Settings.h"
#include "system/JsonUtil.h"
#include "ui/IconFactory.h"
#include "ui/DesignTokens.h"
#include "ui/Theme.h"
#include "ui/Widgets.h"
#include "workspace/WorkspaceManager.h"

#include <QAbstractTextDocumentLayout>
#include <QButtonGroup>
#include <QHBoxLayout>
#include <QJsonDocument>
#include <QLabel>
#include <QMessageBox>
#include <QListWidget>
#include <QPlainTextEdit>
#include <QProgressBar>
#include <QPushButton>
#include <QRadioButton>
#include <QScrollArea>
#include <QSplitter>
#include <QStyle>
#include <QTextBrowser>
#include <QTextCursor>
#include <QTextDocument>
#include <QTextEdit>
#include <QTimer>
#include <QVBoxLayout>

namespace quanta::desktop {

namespace {

QString markdownForTerms(const QJsonArray& terms)
{
    if (terms.isEmpty())
        return {};
    QString result;
    for (const QJsonValue& value : terms) {
        const QJsonObject term = value.toObject();
        if (term.isEmpty()) {
            if (value.isString())
                result += QStringLiteral("- %1\n").arg(value.toString());
            continue;
        }
        result += QStringLiteral("- **%1** — %2\n")
                      .arg(JsonUtil::stringOr(term.value(QStringLiteral("term"))),
                           JsonUtil::stringOr(term.value(QStringLiteral("definition"))));
    }
    return result;
}

QString markdownForRealWorld(const QJsonValue& value)
{
    if (value.isString())
        return value.toString();
    if (!value.isObject())
        return {};
    const QJsonObject object = value.toObject();
    QString result;
    for (auto it = object.constBegin(); it != object.constEnd(); ++it) {
        const QString text = it.value().isString() ? it.value().toString()
                                                   : QString::fromUtf8(JsonUtil::compact(QJsonDocument(it.value().toObject())));
        result += QStringLiteral("### %1\n\n%2\n\n").arg(it.key(), text);
    }
    return result;
}

} // namespace

LessonPage::LessonPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    setObjectName(QStringLiteral("Page"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(0, 0, 0, 0);
    auto* splitter = new QSplitter(Qt::Horizontal, this);
    splitter->setChildrenCollapsible(false);

    auto* left = new QWidget();
    left->setMinimumWidth(220);
    left->setMaximumWidth(330);
    auto* leftLayout = new QVBoxLayout(left);
    leftLayout->setContentsMargins(16, 18, 10, 16);
    leftLayout->setSpacing(8);
    m_courseLabel = Ui::label(QString(), QStringLiteral("h3"));
    m_courseLabel->setWordWrap(true);
    leftLayout->addWidget(m_courseLabel);
    auto* back = Ui::button(QStringLiteral("← Course overview"), QStringLiteral("Ghost"));
    connect(back, &QPushButton::clicked, this, [this]() {
        if (!m_lessonId.isEmpty())
            emit backToCourse(m_context.courses->courseIdForLesson(m_lessonId));
    });
    leftLayout->addWidget(back);
    m_progressLabel = Ui::muted(QString());
    leftLayout->addWidget(m_progressLabel);
    m_navigation = new QListWidget();
    m_navigation->setObjectName(QStringLiteral("NavList"));
    leftLayout->addWidget(m_navigation, 1);
    connect(m_navigation, &QListWidget::itemClicked, this, [this](QListWidgetItem* item) {
        const QString id = item->data(Qt::UserRole).toString();
        if (!id.isEmpty() && id != m_lessonId)
            emit openLesson(id);
    });
    splitter->addWidget(left);

    m_scroll = new QScrollArea();
    m_scroll->setWidgetResizable(true);
    m_content = new QWidget();
    m_contentLayout = new QVBoxLayout(m_content);
    m_contentLayout->setContentsMargins(34, 24, 36, 36);
    m_contentLayout->setSpacing(14);
    m_scroll->setWidget(m_content);
    splitter->addWidget(m_scroll);
    splitter->setStretchFactor(0, 0);
    splitter->setStretchFactor(1, 1);
    splitter->setSizes({260, 1000});
    layout->addWidget(splitter);

    connect(m_context.courses, &CourseService::catalogChanged, this, [this]() {
        if (!m_lessonId.isEmpty())
            rebuild();
    });
    connect(m_context.workspace, &WorkspaceManager::stateChanged, this, [this]() {
        refreshNavigation();
    });
    connect(m_context.execution, &ExecutionManager::jobOutput, this,
            [this](const QString& id, const QString&, const QString& text) {
                if (id == m_executionJob && m_output) {
                    m_output->moveCursor(QTextCursor::End);
                    m_output->insertPlainText(text);
                }
            });
    connect(m_context.execution, &ExecutionManager::jobFinished, this,
            [this](const QString& id, const ExecutionResult& result) {
                if (id != m_executionJob)
                    return;
                m_executionJob.clear();
                if (m_executionStatus) {
                    const QString status = result.success
                        ? QStringLiteral("Finished in %1 ms").arg(result.durationMs)
                        : (result.error.isEmpty() ? QStringLiteral("Exited with code %1").arg(result.exitCode)
                                                  : result.error);
                    m_executionStatus->setText(status);
                    m_executionStatus->setProperty("role", result.success ? QStringLiteral("positive")
                                                                          : QStringLiteral("negative"));
                    m_executionStatus->style()->unpolish(m_executionStatus);
                    m_executionStatus->style()->polish(m_executionStatus);
                }
                if (m_runButton)
                    m_runButton->setEnabled(true);
                if (m_cancelButton)
                    m_cancelButton->setEnabled(false);
            });
}

void LessonPage::loadLesson(const QString& lessonId)
{
    if (lessonId.isEmpty())
        return;
    m_lessonId = lessonId;
    m_context.workspace->setLastLesson(lessonId);
    rebuild();
}

void LessonPage::rebuild()
{
    while (QLayoutItem* item = m_contentLayout->takeAt(0)) {
        if (item->widget())
            item->widget()->deleteLater();
        delete item;
    }
    m_reader = nullptr;
    m_notes = nullptr;
    m_output = nullptr;
    m_runButton = nullptr;
    m_executionStatus = nullptr;
    m_completeButton = nullptr;
    m_downloadButton = nullptr;
    m_executionJob.clear();

    const QJsonObject lesson = m_context.courses->lesson(m_lessonId);
    if (lesson.isEmpty()) {
        auto* empty = new EmptyState();
        empty->setContent(QStringLiteral("Lesson unavailable"),
                          QStringLiteral("This lesson is not in the downloaded catalog. Connect and refresh "
                                         "the curriculum, or choose another lesson."),
                          QStringLiteral("Back to curriculum"));
        connect(empty, &EmptyState::actionClicked, this, [this]() {
            emit backToCourse(m_context.courses->courseIdForLesson(m_lessonId));
        });
        m_contentLayout->addWidget(empty);
        m_contentLayout->addStretch();
        refreshNavigation();
        return;
    }

    const QString courseId = JsonUtil::stringOr(lesson.value(QStringLiteral("courseId")));
    m_courseLabel->setText(JsonUtil::stringOr(lesson.value(QStringLiteral("courseTitle"))));
    const QJsonArray lessons = m_context.courses->lessons(courseId);
    int position = 0;
    for (int index = 0; index < lessons.size(); ++index) {
        if (JsonUtil::stringOr(lessons.at(index).toObject().value(QStringLiteral("id"))) == m_lessonId) {
            position = index;
            break;
        }
    }
    m_progressLabel->setText(QStringLiteral("Lesson %1 of %2 · %3 min")
                                 .arg(position + 1)
                                 .arg(lessons.size())
                                 .arg(lesson.value(QStringLiteral("minutes")).toInt()));

    auto* breadcrumb = Ui::muted(QStringLiteral("%1  ›  Lesson %2")
                                     .arg(JsonUtil::stringOr(lesson.value(QStringLiteral("courseTitle"))),
                                          m_lessonId));
    m_contentLayout->addWidget(breadcrumb);
    auto* title = Ui::label(JsonUtil::stringOr(lesson.value(QStringLiteral("title"))), QStringLiteral("h1"));
    title->setWordWrap(true);
    m_contentLayout->addWidget(title);
    auto* subtitle = Ui::muted(JsonUtil::stringOr(lesson.value(QStringLiteral("subtitle"))));
    subtitle->setWordWrap(true);
    m_contentLayout->addWidget(subtitle);

    auto* actions = new QHBoxLayout();
    const bool completed = m_context.courses->isLessonComplete(m_lessonId);
    m_completeButton = Ui::button(completed ? QStringLiteral("Completed") : QStringLiteral("Mark complete"),
                                  completed ? QString() : QStringLiteral("Primary"));
    m_completeButton->setIcon(IconFactory::icon(AppIcon::Check, 15));
    m_completeButton->setEnabled(!completed);
    connect(m_completeButton, &QPushButton::clicked, this, [this]() {
        m_context.workspace->markLessonComplete(m_lessonId);
        if (m_completeButton) {
            m_completeButton->setText(QStringLiteral("Completed"));
            m_completeButton->setEnabled(false);
        }
        refreshNavigation();
    });
    actions->addWidget(m_completeButton);
    m_downloadButton = Ui::button(QStringLiteral("Save offline"), QStringLiteral("Ghost"));
    m_downloadButton->setIcon(IconFactory::icon(AppIcon::Download, 15));
    connect(m_downloadButton, &QPushButton::clicked, this, [this]() {
        m_context.courses->downloadLesson(m_lessonId, [this](bool ok, const QString& error) {
            if (!m_downloadButton)
                return;
            m_downloadButton->setText(ok ? QStringLiteral("Saved offline")
                                         : QStringLiteral("Save failed"));
            m_downloadButton->setToolTip(error);
        });
    });
    actions->addWidget(m_downloadButton);
    auto* ask = Ui::button(QStringLiteral("Ask about this lesson"), QStringLiteral("Ghost"));
    ask->setIcon(IconFactory::icon(AppIcon::Assistant, 15));
    connect(ask, &QPushButton::clicked, this, &LessonPage::openAssistant);
    actions->addWidget(ask);
    actions->addStretch();
    m_contentLayout->addLayout(actions);

    const QString objective = JsonUtil::stringOr(lesson.value(QStringLiteral("objective")));
    if (!objective.isEmpty()) {
        auto* card = new Card();
        card->body()->addWidget(Ui::label(QStringLiteral("Objective"), QStringLiteral("badgeMuted")));
        auto* label = Ui::muted(objective);
        label->setWordWrap(true);
        card->body()->addWidget(label);
        m_contentLayout->addWidget(card);
    }

    m_reader = new QTextBrowser();
    m_reader->setOpenExternalLinks(true);
    m_reader->setFrameShape(QFrame::NoFrame);
    m_reader->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    m_reader->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    // Lesson prose is the one place in the desktop that is read rather than
    // scanned, so it takes the web's long-form size and leading.
    m_reader->document()->setDefaultStyleSheet(
        QStringLiteral(
            "body { color: palette(text); font-size: %1px; line-height: %2; }"
            "h1,h2,h3 { color: palette(text); margin-top: 18px; margin-bottom: 8px; }"
            "h2 { font-size: %3px; } h3 { font-size: %4px; }"
            "p { margin: 8px 0 12px 0; } li { margin-bottom: 4px; }"
            "code { font-family: monospace; background: palette(alternate-base); padding: 1px 4px; }"
            "pre { background: palette(alternate-base); padding: 10px; }"
            "blockquote { border-left: 3px solid %5; margin-left: 0; padding-left: 12px; color: %6; }"
            "table { border-collapse: collapse; } td,th { border: 1px solid palette(mid); padding: 4px 7px; }")
            .arg(tokens::kTextBase)
            .arg(tokens::kLeadingRelaxed)
            .arg(tokens::kTextXl)
            .arg(tokens::kTextLg)
            .arg(Theme::current().accent.name(),
                 // Quoted prose is still prose: it takes the secondary text
                 // colour, not the border colour Qt's palette(mid) now carries.
                 Theme::current().secondary.name()));
    m_reader->setMarkdown(renderMarkdown(lesson));
    auto adjustHeight = [this]() {
        if (!m_reader)
            return;
        m_reader->document()->setTextWidth(qMax(200, m_reader->viewport()->width()));
        const int height = static_cast<int>(m_reader->document()->size().height()) + 16;
        m_reader->setFixedHeight(qMax(200, height));
    };
    connect(m_reader->document()->documentLayout(), &QAbstractTextDocumentLayout::documentSizeChanged,
            this, [adjustHeight](const QSizeF&) { adjustHeight(); });
    adjustHeight();
    m_contentLayout->addWidget(m_reader);

    const QString code = JsonUtil::stringOr(lesson.value(QStringLiteral("code")));
    if (!code.isEmpty()) {
        m_code = code;
        auto* codeCard = new Card(nullptr, QStringLiteral("Example"));
        auto* codeView = new QPlainTextEdit();
        codeView->setReadOnly(true);
        codeView->setPlainText(code);
        codeView->setMaximumHeight(220);
        const QFont mono = Theme::monoFont(tokens::kTextDense);
        codeView->setFont(mono);
        codeCard->body()->addWidget(codeView);
        auto* runRow = new QHBoxLayout();
        m_runButton = Ui::button(QStringLiteral("Run example"));
        m_runButton->setIcon(IconFactory::icon(AppIcon::Play, 14));
        m_cancelButton = Ui::button(QStringLiteral("Cancel"), QStringLiteral("Ghost"));
        m_cancelButton->setEnabled(false);
        m_executionStatus = Ui::muted(QString());
        runRow->addWidget(m_runButton);
        runRow->addWidget(m_cancelButton);
        runRow->addWidget(m_executionStatus, 1);
        codeCard->body()->addLayout(runRow);
        m_output = new QPlainTextEdit();
        m_output->setReadOnly(true);
        m_output->setMaximumHeight(170);
        m_output->setPlaceholderText(QStringLiteral("Output appears here."));
        m_output->setFont(mono);
        codeCard->body()->addWidget(m_output);
        connect(m_runButton, &QPushButton::clicked, this, [this]() { runExample(m_code); });
        connect(m_cancelButton, &QPushButton::clicked, this, [this]() {
            if (!m_executionJob.isEmpty())
                m_context.execution->cancel(m_executionJob);
        });
        const bool looksNative = code.contains(QStringLiteral("#include"))
            || code.contains(QStringLiteral("int main"));
        if (looksNative) {
            m_runButton->setEnabled(false);
            m_executionStatus->setText(QStringLiteral("Native example · create a C/C++ project to build and run it."));
            m_output->setPlainText(code);
        }
        m_contentLayout->addWidget(codeCard);
    }

    QJsonArray exercises;
    if (lesson.value(QStringLiteral("exercises")).isArray())
        exercises = lesson.value(QStringLiteral("exercises")).toArray();
    else if (lesson.value(QStringLiteral("exercise")).isObject())
        exercises.append(lesson.value(QStringLiteral("exercise")));
    for (int index = 0; index < exercises.size(); ++index)
        m_contentLayout->addWidget(buildExerciseCard(exercises.at(index).toObject(), index));

    auto* notesCard = new Card(nullptr, QStringLiteral("Your notes"));
    m_notes = new QTextEdit();
    m_notes->setPlaceholderText(QStringLiteral("Notes stay in this workspace and sync with your account."));
    m_notes->setMaximumHeight(140);
    m_loadingNotes = true;
    m_notes->setPlainText(m_context.workspace->draft(m_lessonId));
    m_loadingNotes = false;
    notesCard->body()->addWidget(m_notes);
    auto* notesTimer = new QTimer(notesCard);
    notesTimer->setSingleShot(true);
    notesTimer->setInterval(600);
    connect(m_notes, &QTextEdit::textChanged, this, [this, notesTimer]() {
        if (m_loadingNotes)
            return;
        notesTimer->start();
    });
    connect(notesTimer, &QTimer::timeout, this, &LessonPage::saveNotes);
    m_contentLayout->addWidget(notesCard);

    auto* navigation = new QHBoxLayout();
    const QJsonObject previous = m_context.courses->previousLesson(m_lessonId);
    const QJsonObject next = m_context.courses->nextLesson(m_lessonId);
    auto* previousButton = Ui::button(QStringLiteral("← Previous"));
    previousButton->setEnabled(!previous.isEmpty());
    connect(previousButton, &QPushButton::clicked, this, [this, previous]() {
        if (!previous.isEmpty())
            emit openLesson(JsonUtil::stringOr(previous.value(QStringLiteral("id"))));
    });
    auto* nextButton = Ui::button(QStringLiteral("Next →"), QStringLiteral("Primary"));
    nextButton->setEnabled(!next.isEmpty());
    connect(nextButton, &QPushButton::clicked, this, [this, next]() {
        if (!next.isEmpty())
            emit openLesson(JsonUtil::stringOr(next.value(QStringLiteral("id"))));
    });
    navigation->addWidget(previousButton);
    navigation->addStretch();
    navigation->addWidget(nextButton);
    m_contentLayout->addLayout(navigation);
    m_contentLayout->addStretch();
    refreshNavigation();
}

QString LessonPage::renderMarkdown(const QJsonObject& lesson) const
{
    QString markdown = JsonUtil::stringOr(lesson.value(QStringLiteral("content")));
    const QString formula = JsonUtil::stringOr(lesson.value(QStringLiteral("formula")));
    if (!formula.isEmpty())
        markdown += QStringLiteral("\n\n### Formula\n\n`%1`\n").arg(formula);
    const QString realWorld = markdownForRealWorld(lesson.value(QStringLiteral("realWorld")));
    if (!realWorld.isEmpty())
        markdown += QStringLiteral("\n\n## In the real world\n\n") + realWorld;
    const QString terms = markdownForTerms(lesson.value(QStringLiteral("terms")).toArray());
    if (!terms.isEmpty())
        markdown += QStringLiteral("\n\n## Terms\n\n") + terms;
    const QJsonArray references = lesson.value(QStringLiteral("references")).toArray();
    if (!references.isEmpty()) {
        markdown += QStringLiteral("\n\n## References\n\n");
        for (const QJsonValue& value : references) {
            if (value.isString())
                markdown += QStringLiteral("- %1\n").arg(value.toString());
            else if (value.isObject()) {
                const QJsonObject reference = value.toObject();
                markdown += QStringLiteral("- %1%2\n")
                                .arg(JsonUtil::stringOr(reference.value(QStringLiteral("title"))),
                                     reference.contains(QStringLiteral("url"))
                                         ? QStringLiteral(" — %1").arg(JsonUtil::stringOr(reference.value(QStringLiteral("url"))))
                                         : QString());
            }
        }
    }
    return markdown;
}

QWidget* LessonPage::buildExerciseCard(const QJsonObject& exercise, int index)
{
    auto* card = new Card();
    card->body()->addWidget(Ui::label(QStringLiteral("Practice %1").arg(index + 1),
                                      QStringLiteral("badgeMuted")));
    auto* question = Ui::label(JsonUtil::stringOr(exercise.value(QStringLiteral("question"))),
                               QStringLiteral("h3"));
    question->setWordWrap(true);
    card->body()->addWidget(question);
    QVector<QRadioButton*> options;
    auto* group = new QButtonGroup(card);
    for (const QJsonValue& option : exercise.value(QStringLiteral("options")).toArray()) {
        auto* button = new QRadioButton(option.toString(), card);
        button->setMinimumWidth(420);
        group->addButton(button, options.size());
        options.append(button);
        card->body()->addWidget(button);
    }
    auto* feedback = Ui::muted(QString());
    feedback->setWordWrap(true);
    auto* submit = Ui::button(QStringLiteral("Check answer"));
    auto* row = new QHBoxLayout();
    row->addWidget(submit);
    row->addWidget(feedback, 1);
    card->body()->addLayout(row);
    connect(submit, &QPushButton::clicked, this, [this, group, options, feedback, submit, index]() {
        const int answer = group->checkedId();
        if (answer < 0) {
            feedback->setText(QStringLiteral("Choose an answer first."));
            return;
        }
        submit->setEnabled(false);
        submitExercise(index, answer);
        Q_UNUSED(options)
    });
    const QJsonObject submissions = m_context.workspace->state()
                                        .value(QStringLiteral("submissions")).toObject();
    const QString key = index == 0 ? m_lessonId
                                   : QStringLiteral("%1:q%2").arg(m_lessonId).arg(index + 1);
    if (submissions.contains(key)) {
        const QJsonObject previous = submissions.value(key).toObject();
        const bool correct = previous.value(QStringLiteral("correct")).toBool();
        const bool pending = previous.value(QStringLiteral("pending")).toBool();
        feedback->setText(pending ? QStringLiteral("Saved offline — grading pending.")
                                  : (correct ? QStringLiteral("Correct. Answer saved.")
                                             : QStringLiteral("Attempt recorded. Review the explanation and retry.")));
    }
    return card;
}

void LessonPage::submitExercise(int question, int answer)
{
    const QJsonObject lesson = m_context.courses->lesson(m_lessonId);
    QJsonArray exercises;
    if (lesson.value(QStringLiteral("exercises")).isArray())
        exercises = lesson.value(QStringLiteral("exercises")).toArray();
    else if (lesson.value(QStringLiteral("exercise")).isObject())
        exercises.append(lesson.value(QStringLiteral("exercise")));
    if (question >= exercises.size())
        return;
    const QString explanation = JsonUtil::stringOr(
        exercises.at(question).toObject().value(QStringLiteral("explanation")));
    m_context.courses->submitExercise(m_lessonId, question, answer,
                                      [this, explanation](bool correct, const QString& message, bool pending) {
        QMessageBox::information(this, pending ? QStringLiteral("Saved offline")
                                              : (correct ? QStringLiteral("Correct") : QStringLiteral("Not quite")),
                                 pending ? message
                                         : (correct ? QStringLiteral("Correct.\n\n%1").arg(explanation)
                                                    : QStringLiteral("%1\n\n%2")
                                                          .arg(message, explanation)));
    });
}

void LessonPage::saveNotes()
{
    if (m_loadingNotes || m_lessonId.isEmpty() || !m_notes)
        return;
    m_context.workspace->setDraft(m_lessonId, m_notes->toPlainText());
}

void LessonPage::refreshNavigation()
{
    if (!m_navigation)
        return;
    const QJsonObject lesson = m_context.courses->lesson(m_lessonId);
    if (lesson.isEmpty())
        return;
    const QString courseId = JsonUtil::stringOr(lesson.value(QStringLiteral("courseId")));
    const QJsonArray lessons = m_context.courses->lessons(courseId);
    m_navigation->clear();
    for (const QJsonValue& value : lessons) {
        const QJsonObject module = value.toObject();
        const QString id = JsonUtil::stringOr(module.value(QStringLiteral("id")));
        const bool complete = m_context.courses->isLessonComplete(id);
        auto* item = new QListWidgetItem(QStringLiteral("%1  %2  %3")
                                             .arg(complete ? QStringLiteral("✓") : QStringLiteral("○"), id,
                                                  JsonUtil::stringOr(module.value(QStringLiteral("title")))));
        item->setData(Qt::UserRole, id);
        item->setToolTip(JsonUtil::stringOr(module.value(QStringLiteral("subtitle"))));
        if (id == m_lessonId) {
            QFont font = item->font();
            font.setWeight(QFont::DemiBold);
            item->setFont(font);
        }
        m_navigation->addItem(item);
    }
    const int completed = m_context.courses->completedInCourse(courseId);
    m_progressLabel->setText(QStringLiteral("%1 of %2 lessons complete")
                                 .arg(completed)
                                 .arg(lessons.size()));
}

void LessonPage::runExample(const QString& code)
{
    if (!m_context.execution || code.isEmpty())
        return;
    if (m_output)
        m_output->clear();
    ExecutionOptions options;
    options.label = QStringLiteral("Lesson %1 example").arg(m_lessonId);
    options.limits.timeoutMs = 15000;
    options.limits.memoryBytes = 256LL * 1024 * 1024;
    options.limits.restricted = true;
    m_executionJob = m_context.execution->runCode(QStringLiteral("python"), code, options, nullptr);
    if (m_executionJob.isEmpty()) {
        if (m_executionStatus)
            m_executionStatus->setText(QStringLiteral("Unable to start the example."));
        return;
    }
    if (m_runButton)
        m_runButton->setEnabled(false);
    if (m_cancelButton)
        m_cancelButton->setEnabled(true);
    if (m_executionStatus)
        m_executionStatus->setText(QStringLiteral("Running in an isolated process…"));
}

} // namespace quanta::desktop