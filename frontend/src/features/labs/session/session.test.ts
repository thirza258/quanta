import { describe, expect, it } from "vitest";

import {
  MAX_PINS,
  isLabPath,
  neighbour,
  parsePins,
  shortcutFor,
  toggled,
  type KeyLike,
} from "./session";

const key = (value: string, extra: Partial<KeyLike> = {}): KeyLike => ({
  key: value,
  ctrlKey: false,
  metaKey: false,
  altKey: false,
  defaultPrevented: false,
  ...extra,
});
const free = { editing: false, dialogOpen: false };

describe("lab paths", () => {
  it("covers the labs and nothing else", () => {
    for (const path of [
      "/data-lab",
      "/data-lab/explorer",
      "/risk/summary",
      "/workbench",
      "/simulator/markets/abc",
      "/research/new",
      "/models/m1",
      "/labs/exercises",
    ])
      expect(isLabPath(path), path).toBe(true);
    for (const path of ["/", "/simulator", "/learn/1.1", "/riskier", "/lab"])
      expect(isLabPath(path), path).toBe(false);
  });
});

describe("pins", () => {
  it("adds, removes and caps pins, dropping the oldest", () => {
    const a = { to: "/data-lab", label: "A" };
    const b = { to: "/risk", label: "B" };
    expect(toggled([], a)).toEqual([a]);
    expect(toggled([a, b], a)).toEqual([b]);
    const full = Array.from({ length: MAX_PINS }, (_, i) => ({
      to: `/risk/${i}`,
      label: String(i),
    }));
    const next = toggled(full, a);
    expect(next).toHaveLength(MAX_PINS);
    expect(next[0].to).toBe("/risk/1");
    expect(next.at(-1)).toEqual(a);
  });

  it("reads only in-app, well-formed, distinct pins", () => {
    expect(parsePins(null)).toEqual([]);
    expect(parsePins("nope")).toEqual([]);
    expect(parsePins(JSON.stringify({ v: 2, pins: [] }))).toEqual([]);
    const raw = JSON.stringify({
      v: 1,
      pins: [
        { to: "/risk", label: "Risk" },
        { to: "/risk", label: "Again" },
        { to: "https://example.com", label: "Off site" },
        { to: "//example.com", label: "Protocol-relative" },
        { to: "/data-lab", label: 3 },
        "junk",
        { to: "/workbench", label: "x".repeat(200) },
      ],
    });
    const pins = parsePins(raw);
    expect(pins.map((pin) => pin.to)).toEqual(["/risk", "/workbench"]);
    expect(pins[1].label).toHaveLength(80);
  });
});

describe("shortcuts", () => {
  it("maps the single keys", () => {
    expect(shortcutFor(key("["), free)).toBe("previous-tab");
    expect(shortcutFor(key("]"), free)).toBe("next-tab");
    expect(shortcutFor(key("?"), free)).toBe("help");
    expect(shortcutFor(key("a"), free)).toBeNull();
  });

  it("stays out of typing, dialogs, modifiers and handled keys", () => {
    expect(shortcutFor(key("["), { ...free, editing: true })).toBeNull();
    expect(shortcutFor(key("?"), { ...free, dialogOpen: true })).toBeNull();
    expect(shortcutFor(key("[", { ctrlKey: true }), free)).toBeNull();
    expect(shortcutFor(key("]", { metaKey: true }), free)).toBeNull();
    expect(shortcutFor(key("]", { altKey: true }), free)).toBeNull();
    expect(shortcutFor(key("[", { defaultPrevented: true }), free)).toBeNull();
    expect(shortcutFor(key("[", { isComposing: true }), free)).toBeNull();
  });

  it("wraps between tabs", () => {
    expect(neighbour(3, 0, -1)).toBe(2);
    expect(neighbour(3, 2, 1)).toBe(0);
    expect(neighbour(3, -1, 1)).toBe(0);
    expect(neighbour(3, -1, -1)).toBe(2);
    expect(neighbour(1, 0, 1)).toBeNull();
  });
});
