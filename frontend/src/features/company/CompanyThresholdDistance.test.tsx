import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { initI18n } from "@siftly/shared";
import { CompanyThresholdDistance } from "./CompanyThresholdDistance";
import type { ThresholdDistanceItem } from "../../api/types";

const i18n = initI18n();

afterEach(async () => {
  await act(async () => {
    await i18n.changeLanguage("en");
  });
});

// Synthetic test-only distances; never stand in for real backend values.
const LIMIT_NOT_SET: ThresholdDistanceItem = {
  metricId: "MET-009",
  thresholdKey: "min_current_ratio",
  limitKind: "minimum",
  valueKind: "multiple",
  status: "limit_not_set",
  value: 2,
  threshold: null,
  difference: null,
  percentOfLimit: null,
  direction: null,
};

const BELOW_MINIMUM: ThresholdDistanceItem = {
  metricId: "MET-010",
  thresholdKey: "min_quick_ratio",
  limitKind: "minimum",
  valueKind: "multiple",
  status: "distance_available",
  value: 1.4,
  threshold: 1.75,
  difference: 0.35,
  percentOfLimit: 20,
  direction: "below_limit",
};

describe("CompanyThresholdDistance (T10A, synthetic)", () => {
  test("unset limit says so plainly and shows no distance", () => {
    render(<CompanyThresholdDistance distances={[LIMIT_NOT_SET]} />);
    expect(screen.getByText("What would have to change?")).toBeTruthy();
    expect(screen.getByText(/Current ratio: the limit for this check is not set yet/)).toBeTruthy();
    expect(screen.getByText(/It is not advice/)).toBeTruthy();
  });

  test("set limit shows value, limit, gap and percent of the limit", () => {
    render(<CompanyThresholdDistance distances={[BELOW_MINIMUM]} />);
    expect(screen.getByText(/Quick ratio is 1\.40×/)).toBeTruthy();
    expect(screen.getByText(/set limit is at least 1\.75×/)).toBeTruthy();
    expect(screen.getByText(/0\.35× below the limit/)).toBeTruthy();
    expect(screen.getByText(/A rise of 0\.35× would reach the limit/)).toBeTruthy();
    expect(screen.getByText(/That gap is 20\.0% of the set limit/)).toBeTruthy();
  });

  test("no-limit check and empty distances fail closed in plain words", () => {
    render(
      <CompanyThresholdDistance
        distances={[
          {
            metricId: null,
            thresholdKey: "",
            limitKind: "none",
            valueKind: "multiple",
            status: "no_limit_for_this_check",
            value: null,
            threshold: null,
            difference: null,
            percentOfLimit: null,
            direction: null,
          },
        ]}
      />,
    );
    expect(screen.getByText(/does not use a set limit/)).toBeTruthy();
  });

  test("Urdu lines render for an unset limit", async () => {
    await act(async () => {
      await i18n.changeLanguage("ur");
    });
    render(<CompanyThresholdDistance distances={[LIMIT_NOT_SET]} />);
    expect(screen.getByText("کیا بدلنا پڑے گا؟")).toBeTruthy();
    expect(screen.getByText(/حد ابھی مقرر نہیں ہوئی/)).toBeTruthy();
    expect(screen.getByText(/یہ مشورہ نہیں ہے/)).toBeTruthy();
  });
});
