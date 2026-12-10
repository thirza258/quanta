import { describe, expect, it } from "vitest";
import React from "react";
import ReactDOMServer from "react-dom/server";
import { DiffTable } from "@/features/data/components/DiffTable";
import {
  diffRow,
  diffRows,
  diffSummary,
  fieldSummary,
  formatValue,
  isIdentical,
  pager,
  sourceVerdict,
} from "./diff";
import type { Diff } from "./types";

const bar = (close: number, volume = 1000) => ({
  open: close,
  high: close + 1,
  low: close - 1,
  close,
  volume,
});

function makeDiff(overrides: Partial<Diff> = {}): Diff {
  return {
    synthetic: false,
    label: "User-supplied",
    origin: "user_supplied",
    dataset_id: "d",
    against_dataset_id: null,
    base: {
      dataset_id: "d",
      number: 1,
      version_id: "v1",
      sha256: "a".repeat(64),
      created_at: "2024-01-01T00:00:00+00:00",
      source: "upload",
      source_ids: ["upload:sha256:aaa"],
      source_sha256: "aaa",
    },
    target: {
      dataset_id: "d",
      number: 2,
      version_id: "v2",
      sha256: "b".repeat(64),
      created_at: "2024-01-02T00:00:00+00:00",
      source: "upload",
      source_ids: ["upload:sha256:bbb"],
      source_sha256: "bbb",
    },
    summary: { added: 1, removed: 1, changed: 1, unchanged: 3 },
    fields: { close: 1, volume: 1 },
    securities: { added: ["CCC"], removed: [], changed: ["AAA", "BBB"] },
    source: {
      modified: true,
      content_modified: true,
      base_sha256: "aaa",
      target_sha256: "bbb",
    },
    total: 3,
    offset: 0,
    limit: 100,
    change: null,
    security_id: null,
    changes: [
      {
        security_id: "AAA",
        time: "2024-01-03",
        change: "changed",
        fields: ["close", "volume"],
        before: bar(10, 1000),
        after: bar(10.5, 1200),
      },
      {
        security_id: "BBB",
        time: "2024-01-02",
        change: "removed",
        fields: [],
        before: bar(20),
        after: null,
      },
      {
        security_id: "CCC",
        time: "2024-01-02",
        change: "added",
        fields: [],
        before: null,
        after: bar(30),
      },
    ],
    ...overrides,
  };
}

describe("diff rows", () => {
  it("marks only the fields that changed, with before and after", () => {
    const row = diffRow(makeDiff().changes[0]);
    expect(row.label).toBe("Changed");
    expect(row.tone).toBe("warning");
    expect(row.cells.filter((c) => c.changed).map((c) => c.field)).toEqual([
      "close",
      "volume",
    ]);
    const close = row.cells.find((c) => c.field === "close")!;
    expect([close.before, close.after]).toEqual(["10.0000", "10.5000"]);
    const volume = row.cells.find((c) => c.field === "volume")!;
    expect([volume.before, volume.after]).toEqual(["1,000", "1,200"]);
    expect(row.cells.find((c) => c.field === "open")!.changed).toBe(false);
  });

  it("gives added and removed rows one side and no changed cell", () => {
    const [, removed, added] = diffRows(makeDiff());
    expect(removed.symbol).toBe("−");
    expect(removed.cells.every((c) => c.after === "" && !c.changed)).toBe(true);
    expect(added.tone).toBe("positive");
    expect(added.cells.every((c) => c.before === "" && c.after !== "")).toBe(
      true,
    );
  });

  it("formats values without inventing zeros", () => {
    expect(formatValue("close", null)).toBe("—");
    expect(formatValue("volume", 1234.5)).toBe("1234.5000");
    expect(formatValue("open", 1)).toBe("1.0000");
  });

  it("summarises the comparison", () => {
    const diff = makeDiff();
    expect(diffSummary(diff)).toBe(
      "1 added · 1 removed · 1 changed · 3 unchanged",
    );
    expect(fieldSummary(diff)).toBe("close (1), volume (1)");
    expect(fieldSummary({ fields: {} })).toBe("No value changed");
    expect(isIdentical(diff)).toBe(false);
    expect(
      isIdentical({
        summary: { added: 0, removed: 0, changed: 0, unchanged: 9 },
      }),
    ).toBe(true);
  });

  it("says whether the source data was modified", () => {
    expect(sourceVerdict(makeDiff())).toContain("source data was modified");
    expect(
      sourceVerdict({
        source: {
          ...makeDiff().source,
          modified: false,
          content_modified: false,
        },
      }),
    ).toBe("Same source and same content.");
    expect(
      sourceVerdict({
        source: { ...makeDiff().source, content_modified: false },
      }),
    ).toContain("identical");
  });

  it("pages through the changes", () => {
    expect(
      pager({ offset: 0, limit: 2, total: 5, changes: [{}, {}] as never }),
    ).toEqual({
      from: 1,
      to: 2,
      total: 5,
      previous: null,
      next: 2,
    });
    expect(
      pager({ offset: 4, limit: 2, total: 5, changes: [{}] as never }),
    ).toMatchObject({
      from: 5,
      to: 5,
      previous: 2,
      next: null,
    });
    expect(pager({ offset: 0, limit: 2, total: 0, changes: [] })).toMatchObject(
      {
        from: 0,
        to: 0,
        next: null,
      },
    );
  });
});

describe("DiffTable", () => {
  it("renders each change with its kind in words and the old value struck through", () => {
    const html = ReactDOMServer.renderToStaticMarkup(
      React.createElement(DiffTable, { diff: makeDiff() }),
    );
    expect(html).toContain("Changed");
    expect(html).toContain("Removed");
    expect(html).toContain("Added");
    expect(html).toContain('<span class="was">10.0000</span>10.5000');
    expect(html).toContain('class="num changed"');
    expect(html).toContain('<tr class="removed">');
    expect(html).toContain("version 1 and version 2");
  });

  it("says when nothing differs", () => {
    const html = ReactDOMServer.renderToStaticMarkup(
      React.createElement(DiffTable, { diff: makeDiff({ changes: [] }) }),
    );
    expect(html).toContain("No record differs");
  });
});
