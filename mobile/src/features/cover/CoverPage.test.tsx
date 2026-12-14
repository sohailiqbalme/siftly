import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { CoverPage } from "./CoverPage";

initI18n();

describe("CoverPage", () => {
  afterEach(() => {
    cleanup();
  });

  test("shows what it does, how it works, limits and the login call to action", () => {
    const onGoToLogin = vi.fn();
    render(<CoverPage onGoToLogin={onGoToLogin} />);
    expect(screen.getByText("Investment Analysis")).toBeDefined();
    expect(
      screen.getByText(
        "Company figures from official filings, checked and explained, for companies in any market.",
      ),
    ).toBeDefined();
    expect(screen.getByText("How it works")).toBeDefined();
    expect(screen.getByText(/26 formulas are calculated/)).toBeDefined();
    expect(screen.getByText(/8 risk rules run/)).toBeDefined();
    expect(screen.getByText(/gives no buy, sell or hold advice/)).toBeDefined();
    expect(
      screen.getByText("Educational decision-support tool only — not regulated investment advice."),
    ).toBeDefined();
    expect(screen.getByText(/sign in or create a free account/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(onGoToLogin).toHaveBeenCalledTimes(1);
  });
});
