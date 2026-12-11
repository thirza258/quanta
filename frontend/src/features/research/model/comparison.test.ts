import {
  categoryNotes,
  formatCell,
  noteLabel,
  versionDifferences,
} from "@/features/research/model/comparison";
import type {
  Comparison,
  ComparisonItem,
} from "@/features/research/model/registry";
import { describe, expect, it } from "vitest";

const NO_SCORE =
  "Not applicable: the strategy emits long/cash signals (1 or 0), not a continuous score, so there is no ranking to measure.";
const NOT_RECORDED =
  "Not recorded: this run was stored before these measures existed. Start a new run of the experiment to measure them; a rerun repeats the original, so it adds none.";
const NOT_SIMULATED =
  "Not simulated: no market-simulator execution is linked to this run, and the research backtest fills every order at the next open with fixed costs.";

function item(
  overrides: Partial<{
    run: string;
    strategy: [string, number, string];
    dataset: [string, number, string];
  }> = {},
): ComparisonItem {
  const [name, version, sha] = overrides.strategy ?? ["Trend rule", 1, "a1"];
  const [label, dataVersion, versionId] = overrides.dataset ?? [
    "GBM · seed 42 · 3y",
    1,
    "d1",
  ];
  return {
    run_id: overrides.run ?? "r1",
    run_number: 1,
    kind: "run",
    rerun_of: null,
    finished_at: null,
    experiment: { id: "e1", number: 1, title: "One" },
    parent: null,
    strategy: { id: "s", name, version, sha256: sha },
    dataset: {
      key: "synthetic:gbm",
      version: dataVersion,
      version_id: versionId,
      label,
      sha256: null,
    },
    config_sha256: null,
    result_sha256: null,
    costs: { capital: 100000, commission_bps: 5, slippage_bps: 3 },
    validation: {} as ComparisonItem["validation"],
    parameters: {},
    study: null,
  };
}

describe("comparison cells", () => {
  it("formats bars, and shows a short label when a value has a reason", () => {
    expect(formatCell(12, "bars", undefined)).toEqual({
      text: "12 bars",
      note: null,
    });
    expect(formatCell(1, "bars", undefined).text).toBe("1 bar");
    expect(formatCell(0.5714, "percent", undefined).text).toBe("57.1%");
    expect(formatCell(null, "ratio", NO_SCORE)).toEqual({
      text: "n/a",
      note: NO_SCORE,
    });
    expect(formatCell(null, "bars", undefined)).toEqual({
      text: "—",
      note: null,
    });
  });

  it("names each kind of reason in a word or two", () => {
    expect(noteLabel(NO_SCORE)).toBe("n/a");
    expect(noteLabel(NOT_RECORDED)).toBe("not recorded");
    expect(noteLabel(NOT_SIMULATED)).toBe("not simulated");
    expect(
      noteLabel("Not measured: the linked simulation has no parent order."),
    ).toBe("not measured");
    expect(
      noteLabel(
        "Not recovered: still below its peak at the end of the window, 40 bars after it.",
      ),
    ).toBe("not recovered");
    expect(
      noteLabel("Undefined: the strategy was never long in this window."),
    ).toBe("undefined");
    expect(noteLabel("Something else.")).toBe("see note");
  });

  it("numbers each distinct reason of a table once, in reading order", () => {
    const category: Comparison["categories"][number] = {
      id: "ml",
      label: "Directional prediction (ML)",
      scoped: true,
      metrics: [
        {
          id: "accuracy",
          label: "Accuracy",
          unit: "percent",
          values: [{ full: null }, { full: 0.5 }],
          notes: [{ full: NOT_RECORDED, in_sample: NOT_RECORDED }, {}],
        },
        {
          id: "auc",
          label: "AUC",
          unit: "ratio",
          values: [{ full: null }, { full: null }],
          notes: [{ full: NOT_RECORDED }, { full: NO_SCORE }],
        },
      ],
    };
    const notes = categoryNotes(category);
    expect(notes.list).toEqual([NOT_RECORDED, NO_SCORE]);
    expect(notes.mark(NO_SCORE)).toBe(2);
    expect(notes.mark(undefined)).toBeNull();
    // A comparison from an older server has no notes at all.
    expect(
      categoryNotes({
        ...category,
        metrics: [{ ...category.metrics[0], notes: undefined }],
      }).list,
    ).toEqual([]);
  });
});

describe("version differences", () => {
  it("says when the compared runs differ in strategy or dataset version", () => {
    const found = versionDifferences([
      item({ run: "a" }),
      item({
        run: "b",
        strategy: ["Trend rule", 2, "b2"],
        dataset: ["GBM · seed 7 · 3y", 1, "d7"],
      }),
    ]);
    expect(found.strategy).toEqual({
      differs: true,
      values: ["Trend rule v1", "Trend rule v2"],
    });
    expect(found.dataset).toEqual({
      differs: true,
      values: ["GBM · seed 42 · 3y v1", "GBM · seed 7 · 3y v1"],
    });
    expect(found.summary).toEqual([
      "Strategy versions differ: Trend rule v1, Trend rule v2.",
      "Dataset versions differ: GBM · seed 42 · 3y v1, GBM · seed 7 · 3y v1.",
    ]);
  });

  it("tells same-labelled versions apart by their ids, and says when all match", () => {
    const same = versionDifferences([item({ run: "a" }), item({ run: "b" })]);
    expect(same.strategy.differs).toBe(false);
    expect(same.dataset.differs).toBe(false);
    expect(same.summary).toEqual([
      "Every run used the same strategy version and the same dataset version.",
    ]);
    // Same label and number, another version id: the data changed underneath.
    const moved = versionDifferences([
      item({ run: "a" }),
      item({ run: "b", dataset: ["GBM · seed 42 · 3y", 1, "d2"] }),
    ]);
    expect(moved.dataset.differs).toBe(true);
    // Same name and number, another source digest.
    const edited = versionDifferences([
      item({ run: "a" }),
      item({ run: "b", strategy: ["Trend rule", 1, "zz"] }),
    ]);
    expect(edited.strategy.differs).toBe(true);
  });
});
