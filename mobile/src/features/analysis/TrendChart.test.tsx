import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { ChartSeries } from "../../api/apiClient";
import { initI18n } from "@siftly/shared";
import { TrendChart } from "./TrendChart";

initI18n();

const seriesWithGap: ChartSeries = {
  metric_id: "gross_margin",
  name: "Gross margin",
  unit: "ratio",
  formula_version: "1.1.0",
  periods: ["2023", "2024", "2025", "2026"],
  values: ["0.300000", "0.350000", null, "0.400000"],
  labels: ["2023", "2024", "2025", "2026"],
};

const allNullSeries: ChartSeries = {
  metric_id: "gross_margin",
  name: "Gross margin",
  unit: "ratio",
  formula_version: "1.1.0",
  periods: ["2023", "2024"],
  values: [null, null],
  labels: ["2023", "2024"],
};

describe("TrendChart", () => {
  test("draws one bar per non-null value and an empty slot at the gap", () => {
    render(<TrendChart series={seriesWithGap} />);
    expect(screen.getByLabelText("Gross margin")).toBeDefined();
    expect(screen.getByLabelText("2023: 30.0%")).toBeDefined();
    expect(screen.getByLabelText("2024: 35.0%")).toBeDefined();
    expect(screen.getByLabelText("2026: 40.0%")).toBeDefined();
    // The null 2025 period is a gap, never an invented bar, and the
    // decorative gap slot is hidden from assistive technology.
    expect(screen.queryByLabelText("trend-gap-2025")).toBeNull();
    expect(screen.queryByLabelText("2025: null")).toBeNull();
    expect(screen.queryByLabelText("trend-bar-2025")).toBeNull();
    // Value labels read as plain percents, never stored decimals.
    expect(screen.getByText("30.0%")).toBeDefined();
    expect(screen.getByText("40.0%")).toBeDefined();
    expect(screen.queryByText("0.400000")).toBeNull();
  });

  test("shows not available when every value is null", () => {
    render(<TrendChart series={allNullSeries} />);
    expect(screen.queryByLabelText("Gross margin")).toBeNull();
    expect(screen.getByText("Not available")).toBeDefined();
  });
});
