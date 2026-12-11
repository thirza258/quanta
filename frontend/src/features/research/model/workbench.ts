/**
 * The Research Workbench hub (labs M15B): its API contract and pure helpers.
 *
 * The hub lists studies, walk-forward results, runs to compare, models and
 * artifacts across every experiment of the owner. The lists come from
 * `/api/v1/research/workbench/*` (backend `services/workbench.py`), one
 * request per page rather than one per experiment.
 */
import {
  formatMetric,
  type MetricFormat,
} from "@/features/research/model/experiment";
import {
  ALGORITHMS,
  describeAcquisition,
  MAX_COMPARE,
  OBJECTIVES,
} from "./optimization";
import type {
  MetricSet,
  RiskLevel,
  RunKind,
  RunStatus,
  Span,
  StudyAcquisition,
  StudyAlgorithm,
} from "@/features/research/model/registry";
import type { ArtifactList } from "@/features/research/model/artifacts";
import { api } from "@/shared/api/client";

// ---------------------------------------------------------------- contract

export type HubDataset = {
  kind: "synthetic" | "historical" | null;
  label: string | null;
  /** Generated data: every figure computed on it is simulated. */
  synthetic: boolean;
  /** Labs M18A: the dataset version the run read, once it has run. */
  key?: string | null;
  version?: number | null;
};

export type HubRun = {
  id: string;
  number: number;
  kind: RunKind;
  status: RunStatus;
  stage: string | null;
  progress: { done: number; total: number | null };
  error: string | null;
  experiment: { id: string; number: number; title: string };
  strategy: { name: string | null; version: number | null };
  dataset: HubDataset;
  risk: RiskLevel | null;
  metrics: Pick<
    MetricSet,
    "cagr" | "sharpe" | "max_drawdown" | "turnover" | "total_return"
  > | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
};

export type HubOverview = {
  counts: {
    experiments: number;
    runs: number;
    studies: number;
    walk_forward: number;
    nested: number;
    active: number;
    models: number;
    artifacts: number;
  };
  recent: HubRun[];
};

export type HubStudySummary = {
  /** A string, not StudyAlgorithm: a newer server may know more algorithms. */
  algorithm: string | null;
  objective: string | null;
  objectives: string[] | null;
  direction: "maximize" | "minimize" | null;
  seed: number | null;
  max_trials: number | null;
  /** A gp study's settings as frozen (labs M15A); null for other algorithms. */
  acquisition: StudyAcquisition | null;
  xi: number | null;
  kappa: number | null;
  startup_trials: number | null;
  trials: Record<string, number> | null;
  best: {
    number: number;
    value: number | null;
    params: Record<string, number | string | boolean>;
    /** On the selection window: in sample to the study. */
    selection_sharpe: number | null;
    /** On the test window the search never saw. */
    out_of_sample_sharpe: number | null;
    out_of_sample_return: number | null;
    decay: number | null;
  } | null;
  pareto_size: number | null;
  deflated_sharpe: number | null;
  pbo: number | null;
  /** Why a diagnostic is missing, for a study that recorded diagnostics. */
  diagnostics: { deflated_sharpe: string | null; pbo: string | null } | null;
};

export type HubStudy = HubRun & { study: HubStudySummary };

export type HubWalkCompleted = {
  status: "completed";
  reason: null;
  mode: "rolling" | "anchored";
  folds: number;
  train_bars: number;
  test_bars: number;
  out_of_sample: Pick<
    MetricSet,
    "sharpe" | "total_return" | "cagr" | "max_drawdown"
  >;
  base_out_of_sample_sharpe: number | null;
  mean_in_sample_sharpe: number | null;
  decay: number | null;
  positive_folds: number;
  distinct_choices: number;
  span: Span;
  /** Nested walk-forward only. */
  mean_inner_validation_sharpe?: number | null;
  inner_validation_decay?: number | null;
  modal_share?: number | null;
};

export type HubWalk =
  HubWalkCompleted | { status: "skipped" | "undefined"; reason: string };

export type HubWalkForwardRun = HubRun & {
  /** The experiment's current run, which its page shows. */
  current: boolean;
  walk_forward: HubWalk | null;
  nested: HubWalk | null;
};

type Paged = { total: number; offset: number; limit: number };
export type StudyPage = Paged & { studies: HubStudy[] };
export type WalkForwardPage = Paged & { runs: HubWalkForwardRun[] };
export type RunPage = Paged & { runs: HubRun[] };

export type PageRequest = {
  offset: number;
  limit: number;
  [filter: string]: string | number | undefined;
};

export const PAGE_SIZE = 20;

/** `offset=…&limit=…` and the filters that are set, in that order. */
export function pageQuery(page: PageRequest): string {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(page))
    if (value !== undefined && value !== "") query.set(name, String(value));
  return query.toString();
}

const base = "/research/workbench";

export const workbenchApi = {
  overview: () => api<HubOverview>(base),
  studies: (page: PageRequest) =>
    api<StudyPage>(`${base}/studies?${pageQuery(page)}`),
  walkForward: (page: PageRequest & { mode?: "single" | "nested" }) =>
    api<WalkForwardPage>(`${base}/walk-forward?${pageQuery(page)}`),
  runs: (page: PageRequest & { status?: RunStatus }) =>
    api<RunPage>(`${base}/runs?${pageQuery(page)}`),
  /** The newest artifacts and the counts per kind, from the explorer's own list. */
  artifacts: (limit = 5) =>
    api<ArtifactList>(`/research/artifacts?limit=${limit}`),
};

