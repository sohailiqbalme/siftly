import { useRef, useState } from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { BottomNav } from "./BottomNav";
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
    // Retired demonstration bookmarks must land on the ordinary
    // not-found page and never grant access to a simulated surface.
    expect(parseHash("#/demo195/01").view).toBe("not-found");
    expect(parseHash("#/demo195/ADM-01").view).toBe("not-found");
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
    fireEvent.click(within(dialog).getByRole("option", { name: /^Peers/ }));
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
      await screen.findByRole("option", { name: /Ask the assistant: What is debt\?/ }),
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

  test("command palette traps Tab, restores focus on Esc, and tracks the active option", () => {
    const onNavigate = vi.fn();
    function Harness() {
      const [open, setOpen] = useState(false);
      return (
        <>
          <button type="button" onClick={() => setOpen(true)}>
            Open palette
          </button>
          {open ? (
            <CommandPalette
              onClose={() => setOpen(false)}
              onNavigate={onNavigate}
              onSelectCompany={vi.fn()}
              onAsk={vi.fn()}
            />
          ) : null}
        </>
      );
    }
    render(<Harness />);
    const opener = screen.getByRole("button", { name: "Open palette" });
    opener.focus();
    fireEvent.click(opener);
    const input = screen.getByRole("combobox", { name: "Open search" });
    expect(document.activeElement).toBe(input);
    expect(input.getAttribute("aria-activedescendant")).toBe("command-option-page-market");
    fireEvent.keyDown(input, { key: "ArrowDown" });
    expect(input.getAttribute("aria-activedescendant")).toBe("command-option-page-peers");
    expect(screen.getByRole("option", { name: /^Peers/ }).getAttribute("aria-selected")).toBe(
      "true",
    );
    // Tab wraps from the last focusable element back to the search box,
    // and Shift+Tab wraps the other way; focus never leaves the dialog.
    const close = screen.getByRole("button", { name: "Close command palette" });
    close.focus();
    fireEvent.keyDown(close, { key: "Tab" });
    expect(document.activeElement).toBe(input);
    fireEvent.keyDown(input, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(close);
    fireEvent.keyDown(close, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(opener);
  });

  test("command palette Enter chooses the arrow-selected option", () => {
    const onNavigate = vi.fn();
    render(
      <CommandPalette
        onClose={vi.fn()}
        onNavigate={onNavigate}
        onSelectCompany={vi.fn()}
        onAsk={vi.fn()}
      />,
    );
    const input = screen.getByRole("combobox", { name: "Open search" });
    fireEvent.keyDown(input, { key: "ArrowDown" });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onNavigate).toHaveBeenCalledWith("peers");
  });

  test("command palette search failure is an error with Retry, not empty results", async () => {
    // The client retries a network error once, so both attempts fail.
    const fetchMock = vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("network down"));
    render(
      <CommandPalette
        onClose={vi.fn()}
        onNavigate={vi.fn()}
        onSelectCompany={vi.fn()}
        onAsk={vi.fn()}
      />,
    );
    const input = screen.getByRole("combobox", { name: "Open search" });
    fireEvent.change(input, { target: { value: "zz" } });
    expect(
      await screen.findByText("Companies could not be searched. Please try again."),
    ).toBeDefined();
    expect(screen.queryByText("No matching company or page.")).toBeNull();
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ companies: [] }), { status: 200 }));
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(() => {
      expect(screen.queryByText("Companies could not be searched. Please try again.")).toBeNull();
    });
    expect(await screen.findByText("No matching company or page.")).toBeDefined();
    expect(fetchMock.mock.calls.length).toBeGreaterThanOrEqual(2);
  });

  test("bottom nav More menu arrows, Home/End, and Escape focus restore", () => {
    function Harness() {
      const [moreOpen, setMoreOpen] = useState(false);
      const moreRef = useRef<HTMLDivElement>(null);
      return (
        <BottomNav
          view="market"
          user={null}
          moreOpen={moreOpen}
          moreRef={moreRef}
          goTo={() => setMoreOpen(false)}
          onToggleMore={() => setMoreOpen((open) => !open)}
          handleSignOut={vi.fn()}
        />
      );
    }
    render(<Harness />);
    const more = screen.getByRole("button", { name: /More/ });
    more.focus();
    fireEvent.click(more);
    expect(screen.getByRole("menu", { name: "More" })).toBeDefined();
    fireEvent.keyDown(more, { key: "ArrowDown" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Learn" }));
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "ArrowDown" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Sources" }));
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "End" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Sign in" }));
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "ArrowDown" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Learn" }));
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "ArrowUp" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Sign in" }));
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "Home" });
    expect(document.activeElement).toBe(screen.getByRole("menuitem", { name: "Learn" }));
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "Escape" });
    expect(screen.queryByRole("menu")).toBeNull();
    expect(document.activeElement).toBe(more);
  });
});
