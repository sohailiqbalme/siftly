import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { AdminScreen } from "./AdminScreen";

initI18n();

const ADMIN = {
  id: "a-1",
  name: "Admin User",
  email: "admin@example.com",
  role: "Admin",
  bio: "",
  language_preference: "en",
  email_verified: true,
  is_active: true,
  created_at: "2026-12-06T00:00:00Z",
};
const MEMBER = {
  ...ADMIN,
  id: "u-2",
  name: "Member User",
  email: "member@example.com",
  role: "User",
};

describe("AdminScreen", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  test("lists users and disables one through the real endpoint", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.startsWith("/api/v1/auth/users?")) {
        return new Response(JSON.stringify({ users: [ADMIN, MEMBER] }), { status: 200 });
      }
      if (url === "/api/v1/auth/users/u-2/disable" && init?.method === "POST") {
        return new Response(JSON.stringify({ user: { ...MEMBER, is_active: false } }), {
          status: 200,
        });
      }
      return new Response("{}", { status: 404 });
    });
    render(<AdminScreen />);
    expect(await screen.findByText("Member User")).toBeDefined();
    const rows = screen.getAllByRole("row");
    fireEvent.click(within(rows[2]).getByRole("button", { name: "Disable" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Yes, disable" }));
    expect(await screen.findByText("Member User has been disabled.")).toBeDefined();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/auth/users/u-2/disable",
      expect.objectContaining({ method: "POST" }),
    );
  });

  test("non-admin refusal fails closed with Retry", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: "forbidden",
          message: "Admin access required.",
          request_id: "r-1",
        }),
        { status: 403 },
      ),
    );
    render(<AdminScreen />);
    expect(await screen.findByText(/Admin access is required/)).toBeDefined();
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
  });
});
