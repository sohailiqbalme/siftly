import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import "../i18n";
import { NumberLine } from "./NumberLine";
import type { PeerPoint } from "../api/types";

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
      median={24.75}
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
    expect(screen.getByText("P/E")).toBeDefined();
    expect(screen.getByText("12.0")).toBeDefined();
    expect(screen.getByText(/Peer median: 24.8/)).toBeDefined();
    // Six peer dots plus the larger company dot (the evidence chip is an
    // eighth button and is counted separately).
    expect(document.querySelectorAll(".number-line-dot").length).toBe(7);
    expect(screen.getByLabelText("AAPL: 12.0", { selector: "button" })).toBeDefined();
    expect(screen.getByLabelText("Apple: 12.0", { selector: "button" })).toBeDefined();
  });

  test("shows a dot's details when it is focused", () => {
    renderPeLine();
    fireEvent.focus(screen.getByLabelText("MSFT: 18.5"));
    expect(screen.getByText("MSFT: 18.5")).toBeDefined();
  });

  test("fails closed when the company value is not available", () => {
    renderPeLine({ companyValue: null });
    expect(screen.getByText("Not available")).toBeDefined();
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
    const chip = screen.getByRole("button", { name: "SEC EDGAR 10-K" });
    fireEvent.click(chip);
    expect(onOpenEvidence).toHaveBeenCalledTimes(1);
  });
});
