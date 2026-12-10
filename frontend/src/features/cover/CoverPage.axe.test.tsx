import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import { CoverPage } from "./CoverPage";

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

const REPORT = {
  report_id: "r-aapl",
  company_id: "c-aapl",
  created_at: "2026-12-10T00:00:00Z",
  metrics: {
    status: "available",
    reason: "",
    results: [{ metric_id: "altman_z", status: "computed", value: 2.5 }],
    chart_series: [{ metric_id: "altman_z", values: [2.1, 2.2, 2.3, 2.4, 2.5] }],
  },
  findings: { status: "available", reason: "", results: [] },
  peers: { status: "available", reason: "", comparison: null },
  data_quality: { status: "available", reason: "", provenance_complete: true },
  contract_version: "1.0.0",
};

const COMPARISON = {
  comparisons: [
    {
      metric_id: "altman_z",
      name: "Altman Z-Score",
      peer_values: [{ ticker: "MSFT", value: 2.0 }],
      peer_median: 2.0,
      peer_min: 2.0,
      peer_max: 2.0,
    },
  ],
};

afterEach(async () => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  await i18n.changeLanguage("en");
});

describe("CoverPage axe smoke test", () => {
  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("cover page with a live number line has no axe violations", async () => {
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
        if (url.includes("/evidence/companies/")) {
          return { ok: true, status: 200, json: async () => REPORT };
        }
        if (url.includes("/peers/companies/")) {
          return { ok: true, status: 200, json: async () => COMPARISON };
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    render(
      <CoverPage
        user={null}
        onGoToLogin={() => undefined}
        onGoToRegister={() => undefined}
        onGoToSearch={() => undefined}
        onGoToDocs={() => undefined}
      />,
    );
    expect(await screen.findByText("See what the numbers actually say.")).toBeDefined();
    // Let the live number line settle before running axe. The value
    // appears twice: the visible number line and the visually-hidden
    // peer table cell.
    expect(await screen.findAllByText("2.5")).toHaveLength(2);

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
