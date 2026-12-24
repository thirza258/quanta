import {
  academicTracks,
  careerPaths,
  pathProgress,
  standing,
} from "@/features/learning/model/academic";
import { tracks } from "@/features/learning/model/catalog";
import { describe, expect, it } from "vitest";

const byId = new Map(tracks.map((course) => [course.id, course]));

describe("academic tracks and career paths", () => {
  it("give every course one of seven tracks", () => {
    expect(academicTracks.map((t) => t.number)).toEqual([1, 2, 3, 4, 5, 6, 7]);
    const listed = academicTracks.flatMap((t) => t.courses).sort();
    expect(listed).toEqual(tracks.map((course) => course.id).sort());
    for (const course of tracks) expect(course.academic_track).toBeTruthy();
  });

  it("open a course only once its prerequisites are done", () => {
    const econometrics = byId.get("econometrics")!;
    expect(standing(econometrics, () => false)).toBe("locked");
    expect(
      standing(econometrics, (id) => id === "statistical-foundations"),
    ).toBe("available");
    expect(standing(econometrics, () => true)).toBe("complete");
  });

  it("point each path at its first open course and count what is done", () => {
    const path = careerPaths.find((p) => p.id === "quant-researcher")!;
    const fresh = pathProgress(path, byId, () => false);
    expect(fresh.complete).toBe(0);
    expect(fresh.next?.course.id).toBe("trading-fundamentals");
    const started = pathProgress(
      path,
      byId,
      (id) => id === "trading-fundamentals",
    );
    expect(started.complete).toBe(1);
    expect(started.next?.course.id).toBe("statistical-foundations");
    expect(started.steps.at(-1)?.goal).toBe(true);
  });
});
