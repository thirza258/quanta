// Formatting for risk figures (docs/RISK_LAB.md, "Conventions"). Results are
// fractions of NAV; VaR and ES are positive when they are losses and are never
// clipped at zero, so a negative VaR is a gain at that quantile and says so.
// A missing figure is an em dash, never a zero.

const MINUS = "−";

function finite(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/** A fraction as a percentage: 0.0109 is "1.09%"; negatives use a true minus. */
export function pct(value: number | null | undefined, digits = 2): string {
  if (!finite(value)) return "—";
  const text = `${Math.abs(value * 100).toFixed(digits)}%`;
  return value < 0 && Number(text.slice(0, -1)) !== 0
    ? `${MINUS}${text}`
    : text;
}

/** A return or a P&L share, always signed: "+1.23%", "−17.45%". */
export function signedPct(
  value: number | null | undefined,
  digits = 2,
): string {
  if (!finite(value)) return "—";
  const text = pct(value, digits);
  return value > 0 && Number(text.slice(0, -1)) !== 0 ? `+${text}` : text;
}

export type VarDisplay = {
  text: string;
  kind: "loss" | "gain" | "none";
  /** Spells the sign convention out, for a tooltip or a screen reader. */
  title: string;
};

/** VaR or ES as a fraction of NAV, read with the lab's sign convention. */
export function varDisplay(
  value: number | null | undefined,
  digits = 2,
): VarDisplay {
  if (!finite(value)) return { text: "—", kind: "none", title: "Not computed" };
  const magnitude = pct(Math.abs(value), digits);
  if (value < 0)
    return {
      text: pct(value, digits),
      kind: "gain",
      title: `Negative: the quantile outcome is a gain of ${magnitude} of NAV, not a loss`,
    };
  return {
    text: pct(value, digits),
    kind: "loss",
    title: `Positive is a loss: a loss of ${magnitude} of NAV`,
  };
}

/** An amount in the base currency, whole units. */
export function amount(
  value: number | null | undefined,
  currency = "USD",
): string {
  if (!finite(value)) return "—";
  let text: string;
  try {
    text = new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(value);
  } catch {
    text = `${Math.round(value).toLocaleString("en-US")} ${currency}`;
  }
  return text.replace(/^-/, MINUS);
}

/** A plain number with fixed decimals. */
export function num(value: number | null | undefined, digits = 2): string {
  if (!finite(value)) return "—";
  return value.toFixed(digits).replace(/^-/, MINUS);
}

/** A whole count with thousands separators. */
export function count(value: number | null | undefined): string {
  if (!finite(value)) return "—";
  return value.toLocaleString("en-US", { maximumFractionDigits: 2 });
}

/** A confidence level as a percentage: 0.95 is "95%", 0.975 is "97.5%". */
export function level(confidence: number): string {
  return `${Number((confidence * 100).toFixed(2))}%`;
}

export const METHOD_LABELS: Record<string, string> = {
  historical: "Historical",
  parametric: "Parametric (normal)",
  cornish_fisher: "Cornish–Fisher",
  student_t: "Student t",
  monte_carlo: "Monte Carlo",
};

/** "2026-12-10T10:13:25Z" as "2026-12-10 10:13 UTC". */
export function instant(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return `${date.toISOString().slice(0, 16).replace("T", " ")} UTC`;
}

export function shortId(id: string | null | undefined): string {
  return id ? id.slice(0, 8) : "—";
}
