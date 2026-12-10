import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import "../i18n";
import { EvidenceChip } from "./EvidenceChip";
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  OfflineBanner,
  RateLimitedState,
} from "./ScreenStates";

describe("EvidenceChip", () => {
  test("shows the source and filing date, and opens the passage on click", () => {
    const onOpen = vi.fn();
    render(<EvidenceChip source="10-K" filedDate="2025-11-03" onOpen={onOpen} />);
    const chip = screen.getByRole("button", { name: "10-K · filed 2025-11-03" });
    expect(chip).toBeDefined();
    fireEvent.click(chip);
    expect(onOpen).toHaveBeenCalledTimes(1);
  });

  test("shows only the source when there is no filing date", () => {
    render(<EvidenceChip source="SEC EDGAR" filedDate={null} />);
    expect(screen.getByRole("button", { name: "SEC EDGAR" })).toBeDefined();
  });
});

describe("screen states", () => {
  test("loading skeleton renders status blocks", () => {
    render(<LoadingSkeleton lines={3} />);
    expect(screen.getByRole("status")).toBeDefined();
    expect(document.querySelectorAll(".skeleton").length).toBe(3);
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
});
