import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { getCompany, getPeers } from "../../api/client";
import { CompanyReportScreen } from "./CompanyReportScreen";

initI18n();

// All fixtures below are synthetic test data only (fictional company
// "SYN", invented figures). They never stand in for real backend values.

vi.mock("../../api/client", () => ({
  ApiError: class ApiError extends Error {
    requestId = "-";
    displayMessage() {
      return this.message;
    }
  },
  getCompany: vi.fn(),
  getPeers: vi.fn(),
  getLatestPriceInfo: vi.fn(async () => null),
  explainCompany: vi.fn(async () => ({
    text: "Synthetic.",
    mode: "deterministic_fallback",
    verifierPassed: true,
  })),
  getFigureEvidence: vi.fn(),
  saveAnalysis: vi.fn(),
}));

const mockedGetCompany = vi.mocked(getCompany);
const mockedGetPeers = vi.mocked(getPeers);

function nullFigure() {
  return { value: null, source: "SEC EDGAR", filedDate: null };
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("CompanyReportScreen fair value (future UI, pending D69)", () => {
  test("renders the three scenarios and assumptions when the backend provides a fair value", async () => {
    mockedGetCompany.mockResolvedValue({
      ticker: "SYN",
      name: "Synthetic Test Company",
      sector: "Synthetic Sector",
      price: nullFigure(),
      marketCap: nullFigure(),
      pe: nullFigure(),
      epsGrowth1y: nullFigure(),
      nextEarningsDate: null,
      scores: { value: nullFigure(), quality: nullFigure(), growth: nullFigure() },
      fairValue: {
        cautious: 100,
        base: 120,
        optimistic: 140,
        currentPrice: 110,
        assumptions: ["Synthetic discount rate.", "Synthetic growth."],
      },
      analystCounts: null,
      summary: "Synthetic summary.",
      summaryFromVerifiedFigures: true,
    });
    mockedGetPeers.mockResolvedValue([]);
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("Fair value")).toBeDefined();
    expect(screen.getByText("Cautious")).toBeDefined();
    expect(screen.getByText("100.00")).toBeDefined();
    expect(screen.getByText("Base")).toBeDefined();
    expect(screen.getByText("120.00")).toBeDefined();
    expect(screen.getByText("Optimistic")).toBeDefined();
    expect(screen.getByText("140.00")).toBeDefined();
    expect(screen.getByText("Assumptions")).toBeDefined();
    expect(screen.getByText("Synthetic discount rate.")).toBeDefined();
    expect(screen.getByText("Synthetic growth.")).toBeDefined();
    // No not-available note in the fair-value section.
    expect(screen.queryByText(/no fair-value model is approved/)).toBeNull();
  });
});
