// Simulated time and prices. Time is milliseconds from the session's start and
// is never shown as a date, so a simulated session cannot read as history.

const pad = (value: number, width = 2) => String(value).padStart(width, "0");

/** 61 500 ms is "01:01", or "01:01.500" with milliseconds; an hour adds "h:". */
export function simTime(ms: number, withMs = false): string {
  const whole = Math.max(0, Math.floor(ms));
  const hours = Math.floor(whole / 3_600_000);
  const minutes = Math.floor((whole % 3_600_000) / 60_000);
  const seconds = Math.floor((whole % 60_000) / 1000);
  const base = hours
    ? `${hours}:${pad(minutes)}:${pad(seconds)}`
    : `${pad(minutes)}:${pad(seconds)}`;
  return withMs ? `${base}.${pad(whole % 1000, 3)}` : base;
}

/** The decimals a price scale implies: 100 gives 2. */
export function scaleDigits(scale: number): number {
  return Math.max(0, Math.round(Math.log10(Math.max(1, scale))));
}

/** An integer price in currency units: 9998 at scale 100 is "99.98". */
export function priceText(
  price: number | null | undefined,
  scale: number,
): string {
  if (price === null || price === undefined || !Number.isFinite(price))
    return "—";
  const digits = scaleDigits(scale);
  const value = price / scale;
  // A mid can fall between ticks: keep one more decimal rather than round it.
  const text = value.toFixed(digits);
  return Number(text) === value ? text : value.toFixed(digits + 1);
}

export function bps(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value))
    return "—";
  return `${value.toFixed(digits).replace(/^-/, "−")} bp`;
}

export function share(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value))
    return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

export function whole(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value))
    return "—";
  return value
    .toLocaleString("en-US", { maximumFractionDigits: 2 })
    .replace(/^-/, "−");
}

export const PHASE_LABELS: Record<string, string> = {
  pre_open: "Pre-open call",
  continuous: "Continuous",
  auction: "Auction",
  halted: "Halted",
  closing_auction: "Closing call",
  closed: "Closed",
};

export const KIND_LABELS: Record<string, string> = {
  symmetric_maker: "Symmetric maker",
  avellaneda_stoikov: "Avellaneda–Stoikov maker",
  twap: "TWAP",
  vwap: "VWAP",
  pov: "POV",
  implementation_shortfall: "Implementation shortfall",
  momentum: "Momentum",
  mean_reversion: "Mean reversion",
  retail: "Retail flow",
  signal: "Signal schedule (external or model)",
  user: "Your orders (scripted)",
};
