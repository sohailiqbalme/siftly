import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { initI18n } from "@siftly/shared";
import type { ThresholdDistance } from "../../api/apiClient";
import { ThresholdDistanceLines } from "./ThresholdDistanceLines";

initI18n();

// Synthetic malformed entry: status claims a distance but the
// difference is missing. The line must fail closed, never show 0.
const malformed: ThresholdDistance = {
  metric_id: "MET-009",
  threshold_key: "min_current_ratio",
  limit_kind: "minimum",
  value_kind: "multiple",
  status: "distance_available",
  value: "0.8",
  threshold: "1",
  difference: null,
  percent_of_limit: null,
  direction: "below_limit",
};

describe("ThresholdDistanceLines", () => {
  test("a missing difference shows not-available, never an invented 0", () => {
    render(<ThresholdDistanceLines distances={[malformed]} />);
    expect(screen.getByText(/not available/i)).toBeDefined();
    expect(screen.queryByText(/0\.00/)).toBeNull();
  });
});
