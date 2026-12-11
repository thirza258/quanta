/** Hyperparameter studies and experiment comparison (labs M7): pure helpers. */
import type {
  ComparisonUnit,
  ExperimentSpec,
  RunKind,
  RunSummary,
  SearchSpace,
  StudyAcquisition,
  StudyAlgorithm,
  StudyRequest,
  StudySettings,
  StudyObjective,
  StudyRecovery,
  Trial,
  TrialEvent,
  TrialStatus,
} from "@/features/research/model/registry";
import type { Tone } from "@/features/research/model/experiment";
import { decimal, percent } from "@/shared/lib/format";

export const ALGORITHMS: {
  id: StudyAlgorithm;
  label: string;
  note: string;
}[] = [
  {
    id: "random",
    label: "Random search",
    note: "Samples the space uniformly (log-uniformly for log-scale parameters).",
  },
  {
    id: "tpe",
    label: "Bayesian (TPE)",
    note: "Optuna's tree-structured Parzen estimator: learns where good trials lie.",
  },
  {
    id: "gp",
    label: "Bayesian (Gaussian process)",
    note: "A scikit-learn Gaussian process: random trials first, then each trial where the acquisition function is highest.",
  },
  {
    id: "grid",
    label: "Grid search",
    note: "Every combination in order; needs a step or choices for every parameter.",
  },
  {
    id: "successive_halving",
    label: "Successive halving",
    note: "Scores many trials on a little validation data and keeps the best third.",
  },
  {
    id: "hyperband",
    label: "Hyperband",
    note: "Optuna's Hyperband pruner over random samples: halving at several rates.",
  },
  {
    id: "nsga2",
    label: "Multi-objective (NSGA-II)",
    note: "Optuna's NSGA-II: searches two or three objectives at once and keeps the Pareto front.",
  },
];

/**
 * The bounds the server applies (StudySpec and services/studies.py). A guest
 * runs at most 50 trials and 600 seconds; the server answers 422 beyond that.
 */
export const STUDY_LIMITS = {
  maxTrials: 200,
  minWallSeconds: 5,
  maxWallSeconds: 3600,
  defaultWallSeconds: 600,
  maxParallelism: 8,
  maxRetries: 3,
  defaultRetries: 1,
  guestTrials: 50,
  guestWallSeconds: 600,
} as const;

/** The algorithms that ask several trials at once (`parallelism`). */
export const PARALLEL_ALGORITHMS: StudyAlgorithm[] = [
  "tpe",
  "hyperband",
  "nsga2",
  "gp",
];

export const ACQUISITIONS: {
  id: StudyAcquisition;
  label: string;
  parameter: "xi" | "kappa";
  note: string;
}[] = [
  {
    id: "ei",
    label: "Expected improvement",
    parameter: "xi",
    note: "How much a trial is expected to beat the best so far.",
  },
  {
    id: "ucb",
    label: "Upper confidence bound",
    parameter: "kappa",
    note: "The predicted value plus kappa standard deviations: a larger kappa explores more.",
  },
  {
    id: "pi",
    label: "Probability of improvement",
    parameter: "xi",
    note: "The chance a trial beats the best so far by at least xi.",
  },
];

/** The gp algorithm's bounds and defaults (StudySpec and hpo/gp.py). */
/** Successive halving and Hyperband settings (hpo/study.py `Halving`). */
export const HALVING_LIMITS = {
  defaultReduction: 3,
  minReduction: 2,
  maxReduction: 6,
  defaultMinSteps: 1,
  maxMinSteps: 12,
} as const;
export const HALVING_ALGORITHMS: readonly string[] = [
  "successive_halving",
  "hyperband",
];
/** The cost multiplier scales commission and slippage in cost_adjusted_return. */
export const COST_LIMITS = { min: 1, max: 10, default: 1 } as const;

export const GP_LIMITS = {
  defaultXi: 0.01,
  maxXi: 1,
  defaultKappa: 1.96,
  maxKappa: 10,
  minStartup: 2,
  maxStartup: 100,
} as const;

/** The server's default startup trials: a third of the trials, from 2 to 10. */
export function defaultStartupTrials(maxTrials: number): number {
  return Math.max(
    GP_LIMITS.minStartup,
    Math.min(10, Math.floor(maxTrials / 3)),
  );
}

/** A number clamped to [low, high]; `fallback` when it is not a number. */
export function clampNumber(
  value: number,
  low: number,
  high: number,
  fallback: number,
): number {
  if (!Number.isFinite(value)) return fallback;
  return Math.min(high, Math.max(low, value));
}

