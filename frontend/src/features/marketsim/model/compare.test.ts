import {
  differences,
  flatten,
  marketRows,
  auctionRows,
} from "@/features/marketsim/model/compare";
import type { Analytics, SimConfig } from "@/features/marketsim/model/types";
import { describe, expect, it } from "vitest";

const analytics = (
  volume: number,
  auction: number,
  price: number | null,
): Analytics =>
  ({
    id: "x",
    simulated: true,
    label: "",
    market: {
      trades: 10,
      volume,
      volume_by_venue: { continuous: volume - auction, opening: auction },
      vwap: 10_000,
      high: 10_050,
      low: 9_950,
      continuous_trades: 8,
      average_quoted_spread: 2,
      average_quoted_spread_bps: 2,
      session_volatility: 0.01,
      auctions: [
        {
          kind: "opening",
          time_ms: 60_000,
          price,
          volume: auction,
          imbalance: 0,
          orders: 4,
          reference: 10_000,
          rule: "volume",
        },
      ],
      interruptions: [],
    },
    participants: [],
    execution: [],
    square_root_reference: { formula: "", assumptions: {}, curve: [] },
  }) as unknown as Analytics;

describe("comparing two simulations", () => {
  it("reports each venue's share of volume and flags what differs", () => {
    const rows = marketRows(
      analytics(1000, 200, 10_000),
      analytics(1000, 600, 10_010),
      100,
      100,
    );
    const opening = rows.find((r) => r.label === "Volume: opening")!;
    expect(opening.a).toBe("200 (20.0%)");
    expect(opening.b).toBe("600 (60.0%)");
    expect(opening.differs).toBe(true);
    expect(rows.find((r) => r.label === "Trades")!.differs).toBe(false);
  });

  it("matches auctions by kind and shows an auction that did not cross", () => {
    const [row] = auctionRows(
      analytics(1000, 200, 10_000),
      analytics(1000, 0, null),
      100,
      100,
    );
    expect(row.label).toMatch(/^Opening call/);
    expect(row.a).toBe("100.00 · 200 · volume");
    expect(row.b).toBe("no cross · 0 · volume");
  });

  it("lists only the configuration settings that differ", () => {
    const a = {
      seed: 1,
      session: { pre_open_s: 60, continuous_s: 900 },
      agents: [{ kind: "retail", name: "Flow" }],
    } as unknown as SimConfig;
    const b = {
      seed: 1,
      session: { pre_open_s: 300, continuous_s: 900 },
      agents: [
        { kind: "retail", name: "Flow" },
        { kind: "pov", name: "POV" },
      ],
    } as unknown as SimConfig;
    expect(flatten({ x: { y: [1, 2] } })).toEqual({
      "x.y.0": "1",
      "x.y.1": "2",
    });
    const diff = differences(a, b).map((r) => r.label);
    expect(diff).toEqual([
      "agents.1.kind",
      "agents.1.name",
      "session.pre_open_s",
    ]);
  });
});
