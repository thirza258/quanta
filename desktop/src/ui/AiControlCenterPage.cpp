#include "ui/AiControlCenterPage.h"

#include "ai/AiService.h"
#include "auth/CredentialStore.h"
#include "ui/Widgets.h"

#include <QCheckBox>
#include <QComboBox>
#include <QDoubleSpinBox>
#include <QFormLayout>
#include <QGroupBox>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QScrollArea>
#include <QSpinBox>
#include <QVBoxLayout>

namespace quanta::desktop {
namespace {

constexpr auto kCredentialKey = "ai.provider.key";

QString sharingDescription(ai::Sharing sharing)
{
    switch (sharing) {
    case ai::Sharing::Minimal:
        return QStringLiteral(
            "Minimal. Only the wire item being expanded leaves this machine: its headline, "
            "summary, source, category, sentiment, ticker and sector. Nothing about your "
            "account, positions, orders or prices is sent.");
    case ai::Sharing::Contextual:
        return QStringLiteral(
            "Contextual. As Minimal, plus the list of sectors in this market. Still nothing "
            "about your account or your positions.");
    case ai::Sharing::Full:
        return QStringLiteral(
            "Full. As Contextual, plus wider market context. Your orders, cash and positions "
            "are still never sent: no part of this application transmits them to a model.");
    }
    return {};
}

} // namespace

AiControlCenterPage::AiControlCenterPage(const AppContext& context, QWidget* parent)
    : QWidget(parent)
    , m_context(context)
{
    auto* outer = new QVBoxLayout(this);
    outer->setContentsMargins(0, 0, 0, 0);

    auto* scroll = new QScrollArea;
    scroll->setWidgetResizable(true);
    scroll->setFrameShape(QFrame::NoFrame);
    auto* body = new QWidget;
    auto* layout = new QVBoxLayout(body);
    layout->setContentsMargins(24, 20, 24, 24);
    layout->setSpacing(16);

    layout->addWidget(Ui::heading(QStringLiteral("AI control centre")));
    layout->addWidget(Ui::muted(QStringLiteral(
        "A model can expand the simulator's generated wire items into fuller articles. It "
        "never decides what a price does: the simulation has already computed every move, and "
        "a model that fails or writes something unusable simply leaves the engine's own text "
        "in place.")));

    layout->addWidget(buildProviderSection());
    layout->addWidget(buildBudgetSection());
    layout->addWidget(buildPrivacySection());
    layout->addWidget(buildDiagnosticsSection());
    layout->addStretch(1);

    scroll->setWidget(body);
    outer->addWidget(scroll);

    if (m_context.ai) {
        connect(m_context.ai, &ai::AiService::statusChanged, this,
                &AiControlCenterPage::refresh);
        connect(m_context.ai, &ai::AiService::budgetExhausted, this,
                [this](const QString& reason) {
                    appendDiagnostic(QStringLiteral("Budget reached: %1").arg(reason));
                    refresh();
                });
    }
    refresh();
}

QWidget* AiControlCenterPage::buildProviderSection()
{
    auto* group = new QGroupBox(QStringLiteral("Provider"));
    auto* form = new QFormLayout(group);

    m_enabled = new QCheckBox(QStringLiteral("Use a model to expand generated news"));
    form->addRow(m_enabled);

    m_provider = new QComboBox;
    m_provider->addItem(QStringLiteral("Built-in (no model, nothing sent)"),
                        QStringLiteral("mock"));
    m_provider->addItem(QStringLiteral("Ollama (local)"), QStringLiteral("ollama"));
    m_provider->addItem(QStringLiteral("OpenAI-compatible (cloud or local server)"),
                        QStringLiteral("openai"));
    form->addRow(QStringLiteral("Provider"), m_provider);

    m_baseUrl = new QLineEdit;
    m_baseUrl->setPlaceholderText(QStringLiteral("http://localhost:11434"));
    form->addRow(QStringLiteral("Endpoint"), m_baseUrl);

    m_model = new QComboBox;
    m_model->setEditable(true);
    form->addRow(QStringLiteral("Model"), m_model);

    m_detect = Ui::button(QStringLiteral("Detect models"));
    form->addRow(QString(), m_detect);

    m_apiKey = new QLineEdit;
    m_apiKey->setEchoMode(QLineEdit::Password);
    m_apiKey->setPlaceholderText(QStringLiteral("Stored in the system keychain only"));
    form->addRow(QStringLiteral("API key"), m_apiKey);

    auto* keyRow = new QWidget;
    auto* keyLayout = new QHBoxLayout(keyRow);
    keyLayout->setContentsMargins(0, 0, 0, 0);
    auto* save = Ui::button(QStringLiteral("Save key"));
    auto* clear = Ui::button(QStringLiteral("Remove key"));
    m_keyState = Ui::muted(QString());
    keyLayout->addWidget(save);
    keyLayout->addWidget(clear);
    keyLayout->addWidget(m_keyState, 1);
    form->addRow(QString(), keyRow);

    m_temperature = new QDoubleSpinBox;
    m_temperature->setRange(0.0, 2.0);
    m_temperature->setSingleStep(0.1);
    form->addRow(QStringLiteral("Temperature"), m_temperature);

    m_maxTokens = new QSpinBox;
    m_maxTokens->setRange(128, 8192);
    form->addRow(QStringLiteral("Max tokens"), m_maxTokens);

    connect(m_enabled, &QCheckBox::toggled, this, &AiControlCenterPage::applyProvider);
    connect(m_provider, &QComboBox::currentIndexChanged, this, [this]() {
        updateProviderFields();
        applyProvider();
    });
    connect(m_baseUrl, &QLineEdit::editingFinished, this, &AiControlCenterPage::applyProvider);
    connect(m_model, &QComboBox::currentTextChanged, this, &AiControlCenterPage::applyProvider);
    connect(m_temperature, &QDoubleSpinBox::valueChanged, this,
            &AiControlCenterPage::applyProvider);
    connect(m_maxTokens, &QSpinBox::valueChanged, this, &AiControlCenterPage::applyProvider);
    connect(m_detect, &QPushButton::clicked, this, &AiControlCenterPage::detectModels);
    connect(save, &QPushButton::clicked, this, &AiControlCenterPage::saveKey);
    connect(clear, &QPushButton::clicked, this, &AiControlCenterPage::clearKey);
    return group;
}

QWidget* AiControlCenterPage::buildBudgetSection()
{
    auto* group = new QGroupBox(QStringLiteral("Usage and budget"));
    auto* form = new QFormLayout(group);

    m_usage = Ui::muted(QString());
    m_usage->setWordWrap(true);
    form->addRow(m_usage);

    // Prices are the user's to state. Published rates change, and a stale
    // number shown as a cost would be worse than no number at all.
    m_inputCost = new QDoubleSpinBox;
    m_inputCost->setRange(0.0, 1000.0);
    m_inputCost->setDecimals(3);
    m_inputCost->setPrefix(QStringLiteral("$"));
    form->addRow(QStringLiteral("Input cost per 1M tokens"), m_inputCost);

    m_outputCost = new QDoubleSpinBox;
    m_outputCost->setRange(0.0, 1000.0);
    m_outputCost->setDecimals(3);
    m_outputCost->setPrefix(QStringLiteral("$"));
    form->addRow(QStringLiteral("Output cost per 1M tokens"), m_outputCost);

    m_maxCost = new QDoubleSpinBox;
    m_maxCost->setRange(0.0, 1000.0);
    m_maxCost->setDecimals(2);
    m_maxCost->setPrefix(QStringLiteral("$"));
    form->addRow(QStringLiteral("Stop after"), m_maxCost);

    m_maxRequests = new QSpinBox;
    m_maxRequests->setRange(1, 10000);
    form->addRow(QStringLiteral("Max requests an hour"), m_maxRequests);

    m_maxEvents = new QSpinBox;
    m_maxEvents->setRange(1, 10000);
    form->addRow(QStringLiteral("Max generated items a session"), m_maxEvents);

    auto* clearCache = Ui::button(QStringLiteral("Clear cached articles"));
    form->addRow(QString(), clearCache);
    form->addRow(Ui::muted(QStringLiteral(
        "Reaching any limit turns generation off and leaves the simulator running on its own "
        "text. Cached articles are reused on replay and never regenerated.")));

    connect(m_inputCost, &QDoubleSpinBox::valueChanged, this, &AiControlCenterPage::applyProvider);
    connect(m_outputCost, &QDoubleSpinBox::valueChanged, this,
            &AiControlCenterPage::applyProvider);
    connect(m_maxCost, &QDoubleSpinBox::valueChanged, this, &AiControlCenterPage::applyBudget);
    connect(m_maxRequests, &QSpinBox::valueChanged, this, &AiControlCenterPage::applyBudget);
    connect(m_maxEvents, &QSpinBox::valueChanged, this, &AiControlCenterPage::applyBudget);
    connect(clearCache, &QPushButton::clicked, this, &AiControlCenterPage::clearCache);
    return group;
}

QWidget* AiControlCenterPage::buildPrivacySection()
{
    auto* group = new QGroupBox(QStringLiteral("Privacy"));
    auto* form = new QFormLayout(group);

    m_sharing = new QComboBox;
    m_sharing->addItem(QStringLiteral("Minimal (default)"), 0);
    m_sharing->addItem(QStringLiteral("Contextual"), 1);
    m_sharing->addItem(QStringLiteral("Full"), 2);
    form->addRow(QStringLiteral("What is sent"), m_sharing);

    m_privacyNote = Ui::muted(QString());
    m_privacyNote->setWordWrap(true);
    form->addRow(m_privacyNote);

    form->addRow(Ui::muted(QStringLiteral(
        "Choosing Ollama or a local OpenAI-compatible server keeps everything on this machine. "
        "The API key is held in the operating system's keychain and is never written to the "
        "database, the settings file, a log or an export.")));

    connect(m_sharing, &QComboBox::currentIndexChanged, this, [this](int index) {
        if (m_context.ai)
            m_context.ai->setSharing(static_cast<ai::Sharing>(index));
        refresh();
    });
    return group;
}

QWidget* AiControlCenterPage::buildDiagnosticsSection()
{
    auto* group = new QGroupBox(QStringLiteral("Diagnostics"));
    auto* layout = new QVBoxLayout(group);

    auto* run = Ui::button(QStringLiteral("Test model, structured output and latency"));
    layout->addWidget(run);

    m_diagnostics = new QPlainTextEdit;
    m_diagnostics->setReadOnly(true);
    m_diagnostics->setMinimumHeight(140);
    layout->addWidget(m_diagnostics);

    connect(run, &QPushButton::clicked, this, &AiControlCenterPage::runDiagnostics);
    return group;
}

void AiControlCenterPage::updateProviderFields()
{
    const QString id = m_provider->currentData().toString();
    const bool local = id == QLatin1String("ollama");
    const bool mock = id == QLatin1String("mock");
    m_baseUrl->setEnabled(!mock);
    m_apiKey->setEnabled(!mock && !local);
    m_detect->setEnabled(!mock);
    if (m_baseUrl->text().isEmpty()) {
        if (local)
            m_baseUrl->setText(QStringLiteral("http://localhost:11434"));
        else if (!mock)
            m_baseUrl->setText(QStringLiteral("https://openrouter.ai/api/v1"));
    }
}

void AiControlCenterPage::applyProvider()
{
    if (!m_context.ai)
        return;
    ai::ProviderConfig config;
    config.id = m_provider->currentData().toString();
    config.displayName = m_provider->currentText();
    config.baseUrl = m_baseUrl->text().trimmed();
    config.model = m_model->currentText().trimmed();
    config.temperature = m_temperature->value();
    config.maxTokens = m_maxTokens->value();
    config.inputCostPerMillion = m_inputCost->value();
    config.outputCostPerMillion = m_outputCost->value();
    if (config.cloud())
        config.credentialKey = QString::fromLatin1(kCredentialKey);
    m_context.ai->setProviderConfig(config);
    m_context.ai->setEnabled(m_enabled->isChecked());
}

void AiControlCenterPage::applyBudget()
{
    if (!m_context.ai)
        return;
    ai::Limits limits;
    limits.maxCostPerSimulation = m_maxCost->value();
    limits.maxRequestsPerHour = m_maxRequests->value();
    limits.maxEventsPerSession = m_maxEvents->value();
    m_context.ai->setLimits(limits);
}

void AiControlCenterPage::saveKey()
{
    const QString key = m_apiKey->text();
    if (key.isEmpty())
        return;
    QString error;
    if (CredentialStore::persist(QString::fromLatin1(kCredentialKey), key.toUtf8(), &error))
        appendDiagnostic(QStringLiteral("Key stored in %1.").arg(CredentialStore::backendName()));
    else
        appendDiagnostic(QStringLiteral("The key could not be stored: %1").arg(error));
    m_apiKey->clear();
    refresh();
}

void AiControlCenterPage::clearKey()
{
    CredentialStore::remove(QString::fromLatin1(kCredentialKey));
    appendDiagnostic(QStringLiteral("Stored key removed."));
    refresh();
}

void AiControlCenterPage::detectModels()
{
    if (!m_context.ai)
        return;
    applyProvider();
    appendDiagnostic(QStringLiteral("Asking the endpoint which models it has…"));
    m_context.ai->listModels([this](bool ok, const QStringList& models, const QString& error) {
        if (!ok) {
            appendDiagnostic(QStringLiteral("Could not list models: %1").arg(error));
            return;
        }
        const QString current = m_model->currentText();
        m_model->clear();
        m_model->addItems(models);
        if (!current.isEmpty())
            m_model->setCurrentText(current);
        appendDiagnostic(QStringLiteral("Found %1 model(s).").arg(models.size()));
    });
}

void AiControlCenterPage::runDiagnostics()
{
    if (!m_context.ai)
        return;
    applyProvider();
    const QString blocked = m_context.ai->budgetBlock();
    if (!blocked.isEmpty()) {
        appendDiagnostic(QStringLiteral("Blocked before sending: %1").arg(blocked));
        return;
    }
    appendDiagnostic(QStringLiteral("Sending one structured request…"));

    // A real event, so the diagnostic exercises the same path the newsroom
    // does, validator included.
    ai::NewsEvent probe;
    probe.id = QStringLiteral("diagnostic");
    probe.scope = QStringLiteral("company");
    probe.symbol = QStringLiteral("NVRA");
    probe.sector = QStringLiteral("Technology");
    probe.category = QStringLiteral("product");
    probe.headline = QStringLiteral("Novara Microsystems opens a second assembly line");
    probe.summary = QStringLiteral(
        "Simulated company item for Novara Microsystems (NVRA), a fictional business in the "
        "Technology sector of this generated market.");
    probe.source = QStringLiteral("Quanta Newswire");
    probe.sentiment = QStringLiteral("positive");
    probe.impact = QStringLiteral("medium");

    ai::UniverseFacts facts;
    facts.symbols = {QStringLiteral("NVRA")};
    facts.sectors = {QStringLiteral("Technology")};

    const qint64 started = QDateTime::currentMSecsSinceEpoch();
    m_context.ai->narrate(QStringLiteral("diagnostic"), probe, facts,
                          [this, started](const ai::Narrative& narrative) {
                              const qint64 elapsed =
                                  QDateTime::currentMSecsSinceEpoch() - started;
                              appendDiagnostic(QStringLiteral("Round trip: %1 ms").arg(elapsed));
                              switch (narrative.origin) {
                              case ai::Origin::Model:
                                  appendDiagnostic(QStringLiteral(
                                      "Structured output parsed and validated. Article length "
                                      "%1 characters.")
                                                       .arg(narrative.article.size()));
                                  break;
                              case ai::Origin::Cache:
                                  appendDiagnostic(QStringLiteral(
                                      "Served from the cache; no request was made."));
                                  break;
                              case ai::Origin::Deterministic:
                                  appendDiagnostic(
                                      narrative.fallbackReason.isEmpty()
                                          ? QStringLiteral("AI is off; the engine's own text was "
                                                           "used.")
                                          : QStringLiteral("Fell back to the engine's text: %1")
                                                .arg(narrative.fallbackReason));
                                  break;
                              }
                              refresh();
                          });
}

void AiControlCenterPage::clearCache()
{
    if (!m_context.ai)
        return;
    m_context.ai->clearCache();
    appendDiagnostic(QStringLiteral("Cached articles cleared."));
    refresh();
}

void AiControlCenterPage::appendDiagnostic(const QString& line)
{
    if (m_diagnostics)
        m_diagnostics->appendPlainText(line);
}

void AiControlCenterPage::refresh()
{
    if (!m_context.ai)
        return;
    const QSignalBlocker blockEnabled(m_enabled);
    const QSignalBlocker blockProvider(m_provider);
    const QSignalBlocker blockBase(m_baseUrl);
    const QSignalBlocker blockModel(m_model);
    const QSignalBlocker blockTemp(m_temperature);
    const QSignalBlocker blockTokens(m_maxTokens);
    const QSignalBlocker blockIn(m_inputCost);
    const QSignalBlocker blockOut(m_outputCost);
    const QSignalBlocker blockCost(m_maxCost);
    const QSignalBlocker blockRequests(m_maxRequests);
    const QSignalBlocker blockEvents(m_maxEvents);
    const QSignalBlocker blockSharing(m_sharing);

    const ai::ProviderConfig config = m_context.ai->providerConfig();
    m_enabled->setChecked(m_context.ai->enabled());
    const int providerIndex = m_provider->findData(config.id);
    if (providerIndex >= 0)
        m_provider->setCurrentIndex(providerIndex);
    if (!config.baseUrl.isEmpty())
        m_baseUrl->setText(config.baseUrl);
    if (!config.model.isEmpty())
        m_model->setCurrentText(config.model);
    m_temperature->setValue(config.temperature);
    m_maxTokens->setValue(config.maxTokens);
    m_inputCost->setValue(config.inputCostPerMillion);
    m_outputCost->setValue(config.outputCostPerMillion);

    const ai::Limits limits = m_context.ai->limits();
    m_maxCost->setValue(limits.maxCostPerSimulation);
    m_maxRequests->setValue(limits.maxRequestsPerHour);
    m_maxEvents->setValue(limits.maxEventsPerSession);
    m_sharing->setCurrentIndex(static_cast<int>(m_context.ai->sharing()));
    m_privacyNote->setText(sharingDescription(m_context.ai->sharing()));

    const ai::UsageTotals totals = m_context.ai->totals();
    QString usage = QStringLiteral(
                        "%1 requests · %2 served from cache · %3 failed · %4 tokens · $%5 spent "
                        "· %6 cached articles")
                        .arg(totals.requests)
                        .arg(totals.cachedRequests)
                        .arg(totals.failedRequests)
                        .arg(totals.promptTokens + totals.completionTokens)
                        .arg(totals.cost, 0, 'f', 4)
                        .arg(m_context.ai->cacheCount());
    const QString blocked = m_context.ai->budgetBlock();
    if (!blocked.isEmpty())
        usage += QStringLiteral("\nGeneration is paused: %1").arg(blocked);
    m_usage->setText(usage);

    const bool stored =
        CredentialStore::load(QString::fromLatin1(kCredentialKey)).has_value();
    m_keyState->setText(stored
                            ? QStringLiteral("A key is stored in %1.")
                                  .arg(CredentialStore::backendName())
                            : QStringLiteral("No key stored."));
    updateProviderFields();
}

} // namespace quanta::desktop
