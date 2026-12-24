import { hasBlocks } from "@/features/learning/model/markdown";
import { describe, expect, it } from "vitest";

describe("hasBlocks", () => {
  it("keeps a one-paragraph prompt inline", () => {
    expect(
      hasBlocks("Compute the hedge ratio for $\\rho = 0.3$ and explain it."),
    ).toBe(false);
    expect(hasBlocks("A line\nwith a soft break")).toBe(false);
  });
  it("renders paragraphs, lists and code fences as blocks", () => {
    expect(hasBlocks("First paragraph.\n\nSecond paragraph.")).toBe(true);
    expect(hasBlocks("Rubric:\n1. Data\n2. Method")).toBe(true);
    expect(hasBlocks("Steps:\n- one\n- two")).toBe(true);
    expect(hasBlocks("Run:\n```python\nprint(1)\n```")).toBe(true);
  });
});
