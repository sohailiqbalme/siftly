import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import "../../i18n";
import { DocsScreen } from "./DocsScreen";

describe("DocsScreen", () => {
  afterEach(() => {
    cleanup();
  });

  test("shows all 26 formulas, all 8 risk rules, limits and references", () => {
    render(<DocsScreen />);
    expect(screen.getByText("Documentation")).toBeDefined();
    expect(screen.getByText("Formula catalogue")).toBeDefined();
    expect(screen.getByText("Risk rules")).toBeDefined();
    const articles = document.querySelectorAll("article");
    expect(articles).toHaveLength(34);
    expect(screen.getByText(/Revenue growth/)).toBeDefined();
    expect(screen.getByText(/\(Revenue this period - Revenue last period\)/)).toBeDefined();
    expect(screen.getByText(/Liquidity risk/)).toBeDefined();
    expect(screen.getByText(/RULE-001/)).toBeDefined();
    expect(screen.getAllByText(/Config value, provisional/)).toHaveLength(5);
    expect(screen.getByText("Limits")).toBeDefined();
    expect(
      screen.getByText("Educational decision-support tool only — not regulated investment advice."),
    ).toBeDefined();
    expect(screen.getByText("References")).toBeDefined();
    expect(screen.getAllByText(/SEC beginners' guide/)).toHaveLength(2);
  });
});
