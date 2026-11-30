#include "ai/AiCache.h"
#include "ai/AiJson.h"
#include "ai/AiProviders.h"
#include "ai/AiService.h"
#include "ai/NewsNarrative.h"
#include "settings/Settings.h"
#include "system/Logger.h"

#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSignalSpy>
#include <QTemporaryDir>
#include <QTest>

using namespace quanta::desktop;
using namespace quanta::desktop::ai;

namespace {

/// Answers every request from a queued script, so no test touches a network.
class FakeTransport : public Transport
{
public:
    struct Exchange
    {
        HttpReply reply;
    };

    void push(int status, const QByteArray& body)
    {
        HttpReply reply;
        reply.status = status;
        reply.body = body;
        m_queue.append({reply});
    }

    void pushNetworkError(const QString& message)
    {
        HttpReply reply;
        reply.networkError = message;
        m_queue.append({reply});
    }

    void send(const HttpRequest& request, std::function<void(const HttpReply&)> done) override
    {
        requests.append(request);
        HttpReply reply;
        if (!m_queue.isEmpty())
            reply = m_queue.takeFirst().reply;
        else
            reply.networkError = QStringLiteral("no scripted reply");
        if (done)
            done(reply);
    }

    QList<HttpRequest> requests;

private:
    QList<Exchange> m_queue;
};

QByteArray openAiReply(const QString& content, int promptTokens = 10, int completionTokens = 20,
                       const QString& finish = QStringLiteral("stop"))
{
    const QJsonObject payload{
        {QStringLiteral("choices"),
         QJsonArray{QJsonObject{
             {QStringLiteral("finish_reason"), finish},
             {QStringLiteral("message"),
              QJsonObject{{QStringLiteral("role"), QStringLiteral("assistant")},
                          {QStringLiteral("content"), content}}}}}},
        {QStringLiteral("usage"),
         QJsonObject{{QStringLiteral("prompt_tokens"), promptTokens},
                     {QStringLiteral("completion_tokens"), completionTokens}}}};
    return QJsonDocument(payload).toJson(QJsonDocument::Compact);
}

QByteArray ollamaReply(const QString& content)
{
    const QJsonObject payload{
        {QStringLiteral("message"),
         QJsonObject{{QStringLiteral("role"), QStringLiteral("assistant")},
                     {QStringLiteral("content"), content}}},
        {QStringLiteral("done"), true},
        {QStringLiteral("prompt_eval_count"), 31},
        {QStringLiteral("eval_count"), 64}};
    return QJsonDocument(payload).toJson(QJsonDocument::Compact);
}

NewsEvent sampleEvent()
{
    NewsEvent event;
    event.id = QStringLiteral("11-0-0");
    event.index = 0;
    event.scope = QStringLiteral("company");
    event.symbol = QStringLiteral("TRVT");
    event.sector = QStringLiteral("Energy");
    event.category = QStringLiteral("analyst");
    event.headline = QStringLiteral("Granville Advisors upgrades Terravolt Energy");
    event.summary = QStringLiteral("Simulated analyst item for Terravolt Energy (TRVT).");
    event.source = QStringLiteral("Tradewind Business Daily");
    event.sentiment = QStringLiteral("positive");
    event.impact = QStringLiteral("medium");
    event.points = 157;
    return event;
}

UniverseFacts sampleFacts()
{
    UniverseFacts facts;
    facts.symbols = {QStringLiteral("TRVT"), QStringLiteral("NVRA")};
    facts.sectors = {QStringLiteral("Energy"), QStringLiteral("Technology")};
    facts.sources = {QStringLiteral("Tradewind Business Daily")};
    return facts;
}

QString validArticle()
{
    return QStringLiteral(
        "Terravolt Energy drew an upgrade from a brokerage covering the sector, which pointed to "
        "the transport inflection it has been describing to investors for several quarters. The "
        "note is an opinion about the business rather than a statement from the company, and the "
        "wire item carries no new disclosure from Terravolt itself.");
}

QString validReply()
{
    const QJsonObject value{
        {QStringLiteral("article"), validArticle()},
        {QStringLiteral("key_points"),
         QJsonArray{QStringLiteral("A brokerage raised its view on the company."),
                    QStringLiteral("The claim is an analyst opinion, not a company filing.")}},
        {QStringLiteral("what_to_watch"),
         QStringLiteral("Whether the company's own disclosures support the analyst's view.")}};
    return QString::fromUtf8(QJsonDocument(value).toJson(QJsonDocument::Compact));
}

} // namespace

