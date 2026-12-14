import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { API_BASE_URL } from "../../api/apiClient";
import { initI18n } from "@siftly/shared";
import { LoginScreen } from "./LoginScreen";

initI18n();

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

describe("LoginScreen", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  test("signs in and reports the user", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url === `${API_BASE_URL}/api/v1/auth/login`) {
        expect(JSON.parse(String((init as RequestInit)?.body))).toEqual({
          email: "sohail@example.com",
          password: "correct horse battery staple",
        });
        return Promise.resolve(jsonResponse({ user: sampleUser }));
      }
      return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
    });
    const onSignedIn = vi.fn();
    render(<LoginScreen onSignedIn={onSignedIn} />);
    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "sohail@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "correct horse battery staple" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(fetchMock).toHaveBeenCalledWith(
      `${API_BASE_URL}/api/v1/auth/login`,
      expect.objectContaining({ method: "POST" }),
    );
    await waitFor(() => {
      expect(onSignedIn).toHaveBeenCalledWith(sampleUser);
    });
  });

  test("shows an error for an empty password and does not call the API", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse({ error: "not_found", message: "Not found." }, 404));
    render(<LoginScreen onSignedIn={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "sohail@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Password must be at least 8 characters.")).toBeDefined();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  test("shows the API error when the credentials are wrong", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse({ error: "unauthorized", message: "Wrong email or password." }, 401),
    );
    render(<LoginScreen onSignedIn={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "sohail@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "wrong-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Wrong email or password.")).toBeDefined();
  });

  test("shows an inline error for a bad email format and does not call the API", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    render(<LoginScreen onSignedIn={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "not-an-email" } });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "long-enough-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Enter a valid email address.")).toBeDefined();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
