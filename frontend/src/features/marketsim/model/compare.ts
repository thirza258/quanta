/**
 * Two stored simulations side by side (labs PRD §5.2E: compare continuous trading
 * with auction-based price discovery). Both are simulated; the comparison reads
 * their stored analytics and configurations and computes nothing new.
 */
import { bps, priceText, whole } from "@/features/marketsim/model/format";
import type { Analytics, SimConfig } from "@/features/marketsim/model/types";

export type Row = { label: string; a: string; b: string; differs: boolean };

const AUCTION_LABELS: Record<string, string> = {
  opening: "Opening call",
  closing: "Closing call",
  auction: "Scheduled call",
  volatility: "Volatility interruption",
  reopening: "Reopening call",
};

/** The market figures of each run, one row per figure. */
export function marketRows(
  a: Analytics,
  b: Analytics,
  scaleA: number,
  scaleB: number,
): Row[] {
  const rows: Row[] = [];
  const add = (label: string, x: string, y: string) =>
    rows.push({ label, a: x, b: y, differs: x !== y });
  const ma = a.market;
  const mb = b.market;
  add("Trades", whole(ma.trades), whole(mb.trades));
  add("Volume", whole(ma.volume), whole(mb.volume));
  const venues = [
    ...new Set([
      ...Object.keys(ma.volume_by_venue),
      ...Object.keys(mb.volume_by_venue),
    ]),
  ].sort();
  for (const venue of venues) {
    const share = (m: Analytics["market"]) =>
      m.volume
        ? `${whole(m.volume_by_venue[venue] ?? 0)} (${(((m.volume_by_venue[venue] ?? 0) / m.volume) * 100).toFixed(1)}%)`
        : "—";
    add(`Volume: ${venue}`, share(ma), share(mb));
  }
  add("VWAP", priceText(ma.vwap, scaleA), priceText(mb.vwap, scaleB));
  add("High", priceText(ma.high, scaleA), priceText(mb.high, scaleB));
  add("Low", priceText(ma.low, scaleA), priceText(mb.low, scaleB));
  add(
    "Average quoted spread",
    bps(ma.average_quoted_spread_bps),
    bps(mb.average_quoted_spread_bps),
  );
  add(
    "Session volatility",
    ma.session_volatility === null ? "—" : ma.session_volatility.toFixed(4),
    mb.session_volatility === null ? "—" : mb.session_volatility.toFixed(4),
  );
  add(
    "Interruptions",
    whole(ma.interruptions.length),
    whole(mb.interruptions.length),
  );
  return rows;
}

/** Each call auction, matched by kind and order of occurrence. */
export function auctionRows(
  a: Analytics,
  b: Analytics,
  scaleA: number,
  scaleB: number,
): Row[] {
  const key = (list: Analytics["market"]["auctions"]) => {
    const seen: Record<string, number> = {};
    return list.map((x) => {
      seen[x.kind] = (seen[x.kind] ?? 0) + 1;
      return { id: `${x.kind}#${seen[x.kind]}`, auction: x };
    });
  };
  const ka = key(a.market.auctions);
  const kb = key(b.market.auctions);
  const ids = [...new Set([...ka.map((x) => x.id), ...kb.map((x) => x.id)])];
  const text = (
    x: Analytics["market"]["auctions"][number] | undefined,
    scale: number,
  ) =>
    x
      ? `${x.price === null ? "no cross" : priceText(x.price, scale)} · ${whole(x.volume)} · ${x.rule || "—"}`
      : "—";
  return ids.map((id) => {
    const x = ka.find((k) => k.id === id)?.auction;
    const y = kb.find((k) => k.id === id)?.auction;
    const [kind, n] = id.split("#");
    const label = `${AUCTION_LABELS[kind] ?? kind}${Number(n) > 1 ? ` ${n}` : ""}: price · volume · rule`;
    const ta = text(x, scaleA);
    const tb = text(y, scaleB);
    return { label, a: ta, b: tb, differs: ta !== tb };
  });
}

/** Every leaf of a configuration by its path, e.g. "session.pre_open_s". */
export function flatten(value: unknown, prefix = ""): Record<string, string> {
  if (value === null || typeof value !== "object")
    return { [prefix]: JSON.stringify(value) };
  const out: Record<string, string> = {};
  const entries = Array.isArray(value)
    ? value.map((v, i) => [String(i), v] as const)
    : Object.entries(value as Record<string, unknown>);
  if (entries.length === 0)
    return { [prefix]: Array.isArray(value) ? "[]" : "{}" };
  for (const [k, v] of entries)
    Object.assign(out, flatten(v, prefix ? `${prefix}.${k}` : k));
  return out;
}

/** The configuration settings that differ, by path, in path order. */
export function differences(a: SimConfig, b: SimConfig): Row[] {
  const fa = flatten(a);
  const fb = flatten(b);
  return [...new Set([...Object.keys(fa), ...Object.keys(fb)])]
    .sort()
    .filter((k) => fa[k] !== fb[k])
    .map((k) => ({
      label: k,
      a: fa[k] ?? "—",
      b: fb[k] ?? "—",
      differs: true,
    }));
}