/**
 * The gp part of a study request: the acquisition and its own parameter only
 * (`xi` for ei and pi, `kappa` for ucb), within the server's bounds. A blank
 * startup count is left to the server's default.
 */
export function gpRequest(form: {
  acquisition: StudyAcquisition;
  xi: number;
  kappa: number;
  startupTrials: number | null;
}): Pick<StudyRequest, "acquisition" | "xi" | "kappa" | "startup_trials"> {
  const out: Pick<
    StudyRequest,
    "acquisition" | "xi" | "kappa" | "startup_trials"
  > = { acquisition: form.acquisition };
  if (form.acquisition === "ucb")
    out.kappa = clampNumber(
      form.kappa,
      0,
      GP_LIMITS.maxKappa,
      GP_LIMITS.defaultKappa,
    );
  else out.xi = clampNumber(form.xi, 0, GP_LIMITS.maxXi, GP_LIMITS.defaultXi);
  if (form.startupTrials != null)
    out.startup_trials = clampInteger(
      form.startupTrials,
      GP_LIMITS.minStartup,
      GP_LIMITS.maxStartup,
      GP_LIMITS.minStartup,
    );
  return out;
}

/**
 * A gp study's acquisition settings in words, for its summary line; null for
 * another algorithm or a study frozen without them.
 */
export function describeAcquisition(
  settings: Pick<
    StudySettings,
    "algorithm" | "acquisition" | "xi" | "kappa" | "startup_trials"
  > | null,
): string | null {
  if (settings?.algorithm !== "gp" || !settings.acquisition) return null;
  const known = ACQUISITIONS.find((a) => a.id === settings.acquisition);
  const value = known?.parameter === "kappa" ? settings.kappa : settings.xi;
  const parameter =
    value == null
      ? ""
      : ` (${known?.parameter === "kappa" ? "κ" : "ξ"} = ${value})`;
  const startup =
    settings.startup_trials == null
      ? ""
      : ` after ${settings.startup_trials} random trials`;
  return `${known?.label ?? settings.acquisition}${parameter}${startup}`;
}

/** A whole number clamped to [low, high]; `fallback` when it is not a number. */
export function clampInteger(
  value: number,
  low: number,
  high: number,
  fallback: number,
): number {
  if (!Number.isFinite(value)) return fallback;
  return Math.min(high, Math.max(low, Math.round(value)));
}

export const OBJECTIVES: {
  id: StudyObjective;
  label: string;
  direction: "maximize" | "minimize";
}[] = [
  { id: "sharpe", label: "Sharpe ratio", direction: "maximize" },
  { id: "sortino", label: "Sortino ratio", direction: "maximize" },
  { id: "max_drawdown", label: "Maximum drawdown", direction: "maximize" },
  { id: "turnover", label: "Turnover", direction: "minimize" },
  {
    id: "cost_adjusted_return",
    label: "Cost-adjusted return (CAGR)",
    direction: "maximize",
  },
  // Labs M18A: the share of bars whose signal missed the next return's sign,
  // and the commission and slippage paid, in bps of average equity a year.
  {
    id: "prediction_error",
    label: "Prediction error (directional)",
    direction: "minimize",
  },
  {
    id: "transaction_costs",
    label: "Transaction costs (bps a year)",
    direction: "minimize",
  },
];

export const TRIAL_STATUS: Record<TrialStatus, { label: string; tone: Tone }> =
  {
    complete: { label: "Complete", tone: "pass" },
    failed: { label: "Failed", tone: "fail" },
    pruned: { label: "Pruned", tone: "neutral" },
    cancelled: { label: "Cancelled", tone: "warn" },
    running: { label: "Running", tone: "active" },
    interrupted: { label: "Interrupted", tone: "warn" },
  };

export const RUN_KIND: Record<RunKind, string> = {
  run: "Run",
  rerun: "Rerun",
  reproduce: "Reproduction",
  study: "Study",
};

export const isStudy = (run: Pick<RunSummary, "kind">) => run.kind === "study";

/** The experiment's grid as a search space: each parameter's values as choices. */
export function spaceFromGrid(spec: ExperimentSpec): SearchSpace {
  return Object.fromEntries(
    spec.strategy.parameters.map((parameter) => [
      parameter.name,
      { type: "categorical", choices: [...parameter.values] },
    ]),
  );
}

