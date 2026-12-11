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
  ["garch", "GARCH(1,1), constant correlation"],
  ["dcc_garch", "GARCH(1,1), dynamic correlation (DCC)"],
  ["regime_switching", "Regime switching (two states)"],
  ["jump_diffusion", "Jump diffusion (Merton)"],
  ["gaussian_copula", "Gaussian copula, empirical marginals"],
  ["t_copula", "Student t copula, empirical marginals"],
] as const;

/**
 * The models fitted to the history (docs/RISK_LAB.md, "Fitted models"), with
 * the shortest history each accepts; the server refuses a shorter one (422).
 */
export const FITTED_MODELS: Record<string, number> = {
  garch: 250,
  dcc_garch: 250,
  regime_switching: 250,
  jump_diffusion: 250,
  gaussian_copula: 100,
  t_copula: 100,
};

/** The Monte Carlo models that draw from a covariance matrix, so ρ can apply. */
export const CORRELATED_MODELS = [
  "normal",
  "student_t",
  ...Object.keys(FITTED_MODELS),
];

/** The jump model's threshold k, in robust standard deviations. */
export const JUMP_THRESHOLD = { low: 2.5, high: 8, fallback: 4 };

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
  /** The jump model's threshold k; blank for the server's default (4). */
  jumpThreshold: string;
  /** A flat funding spread in basis points for the simplified FVA; blank for none. */
  fundingSpread: string;
  /** Commission in basis points of |MV| for liquidity costs; blank for none. */
  commission: string;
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
    jumpThreshold: "",
    fundingSpread: "",
    commission: "",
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
        "The bootstrap models resample whole rows and keep the sample correlation: choose normal or Student t, or a fitted model, to override it.";
    else if (!(rho >= -1 && rho <= 1))
      errors.rho = "A correlation from −1 to 1.";
    else if (assets && rho < lowest - 1e-12)
      errors.rho = `${assets} assets need ρ ≥ ${String(Number(lowest.toFixed(4))).replace("-", "−")} (−1 / (n − 1)).`;
  }
  let jumpThreshold: number | null = null;
  if (form.model === "jump_diffusion" && form.jumpThreshold.trim()) {
    jumpThreshold = Number(form.jumpThreshold);
    if (!(
      jumpThreshold >= JUMP_THRESHOLD.low &&
      jumpThreshold <= JUMP_THRESHOLD.high
    ))
      errors.jumpThreshold = `From ${JUMP_THRESHOLD.low} to ${JUMP_THRESHOLD.high} robust standard deviations, or blank for ${JUMP_THRESHOLD.fallback}.`;
  }
  let fundingSpread: number | null = null;
  if (form.counterparty && form.fundingSpread.trim()) {
    fundingSpread = Number(form.fundingSpread);
    if (!(fundingSpread >= 0 && fundingSpread <= 2000))
      errors.fundingSpread =
        "From 0 to 2,000 basis points, or blank for no FVA.";
  }
  let commission: number | null = null;
  if (form.liquidity && form.commission.trim()) {
    commission = Number(form.commission);
    if (!(commission >= 0 && commission <= 500))
      errors.commission = "From 0 to 500 basis points, or blank for none.";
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
      ...(jumpThreshold !== null ? { jump_threshold: jumpThreshold } : {}),
    },
    limits: { loss: loss ?? null, drawdown: drawdown ?? null },
    seed: seed!,
  };
  if (form.factors) config.factors = {};
  if (form.liquidity)
    config.liquidity = {
      fixture: true,
      ...(commission !== null ? { commission_bps: commission } : {}),
      ...(simulated
        ? {
            simulation: {
              simulation_id: form.simulationId,
              positions: [...form.bookPositions],
              ...(snapshot !== null ? { snapshot } : {}),
            },
          }
        : {}),
    };
  if (form.counterparty)
    config.counterparty =
      fundingSpread !== null
        ? { fixture: true, funding: { spread_bps: fundingSpread } }
        : { fixture: true };
  const body: ReportCreate = { portfolio_id: portfolioId, config };
  if (scenarioId) body.scenario_id = scenarioId;
  if (form.runId) body.run_id = form.runId;
  return { body, errors };
}
