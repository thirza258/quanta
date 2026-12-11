import { describe, expect, it } from "vitest";
import {
  type QualityCatalog,
  type QualityConfig,
  draftFrom,
  histogramBars,
  parseHolidays,
  toConfig,
  validateDraft,
} from "./qualityConfig";

const catalog: QualityCatalog = {
  rules: [
    {
      id: "missing_values",
      label: "Missing values",
      description: "",
      version: 1,
      default: true,
      defaults: { max_fraction: 0 },
      bounds: { max_fraction: { min: 0, max: 1e9, integer: false } },
      ordered: [],
      uses_calendar: false,
      compares_versions: false,
    },
    {
      id: "outliers",
      label: "Outliers",
      description: "",
      version: 1,
      default: false,
      defaults: {
        z_warn: 5,
        z_fail: 10,
        min_observations: 20,
        check_volume: true,
      },
      bounds: {
        z_warn: { min: 0.5, max: 1000, integer: false },
        z_fail: { min: 0.5, max: 1000, integer: false },
        min_observations: { min: 5, max: 100000, integer: true },
      },
      ordered: [["z_warn", "z_fail"]],
      uses_calendar: false,
      compares_versions: false,
    },
  ],
  calendars: {},
  default_config: {
    rules: [
      {
        id: "missing_values",
        enabled: true,
        severity: "error",
        params: { max_fraction: 0 },
      },
    ],
  },
};

describe("quality rule editor model", () => {
  it("lists every catalog rule and marks the configured ones included", () => {
    const draft = draftFrom(catalog.default_config, catalog);
    expect(draft.rules.map((r) => [r.id, r.included])).toEqual([
      ["missing_values", true],
      ["outliers", false],
    ]);
    // An opt-in rule not yet configured starts as a warning with its defaults.
    const outliers = draft.rules[1];
    expect(outliers.severity).toBe("warn");
    expect(outliers.params).toEqual({
      z_warn: "5",
      z_fail: "10",
      min_observations: "20",
      check_volume: true,
    });
    expect(draft.calendar).toBeNull();
  });

  it("round-trips a saved configuration to the same body", () => {
    const saved: QualityConfig = {
      rules: [
        {
          id: "missing_values",
          enabled: true,
          severity: "error" as const,
          params: { max_fraction: 0 },
        },
        {
          id: "outliers",
          enabled: false,
          severity: "warn" as const,
          params: {
            z_warn: 4,
            z_fail: 8,
            min_observations: 30,
            check_volume: false,
          },
        },
      ],
    };
    const draft = draftFrom(saved, catalog);
    expect(validateDraft(draft, catalog)).toEqual({});
    expect(toConfig(draft, catalog)).toEqual(saved);
  });

  it("refuses text, fractions where whole numbers go, values out of bounds and unordered pairs", () => {
    const draft = draftFrom(catalog.default_config, catalog);
    draft.rules[1].included = true;
    draft.rules[1].params.z_warn = "12";
    draft.rules[1].params.min_observations = "7.5";
    draft.rules[0].params.max_fraction = "abc";
    expect(validateDraft(draft, catalog)).toEqual({
      "missing_values.max_fraction": "Enter a number.",
      "outliers.min_observations": "Enter a whole number.",
      "outliers.z_warn": "May not exceed z_fail.",
    });
    draft.rules[1].params.z_warn = "0.1";
    expect(validateDraft(draft, catalog)["outliers.z_warn"]).toBe(
      "Between 0.5 and 1000.",
    );
  });

  it("needs at least one rule and checks the calendar", () => {
    const draft = draftFrom(catalog.default_config, catalog);
    draft.rules[0].included = false;
    draft.calendar = {
      name: "XNYS",
      weekend: [5, 6],
      holidays: ["2024-12-25", "Christmas"],
      timezone: "America/New_York",
      open: "9:30",
      close: "16:00",
    };
    expect(validateDraft(draft, catalog)).toEqual({
      rules: "Include at least one rule.",
      "calendar.open": "Use HH:MM.",
      "calendar.holidays": "Not a date: Christmas",
    });
  });

  it("sends the calendar only when one is set", () => {
    const draft = draftFrom(catalog.default_config, catalog);
    expect("calendar" in toConfig(draft, catalog)).toBe(false);
    draft.calendar = {
      name: " XNYS ",
      weekend: [5, 6],
      holidays: ["2024-12-25", " "],
      timezone: "America/New_York",
      open: "09:30",
      close: "16:00",
    };
    expect(toConfig(draft, catalog).calendar).toEqual({
      name: "XNYS",
      weekend: [5, 6],
      holidays: ["2024-12-25"],
      timezone: "America/New_York",
      open: "09:30",
      close: "16:00",
    });
  });

  it("parses holidays from lines or commas", () => {
    expect(parseHolidays("2024-01-01\n2024-07-04, 2024-12-25\n")).toEqual([
      "2024-01-01",
      "2024-07-04",
      "2024-12-25",
    ]);
  });

  it("scales histogram bars to the tallest share", () => {
    const bars = histogramBars({
      edges: [0, 1, 2],
      reference: [0.25, 0.75],
      recent: [0.5, 0.5],
    });
    expect(bars).toEqual([
      { label: "0.0000 to 1.0000", reference: 1 / 3, recent: 2 / 3 },
      { label: "1.0000 to 2.0000", reference: 1, recent: 2 / 3 },
    ]);
    expect(
      histogramBars({ edges: [0, 1], reference: [0], recent: [0] })[0]
        .reference,
    ).toBe(0);
    // The PSI's quantile buckets carry inner bounds only: open at both ends.
    expect(
      histogramBars({
        edges: [10, 20],
        reference: [0.3, 0.4, 0.3],
        recent: [0.2, 0.5, 0.3],
      }).map((b) => b.label),
    ).toEqual(["up to 10.0000", "10.0000 to 20.0000", "above 20.0000"]);
  });
});
