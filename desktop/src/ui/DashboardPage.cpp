#include "ui/DashboardPage.h"

#include "api/ApiClient.h"
#include "app/Paths.h"
#include "auth/AuthManager.h"
#include "certificates/CertificateService.h"
#include "courses/CourseService.h"
#include "datasets/DatasetManager.h"
#include "projects/ProjectManager.h"
#include "research/ResearchService.h"
#include "settings/Settings.h"
#include "simulator/SimulatorService.h"
#include "system/JsonUtil.h"
#include "ui/IconFactory.h"
#include "ui/Widgets.h"
#include "workspace/WorkspaceManager.h"

#include <QDateTime>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QProgressBar>
#include <QPushButton>
#include <QScrollArea>
#include <QVBoxLayout>

namespace quanta::desktop {

DashboardPage::DashboardPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    setObjectName(QStringLiteral("Page"));
    auto* outer = new QVBoxLayout(this);
    outer->setContentsMargins(0, 0, 0, 0);
    auto* scroll = new QScrollArea(this);
    scroll->setWidgetResizable(true);
    auto* content = new QWidget();
    m_layout = new QVBoxLayout(content);
    m_layout->setContentsMargins(34, 28, 34, 34);
    m_layout->setSpacing(18);
    scroll->setWidget(content);
    outer->addWidget(scroll);

    connect(m_context.workspace, &WorkspaceManager::stateChanged, this, &DashboardPage::refresh);
    connect(m_context.courses, &CourseService::catalogChanged, this, &DashboardPage::refresh);
    connect(m_context.simulator, &SimulatorService::runChanged, this, &DashboardPage::refresh);
    connect(m_context.research, &ResearchService::experimentsChanged, this, &DashboardPage::refresh);
    connect(m_context.research, &ResearchService::localExperimentsChanged, this, &DashboardPage::refresh);
    connect(m_context.certificates, &CertificateService::certificatesChanged, this, &DashboardPage::refresh);
    connect(m_context.datasets, &DatasetManager::datasetsChanged, this, &DashboardPage::refresh);
    connect(m_context.projects, &ProjectManager::projectsChanged, this, &DashboardPage::refresh);
    connect(m_context.auth, &AuthManager::changed, this, &DashboardPage::refresh);

    refresh();
}

void DashboardPage::refresh()
{
    rebuild();
}

