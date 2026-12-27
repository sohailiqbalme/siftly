import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import type { UserProfile } from "../../api/client";
import { SettingsScreen } from "./SettingsScreen";

initI18n();

const USER = {
  id: "u-1",
  name: "Sohail Iqbal",
  email: "sohail@example.com",
  role: "User",
  bio: "",
  language_preference: "en",
  email_verified: true,
  is_active: true,
  created_at: "2026-12-06T00:00:00Z",
} as UserProfile;

describe("SettingsScreen", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.localStorage.clear();
  });

  test("theme, voice language and watchlist management are honest device state", () => {
    const onThemeChange = vi.fn();
    const onRemoveWatchlist = vi.fn();
    render(
      <SettingsScreen
        user={USER}
        theme="light"
        watchlist={["TEST"]}
        onThemeChange={onThemeChange}
        onRemoveWatchlist={onRemoveWatchlist}
        onUserUpdated={vi.fn()}
        onSignedOut={vi.fn()}
        onNavigate={vi.fn()}
      />,
    );
    expect(screen.getByRole("heading", { name: "Settings" })).toBeDefined();
    expect(screen.getAllByText(/saved on this device only/).length).toBeGreaterThan(0);
    expect(screen.getByText("Price not available")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Dark (black)" }));
    expect(onThemeChange).toHaveBeenCalledWith("dark");
    fireEvent.click(screen.getByRole("button", { name: "Remove TEST" }));
    expect(onRemoveWatchlist).toHaveBeenCalledWith("TEST");
    expect(screen.getByText(/removes your account after explicit confirmation/)).toBeDefined();
    expect(document.body.textContent).not.toMatch(/backend/i);
  });
});
