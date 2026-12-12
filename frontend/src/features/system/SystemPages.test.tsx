import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { ErrorBoundary } from "./ErrorBoundary";
import { ErrorPage, MaintenancePage, NotFoundPage } from "./SystemPages";
import { parseHash } from "../shell/views";

const i18n = initI18n();

describe("system pages", () => {
  afterEach(async () => {
    cleanup();
    await i18n.changeLanguage("en");
    vi.restoreAllMocks();
  });

  test("404: plain message with search and home links", () => {
    const onNavigate = vi.fn();
    render(<NotFoundPage onNavigate={onNavigate} />);
    expect(screen.getByText("404")).toBeDefined();
    expect(screen.getByText("This page does not exist")).toBeDefined();
    expect(screen.getByText(/Nothing here was guessed/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Search companies/ }));
    expect(onNavigate).toHaveBeenCalledWith("search");
    fireEvent.click(screen.getByRole("button", { name: /Go to the home page/ }));
    expect(onNavigate).toHaveBeenCalledWith("landing");
  });

  test("500: fail-closed wording, request ID shown when available, retry works", () => {
    const onNavigate = vi.fn();
    const onRetry = vi.fn();
    const { rerender } = render(
      <ErrorPage onNavigate={onNavigate} onRetry={onRetry} requestId="req-123" />,
    );
    expect(screen.getByText("500")).toBeDefined();
    expect(screen.getByText("Something went wrong")).toBeDefined();
    expect(screen.getByText(/nothing was guessed or filled in/)).toBeDefined();
    expect(screen.getByText("Request ID: req-123")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    // No request ID, no line invented for it.
    rerender(<ErrorPage onNavigate={onNavigate} />);
    expect(screen.queryByText(/Request ID/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });

  test("maintenance: paused plainly, no stale or guessed figures", () => {
    const onNavigate = vi.fn();
    render(<MaintenancePage onNavigate={onNavigate} />);
    expect(screen.getByText("Down for maintenance")).toBeDefined();
    expect(screen.getByText(/no figures are shown at all/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Go to the home page/ }));
    expect(onNavigate).toHaveBeenCalledWith("landing");
  });

  test("error and maintenance are routable views", () => {
    expect(parseHash("#/error").view).toBe("error");
    expect(parseHash("#/maintenance").view).toBe("maintenance");
    expect(parseHash("#/about").view).toBe("about");
  });

  test("error boundary replaces a throwing screen with the error page and can retry", () => {
    // React logs the caught error; silence it for this test only.
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    let shouldThrow = true;
    function Fragile() {
      if (shouldThrow) {
        const error = new Error("boom") as Error & { requestId: string };
        error.requestId = "req-xyz";
        throw error;
      }
      return <p>Recovered screen</p>;
    }
    render(
      <ErrorBoundary onNavigate={vi.fn()}>
        <Fragile />
      </ErrorBoundary>,
    );
    expect(screen.getByText("Something went wrong")).toBeDefined();
    expect(screen.getByText("Request ID: req-xyz")).toBeDefined();
    shouldThrow = false;
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(screen.getByText("Recovered screen")).toBeDefined();
  });

  test("Urdu system pages render in Urdu", async () => {
    await i18n.changeLanguage("ur");
    render(<MaintenancePage onNavigate={vi.fn()} />);
    expect(screen.getByText("دیکھ بھال کے لیے بند")).toBeDefined();
  });
});