class TestAi : public QObject
{
    Q_OBJECT

private slots:
    void stripsThinkingBlocks();
    void stripsCodeFences();
    void rejectsTruncatedJson();
    void openAiRequestShape();
    void openAiReportsTruncationAndRefusal();
    void ollamaRequestShape();
    void ollamaParsesUsage();
    void listsOllamaModels();
    void validatorAcceptsAGoodNarrative();
    void validatorRejectsUnknownTicker();
    void validatorRejectsInventedNumber();
    void validatorRejectsRealOutlet();
    void validatorRejectsContradictoryTone();
    void validatorRejectsOverlongArticle();
    void qualityFollowsTheSource();
    void disabledServiceUsesDeterministicText();
    void cacheHitMakesNoRequest();
    void budgetExhaustionFallsBackAndDisables();
    void timeoutFallsBackToDeterministic();
    void loggerRedactsProviderKeys();
};

void TestAi::stripsThinkingBlocks()
{
    QCOMPARE(AiJson::stripThinking(QStringLiteral("<think>hmm</think>{\"a\":1}")),
             QStringLiteral("{\"a\":1}"));
    QCOMPARE(AiJson::stripThinking(QStringLiteral("<thinking>a\nb</thinking> ok")),
             QStringLiteral("ok"));
    // An unterminated block means the reply was cut off mid-thought.
    QCOMPARE(AiJson::stripThinking(QStringLiteral("text <think>never closed")),
             QStringLiteral("text"));
}

void TestAi::stripsCodeFences()
{
    QCOMPARE(AiJson::stripFences(QStringLiteral("```json\n{\"a\":1}\n```")),
             QStringLiteral("{\"a\":1}"));
    QCOMPARE(AiJson::stripFences(QStringLiteral("```\n{\"a\":1}\n```")),
             QStringLiteral("{\"a\":1}"));
    QCOMPARE(AiJson::stripFences(QStringLiteral("{\"a\":1}")), QStringLiteral("{\"a\":1}"));
}

void TestAi::rejectsTruncatedJson()
{
    QJsonObject out;
    QString error;
    QVERIFY(!AiJson::parseObject(QStringLiteral("{\"article\": \"half"), &out, &error));
    QVERIFY(!error.isEmpty());
    QVERIFY(!AiJson::parseObject(QStringLiteral("{\"a\":1} trailing"), &out, &error));
    QVERIFY(!AiJson::parseObject(QStringLiteral("[1,2]"), &out, &error));
    QVERIFY(!AiJson::parseObject(QString(), &out, &error));
    QVERIFY(AiJson::parseObject(QStringLiteral("```json\n{\"a\":1}\n```"), &out, &error));
    QCOMPARE(out.value(QStringLiteral("a")).toInt(), 1);
}

