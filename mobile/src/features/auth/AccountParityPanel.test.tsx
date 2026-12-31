import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import type { UserProfile } from "./authClient";
import { AccountParityPanel } from "./AccountParityPanel";

const i18n = initI18n();
const user = {
  id: "u-1",
  name: "TEST User",
  email: "test@example.com",
  role: "Admin",
  bio: "",
  language_preference: "en",
  email_verified: true,
  is_active: true,
  created_at: "2026-12-06T00:00:00Z",
} as UserProfile;

describe("AccountParityPanel", () => {
  afterEach(async () => {
    await i18n.changeLanguage("en");
    cleanup();
    vi.restoreAllMocks();
  });

  test("signed out: reset request does not leak account existence", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        new Response(JSON.stringify({ message: "sent", message_ur: "بھیج دیا" }), { status: 200 }),
      );
    render(<AccountParityPanel user={null} />);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "a@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Send reset token" }));
    expect(
      await screen.findByText("If an account with that email exists, a reset link has been sent."),
    ).toBeDefined();
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/api/v1/auth/password/reset-request",
      expect.any(Object),
    );
  });

  test("signed in admin: history, api keys and admin users render", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/api-keys")) {
        return new Response(JSON.stringify({ keys: [] }), { status: 200 });
      }
      if (url.includes("/auth/users")) {
        return new Response(
          JSON.stringify({
            users: [{ ...user, id: "u-2", name: "Other User", role: "User" }],
          }),
          { status: 200 },
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });
    render(<AccountParityPanel user={user} />);
    expect(await screen.findByText("No API keys yet.")).toBeDefined();
    expect((await screen.findAllByText(/Other User/)).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Export history (JSON)" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Run history retention" })).toBeDefined();
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Disable Other User" })).toBeDefined();
    });
  });
});
