import type {
  Portfolio,
  PortfolioList,
  ReportList,
  RiskReport,
  ScenarioList,
  Templates,
} from "@/features/risk/model/types";
import { createContext, useContext } from "react";

export type RiskLabState = {
  portfolios: PortfolioList | null;
  portfoliosError: string;
  reloadPortfolios: () => void;
  /** From `?portfolio=`, else the newest portfolio; "" when there is none. */
  portfolioId: string;
  selectPortfolio: (id: string) => void;
  portfolio: Portfolio | null;
  portfolioError: string;
  reports: ReportList | null;
  reloadReports: () => void;
  /** From `?report=`, else the portfolio's newest report; "" when none. */
  reportId: string;
  selectReport: (id: string) => void;
  report: RiskReport | null;
  reportError: string;
  reportLoading: boolean;
  scenarios: ScenarioList | null;
  reloadScenarios: () => void;
  templates: Templates | null;
  /** Open the report composer, optionally with a scenario chosen. */
  openComposer: (scenarioId?: string) => void;
};

export const RiskLabContext = createContext<RiskLabState | null>(null);

export function useRiskLab(): RiskLabState {
  const state = useContext(RiskLabContext);
  if (!state) throw new Error("useRiskLab must be used inside the Risk Lab.");
  return state;
}