/** A starting range for each grid parameter: integers from its smallest to largest value. */
export function rangesFromGrid(spec: ExperimentSpec): SearchSpace {
  return Object.fromEntries(
    spec.strategy.parameters.map((parameter) => {
      const low = Math.min(...parameter.values);
      const high = Math.max(...parameter.values);
      const whole = parameter.values.every(Number.isInteger);
      return [
        parameter.name,
        low < high
          ? { type: whole ? "integer" : "float", low, high }
          : { type: "categorical", choices: [low] },
      ];
    }),
  );
}

export type Parsed<T> = { ok: true; value: T } | { ok: false; error: string };

/** The search-space editor's JSON, checked for shape only; the server validates it. */
export function parseSpace(text: string): Parsed<SearchSpace> {
  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch (error) {
    return { ok: false, error: `Not valid JSON: ${(error as Error).message}` };
  }
  if (!value || typeof value !== "object" || Array.isArray(value))
    return {
      ok: false,
      error:
        'The search space is an object of parameters, such as {"fast": {…}}.',
    };
  for (const [name, parameter] of Object.entries(value)) {
    if (!parameter || typeof parameter !== "object" || Array.isArray(parameter))
      return { ok: false, error: `${name} must be an object with a "type".` };
    if (!("type" in parameter))
      return { ok: false, error: `${name} needs a "type".` };
  }
  return { ok: true, value: value as SearchSpace };
}

/** Constraints, one per line, blank lines dropped. */
export const parseConstraints = (text: string) =>
  text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);

/** The best feasible objective value after each trial, by the objective's direction. */
export function bestSoFar(
  trials: Pick<Trial, "number" | "status" | "value" | "feasible">[],
  direction: "maximize" | "minimize",
): { number: number; best: number | null }[] {
  let best: number | null = null;
  return [...trials]
    .sort((a, b) => a.number - b.number)
    .map((trial) => {
      const counted =
        trial.status === "complete" &&
        trial.feasible !== false &&
        trial.value != null &&
        Number.isFinite(trial.value);
      if (
        counted &&
        (best == null ||
          (direction === "maximize"
            ? trial.value! > best
            : trial.value! < best))
      )
        best = trial.value;
      return { number: trial.number, best };
    });
}

/** Counts by status, for the study's summary line. */
export function trialCounts(trials: Pick<Trial, "status">[]) {
  const counts: Record<TrialStatus, number> = {
    complete: 0,
    failed: 0,
    pruned: 0,
    cancelled: 0,
    running: 0,
    interrupted: 0,
  };
  for (const trial of trials) counts[trial.status] += 1;
  return counts;
}

/** A trial's parameters in the search space's order. */
export function formatTrialParams(
  params: Trial["params"],
  order: string[],
): string {
  const keys = [
    ...order.filter((key) => key in params),
    ...Object.keys(params).filter((key) => !order.includes(key)),
  ];
  if (!keys.length) return "—";
  return keys
    .map((key) => {
      const value = params[key];
      return `${key}=${typeof value === "number" && !Number.isInteger(value) ? Number(value.toPrecision(4)) : String(value)}`;
    })
    .join(" · ");
}

// ---------------------------------------------------------------- study views (labs M14)

type Plotted = Pick<
  Trial,
  "number" | "status" | "value" | "feasible" | "params" | "objective_values"
>;

/** Objective `index` of a trial: `value` for the first, else `objective_values`. */
export function objectiveValue(trial: Plotted, index = 0): number | null {
  const value = index === 0 ? trial.value : trial.objective_values?.[index];
  return value != null && Number.isFinite(value) ? value : null;
}

export type ParameterPoint = {
  number: number;
  x: number | string;
  value: number;
  feasible: boolean;
};

/** Complete trials that set `parameter` and have a value: one point each. */
export function parameterPoints(
  trials: Plotted[],
  parameter: string,
  index = 0,
): ParameterPoint[] {
  const out: ParameterPoint[] = [];
  for (const trial of trials) {
    if (trial.status !== "complete" || !(parameter in trial.params)) continue;
    const value = objectiveValue(trial, index);
    if (value == null) continue;
    const raw = trial.params[parameter];
    out.push({
      number: trial.number,
      x: typeof raw === "number" ? raw : String(raw),
      value,
      feasible: trial.feasible !== false,
    });
  }
  return out;
}

export type Axis =
  | { kind: "linear"; min: number; max: number }
  | { kind: "category"; categories: string[] };

/**
 * The x axis of a parameter plot: linear when every value is a number,
 * otherwise one band per distinct value, in the search space's order when known.
 */
