import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { ChartSeries } from "../../api/apiClient";
import "../../i18n";
import { TrendChart } from "./TrendChart";

const seriesWithGap: ChartSeries = {
  metric_id: "gross_margin",
  name: "Gross margin",
  unit: "ratio",
  periods: ["2023", "2024", "2025", "2026"],
  values: ["0.300000", "0.350000", null, "0.400000"],
  labels: ["2023", "2024", "2025", "2026"],
};

const allNullSeries: ChartSeries = {
  metric_id: "gross_margin",
  name: "Gross margin",
  unit: "ratio",
  periods: ["2023", "2024"],
  values: [null, null],
  labels: ["2023", "2024"],
};

describe("TrendChart", () => {
  test("draws one bar per non-null value and an empty slot at the gap", () => {
    render(<TrendChart series={seriesWithGap} />);
    expect(screen.getByLabelText("trend-chart-gross_margin")).toBeDefined();
    expect(screen.getByLabelText("trend-bar-2023")).toBeDefined();
    expect(screen.getByLabelText("trend-bar-2024")).toBeDefined();
    expect(screen.getByLabelText("trend-bar-2026")).toBeDefined();
    // The null 2025 period is a gap, never an invented bar.
    expect(screen.getByLabelText("trend-gap-2025")).toBeDefined();
    expect(screen.queryByLabelText("trend-bar-2025")).toBeNull();
    // Value labels show the API strings exactly as returned.
    expect(screen.getByText("0.300000")).toBeDefined();
    expect(screen.getByText("0.400000")).toBeDefined();
  });

  test("shows not available when every value is null", () => {
    render(<TrendChart series={allNullSeries} />);
    expect(screen.queryByLabelText("trend-chart-gross_margin")).toBeNull();
    expect(screen.getByText("Not available")).toBeDefined();
  });
});
