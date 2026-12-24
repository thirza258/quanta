import {
  parseIds,
  prepareLinks,
  slotKey,
  STATUS_TEXT,
} from "@/features/labs/model/grading";
import type { SubmissionSlot } from "@/features/labs/model/types";
import { describe, expect, it } from "vitest";

const slots: SubmissionSlot[] = [
  { source: "simulation", role: "tuning", text: "Tuning runs.", min: 1 },
  { source: "simulation", role: "reported", text: "Reported runs.", min: 2 },
  { source: "risk_report", text: "The report.", min: 1 },
];

describe("challenge grading links", () => {
  it("splits ids on spaces, commas and lines, once each", () => {
    expect(parseIds(" a1, b2\nb2 ;c3 ")).toEqual(["a1", "b2", "c3"]);
    expect(parseIds("   ")).toEqual([]);
  });

  it("gives each link its slot's source and role, and names short slots", () => {
    const typed = {
      [slotKey(slots[0])]: "t1",
      [slotKey(slots[1])]: "r1",
      [slotKey(slots[2])]: "rep",
    };
    const { links, short } = prepareLinks(slots, typed);
    expect(links).toEqual([
      { source: "simulation", id: "t1", role: "tuning" },
      { source: "simulation", id: "r1", role: "reported" },
      { source: "risk_report", id: "rep" },
    ]);
    expect(short).toEqual(["Reported runs."]);
  });

  it("words every status, so none is told by colour alone", () => {
    expect(Object.keys(STATUS_TEXT).sort()).toEqual([
      "fail",
      "missing",
      "pass",
      "self",
    ]);
  });
});