void TestAi::openAiRequestShape()
{
    FakeTransport transport;
    ProviderConfig config;
    config.id = QStringLiteral("openai");
    config.baseUrl = QStringLiteral("https://openrouter.ai/api/v1");
    config.model = QStringLiteral("test-model");
    config.maxTokens = 256;
    OpenAiCompatibleProvider provider(config, transport);

    GenerationRequest request;
    request.systemPrompt = QStringLiteral("system");
    request.userPrompt = QStringLiteral("user");
    request.schema = narrativeSchema();

    const QJsonObject body = QJsonDocument::fromJson(provider.buildBody(request)).object();
    QCOMPARE(body.value(QStringLiteral("model")).toString(), QStringLiteral("test-model"));
    QCOMPARE(body.value(QStringLiteral("stream")).toBool(), false);
    QCOMPARE(body.value(QStringLiteral("max_tokens")).toInt(), 256);
    // json_object rather than json_schema: third-party servers vary in whether
    // they accept the stricter form, and the reply is validated locally anyway.
    QCOMPARE(body.value(QStringLiteral("response_format"))
                 .toObject()
                 .value(QStringLiteral("type"))
                 .toString(),
             QStringLiteral("json_object"));
    const QJsonArray messages = body.value(QStringLiteral("messages")).toArray();
    QCOMPARE(messages.size(), 2);
    QCOMPARE(messages.at(0).toObject().value(QStringLiteral("role")).toString(),
             QStringLiteral("system"));

    transport.push(200, openAiReply(validReply()));
    GenerationResult captured;
    provider.generate(request, QStringLiteral("sk-secret"),
                      [&captured](const GenerationResult& result) { captured = result; });
    QVERIFY(captured.ok);
    QCOMPARE(captured.usage.promptTokens, 10);
    QCOMPARE(captured.usage.completionTokens, 20);
    QCOMPARE(transport.requests.size(), 1);
    QCOMPARE(transport.requests.first().url,
             QStringLiteral("https://openrouter.ai/api/v1/chat/completions"));
    bool authorised = false;
    for (const auto& header : transport.requests.first().headers) {
        if (header.first == QLatin1String("Authorization"))
            authorised = header.second == QLatin1String("Bearer sk-secret");
    }
    QVERIFY(authorised);
}

void TestAi::openAiReportsTruncationAndRefusal()
{
    FakeTransport transport;
    ProviderConfig config;
    config.id = QStringLiteral("openai");
    config.baseUrl = QStringLiteral("https://example.invalid/v1");
    OpenAiCompatibleProvider provider(config, transport);
    GenerationRequest request;

    // A reply stopped at the token limit parses as truncated JSON, so the
    // finish reason has to be checked before the content is trusted.
    transport.push(200, openAiReply(QStringLiteral("{\"article\": \"cut"), 5, 5,
                                    QStringLiteral("length")));
    GenerationResult truncated;
    provider.generate(request, QString(),
                      [&truncated](const GenerationResult& r) { truncated = r; });
    QVERIFY(!truncated.ok);
    QVERIFY(truncated.error.contains(QStringLiteral("token limit")));
    QVERIFY(truncated.retryable);

    const QJsonObject refusalPayload{
        {QStringLiteral("choices"),
         QJsonArray{QJsonObject{
             {QStringLiteral("finish_reason"), QStringLiteral("stop")},
             {QStringLiteral("message"),
              QJsonObject{{QStringLiteral("refusal"), QStringLiteral("no")}}}}}}};
    transport.push(200, QJsonDocument(refusalPayload).toJson(QJsonDocument::Compact));
    GenerationResult refused;
    provider.generate(request, QString(),
                      [&refused](const GenerationResult& r) { refused = r; });
    QVERIFY(!refused.ok);
    QVERIFY(refused.error.contains(QStringLiteral("declined")));
}

void TestAi::ollamaRequestShape()
{
    FakeTransport transport;
    ProviderConfig config;
    config.id = QStringLiteral("ollama");
    config.baseUrl = QStringLiteral("http://localhost:11434");
    config.model = QStringLiteral("qwen2.5:7b");
    config.temperature = 0.3;
    config.maxTokens = 400;
    OllamaProvider provider(config, transport);

    GenerationRequest request;
    request.userPrompt = QStringLiteral("user");
    request.schema = narrativeSchema();
    const QJsonObject body = QJsonDocument::fromJson(provider.buildBody(request)).object();
    QCOMPARE(body.value(QStringLiteral("model")).toString(), QStringLiteral("qwen2.5:7b"));
    QCOMPARE(body.value(QStringLiteral("stream")).toBool(), false);
    // Ollama takes a JSON schema object directly in the top-level format field.
    QVERIFY(body.value(QStringLiteral("format")).isObject());
    const QJsonObject options = body.value(QStringLiteral("options")).toObject();
    QCOMPARE(options.value(QStringLiteral("num_predict")).toInt(), 400);
    QCOMPARE(options.value(QStringLiteral("temperature")).toDouble(), 0.3);
}

