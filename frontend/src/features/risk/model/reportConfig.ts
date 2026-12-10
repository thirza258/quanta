// The report composer. Its defaults are the API's (docs/RISK_LAB.md, "Reports").
// The server stores the configuration with every default applied, so a report
// composed with these defaults has the same configuration digest as one made
// through the API with an empty config, and the two compare as "same config".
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

export function reportBody(
  form: ReportForm,
  portfolioId: string,
  scenarioId: string,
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
  if (Object.keys(errors).length) return { body: null, errors };
  const config: ReportCreate["config"] = {
    confidence: levels,
    horizon_days: horizon!,
    methods: METHODS.filter((method) => form.methods.includes(method)),
    monte_carlo: { model: form.model, simulations: simulations! },
    limits: { loss: loss ?? null, drawdown: drawdown ?? null },
    seed: seed!,
  };
  if (form.factors) config.factors = {};
  if (form.liquidity) config.liquidity = { fixture: true };
  if (form.counterparty) config.counterparty = { fixture: true };
  const body: ReportCreate = { portfolio_id: portfolioId, config };
  if (scenarioId) body.scenario_id = scenarioId;
  return { body, errors };
}