void DashboardPage::rebuild()
{
    while (QLayoutItem* item = m_layout->takeAt(0)) {
        if (item->widget())
            item->widget()->deleteLater();
        delete item;
    }

    const int hour = QTime::currentTime().hour();
    const QString greeting = hour < 12 ? QStringLiteral("Good morning")
        : hour < 18 ? QStringLiteral("Good afternoon") : QStringLiteral("Good evening");
    const QString name = m_context.auth->signedIn() ? m_context.auth->displayName()
                                                    : QStringLiteral("researcher");
    auto* header = new PageHeader();
    header->setTitle(QStringLiteral("%1, %2").arg(greeting, name));
    header->setSubtitle(m_context.api->online()
                            ? QStringLiteral("Your workspace is ready. Pick up where you left off.")
                            : QStringLiteral("Working offline. Lessons and local tools remain available."));
    auto* assistant = Ui::button(QStringLiteral("Ask the assistant"), QStringLiteral("Ghost"));
    assistant->setIcon(IconFactory::icon(AppIcon::Assistant, 16));
    connect(assistant, &QPushButton::clicked, this, &DashboardPage::openAssistant);
    header->actions()->addWidget(assistant);
    m_layout->addWidget(header);

    auto* grid = new QVBoxLayout();
    grid->setSpacing(16);
    grid->addWidget(buildContinueCard());

    auto* stats = new QHBoxLayout();
    stats->setSpacing(12);
    const int completed = m_context.courses->completedLessons();
    const int total = m_context.courses->totalLessons();
    auto* progressTile = new StatTile(QStringLiteral("Curriculum progress"));
    progressTile->setValue(total > 0 ? QStringLiteral("%1%").arg(qRound(100.0 * completed / total))
                                     : QStringLiteral("0%"),
                            QStringLiteral("%1 of %2 lessons completed").arg(completed).arg(total));
    stats->addWidget(progressTile, 1);
    auto* researchTile = new StatTile(QStringLiteral("Research"));
    const int experiments = m_context.research->experiments().size()
        + m_context.research->localExperiments().size();
    researchTile->setValue(QString::number(experiments),
                           m_context.research->hasActiveRuns() ? QStringLiteral("A run is in progress")
                                                               : QStringLiteral("Saved experiments"));
    if (m_context.research->hasActiveRuns())
        researchTile->setIndicator(QStringLiteral("RUNNING"), QStringLiteral("badge"));
    stats->addWidget(researchTile, 1);
    auto* certificateTile = new StatTile(QStringLiteral("Certificates"));
    certificateTile->setValue(QString::number(m_context.certificates->certificates().size()),
                              m_context.auth->signedIn() ? QStringLiteral("Issued to your account")
                                                         : QStringLiteral("Sign in to load"));
    stats->addWidget(certificateTile, 1);
    auto* projectTile = new StatTile(QStringLiteral("Local projects"));
    projectTile->setValue(QString::number(m_context.projects->projects().size()),
                          QStringLiteral("Code workspaces on this device"));
    stats->addWidget(projectTile, 1);
    grid->addLayout(stats);

    auto* columns = new QHBoxLayout();
    columns->setSpacing(16);
    auto* left = new QVBoxLayout();
    left->setSpacing(16);
    left->addWidget(buildResearchCard());
    left->addWidget(buildSimulatorCard());
    auto* right = new QVBoxLayout();
    right->setSpacing(16);
    right->addWidget(buildWorkspaceCard());
    columns->addLayout(left, 3);
    columns->addLayout(right, 2);
    grid->addLayout(columns);

    m_layout->addLayout(grid);
    m_layout->addStretch();

    auto* quick = new Card();
    quick->setHeading(QStringLiteral("Quick actions"));
    auto* actions = new QHBoxLayout();
    actions->setSpacing(8);
    auto* continueButton = Ui::button(QStringLiteral("Continue course"), QStringLiteral("Primary"));
    continueButton->setIcon(IconFactory::icon(AppIcon::Play, QColor(Qt::white), 14));
    connect(continueButton, &QPushButton::clicked, this, [this]() {
        const QString id = m_context.courses->continueLessonId();
        if (!id.isEmpty())
            emit openLesson(id);
        else
            emit openCourse(QString());
    });
    actions->addWidget(continueButton);
    auto* simulator = Ui::button(QStringLiteral("Open simulator"));
    simulator->setIcon(IconFactory::icon(AppIcon::Simulator, 16));
    connect(simulator, &QPushButton::clicked, this, &DashboardPage::openSimulator);
    actions->addWidget(simulator);
    auto* strategy = Ui::button(QStringLiteral("New research"));
    strategy->setIcon(IconFactory::icon(AppIcon::Research, 16));
    connect(strategy, &QPushButton::clicked, this, &DashboardPage::openStrategyLab);
    actions->addWidget(strategy);
    auto* projects = Ui::button(QStringLiteral("Open projects"));
    projects->setIcon(IconFactory::icon(AppIcon::Projects, 16));
    connect(projects, &QPushButton::clicked, this, &DashboardPage::openProjects);
    actions->addWidget(projects);
    actions->addStretch();
    quick->body()->addLayout(actions);
    m_layout->addWidget(quick);
}

QWidget* DashboardPage::buildContinueCard()
{
    auto* card = new Card();
    const QString lessonId = m_context.courses->continueLessonId();
    const QJsonObject lesson = m_context.courses->lesson(lessonId);
    if (lesson.isEmpty()) {
        card->body()->addWidget(Ui::label(QStringLiteral("Continue learning"), QStringLiteral("h3")));
        auto* empty = new EmptyState();
        empty->setContent(QStringLiteral("Start the curriculum"),
                          QStringLiteral("Connect to the Quanta server to download the course catalog, "
                                         "then continue offline."),
                          QStringLiteral("Open curriculum"));
        connect(empty, &EmptyState::actionClicked, this, [this]() { emit openCourse(QString()); });
        card->body()->addWidget(empty);
        return card;
    }
    const QString courseId = JsonUtil::stringOr(lesson.value(QStringLiteral("courseId")));
    const QString courseTitle = JsonUtil::stringOr(lesson.value(QStringLiteral("courseTitle")));
    auto* top = new QHBoxLayout();
    auto* text = new QVBoxLayout();
    text->addWidget(Ui::label(QStringLiteral("Continue learning"), QStringLiteral("h3")));
    text->addWidget(Ui::label(courseTitle, QStringLiteral("muted")));
    top->addLayout(text);
    top->addStretch();
    auto* part = Ui::badge(QStringLiteral("Lesson %1").arg(lessonId));
    top->addWidget(part);
    card->body()->addLayout(top);
    auto* title = Ui::label(JsonUtil::stringOr(lesson.value(QStringLiteral("title"))), QStringLiteral("h2"));
    title->setWordWrap(true);
    card->body()->addWidget(title);
    auto* subtitle = Ui::muted(JsonUtil::stringOr(lesson.value(QStringLiteral("subtitle"))));
    subtitle->setWordWrap(true);
    card->body()->addWidget(subtitle);
    const double progress = m_context.courses->courseProgress(courseId);
    auto* progressRow = new QHBoxLayout();
    auto* bar = new QProgressBar();
    bar->setRange(0, 100);
    bar->setValue(qRound(progress));
    bar->setTextVisible(false);
    bar->setFixedHeight(7);
    progressRow->addWidget(bar, 1);
    progressRow->addWidget(Ui::muted(QStringLiteral("%1% complete").arg(qRound(progress))));
    card->body()->addLayout(progressRow);
    auto* resume = Ui::button(QStringLiteral("Continue lesson"), QStringLiteral("Primary"));
    resume->setIcon(IconFactory::icon(AppIcon::Play, QColor(Qt::white), 14));
    connect(resume, &QPushButton::clicked, this, [this, lessonId]() { emit openLesson(lessonId); });
    auto* course = Ui::button(QStringLiteral("View course"));
    connect(course, &QPushButton::clicked, this, [this, courseId]() { emit openCourse(courseId); });
    auto* actions = new QHBoxLayout();
    actions->addWidget(resume);
    actions->addWidget(course);
    actions->addStretch();
    card->body()->addLayout(actions);
    return card;
}

