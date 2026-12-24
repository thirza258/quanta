import {
  CHOKEPOINTS,
  LANES,
  cumulative,
  nauticalMiles,
  pointAt,
} from "@/features/terminal/model/geo";
import {
  createWorld,
  curve,
  curveShape,
  laneLength,
  queueAt,
  say,
  step,
  type World,
} from "@/features/terminal/model/world";
import { describe, expect, it } from "vitest";

const run = (world: World, steps: number) => {
  for (let i = 0; i < steps; i += 1) step(world);
  return world;
};

describe("the simulated terminal world", () => {
  it("is the same world for the same seed and a different one for another", () => {
    const a = run(createWorld(7), 400);
    const b = run(createWorld(7), 400);
    expect(JSON.stringify(a)).toBe(JSON.stringify(b));
    const c = run(createWorld(8), 400);
    expect(c.instruments.CRUDE.last).not.toBe(a.instruments.CRUDE.last);
  });

  it("keeps every price positive and finite over three simulated weeks", () => {
    const world = run(createWorld(11), 3 * 7 * 96);
    for (const i of Object.values(world.instruments)) {
      expect(Number.isFinite(i.last)).toBe(true);
      expect(i.last).toBeGreaterThan(0);
      expect(i.history.length).toBeLessThanOrEqual(288);
    }
    expect(world.headlines.length).toBeGreaterThan(5);
    expect(world.chat.length).toBeGreaterThan(5);
  });

  it("backwardates the curve when inventories are low and puts it in contango when high", () => {
    const world = createWorld(3);
    world.inventory = 370;
    expect(curveShape(world)).toBe("backwardated");
    expect(curve(world)[11].price).toBeLessThan(curve(world)[0].price);
    world.inventory = 490;
    expect(curveShape(world)).toBe("in contango");
    expect(curve(world)[11].price).toBeGreaterThan(curve(world)[0].price);
  });

  it("queues tankers at a disrupted chokepoint and lifts the freight routed through it", () => {
    const calm = createWorld(5);
    const stressed = createWorld(5);
    // No random events in either run: only the disruption differs.
    calm.nextEvent = stressed.nextEvent = Number.MAX_SAFE_INTEGER;
    stressed.disruptions.push({
      chokepoint: "hormuz",
      severity: 0.95,
      until: Number.MAX_SAFE_INTEGER,
    });
    let peak = 0;
    for (let i = 0; i < 4 * 96; i += 1) {
      step(calm);
      step(stressed);
      peak = Math.max(peak, queueAt(stressed, "hormuz"));
      expect(queueAt(calm, "hormuz")).toBe(0);
    }
    expect(peak).toBeGreaterThan(1);
    expect(stressed.instruments.TD3.last).toBeGreaterThan(
      calm.instruments.TD3.last,
    );
    expect(stressed.instruments.CRUDE.last).toBeGreaterThan(
      calm.instruments.CRUDE.last,
    );
  });

  it("keeps every vessel on its lane", () => {
    const world = run(createWorld(9), 10 * 96);
    for (const vessel of world.vessels) {
      expect(vessel.distance).toBeGreaterThanOrEqual(0);
      expect(vessel.distance).toBeLessThanOrEqual(
        laneLength(vessel.lane) + 1e-9,
      );
    }
    expect(new Set(world.vessels.map((v) => v.name)).size).toBe(
      world.vessels.length,
    );
  });

  it("answers chat commands and keywords", () => {
    const world = createWorld(1);
    say(world, "/quote crude");
    expect(world.chat.at(-1)?.text).toMatch(/^CRUDE \d+\.\d{2} /);
    say(world, "/speed 16");
    expect(world.speed).toBe(16);
    say(world, "/speed 3");
    expect(world.speed).toBe(16);
    say(world, "/pause");
    expect(world.paused).toBe(true);
    say(world, "/nonsense");
    expect(world.chat.at(-1)?.text).toMatch(/Unknown command/);
    say(world, "what is freight doing?");
    expect(world.chat.at(-1)?.from).toBe("Budi · freight");
    say(world, "/clear");
    expect(world.chat).toEqual([]);
  });
});

describe("the terminal's geography", () => {
  it("measures great-circle distance in nautical miles", () => {
    // One degree of latitude is 60 nautical miles.
    expect(nauticalMiles([0, 0], [0, 1])).toBeCloseTo(60.04, 1);
  });

  it("puts every lane's chokepoints on the lane and interpolates along it", () => {
    for (const lane of LANES) {
      const marks = cumulative(lane.points);
      expect(pointAt(lane.points, marks, 0)).toEqual(lane.points[0]);
      expect(pointAt(lane.points, marks, marks.at(-1)!)).toEqual(
        lane.points.at(-1),
      );
      for (const id of lane.through) {
        const c = CHOKEPOINTS.find((x) => x.id === id)!;
        const nearest = Math.min(
          ...lane.points.map((p) => nauticalMiles(p, c.at)),
        );
        expect(nearest).toBeLessThan(60);
      }
    }
  });
});
