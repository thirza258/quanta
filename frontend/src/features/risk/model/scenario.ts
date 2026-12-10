// The stress-scenario builder. Shocks are edited in the units a reader thinks
// in (a −25 % equity move, +150 bp on rates) and sent in the API's units
// (−0.25, 150). The bounds are the API's (backend/quanta/domain/risk/scenarios.py,
// docs/RISK_LAB.md "Shocks and units"), checked here so a mistake is named next
// to its field instead of coming back as a 422.
import type {
  Constraints,
  Dependency,
  ScenarioCreate,
  ScenarioTemplate,
  Shocks,
} from "./types";

export type Bound = {
  key: string;
  label: string;
  /** What the input field is in. */
  unit: "%" | "bp" | "×" | "ρ" | "days";
  /** Input value × scale = API value⁻¹: "%" fields hold 100 × the fraction. */
  scale: number;
  min: number;
  max: number;
  /** The minimum itself is refused (gt rather than ge). */
  open?: boolean;
  integer?: boolean;
  help: string;
};

export const SHOCKS: Bound[] = [
  {
    key: "equity_market",
    label: "Equity market",
    unit: "%",
    scale: 100,
    min: -1,
    max: 5,
    help: "Relative return of the equity market, through each position's beta.",
  },
  {
    key: "interest_rates_bps",
    label: "Interest rates",
    unit: "bp",
    scale: 1,
    min: -1000,
    max: 2000,
    help: "Parallel shift, through duration and convexity.",
  },
  {
    key: "credit_spreads_bps",
    label: "Credit spreads",
    unit: "bp",
    scale: 1,
    min: -1000,
    max: 5000,
    help: "Parallel change, through spread duration (first order).",
  },
  {
    key: "commodity",
    label: "Commodities",
    unit: "%",
    scale: 100,
    min: -1,
    max: 5,
    help: "Relative return, through each position's commodity beta.",
  },
  {
    key: "volatility",
    label: "Volatility",
    unit: "×",
    scale: 1,
    min: 0,
    max: 10,
    open: true,
    help: "Multiplies every volatility. Moves no price: it feeds the stressed VaR.",
  },
  {
    key: "correlation",
    label: "Correlation",
    unit: "ρ",
    scale: 1,
    min: -1,
    max: 1,
    help: "One correlation for every pair of assets, in the stressed VaR only.",
  },
  {
    key: "market_liquidity",
    label: "Market liquidity",
    unit: "%",
    scale: 100,
    min: -1,
    max: 1,
    help: "Relative change of volume, applied in a report's liquidity section.",
  },
];

export const CONSTRAINTS: Bound[] = [
  {
    key: "max_participation_rate",
    label: "Max participation",
    unit: "%",
    scale: 100,
    min: 0,
    max: 1,
    open: true,
    help: "Share of average daily volume sold per day.",
  },
  {
    key: "liquidation_horizon_days",
    label: "Liquidation horizon",
    unit: "days",
    scale: 1,
    min: 1,
    max: 250,
    integer: true,
    help: "Positions that need longer are listed with what remains unsold.",
  },
  {
    key: "spread_multiplier",
    label: "Spread multiplier",
    unit: "×",
    scale: 1,
    min: 0,
    max: 50,
    open: true,
    help: "Multiplies relative spreads, mean and volatility.",
  },
  {
    key: "adv_multiplier",
    label: "Volume multiplier",
    unit: "×",
    scale: 1,
    min: 0,
    max: 10,
    open: true,
    help: "Multiplies average daily volume. Not with a market liquidity shock.",
  },
];

const FX_BOUND: Bound = {
  key: "fx",
  label: "Currency",
  unit: "%",
  scale: 100,
  min: -1,
  max: 5,
  open: true,
  help: "Change of the currency's value in the base currency.",
};

export const USER_SOURCE = "User-defined hypothetical scenario";

export type ScenarioForm = {
  name: string;
  shocks: Record<string, string>;
  fx: { currency: string; change: string }[];
  constraints: Record<string, string>;
  dependencies: Dependency[];
  source: string;
  methodology: string;
  limitations: string[];
};

/** Up to 12 significant digits, so 0.1 × 100 shows as "10", not "10.000000000000002". */
function shown(value: number, scale: number): string {
  return String(Number((value * scale).toPrecision(12)));
}

