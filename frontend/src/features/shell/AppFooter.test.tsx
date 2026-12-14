import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { AppFooter } from "./AppFooter";
import { BrandLockup } from "./LeafMark";

initI18n();

describe("AppFooter and brand lockup", () => {
  afterEach(cleanup);

  test("footer carries the educational notice, sign-off and legal links", () => {
    const onNavigate = vi.fn();
    render(<AppFooter onNavigate={onNavigate} />);
    const footer = screen.getByRole("contentinfo");
    expect(
      within(footer).getByText(
        "Educational decision-support tool only — not regulated investment advice.",
      ),
    ).toBeDefined();
    expect(within(footer).getByText(/not investment advice/)).toBeDefined();
    expect(within(footer).getByText(/Read the filing · Trust the evidence/)).toBeDefined();
    fireEvent.click(within(footer).getByRole("button", { name: "Privacy" }));
    expect(onNavigate).toHaveBeenCalledWith("legal-privacy");
    expect(footer.textContent).not.toMatch(/IIUI|F-23-020/);
  });

  test("lockup shows leaf, wordmark and tagline with no project identity", () => {
    render(<BrandLockup />);
    expect(screen.getByText("Siftly")).toBeDefined();
    expect(screen.getByText("Company figures you can check")).toBeDefined();
    expect(document.body.textContent).not.toMatch(/IIUI|F-23-020/);
  });
});
