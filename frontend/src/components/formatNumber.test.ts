import { describe, expect, it } from "vitest";
import { formatMarketCapMillions, formatNumber, formatPercent, formatPrice } from "./formatNumber";

describe("number formatting", () => {
  it("formats a P/E with one decimal", () => {
    expect(formatNumber(12)).toBe("12.0");
    expect(formatNumber(24.75, 2)).toBe("24.75");
  });

  it("formats a whole number with zero decimals", () => {
    expect(formatNumber(12.6, 0)).toBe("13");
    expect(formatNumber(1234, 0)).toBe("1,234");
  });

  it("formats a price with a dollar sign", () => {
    expect(formatPrice(123.45)).toBe("$123.45");
  });

  it("formats a market cap in millions with grouping", () => {
    expect(formatMarketCapMillions(987654)).toBe("$987,654M");
    expect(formatMarketCapMillions(123456)).toBe("$123,456M");
  });

  it("formats a percent with one decimal", () => {
    expect(formatPercent(18.5)).toBe("18.5%");
  });
});
