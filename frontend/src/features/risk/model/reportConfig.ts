// The report composer. Its defaults are the API's (docs/RISK_LAB.md, "Reports").
// The server stores the configuration with every default applied, so a report
// composed with these defaults has the same configuration digest as one made
// through the API with an empty config, and the two compare as "same config".
// The run link is sent beside the configuration, never in it: it changes
// nothing the report computes.
import type { Method, ReportCreate } from "./types";

export const METHODS: Method[] = [
  "historical",
  "parametric",
  "cornish_fisher",
  "student_t",
  "monte_carlo",
];

export const MC_MODELS = [
  ["normal", "Normal"],
  ["student_t", "Student t"],
  ["bootstrap", "Bootstrap"],
  ["block_bootstrap", "Block bootstrap"],
] as const;

/** The Monte Carlo models that draw from a covariance matrix, so ρ can apply. */
export const CORRELATED_MODELS = ["normal", "student_t"];

export type ReportForm = {
  confidence: string;
  horizon: string;
  methods: Method[];
  model: string;
  simulations: string;
  seed: string;
  /** Percent of NAV; blank for none. */
  limitLoss: string;
  limitDrawdown: string;
  factors: boolean;
  liquidity: boolean;
  counterparty: boolean;
  /** A completed research run the report belongs to; blank for none. */
  runId: string;
  /** "sample": the history's correlation; "override": every pair at ρ. */
  correlation: "sample" | "override";
  rho: string;
  /** Where the liquidity section's depth and spreads come from. */
  bookSource: "fixture" | "simulation";
  simulationId: string;
  /** A stored snapshot index; blank for the last continuous two-sided one. */
  snapshot: string;
  /** The positions the simulated book describes. */
  bookPositions: string[];
};

export function defaultReportForm(): ReportForm {
  return {
    confidence: "0.95, 0.99",
    horizon: "1",
    methods: [...METHODS],
    model: "normal",
    simulations: "5000",
    seed: "7",
    limitLoss: "",
    limitDrawdown: "",
    factors: false,
    liquidity: false,
    counterparty: false,
    runId: "",
    correlation: "sample",
    rho: "0.5",
    bookSource: "fixture",
    simulationId: "",
    snapshot: "",
    bookPositions: [],
  };
}

function whole(text: string, low: number, high: number): number | null {
  const value = Number(text);
  return Number.isInteger(value) && value >= low && value <= high
    ? value
    : null;
}

function limit(text: string): number | null | undefined {
  if (!text.trim()) return null;
  const value = Number(text) / 100;
  return Number.isFinite(value) && value > 0 && value <= 10 ? value : undefined;
}

/** The lowest ρ every pair of `assets` assets can share: −1 / (n − 1). */
export function lowestCorrelation(assets: number): number {
  return assets > 1 ? -1 / (assets - 1) : -1;
}

/**
 * The request body, or the errors that keep it from being sent. `assets`, the
 * portfolio's number of positions, bounds the correlation override from below.
 */
export function reportBody(
  form: ReportForm,
  portfolioId: string,
  scenarioId: string,
  assets?: number,
): { body: ReportCreate | null; errors: Record<string, string> } {
  const errors: Record<string, string> = {};
  const levels = [
    ...new Set(
      form.confidence
        .split(/[\s,]+/)
        .filter(Boolean)
        .map(Number),
    ),
  ].sort((a, b) => a - b);
  if (
    !levels.length ||
    levels.length > 5 ||
    levels.some((alpha) => !(alpha >= 0.8 && alpha <= 0.999))
  )
    errors.confidence =
      "One to five levels from 0.8 to 0.999, e.g. 0.95, 0.99.";
  const horizon = whole(form.horizon, 1, 252);
  if (horizon === null) errors.horizon = "Whole periods from 1 to 252.";
  if (!form.methods.length) errors.methods = "Choose at least one method.";
  const simulations = whole(form.simulations, 100, 20_000);
  if (simulations === null) errors.simulations = "From 100 to 20,000 paths.";
  const seed = whole(form.seed, 0, 2 ** 32 - 1);
  if (seed === null) errors.seed = "A whole number from 0 to 4,294,967,295.";
  const loss = limit(form.limitLoss);
  if (loss === undefined) errors.limitLoss = "A percentage of NAV above 0.";
  const drawdown = limit(form.limitDrawdown);
  if (drawdown === undefined)
    errors.limitDrawdown = "A percentage of NAV above 0.";
  let rho: number | null = null;
  if (form.correlation === "override") {
    rho = form.rho.trim() === "" ? Number.NaN : Number(form.rho);
    const lowest = lowestCorrelation(assets ?? 0);
    if (!CORRELATED_MODELS.includes(form.model))
      errors.rho =
        "The bootstrap models resample whole rows and keep the sample correlation: choose normal or Student t to override it.";
    else if (!(rho >= -1 && rho <= 1))
      errors.rho = "A correlation from −1 to 1.";
    else if (assets && rho < lowest - 1e-12)
      errors.rho = `${assets} assets need ρ ≥ ${String(Number(lowest.toFixed(4))).replace("-", "−")} (−1 / (n − 1)).`;
  }
  const simulated = form.liquidity && form.bookSource === "simulation";
  let snapshot: number | null = null;
  if (simulated) {
    if (!form.simulationId) errors.simulationId = "Choose a stored simulation.";
    if (!form.bookPositions.length)
      errors.bookPositions =
        "Choose the positions the simulated book describes.";
    if (form.snapshot.trim()) {
      snapshot = whole(form.snapshot, 0, 1_000_000);
      if (snapshot === null)
        errors.snapshot =
          "A stored snapshot index (0 or more), or blank for the last.";
    }
  }
  if (Object.keys(errors).length) return { body: null, errors };
  const config: ReportCreate["config"] = {
    confidence: levels,
    horizon_days: horizon!,
    methods: METHODS.filter((method) => form.methods.includes(method)),
    monte_carlo: {
      model: form.model,
      simulations: simulations!,
      ...(rho !== null ? { correlation: rho } : {}),
    },
    limits: { loss: loss ?? null, drawdown: drawdown ?? null },
    seed: seed!,
  };
  if (form.factors) config.factors = {};
  if (form.liquidity)
    config.liquidity = simulated
      ? {
          fixture: true,
          simulation: {
            simulation_id: form.simulationId,
            positions: [...form.bookPositions],
            ...(snapshot !== null ? { snapshot } : {}),
          },
        }
      : { fixture: true };
  if (form.counterparty) config.counterparty = { fixture: true };
  const body: ReportCreate = { portfolio_id: portfolioId, config };
  if (scenarioId) body.scenario_id = scenarioId;
  if (form.runId) body.run_id = form.runId;
  return { body, errors };
}
