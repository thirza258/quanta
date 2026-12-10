#pragma once

#include <QString>

namespace quanta::desktop::ApiEndpoints {

inline const QString Root = QStringLiteral("/api/v1");

inline QString health() { return QStringLiteral("/health"); }
inline QString login() { return QStringLiteral("/auth/login"); }
inline QString registerAccount() { return QStringLiteral("/auth/register"); }
inline QString me() { return QStringLiteral("/auth/me"); }
inline QString logout() { return QStringLiteral("/auth/logout"); }

inline QString courses() { return QStringLiteral("/courses"); }
inline QString lesson(const QString& id) { return QStringLiteral("/courses/lessons/%1").arg(id); }
inline QString exercise(const QString& lessonId)
{
    return QStringLiteral("/exercises/%1/submit").arg(lessonId);
}
inline QString exam(const QString& examId) { return QStringLiteral("/exams/%1/submit").arg(examId); }
inline QString examAttempts(const QString& examId)
{
    return QStringLiteral("/exams/%1/attempts").arg(examId);
}
inline QString capstone(const QString& courseId)
{
    return QStringLiteral("/courses/%1/capstone").arg(courseId);
}

inline QString workspace() { return QStringLiteral("/workspace"); }

inline QString simulator() { return QStringLiteral("/simulator"); }
inline QString simulatorMissions() { return QStringLiteral("/simulator/missions"); }
inline QString simulatorRuns() { return QStringLiteral("/simulator/runs"); }
inline QString simulatorRun(const QString& id) { return QStringLiteral("/simulator/runs/%1").arg(id); }
inline QString simulatorMarket(const QString& id, const QString& symbol, const QString& interval,
                               int limit)
{
    return QStringLiteral("/simulator/runs/%1/market?symbol=%2&interval=%3&limit=%4")
        .arg(id, symbol, interval)
        .arg(limit);
}
inline QString simulatorDesk(const QString& id)
{
    return QStringLiteral("/simulator/runs/%1/desk").arg(id);
}
inline QString simulatorNews(const QString& id, const QString& symbol = {})
{
    return symbol.isEmpty() ? QStringLiteral("/simulator/runs/%1/news").arg(id)
                            : QStringLiteral("/simulator/runs/%1/news?symbol=%2").arg(id, symbol);
}
inline QString simulatorNewsFeed(const QString& id, const QString& symbol, int limit)
{
    QString path = QStringLiteral("/simulator/runs/%1/news?limit=%2").arg(id).arg(limit);
    if (!symbol.isEmpty())
        path += QStringLiteral("&symbol=") + symbol;
    return path;
}
inline QString simulatorOrders(const QString& id)
{
    return QStringLiteral("/simulator/runs/%1/orders").arg(id);
}
inline QString simulatorOrder(const QString& id, const QString& orderId)
{
    return QStringLiteral("/simulator/runs/%1/orders/%2").arg(id, orderId);
}
inline QString simulatorAdvance(const QString& id)
{
    return QStringLiteral("/simulator/runs/%1/advance").arg(id);
}
inline QString simulatorJournal(const QString& id, const QString& orderId)
{
    return QStringLiteral("/simulator/runs/%1/orders/%2/journal").arg(id, orderId);
}
inline QString simulatorDecision(const QString& id)
{
    return QStringLiteral("/simulator/runs/%1/decision").arg(id);
}

inline QString researchOptions() { return QStringLiteral("/research/options"); }
inline QString experiments() { return QStringLiteral("/research/experiments"); }
inline QString experiment(const QString& id) { return QStringLiteral("/research/experiments/%1").arg(id); }
inline QString experimentRuns(const QString& id)
{
    return QStringLiteral("/research/experiments/%1/runs").arg(id);
}
inline QString researchRun(const QString& id) { return QStringLiteral("/research/runs/%1").arg(id); }
inline QString rerun(const QString& id) { return QStringLiteral("/research/runs/%1/rerun").arg(id); }
inline QString report(const QString& id, const QString& format = QStringLiteral("markdown"))
{
    return QStringLiteral("/research/experiments/%1/report?format=%2").arg(id, format);
}

// Read-only lab views (M13). Every lab route is owner-scoped on the server.
inline QString researchStudyTrials(const QString& runId)
{
    return QStringLiteral("/research/runs/%1/trials").arg(runId);
}
inline QString researchModels() { return QStringLiteral("/research/models"); }
inline QString researchModel(const QString& id) { return QStringLiteral("/research/models/%1").arg(id); }
inline QString dataDatasets() { return QStringLiteral("/data/datasets"); }
inline QString dataDataset(const QString& id) { return QStringLiteral("/data/datasets/%1").arg(id); }
inline QString dataQuality(const QString& id) { return QStringLiteral("/data/datasets/%1/quality").arg(id); }
inline QString dataSecurities(const QString& id)
{
    return QStringLiteral("/data/datasets/%1/securities").arg(id);
}
inline QString dataSeries(const QString& id, const QString& securityId,
                          const QString& view = QStringLiteral("raw"))
{
    return QStringLiteral("/data/datasets/%1/securities/%2/series?view=%3").arg(id, securityId, view);
}
inline QString riskReports() { return QStringLiteral("/risk/reports"); }
inline QString riskReport(const QString& id) { return QStringLiteral("/risk/reports/%1").arg(id); }
inline QString riskPortfolios() { return QStringLiteral("/risk/portfolios"); }
inline QString marketSimulations() { return QStringLiteral("/simulator/markets"); }
inline QString marketSimulation(const QString& id) { return QStringLiteral("/simulator/markets/%1").arg(id); }
inline QString marketAnalytics(const QString& id)
{
    return QStringLiteral("/simulator/markets/%1/analytics").arg(id);
}
inline QString marketTape(const QString& id, qint64 offset, int limit)
{
    return QStringLiteral("/simulator/markets/%1/tape?offset=%2&limit=%3").arg(id).arg(offset).arg(limit);
}

inline QString assistantStatus() { return QStringLiteral("/assistant/status"); }
inline QString assistantChat() { return QStringLiteral("/assistant/chat"); }
inline QString assistantBundle() { return QStringLiteral("/assistant/bundle"); }

inline QString certificates() { return QStringLiteral("/certificates"); }
inline QString certificateVerify(const QString& id)
{
    return QStringLiteral("/certificates/%1/verify").arg(id);
}
inline QString certificatePdf(const QString& id)
{
    return QStringLiteral("/certificates/%1/pdf").arg(id);
}

inline QString dataCatalog() { return QStringLiteral("/data/catalog"); }
inline QString sandboxExecute() { return QStringLiteral("/sandbox/execute"); }
inline QString analyticsEvent() { return QStringLiteral("/analytics/events"); }

} // namespace quanta::desktop::ApiEndpoints