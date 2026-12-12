import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { I18nManager } from "react-native";
import { en, ur } from "@siftly/i18n";
import type { paths } from "@siftly/api-types";
import App from "../App";
import { initI18n } from "@siftly/shared";
import { API_BASE_URL } from "../src/api/apiClient";

const i18n = initI18n();

const sampleUser = {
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

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

describe("Mobile App", () => {
  beforeEach(() => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url === `${API_BASE_URL}/api/v1/auth/me`) {
        return Promise.resolve(
          jsonResponse({ error: "unauthorized", message: "Login required" }, 401),
        );
      }
      return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
    });
  });

  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  test("renders the cover page by default with universal English subtitle", async () => {
    const healthPath: keyof paths = "/health";
    expect(healthPath).toBe("/health");

    render(<App />);
    // Wait for the session check to settle so its state update stays in act.
    await waitFor(() => {
      expect(screen.queryByText("Checking your session…")).toBeNull();
    });
    // v6 shell: leaf + wordmark header, cover below, bottom tab bar.
    expect(screen.getByText(en.brand.name)).toBeDefined();
    expect(screen.getByText(en.app.title)).toBeDefined();
    expect(screen.getByText(en.app.subtitle)).toBeDefined();
    for (const label of ["Market", "Peers", "Company", "Assistant", "More"]) {
      expect(screen.getByRole("button", { name: label })).toBeDefined();
    }
    expect(screen.getByRole("region", { name: "About this project" })).toBeDefined();
    expect(I18nManager.isRTL).toBe(false);
  });

  test("switches to Urdu RTL", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: en.app.switchLanguage }));
    await waitFor(() => {
      expect(screen.getAllByRole("region", { name: "direction-rtl" }).length).toBeGreaterThan(0);
    });
    expect(I18nManager.isRTL).toBe(true);
    expect(screen.getByText(ur.app.subtitle)).toBeDefined();
  });

  test("shows the login gate when a signed-out visitor opens the Company tab", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Company" }));
    expect(await screen.findByText(/Deep analysis needs a login/)).toBeDefined();
    expect(screen.getByText(/Sign in required/)).toBeDefined();
    expect(screen.getAllByText("Sign in")).toHaveLength(2);
  });

  test("a signed-in user opens company search without the gate", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url === `${API_BASE_URL}/api/v1/auth/me`) {
        return Promise.resolve(jsonResponse({ user: sampleUser }));
      }
      return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
    });
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "More" }));
    fireEvent.click(screen.getByRole("button", { name: "Account" }));
    expect(
      await screen.findByText("Your profile — Sohail Iqbal (sohail@example.com)"),
    ).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Company" }));
    expect(await screen.findByText("Search companies")).toBeDefined();
    expect(screen.queryByText("Sign in required")).toBeNull();
  });

  test("a signed-in user can sign out and sees the confirmation", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url === `${API_BASE_URL}/api/v1/auth/me`) {
        return Promise.resolve(jsonResponse({ user: sampleUser }));
      }
      if (url === `${API_BASE_URL}/api/v1/auth/logout`) {
        return Promise.resolve(jsonResponse({ message: "Logged out successfully." }));
      }
      return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
    });
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "More" }));
    fireEvent.click(screen.getByRole("button", { name: "Account" }));
    expect(
      await screen.findByText("Your profile — Sohail Iqbal (sohail@example.com)"),
    ).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByText("Logged out successfully.")).toBeDefined();
    expect(screen.queryByText("Your profile — Sohail Iqbal (sohail@example.com)")).toBeNull();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeDefined();
  });

  test("opens the public documentation from the More tab", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "More" }));
    fireEvent.click(screen.getByRole("button", { name: "Documentation" }));
    expect(await screen.findByText("Formula catalogue")).toBeDefined();
    expect(screen.getByRole("heading", { name: "Documentation" })).toBeDefined();
  });

  test("the bell is honest: no notification source, no fake count", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Notifications" }));
    expect(
      await screen.findByText(
        "Notifications are not available yet — no notification source is connected.",
      ),
    ).toBeDefined();
  });

  test("a signed-in user opens the Market tab with its Not available sections", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url === `${API_BASE_URL}/api/v1/auth/me`) {
        return Promise.resolve(jsonResponse({ user: sampleUser }));
      }
      return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
    });
    render(<App />);
    await waitFor(() => {
      expect(screen.queryByText("Checking your session…")).toBeNull();
    });
    fireEvent.click(screen.getByRole("button", { name: "Market" }));
    expect(await screen.findByText("Is risk building up?")).toBeDefined();
    expect(screen.getByRole("button", { name: "Market" }).getAttribute("aria-selected")).toBe(
      "true",
    );
  });
});
