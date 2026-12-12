import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { NumberLine } from "./NumberLine";
import type { PeerPoint } from "../api/types";

initI18n();

const PEERS: PeerPoint[] = [
  { ticker: "AAPL", value: 12.0 },
  { ticker: "MSFT", value: 18.5 },
  { ticker: "JNJ", value: 22.0 },
  { ticker: "JPM", value: 27.5 },
  { ticker: "AMZN", value: 31.0 },
  { ticker: "CAT", value: 40.0 },
];

function renderPeLine(overrides: Partial<Parameters<typeof NumberLine>[0]> = {}) {
  return render(
    <NumberLine
      label="P/E"
      companyTicker="AAPL"
      companyName="Apple"
      companyValue={12.0}
      peers={PEERS}
      median={27.5}
      min={12.0}
      max={40.0}
      trail={[null, null, null, null, null]}
      source="SEC EDGAR 10-K"
      filedDate={null}
      formatValue={(value) => value.toFixed(1)}
      {...overrides}
    />,
  );
}

describe("NumberLine", () => {
  test("shows the company value, the peer median and one dot per peer", () => {
    renderPeLine();
    expect(screen.getByRole("heading", { name: "P/E" })).toBeDefined();
    // The value line (the table repeats it as the company row, and the
    // AAPL peer row carries the same value).
    expect(document.querySelector(".number-line-value")?.textContent).toBe("12.0");
    expect(screen.getByText(/Peer median 27\.5; peer range/)).toBeDefined();
    // Six peer dots plus the larger company dot (the evidence chip is an
    // eighth button and is counted separately).
    expect(document.querySelectorAll(".number-line-dot").length).toBe(7);
    expect(screen.getByLabelText("AAPL: 12.0", { selector: "button" })).toBeDefined();
    expect(screen.getByLabelText("Apple: 12.0", { selector: "button" })).toBeDefined();
  });

  test("shows a dot's details when it is focused", () => {
    renderPeLine();
    fireEvent.focus(screen.getByLabelText("MSFT: 18.5"));
    expect(screen.getByText("MSFT: 18.5 · SEC EDGAR 10-K")).toBeDefined();
  });

  test("shows a dot's details on mouse hover, with source and filing date", () => {
    renderPeLine({ filedDate: "2025-11-03" });
    fireEvent.mouseEnter(screen.getByLabelText("MSFT: 18.5"));
    expect(screen.getByText("MSFT: 18.5 · SEC EDGAR 10-K · filed 3 Nov 2025")).toBeDefined();
  });

  test("fails closed when the company value is not available", () => {
    renderPeLine({ companyValue: null });
    expect(screen.getByText("Not available")).toBeDefined();
    expect(screen.queryAllByRole("button").length).toBe(0);
  });

  test("shows the value with an insufficient-peers legend when the range is missing", () => {
    renderPeLine({ min: null, max: null });
    // The verified value is never hidden by a missing peer range.
    expect(document.querySelector(".number-line-value")?.textContent).toBe("12.0");
    expect(screen.getByText("Not enough peers to compare.")).toBeDefined();
    expect(document.querySelector(".number-line-track")).toBeNull();
    expect(screen.queryAllByRole("button").length).toBe(0);
  });

  test("shows insufficient peers and no median line below three peers", () => {
    renderPeLine({
      peers: [{ ticker: "AAPL", value: 12.0 }],
      median: null,
      min: 12.0,
      max: 12.0,
    });
    expect(screen.getByText("Not enough peers to compare.")).toBeDefined();
    expect(screen.queryByLabelText("Peer median")).toBeNull();
  });

  test("shows the evidence chip next to the value", () => {
    const onOpenEvidence = vi.fn();
    renderPeLine({ onOpenEvidence });
    const chip = screen.getByRole("button", { name: "P/E: SEC EDGAR 10-K" });
    fireEvent.click(chip);
    expect(onOpenEvidence).toHaveBeenCalledTimes(1);
  });

  test("track is a group with a text alternative listing peer values", () => {
    renderPeLine();
    const track = document.querySelector(".number-line-track");
    expect(track?.getAttribute("role")).toBe("group");
    const table = screen.getByRole("table", { name: "P/E" });
    expect(table).toBeDefined();
    expect(screen.getByRole("rowheader", { name: "MSFT" })).toBeDefined();
    expect(screen.getByText("18.5")).toBeDefined();
  });

  test("renders five trail dots and a five-point sparkline for a full trail", () => {
    renderPeLine({ trail: [1, 2, 3, 4, 5] });
    expect(document.querySelectorAll(".number-line-trail-dot").length).toBe(5);
    const points = document
      .querySelector(".number-line-sparkline polyline")
      ?.getAttribute("points");
    expect(points?.trim().split(/\s+/)).toHaveLength(5);
  });

  test("renders one trail dot and a marker for a single-value trail", () => {
    renderPeLine({ trail: [null, null, null, null, 5] });
    expect(document.querySelectorAll(".number-line-trail-dot").length).toBe(1);
    expect(document.querySelector(".number-line-sparkline circle")).not.toBeNull();
    expect(document.querySelector(".number-line-sparkline polyline")).toBeNull();
  });

  test("places the company dot mid-line when min equals max", () => {
    renderPeLine({ min: 12.0, max: 12.0 });
    const dot = screen.getByLabelText("Apple: 12.0", { selector: "button" });
    expect(dot.style.left).toBe("50%");
  });
});
