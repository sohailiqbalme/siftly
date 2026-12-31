import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import type { Company } from "../../api/apiClient";
import { StatementsScreen } from "./StatementsScreen";

const i18n = initI18n();
const company: Company = {
  company_id: "test-company-1",
  name: "TEST Company",
  sector: "TEST sector",
  market_code: "TEST",
  fiscal_year_end_month: 12,
  contract_version: "1.0.0",
};

describe("StatementsScreen", () => {
  afterEach(async () => {
    await i18n.changeLanguage("en");
    cleanup();
    vi.restoreAllMocks();
  });

  test("shows stored statements and filing events with sources", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/statements")) {
        return new Response(
          JSON.stringify({
            company_id: company.company_id,
            statements: [
              {
                statement_id: "s1",
                company_id: company.company_id,
                filing_type: "10-K",
                period_end: "2025-12-31",
                period_type: "annual",
                currency: "USD",
                provider: "SEC_EDGAR",
                filing_reference: "TEST-10K",
                filed_at: "2026-02-01T00:00:00Z",
                items: { revenue: "1000" },
                item_sources: { revenue: "us-gaap:Revenue" },
                contract_version: "1.0.0",
              },
            ],
          }),
          { status: 200 },
        );
      }
      return new Response(
        JSON.stringify({
          check_id: "chk1",
          company_id: company.company_id,
          observation_id: "OBS-001",
          observation_version: "1.0.0",
          status: "none_found",
          checked_from: "2025-01-01",
          checked_to: "2026-01-01",
          checked_at: "2026-01-02T00:00:00Z",
          source: "SEC_EDGAR",
          events: [],
          contract_version: "1.0.0",
        }),
        { status: 200 },
      );
    });
    render(<StatementsScreen company={company} onBack={() => undefined} />);
    expect(await screen.findByText(/revenue: 1000 USD/)).toBeDefined();
    expect(screen.getByText(/None found in the data checked/)).toBeDefined();
  });

  test("empty statements and unchecked filing list stay honest", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/statements")) {
        return new Response(JSON.stringify({ company_id: company.company_id, statements: [] }), {
          status: 200,
        });
      }
      return new Response(
        JSON.stringify({
          check_id: null,
          company_id: company.company_id,
          observation_id: "OBS-001",
          observation_version: "1.0.0",
          status: "not_available",
          checked_from: null,
          checked_to: null,
          checked_at: null,
          source: "SEC_EDGAR",
          events: [],
          contract_version: "1.0.0",
        }),
        { status: 200 },
      );
    });
    render(<StatementsScreen company={company} onBack={() => undefined} />);
    expect(await screen.findByText(/no stored statements/)).toBeDefined();
    expect(screen.getByText(/has not been checked yet/)).toBeDefined();
    expect(screen.queryByText(/None found/)).toBeNull();
  });
});
