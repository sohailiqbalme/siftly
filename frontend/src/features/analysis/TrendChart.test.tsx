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
  test("draws one point per non-null value and breaks the line at the gap", () => {
    const { container } = render(<TrendChart series={seriesWithGap} />);
    const svg = screen.getByRole("img", { name: "Gross margin" });
    expect(svg).toBeDefined();
    // Three non-null values -> three circles; the 2025 null is a gap.
    expect(container.querySelectorAll("circle")).toHaveLength(3);
    // One run of two points (2023-2024) -> one polyline; 2026 stands alone.
    const lines = container.querySelectorAll("polyline");
    expect(lines).toHaveLength(1);
    expect(lines[0]?.getAttribute("points")?.split(" ")).toHaveLength(2);
    // Value labels show the API strings exactly as returned, and the
    // y-axis repeats the min/max values.
    expect(screen.getAllByText("0.300000")).toHaveLength(2);
    expect(screen.getAllByText("0.400000")).toHaveLength(2);
    // Period labels are all shown, including the gap period.
    expect(screen.getByText("2025")).toBeDefined();
  });

  test("draws a visible ring marker for a single-point series", () => {
    const singlePoint: ChartSeries = {
      metric_id: "gross_margin",
      name: "Gross margin",
      unit: "ratio",
      periods: ["2025"],
      values: ["0.400000"],
      labels: ["2025"],
    };
    const { container } = render(<TrendChart series={singlePoint} />);
    expect(screen.getByRole("img", { name: "Gross margin" })).toBeDefined();
    // No line for one point, but the point itself is drawn with a ring.
    expect(container.querySelectorAll("polyline")).toHaveLength(0);
    expect(container.querySelectorAll("circle")).toHaveLength(2);
    expect(screen.getAllByText("0.400000")).toHaveLength(2);
  });

  test("shows not available when every value is null", () => {
    const { container } = render(<TrendChart series={allNullSeries} />);
    expect(container.querySelector("svg")).toBeNull();
    expect(screen.getByText("Not available")).toBeDefined();
  });
});
