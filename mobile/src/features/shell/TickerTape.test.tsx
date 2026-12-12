import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { TickerTape } from "./TickerTape";
import { API_BASE_URL } from "../../api/apiClient";
import { initI18n } from "@siftly/shared";

initI18n();

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

describe("TickerTape", () => {
  beforeEach(() => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url === `${API_BASE_URL}/api/v1/acquisition/companies/candidates`) {
        return Promise.resolve(
          jsonResponse({ prototype_test_set: ["TEST"], sectors: { TEST: ["TEST"] } }),
        );
      }
      if (url.startsWith(`${API_BASE_URL}/api/v1/acquisition/companies/search`)) {
        return Promise.resolve(
          jsonResponse({
            companies: [
              {
                company_id: "test-company-1",
                name: "TEST Company",
                sector: "TEST sector",
                market_code: "TEST",
                fiscal_year_end_month: 12,
                contract_version: "1.0.0",
              },
            ],
          }),
        );
      }
      if (url === `${API_BASE_URL}/api/v1/analysis/companies/test-company-1`) {
        return Promise.resolve(
          jsonResponse([
            {
              metric_id: "gross_margin",
              name: "Gross margin",
              status: "computed",
              value: "0.400000",
              unit: "ratio",
              period_end: "2025-12-31",
            },
          ]),
        );
      }
      return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
    });
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  test("shows a real reported figure with its source, never a price", async () => {
    render(<TickerTape />);
    expect(
      await screen.findByText(
        (_, element) =>
          element?.textContent === "TEST Gross margin 40.0% · 31 Dec 2025 · SEC EDGAR",
      ),
    ).toBeDefined();
    expect(
      screen.getByText(
        "Prices not shown here — price figures are calculated from free end-of-day data on the company page.",
      ),
    ).toBeDefined();
  });

  test("fails closed with Not available and Retry when no report loads", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() =>
      Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404)),
    );
    render(<TickerTape />);
    expect(
      await screen.findByText(
        "Reported figures are not available yet — no company report could be loaded from the backend.",
      ),
    ).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Retry loading reported figures" }));
    expect(
      await screen.findByText(
        "Reported figures are not available yet — no company report could be loaded from the backend.",
      ),
    ).toBeDefined();
  });
});
