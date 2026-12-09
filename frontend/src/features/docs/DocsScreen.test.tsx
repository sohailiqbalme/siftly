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
    // The contents list links to the formula and rule sections and to every
    // formula and rule, so the section headings appear twice (link + heading).
    expect(screen.getAllByText("Formula catalogue")).toHaveLength(2);
    expect(screen.getAllByText("Risk rules")).toHaveLength(2);
    const articles = document.querySelectorAll("article");
    expect(articles).toHaveLength(34);
    expect(screen.getAllByText(/Revenue growth/)).toHaveLength(2);
    expect(screen.getByText(/\(Revenue this period - Revenue last period\)/)).toBeDefined();
    expect(screen.getAllByText(/Liquidity risk/)).toHaveLength(2);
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
