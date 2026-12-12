import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { CommandPalette } from "./CommandPalette";
import { Sidebar } from "./Sidebar";
import { hashForView, parseHash } from "./views";

initI18n();

describe("v6 shell", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  test("hash routing covers every v6 view and the company ticker", () => {
    expect(parseHash("")).toEqual({ view: "landing", ticker: null });
    expect(parseHash("#/market").view).toBe("market");
    expect(parseHash("#/legal/privacy").view).toBe("legal-privacy");
    expect(parseHash("#/company/test")).toEqual({ view: "company", ticker: "TEST" });
    expect(parseHash("#/nope").view).toBe("not-found");
    expect(hashForView("company", "test")).toBe("#/company/TEST");
    expect(hashForView("legal-terms")).toBe("#/legal/terms");
  });

  test("sidebar shows DESK/LEARN nav and honest watchlist prices", () => {
    const onNavigate = vi.fn();
    const onSelectCompany = vi.fn();
    render(
      <Sidebar
        view="market"
        user={null}
        watchlist={["TEST"]}
        onNavigate={onNavigate}
        onSelectCompany={onSelectCompany}
      />,
    );
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    for (const label of [
      "Market",
      "Peers",
      "Companies",
      "Assistant",
      "Saved",
      "Learn",
      "Sources",
      "Documentation",
      "Settings",
    ]) {
      expect(within(nav).getByRole("button", { name: new RegExp(label) })).toBeDefined();
    }
    expect(within(nav).getByText("Price not available")).toBeDefined();
    expect(within(nav).getByText("Saved on this device only.")).toBeDefined();
    fireEvent.click(within(nav).getByRole("button", { name: /TEST/ }));
    expect(onSelectCompany).toHaveBeenCalledWith("TEST");
    expect(document.body.textContent).not.toMatch(/IIUI|F-23-020/);
  });

  test("command palette jumps to a page and asks the assistant", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ companies: [] }), { status: 200 }),
    );
    const onNavigate = vi.fn();
    const onAsk = vi.fn();
    const onClose = vi.fn();
    render(
      <CommandPalette
        onClose={onClose}
        onNavigate={onNavigate}
        onSelectCompany={vi.fn()}
        onAsk={onAsk}
      />,
    );
    const dialog = screen.getByRole("dialog", { name: "Command palette" });
    fireEvent.click(within(dialog).getByRole("button", { name: /^Peers/ }));
    expect(onNavigate).toHaveBeenCalledWith("peers");
    expect(onClose).toHaveBeenCalled();

    render(
      <CommandPalette
        onClose={vi.fn()}
        onNavigate={vi.fn()}
        onSelectCompany={vi.fn()}
        onAsk={onAsk}
      />,
    );
    const input = screen.getAllByPlaceholderText(/Search companies, jump to a page/)[1];
    fireEvent.change(input, { target: { value: "What is debt?" } });
    fireEvent.click(
      await screen.findByRole("button", { name: /Ask the assistant: What is debt\?/ }),
    );
    expect(onAsk).toHaveBeenCalledWith("What is debt?");
  });

  test("command palette Esc closes", () => {
    const onClose = vi.fn();
    render(
      <CommandPalette
        onClose={onClose}
        onNavigate={vi.fn()}
        onSelectCompany={vi.fn()}
        onAsk={vi.fn()}
      />,
    );
    fireEvent.keyDown(screen.getByLabelText("Open search"), { key: "Escape" });
    expect(onClose).toHaveBeenCalled();
  });
});
