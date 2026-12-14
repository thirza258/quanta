import { describe, expect, it } from "vitest";
import type { Bar } from "./orders";
import type { Trade } from "./types";
import { bollinger, ema, overlayLines, sessionVwap, sma } from "./indicators";

const close = (v: (number | null)[]) =>
  v.map((x) => (x === null ? null : Math.round(x * 1e9) / 1e9));

describe("indicators", () => {
  it("averages the last n closes and waits until n are known", () => {
    expect(sma([1, 2, 3, 4, 5], 3)).toEqual([null, null, 2, 3, 4]);
  });

  it("seeds the EMA with the first SMA, then weights by 2/(n+1)", () => {
    // n = 3: alpha 0.5; seed (1+2+3)/3 = 2; then 0.5*4+0.5*2 = 3; 0.5*10+0.5*3 = 6.5
    expect(ema([1, 2, 3, 4, 10], 3)).toEqual([null, null, 2, 3, 6.5]);
  });

  it("draws Bollinger bands k population standard deviations from the SMA", () => {
    // Window [2, 4, 6]: mean 4, population variance 8/3.
    const { middle, upper, lower } = bollinger([2, 4, 6], 3, 2);
    const sd = Math.sqrt(8 / 3);
    expect(middle).toEqual([null, null, 4]);
    expect(close(upper)).toEqual(close([null, null, 4 + 2 * sd]));
    expect(close(lower)).toEqual(close([null, null, 4 - 2 * sd]));
  });

  it("never uses a later bar: changing the future leaves the past alone", () => {
    const values = [10, 11, 12, 13, 14, 15];
    const later = [10, 11, 12, 13, 14, 99];
    for (const f of [
      (v: number[]) => sma(v, 3),
      (v: number[]) => ema(v, 3),
      (v: number[]) => bollinger(v, 3).upper,
    ]) {
      expect(f(later).slice(0, 5)).toEqual(f(values).slice(0, 5));
    }
  });

  it("weights the session VWAP by traded quantity up to each bar's end", () => {
    const trade = (time_ms: number, price: number, quantity: number) =>
      ({ time_ms, price, quantity }) as Trade;
    const tape = [trade(100, 100, 1), trade(900, 102, 3), trade(1500, 110, 4)];
    const bars = [{ time: 0 }, { time: 1000 }] as Bar[];
    // Bar 1: (100*1 + 102*3)/4 = 101.5; bar 2: (406 + 440)/8 = 105.75
    expect(sessionVwap(tape, bars, 1000)).toEqual([101.5, 105.75]);
    expect(sessionVwap([], bars, 1000)).toEqual([null, null]);
  });

  it("lists the lines of the chosen overlays", () => {
    const bars = [1, 2, 3].map((c, i) => ({
      time: i * 1000,
      close: c,
    })) as Bar[];
    const lines = overlayLines(["sma", "bollinger"], bars, [], 1000, 2);
    expect(lines.map((l) => l.key)).toEqual(["sma", "bb_upper", "bb_lower"]);
    expect(lines[0].values).toEqual([null, 1.5, 2.5]);
    expect(overlayLines([], bars, [], 1000, 2)).toEqual([]);
  });
});
