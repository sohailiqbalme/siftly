import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { NotAvailableCard } from "./NotAvailableCard";

initI18n();

afterEach(cleanup);

describe("NotAvailableCard", () => {
  test("names the missing source as a status and Retry re-runs the load", () => {
    const onRetry = vi.fn();
    render(
      <NotAvailableCard
        heading="Index cards"
        note="Not available yet — no licensed index feed is connected."
        onRetry={onRetry}
      />,
    );
    expect(screen.getByRole("status").textContent).toContain("no licensed index feed");
    expect(screen.queryByRole("alert")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Retry: Index cards" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  test("without a retry handler it renders no dead button", () => {
    render(<NotAvailableCard heading="Scores" note="Not available yet." />);
    expect(screen.queryByRole("button")).toBeNull();
  });
});
