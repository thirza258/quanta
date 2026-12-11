import { describe, expect, it } from "vitest";
import {
  editChanges,
  editSummary,
} from "@/features/research/model/editHistory";
import type { ExperimentEdit } from "@/features/research/model/registry";

const edit = (over: Partial<ExperimentEdit>): ExperimentEdit => ({
  number: 1,
  fields: ["conclusion"],
  before: { conclusion: "" },
  after: { conclusion: "The edge survives costs." },
  current_run_id: "run-1",
  created_at: "2026-12-11T08:00:00+00:00",
  ...over,
});

describe("edit history", () => {
  it("shows an empty value as empty and keeps text", () => {
    expect(editChanges(edit({}))).toEqual([
      {
        field: "conclusion",
        label: "Conclusion",
        before: "(empty)",
        after: "The edge survives costs.",
      },
    ]);
  });

  it("shortens digests and long text", () => {
    const long = "x".repeat(400);
    const [spec, text] = editChanges(
      edit({
        fields: ["spec_sha256", "limitations"],
        before: { spec_sha256: "a".repeat(64), limitations: "" },
        after: { spec_sha256: "b".repeat(64), limitations: long },
      }),
    );
    expect(spec.before).toBe("a".repeat(12));
    expect(spec.after).toBe("b".repeat(12));
    expect(text.after).toHaveLength(160);
    expect(text.after.endsWith("…")).toBe(true);
  });

  it("names the changed fields", () => {
    expect(editSummary(edit({}))).toBe("Conclusion");
    expect(editSummary(edit({ fields: ["title", "decision"] }))).toBe(
      "Title and Decision",
    );
    expect(
      editSummary(edit({ fields: ["title", "decision", "limitations"] })),
    ).toBe("Title, Decision and Limitations");
  });
});
