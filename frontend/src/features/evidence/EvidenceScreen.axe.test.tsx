import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Company } from "../../api/apiClient";
import "../../i18n";
import i18n from "../../i18n";
import { EvidenceScreen } from "./EvidenceScreen";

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
  inputs: { revenue: "1000", gross_profit: "400" },
  timestamp: "2026-12-09T00:00:00Z",
  version: "1.0.0",
  result: "0.400000",
  output_label: "system_calculated",
  contract_version: "1.0.0",
};

describe("EvidenceScreen axe smoke test", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("evidence screen fully loaded has no axe violations", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(testEvidence), { status: 200 }),
    );
    render(
      <EvidenceScreen
        company={testCompany}
        reportId="r-1"
        figureId="metric:gross_margin:2025-12-31"
        onBack={() => undefined}
      />,
    );
    expect(await screen.findByText("Figure evidence")).toBeDefined();
    expect(screen.getByText("TEST filing")).toBeDefined();
    expect(screen.getByText("System-calculated value")).toBeDefined();

    // jsdom cannot compute rendered colours, so colour contrast is checked
    // in a real browser, not here.
    const results = await axe.run(document.body, {
      rules: { "color-contrast": { enabled: false } },
    });
    expect(results.violations).toEqual([]);
  }, 15000);
});
