import { riskSections } from "@/app/layout/navigation";
import { LabSessionActions } from "@/features/labs/session/LabSession";
import { Button, PageHeader } from "@/design-system";
import "@/features/data/data-lab.css";
import { useLoad } from "@/features/data/hooks/useLoad";
import { LabExercisesLink } from "@/features/labs/components/LabExercisesLink";
import { riskApi } from "@/features/risk/api/client";
import { ReportComposer } from "@/features/risk/components/ReportComposer";
import {
  DataLabel,
  Kpi,
  NatureNotice,
  VarFigure,
} from "@/features/risk/components/ui";
import { RiskLabContext, type RiskLabState } from "@/features/risk/context";
import {
  amount,
  instant,
  level,
  pct,
  shortId,
  signedPct,
} from "@/features/risk/model/format";
import type { RiskReport, ScenarioResult } from "@/features/risk/model/types";
import "@/features/risk/risk-lab.css";
import { Loading } from "@/shared/components/ui";
import { lazy, Suspense, useCallback, useMemo, useState } from "react";
import { NavLink, Route, Routes, useSearchParams } from "react-router-dom";

const PortfolioPage = lazy(() => import("@/features/risk/pages/PortfolioPage"));
const SummaryPage = lazy(() => import("@/features/risk/pages/SummaryPage"));
const FactorsPage = lazy(() => import("@/features/risk/pages/FactorsPage"));
const StressPage = lazy(() => import("@/features/risk/pages/StressPage"));
const MonteCarloPage = lazy(
  () => import("@/features/risk/pages/MonteCarloPage"),
);
const LiquidityPage = lazy(() => import("@/features/risk/pages/LiquidityPage"));
const CounterpartyPage = lazy(
  () => import("@/features/risk/pages/CounterpartyPage"),
);
const ReportsPage = lazy(() => import("@/features/risk/pages/ReportsPage"));

function headline(report: RiskReport) {
  const risk = report.results.var.methods.historical?.risk ?? [];
  const mc = report.results.monte_carlo.risk ?? [];
  const at = (rows: typeof risk) =>
    rows.find((row) => Math.abs(row.confidence - 0.95) < 1e-9) ?? rows[0];
  const scenario = report.results.scenario as ScenarioResult | null;
  return {
    historical: at(risk),
    mc: at(mc),
    performance: report.results.performance.portfolio,
    scenario: scenario && "pnl" in scenario ? scenario : null,
  };
}

