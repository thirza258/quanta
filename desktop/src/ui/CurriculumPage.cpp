#include "ui/CurriculumPage.h"

#include "api/ApiClient.h"
#include "courses/CourseService.h"
#include "system/JsonUtil.h"
#include "ui/IconFactory.h"
#include "ui/DesignTokens.h"
#include "ui/Theme.h"
#include "ui/Widgets.h"
#include "workspace/WorkspaceManager.h"

#include <QComboBox>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QPainter>
#include <QLineEdit>
#include <QProgressBar>
#include <QPushButton>
#include <QScrollArea>
#include <QStackedWidget>
#include <QVBoxLayout>

namespace quanta::desktop {

namespace {

QString levelOf(const QJsonObject& course)
{
    return JsonUtil::stringOr(course.value(QStringLiteral("level")), QStringLiteral("Beginner"));
}

QStringList domains(const QJsonArray& catalog)
{
    QStringList result;
    for (const QJsonValue& value : catalog) {
        const QString domain = JsonUtil::stringOr(value.toObject().value(QStringLiteral("domain")));
        if (!domain.isEmpty() && !result.contains(domain))
            result.append(domain);
    }
    result.sort(Qt::CaseInsensitive);
    return result;
}

QPixmap stageIcon(int number)
{
    QPixmap pixmap(40, 40);
    pixmap.fill(Qt::transparent);
    QPainter painter(&pixmap);
    painter.setRenderHint(QPainter::Antialiasing);
    painter.setBrush(Theme::current().accent);
    painter.setPen(Qt::NoPen);
    painter.drawRoundedRect(QRectF(1, 1, 38, 38), tokens::kRadiusLg, tokens::kRadiusLg);
    painter.setPen(Theme::current().textOnPrimary);
    QFont font = painter.font();
    font.setPixelSize(tokens::kTextLg);
    font.setWeight(QFont::DemiBold);
    painter.setFont(font);
    painter.drawText(QRectF(0, 0, 40, 39), Qt::AlignCenter, QString::number(number));
    return pixmap;
}

} // namespace

CurriculumPage::CurriculumPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    setObjectName(QStringLiteral("Page"));
    auto* layout = new QVBoxLayout(this);
    layout->setContentsMargins(0, 0, 0, 0);
    m_stack = new QStackedWidget(this);
    layout->addWidget(m_stack);

    m_catalogView = new QWidget();
    auto* catalogOuter = new QVBoxLayout(m_catalogView);
    catalogOuter->setContentsMargins(34, 26, 34, 30);
    catalogOuter->setSpacing(14);
    auto* header = new PageHeader();
    header->setTitle(QStringLiteral("Curriculum"));
    header->setSubtitle(QStringLiteral("A prerequisite-ordered path from market mechanics to quantitative research."));
    auto* refreshButton = Ui::button(QStringLiteral("Refresh catalog"), QStringLiteral("Ghost"));
    refreshButton->setIcon(IconFactory::icon(AppIcon::Sync, 15));
    connect(refreshButton, &QPushButton::clicked, m_context.courses, &CourseService::refresh);
    header->actions()->addWidget(refreshButton);
    catalogOuter->addWidget(header);

    auto* filters = new QHBoxLayout();
    m_search = new QLineEdit();
    m_search->setPlaceholderText(QStringLiteral("Search courses, topics, skills…"));
    m_search->setClearButtonEnabled(true);
    m_level = new QComboBox();
    m_level->addItems({QStringLiteral("All levels"), QStringLiteral("Beginner"),
                       QStringLiteral("Intermediate"), QStringLiteral("Advanced")});
    m_domain = new QComboBox();
    m_domain->addItem(QStringLiteral("All domains"));
    for (const QString& domain : domains(m_context.courses->catalog()))
        m_domain->addItem(domain);
    filters->addWidget(m_search, 1);
    filters->addWidget(m_level);
    filters->addWidget(m_domain);
    catalogOuter->addLayout(filters);
    connect(m_search, &QLineEdit::textChanged, this, [this](const QString&) { rebuildCatalog(); });
    connect(m_level, &QComboBox::currentIndexChanged, this, [this](int) { rebuildCatalog(); });
    connect(m_domain, &QComboBox::currentIndexChanged, this, [this](int) { rebuildCatalog(); });