void TestAi::ollamaParsesUsage()
{
    FakeTransport transport;
    ProviderConfig config;
    config.id = QStringLiteral("ollama");
    config.baseUrl = QStringLiteral("http://localhost:11434");
    OllamaProvider provider(config, transport);
    // A local reasoning model wraps its answer; the parser has to cope.
    transport.push(200, ollamaReply(QStringLiteral("<think>weighing it</think>") + validReply()));
    GenerationResult result;
    provider.generate({}, QString(), [&result](const GenerationResult& r) { result = r; });
    QVERIFY(result.ok);
    QCOMPARE(result.usage.promptTokens, 31);
    QCOMPARE(result.usage.completionTokens, 64);
    QCOMPARE(transport.requests.first().url, QStringLiteral("http://localhost:11434/api/chat"));
    // No key is ever sent to a local daemon.
    for (const auto& header : transport.requests.first().headers)
        QVERIFY(header.first != QLatin1String("Authorization"));
}

void TestAi::listsOllamaModels()
{
    FakeTransport transport;
    ProviderConfig config;
    config.id = QStringLiteral("ollama");
    config.baseUrl = QStringLiteral("http://localhost:11434");
    OllamaProvider provider(config, transport);
    transport.push(200, QByteArrayLiteral(
                            "{\"models\":[{\"model\":\"qwen2.5:7b\"},{\"model\":\"llama3.2\"}]}"));
    QStringList models;
    bool ok = false;
    provider.listModels(QString(), [&](bool success, const QStringList& list, const QString&) {
        ok = success;
        models = list;
    });
    QVERIFY(ok);
    QCOMPARE(models, QStringList({QStringLiteral("llama3.2"), QStringLiteral("qwen2.5:7b")}));
    QCOMPARE(transport.requests.first().url, QStringLiteral("http://localhost:11434/api/tags"));
}

void TestAi::validatorAcceptsAGoodNarrative()
{
    const QJsonObject value = QJsonDocument::fromJson(validReply().toUtf8()).object();
    const Validation check = validateNarrative(value, sampleEvent(), sampleFacts());
    QVERIFY2(check.ok, qPrintable(check.reason));
}

void TestAi::validatorRejectsUnknownTicker()
{
    QJsonObject value = QJsonDocument::fromJson(validReply().toUtf8()).object();
    value.insert(QStringLiteral("article"),
                 validArticle() + QStringLiteral(" Rival ZZZZ also gained ground."));
    const Validation check = validateNarrative(value, sampleEvent(), sampleFacts());
    QVERIFY(!check.ok);
    QVERIFY(check.reason.contains(QStringLiteral("ZZZZ")));
}

void TestAi::validatorRejectsInventedNumber()
{
    QJsonObject value = QJsonDocument::fromJson(validReply().toUtf8()).object();
    // The engine owns every figure. A revenue number it was never given is a
    // fabrication however plausible it reads.
    value.insert(QStringLiteral("article"),
                 validArticle() + QStringLiteral(" Revenue reached 412 million."));
    const Validation check = validateNarrative(value, sampleEvent(), sampleFacts());
    QVERIFY(!check.ok);
    QVERIFY(check.reason.contains(QStringLiteral("412")));
}

void TestAi::validatorRejectsRealOutlet()
{
    QJsonObject value = QJsonDocument::fromJson(validReply().toUtf8()).object();
    value.insert(QStringLiteral("what_to_watch"),
                 QStringLiteral("Reuters may follow up on the story."));
    const Validation check = validateNarrative(value, sampleEvent(), sampleFacts());
    QVERIFY(!check.ok);
    QVERIFY(check.reason.contains(QStringLiteral("real organisation")));
}

void TestAi::validatorRejectsContradictoryTone()
{
    QJsonObject value = QJsonDocument::fromJson(validReply().toUtf8()).object();
    value.insert(QStringLiteral("article"),
                 validArticle() + QStringLiteral(" Shares are expected to collapse."));
    const Validation check = validateNarrative(value, sampleEvent(), sampleFacts());
    QVERIFY(!check.ok);
    QVERIFY(check.reason.contains(QStringLiteral("contradicted")));
}