// ---------------------------------------------------------------- tabs

// ---------------------------------------------------------------- pages

/** "1–20 of 45", and the offsets of the neighbouring pages (null at an end). */
export function pageInfo({ total, offset, limit }: Paged) {
  const shown = Math.max(0, Math.min(limit, total - offset));
  // Past the end (the list shrank), "previous" is the last page that exists.
  const last = total > 0 ? Math.floor((total - 1) / limit) * limit : 0;
  return {
    label: shown
      ? `${offset + 1}–${offset + shown} of ${total}`
      : `0 of ${total}`,
    previous: offset > 0 ? Math.max(0, Math.min(offset - limit, last)) : null,
    next: offset + limit < total ? offset + limit : null,
  };
}

// ---------------------------------------------------------------- studies

export const algorithmLabel = (id: string | null | undefined) =>
  id ? (ALGORITHMS.find((a) => a.id === id)?.label ?? id) : "—";

/** A gp study's acquisition in words ("Expected improvement (ξ = 0.01) …"). */
export const acquisitionLabel = (study: HubStudySummary): string | null =>
  describeAcquisition({
    algorithm: (study.algorithm ?? "") as StudyAlgorithm,
    acquisition: study.acquisition ?? undefined,
    xi: study.xi ?? undefined,
    kappa: study.kappa ?? undefined,
    startup_trials: study.startup_trials ?? undefined,
  });

const objectiveLabel = (id: string) =>
  OBJECTIVES.find((o) => o.id === id)?.label ?? id;

export function objectivesLabel(study: HubStudySummary): string {
  const ids = study.objectives?.length
    ? study.objectives
    : study.objective
      ? [study.objective]
      : [];
  return ids.length ? ids.map(objectiveLabel).join(" · ") : "—";
}

const OBJECTIVE_FORMAT: Record<string, MetricFormat> = {
  sharpe: "ratio",
  sortino: "ratio",
  max_drawdown: "percent",
  turnover: "ratio",
  cost_adjusted_return: "percent",
  // Labs M18A: a share of bars, and bps a year (the objective's label says so).
  prediction_error: "percent",
  transaction_costs: "ratio",
};

/** The best trial's objective value, in the objective's unit. */
export function formatStudyBest(study: HubStudySummary): string {
  if (study.objectives && study.objectives.length > 1)
    return study.pareto_size != null
      ? `Pareto front of ${study.pareto_size}`
      : "—";
  if (!study.best) return "—";
  return formatMetric(
    study.best.value,
    OBJECTIVE_FORMAT[study.objective ?? ""] ?? "ratio",
  );
}

export function studyTrials(row: HubStudy): string {
  const { trials } = row.study;
  if (trials && typeof trials.total === "number")
    return `${trials.complete ?? 0} of ${trials.total} complete`;
  if (row.status === "queued") return "Queued";
  if (row.status === "running")
    return `${row.progress.done} of ${row.progress.total ?? row.study.max_trials ?? "?"} run`;
  return "—";
}

// ---------------------------------------------------------------- walk-forward

/** The result a row leads with: the nested one when the run has it. */
export function walkHeadline(row: HubWalkForwardRun): {
  label: "Single" | "Nested";
  result: HubWalk | null;
} {
  if (row.nested) return { label: "Nested", result: row.nested };
  return { label: "Single", result: row.walk_forward };
}

export function walkModeLabel(row: HubWalkForwardRun): string {
  if (row.walk_forward && row.nested) return "Single + nested";
  return row.nested ? "Nested" : "Single";
}

export const isWalkCompleted = (
  walk: HubWalk | null | undefined,
): walk is HubWalkCompleted => walk?.status === "completed";

// ---------------------------------------------------------------- links and labels

/**
 * Where a row opens. The experiment page shows its newest studies and its
 * current run's validation, so another run opens its reproducibility report.
 */
export function runLink(row: HubRun | HubWalkForwardRun): {
  to: string;
  label: string;
} {
  const experiment = `/research/${encodeURIComponent(row.experiment.id)}`;
  if (row.kind === "study")
    return {
      to: `${experiment}?study=${encodeURIComponent(row.id)}#optimization`,
      label: "Open study",
    };
  if (row.status !== "completed")
    return { to: experiment, label: "Open experiment" };
  if ("current" in row && row.current)
    return { to: `${experiment}#validation`, label: "Open validation" };
  return {
    to: `/research/runs/${encodeURIComponent(row.id)}/report`,
    label: "Run report",
  };
}

export function datasetLabel(dataset: HubDataset): string {
  if (dataset.synthetic) return "Simulated data";
  if (dataset.kind === "historical") return "Historical data";
  return "Data not recorded";
}

/**
 * The dataset version a run read (labs M18A), so that runs on different
 * versions can be told apart when choosing what to compare.
 */
export function datasetVersion(dataset: HubDataset): string {
  if (dataset.version == null) return "—";
  return `${dataset.label ?? dataset.key ?? "Dataset"} v${dataset.version}`;
}

// ---------------------------------------------------------------- comparison

/** Add or remove a run; a full selection takes no more. */
export function toggleRun(chosen: string[], id: string): string[] {
  if (chosen.includes(id)) return chosen.filter((x) => x !== id);
  return chosen.length >= MAX_COMPARE ? chosen : [...chosen, id];
}