    auto* scroll = new QScrollArea();
    scroll->setWidgetResizable(true);
    auto* content = new QWidget();
    m_catalogLayout = new QVBoxLayout(content);
    m_catalogLayout->setContentsMargins(0, 4, 0, 4);
    m_catalogLayout->setSpacing(20);
    scroll->setWidget(content);
    catalogOuter->addWidget(scroll, 1);
    m_stack->addWidget(m_catalogView);

    m_courseView = new QWidget();
    auto* courseOuter = new QVBoxLayout(m_courseView);
    courseOuter->setContentsMargins(34, 22, 34, 30);
    courseOuter->setSpacing(12);
    auto* back = Ui::button(QStringLiteral("← All courses"), QStringLiteral("Ghost"));
    connect(back, &QPushButton::clicked, this, &CurriculumPage::showCatalog);
    courseOuter->addWidget(back, 0, Qt::AlignLeft);
    auto* courseScroll = new QScrollArea();
    courseScroll->setWidgetResizable(true);
    auto* courseContent = new QWidget();
    m_courseLayout = new QVBoxLayout(courseContent);
    m_courseLayout->setContentsMargins(0, 0, 0, 0);
    m_courseLayout->setSpacing(14);
    courseScroll->setWidget(courseContent);
    courseOuter->addWidget(courseScroll, 1);
    m_stack->addWidget(m_courseView);

    connect(m_context.courses, &CourseService::catalogChanged, this, &CurriculumPage::refresh);
    connect(m_context.workspace, &WorkspaceManager::stateChanged, this, &CurriculumPage::refresh);
    connect(m_context.api, &ApiClient::onlineChanged, this, [this](bool) { refresh(); });

    refresh();
}

void CurriculumPage::updateHeader()
{
    if (m_courseId.isEmpty()) {
        if (m_stack->currentWidget() != m_catalogView)
            m_stack->setCurrentWidget(m_catalogView);
    }
}

void CurriculumPage::refresh()
{
    if (m_courseId.isEmpty())
        rebuildCatalog();
    else
        rebuildCourse();
}

void CurriculumPage::showCatalog()
{
    m_courseId.clear();
    m_stack->setCurrentWidget(m_catalogView);
    rebuildCatalog();
}

void CurriculumPage::openCourse(const QString& courseId)
{
    if (courseId.isEmpty()) {
        showCatalog();
        return;
    }
    m_courseId = courseId;
    m_stack->setCurrentWidget(m_courseView);
    rebuildCourse();
}

