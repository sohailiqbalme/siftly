import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Company } from "../../api/apiClient";
import { initI18n } from "@siftly/shared";
import { EvidenceScreen } from "./EvidenceScreen";

initI18n();

const testCompany: Company = {
  company_id: "test-company-1",
  name: "TEST Company",
  sector: "TEST sector",
  market_code: "TEST",
  fiscal_year_end_month: 12,
  contract_version: "1.0.0",
};

const testEvidence = {
  source: "TEST filing",
  filing_or_field: "TEST-10K",
  formula: "Gross profit / Revenue",
  inputs: {
    revenue: "1000",
    gross_profit: "400",
    // D99: even if an older payload carries the raw close, the screen
    // must never render it (provenance keys stay).
    share_price: "987.65",
    share_price_provider: "twelve_data",
  },
  timestamp: "2026-12-09T00:00:00Z",
  version: "1.0.0",
  result: "0.400000",
  output_label: "system_calculated",
  contract_version: "1.0.0",
};

describe("EvidenceScreen", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  test("shows the full Evidence record for the figure", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(JSON.stringify(testEvidence), { status: 200 }));
    render(
      <EvidenceScreen
        company={testCompany}
        reportId="r-1"
        figureId="metric:gross_margin:2025-12-31"
        onBack={() => undefined}
      />,
    );
    expect(await screen.findByText("Figure evidence")).toBeDefined();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/reports/r-1/figures/metric%3Agross_margin%3A2025-12-31"),
      expect.any(Object),
    );
    expect(screen.getAllByText("TEST filing").length).toBeGreaterThan(0);
    expect(screen.getAllByText("TEST-10K").length).toBeGreaterThan(0);
    expect(screen.getByText("Gross profit / Revenue")).toBeDefined();
    expect(screen.getByText("Revenue: 1,000")).toBeDefined();
    expect(screen.getByText("Gross profit: 400")).toBeDefined();
    expect(screen.queryByText(/987\.65/)).toBeNull();
    expect(screen.getByText("Share price provider: Twelve Data")).toBeDefined();
    // The header names the figure in plain words with a human date;
    // the exact result stays in this detail view, dated.
    expect(screen.getByText(/Gross margin · 31 Dec 2025/)).toBeDefined();
    expect(screen.getByText(/Recorded on/)).toBeDefined();
    expect(screen.getByText("0.400000")).toBeDefined();
    expect(screen.getByText("System-calculated value")).toBeDefined();
  });

  test("shows the API error when the figure has no evidence", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ error: "not_found", message: "Figure not in report." }), {
        status: 404,
      }),
    );
    render(
      <EvidenceScreen
        company={testCompany}
        reportId="r-1"
        figureId="metric:nope:2025-12-31"
        onBack={() => undefined}
      />,
    );
    expect(await screen.findByText("Figure not in report.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
  });

  test("an unknown output label shows the raw label, never a blank row", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ ...testEvidence, output_label: "future_label" }), {
        status: 200,
      }),
    );
    render(
      <EvidenceScreen
        company={testCompany}
        reportId="r-1"
        figureId="metric:gross_margin:2025-12-31"
        onBack={() => undefined}
      />,
    );
    expect(await screen.findByText("future_label")).toBeDefined();
  });

  test("Retry re-runs the load and recovers", async () => {
    let calls = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(() => {
      calls += 1;
      return Promise.resolve(
        calls === 1
          ? new Response(JSON.stringify({ error: "x", message: "Figure not in report." }), {
              status: 404,
            })
          : new Response(JSON.stringify(testEvidence), { status: 200 }),
      );
    });
    render(
      <EvidenceScreen
        company={testCompany}
        reportId="r-1"
        figureId="metric:gross_margin:2025-12-31"
        onBack={() => undefined}
      />,
    );
    expect(await screen.findByText("Figure not in report.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect((await screen.findAllByText("TEST filing")).length).toBeGreaterThan(0);
  });
});
