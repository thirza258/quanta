/** Hyperparameter studies and experiment comparison (labs M7): pure helpers. */
import type {
  ComparisonUnit,
  ExperimentSpec,
  RunKind,
  RunSummary,
  SearchSpace,
  StudyAlgorithm,
  StudyObjective,
  Trial,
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
];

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
];

export const TRIAL_STATUS: Record<TrialStatus, { label: string; tone: Tone }> =
  {
    complete: { label: "Complete", tone: "pass" },
    failed: { label: "Failed", tone: "fail" },
    pruned: { label: "Pruned", tone: "neutral" },
    cancelled: { label: "Cancelled", tone: "warn" },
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
