import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { AppFooter } from "./AppFooter";
import { BrandLockup } from "./LeafMark";

initI18n();

describe("AppFooter and brand lockup", () => {
  afterEach(cleanup);

  test("compact footer carries the educational notice and legal links without project identity", () => {
    const onNavigate = vi.fn();
    render(<AppFooter onNavigate={onNavigate} />);
    const footer = screen.getByRole("contentinfo");
    expect(
      within(footer).getByText("Educational only · Verify figures in the source filing."),
    ).toBeDefined();
    fireEvent.click(within(footer).getByRole("link", { name: "Privacy" }));
    expect(onNavigate).toHaveBeenCalledWith("legal-privacy");
    expect(footer.textContent).not.toMatch(/IIUI|F-23-020/);
  });

  test("marketing footer shows closing band, research columns, educational disclaimer, and theme/language controls", () => {
    const onNavigate = vi.fn();
    const onToggleTheme = vi.fn();
    render(
      <AppFooter
        variant="marketing"
        theme="dark"
        onToggleTheme={onToggleTheme}
        onNavigate={onNavigate}
      />,
    );
    const footer = screen.getByRole("contentinfo");
    expect(within(footer).getByText(/Educational decision-support tool only/)).toBeDefined();
    expect(within(footer).getByText(/Stock research for curious investors/)).toBeDefined();
    fireEvent.click(within(footer).getByRole("link", { name: "Peers" }));
    expect(onNavigate).toHaveBeenCalledWith("peers");
    expect(footer.textContent).not.toMatch(/IIUI|F-23-020/);
  });

  test("lockup shows leaf, wordmark and tagline with no project identity", () => {
    render(<BrandLockup />);
    expect(screen.getByText("Siftly")).toBeDefined();
    expect(screen.getByText("Company figures you can check")).toBeDefined();
    expect(document.body.textContent).not.toMatch(/IIUI|F-23-020/);
  });
});
