import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { DocsScreen } from "./DocsScreen";

initI18n();

describe("DocsScreen", () => {
  afterEach(() => {
    cleanup();
  });

  test("shows the six-section left nav, all 26 formulas in 8 groups, all 8 risk rules, limits, references and glossary", () => {
    const onBack = vi.fn();
    render(<DocsScreen onBack={onBack} />);

    expect(screen.getByText("Documentation")).toBeDefined();

    // Back button calls onBack.
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(onBack).toHaveBeenCalledTimes(1);

    // The left nav scrolls to the six sections and nothing else. The
    // entries are buttons, not hash links: routing is hash-based, so a
    // "#docs-..." link would navigate away from this page.
    const nav = screen.getByRole("navigation");
    expect(within(nav).queryAllByRole("link")).toHaveLength(0);
    const navButtons = within(nav).getAllByRole("button");
    expect(navButtons).toHaveLength(6);
    expect(navButtons.map((button) => button.textContent)).toEqual([
      "How the system works",
      "Formula catalogue",
      "Risk rules",
      "Limits",
      "References",
      "Glossary",
    ]);

    // Every section exists with its heading.
    expect(document.querySelector("#docs-how")).toBeDefined();
    expect(document.querySelector("#docs-formulas")).toBeDefined();
    expect(document.querySelector("#docs-risk-rules")).toBeDefined();
    expect(document.querySelector("#docs-limits")).toBeDefined();
    expect(document.querySelector("#docs-references")).toBeDefined();
    expect(document.querySelector("#docs-glossary")).toBeDefined();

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
        document.querySelectorAll("#docs-formulas > div > h3"),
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
    expect(screen.getAllByText("Piotroski F-Score").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Altman Z-Score").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Sloan accrual ratio").length).toBeGreaterThan(0);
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
      "liquidity-risk",
      "profitability-risk",
      "leverage-risk",
      "free-cash-flow-risk",
      "margin-pressure",
      "profit-up-cash-down",
      "sales-up-cash-down",
      "data-quality",
    ]) {
      expect(document.querySelector(`#rule-${id}`)).toBeDefined();
    }
    expect(screen.getAllByText("Liquidity risk").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Data quality").length).toBeGreaterThan(0);

    // Thresholds are shown as current config values labelled provisional.
    expect(screen.getAllByText(/Config value, provisional/)).toHaveLength(5);
    expect(screen.getAllByText(/No threshold. The test is a direction check./)).toHaveLength(3);

    // "Limits" and "References" each appear twice: nav entry + section heading.
    expect(screen.getAllByText("Limits")).toHaveLength(2);
    expect(
      screen.getByText("Educational decision-support tool only — not regulated investment advice."),
    ).toBeDefined();
    expect(screen.getAllByText("References")).toHaveLength(2);
    // "SEC beginners' guide" appears in a formula source and in references.
    expect(screen.getAllByText(/SEC beginners' guide/)).toHaveLength(2);

    // Glossary: all 26 formula terms and 8 risk-rule terms are tappable,
    // and a tapped term shows its catalogue definition unchanged.
    const glossary = document.querySelector("#docs-glossary") as HTMLElement;
    expect(within(glossary).getAllByRole("button")).toHaveLength(34);
    fireEvent.click(within(glossary).getByRole("button", { name: "Net margin" }));
    expect(
      within(glossary).getByText(/left as profit after all costs, interest and tax/),
    ).toBeDefined();
    fireEvent.click(within(glossary).getByRole("button", { name: "Data quality" }));
    expect(
      within(glossary).getByText(
        /data behind a metric or a rule is missing, stale or inconsistent/,
      ),
    ).toBeDefined();
  });
});
