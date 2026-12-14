// Indicator overlays for the candle chart. Each value at bar i uses bars 0..i
// only, so an overlay never shows what was not yet known at that bar's close.
// Prices are in ticks, like the bars; the chart scales them.
import type { Bar } from "@/features/marketsim/model/orders";
import type { Trade } from "@/features/marketsim/model/types";

export type Overlay = "sma" | "ema" | "bollinger" | "vwap";

export const OVERLAY_LABELS: Record<Overlay, string> = {
  sma: "SMA",
  ema: "EMA",
  bollinger: "Bollinger bands",
  vwap: "Session VWAP",
};

/** Simple moving average of the last `n` values; null until `n` are known. */
export function sma(values: number[], n: number): (number | null)[] {
  const out: (number | null)[] = [];
  let sum = 0;
  values.forEach((value, i) => {
    sum += value;
    if (i >= n) sum -= values[i - n];
    out.push(i >= n - 1 ? sum / n : null);
  });
  return out;
}

/** Exponential moving average with alpha = 2 / (n + 1), seeded with the SMA of
 * the first `n` values; null before that. */
export function ema(values: number[], n: number): (number | null)[] {
  const alpha = 2 / (n + 1);
  const out: (number | null)[] = [];
  let previous: number | null = null;
  values.forEach((value, i) => {
    if (i < n - 1) {
      out.push(null);
      return;
    }
    if (previous === null) {
      previous = values.slice(0, n).reduce((a, b) => a + b, 0) / n;
    } else {
      previous = alpha * value + (1 - alpha) * previous;
    }
    out.push(previous);
  });
  return out;
}

/** Bollinger bands: the `n`-bar SMA plus and minus `k` population standard
 * deviations of the same `n` values; null until `n` are known. */
export function bollinger(
  values: number[],
  n: number,
  k = 2,
): {
  middle: (number | null)[];
  upper: (number | null)[];
  lower: (number | null)[];
} {
  const middle = sma(values, n);
  const upper: (number | null)[] = [];
  const lower: (number | null)[] = [];
  middle.forEach((mean, i) => {
    if (mean === null) {
      upper.push(null);
      lower.push(null);
      return;
    }
    const window = values.slice(i - n + 1, i + 1);
    const variance = window.reduce((s, v) => s + (v - mean) ** 2, 0) / n;
    const sd = Math.sqrt(variance);
    upper.push(mean + k * sd);
    lower.push(mean - k * sd);
  });
  return { middle, upper, lower };
}

/** The session's volume-weighted average trade price up to each bar's end, from
 * the tape itself (not from bar closes). */
export function sessionVwap(
  tape: Trade[],
  bars: Bar[],
  intervalMs: number,
): (number | null)[] {
  const width = Math.max(1, Math.floor(intervalMs));
  let notional = 0;
  let quantity = 0;
  let next = 0;
  return bars.map((bar) => {
    const end = bar.time + width;
    while (next < tape.length && tape[next].time_ms < end) {
      notional += tape[next].price * tape[next].quantity;
      quantity += tape[next].quantity;
      next += 1;
    }
    return quantity > 0 ? notional / quantity : null;
  });
}

export type OverlayLine = {
  key: string;
  name: string;
  values: (number | null)[];
  color: string;
  dashed?: boolean;
};

/** The lines to draw for the chosen overlays over `bars`. */
export function overlayLines(
  chosen: Overlay[],
  bars: Bar[],
  tape: Trade[],
  intervalMs: number,
  period: number,
): OverlayLine[] {
  const closes = bars.map((bar) => bar.close);
  const lines: OverlayLine[] = [];
  if (chosen.includes("sma")) {
    lines.push({
      key: "sma",
      name: `SMA ${period}`,
      values: sma(closes, period),
      color: "var(--ms-series-7)",
    });
  }
  if (chosen.includes("ema")) {
    lines.push({
      key: "ema",
      name: `EMA ${period}`,
      values: ema(closes, period),
      color: "var(--ms-series-4)",
    });
  }
  if (chosen.includes("bollinger")) {
    const bands = bollinger(closes, period);
    lines.push(
      {
        key: "bb_upper",
        name: `Upper band (${period}, 2σ)`,
        values: bands.upper,
        color: "var(--ms-series-5)",
        dashed: true,
      },
      {
        key: "bb_lower",
        name: `Lower band (${period}, 2σ)`,
        values: bands.lower,
        color: "var(--ms-series-5)",
        dashed: true,
      },
    );
  }
  if (chosen.includes("vwap")) {
    lines.push({
      key: "vwap",
      name: "Session VWAP",
      values: sessionVwap(tape, bars, intervalMs),
      color: "var(--ms-series-1)",
    });
  }
  return lines;
}
