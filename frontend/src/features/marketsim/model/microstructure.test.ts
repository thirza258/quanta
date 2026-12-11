import { describe, expect, it } from "vitest";
import {
  bucketLabel,
  fittedLine,
  horizonKey,
  imbalanceRows,
  marketSpread,
  markoutAt,
  markoutRows,
  ofiSeries,
  pickHorizon,
  roleOf,
} from "./microstructure";
import type {
  AdverseSelection,
  Horizon,
  MarkoutHorizon,
  Microstructure,
  SpreadSide,
} from "./types";

const HORIZONS: Horizon[] = [
  { unit: "events", horizon: 1, label: "1 event" },
  { unit: "events", horizon: 5, label: "5 events" },
  { unit: "ms", horizon: 1000, label: "1 s" },
  { unit: "ms", horizon: 5000, label: "5 s" },
];

const NONE: SpreadSide = {
  quantity: 0,
  effective_bps: null,
  realized_bps: null,
  impact_bps: null,
  adverse_share: null,
};

function side(quantity: number, effective: number, impact: number): SpreadSide {
  return {
    quantity,
    effective_bps: effective,
    realized_bps: effective - impact,
    impact_bps: impact,
    adverse_share: impact / effective,
  };
}

function marks(
  h: Horizon,
  extra: Partial<MarkoutHorizon> = {},
): MarkoutHorizon {
  return {
    ...h,
    fills: 2,
    quantity: 200,
    dropped: 0,
    markout: 150,
    markout_bps: 1.5,
    provided: side(200, 2, 0.5),
    took: NONE,
    ...extra,
  };
}

function block(
  provided: number,
  took: number,
  extra: Partial<AdverseSelection> = {},
): AdverseSelection {
  return {
    available: true,
    source: "book_log",
    fills: provided || took ? 2 : 0,
    quantity: provided + took,
    provided_quantity: provided,
    took_quantity: took,
    no_mid_fills: 0,
    auction_fills: 0,
    auction_quantity: 0,
    horizons: HORIZONS.map((h) => marks(h)),
    ...extra,
  };
}

function micro(extra: Partial<Microstructure> = {}): Microstructure {
  const columns = [
    "start_ms",
    "end_ms",
    "ofi",
    "depth",
    "normalized_ofi",
    "mid_change_ticks",
    "events",
  ];
  return {
    simulated: true,
    available: true,
    source: "book_log",
    unit: "events",
    note: "Measured per book event.",
    tick_size: 1,
    bar_ms: 1000,
    horizons: HORIZONS,
    ofi: {
      columns,
      rows: [
        [1000, 2000, 40, 80, 0.5, null, 3],
        [2000, 3000, -60, 60, -1, -0.5, 2],
        [3000, 4000, 120, null, null, 1.5, 4],
      ],
      excluded_bars: 1,
      regression: { n: 2, slope: 0.01, intercept: 0.1, r2: 1, slope_se: 0 },
      normalized_regression: {
        n: 1,
        slope: null,
        intercept: null,
        r2: null,
        slope_se: null,
      },
      stylized_slope: 0.5,
    },
    imbalance: {
      edges: [-1, -0.6, -0.2, 0.2, 0.6, 1],
      unit: "events",
      horizons: [
        {
          horizon: 1,
          unit: "events",
          samples: 4,
          rows: [
            [-1, -0.6, 0],
            [-0.6, -0.2, 1],
            [-0.2, 0.2, 2],
            [0.2, 0.6, 1],
            [0.6, 1, 0],
          ].map(([low, high, count]) => ({
            low,
            high,
            count,
            mean_change_ticks: count ? 0.25 : null,
            up: count ? 1 : 0,
            down: 0,
            unchanged: count ? count - 1 : 0,
            hit_rate: count ? 0.5 : null,
          })),
        },
      ],
    },
    spreads: HORIZONS.map((h) => ({ ...h, trades: 9, ...side(900, 2, 0.6) })),
    excluded: {
      auction_fills: 3,
      no_mid_fills: 0,
      outside_continuous_fills: 1,
    },
    ...extra,
  };
}

describe("horizons", () => {
  it("keys a horizon by unit and length and prefers 5 s", () => {
    expect(horizonKey(HORIZONS[1])).toBe("events:5");
    expect(pickHorizon(HORIZONS)).toBe("ms:5000");
    expect(pickHorizon(HORIZONS, "events:1")).toBe("events:1");
    // A market-model-1 report has only time horizons; an absent one falls back.
    expect(pickHorizon(HORIZONS.slice(2), "events:5")).toBe("ms:5000");
    expect(pickHorizon([HORIZONS[0]])).toBe("events:1");
    expect(pickHorizon([])).toBe("");
  });
});

