import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { AuthSplitScreen } from "./AuthSplitScreen";

initI18n();

const USER = {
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

describe("AuthSplitScreen", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    sessionStorage.clear();
    window.location.hash = "";
  });

  test("register validates confirm + terms, then shows the honest check-email state", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ user: USER }), { status: 201 }),
    );
    const onNavigate = vi.fn();
    render(
      <AuthSplitScreen
        view="register"
        gateShown={false}
        onNavigate={onNavigate}
        onSignedIn={vi.fn()}
      />,
    );
    expect(screen.getByText("Read the filing. Trust the evidence.")).toBeDefined();
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Sohail Iqbal" } });
    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "sohail@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "StrongPass1!" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "Different1!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText("Passwords do not match.")).toBeDefined();
    expect(screen.getByText("Please accept the terms to create an account.")).toBeDefined();

    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "StrongPass1!" },
    });
    fireEvent.click(screen.getByLabelText(/I accept the/));
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("heading", { name: "Check your email" })).toBeDefined();
    expect(screen.getByText(/email delivery is not connected yet/)).toBeDefined();
    expect(onNavigate).toHaveBeenCalledWith("check-email");
    expect(document.body.textContent).not.toMatch(/IIUI|F-23-020/);
  });

  test("every auth view has exactly one h1, before the forest panel heading", () => {
    const views = [
      ["login", "Sign in"],
      ["register", "Create account"],
      ["forgot-password", "Forgot password"],
      ["reset-password", "Confirm password reset"],
      ["verify-email", "Verify email"],
    ] as const;
    for (const [view, heading] of views) {
      render(
        <AuthSplitScreen view={view} gateShown={false} onNavigate={vi.fn()} onSignedIn={vi.fn()} />,
      );
      const h1s = screen.getAllByRole("heading", { level: 1 });
      expect(h1s).toHaveLength(1);
      expect(h1s[0].textContent).toBe(heading);
      const forest = screen.getByRole("heading", {
        level: 2,
        name: "Read the filing. Trust the evidence.",
      });
      expect(
        h1s[0].compareDocumentPosition(forest) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      cleanup();
    }
  });

  test("login lockout message comes from the backend", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: "account_locked",
          message: "Account locked. Try again in 15 minutes.",
          request_id: "req-1",
        }),
        { status: 423 },
      ),
    );
    render(<AuthSplitScreen view="login" gateShown onNavigate={vi.fn()} onSignedIn={vi.fn()} />);
    expect(screen.getByText(/Sign in required/)).toBeDefined();
    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "sohail@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "StrongPass1" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Account locked. Try again in 15 minutes.")).toBeDefined();
  });

  test("unverified login offers verify or continue, never a silent pass", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ user: USER }), { status: 200 }),
    );
    const onSignedIn = vi.fn();
    render(
      <AuthSplitScreen
        view="login"
        gateShown={false}
        onNavigate={vi.fn()}
        onSignedIn={onSignedIn}
      />,
    );
    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "sohail@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "StrongPass1" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: "Email not verified yet" })).toBeDefined();
    expect(onSignedIn).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(onSignedIn).toHaveBeenCalledWith(expect.objectContaining({ id: "u-1" }));
  });

  test("forgot password shows the same-message sent state with the delivery note", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({ message: "If an account exists, a reset link has been sent." }),
        { status: 200 },
      ),
    );
    render(
      <AuthSplitScreen
        view="forgot-password"
        gateShown={false}
        onNavigate={vi.fn()}
        onSignedIn={vi.fn()}
      />,
    );
    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "sohail@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send reset token" }));
    expect(await screen.findByRole("heading", { name: "Request received" })).toBeDefined();
    expect(screen.getByText(/email delivery is not connected yet/)).toBeDefined();
  });
});