/** The Risk Management Lab: one route, the PRD §7.3 panels as tabs over one portfolio and report. */
export default function RiskLab() {
  const [params, setParams] = useSearchParams();
  const portfolios = useLoad(() => riskApi.portfolios(), "portfolios");
  const list = portfolios.data?.portfolios ?? [];
  const requested = params.get("portfolio") ?? "";
  const portfolioId = list.some((p) => p.id === requested)
    ? requested
    : (list[0]?.id ?? "");
  const portfolio = useLoad(
    portfolioId ? () => riskApi.portfolio(portfolioId) : null,
    `portfolio:${portfolioId}`,
  );
  const reports = useLoad(
    portfolioId ? () => riskApi.reports(portfolioId) : null,
    `reports:${portfolioId}`,
  );
  const reportList = reports.data?.reports ?? [];
  const requestedReport = params.get("report") ?? "";
  const reportId = reportList.some((r) => r.id === requestedReport)
    ? requestedReport
    : (reportList[0]?.id ?? "");
  const report = useLoad(
    reportId ? () => riskApi.report(reportId) : null,
    `report:${reportId}`,
  );
  const scenarios = useLoad(() => riskApi.scenarios(), "scenarios");
  const templates = useLoad(() => riskApi.templates(), "templates");
  const [composer, setComposer] = useState<{ scenarioId: string } | null>(null);

  const setParam = useCallback(
    (name: string, value: string, drop?: string) =>
      setParams(
        (current) => {
          const next = new URLSearchParams(current);
          if (value) next.set(name, value);
          else next.delete(name);
          if (drop) next.delete(drop);
          return next;
        },
        { replace: true },
      ),
    [setParams],
  );
  const selectPortfolio = useCallback(
    (id: string) => setParam("portfolio", id, "report"),
    [setParam],
  );
  const selectReport = useCallback(
    (id: string) => setParam("report", id),
    [setParam],
  );
  const openComposer = useCallback(
    (scenarioId = "") => setComposer({ scenarioId }),
    [],
  );
  const state = useMemo<RiskLabState>(
    () => ({
      portfolios: portfolios.data,
      portfoliosError: portfolios.error,
      reloadPortfolios: portfolios.reload,
      portfolioId,
      selectPortfolio,
      portfolio: portfolio.data,
      portfolioError: portfolio.error,
      reports: reports.data,
      reloadReports: reports.reload,
      reportId,
      selectReport,
      report: report.data,
      reportError: report.error,
      reportLoading: report.loading,
      scenarios: scenarios.data,
      reloadScenarios: scenarios.reload,
      templates: templates.data,
      openComposer,
    }),
    [
      portfolios.data,
      portfolios.error,
      portfolios.reload,
      portfolioId,
      selectPortfolio,
      portfolio.data,
      portfolio.error,
      reports.data,
      reports.reload,
      reportId,
      selectReport,
      report.data,
      report.error,
      report.loading,
      scenarios.data,
      scenarios.reload,
      templates.data,
      openComposer,
    ],
  );
  const search = new URLSearchParams();
  if (portfolioId) search.set("portfolio", portfolioId);
  if (reportId) search.set("report", reportId);
  const query = search.toString() ? `?${search.toString()}` : "";
  const current = report.data;
  const top = current ? headline(current) : null;
  const ccy = current?.results.portfolio.base_currency ?? "USD";

  return (
    <RiskLabContext.Provider value={state}>
      <div className="page dl rl">
        <PageHeader
          eyebrow="Research platform"
          title="Risk Management Lab"
          subtitle="Portfolio risk, VaR and ES by five methods, hypothetical stress, Monte Carlo, factor, liquidity and counterparty analysis: computed on the server, stored with methodology and provenance."
          actions={
            <div className="lab-head-actions">
              <LabSessionActions />
              <LabExercisesLink lab="risk-lab" />
            </div>
          }
        />
        <div className="dl-toolbar">
          <label className="dl-grow">
            Portfolio
            <select
              value={portfolioId}
              onChange={(e) => selectPortfolio(e.target.value)}
              disabled={!list.length}
            >
              {list.length ? null : <option value="">No portfolio yet</option>}
              {list.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} · {shortId(p.id)}
                </option>
              ))}
            </select>
          </label>
          <label className="dl-grow">
            Report
            <select
              value={reportId}
              onChange={(e) => selectReport(e.target.value)}
              disabled={!reportList.length}
            >
              {reportList.length ? null : (
                <option value="">No report yet</option>
              )}
              {reportList.map((r) => (
                <option key={r.id} value={r.id}>
                  {instant(r.created_at)} · seed {r.seed}
                  {r.scenario_id ? " · with scenario" : ""} · {shortId(r.id)}
                </option>
              ))}
            </select>
          </label>
          {portfolio.data ? <DataLabel item={portfolio.data} /> : null}
          <Button
            tone="primary"
            size="sm"
            onClick={() => openComposer()}
            disabled={!portfolio.data}
          >
            New report
          </Button>
        </div>
        {composer && portfolio.data ? (
          <ReportComposer
            key={`${portfolioId}:${composer.scenarioId}`}
            scenarioId={composer.scenarioId}
            onClose={() => setComposer(null)}
          />
        ) : null}
        <NatureNotice
          detail={
            current ? (
              <>
                {current.disclaimer} <em>{current.label}</em>
              </>
            ) : undefined
          }
        />
        {portfolios.error ? (
          <div className="dl-error" role="alert">
            {portfolios.error}
          </div>
        ) : null}
        {report.error ? (
          <div className="dl-error" role="alert">
            {report.error}
          </div>
        ) : null}
        {current && top ? (
          <div className="rl-kpis" aria-label="Headline figures of the report">
            <Kpi
              label="NAV"
              value={amount(current.results.portfolio.nav, ccy)}
            />
            <Kpi
              label={`Historical VaR ${top.historical ? level(top.historical.confidence) : ""}`}
              value={<VarFigure value={top.historical?.var} />}
              hint={amount(top.historical?.var_amount, ccy)}
            />
            <Kpi
              label={`Historical ES ${top.historical ? level(top.historical.confidence) : ""}`}
              value={<VarFigure value={top.historical?.es} />}
              hint={amount(top.historical?.es_amount, ccy)}
            />
            <Kpi
              label={`Monte Carlo VaR ${top.mc ? level(top.mc.confidence) : ""}`}
              value={<VarFigure value={top.mc?.var} />}
              hint={amount(top.mc?.var_amount, ccy)}
            />
            <Kpi
              label="Volatility (ann.)"
              value={pct(top.performance?.volatility)}
            />
            <Kpi
              label="Max drawdown"
              value={pct(top.performance?.max_drawdown)}
            />
            <Kpi
              label="Scenario P&L"
              value={top.scenario ? amount(top.scenario.pnl, ccy) : "—"}
              hint={
                top.scenario
                  ? signedPct(top.scenario.return_on_nav)
                  : "no scenario"
              }
              className={
                top.scenario && top.scenario.pnl < 0 ? "rl-loss" : undefined
              }
            />
            <Kpi
              label="Horizon · seed"
              value={`${current.results.var.horizon} d · ${current.seed}`}
              hint={`config ${current.config_sha256.slice(0, 10)}`}
            />
          </div>
        ) : null}
        <nav className="dl-tabs" aria-label="Risk Lab panels" data-lab-tabs>
          {riskSections.map(([path, label]) => (
            <NavLink
              key={path}
              to={`/risk${path ? `/${path}` : ""}${query}`}
              end
            >
              {label}
            </NavLink>
          ))}
        </nav>
        <Suspense fallback={<Loading label="Loading the Risk Lab…" />}>
          <Routes>
            <Route index element={<PortfolioPage />} />
            <Route path="summary" element={<SummaryPage />} />
            <Route path="factors" element={<FactorsPage />} />
            <Route path="stress" element={<StressPage />} />
            <Route path="monte-carlo" element={<MonteCarloPage />} />
            <Route path="liquidity" element={<LiquidityPage />} />
            <Route path="counterparty" element={<CounterpartyPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="*" element={<PortfolioPage />} />
          </Routes>
        </Suspense>
      </div>
    </RiskLabContext.Provider>
  );
}
