import { describe, expect, it } from "vitest";

import {
  LAYOUT_VERSION,
  SPLIT_MAX,
  SPLIT_MIN,
  clampSplit,
  emptyLayout,
  isDefault,
  moved,
  orderedIds,
  parseLayout,
} from "./layoutStore";

describe("parseLayout", () => {
  it("keeps what this version writes", () => {
    const stored = {
      v: LAYOUT_VERSION,
      splits: { editor: 0.5 },
      collapsed: { counts: true },
      order: { overview: ["pages", "counts"] },
    };
    expect(parseLayout(JSON.stringify(stored))).toEqual(stored);
  });

  it("drops what it does not understand, so a corrupt entry cannot break a page", () => {
    expect(parseLayout(null)).toEqual(emptyLayout());
    expect(parseLayout("{not json")).toEqual(emptyLayout());
    expect(parseLayout("[1,2]")).toEqual(emptyLayout());
    // Another version's layout is not read at all.
    expect(parseLayout(JSON.stringify({ v: 99, splits: { a: 0.5 } }))).toEqual(
      emptyLayout(),
    );
    const mixed = parseLayout(
      JSON.stringify({
        v: LAYOUT_VERSION,
        splits: { tiny: 0.01, huge: 7, text: "0.5", nan: null },
        collapsed: { yes: true, no: false, odd: "true" },
        order: { good: ["a", "b", "a"], bad: ["a", 3], notList: "a" },
      }),
    );
    expect(mixed.splits).toEqual({ tiny: SPLIT_MIN, huge: SPLIT_MAX });
    expect(mixed.collapsed).toEqual({ yes: true });
    expect(mixed.order).toEqual({ good: ["a", "b"] });
  });
});

describe("panel order", () => {
  it("keeps the saved order of the panels shown now and appends new ones", () => {
    expect(
      orderedIds(["pages", "gone", "counts"], ["counts", "recent", "pages"]),
    ).toEqual(["pages", "counts", "recent"]);
    expect(orderedIds(undefined, ["a", "b"])).toEqual(["a", "b"]);
  });

  it("moves a panel one place and stops at either end", () => {
    expect(moved(["a", "b", "c"], "c", -1)).toEqual(["a", "c", "b"]);
    expect(moved(["a", "b", "c"], "a", -1)).toEqual(["a", "b", "c"]);
    expect(moved(["a", "b", "c"], "c", 1)).toEqual(["a", "b", "c"]);
    expect(moved(["a", "b"], "missing", 1)).toEqual(["a", "b"]);
  });
});

describe("splits", () => {
  it("clamps a share to its bounds", () => {
    expect(clampSplit(0.5)).toBe(0.5);
    expect(clampSplit(0)).toBe(SPLIT_MIN);
    expect(clampSplit(1)).toBe(SPLIT_MAX);
    expect(clampSplit(0.95, 0.3, 0.9)).toBe(0.9);
  });

  it("calls an untouched layout the default", () => {
    expect(isDefault(emptyLayout())).toBe(true);
    expect(isDefault({ ...emptyLayout(), splits: { a: 0.4 } })).toBe(false);
  });
});
