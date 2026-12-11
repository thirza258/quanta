// The risk lab's API client (/api/v1/risk; docs/RISK_LAB.md, "HTTP API").
// Reports are computed synchronously in the request, so creating one gets a
// longer timeout than the shared client's 20 s.
import {
  CREATE_WAIT_SECONDS,
  type LabJob,
  isLabJob,
  jobError,
  waitForJob,
} from "@/features/labs/api/jobs";
import { api, post } from "@/shared/api/client";
import type {
  Comparison,
  Portfolio,
  PortfolioList,
  ReportCreate,
  ReportList,
  RiskReport,
  RunList,
  Scenario,
  ScenarioCreate,
  ScenarioList,
  SimulationOption,
  Templates,
} from "@/features/risk/model/types";

const BASE = "/risk";
/** The largest admissible report took about a second in development. */
export const REPORT_TIMEOUT_MS = 120_000;

const id = (value: string) => encodeURIComponent(value);

export type SnapshotPortfolio = {
  dataset_id: string;
  name?: string;
  nav?: number;
  weights?: Record<string, number>;
};

export const riskApi = {
  portfolios: () => api<PortfolioList>(`${BASE}/portfolios`),
  portfolio: (portfolioId: string) =>
    api<Portfolio>(`${BASE}/portfolios/${id(portfolioId)}`),
  /** 201 for a new fixture, 200 when this owner already loaded it. */
  loadFixture: () => post<Portfolio>(`${BASE}/portfolios/fixture`, {}),
  fromSnapshot: (body: SnapshotPortfolio) =>
    post<Portfolio>(`${BASE}/portfolios/from-snapshot`, body),
  templates: () => api<Templates>(`${BASE}/scenario-templates`),
  scenarios: () => api<ScenarioList>(`${BASE}/scenarios`),
  scenario: (scenarioId: string) =>
    api<Scenario>(`${BASE}/scenarios/${id(scenarioId)}`),
  createScenario: (body: ScenarioCreate) =>
    post<Scenario>(`${BASE}/scenarios`, body),
  reports: (portfolioId?: string) =>
    api<ReportList>(
      `${BASE}/reports${portfolioId ? `?portfolio_id=${id(portfolioId)}` : ""}`,
    ),
  /** The reports linked to one research run: part of that run's lineage. */
  reportsOfRun: (runId: string) =>
    api<ReportList>(`${BASE}/reports?run_id=${id(runId)}`),
  report: (reportId: string) =>
    api<RiskReport>(`${BASE}/reports/${id(reportId)}`),
  /** The owner's completed research runs, which a report can be linked to. */
  runs: () => api<RunList>(`${BASE}/runs`),
  /** The owner's stored market simulations (the market simulator's list). */
  simulations: () => api<SimulationOption[]>("/simulator/markets"),
  /**
   * Compute a report. A long one answers 202 with its lab job: this polls it,
   * reporting each state to `onJob`, and resolves with the stored report.
   */
  createReport: async (
    body: ReportCreate,
    onJob?: (job: LabJob) => void,
  ): Promise<RiskReport> => {
    const answer = await api<RiskReport | LabJob>(
      `${BASE}/reports?wait=${CREATE_WAIT_SECONDS}`,
      {
        method: "POST",
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(REPORT_TIMEOUT_MS),
      },
    );
    if (!isLabJob(answer)) return answer;
    const job = await waitForJob(answer, onJob);
    if (job.state !== "completed") throw jobError(job);
    return api<RiskReport>(`${BASE}/reports/${id(job.subject_id)}`);
  },
  /** Two to five reports; the server takes `ids` repeated. */
  /**
   * Materialize an M4 universe as of an instant into a snapshot dataset (the
   * data lab's endpoint), which a portfolio can then be built from.
   */
  snapshotUniverse: (datasetId: string, universe: string, asOf: string) =>
    post<{ id: string; name: string }>(
      `/data/datasets/${id(datasetId)}/universes/${id(universe)}/snapshots`,
      { as_of: asOf },
    ),
  compare: (reportIds: string[]) => {
    if (reportIds.length < 2 || reportIds.length > 5)
      return Promise.reject(new Error("Compare two to five reports."));
    const search = new URLSearchParams();
    for (const reportId of reportIds) search.append("ids", reportId);
    return api<Comparison>(`${BASE}/reports/compare?${search.toString()}`);
  },
};