describe("the OFI series", () => {
  it("reads the bars by column name, at the bar's end", () => {
    expect(ofiSeries(micro())).toEqual([
      { time: 2000, ofi: 40, change: null, normalized: 0.5 },
      { time: 3000, ofi: -60, change: -0.5, normalized: -1 },
      { time: 4000, ofi: 120, change: 1.5, normalized: null },
    ]);
    expect(ofiSeries(micro(), 2).map((p) => p.time)).toEqual([2000, 4000]);
  });

  it("draws the fitted line across the observed range, or nothing", () => {
    const line = fittedLine(
      { n: 2, slope: 0.01, intercept: 0.1, r2: 1, slope_se: 0 },
      [40, -60, 120],
    );
    expect(line.map((p) => p.x)).toEqual([-60, 120]);
    expect(line[0].y).toBeCloseTo(-0.5);
    expect(line[1].y).toBeCloseTo(1.3);
    expect(
      fittedLine(
        { n: 1, slope: null, intercept: null, r2: null, slope_se: null },
        [1, 2],
      ),
    ).toEqual([]);
    expect(
      fittedLine({ n: 3, slope: 1, intercept: 0, r2: 1, slope_se: 0 }, []),
    ).toEqual([]);
  });
});

describe("the imbalance table", () => {
  it("labels half-open buckets and shares of the samples", () => {
    const table = imbalanceRows(micro(), 1)!;
    expect(table.samples).toBe(4);
    expect(table.rows.map((r) => r.label)).toEqual([
      "−1.0 ≤ ρ < −0.6",
      "−0.6 ≤ ρ < −0.2",
      "−0.2 ≤ ρ < 0.2",
      "0.2 ≤ ρ < 0.6",
      "0.6 ≤ ρ ≤ 1.0",
    ]);
    expect(table.rows.map((r) => r.share)).toEqual([0, 0.25, 0.5, 0.25, 0]);
    expect(imbalanceRows(micro(), 30)).toBeNull();
    expect(bucketLabel(0.2, 0.6, false)).toBe("0.2 ≤ ρ < 0.6");
  });
});

describe("mark-outs by participant", () => {
  const participants = [
    {
      agent: 0,
      name: "maker",
      kind: "symmetric_maker",
      adverse_selection: block(200, 0),
    },
    {
      agent: 1,
      name: "idle",
      kind: "momentum",
      adverse_selection: block(0, 0),
    },
    {
      agent: 2,
      name: "You",
      kind: "user",
      adverse_selection: block(100, 100, {
        horizons: HORIZONS.map((h) =>
          marks(h, { took: side(100, 3, 1), markout_bps: -0.4 }),
        ),
      }),
    },
    { agent: 3, name: "old", kind: "twap", adverse_selection: null },
  ];

  it("lists participants that traded, with the chosen horizon", () => {
    const rows = markoutRows(participants, "events:5");
    expect(rows.map((r) => r.name)).toEqual(["maker", "You"]);
    expect(rows[0].horizon.label).toBe("5 events");
    expect(rows[0].role).toBe("provides");
    expect(rows[1].role).toBe("both");
    expect(rows[1].horizon.markout_bps).toBe(-0.4);
    expect(rows[1].horizon.took.adverse_share).toBeCloseTo(1 / 3);
    // A horizon the report does not have gives no row.
    expect(markoutRows(participants, "events:30")).toEqual([]);
  });

  it("reads one participant's mark-out for the summary tables", () => {
    expect(markoutAt(block(200, 0), "ms:5000")?.markout_bps).toBe(1.5);
    expect(markoutAt(block(200, 0), "events:30")).toBeNull();
    expect(markoutAt(null, "ms:5000")).toBeNull();
    expect(markoutAt(undefined, "ms:5000")).toBeNull();
  });

  it("names a participant's role from its quantities", () => {
    expect(roleOf(block(0, 50))).toBe("takes");
    expect(roleOf(block(0, 0))).toBe("none");
  });

  it("finds the market-wide decomposition for a horizon", () => {
    const row = marketSpread(micro(), "ms:1000")!;
    expect(row.trades).toBe(9);
    expect(row.effective_bps).toBe(2);
    expect(row.realized_bps! + row.impact_bps!).toBeCloseTo(row.effective_bps!);
    expect(marketSpread(micro(), "ms:30000")).toBeNull();
  });
});