void TestAi::validatorRejectsOverlongArticle()
{
    QJsonObject value = QJsonDocument::fromJson(validReply().toUtf8()).object();
    value.insert(QStringLiteral("article"), QString(QStringLiteral("word ")).repeated(500));
    QVERIFY(!validateNarrative(value, sampleEvent(), sampleFacts()).ok);
    value.insert(QStringLiteral("article"), QStringLiteral("too short"));
    QVERIFY(!validateNarrative(value, sampleEvent(), sampleFacts()).ok);
}

void TestAi::qualityFollowsTheSource()
{
    // Derived from the event, never asked of the model.
    NewsEvent event = sampleEvent();
    QCOMPARE(qualityForSource(event), QStringLiteral("Analyst"));
    event.source = QStringLiteral("Simulated Exchange Filings");
    QCOMPARE(qualityForSource(event), QStringLiteral("Official"));
    event.source = QStringLiteral("Quanta Newswire");
    event.category = QStringLiteral("product");
    QCOMPARE(qualityForSource(event), QStringLiteral("Journalist"));
    event.scope = QStringLiteral("macro");
    QCOMPARE(qualityForSource(event), QStringLiteral("Verified"));
    event.scope = QStringLiteral("company");
    event.category = QStringLiteral("chatter");
    QCOMPARE(qualityForSource(event), QStringLiteral("Speculation"));
}

void TestAi::disabledServiceUsesDeterministicText()
{
    QTemporaryDir dir;
    Settings settings;
    AiService service(settings);
    FakeTransport transport;
    service.setTransport(&transport);
    QVERIFY(service.openCache(dir.filePath(QStringLiteral("ai.sqlite"))));
    QVERIFY(!service.enabled());

    Narrative got;
    service.narrate(QStringLiteral("run-1"), sampleEvent(), sampleFacts(),
                    [&got](const Narrative& narrative) { got = narrative; });
    QCOMPARE(got.origin, Origin::Deterministic);
    QCOMPARE(got.article, sampleEvent().summary);
    // Off by default means an unconfigured app never reaches a provider.
    QCOMPARE(transport.requests.size(), 0);
}

void TestAi::cacheHitMakesNoRequest()
{
    QTemporaryDir dir;
    Settings settings;
    AiService service(settings);
    FakeTransport transport;
    service.setTransport(&transport);
    QVERIFY(service.openCache(dir.filePath(QStringLiteral("ai.sqlite"))));

    ProviderConfig config;
    config.id = QStringLiteral("openai");
    config.baseUrl = QStringLiteral("https://example.invalid/v1");
    config.model = QStringLiteral("m");
    service.setProviderConfig(config);
    service.setEnabled(true);

    transport.push(200, openAiReply(validReply()));
    Narrative first;
    service.narrate(QStringLiteral("run-1"), sampleEvent(), sampleFacts(),
                    [&first](const Narrative& n) { first = n; });
    QCOMPARE(first.origin, Origin::Model);
    QCOMPARE(transport.requests.size(), 1);
    QCOMPARE(first.provenance.promptVersion, promptVersion());
    QVERIFY(!first.provenance.inputHash.isEmpty());

    // The second call must be served from the artifact, so a replay shows the
    // same words without calling out again.
    Narrative second;
    service.narrate(QStringLiteral("run-1"), sampleEvent(), sampleFacts(),
                    [&second](const Narrative& n) { second = n; });
    QCOMPARE(second.origin, Origin::Cache);
    QCOMPARE(second.article, first.article);
    QCOMPARE(transport.requests.size(), 1);
    QCOMPARE(service.totals().cachedRequests, 1);
}

