import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import "../../i18n";
import { DocsScreen } from "./DocsScreen";

describe("DocsScreen", () => {
  afterEach(() => {
    cleanup();
  });

  test("shows the five-section left nav, all 26 formulas in 8 groups, all 8 risk rules, limits and references", () => {
    const onBack = vi.fn();
    render(<DocsScreen onBack={onBack} />);

    expect(screen.getByText("Documentation")).toBeDefined();

    // Back button calls onBack.
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(onBack).toHaveBeenCalledTimes(1);

    // The left nav links to the five sections and nothing else.
    const nav = screen.getByRole("navigation");
    const navLinks = within(nav).getAllByRole("link");
    expect(navLinks).toHaveLength(5);
    expect(navLinks.map((link) => link.getAttribute("href"))).toEqual([
      "#docs-how",
      "#docs-formulas",
      "#docs-risk-rules",
      "#docs-limits",
      "#docs-references",
    ]);
    expect(navLinks.map((link) => link.textContent)).toEqual([
      "How the system works",
      "Formula catalogue",
      "Risk rules",
      "Limits",
      "References",
    ]);

    // Every section exists with its heading.
    expect(document.querySelector("#docs-how")).toBeDefined();
    expect(document.querySelector("#docs-formulas")).toBeDefined();
    expect(document.querySelector("#docs-risk-rules")).toBeDefined();
    expect(document.querySelector("#docs-limits")).toBeDefined();
    expect(document.querySelector("#docs-references")).toBeDefined();

    // The pipeline steps, unchanged from i18n: five steps, with Evidence
    // and Explanation as one step (both sentences kept word for word).
    const pipelineItems = document.querySelectorAll("#docs-how ol li");
    expect(pipelineItems).toHaveLength(5);
    expect(screen.getByText(/Data: filings and market data/)).toBeDefined();
    expect(screen.getByText(/Validation: every value is checked/)).toBeDefined();
    expect(screen.getByText(/Metrics: 26 formulas are calculated/)).toBeDefined();
    expect(screen.getByText(/Risk and peers: 8 risk rules run/)).toBeDefined();
    expect(screen.getByText(/Evidence: every figure carries its provenance/)).toBeDefined();
    expect(screen.getByText(/Explanation: the assistant explains/)).toBeDefined();

    // All 26 formulas, in 8 named groups, with wording unchanged from i18n.
    const articles = document.querySelectorAll("article");
    expect(articles).toHaveLength(34);
    const groups = document.querySelectorAll("[data-group]");
    expect(groups).toHaveLength(8);
    expect(
      Array.from(
        document.querySelectorAll("#docs-formulas > div > h4"),
        (heading) => heading.textContent,
      ),
    ).toEqual([
      "Growth",
      "Profitability",
      "Liquidity",
      "Leverage",
      "Cash flow",
      "Efficiency",
      "Valuation",
      "Named models",
    ]);
    expect(Array.from(groups, (group) => group.querySelectorAll("article").length)).toEqual([
      2, 6, 2, 3, 3, 3, 4, 3,
    ]);
    expect(screen.getByText(/\(Revenue this period - Revenue last period\)/)).toBeDefined();
    expect(screen.getByText(/Revenue rose from \$900m to \$1,000m/)).toBeDefined();
    expect(screen.getByText(/Gross profit \/ Revenue/)).toBeDefined();
    expect(screen.getByText(/Piotroski F-Score \(piotroski_f_score\)/)).toBeDefined();
    expect(screen.getByText(/Altman Z-Score \(altman_z_score\)/)).toBeDefined();
    expect(screen.getByText(/Sloan accrual ratio \(sloan_accrual_ratio\)/)).toBeDefined();
    for (const id of [
      "revenue_growth",
      "net_income_growth",
      "gross_margin",
      "operating_margin",
      "net_margin",
      "return_on_equity",
      "return_on_assets",
      "return_on_invested_capital",
      "current_ratio",
      "quick_ratio",
      "debt_to_equity",
      "debt_to_assets",
      "interest_coverage",
      "operating_cash_flow",
      "free_cash_flow",
      "free_cash_flow_margin",
      "asset_turnover",
      "inventory_turnover",
      "receivables_turnover",
      "price_to_earnings",
      "price_to_book",
      "ev_ebitda",
      "dividend_yield",
      "piotroski_f_score",
      "altman_z_score",
      "sloan_accrual_ratio",
    ]) {
      expect(document.querySelector(`#formula-${id}`)).toBeDefined();
    }

    // All 8 risk rules, unchanged from i18n.
    for (const id of [
      "RULE-001",
      "RULE-002",
      "RULE-003",
      "RULE-004",
      "RULE-005",
      "RULE-006",
      "RULE-007",
      "RULE-008",
    ]) {
      expect(document.querySelector(`#rule-${id}`)).toBeDefined();
    }
    expect(screen.getByText(/Liquidity risk \(RULE-001\)/)).toBeDefined();
    expect(screen.getByText(/Data quality \(RULE-008\)/)).toBeDefined();

    // Thresholds are shown as current config values labelled provisional.
    expect(screen.getAllByText(/Config value, provisional/)).toHaveLength(5);
    expect(screen.getAllByText(/No threshold. The test is a direction check./)).toHaveLength(3);

    // "Limits" and "References" each appear twice: nav link + section heading.
    expect(screen.getAllByText("Limits")).toHaveLength(2);
    expect(
      screen.getByText("Educational decision-support tool only — not regulated investment advice."),
    ).toBeDefined();
    expect(screen.getAllByText("References")).toHaveLength(2);
    // "SEC beginners' guide" appears in a formula source and in references.
    expect(screen.getAllByText(/SEC beginners' guide/)).toHaveLength(2);
  });
});
