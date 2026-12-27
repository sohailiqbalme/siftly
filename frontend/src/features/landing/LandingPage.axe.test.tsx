import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { LandingPage } from "./LandingPage";

const i18n = initI18n();

/**
 * Fixtures are synthetic test numbers only — invented here for the test,
 * never real data and never brief section-5 numbers.
 */
const APPLE = {
  company_id: "c-aapl",
  name: "Apple Inc.",
  sector: "Technology",
  market_code: "US",
  fiscal_year_end_month: 9,
  external_ids: { ticker: "AAPL", sec_cik: "0000320193" },
  contract_version: "1.0.0",
};

const STATEMENTS = {
  statements: [
    {
      statement_id: "st-2025",
      filing_type: "10-K",
      period_end: "2025-09-30",
      period_type: "annual",
      currency: "USD",
      provider: "SEC EDGAR",
      filing_reference: "https://www.sec.gov/Archives/edgar/data/320193/2025-10k.htm",
      filed_at: "2025-11-01T00:00:00Z",
      supersedes_statement_id: null,
      items: { revenue: "120000", net_income: "24000", debt: "50000", equity: "100000" },
    },
    {
      statement_id: "st-2024",
      filing_type: "10-K",
      period_end: "2024-09-30",
      period_type: "annual",
      currency: "USD",
      provider: "SEC EDGAR",
      filing_reference: "https://www.sec.gov/Archives/edgar/data/320193/2024-10k.htm",
      filed_at: "2024-11-01T00:00:00Z",
      supersedes_statement_id: null,
      items: { revenue: "100000", net_income: "20000", debt: "45000", equity: "95000" },
    },
  ],
};

const REPORT = {
  report_id: "r-aapl",
  company_id: "c-aapl",
  created_at: "2026-12-10T00:00:00Z",
  metrics: {
    status: "available",
    reason: "",
    results: [
      {
        metric_id: "MET-011",
        name: "Debt to equity",
        company_id: "c-aapl",
        period_end: "2025-09-30",
        period_type: "annual",
        status: "computed",
        value: "0.5",
        unit: "x",
        reason: "",
        version: "1",
        evidence: {
          source: "SEC EDGAR",
          filing_or_field: "10-K",
          formula: "total_debt / total_equity",
          inputs: { total_debt: "50000", total_equity: "100000" },
        },
        contract_version: "1.0.0",
      },
    ],
    chart_series: [{ metric_id: "MET-011", values: [0.4, 0.45, 0.5] }],
  },
  findings: { status: "available", reason: "", results: [] },
  peers: { status: "available", reason: "", comparison: null },
  data_quality: { status: "available", reason: "", provenance_complete: true },
  contract_version: "1.0.0",
};

const COMPARISON = {
  comparisons: [
    {
      metric_id: "MET-011",
      name: "Debt to equity",
      peer_values: [{ ticker: "MSFT", value: 0.7 }],
      peer_median: 0.6,
      peer_min: 0.3,
      peer_max: 0.9,
      period_end: "2025-09-30",
      evidence: { source: "SEC EDGAR", filing_or_field: "10-K", formula: "", inputs: {} },
    },
  ],
};

afterEach(async () => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  document.documentElement.dir = "ltr";
  document.documentElement.lang = "en";
  await i18n.changeLanguage("en");
});

describe("LandingPage axe F38 multi-state accessibility checks", () => {
  // axe.run in jsdom inspects rendered DOM landmarks, headings, controls, and ARIA across states.
  // CSS rendered colour contrast is verified separately in tokens.test.ts and Chromium E2E.
  test("populated Concept A hero and opened EvidenceDrawer have no axe violations", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/acquisition/companies/candidates")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              prototype_test_set: ["AAPL"],
              sectors: { Technology: ["AAPL", "MSFT"] },
            }),
          };
        }
        if (url.includes("/acquisition/companies/search")) {
          return { ok: true, status: 200, json: async () => ({ companies: [APPLE] }) };
        }
        if (url.includes("/statements")) {
          return { ok: true, status: 200, json: async () => STATEMENTS };
        }
        if (url.includes("/evidence/companies/")) {
          return { ok: true, status: 200, json: async () => REPORT };
        }
        if (url.includes("/peers/companies/")) {
          return { ok: true, status: 200, json: async () => COMPARISON };
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    const { fireEvent } = await import("@testing-library/react");
    render(<LandingPage user={null} onNavigate={() => undefined} />);
    expect(
      await screen.findByRole("heading", { level: 1, name: /Trace the\s+numbers\./ }),
    ).toBeDefined();
    expect(await screen.findByText("0.50×")).toBeDefined();

    const populatedResults = await axe.run(document.body, {
      rules: { "color-contrast": { enabled: false } },
    });
    expect(populatedResults.violations).toEqual([]);

    fireEvent.click(screen.getByRole("button", { name: "See the evidence" }));
    expect(await screen.findByRole("dialog", { name: /Trace|Evidence/i })).toBeDefined();

    const drawerResults = await axe.run(document.body, {
      rules: { "color-contrast": { enabled: false } },
    });
    expect(drawerResults.violations).toEqual([]);
  }, 20000);

  test("educational/retry state and Urdu RTL layout have no axe violations", async () => {
    document.documentElement.dir = "rtl";
    document.documentElement.lang = "ur";
    await i18n.changeLanguage("ur");
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 503,
        json: async () => ({ code: "unavailable", message: "Service unavailable" }),
      })),
    );
    render(<LandingPage user={null} onNavigate={() => undefined} />);
    expect(await screen.findByRole("button", { name: i18n.t("common.retry") })).toBeDefined();
    expect(document.documentElement.dir).toBe("rtl");

    const urResults = await axe.run(document.body, {
      rules: { "color-contrast": { enabled: false } },
    });
    expect(urResults.violations).toEqual([]);
  }, 20000);
});
