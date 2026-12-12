import { describe, expect, test } from "vitest";
import {
  formatCompactCurrency,
  formatExactNumber,
  formatMacroValue,
  formatMetricValue,
  metricSlug,
  plainBackendText,
  plainFieldName,
  plainFieldValue,
  plainFigureId,
  plainTextLabels,
} from "./formatFigure";

describe("formatMetricValue", () => {
  test("a fraction reads as a percent, not a raw decimal", () => {
    expect(formatMetricValue({ metricId: "MET-003", value: "0.677933", unit: "ratio" })).toBe(
      "67.8%",
    );
    expect(formatMetricValue({ metricId: "gross_margin", value: "0.400000", unit: "ratio" })).toBe(
      "40.0%",
    );
  });

  test("growth keeps its sign", () => {
    expect(formatMetricValue({ metricId: "MET-001", value: "1.159391", unit: "ratio" })).toBe(
      "+115.9%",
    );
    expect(formatMetricValue({ metricId: "MET-002", value: "-0.041234", unit: "ratio" })).toBe(
      "-4.1%",
    );
  });

  test("a multiple reads with ×", () => {
    expect(formatMetricValue({ metricId: "MET-009", value: "1.219876", unit: "x" })).toBe("1.22×");
    expect(formatMetricValue({ metricId: "MET-013", value: "10.000000", unit: "x" })).toBe("10×");
  });

  test("money reads compact, with the currency from the data", () => {
    expect(formatMetricValue({ metricId: "MET-014", value: "19335000000", unit: "USD" })).toBe(
      "≈ $19.3 billion",
    );
    expect(formatMetricValue({ metricId: "MET-015", value: "-1200000", unit: "PKR" })).toContain(
      "1.2 million",
    );
  });

  test("money with no currency in the data never silently becomes USD", () => {
    const text = formatMetricValue({ metricId: "MET-014", value: "19335000000", unit: "" });
    expect(text).toBe("≈ 19.3 billion");
    expect(text).not.toContain("$");
    expect(text).not.toContain("USD");
  });

  test("the Piotroski score reads as a score out of nine", () => {
    expect(
      formatMetricValue({
        metricId: "MET-024",
        value: "8",
        unit: "points",
        scoreOf: (value, max) => `${value} of ${max}`,
      }),
    ).toBe("8 of 9");
    expect(formatMetricValue({ metricId: "MET-024", value: "8", unit: "points" })).toBe("8 / 9");
    expect(formatMetricValue({ metricId: "MET-025", value: "2.391234", unit: "points" })).toBe(
      "2.39",
    );
  });

  test("debt-to-assets reads as a percent even though its unit is x", () => {
    expect(formatMetricValue({ metricId: "MET-012", value: "0.266667", unit: "x" })).toBe("26.7%");
  });

  test("very small percents do not round away to zero", () => {
    expect(formatMetricValue({ metricId: "MET-023", value: "0.004123", unit: "ratio" })).toBe(
      "0.41%",
    );
  });

  test("missing or unreadable values return null, never a raw dump", () => {
    expect(formatMetricValue({ metricId: "MET-003", value: null, unit: "ratio" })).toBeNull();
    expect(formatMetricValue({ metricId: "MET-003", value: "", unit: "ratio" })).toBeNull();
    expect(formatMetricValue({ metricId: "MET-003", value: "n/a", unit: "ratio" })).toBeNull();
  });

  test("an unknown metric still rounds instead of showing stored decimals", () => {
    expect(formatMetricValue({ metricId: "MET-999", value: "1.159391", unit: "" })).toBe("1.16");
    expect(formatMetricValue({ metricId: "custom", value: "0.677933", unit: "ratio" })).toBe(
      "67.8%",
    );
  });

  test("Urdu figures are bidi-isolated for RTL reading order", () => {
    const text = formatMetricValue({
      metricId: "MET-003",
      value: "0.677933",
      unit: "ratio",
      language: "ur",
    });
    expect(text).toContain("67.8%");
    expect(text?.startsWith("\u2066")).toBe(true);
    expect(text?.endsWith("\u2069")).toBe(true);
  });
});

describe("formatCompactCurrency", () => {
  test("scales thousand, million, billion and trillion", () => {
    expect(formatCompactCurrency("950", "USD")).toBe("$950");
    expect(formatCompactCurrency("12500", "USD")).toBe("≈ $12.5 thousand");
    expect(formatCompactCurrency("3400000", "USD")).toBe("≈ $3.4 million");
    expect(formatCompactCurrency("2100000000000", "USD")).toBe("≈ $2.1 trillion");
    expect(formatCompactCurrency("-19335000000", "USD")).toBe("≈ -$19.3 billion");
  });

  test("Urdu scale is million/billion words, never lakh/crore", () => {
    const million = formatCompactCurrency("1500000", "USD", "ur");
    expect(million).toContain("1.5 ملین");
    expect(million).not.toContain("لاکھ");
    const tenMillion = formatCompactCurrency("10000000", "USD", "ur");
    expect(tenMillion).toContain("10 ملین");
    expect(tenMillion).not.toContain("کروڑ");
    expect(formatCompactCurrency("19335000000", "USD", "ur")).toContain("19.3 ارب");
  });

  test("a localised scale word replaces the English one", () => {
    const urduScale = { thousand: "ہزار", million: "ملین", billion: "ارب", trillion: "کھرب" };
    const text = formatCompactCurrency("19335000000", null, "ur", (scale) => urduScale[scale]);
    expect(text).toContain("19.3 ارب");
    expect(text).not.toContain("billion");
  });
});

