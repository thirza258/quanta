import { afterEach, describe, expect, it, vi } from "vitest";
import { emptyWorkspace, normalize } from "@/features/workspace/model/state";
import { read, storageKey } from "@/features/workspace/model/storage";
import {
  checkedCriteria,
  checklistProgress,
  clearCriteria,
  toggleCriterion,
} from "./checklist";

const criteria = [
  { id: "labelled", text: "The dataset is labelled synthetic." },
  { id: "dropped", text: "One duplicate is dropped." },
  { id: "clean", text: "The quality run passes." },
];

/** A Map behind the Storage methods the workspace calls. */
function memoryStorage() {
  const items = new Map<string, string>();
  return {
    getItem: (key: string) => items.get(key) ?? null,
    setItem: (key: string, value: string) => void items.set(key, value),
    removeItem: (key: string) => void items.delete(key),
    clear: () => items.clear(),
  };
}

afterEach(() => vi.unstubAllGlobals());

describe("the evaluation checklist", () => {
  it("ticks and unticks a criterion of one exercise only", () => {
    const start = emptyWorkspace();
    const one = toggleCriterion(start, "data-duplicates", "dropped");
    expect(checkedCriteria(one, "data-duplicates")).toEqual(["dropped"]);
    expect(checkedCriteria(one, "sim-twap")).toEqual([]);
    // The state is replaced, never edited in place.
    expect(checkedCriteria(start, "data-duplicates")).toEqual([]);

    const two = toggleCriterion(one, "data-duplicates", "clean");
    expect(checkedCriteria(two, "data-duplicates")).toEqual([
      "dropped",
      "clean",
    ]);
    const back = toggleCriterion(two, "data-duplicates", "dropped");
    expect(checkedCriteria(back, "data-duplicates")).toEqual(["clean"]);
    // An exercise with nothing ticked leaves no entry behind.
    const none = toggleCriterion(back, "data-duplicates", "clean");
    expect(none.exerciseChecks).toEqual({});
  });

  it("clears one exercise, and changes nothing when there is nothing to clear", () => {
    let state = toggleCriterion(emptyWorkspace(), "a", "x");
    state = toggleCriterion(state, "b", "y");
    const cleared = clearCriteria(state, "a");
    expect(cleared.exerciseChecks).toEqual({ b: ["y"] });
    // The same object, so the workspace's update() saves nothing.
    expect(clearCriteria(cleared, "a")).toBe(cleared);
  });

  it("counts only the criteria the exercise still has", () => {
    expect(checklistProgress(criteria, ["clean", "gone"])).toEqual({
      done: 1,
      total: 3,
    });
    expect(checklistProgress(criteria, [])).toEqual({ done: 0, total: 3 });
  });
});

describe("persistence", () => {
  it("survives the round trip through the workspace's normalisation", () => {
    const state = toggleCriterion(emptyWorkspace(), "sim-twap", "filled");
    const again = normalize(JSON.parse(JSON.stringify(state)));
    expect(checkedCriteria(again, "sim-twap")).toEqual(["filled"]);
  });

  it("is read back from this device's storage, as other learner state is", () => {
    vi.stubGlobal("localStorage", memoryStorage());
    const state = toggleCriterion(
      emptyWorkspace(),
      "risk-monte-carlo",
      "seeded",
    );
    localStorage.setItem(storageKey(), JSON.stringify(state));
    expect(checkedCriteria(read(), "risk-monte-carlo")).toEqual(["seeded"]);
    // An account keeps its own copy.
    expect(checkedCriteria(read("user-1"), "risk-monte-carlo")).toEqual([]);
  });

  it("starts empty for a workspace saved before the checklist existed", () => {
    const old = { ...emptyWorkspace() } as Partial<
      ReturnType<typeof emptyWorkspace>
    >;
    delete old.exerciseChecks;
    expect(normalize(old).exerciseChecks).toEqual({});
  });

  it("drops anything that is not a list of criterion ids", () => {
    const raw = {
      ...emptyWorkspace(),
      exerciseChecks: {
        good: ["a", "b", "a"],
        mixed: ["a", 3, null, "c"],
        empty: [],
        object: { a: true },
        text: "a",
      },
    } as unknown as Parameters<typeof normalize>[0];
    expect(normalize(raw).exerciseChecks).toEqual({
      good: ["a", "b"],
      mixed: ["a", "c"],
    });
    for (const value of [null, "x", 3, ["a"]])
      expect(
        normalize({
          exerciseChecks: value,
        } as unknown as Parameters<typeof normalize>[0]).exerciseChecks,
      ).toEqual({});
  });
});