void TestAi::budgetExhaustionFallsBackAndDisables()
{
    QTemporaryDir dir;
    Settings settings;
    AiService service(settings);
    FakeTransport transport;
    service.setTransport(&transport);
    QVERIFY(service.openCache(dir.filePath(QStringLiteral("ai.sqlite"))));

    ProviderConfig config;
    config.id = QStringLiteral("openai");
    config.baseUrl = QStringLiteral("https://example.invalid/v1");
    config.model = QStringLiteral("m");
    service.setProviderConfig(config);
    Limits limits;
    limits.maxEventsPerSession = 1;
    service.setLimits(limits);
    service.setEnabled(true);

    QSignalSpy exhausted(&service, &AiService::budgetExhausted);
    transport.push(200, openAiReply(validReply()));
    Narrative first;
    service.narrate(QStringLiteral("run-1"), sampleEvent(), sampleFacts(),
                    [&first](const Narrative& n) { first = n; });
    QCOMPARE(first.origin, Origin::Model);

    NewsEvent other = sampleEvent();
    other.id = QStringLiteral("11-0-1");
    Narrative second;
    service.narrate(QStringLiteral("run-1"), other, sampleFacts(),
                    [&second](const Narrative& n) { second = n; });
    // Over budget stops generating but never stops the simulation.
    QCOMPARE(second.origin, Origin::Deterministic);
    QCOMPARE(second.article, other.summary);
    QVERIFY(!second.fallbackReason.isEmpty());
    QCOMPARE(exhausted.count(), 1);
    QVERIFY(!service.enabled());
    QCOMPARE(transport.requests.size(), 1);
}

void TestAi::timeoutFallsBackToDeterministic()
{
    QTemporaryDir dir;
    Settings settings;
    AiService service(settings);
    FakeTransport transport;
    service.setTransport(&transport);
    QVERIFY(service.openCache(dir.filePath(QStringLiteral("ai.sqlite"))));

    ProviderConfig config;
    config.id = QStringLiteral("openai");
    config.baseUrl = QStringLiteral("https://example.invalid/v1");
    config.model = QStringLiteral("m");
    service.setProviderConfig(config);
    service.setEnabled(true);

    transport.pushNetworkError(QStringLiteral("Operation timed out"));
    Narrative got;
    service.narrate(QStringLiteral("run-1"), sampleEvent(), sampleFacts(),
                    [&got](const Narrative& n) { got = n; });
    QCOMPARE(got.origin, Origin::Deterministic);
    QCOMPARE(got.article, sampleEvent().summary);
    QCOMPARE(got.fallbackReason, QStringLiteral("Operation timed out"));
    QCOMPARE(service.totals().failedRequests, 1);

    // A rejected narrative falls back the same way, and is not cached.
    transport.push(200, openAiReply(QStringLiteral(
        "{\"article\":\"") + validArticle() + QStringLiteral(" Revenue hit 999 million.\",")
        + QStringLiteral("\"key_points\":[],\"what_to_watch\":\"\"}")));
    Narrative rejected;
    service.narrate(QStringLiteral("run-1"), sampleEvent(), sampleFacts(),
                    [&rejected](const Narrative& n) { rejected = n; });
    QCOMPARE(rejected.origin, Origin::Deterministic);
    QVERIFY(rejected.fallbackReason.contains(QStringLiteral("999")));
    QCOMPARE(service.cacheCount(), 0);
}

void TestAi::loggerRedactsProviderKeys()
{
    // Provider credentials must never survive into a log file.
    QVERIFY(!Logger::redact(QStringLiteral("Authorization: Bearer sk-abc123"))
                 .contains(QStringLiteral("sk-abc123")));
    QVERIFY(!Logger::redact(QStringLiteral("x-api-key: sk-live-9999"))
                 .contains(QStringLiteral("sk-live-9999")));
    QVERIFY(!Logger::redact(QStringLiteral("api_key=sk-zzz")).contains(QStringLiteral("sk-zzz")));
    // A key with no label in front of it, as a pasted error message would carry.
    QVERIFY(!Logger::redact(QStringLiteral("rejected key sk-live-abcdefghijklmnop"))
                 .contains(QStringLiteral("sk-live-abcdefghijklmnop")));
    QVERIFY(!Logger::redact(QStringLiteral("https://api.example.com/v1?k=sk-ant-0123456789abcdef"))
                 .contains(QStringLiteral("sk-ant-0123456789abcdef")));
    // Ordinary prose is left alone.
    QCOMPARE(Logger::redact(QStringLiteral("ask-me later")), QStringLiteral("ask-me later"));
}

QTEST_MAIN(TestAi)
#include "test_ai.moc"
