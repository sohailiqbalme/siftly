import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { AuthWorkspace } from "./AuthWorkspace";

const i18n = initI18n();

function mockFetch(handler: (input: unknown, init?: RequestInit) => Promise<Response>) {
  return vi
    .spyOn(globalThis, "fetch")
    .mockImplementation(async (input, init) => handler(input, init));
}

function unauthorizedMe() {
  return new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
    status: 401,
  });
}

describe("PasswordResetPanel (via AuthWorkspace)", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  async function openResetTab() {
    render(<AuthWorkspace />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign in" })).toBeDefined();
    });
    fireEvent.click(screen.getByRole("tab", { name: "Reset password" }));
    expect(await screen.findByRole("heading", { name: "Forgot password" })).toBeDefined();
  }

  test("requesting a reset posts the email and shows the success message", async () => {
    const fetchMock = mockFetch(async (input) => {
      const url = String(input);
      if (url === "/api/v1/auth/me") {
        return unauthorizedMe();
      }
      if (url === "/api/v1/auth/password/reset-request") {
        return new Response(
          JSON.stringify({ message: "Reset token sent.", message_ur: "ٹوکن بھیج دیا گیا۔" }),
          { status: 200 },
        );
      }
      return new Response("{}", { status: 404 });
    });

    await openResetTab();

    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "sohail@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Send reset token" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/v1/auth/password/reset-request",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({ email: "sohail@example.com" }),
        }),
      );
    });
    await waitFor(() => {
      expect(screen.getByRole("status").textContent).toContain("Reset token sent.");
    });
  });

  test("confirming a reset posts the token and new password and shows the success message", async () => {
    const fetchMock = mockFetch(async (input) => {
      const url = String(input);
      if (url === "/api/v1/auth/me") {
        return unauthorizedMe();
      }
      if (url === "/api/v1/auth/password/reset-confirm") {
        return new Response(
          JSON.stringify({ message: "Password reset.", message_ur: "پاس ورڈ بدل دیا گیا۔" }),
          { status: 200 },
        );
      }
      return new Response("{}", { status: 404 });
    });

    await openResetTab();

    fireEvent.change(screen.getByLabelText("Verification or reset token"), {
      target: { value: "reset-tok-123" },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "NewStrong1" },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "NewStrong1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Reset password" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/v1/auth/password/reset-confirm",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({ token: "reset-tok-123", new_password: "NewStrong1" }),
        }),
      );
    });
    await waitFor(() => {
      expect(screen.getByRole("status").textContent).toContain("Password reset.");
    });
  });

  test("a failed reset request shows the API error message", async () => {
    mockFetch(async (input) => {
      const url = String(input);
      if (url === "/api/v1/auth/me") {
        return unauthorizedMe();
      }
      return new Response(
        JSON.stringify({
          error: "rate_limited",
          message: "Too many reset requests. Try again later.",
          request_id: "req-reset-1",
        }),
        { status: 429 },
      );
    });

    await openResetTab();

    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "sohail@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Send reset token" }));

    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toContain(
        "Too many reset requests. Try again later.",
      );
    });
  });

  test("a failed reset confirmation shows the API error message", async () => {
    mockFetch(async (input) => {
      const url = String(input);
      if (url === "/api/v1/auth/me") {
        return unauthorizedMe();
      }
      return new Response(
        JSON.stringify({
          error: "invalid_token",
          message: "Reset token is invalid or expired.",
          request_id: "req-reset-2",
        }),
        { status: 400 },
      );
    });

    await openResetTab();

    fireEvent.change(screen.getByLabelText("Verification or reset token"), {
      target: { value: "bad-token" },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "NewStrong1" },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "NewStrong1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Reset password" }));

    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toContain("Reset token is invalid or expired.");
    });
  });
});
