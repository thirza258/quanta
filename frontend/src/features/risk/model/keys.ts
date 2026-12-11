// The flat keys of a report's headline figures and of a comparison's rows,
// e.g. "historical.var.0.95". The confidence level contains a dot, so keys are
// matched by pattern, never split on ".".
import {
  amount,
  count,
  METHOD_LABELS,
  num,
  pct,
  signedPct,
  varDisplay,
} from "./format";

export type KeyKind =
  | "loss"
  | "amount"
  | "fraction"
  | "probability"
  | "ratio"
  | "leverage"
  | "days"
  | "signed"
  | "number";

export type KeyInfo = { label: string; kind: KeyKind; group: string };

const METHODS = "historical|parametric|cornish_fisher|student_t|monte_carlo";
const ALPHA = "(0\\.\\d+|1(?:\\.0+)?)";

const level = (alpha: string) => `${Number((Number(alpha) * 100).toFixed(2))}%`;

const NAMED: Record<string, KeyInfo> = {
  "monte_carlo.loss_probability": {
    label: "Monte Carlo loss probability",
    kind: "probability",
    group: "Monte Carlo",
  },
  "monte_carlo.drawdown.mean": {
    label: "Monte Carlo mean max drawdown",
    kind: "fraction",
    group: "Monte Carlo",
  },
  "performance.volatility": {
    label: "Volatility (annualized)",
    kind: "fraction",
    group: "Performance",
  },
  "performance.max_drawdown": {
    label: "Maximum drawdown",
    kind: "fraction",
    group: "Performance",
  },
  "performance.sharpe": {
    label: "Sharpe ratio",
    kind: "ratio",
    group: "Performance",
  },
  "performance.sortino": {
    label: "Sortino ratio",
    kind: "ratio",
    group: "Performance",
  },
  "performance.expected_return": {
    label: "Expected return (annualized)",
    kind: "signed",
    group: "Performance",
  },
  "exposure.nav": { label: "NAV", kind: "amount", group: "Exposure" },
  "exposure.gross": {
    label: "Gross exposure",
    kind: "amount",
    group: "Exposure",
  },
  "exposure.net": { label: "Net exposure", kind: "amount", group: "Exposure" },
  "exposure.leverage": {
    label: "Leverage",
    kind: "leverage",
    group: "Exposure",
  },
  "scenario.pnl": { label: "Scenario P&L", kind: "amount", group: "Scenario" },
  "scenario.return_on_nav": {
    label: "Scenario return on NAV",
    kind: "signed",
    group: "Scenario",
  },
  "factors.systematic_share": {
    label: "Systematic share of variance",
    kind: "fraction",
    group: "Factors",
  },
  "factors.annualized_volatility": {
    label: "Factor-model volatility (annualized)",
    kind: "fraction",
    group: "Factors",
  },
  "factors.r_squared": { label: "R²", kind: "ratio", group: "Factors" },
  "liquidity.expected_cost": {
    label: "Expected liquidation cost",
    kind: "amount",
    group: "Liquidity",
  },
  "liquidity.spread_cost": {
    label: "Spread cost (COL)",
    kind: "amount",
    group: "Liquidity",
  },
  "liquidity.max_days_to_liquidate": {
    label: "Longest time to liquidate",
    kind: "days",
    group: "Liquidity",
  },
  "counterparty.current_exposure": {
    label: "Current exposure",
    kind: "amount",
    group: "Counterparty",
  },
  "counterparty.epe": { label: "EPE", kind: "amount", group: "Counterparty" },
  "counterparty.cva": {
    label: "CVA (simplified)",
    kind: "amount",
    group: "Counterparty",
  },
  "counterparty.cva_wrong_way": {
    label: "CVA, wrong-way scenario",
    kind: "amount",
    group: "Counterparty",
  },
  "counterparty.fva": {
    label: "FVA (simplified)",
    kind: "amount",
    group: "Counterparty",
  },
};

const PATTERNS: [RegExp, (m: RegExpMatchArray) => KeyInfo][] = [
  [
    new RegExp(`^(${METHODS})\\.(var|es)(_amount)?\\.${ALPHA}$`),
    (m) => ({
      label: `${METHOD_LABELS[m[1]]} ${m[2] === "var" ? "VaR" : "ES"} ${level(m[4])}${m[3] ? " (amount)" : ""}`,
      kind: m[3] ? "amount" : "loss",
      group: "VaR and ES",
    }),
  ],
  [
    new RegExp(`^liquidity\\.lvar_amount\\.(${METHODS})\\.${ALPHA}$`),
    (m) => ({
      label: `LVaR ${METHOD_LABELS[m[1]].replace(" (normal)", "")} ${level(m[2])} (amount)`,
      kind: "amount",
      group: "Liquidity",
    }),
  ],
  [
    new RegExp(`^liquidity\\.adjusted_loss\\.${ALPHA}$`),
    (m) => ({
      label: `Liquidation-adjusted loss ${level(m[1])} (amount)`,
      kind: "amount",
      group: "Liquidity",
    }),
  ],
];

export function describeKey(key: string): KeyInfo {
  if (NAMED[key]) return NAMED[key];
  for (const [pattern, describe] of PATTERNS) {
    const match = key.match(pattern);
    if (match) return describe(match);
  }
  return { label: key, kind: "number", group: "Other" };
}

export function formatKind(
  kind: KeyKind,
  value: number | null | undefined,
  currency: string,
): string {
  switch (kind) {
    case "loss":
      return varDisplay(value).text;
    case "amount":
      return amount(value, currency);
    case "fraction":
    case "probability":
      return pct(value);
    case "signed":
      return signedPct(value);
    case "ratio":
      return num(value);
    case "leverage":
      return value === null || value === undefined ? "—" : `${num(value)}×`;
    case "days":
      return value === null || value === undefined ? "—" : `${num(value, 1)} d`;
    default:
      return count(value);
  }
}

export function formatKeyValue(
  key: string,
  value: number | null | undefined,
  currency: string,
): string {
  return formatKind(describeKey(key).kind, value, currency);
}