QWidget* DashboardPage::buildResearchCard()
{
    auto* card = new Card();
    auto* headerRow = new QHBoxLayout();
    headerRow->addWidget(Ui::label(QStringLiteral("Recent research"), QStringLiteral("h3")));
    headerRow->addStretch();
    auto* newButton = Ui::button(QStringLiteral("New"), QStringLiteral("Ghost"));
    newButton->setIcon(IconFactory::icon(AppIcon::Plus, 14));
    connect(newButton, &QPushButton::clicked, this, &DashboardPage::openStrategyLab);
    headerRow->addWidget(newButton);
    card->body()->addLayout(headerRow);

    struct Row
    {
        QString title;
        QString status;
        QString subtitle;
        QString id;
    };
    QVector<Row> rows;
    for (const QJsonValue& value : m_context.research->experiments()) {
        const QJsonObject experiment = value.toObject();
        Row row;
        row.id = JsonUtil::stringOr(experiment.value(QStringLiteral("id")));
        row.title = JsonUtil::stringOr(experiment.value(QStringLiteral("title")));
        row.status = JsonUtil::stringOr(experiment.value(QStringLiteral("status")));
        row.subtitle = JsonUtil::stringOr(experiment.value(QStringLiteral("dataset")));
        rows.append(row);
        if (rows.size() >= 4)
            break;
    }
    if (rows.size() < 4) {
        for (const QJsonValue& value : m_context.research->localExperiments()) {
            const QJsonObject experiment = value.toObject();
            Row row;
            row.id = JsonUtil::stringOr(experiment.value(QStringLiteral("id")));
            row.title = JsonUtil::stringOr(experiment.value(QStringLiteral("title")),
                                           QStringLiteral("Strategy Lab run"));
            row.status = QStringLiteral("local");
            row.subtitle = QStringLiteral("Local research · not uploaded");
            rows.append(row);
            if (rows.size() >= 4)
                break;
        }
    }
    if (rows.isEmpty()) {
        auto* empty = new EmptyState();
        empty->setContent(QStringLiteral("No experiments yet"),
                          QStringLiteral("Run a strategy in Strategy Lab, or create a server experiment "
                                         "with a registered hypothesis."));
        card->body()->addWidget(empty);
        return card;
    }
    for (const Row& row : rows) {
        auto* item = new QFrame();
        item->setProperty("role", QStringLiteral("panel"));
        auto* layout = new QHBoxLayout(item);
        layout->setContentsMargins(10, 8, 10, 8);
        auto* text = new QVBoxLayout();
        text->setSpacing(2);
        text->addWidget(Ui::label(row.title, QStringLiteral("h3")));
        text->addWidget(Ui::muted(row.subtitle));
        layout->addLayout(text, 1);
        const bool active = row.status == QLatin1String("running") || row.status == QLatin1String("queued")
            || row.status == QLatin1String("active");
        auto* badge = Ui::badge(active ? QStringLiteral("RUNNING")
                                       : row.status.toUpper(),
                                !active);
        layout->addWidget(badge);
        auto* open = Ui::button(QStringLiteral("Open"), QStringLiteral("Ghost"));
        connect(open, &QPushButton::clicked, this, [this, row]() { emit openResearch(row.id); });
        layout->addWidget(open);
        card->body()->addWidget(item);
    }
    return card;
}

