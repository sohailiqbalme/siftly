import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { TickerTape } from "./TickerTape";

initI18n();

const CANDIDATES = {
  prototype_test_set: ["TEST"],
  sectors: { "TEST sector": ["TEST"] },
};

function jsonResponse(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status }));
}

describe("TickerTape", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  test("shows a real reported figure with its source, never a price or a move", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input: unknown) => {
      const url = String(input);
      if (url === "/api/v1/acquisition/companies/candidates") return jsonResponse(CANDIDATES);
      if (url.startsWith("/api/v1/acquisition/companies/search")) {
        return jsonResponse({
          companies: [
            {
              company_id: "c-1",
              name: "TEST Company",
              sector: "TEST sector",
              market_code: "TEST",
              external_ids: { ticker: "TEST" },
            },
          ],
        });
      }
      if (url.startsWith("/api/v1/evidence/companies/")) {
        return jsonResponse({
          report_id: "r-1",
          company_id: "c-1",
          metrics: {
            status: "available",
            results: [
              {
                metric_id: "MET-001",
                name: "Revenue growth",
                status: "computed",
                value: "0.125",
                unit: "ratio",
              },
            ],
            chart_series: [],
          },
          findings: { status: "available", findings: [] },
          data_quality: { status: "available", provenance_complete: true },
        });
      }
      if (url.startsWith("/api/v1/peers/companies/")) {
        return jsonResponse({
          comparisons: [
            {
              metric_id: "MET-001",
              name: "Revenue growth",
              peer_median: "0.1",
              peer_min: "0.01",
              peer_max: "0.2",
              peer_values: [],
            },
          ],
        });
      }
      return jsonResponse({ error: "not_found", message: "Not found." }, 404);
    });
    render(<TickerTape />);
    expect(await screen.findAllByText("TEST")).not.toHaveLength(0);
    expect(screen.getAllByText(/Revenue growth/).length).toBeGreaterThan(0);
    expect(screen.getAllByText("SEC EDGAR").length).toBeGreaterThan(0);
    expect(screen.getByText(/Prices not shown here/)).toBeDefined();
    expect(screen.getByText(/PKT/)).toBeDefined();
    expect(document.body.textContent).not.toMatch(/[▲▼]/);
  });

  test("fails closed with a Not-available strip and Retry when nothing loads", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        new Response(JSON.stringify({ error: "x", message: "x" }), { status: 500 }),
      );
    render(<TickerTape />);
    expect(await screen.findByText(/Reported figures are not available yet/)).toBeDefined();
    const callsBefore = fetchMock.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "Retry loading reported figures" }));
    expect(fetchMock.mock.calls.length).toBeGreaterThan(callsBefore);
  });
});
