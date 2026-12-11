import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import { en, ur } from "@siftly/i18n";
import { LegalScreen, type LegalPage } from "./LegalScreen";

type LegalShape = {
  privacy: { sections: { heading: string; body: string }[] };
  terms: { sections: { heading: string; body: string }[] };
  disclosures: { sections: { heading: string; body: string }[] };
};
const enLegal = (en as { legal: LegalShape }).legal;
const urLegal = (ur as { legal: LegalShape }).legal;

describe("LegalScreen", () => {
  afterEach(async () => {
    cleanup();
    await i18n.changeLanguage("en");
  });

  test("privacy page: left nav with active pill, last-updated date, truthful behaviour sections", () => {
    const onNavigate = vi.fn();
    render(<LegalScreen page="privacy" onNavigate={onNavigate} />);

    const nav = screen.getByRole("navigation", { name: "Legal pages" });
    const navButtons = within(nav).getAllByRole("button");
    expect(navButtons.map((button) => button.textContent)).toEqual([
      "Privacy",
      "Terms",
      "Disclosures",
    ]);
    expect(navButtons[0].getAttribute("aria-current")).toBe("page");
    expect(navButtons[1].getAttribute("aria-current")).toBeNull();
    fireEvent.click(navButtons[1]);
    expect(onNavigate).toHaveBeenCalledWith("legal-terms");
    fireEvent.click(navButtons[2]);
    expect(onNavigate).toHaveBeenCalledWith("legal-disclosures");

    expect(screen.getByText("Last updated: 11 December 2026")).toBeDefined();
    // The facts the page must state plainly, as the system behaves today.
    expect(screen.getByText(/httpOnly cookie/)).toBeDefined();
    expect(screen.getByText(/no advertising cookies and no analytics/)).toBeDefined();
    expect(screen.getByText(/watchlist/)).toBeDefined();
    expect(screen.getByText(/Learn lesson progress/)).toBeDefined();
    expect(screen.getByText(/Login tokens are never stored in local storage/)).toBeDefined();
    expect(screen.getByText(/No personal data is sent to a language model/)).toBeDefined();
    expect(screen.getByText(/built-in test components/)).toBeDefined();
    expect(screen.getByText(/Email delivery is not connected yet/)).toBeDefined();
    expect(screen.getByText(/audit log entries described above are kept/)).toBeDefined();
    expect(screen.getByText(/Argon2id/)).toBeDefined();
  });

  test("terms and disclosures state the educational limits and the missing sources", () => {
    const { unmount } = render(<LegalScreen page="terms" onNavigate={vi.fn()} />);
    expect(screen.getByText(/no buy, sell or hold advice/)).toBeDefined();
    expect(screen.getByText(/show as Not available rather than guessing/)).toBeDefined();
    expect(screen.getByText(/built-in test components/)).toBeDefined();
    unmount();

    render(<LegalScreen page="disclosures" onNavigate={vi.fn()} />);
    expect(screen.getAllByText(/not regulated investment advice/).length).toBeGreaterThan(0);
    expect(screen.getByText(/SEC EDGAR/)).toBeDefined();
    expect(screen.getByText(/BLS, BEA and Treasury/)).toBeDefined();
    expect(screen.getByText(/marked provisional/)).toBeDefined();
    expect(screen.getByText(/illustrative numbers for an example company/)).toBeDefined();
    expect(screen.getByText(/they do not predict future results/)).toBeDefined();
  });

  test("EN and UR legal pages line up section by section, with no banned identity or source names", () => {
    const pages: LegalPage[] = ["privacy", "terms", "disclosures"];
    for (const page of pages) {
      expect(urLegal[page].sections).toHaveLength(enLegal[page].sections.length);
      for (const section of [...enLegal[page].sections, ...urLegal[page].sections]) {
        expect(section.heading.length).toBeGreaterThan(0);
        expect(section.body.length).toBeGreaterThan(0);
      }
    }
    const allText = JSON.stringify([enLegal, urLegal]);
    for (const banned of ["IIUI", "F-23-020", "FRED", "supervisor"]) {
      expect(allText).not.toContain(banned);
    }
  });

  test("Urdu privacy page renders in Urdu with the Urdu date", async () => {
    await i18n.changeLanguage("ur");
    render(<LegalScreen page="privacy" onNavigate={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "رازداری" })).toBeDefined();
    expect(screen.getByText(/11 دسمبر 2026/)).toBeDefined();
  });
});