void CurriculumPage::rebuildCatalog()
{
    while (QLayoutItem* item = m_catalogLayout->takeAt(0)) {
        if (item->widget())
            item->widget()->deleteLater();
        delete item;
    }
    const QJsonArray catalog = m_context.courses->catalog();
    if (catalog.isEmpty()) {
        auto* empty = new EmptyState();
        empty->setContent(QStringLiteral("No curriculum available yet"),
                          QStringLiteral("The desktop caches the course catalog for offline study. "
                                         "Connect to the Quanta server and refresh."),
                          QStringLiteral("Refresh catalog"));
        connect(empty, &EmptyState::actionClicked, m_context.courses, &CourseService::refresh);
        m_catalogLayout->addWidget(empty);
        m_catalogLayout->addStretch();
        return;
    }
    if (!m_context.api->online()) {
        auto* offline = new Card();
        offline->body()->addWidget(Ui::label(QStringLiteral("Offline catalog"),
                                             QStringLiteral("badgeMuted")));
        offline->body()->addWidget(Ui::muted(QStringLiteral("Showing the downloaded catalog. "
                                                            "Progress saves locally and syncs later.")));
        m_catalogLayout->addWidget(offline);
    }
    const QString query = m_search->text().trimmed();
    const QString level = m_level->currentIndex() == 0 ? QString() : m_level->currentText();
    const QString domain = m_domain->currentIndex() <= 0 ? QString() : m_domain->currentText();
    int visible = 0;
    for (const QJsonValue& value : catalog) {
        const QJsonObject course = value.toObject();
        const QString title = JsonUtil::stringOr(course.value(QStringLiteral("title")));
        const QString description = JsonUtil::stringOr(course.value(QStringLiteral("description")));
        const QString courseLevel = levelOf(course);
        const QString courseDomain = JsonUtil::stringOr(course.value(QStringLiteral("domain")));
        if (!query.isEmpty()) {
            const QString haystack = title + QLatin1Char(' ') + description + QLatin1Char(' ')
                + JsonUtil::stringOr(course.value(QStringLiteral("subtitle"))) + QLatin1Char(' ')
                + QStringList(JsonUtil::strings(course.value(QStringLiteral("skills")).toArray())).join(QLatin1Char(' '));
            if (!haystack.contains(query, Qt::CaseInsensitive))
                continue;
        }
        if (!level.isEmpty() && courseLevel != level)
            continue;
        if (!domain.isEmpty() && courseDomain != domain)
            continue;
        ++visible;
        const QString courseId = JsonUtil::stringOr(course.value(QStringLiteral("id")));
        auto* card = new Card();
        auto* top = new QHBoxLayout();
        const int stageNumber = course.value(QStringLiteral("stage_number")).toInt(0);
        auto* icon = new QLabel();
        icon->setPixmap(stageIcon(stageNumber > 0 ? stageNumber : course.value(QStringLiteral("number")).toInt()));
        icon->setFixedSize(40, 40);
        top->addWidget(icon);
        auto* text = new QVBoxLayout();
        text->setSpacing(2);
        auto* titleLabel = Ui::label(title, QStringLiteral("h2"));
        titleLabel->setWordWrap(true);
        text->addWidget(titleLabel);
        const QString subtitle = JsonUtil::stringOr(course.value(QStringLiteral("subtitle")),
                                                    description);
        auto* subtitleLabel = Ui::muted(subtitle);
        subtitleLabel->setWordWrap(true);
        subtitleLabel->setMaximumWidth(780);
        text->addWidget(subtitleLabel);
        top->addLayout(text, 1);
        top->addWidget(Ui::badge(courseLevel, true), 0, Qt::AlignTop);
        card->body()->addLayout(top);
        const double progress = m_context.courses->courseProgress(courseId);
        auto* meta = new QHBoxLayout();
        meta->addWidget(Ui::muted(QStringLiteral("%1 lessons · %2 min · %3")
                                     .arg(course.value(QStringLiteral("modules")).toArray().size())
                                     .arg(course.value(QStringLiteral("estimated_minutes")).toInt())
                                     .arg(courseDomain.isEmpty() ? courseLevel : courseDomain)));
        meta->addStretch();
        const int completed = m_context.courses->completedInCourse(courseId);
        meta->addWidget(Ui::muted(QStringLiteral("%1/%2 complete")
                                      .arg(completed)
                                      .arg(course.value(QStringLiteral("modules")).toArray().size())));
        card->body()->addLayout(meta);
        auto* bar = new QProgressBar();
        bar->setRange(0, 100);
        bar->setValue(qRound(progress));
        bar->setTextVisible(false);
        bar->setFixedHeight(6);
        card->body()->addWidget(bar);
        auto* actions = new QHBoxLayout();
        actions->addStretch();
        auto* open = Ui::button(QStringLiteral("Open course"), QStringLiteral("Primary"));
        connect(open, &QPushButton::clicked, this, [this, courseId]() { openCourse(courseId); });
        actions->addWidget(open);
        card->body()->addLayout(actions);
        m_catalogLayout->addWidget(card);
    }
    if (visible == 0) {
        auto* empty = new EmptyState();
        empty->setContent(QStringLiteral("No matching courses"),
                          QStringLiteral("Adjust the search or filters."));
        m_catalogLayout->addWidget(empty);
    }
    m_catalogLayout->addStretch();
}