export function scenarioForm(template: ScenarioTemplate | null): ScenarioForm {
  const scenario = template?.scenario;
  const shocks: Record<string, string> = {};
  const constraints: Record<string, string> = {};
  for (const bound of SHOCKS) {
    const value = scenario?.shocks[bound.key as keyof Shocks];
    shocks[bound.key] =
      typeof value === "number" ? shown(value, bound.scale) : "";
  }
  for (const bound of CONSTRAINTS) {
    const value = scenario?.constraints?.[bound.key as keyof Constraints];
    constraints[bound.key] =
      typeof value === "number" ? shown(value, bound.scale) : "";
  }
  return {
    name: scenario?.name ?? "",
    shocks,
    fx: Object.entries(scenario?.shocks.fx ?? {}).map(([currency, change]) => ({
      currency,
      change: shown(change, FX_BOUND.scale),
    })),
    constraints,
    dependencies: scenario?.dependencies ?? [],
    source: scenario?.source ?? USER_SOURCE,
    methodology: scenario?.methodology ?? "",
    limitations: scenario?.limitations ?? [],
  };
}

function edge(value: number, bound: Bound): string {
  const text = shown(value, bound.scale).replace(/^-/, "−");
  return bound.unit === "%"
    ? `${text}%`
    : `${text}${bound.unit === "days" ? "" : ` ${bound.unit}`}`;
}

/** The API value of one field, or the reason it is refused. */
function read(text: string, bound: Bound): { value?: number; error?: string } {
  if (text.trim() === "") return {};
  const shownValue = Number(text);
  if (!Number.isFinite(shownValue)) return { error: "Enter a number." };
  if (bound.integer && !Number.isInteger(shownValue))
    return { error: "Enter a whole number of days." };
  const value = Number((shownValue / bound.scale).toPrecision(12));
  const tooLow = bound.open ? value <= bound.min : value < bound.min;
  if (tooLow || value > bound.max) {
    const low = bound.open
      ? `above ${edge(bound.min, bound)}`
      : `from ${edge(bound.min, bound)}`;
    return { error: `Must be ${low} to ${edge(bound.max, bound)}.` };
  }
  return { value };
}

/** The scenario body, or the errors keyed by field ("shocks" when there is none). */
export function scenarioBody(form: ScenarioForm): {
  body: ScenarioCreate | null;
  errors: Record<string, string>;
} {
  const errors: Record<string, string> = {};
  const shocks: Shocks = {};
  const constraints: Constraints = {};
  if (!form.name.trim()) errors.name = "Name the scenario.";
  for (const bound of SHOCKS) {
    const { value, error } = read(form.shocks[bound.key] ?? "", bound);
    if (error) errors[bound.key] = error;
    else if (value !== undefined)
      (shocks as Record<string, number>)[bound.key] = value;
  }
  const fx: Record<string, number> = {};
  form.fx.forEach((row, index) => {
    const currency = row.currency.trim().toUpperCase();
    if (!currency && !row.change.trim()) return;
    if (!/^[A-Z]{3}$/.test(currency)) {
      errors[`fx.${index}`] = "Use a three-letter currency code.";
      return;
    }
    const { value, error } = read(row.change, FX_BOUND);
    if (error) errors[`fx.${index}`] = error;
    else if (value === undefined) errors[`fx.${index}`] = "Enter the change.";
    else fx[currency] = value;
  });
  if (Object.keys(fx).length) shocks.fx = fx;
  for (const bound of CONSTRAINTS) {
    const { value, error } = read(form.constraints[bound.key] ?? "", bound);
    if (error) errors[bound.key] = error;
    else if (value !== undefined)
      (constraints as Record<string, number>)[bound.key] = value;
  }
  if (
    shocks.market_liquidity !== undefined &&
    constraints.adv_multiplier !== undefined
  )
    errors.adv_multiplier =
      "Give a market liquidity shock or a volume multiplier, not both: each sets the volume multiplier.";
  if (!Object.keys(shocks).length)
    errors.shocks = "A scenario needs at least one shock.";
  if (Object.keys(errors).length) return { body: null, errors };
  // A stated dependency must name shocks the scenario still has.
  const named = new Set(Object.keys(shocks));
  return {
    body: {
      name: form.name.trim(),
      kind: "hypothetical",
      shocks,
      constraints: Object.keys(constraints).length ? constraints : null,
      dependencies: form.dependencies.filter(
        (link) => named.has(link.shock) && named.has(link.depends_on),
      ),
      source: form.source.trim() || USER_SOURCE,
      methodology: form.methodology,
      limitations: form.limitations,
    },
    errors,
  };
}
