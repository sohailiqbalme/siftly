import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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
  email_verified: true,
  is_active: true,
  created_at: "2026-12-06T00:00:00Z",
};

function mockFetch(handler: (input: unknown, init?: RequestInit) => Promise<Response>) {
  return vi
    .spyOn(globalThis, "fetch")
    .mockImplementation(async (input, init) => handler(input, init));
}

describe("ProfilePanel (via AuthWorkspace)", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  async function renderSignedIn(
    changePasswordStatus: number,
    changePasswordBody: Record<string, unknown>,
  ) {
    const fetchMock = mockFetch(async (input, init) => {
      const url = String(input);
      if (url === "/api/v1/auth/me" && (!init?.method || init.method === "GET")) {
        return new Response(JSON.stringify({ user: sampleUser }), { status: 200 });
      }
      if (url === "/api/v1/auth/password/change") {
        return new Response(JSON.stringify(changePasswordBody), { status: changePasswordStatus });
      }
      if (url === "/api/v1/auth/me" && init?.method === "DELETE") {
        return new Response(
          JSON.stringify({ message: "Account deleted.", message_ur: "اکاؤنٹ حذف کر دیا گیا۔" }),
          { status: 200 },
        );
      }
      if (url === "/api/v1/auth/api-keys") {
        return new Response(JSON.stringify({ keys: [] }), { status: 200 });
      }
      return new Response("{}", { status: 404 });
    });

    render(<AuthWorkspace />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Your profile" })).toBeDefined();
    });
    return fetchMock;
  }

  function fillChangePassword(oldPassword: string, newPassword: string) {
    fireEvent.change(screen.getByLabelText("Current password"), {
      target: { value: oldPassword },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: newPassword },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update password" }));
  }

  test("change password with a wrong current password shows the API error", async () => {
    const fetchMock = await renderSignedIn(401, {
      error: "invalid_credentials",
      message: "Current password is wrong.",
      request_id: "req-pw-1",
    });

    fillChangePassword("WrongOld1", "NewStrong1");

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/v1/auth/password/change",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({ old_password: "WrongOld1", new_password: "NewStrong1" }),
        }),
      );
    });
    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toContain("Current password is wrong.");
    });
  });

  test("change password with the correct current password shows success and clears the fields", async () => {
    await renderSignedIn(200, {
      message: "Password updated.",
      message_ur: "پاس ورڈ اپ ڈیٹ کر دیا گیا۔",
    });

    fillChangePassword("OldStrong1", "NewStrong1");

    await waitFor(() => {
      expect(screen.getByRole("status").textContent).toContain("Password updated.");
    });
    expect((screen.getByLabelText("Current password") as HTMLInputElement).value).toBe("");
    expect((screen.getByLabelText("New password") as HTMLInputElement).value).toBe("");
  });

  test("delete account modal blocks deletion until the confirmation box is checked", async () => {
    const fetchMock = await renderSignedIn(200, { message: "Password updated." });

    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    const dialog = await screen.findByRole("dialog", { name: "Delete your account?" });
    const confirmButton = within(dialog).getByRole("button", { name: "Delete account" });
    expect((confirmButton as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(confirmButton);
    expect(fetchMock).not.toHaveBeenCalledWith(
      "/api/v1/auth/me",
      expect.objectContaining({ method: "DELETE" }),
    );
  });

  test("delete dialog focuses Cancel, traps Tab, and Escape restores the opener", async () => {
    await renderSignedIn(200, { message: "Password updated." });
    const opener = screen.getByRole("button", { name: "Delete account" });
    opener.focus();
    fireEvent.click(opener);
    const dialog = await screen.findByRole("dialog", { name: "Delete your account?" });
    const cancel = within(dialog).getByRole("button", { name: "Cancel" });
    const checkbox = within(dialog).getByLabelText("I confirm deleting my account permanently");
    expect(document.activeElement).toBe(cancel);
    // The disabled delete button is skipped: Tab wraps Cancel -> checkbox
    // and Shift+Tab wraps checkbox -> Cancel.
    fireEvent.keyDown(cancel, { key: "Tab" });
    expect(document.activeElement).toBe(checkbox);
    fireEvent.keyDown(checkbox, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(cancel);
    fireEvent.keyDown(cancel, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(opener);
  });

  test("saving the profile shows a confirmation that clears on the next edit", async () => {
    const fetchMock = mockFetch(async (input, init) => {
      const url = String(input);
      if (url === "/api/v1/auth/me" && (!init?.method || init.method === "GET")) {
        return new Response(JSON.stringify({ user: sampleUser }), { status: 200 });
      }
      if (url === "/api/v1/auth/me" && init?.method === "PATCH") {
        return new Response(JSON.stringify({ user: { ...sampleUser, name: "Sohail Updated" } }), {
          status: 200,
        });
      }
      if (url === "/api/v1/auth/api-keys") {
        return new Response(JSON.stringify({ keys: [] }), { status: 200 });
      }
      return new Response("{}", { status: 404 });
    });

    render(<AuthWorkspace />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Your profile" })).toBeDefined();
    });

    fireEvent.change(screen.getByLabelText("Full name"), {
      target: { value: "Sohail Updated" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save profile" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/v1/auth/me",
        expect.objectContaining({ method: "PATCH" }),
      );
    });
    expect(await screen.findByText("Profile saved.")).toBeDefined();
    expect(screen.getByRole("status").textContent).toContain("Profile saved.");

    fireEvent.change(screen.getByLabelText("Full name"), {
      target: { value: "Sohail Updated Again" },
    });
    expect(screen.queryByText("Profile saved.")).toBeNull();
  });

  test("delete account with confirmation deletes the account and signs the user out", async () => {
    const fetchMock = await renderSignedIn(200, { message: "Password updated." });

    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    const dialog = await screen.findByRole("dialog", { name: "Delete your account?" });
    fireEvent.click(within(dialog).getByLabelText("I confirm deleting my account permanently"));
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete account" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/v1/auth/me",
        expect.objectContaining({
          method: "DELETE",
          body: JSON.stringify({ confirm: true }),
        }),
      );
    });
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign in" })).toBeDefined();
    });
  });
});
