import { useState } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { EvidenceChip } from "./EvidenceChip";
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  OfflineBanner,
  RateLimitedState,
} from "./ScreenStates";

initI18n();

describe("EvidenceChip", () => {
  test("without an opener the chip is a plain span, never a dead button", () => {
    render(<EvidenceChip source="10-K" filedDate="2025-11-03" />);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText("10-K · filed 3 Nov 2025")).toBeDefined();
  });

  test("shows only the source when there is no filing date", () => {
    render(<EvidenceChip source="SEC EDGAR" filedDate={null} />);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText("SEC EDGAR")).toBeDefined();
  });

  test("an empty source shows not-available, never an invented provider", () => {
    render(<EvidenceChip source="" filedDate={null} />);
    expect(screen.getByText("No evidence for this figure.")).toBeDefined();
    expect(screen.queryByText(/SEC/)).toBeNull();
  });

  test("with an opener the chip is a button that opens the passage", () => {
    const onOpen = vi.fn();
    render(<EvidenceChip source="10-K" filedDate="2025-11-03" onOpen={onOpen} />);
    const chip = screen.getByRole("button", { name: "10-K · filed 3 Nov 2025" });
    fireEvent.click(chip);
    expect(onOpen).toHaveBeenCalledTimes(1);
  });
});

describe("screen states", () => {
  test("loading skeleton renders status blocks with the caller's label", () => {
    render(<LoadingSkeleton lines={3} label="Loading" />);
    expect(screen.getByRole("status", { name: "Loading" })).toBeDefined();
    expect(document.querySelectorAll(".skeleton").length).toBe(3);
  });

  test("loading skeleton takes a translated label", () => {
    render(<LoadingSkeleton lines={2} label="Loading…" />);
    expect(screen.getByRole("status", { name: "Loading…" })).toBeDefined();
    expect(document.querySelectorAll(".skeleton").length).toBe(2);
  });

  test("loading skeleton is aria-busy with decorative bars hidden", () => {
    render(<LoadingSkeleton lines={2} label="Loading…" />);
    const status = screen.getByRole("status", { name: "Loading…" });
    expect(status.getAttribute("aria-busy")).toBe("true");
    for (const bar of document.querySelectorAll(".skeleton")) {
      expect(bar.getAttribute("aria-hidden")).toBe("true");
    }
  });

  test("a 429 error state shows the wait and holds Retry until it passes", () => {
    vi.useFakeTimers();
    try {
      const onRetry = vi.fn();
      render(
        <ErrorState
          message="Too many tries."
          retryLabel="Retry"
          onRetry={onRetry}
          error={{ status: 429, code: "rate_limited", retryAfterSeconds: 2 }}
          waitMessage={(seconds) => `Wait ${seconds} seconds.`}
          retryInLabel={(seconds) => `Retry in ${seconds} seconds`}
        />,
      );
      expect(screen.getByText("Wait 2 seconds.")).toBeDefined();
      const retry = screen.getByRole("button", {
        name: "Retry in 2 seconds",
      }) as HTMLButtonElement;
      expect(retry.disabled).toBe(true);
      act(() => {
        vi.advanceTimersByTime(1000);
      });
      act(() => {
        vi.advanceTimersByTime(1000);
      });
      const ready = screen.getByRole("button", { name: "Retry" }) as HTMLButtonElement;
      expect(ready.disabled).toBe(false);
      fireEvent.click(ready);
      expect(onRetry).toHaveBeenCalledTimes(1);
    } finally {
      vi.useRealTimers();
    }
  });

  test("empty state shows its message and action", () => {
    const onAction = vi.fn();
    render(<EmptyState message="Nothing here yet." actionLabel="Browse" onAction={onAction} />);
    expect(screen.getByText("Nothing here yet.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Browse" }));
    expect(onAction).toHaveBeenCalledTimes(1);
  });

  test("error state shows its message, request id and retry", () => {
    const onRetry = vi.fn();
    render(
      <ErrorState
        message="Not available right now."
        requestId="req-123"
        retryLabel="Retry"
        onRetry={onRetry}
      />,
    );
    expect(screen.getByRole("alert").textContent).toBe("Not available right now.");
    expect(screen.getByText("req-123")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  test("offline banner and rate-limited state show their messages", () => {
    render(<OfflineBanner message="You are offline." />);
    expect(screen.getByText("You are offline.")).toBeDefined();
    render(<RateLimitedState message="Too many tries." />);
    expect(screen.getByRole("alert").textContent).toBe("Too many tries.");
  });

  test("retry does not drop keyboard focus: it lands on the reloaded region", async () => {
    function Harness() {
      const [state, setState] = useState<"error" | "loaded">("error");
      return (
        <section>
          <h3 tabIndex={-1} data-retry-focus="harness">
            Region heading
          </h3>
          {state === "error" ? (
            <ErrorState
              message="Synthetic failure."
              retryLabel="Retry"
              onRetry={() => setState("loaded")}
              retryFocusKey="harness"
            />
          ) : (
            <p>Loaded content.</p>
          )}
        </section>
      );
    }
    render(<Harness />);
    const retry = screen.getByRole("button", { name: "Retry" });
    retry.focus();
    fireEvent.click(retry);
    expect(await screen.findByText("Loaded content.")).toBeDefined();
    await waitFor(() => {
      expect(document.activeElement?.textContent).toBe("Region heading");
    });
  });
});
