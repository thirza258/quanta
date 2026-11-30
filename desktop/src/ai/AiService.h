#pragma once

#include "ai/AiCache.h"
#include "ai/AiProvider.h"
#include "ai/NewsNarrative.h"

#include <QJsonObject>
#include <QObject>
#include <QString>
#include <functional>
#include <memory>

namespace quanta::desktop {
class Settings;
}

namespace quanta::desktop::ai {

/// A narrative as the UI receives it. `origin` is always shown, so a reader is
/// never left guessing whether a model wrote what they are looking at.
struct Narrative
{
    Origin origin = Origin::Deterministic;
    QString article;
    QStringList keyPoints;
    QString whatToWatch;
    QString quality;            ///< Official, Analyst, Journalist, ...
    Provenance provenance;      ///< Empty for deterministic text.
    QString fallbackReason;     ///< Why the model's reply was not used.

    QJsonObject toJson() const;
};

/// Orchestrates cache, budget, provider, parse, validate, fallback.
///
/// The simulation never depends on this succeeding: every path ends in a
/// narrative, and the deterministic one is always available. Nothing here can
/// reach the trading engine, place an order, or move the clock.
class AiService : public QObject
{
    Q_OBJECT
public:
    explicit AiService(Settings& settings, QObject* parent = nullptr);
    ~AiService() override;

    /// Install the transport. Tests pass a stub; the app passes the network.
    void setTransport(Transport* transport);
    bool openCache(const QString& path, QString* error = nullptr);

    bool enabled() const { return m_enabled; }
    void setEnabled(bool enabled);
    ProviderConfig providerConfig() const { return m_config; }
    void setProviderConfig(const ProviderConfig& config);
    Limits limits() const { return m_limits; }
    void setLimits(const Limits& limits);
    Sharing sharing() const { return m_sharing; }
    void setSharing(Sharing sharing);

    /// The narrative for one event. Always calls back, always with something
    /// worth showing.
    void narrate(const QString& runId, const NewsEvent& event, const UniverseFacts& facts,
                 std::function<void(const Narrative&)> done);

    /// Deterministic text, built from the event alone. Public because the UI
    /// uses it directly whenever AI is off.
    static Narrative deterministic(const NewsEvent& event);

    void listModels(std::function<void(bool, const QStringList&, const QString&)> done);
    QJsonObject status() const;
    UsageTotals totals() const { return m_cache.totals(); }
    int cacheCount() const { return m_cache.count(); }
    bool clearCache();

    /// Why a request would be refused right now, or empty if it would go ahead.
    QString budgetBlock() const;

signals:
    void statusChanged();
    void budgetExhausted(const QString& reason);

private:
    std::unique_ptr<Provider> makeProvider() const;
    QString apiKey() const;

    Settings& m_settings;
    Transport* m_transport = nullptr;
    AiCache m_cache;
    ProviderConfig m_config;
    Limits m_limits;
    Sharing m_sharing = Sharing::Minimal;
    bool m_enabled = false;
    int m_eventsThisSession = 0;
};

} // namespace quanta::desktop::ai