QWidget* DashboardPage::buildSimulatorCard()
{
    auto* card = new Card();
    auto* headerRow = new QHBoxLayout();
    headerRow->addWidget(Ui::label(QStringLiteral("Simulator"), QStringLiteral("h3")));
    headerRow->addStretch();
    auto* open = Ui::button(QStringLiteral("Open terminal"), QStringLiteral("Ghost"));
    connect(open, &QPushButton::clicked, this, &DashboardPage::openSimulator);
    headerRow->addWidget(open);
    card->body()->addLayout(headerRow);
    const QJsonObject run = m_context.simulator->run();
    if (run.isEmpty()) {
        card->body()->addWidget(Ui::muted(QStringLiteral("No paper account yet. Create one to trade the "
                                                         "generated market with realistic costs.")));
        auto* create = Ui::button(QStringLiteral("Create paper account"), QStringLiteral("Primary"));
        connect(create, &QPushButton::clicked, this, &DashboardPage::openSimulator);
        card->body()->addWidget(create, 0, Qt::AlignLeft);
        return card;
    }
    auto* stats = new QHBoxLayout();
    const QString cash = JsonUtil::stringOr(run.value(QStringLiteral("cash")), QStringLiteral("0"));
    const QString equity = JsonUtil::stringOr(run.value(QStringLiteral("equity")), QStringLiteral("0"));
    const double equityValue = equity.toDouble();
    const double cashValue = cash.toDouble();
    const double pnl = cashValue > 0 ? (equityValue / cashValue - 1.0) * 100.0 : 0.0;
    auto* equityTile = new StatTile(QStringLiteral("Equity"), card);
    equityTile->setValue(Ui::money(equityValue), QStringLiteral("Cash %1").arg(Ui::money(cashValue)));
    auto* pnlTile = new StatTile(QStringLiteral("Session P&L"), card);
    pnlTile->setValue(Ui::percent(pnl / 100.0), QString(), pnl >= 0 ? QStringLiteral("positive")
                                                                     : QStringLiteral("negative"));
    auto* positions = new StatTile(QStringLiteral("Positions"), card);
    positions->setValue(QString::number(run.value(QStringLiteral("positions")).toArray().size()),
                        QStringLiteral("Open holdings"));
    stats->addWidget(equityTile);
    stats->addWidget(pnlTile);
    stats->addWidget(positions);
    card->body()->addLayout(stats);
    return card;
}

QWidget* DashboardPage::buildWorkspaceCard()
{
    auto* card = new Card();
    card->body()->addWidget(Ui::muted(Paths::displayPath(m_context.workspace->root())));
    const QVector<DatasetInfo> datasets = m_context.datasets->datasets();
    auto* datasetsHeading = new QHBoxLayout();
    datasetsHeading->addWidget(Ui::label(QStringLiteral("Datasets"), QStringLiteral("h3")));
    datasetsHeading->addStretch();
    auto* openDatasets = Ui::button(QStringLiteral("Open"), QStringLiteral("Ghost"));
    connect(openDatasets, &QPushButton::clicked, this, &DashboardPage::openDatasets);
    datasetsHeading->addWidget(openDatasets);
    card->body()->addLayout(datasetsHeading);
    if (datasets.isEmpty()) {
        card->body()->addWidget(Ui::muted(QStringLiteral("Import a CSV or Parquet file to begin.")));
    } else {
        for (const DatasetInfo& dataset : datasets.mid(0, 4)) {
            auto* row = new QHBoxLayout();
            row->addWidget(Ui::label(dataset.name, QStringLiteral("h3")), 1);
            row->addWidget(Ui::muted(QStringLiteral("%1 rows").arg(dataset.rows)));
            card->body()->addLayout(row);
        }
    }
    auto* separator = Ui::separator();
    card->body()->addWidget(separator);
    auto* certificateHeading = new QHBoxLayout();
    certificateHeading->addWidget(Ui::label(QStringLiteral("Certificates"), QStringLiteral("h3")));
    certificateHeading->addStretch();
    auto* openCertificates = Ui::button(QStringLiteral("Open"), QStringLiteral("Ghost"));
    connect(openCertificates, &QPushButton::clicked, this, &DashboardPage::openCertificates);
    certificateHeading->addWidget(openCertificates);
    card->body()->addLayout(certificateHeading);
    const int certificateCount = m_context.certificates->certificates().size();
    card->body()->addWidget(Ui::muted(certificateCount == 0
                                          ? QStringLiteral("No issued certificates yet.")
                                          : QStringLiteral("%1 certificate(s) available.").arg(certificateCount)));
    return card;
}

} // namespace quanta::desktop