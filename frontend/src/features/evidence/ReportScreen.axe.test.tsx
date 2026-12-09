import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Company } from "../../api/apiClient";
import "../../i18n";
import i18n from "../../i18n";
import { ReportScreen } from "./ReportScreen";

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
  inputs: { revenue: "1000" },
  timestamp: "2026-12-09T00:00:00Z",
  version: "1.0.0",
  result: "0.400000",
  output_label: "system_calculated",
  contract_version: "1.0.0",
};

const report = {
  report_id: "r-1",
  company_id: "test-company-1",
  created_at: "2026-12-09T00:00:00Z",
  metrics: {
    status: "available",
    reason: "",
    results: [
      {
        metric_id: "gross_margin",
        name: "Gross margin",
        company_id: "test-company-1",
        period_end: "2025-12-31",
        status: "computed",
        value: "0.400000",
        unit: "ratio",
        reason: "",
        version: "1.0.0",
        evidence: testEvidence,
        contract_version: "1.0.0",
      },
    ],
    chart_series: [
      {
        metric_id: "gross_margin",
        name: "Gross margin",
        unit: "ratio",
        periods: ["2024", "2025"],
        values: ["0.350000", "0.400000"],
        labels: ["2024", "2025"],
      },
    ],
  },
  findings: {
    status: "available",
    reason: "",
    findings: [
      {
        finding_id: "f-1",
        rule_id: "RULE-001",
        name: "Liquidity risk",
        company_id: "test-company-1",
        period_end: "2025-12-31",
        label: "risk_finding",
        triggered: true,
        threshold_version: "1.0.0",
        reason: "TEST reason.",
        evidence: testEvidence,
        contract_version: "1.0.0",
      },
    ],
  },
  peers: {
    status: "available",
    reason: "",
    comparison: {
      comparison_id: "c-1",
      target_company_id: "test-company-1",
      peer_company_ids: ["test-company-2"],
      comparisons: [
        {
          metric_id: "gross_margin",
          name: "Gross margin",
          target_company_id: "test-company-1",
          target_position: "above_median",
          peer_median: "0.350000",
          peer_min: "0.200000",
          peer_max: "0.500000",
          status: "comparable",
          reason: "",
          fiscal_year_mismatch_flagged: false,
          peer_values: [],
          evidence: testEvidence,
          contract_version: "1.0.0",
        },
      ],
      created_at: "2026-12-09T00:00:00Z",
      contract_version: "1.0.0",
    },
  },
  data_quality: {
    status: "available",
    reason: "",
    report: null,
    provenance_gaps: [],
    provenance_complete: true,
  },
  contract_version: "1.0.0",
};

describe("ReportScreen axe smoke test", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("report screen fully loaded has no axe violations", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(report), { status: 200 }),
    );
    render(
      <ReportScreen
        company={testCompany}
        onOpenEvidence={() => undefined}
        onBack={() => undefined}
      />,
    );
    expect(await screen.findByText("Company report — TEST Company")).toBeDefined();
    expect(screen.getByText(/Liquidity risk/)).toBeDefined();

    // jsdom cannot compute rendered colours, so colour contrast is checked
    // in a real browser, not here.
    const results = await axe.run(document.body, {
      rules: { "color-contrast": { enabled: false } },
    });
    expect(results.violations).toEqual([]);
  }, 15000);
});
