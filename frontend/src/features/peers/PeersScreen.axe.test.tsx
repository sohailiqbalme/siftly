import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { PeersScreen } from "./PeersScreen";

const i18n = initI18n();

/**
 * Fixtures are synthetic test numbers only — invented here for the test,
 * never real data and never brief section-5 numbers.
 */
const COMPANY = {
  company_id: "c-syn1",
  name: "Synthetic One",
  sector: "Synthetic Sector",
  market_code: "US",
  fiscal_year_end_month: 12,
  external_ids: { ticker: "SYN1", sec_cik: "0000000001" },
  contract_version: "1.0.0",
};

const REPORT = {
  report_id: "r-syn1",
  company_id: "c-syn1",
  created_at: "2026-12-10T00:00:00Z",
  metrics: {
    status: "available",
    reason: "",
    results: [
      { metric_id: "MET-025", status: "computed", value: 2.5 },
      { metric_id: "MET-008", status: "computed", value: 0.35 },
      { metric_id: "MET-020", status: "computed", value: 12.5 },
      { metric_id: "MET-001", status: "computed", value: 0.07 },
      { metric_id: "MET-011", status: "computed", value: 0.9 },
    ],
    chart_series: [],
  },
  findings: { status: "available", reason: "", results: [] },
  peers: { status: "available", reason: "", comparison: null },
  data_quality: { status: "available", reason: "", provenance_complete: true },
  contract_version: "1.0.0",
};

const COMPARISONS = {
  comparisons: [
    {
      metric_id: "MET-025",
      name: "Altman Z-Score",
      peer_values: [
        { ticker: "PEER-A", value: 1.1 },
        { ticker: "PEER-B", value: 2.2 },
        { ticker: "PEER-C", value: 3.3 },
      ],
      peer_median: 2.2,
      peer_min: 1.1,
      peer_max: 3.3,
    },
    {
      metric_id: "MET-008",
      name: "Return on Capital",
      peer_values: [
        { ticker: "PEER-A", value: 0.2 },
        { ticker: "PEER-B", value: 0.3 },
        { ticker: "PEER-C", value: 0.4 },
      ],
      peer_median: 0.3,
      peer_min: 0.2,
      peer_max: 0.4,
    },
    {
      metric_id: "MET-020",
      name: "P/E",
      peer_values: [
        { ticker: "PEER-A", value: 8.8 },
        { ticker: "PEER-B", value: 11.6 },
        { ticker: "PEER-C", value: 14.4 },
      ],
      peer_median: 11.6,
      peer_min: 8.8,
      peer_max: 14.4,
    },
    {
      metric_id: "MET-001",
      name: "Revenue Growth (5Y)",
      peer_values: [
        { ticker: "PEER-A", value: 0.03 },
        { ticker: "PEER-B", value: 0.06 },
        { ticker: "PEER-C", value: 0.09 },
      ],
      peer_median: 0.06,
      peer_min: 0.03,
      peer_max: 0.09,
    },
    {
      metric_id: "MET-011",
      name: "Debt / Equity",
      peer_values: [
        { ticker: "PEER-A", value: 0.5 },
        { ticker: "PEER-B", value: 1.0 },
        { ticker: "PEER-C", value: 1.5 },
      ],
      peer_median: 1.0,
      peer_min: 0.5,
      peer_max: 1.5,
    },
  ],
};

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/v1/acquisition/companies/candidates") {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            prototype_test_set: ["SYN1"],
            sectors: { "Synthetic Sector": ["SYN1"] },
          }),
        };
      }
      if (url.startsWith("/api/v1/acquisition/companies/search")) {
        return { ok: true, status: 200, json: async () => ({ companies: [COMPANY] }) };
      }
      if (url.startsWith("/api/v1/evidence/companies/")) {
        return { ok: true, status: 200, json: async () => REPORT };
      }
      if (url.startsWith("/api/v1/peers/companies/")) {
        return { ok: true, status: 200, json: async () => COMPARISONS };
      }
      throw new Error(`Unexpected fetch: ${url}`);
    }),
  );
});

afterEach(async () => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  await i18n.changeLanguage("en");
});

describe("PeersScreen axe smoke test", () => {
  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("peers screen with values has no axe violations", async () => {
    render(
      <PeersScreen
        watchlist={[]}
        onToggleWatchlist={() => undefined}
        onAskQuestion={() => undefined}
        onSelectCompany={() => undefined}
      />,
    );
    // The heading appears after several mocked fetches; under load the
    // default 1s findBy timeout flakes, so wait longer. Same assertion.
    expect(
      await screen.findByRole("heading", { name: "Altman Z-Score" }, { timeout: 10000 }),
    ).toBeDefined();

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
