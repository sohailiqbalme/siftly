import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { AuthWorkspace } from "./AuthWorkspace";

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

describe("AuthWorkspace", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  test("registers, verifies, logs in, updates profile, and logs out", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url === "/api/v1/auth/me" && (!init?.method || init.method === "GET")) {
        return new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
          status: 401,
        });
      }
      if (url === "/api/v1/auth/register") {
        return new Response(JSON.stringify({ user: sampleUser }), { status: 201 });
      }
      if (url === "/api/v1/auth/verify-email") {
        return new Response(JSON.stringify({ user: { ...sampleUser, email_verified: true } }), {
          status: 200,
        });
      }
      if (url === "/api/v1/auth/login") {
        return new Response(JSON.stringify({ user: { ...sampleUser, email_verified: true } }), {
          status: 200,
        });
      }
      if (url === "/api/v1/auth/me" && init?.method === "PATCH") {
        return new Response(
          JSON.stringify({
            user: { ...sampleUser, name: "Sohail Updated", bio: "Analyst", email_verified: true },
          }),
          { status: 200 },
        );
      }
      if (url === "/api/v1/auth/logout") {
        return new Response(
          JSON.stringify({ message: "Logged out successfully.", message_ur: "لاگ آؤٹ" }),
          { status: 200 },
        );
      }
      return new Response("{}", { status: 404 });
    });

    render(<AuthWorkspace />);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/auth/me", expect.any(Object));
    });
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeDefined();

    // Register
    fireEvent.click(screen.getByRole("tab", { name: "Register" }));
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Sohail Iqbal" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "sohail@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "StrongPass1" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "StrongPass1" },
    });
    fireEvent.click(screen.getByLabelText(/I accept the/));
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Verify email" })).toBeDefined();
    });

    // Verify email
    fireEvent.change(screen.getByLabelText("Verification or reset token"), {
      target: { value: "verify-tok-123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Verify email" }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign in" })).toBeDefined();
    });

    // Sign in
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "sohail@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "StrongPass1" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Your profile" })).toBeDefined();
    });

    // Update profile
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Sohail Updated" } });
    fireEvent.change(screen.getByLabelText("Bio"), { target: { value: "Analyst" } });
    fireEvent.click(screen.getByRole("button", { name: "Save profile" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/v1/auth/me",
        expect.objectContaining({ method: "PATCH" }),
      );
    });

    // Logout
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign in" })).toBeDefined();
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/auth/login",
      expect.objectContaining({ credentials: "include" }),
    );
    if (window.localStorage) {
      expect(window.localStorage.length).toBe(0);
    }
  });

  test("renders localized Urdu error message when API rejects login in Urdu mode", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      if (String(input) === "/api/v1/auth/me") {
        return new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
          status: 401,
        });
      }
      return new Response(
        JSON.stringify({
          error: "invalid_credentials",
          message: "Invalid email or password.",
          message_ur: "ای میل یا پاس ورڈ درست نہیں ہے۔",
          request_id: "req-1",
        }),
        { status: 401 },
      );
    });

    await i18n.changeLanguage("ur");
    render(<AuthWorkspace />);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/auth/me", expect.any(Object));
    });
    expect(await screen.findByRole("heading", { name: "لاگ ان کریں" })).toBeDefined();

    fireEvent.change(screen.getByLabelText("ای میل"), { target: { value: "a@b.com" } });
    fireEvent.change(screen.getByLabelText("پاس ورڈ"), { target: { value: "wrongpass" } });
    fireEvent.click(screen.getByRole("button", { name: "لاگ ان" }));

    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toContain("ای میل یا پاس ورڈ درست نہیں ہے۔");
    });
  });

  test("switching tabs clears the error alert and request ID", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      if (String(input) === "/api/v1/auth/me") {
        return new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
          status: 401,
        });
      }
      return new Response(
        JSON.stringify({
          error: "invalid_credentials",
          message: "Invalid email or password.",
          message_ur: "ای میل یا پاس ورڈ درست نہیں ہے۔",
          request_id: "req-tab-1",
        }),
        { status: 401 },
      );
    });

    render(<AuthWorkspace />);
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeDefined();

    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "a@b.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "wrongpass" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toContain("Invalid email or password.");
    });
    expect(screen.getByText("Request ID: req-tab-1")).toBeDefined();

    fireEvent.click(screen.getByRole("tab", { name: "Register" }));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByText("Request ID: req-tab-1")).toBeNull();
    expect(screen.getByRole("heading", { name: "Create account" })).toBeDefined();
  });
});
