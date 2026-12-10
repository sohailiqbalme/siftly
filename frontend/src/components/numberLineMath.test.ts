import { describe, expect, it } from "vitest";
import { hasEnoughPeers, lastFive, median, position, range } from "./numberLineMath";

describe("number-line math", () => {
  it("computes the median of an even set", () => {
    // Synthetic test values only: median is (22.0 + 27.5) / 2 = 24.75.
    expect(median([12.0, 18.5, 22.0, 27.5, 31.0, 40.0])).toBeCloseTo(24.75, 10);
  });

  it("computes the median of an odd set", () => {
    expect(median([3, 1, 2])).toBe(2);
  });

  it("returns null for the median and range of no values", () => {
    expect(median([])).toBeNull();
    expect(range([])).toBeNull();
  });

  it("computes the full peer range", () => {
    expect(range([12.0, 18.5, 22.0, 27.5, 31.0, 40.0])).toEqual({ min: 12.0, max: 40.0 });
  });

  it("places values on the line between 0 and 1, clamped", () => {
    expect(position(27.5, 12, 40)).toBeCloseTo((27.5 - 12) / (40 - 12), 10);
    expect(position(0, 12, 40)).toBe(0);
    expect(position(100, 12, 40)).toBe(1);
    expect(position(5, 5, 5)).toBe(0.5);
  });

  it("keeps the last five trail values, oldest first", () => {
    expect(lastFive([1, 2, 3, 4, 5, 6, 7])).toEqual([3, 4, 5, 6, 7]);
    expect(lastFive([1, 2])).toEqual([null, null, null, 1, 2]);
  });

  it("needs at least three peers for a comparison", () => {
    expect(hasEnoughPeers(2)).toBe(false);
    expect(hasEnoughPeers(3)).toBe(true);
  });
});
