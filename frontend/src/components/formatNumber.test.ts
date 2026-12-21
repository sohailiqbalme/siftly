import { describe, expect, it } from "vitest";
import {
  formatCompactCurrency,
  formatFigure,
  formatMacroValue,
  formatMultiple,
  formatNumber,
  formatPercentFraction,
} from "./formatNumber";
import { formatMetricValue, metricKind, metricSlug } from "./metricGuide";
import { plainDisplayText } from "./plainText";

describe("number formatting", () => {
  it("formats a plain number with fixed decimals", () => {
    expect(formatNumber(12)).toBe("12.0");
    expect(formatNumber(24.75, 2)).toBe("24.75");
    expect(formatNumber(12.6, 0)).toBe("13");
    expect(formatNumber(1234, 0)).toBe("1,234");
  });

  it("reads a stored fraction as a percent, one decimal", () => {
    expect(formatPercentFraction(0.677933)).toBe("67.8%");
    expect(formatPercentFraction(1.159391)).toBe("115.9%");
    expect(formatPercentFraction(0)).toBe("0.0%");
    expect(formatPercentFraction(-0.00001)).toBe("0.0%");
  });

  it("signs growth percents both ways with a real minus", () => {
    expect(formatPercentFraction(0.178, true)).toBe("+17.8%");
    expect(formatPercentFraction(-0.628, true)).toBe("−62.8%");
    expect(formatPercentFraction(0, true)).toBe("0.0%");
  });

  it("reads a ratio as a multiple with two decimals", () => {
    expect(formatMultiple(1.224843)).toBe("1.22×");
    expect(formatMultiple(0.5)).toBe("0.50×");
  });

  it("compacts a full currency amount with its scale word and ≈", () => {
    expect(formatCompactCurrency(12800000000, "USD", "en")).toBe("≈ $12.8 billion");
    expect(formatCompactCurrency(-2500000, "USD", "en")).toBe("≈ -$2.5 million");
    expect(formatCompactCurrency(123.45, "USD", "en")).toBe("$123.45");
  });

  it("compacts currency in Urdu with the Urdu scale and currency name", () => {
    const urdu = formatCompactCurrency(12800000000, "USD", "ur");
    expect(urdu).toContain("12.8");
    expect(urdu).toContain("ارب");
    expect(urdu).toContain("امریکی ڈالر");
    expect(urdu).not.toContain("billion");
  });

  it("Urdu scale is million/billion words, never lakh/crore", () => {
    // Intl ur-PK compact would read 15 لاکھ / 1 کروڑ; the one system
    // across backend, web and mobile is ہزار/ملین/ارب/کھرب.
    expect(formatCompactCurrency(1500000, "USD", "ur")).toContain("1.5 ملین");
    expect(formatCompactCurrency(1500000, "USD", "ur")).not.toContain("لاکھ");
    expect(formatCompactCurrency(10000000, "USD", "ur")).toContain("10 ملین");
    expect(formatCompactCurrency(10000000, "USD", "ur")).not.toContain("کروڑ");
    expect(formatCompactCurrency(12500, undefined, "ur")).toBe("≈ 12.5 ہزار");
    expect(formatCompactCurrency(-1500000, "USD", "ur")).toContain("≈ -1.5 ملین");
  });

  it("never assumes a currency the data does not carry", () => {
    expect(formatCompactCurrency(12800000000, undefined, "en")).toBe("≈ 12.8 billion");
    expect(formatCompactCurrency(500, undefined, "en")).toBe("500.00");
    expect(formatCompactCurrency(5000, "PKR", "en")).toContain("5,000.00");
    expect(formatCompactCurrency(5000, "PKR", "en")).not.toContain("$");
  });

  it("reads a score against its scale top", () => {
    expect(
      formatFigure(8.0, "score", {
        maxScore: 9,
        scoreLabel: (value, max) => `${value} of ${max}`,
      }),
    ).toBe("8 of 9");
    expect(formatFigure(2.391234, "plain")).toBe("2.39");
    expect(formatFigure(1234, "count")).toBe("1,234");
  });

  it("rounds macro values already in percent units to two decimals", () => {
    expect(formatMacroValue(4.2500001)).toBe("4.25");
    expect(formatMacroValue(4.3)).toBe("4.3");
    expect(formatMacroValue(3.14159)).toBe("3.14");
    expect(formatMacroValue(-0.5)).toBe("-0.5");
  });
});

describe("metric display kinds", () => {
  it("maps catalogue metrics to their reading kind", () => {
    expect(metricKind("MET-001", "ratio")).toBe("signedPercent");
    expect(metricKind("MET-003", "ratio")).toBe("percent");
    expect(metricKind("MET-011", "x")).toBe("multiple");
    // Catalogue reads debt-to-assets as a percent despite the "x" unit.
    expect(metricKind("MET-012", "x")).toBe("percent");
    expect(metricKind("MET-014", "USD")).toBe("currency");
    expect(metricKind("MET-024", "points")).toBe("score");
    expect(metricSlug("MET-025")).toBe("altmanScore");
    expect(metricSlug("MET-999")).toBeNull();
  });

  it("formats metric values end to end", () => {
    expect(formatMetricValue("MET-001", 0.178, "ratio")).toBe("+17.8%");
    expect(formatMetricValue("MET-011", 1.224843, "x")).toBe("1.22×");
    expect(formatMetricValue("MET-014", 12800000000, "USD", { language: "en" })).toBe(
      "≈ $12.8 billion",
    );
    expect(
      formatMetricValue("MET-024", 8, "points", {
        scoreLabel: (value, max) => `${value} of ${max}`,
      }),
    ).toBe("8 of 9");
  });

  it("falls back to the stored unit for unregistered metrics, never raw", () => {
    expect(formatMetricValue("MET-999", 0.677933, "ratio")).toBe("67.8%");
    expect(formatMetricValue("MET-999", 1.224843, "weird")).toBe("1.22");
  });
});

describe("plain display text guard", () => {
  it("strips internal codes and rounds raw decimals in backend prose", () => {
    expect(plainDisplayText("Metric Revenue growth (MET-001): 1.159391.")).toBe(
      "Metric Revenue growth: 1.16.",
    );
    expect(plainDisplayText("Finding RULE-003: debt rose")).toBe("Finding: debt rose");
    expect(plainDisplayText("no price_bars; missing input TODO")).toBe(
      "no price data; missing figure",
    );
  });

  it("leaves plain prose and two-decimal figures untouched", () => {
    expect(plainDisplayText("Revenue grew 17.8% in the year.")).toBe(
      "Revenue grew 17.8% in the year.",
    );
  });

  it("preserves intentional line breaks while collapsing extra spaces", () => {
    expect(plainDisplayText("Hello!  I can help.\n• Profits\n• Cash flow")).toBe(
      "Hello! I can help.\n• Profits\n• Cash flow",
    );
  });
});