describe("formatMacroValue", () => {
  test("percent points read as a percent with two decimals", () => {
    expect(formatMacroValue("4.321", "percent")).toEqual({ text: "4.32%", appendUnit: false });
    expect(formatMacroValue("-0.456", "percentage_points")).toEqual({
      text: "-0.46",
      appendUnit: true,
    });
    expect(formatMacroValue("2.5", "percent_annual_rate")).toEqual({
      text: "2.50",
      appendUnit: true,
    });
  });
});

describe("metricSlug", () => {
  test("maps catalogue codes and slugs, rejects unknowns", () => {
    expect(metricSlug("MET-001")).toBe("revenue_growth");
    expect(metricSlug("gross_margin")).toBe("gross_margin");
    expect(metricSlug("MET-999")).toBeNull();
    expect(metricSlug(null)).toBeNull();
  });
});

describe("plainTextLabels", () => {
  test("labels come from figures.plainText keys and localise replacements", () => {
    const urdu: Record<string, string> = {
      "figures.plainText.priceData": "قیمت کا ڈیٹا",
      "figures.plainText.missingFigure": "غائب عدد",
      "figures.plainText.missingFigureField": "غائب عدد ({{field}})",
      "figures.plainText.thisFigure": "یہ عدد",
      "figures.plainText.thisCheck": "یہ جانچ",
      "figures.plainText.sharePrice": "حصص کی قیمت",
    };
    const t = (key: string, options?: Record<string, string>) =>
      (urdu[key] ?? key).replace("{{field}}", options?.field ?? "");
    const labels = plainTextLabels(t);
    expect(plainBackendText("no price_bars stored", labels)).toContain("قیمت کا ڈیٹا");
    expect(plainBackendText("missing input 'inventory' for MET-010", labels)).toContain(
      "غائب عدد (inventory)",
    );
    expect(plainBackendText("missing input for share_price", labels)).toContain("حصص کی قیمت");
    expect(plainBackendText("MET-999 rose", labels)).toContain("یہ عدد");
    expect(plainBackendText("RULE-999 fired", labels)).toContain("یہ جانچ");
  });
});

describe("plainBackendText", () => {
  test("the old summary wall becomes plain words", () => {
    const text = plainBackendText("Metric Revenue growth (MET-001): 1.159391.");
    expect(text).not.toContain("MET-001");
    expect(text).not.toContain("1.159391");
    expect(text).toContain("Revenue growth");
  });

  test("TODO and supervisor asides never reach the reader", () => {
    const text = plainBackendText(
      "Liquidity thresholds are not set (TODO(supervisor)), so no risk judgement was made. Current ratio 1.219876; quick ratio unavailable.",
    );
    expect(text).not.toContain("TODO");
    expect(text).not.toContain("supervisor");
    expect(text).toContain("1.22");
  });

  test("missing-input internals become plain words", () => {
    const text = plainBackendText("missing input 'share_price' (no stored price bar) for MET-020");
    expect(text).not.toContain("share_price");
    expect(text).not.toContain("MET-020");
    expect(text).toContain("Price-to-earnings (P/E)");
  });

  test("rule codes and snake_case become plain names", () => {
    expect(plainBackendText("Finding RULE-001: current_ratio is low.")).toBe(
      "Finding Liquidity risk: current ratio is low.",
    );
  });

  test("internal decision and requirement codes are dropped", () => {
    expect(
      plainBackendText("Not available yet — scores are not defined in the backend (decision D69)."),
    ).toBe("Not available yet — scores are not defined in the backend.");
    expect(plainBackendText("FR-5; [25].")).toBe("[25].");
  });

  test("localised labels replace the English replacement wording", () => {
    const text = plainBackendText("missing input 'inventory' in price_bars for MET-999", {
      priceData: "قیمت کا ڈیٹا",
      missingFigureField: (field) => `غائب عدد (${field})`,
      thisFigure: "یہ عدد",
    });
    expect(text).toContain("غائب عدد (inventory)");
    expect(text).toContain("قیمت کا ڈیٹا");
    expect(text).toContain("یہ عدد");
    expect(text).not.toContain("missing figure");
  });

  test("plain sentences pass through unchanged", () => {
    expect(plainBackendText("TEST reason: no data for this period.")).toBe(
      "TEST reason: no data for this period.",
    );
    expect(plainBackendText("")).toBe("");
    expect(plainBackendText(null)).toBe("");
  });
});

describe("evidence field labels", () => {
  test("input names and provider ids read plainly, values stay exact", () => {
    expect(plainFieldName("gross_profit")).toBe("Gross profit");
    expect(plainFieldName("threshold:min_current_ratio")).toBe("Threshold: min current ratio");
    expect(plainFieldValue("twelve_data")).toBe("Twelve Data");
    expect(plainFieldValue("19335000000")).toBe("19,335,000,000");
    expect(formatExactNumber("0.400000")).toBe("0.400000");
  });
});

describe("plainFigureId", () => {
  test("internal figure ids read as plain names with human dates", () => {
    expect(plainFigureId("metric:MET-001:2025-12-31")).toBe("Revenue growth · 31 Dec 2025");
    expect(plainFigureId("finding:RULE-001")).toBe("Liquidity risk");
    expect(plainFigureId("metric:gross_margin:2025-12-31")).toBe("Gross margin · 31 Dec 2025");
  });
});
