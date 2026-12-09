import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import "../../i18n";
import type { UserProfile } from "../auth/authClient";
import { CoverPage } from "./CoverPage";

const sampleUser: UserProfile = {
  id: "u-1",
  name: "Sohail Iqbal",
  email: "sohail@example.com",
  role: "User",
  bio: "",
  language_preference: "en",
  email_verified: false,
  is_active: true,
  created_at: "2026-12-06T00:00:00Z",
};

describe("CoverPage", () => {
  test("shows the project, how it works, limits and the login call to action", () => {
    const onGoToLogin = vi.fn();
    render(<CoverPage onGoToLogin={onGoToLogin} onGoToSearch={() => undefined} />);
    expect(screen.getByText("About this project")).toBeDefined();
    expect(
      screen.getByText("Evidence-grounded fundamental analysis for companies in any market."),
    ).toBeDefined();
    expect(screen.getByText(/IIUI BSCS Final Year Project F-23-020/)).toBeDefined();
    expect(screen.getByText(/Sohail Iqbal, Umar Hassan, Farhan Abid, Ubaid Azam/)).toBeDefined();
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

  test("shows the signed-in state and offers search instead of sign-in", () => {
    const onGoToLogin = vi.fn();
    const onGoToSearch = vi.fn();
    render(<CoverPage user={sampleUser} onGoToLogin={onGoToLogin} onGoToSearch={onGoToSearch} />);
    expect(screen.getByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Sign in" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(onGoToSearch).toHaveBeenCalledTimes(1);
    expect(onGoToLogin).not.toHaveBeenCalled();
  });
});