export function parameterAxis(
  points: Pick<ParameterPoint, "x">[],
  choices?: (number | string | boolean)[],
): Axis {
  if (points.length && points.every((p) => typeof p.x === "number")) {
    const xs = points.map((p) => p.x as number);
    return { kind: "linear", min: Math.min(...xs), max: Math.max(...xs) };
  }
  const seen = points.map((p) => String(p.x));
  const ordered = (choices ?? []).map(String).filter((c) => seen.includes(c));
  return {
    kind: "category",
    categories: [...new Set([...ordered, ...seen])],
  };
}

/** Map a value in [d0, d1] onto [r0, r1]; a zero-width domain maps to the middle. */
export function scale(
  [d0, d1]: [number, number],
  [r0, r1]: [number, number],
): (value: number) => number {
  if (d1 === d0) return () => (r0 + r1) / 2;
  return (value) => r0 + ((value - d0) / (d1 - d0)) * (r1 - r0);
}

export type ParetoPoint = {
  number: number;
  x: number;
  y: number;
  onFront: boolean;
  feasible: boolean;
};

/**
 * One point per complete trial with both objectives defined; `onFront` marks the
 * study's stored front. Infeasible trials are kept, and drawn apart.
 */
export function paretoPoints(
  trials: Plotted[],
  front: number[],
  xIndex = 0,
  yIndex = 1,
): ParetoPoint[] {
  const members = new Set(front);
  const out: ParetoPoint[] = [];
  for (const trial of trials) {
    if (trial.status !== "complete") continue;
    const x = objectiveValue(trial, xIndex);
    const y = objectiveValue(trial, yIndex);
    if (x == null || y == null) continue;
    out.push({
      number: trial.number,
      x,
      y,
      onFront: members.has(trial.number),
      feasible: trial.feasible !== false,
    });
  }
  return out;
}

/**
 * The front's points in the order a line joins them: by the x objective, best
 * first, so the line traces the trade-off.
 */
export function frontLine(
  points: ParetoPoint[],
  xDirection: "maximize" | "minimize",
): ParetoPoint[] {
  return points
    .filter((p) => p.onFront)
    .sort((a, b) => (xDirection === "maximize" ? b.x - a.x : a.x - b.x));
}

/** A short note on a trial's retries and interruptions, or null. */
export function historyNote(history: TrialEvent[] | undefined): string | null {
  if (!history?.length) return null;
  const failed = history.filter((e) => e.outcome === "failed").length;
  const stopped = history
    .filter((e) => e.outcome === "interrupted")
    .map((e) => e.attempt);
  const parts = [];
  if (failed) parts.push(`${failed} failed ${failed === 1 ? "try" : "tries"}`);
  if (stopped.length)
    parts.push(`interrupted in attempt ${stopped.join(", ")}`);
  return parts.join(" · ");
}

/** A resumed study's recovery record, from its provenance; null otherwise. */
export function studyRecovery(provenance: unknown): StudyRecovery | null {
  const study = (provenance as { study?: { recovery?: StudyRecovery } } | null)
    ?.study;
  return study?.recovery ?? null;
}

export function formatComparison(
  value: number | null | undefined,
  unit: ComparisonUnit,
): string {
  if (value == null || !Number.isFinite(value)) return "—";
  switch (unit) {
    case "percent":
      return percent(value, 1);
    case "ratio":
      return decimal(value, 2);
    case "bps":
      return `${decimal(value, value % 1 === 0 ? 0 : 1)} bps`;
    case "count":
      return String(Math.round(value));
    case "bars":
      return `${Math.round(value)} ${Math.round(value) === 1 ? "bar" : "bars"}`;
    case "number":
      return decimal(value, value % 1 === 0 ? 0 : 2);
  }
}

/** The comparison page's link for some runs and experiments. */
export function compareHref(selection: {
  runs?: string[];
  experiments?: string[];
}): string {
  const query = new URLSearchParams();
  if (selection.experiments?.length)
    query.set("experiments", selection.experiments.join(","));
  if (selection.runs?.length) query.set("runs", selection.runs.join(","));
  return `/research/compare?${query.toString()}`;
}

/** Ids from a comma-separated query value; blanks and duplicates dropped. */
export function parseIds(value: string | null): string[] {
  return [
    ...new Set(
      (value ?? "")
        .split(",")
        .map((id) => id.trim())
        .filter(Boolean),
    ),
  ];
}

export const MAX_COMPARE = 8;
