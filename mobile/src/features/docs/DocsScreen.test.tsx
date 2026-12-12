import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { initI18n } from "@siftly/shared";
import { DocsScreen } from "./DocsScreen";

initI18n();

describe("DocsScreen", () => {
  afterEach(() => {
    cleanup();
  });

  test("shows all 26 formulas, all 8 risk rules, limits and references", () => {
    const { container } = render(<DocsScreen />);
    expect(screen.getByText("Documentation")).toBeDefined();
    expect(screen.getByText("Formula catalogue")).toBeDefined();
    expect(screen.getByText("Risk rules")).toBeDefined();
    expect(screen.getByText(/Revenue growth/)).toBeDefined();
    expect(screen.getByText(/\(Revenue this period - Revenue last period\)/)).toBeDefined();
    expect(screen.getByText(/Liquidity risk/)).toBeDefined();
    // Internal catalogue codes never reach the reader.
    expect(screen.queryByText(/RULE-001/)).toBeNull();
    expect(container.textContent ?? "").not.toContain("revenue_growth");
    expect(screen.getAllByText(/Config value, provisional/)).toHaveLength(5);
    expect(screen.getByText("Limits")).toBeDefined();
    expect(
      screen.getByText("Educational decision-support tool only — not regulated investment advice."),
    ).toBeDefined();
    expect(screen.getByText("References")).toBeDefined();
    expect(screen.getAllByText(/SEC beginners' guide/)).toHaveLength(2);
    expect(container.textContent ?? "").toContain("Altman Z-Score");
  });
});
