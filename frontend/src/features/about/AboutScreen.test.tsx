import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { en, ur } from "@siftly/i18n";
import { AboutScreen } from "./AboutScreen";

const i18n = initI18n();

describe("AboutScreen", () => {
  afterEach(async () => {
    cleanup();
    await i18n.changeLanguage("en");
  });

  test("product, method, labelled targets and limits — no team or project identity", () => {
    const onNavigate = vi.fn();
    const { container } = render(<AboutScreen onNavigate={onNavigate} />);

    expect(screen.getByText("About Siftly")).toBeDefined();
    expect(screen.getByText("The product")).toBeDefined();
    expect(screen.getByText(/26 published formulas/)).toBeDefined();
    expect(screen.getByText("The method")).toBeDefined();
    expect(screen.getByText(/Data: filings and market data/)).toBeDefined();

    // Targets are labelled as targets, not results.
    expect(screen.getByText("Evaluation targets")).toBeDefined();
    expect(screen.getByText(/They are targets, not results/)).toBeDefined();
    expect(screen.getByText(/Calculation accuracy target/)).toBeDefined();
    expect(screen.getByText(/Speed target/)).toBeDefined();
    expect(screen.getByText(/Answer faithfulness target/)).toBeDefined();
    expect(screen.getByText(/Account security target/)).toBeDefined();

    expect(screen.getByText("Limits")).toBeDefined();
    expect(screen.getByText(/no ranking, no best company/)).toBeDefined();

    const text = container.textContent ?? "";
    for (const banned of ["IIUI", "F-23-020", "supervisor", "team", "FRED"]) {
      expect(text.toLowerCase()).not.toContain(banned.toLowerCase());
    }

    fireEvent.click(screen.getByRole("button", { name: /Open documentation/ }));
    expect(onNavigate).toHaveBeenCalledWith("docs");
    fireEvent.click(screen.getByRole("button", { name: /Disclosures/ }));
    expect(onNavigate).toHaveBeenCalledWith("legal-disclosures");
  });

  test("EN and UR targets line up and carry no banned identity", () => {
    const enAbout = (en as { about: { targets: string[] } }).about;
    const urAbout = (ur as { about: { targets: string[] } }).about;
    expect(enAbout.targets).toHaveLength(4);
    expect(urAbout.targets).toHaveLength(4);
    const allText = JSON.stringify([enAbout, urAbout]);
    for (const banned of ["IIUI", "F-23-020", "FRED"]) {
      expect(allText).not.toContain(banned);
    }
  });

  test("Urdu about page renders in Urdu", async () => {
    await i18n.changeLanguage("ur");
    render(<AboutScreen onNavigate={vi.fn()} />);
    expect(screen.getByText("Siftly کا تعارف")).toBeDefined();
    expect(screen.getByText("جانچ کے اہداف")).toBeDefined();
  });
});