void CurriculumPage::rebuildCourse()
{
    while (QLayoutItem* item = m_courseLayout->takeAt(0)) {
        if (item->widget())
            item->widget()->deleteLater();
        delete item;
    }
    const QJsonObject course = m_context.courses->course(m_courseId);
    if (course.isEmpty()) {
        auto* empty = new EmptyState();
        empty->setContent(QStringLiteral("Course not found"),
                          QStringLiteral("It may not be part of the downloaded catalog."),
                          QStringLiteral("Back to curriculum"));
        connect(empty, &EmptyState::actionClicked, this, &CurriculumPage::showCatalog);
        m_courseLayout->addWidget(empty);
        return;
    }
    const QString courseId = JsonUtil::stringOr(course.value(QStringLiteral("id")));
    auto* header = new PageHeader();
    header->setTitle(JsonUtil::stringOr(course.value(QStringLiteral("title"))));
    header->setSubtitle(JsonUtil::stringOr(course.value(QStringLiteral("description"))));
    auto* resume = Ui::button(QStringLiteral("Continue"), QStringLiteral("Primary"));
    resume->setIcon(IconFactory::icon(AppIcon::Play, QColor(Qt::white), 14));
    connect(resume, &QPushButton::clicked, this, [this, course]() {
        for (const QJsonValue& value : course.value(QStringLiteral("modules")).toArray()) {
            const QString id = JsonUtil::stringOr(value.toObject().value(QStringLiteral("id")));
            if (!m_context.courses->isLessonComplete(id)) {
                emit openLesson(id);
                return;
            }
        }
        const QJsonArray modules = course.value(QStringLiteral("modules")).toArray();
        if (!modules.isEmpty())
            emit openLesson(JsonUtil::stringOr(modules.first().toObject().value(QStringLiteral("id"))));
    });
    header->actions()->addWidget(resume);
    m_courseLayout->addWidget(header);

    auto* stats = new QHBoxLayout();
    auto* progressTile = new StatTile(QStringLiteral("Course progress"));
    progressTile->setValue(QStringLiteral("%1%").arg(qRound(m_context.courses->courseProgress(courseId))),
                           QStringLiteral("%1 of %2 lessons")
                               .arg(m_context.courses->completedInCourse(courseId))
                               .arg(course.value(QStringLiteral("modules")).toArray().size()));
    stats->addWidget(progressTile, 1);
    auto* levelTile = new StatTile(QStringLiteral("Level"));
    levelTile->setValue(levelOf(course), QStringLiteral("%1 estimated hours")
                                             .arg(course.value(QStringLiteral("estimated_hours")).toDouble()));
    stats->addWidget(levelTile, 1);
    auto* offlineTile = new StatTile(QStringLiteral("Offline"));
    offlineTile->setValue(QStringLiteral("Available"),
                          QStringLiteral("Catalog and lessons cached locally"));
    stats->addWidget(offlineTile, 1);
    m_courseLayout->addLayout(stats);

    const QJsonArray outcomes = course.value(QStringLiteral("outcomes")).toArray();
    if (!outcomes.isEmpty()) {
        auto* outcomeCard = new Card(nullptr, QStringLiteral("What you will be able to do"));
        for (const QJsonValue& outcome : outcomes)
            outcomeCard->body()->addWidget(Ui::muted(QStringLiteral("•  ") + outcome.toString()));
        m_courseLayout->addWidget(outcomeCard);
    }

    QHash<QString, QString> partTitles;
    for (const QJsonValue& value : course.value(QStringLiteral("parts")).toArray()) {
        const QJsonObject part = value.toObject();
        partTitles.insert(JsonUtil::stringOr(part.value(QStringLiteral("id"))),
                          JsonUtil::stringOr(part.value(QStringLiteral("title"))));
    }
    QString currentPart;
    for (const QJsonValue& value : course.value(QStringLiteral("modules")).toArray()) {
        const QJsonObject module = value.toObject();
        const QString part = JsonUtil::stringOr(module.value(QStringLiteral("part")));
        if (part != currentPart) {
            currentPart = part;
            auto* partLabel = Ui::label(partTitles.value(part, QStringLiteral("Part %1").arg(part)),
                                        QStringLiteral("h3"));
            partLabel->setContentsMargins(0, 10, 0, 0);
            m_courseLayout->addWidget(partLabel);
        }
        const QString lessonId = JsonUtil::stringOr(module.value(QStringLiteral("id")));
        auto* row = new QFrame();
        row->setProperty("role", QStringLiteral("panel"));
        auto* rowLayout = new QHBoxLayout(row);
        rowLayout->setContentsMargins(12, 9, 12, 9);
        const bool complete = m_context.courses->isLessonComplete(lessonId);
        auto* status = new QLabel(complete ? QStringLiteral("✓") : QStringLiteral("○"));
        status->setFixedWidth(20);
        status->setProperty("role", complete ? QStringLiteral("positive") : QStringLiteral("muted"));
        rowLayout->addWidget(status);
        auto* text = new QVBoxLayout();
        text->setSpacing(1);
        text->addWidget(Ui::label(QStringLiteral("%1  %2").arg(lessonId,
                                                              JsonUtil::stringOr(module.value(QStringLiteral("title")))),
                                  QStringLiteral("h3")));
        auto* subtitle = Ui::muted(JsonUtil::stringOr(module.value(QStringLiteral("subtitle"))));
        subtitle->setWordWrap(true);
        text->addWidget(subtitle);
        rowLayout->addLayout(text, 1);
        rowLayout->addWidget(Ui::muted(QStringLiteral("%1 min").arg(module.value(QStringLiteral("minutes")).toInt())));
        auto* open = Ui::button(QStringLiteral("Open"), QStringLiteral("Ghost"));
        connect(open, &QPushButton::clicked, this, [this, lessonId]() { emit openLesson(lessonId); });
        rowLayout->addWidget(open);
        row->setCursor(Qt::PointingHandCursor);
        m_courseLayout->addWidget(row);
    }

    const QJsonArray exams = course.value(QStringLiteral("exams")).toArray();
    if (!exams.isEmpty()) {
        auto* examCard = new Card(nullptr, QStringLiteral("Checkpoints"));
        for (const QJsonValue& value : exams) {
            const QJsonObject exam = value.toObject();
            auto* row = new QHBoxLayout();
            auto* text = new QVBoxLayout();
            text->addWidget(Ui::label(JsonUtil::stringOr(exam.value(QStringLiteral("title"))),
                                      QStringLiteral("h3")));
            text->addWidget(Ui::muted(QStringLiteral("%1 questions · passing %2%")
                                          .arg(exam.value(QStringLiteral("questions")).toArray().size())
                                          .arg(exam.value(QStringLiteral("passingScore")).toInt())));
            row->addLayout(text, 1);
            const QString examId = JsonUtil::stringOr(exam.value(QStringLiteral("id")));
            auto* open = Ui::button(QStringLiteral("Open checkpoint"));
            connect(open, &QPushButton::clicked, this, [this, examId]() { emit openExam(examId); });
            row->addWidget(open);
            examCard->body()->addLayout(row);
        }
        m_courseLayout->addWidget(examCard);
    }
    m_courseLayout->addStretch();
}

} // namespace quanta::desktop