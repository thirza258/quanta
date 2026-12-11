// Order-flow imbalance, the imbalance table and mark-outs, shaped for the
// workspace panels. The server measures everything (docs/MARKET_SIMULATOR.md,
// "Order-flow imbalance and adverse selection"); this only selects and labels.
import { thin } from "./replay";
import type {
  AdverseSelection,
  Horizon,
  ImbalanceRow,
  MarkoutHorizon,
  Microstructure,
  Regression,
  SpreadSide,
} from "./types";

/** The horizon the panels open on: 5 s exists for every stored result. */
export const DEFAULT_HORIZON = "ms:5000";

export function horizonKey(h: Pick<Horizon, "unit" | "horizon">): string {
  return `${h.unit}:${h.horizon}`;
}

/** `wanted` when the report has it, else 5 s, else the first horizon. */
export function pickHorizon(
  horizons: Horizon[],
  wanted: string = DEFAULT_HORIZON,
): string {
  const keys = horizons.map(horizonKey);
  if (keys.includes(wanted)) return wanted;
  if (keys.includes(DEFAULT_HORIZON)) return DEFAULT_HORIZON;
  return keys[0] ?? "";
}

export type OfiPoint = {
  /** The bar's end, ms from the session start. */
  time: number;
  ofi: number;
  /** Mid change over the bar, in ticks; null when a mid is missing. */
  change: number | null;
  normalized: number | null;
};

/** One point per measured bar, read by column name, at most `max` of them. */
export function ofiSeries(micro: Microstructure, max = 600): OfiPoint[] {
  const at = (name: string) => micro.ofi.columns.indexOf(name);
  const [end, ofi, change, normalized] = [
    at("end_ms"),
    at("ofi"),
    at("mid_change_ticks"),
    at("normalized_ofi"),
  ];
  const points = micro.ofi.rows.map((row) => ({
    time: row[end] as number,
    ofi: row[ofi] as number,
    change: row[change],
    normalized: row[normalized],
  }));
  return thin(points, max);
}

/** The fitted line's ends over the observed x range; nothing without a slope. */
export function fittedLine(
  regression: Regression,
  xs: number[],
): { x: number; y: number }[] {
  if (regression.slope === null || regression.intercept === null || !xs.length)
    return [];
  const low = Math.min(...xs);
  const high = Math.max(...xs);
  const y = (x: number) => regression.intercept! + regression.slope! * x;
  return [
    { x: low, y: y(low) },
    { x: high, y: y(high) },
  ];
}

const one = (v: number) => v.toFixed(1).replace(/^-/, "−");

/** "−0.6 ≤ ρ < −0.2"; the last bucket is closed. */
export function bucketLabel(low: number, high: number, last: boolean): string {
  return `${one(low)} ≤ ρ ${last ? "≤" : "<"} ${one(high)}`;
}

export type BucketRow = ImbalanceRow & { label: string; share: number };

/** The imbalance table at one horizon, each bucket labelled with its share of
 * the samples; null when the report has no such horizon. */
export function imbalanceRows(
  micro: Microstructure,
  horizon: number,
): { samples: number; unit: string; rows: BucketRow[] } | null {
  const found = micro.imbalance.horizons.find((h) => h.horizon === horizon);
  if (!found) return null;
  return {
    samples: found.samples,
    unit: found.unit,
    rows: found.rows.map((row, i) => ({
      ...row,
      label: bucketLabel(row.low, row.high, i === found.rows.length - 1),
      share: found.samples ? row.count / found.samples : 0,
    })),
  };
}

export type Role = "provides" | "takes" | "both" | "none";

export function roleOf(block: AdverseSelection): Role {
  const provides = block.provided_quantity > 0;
  const takes = block.took_quantity > 0;
  if (provides && takes) return "both";
  if (provides) return "provides";
  return takes ? "takes" : "none";
}

export type MarkoutRow = {
  agent: number;
  name: string;
  kind: string;
  role: Role;
  block: AdverseSelection;
  horizon: MarkoutHorizon;
};

/** Every participant with continuous fills, at the chosen horizon, by agent. */
export function markoutRows(
  participants: {
    agent: number;
    name: string;
    kind: string;
    adverse_selection?: AdverseSelection | null;
  }[],
  key: string,
): MarkoutRow[] {
  const rows: MarkoutRow[] = [];
  for (const p of participants) {
    const block = p.adverse_selection;
    if (!block || !block.fills) continue;
    const horizon = block.horizons.find((h) => horizonKey(h) === key);
    if (!horizon) continue;
    rows.push({
      agent: p.agent,
      name: p.name,
      kind: p.kind,
      role: roleOf(block),
      block,
      horizon,
    });
  }
  return rows.sort((a, b) => a.agent - b.agent);
}

/** One participant's mark-out at a horizon, for the summary tables; null when
 * the report has no block (an older report) or no such horizon. */
export function markoutAt(
  block: AdverseSelection | null | undefined,
  key: string,
): MarkoutHorizon | null {
  return block?.horizons.find((h) => horizonKey(h) === key) ?? null;
}

/** The market-wide decomposition of every continuous trade at one horizon. */
export function marketSpread(
  micro: Microstructure,
  key: string,
): (Horizon & SpreadSide & { trades: number }) | null {
  return micro.spreads.find((s) => horizonKey(s) === key) ?? null;
}
