import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import { CompanyReportScreen } from "./CompanyReportScreen";

// All fixtures below are synthetic test data only (fictional company
// "SYN", invented figures). They never stand in for real backend values.

const SYN_COMPANY = {
  company_id: "c-syn",
  name: "Synthetic Test Company",
  sector: "Synthetic Sector",
  market_code: "US",
  fiscal_year_end_month: 12,
  external_ids: { ticker: "SYN", sec_cik: "0000000000" },
  contract_version: "1.0.0",
};

function reportFixture(chartValues: (string | null)[]) {
  return {
    report_id: "r-syn",
    company_id: "c-syn",
    created_at: "2026-12-10T00:00:00Z",
    metrics: {
      status: "available",
      reason: "",
      results: [
        {
          metric_id: "MET-SYN",
          name: "Debt-to-equity",
          company_id: "c-syn",
          period_end: "2025-12-31",
          status: "computed",
          value: "12.5",
          unit: "",
          reason: "",
          version: "1",
          evidence: {
            source: "SEC EDGAR",
            filing_or_field: "10-K",
            formula: "debt / equity",
            inputs: {},
          },
          contract_version: "1.0.0",
        },
      ],
      chart_series: [
        {
          metric_id: "MET-SYN",
          name: "Debt-to-equity",
          unit: "",
          values: chartValues,
        },
      ],
    },
    findings: { status: "available", reason: "", results: [] },
    peers: { status: "available", reason: "", comparison: null },
    data_quality: { status: "available", reason: "", provenance_complete: true },
    contract_version: "1.0.0",
  };
}

const PEERS_FIXTURE = {
  comparison_id: "p-syn",
  target_company_id: "c-syn",
  peer_company_ids: ["c-peer1", "c-peer2"],
  comparisons: [
    {
      metric_id: "MET-SYN",
      name: "Debt-to-equity",
      target_company_id: "c-syn",
      target_position: "above_median",
      peer_median: "11.0",
      peer_min: "8.0",
      peer_max: "15.0",
      status: "comparable",
      reason: "",
      fiscal_year_mismatch_flagged: false,
      peer_values: [
        {
          company_id: "c-peer1",
          ticker: "PEER1",
          period_end: "2025-12-31",
          value: "9.5",
          status: "comparable",
          reason: "",
        },
        {
          company_id: "c-peer2",
          ticker: "PEER2",
          period_end: "2025-12-31",
          value: "13.5",
          status: "comparable",
          reason: "",
        },
      ],
      evidence: { source: "SEC EDGAR", filing_or_field: "10-K", formula: "", inputs: {} },
      contract_version: "1.0.0",
    },
  ],
  created_at: "2026-12-10T00:00:00Z",
  contract_version: "1.0.0",
};

function explainFixture(answerText: string, supported: boolean) {
  return {
    answer_text: answerText,
    mode: "deterministic_fallback",
    claims: [{ claim_text: "synthetic claim", supported, reason: "" }],
  };
}

describe("CompanyReportScreen axe smoke test", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("company report screen has no axe violations", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input: unknown) => {
      const url = String(input);
      if (url.includes("/acquisition/companies/search")) {
        return Promise.resolve(
          new Response(JSON.stringify({ companies: [SYN_COMPANY] }), { status: 200 }),
        );
      }
      if (url.includes("/explain/companies/")) {
        return Promise.resolve(
          new Response(JSON.stringify(explainFixture("Synthetic summary.", true)), {
            status: 200,
          }),
        );
      }
      if (url.includes("/peers/companies/")) {
        return Promise.resolve(
          new Response(JSON.stringify(PEERS_FIXTURE), { status: 200 }),
        );
      }
      if (url.includes("/evidence/companies/")) {
        return Promise.resolve(
          new Response(JSON.stringify(reportFixture(["10.0", "11.0", "12.0"])), {
            status: 200,
          }),
        );
      }
      return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
    });
    // The app renders screens inside <main>; the landmark keeps axe's
    // region rule honest, as on the real page.
    render(
      <main>
        <CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />
      </main>,
    );
    expect(await screen.findByText("SYN")).toBeDefined();

    // jsdom cannot compute rendered colours, so colour contrast is checked
    // in a real browser, not here.
    const results = await axe.run(document.body, {
      rules: {
        "color-contrast": { enabled: false },
      },
    });
    expect(results.violations).toEqual([]);
  }, 15000);
});
