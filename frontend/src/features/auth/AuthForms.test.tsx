import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { LoginForm } from "./LoginForm";
import { RegisterForm } from "./RegisterForm";

const i18n = initI18n();

describe("auth forms", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  test("login validates inline on submit, without a server call", () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    const onSuccess = vi.fn();
    const { container } = render(<LoginForm onSuccess={onSuccess} onError={() => undefined} />);
    const form = container.querySelector("form");
    expect(form?.noValidate).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    const email = container.querySelector('input[name="email"]') as HTMLInputElement;
    const password = container.querySelector('input[name="password"]') as HTMLInputElement;
    expect(screen.getByText("Enter a valid email address.")).toBeDefined();
    expect(screen.getByText("Enter your password.")).toBeDefined();
    expect(email.getAttribute("aria-describedby")).toContain("login-email-error");
    expect(password.getAttribute("aria-describedby")).toContain("login-password-error");
    expect(email.getAttribute("aria-invalid")).toBe("true");
    expect(onSuccess).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  test("login re-checks a field on blur after the first submit", () => {
    const { container } = render(
      <LoginForm onSuccess={() => undefined} onError={() => undefined} />,
    );
    const email = container.querySelector('input[name="email"]') as HTMLInputElement;
    // No nagging before the first submit attempt.
    fireEvent.change(email, { target: { value: "not-an-email" } });
    fireEvent.focusOut(email);
    expect(screen.queryByText("Enter a valid email address.")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByText("Enter a valid email address.")).toBeDefined();

    fireEvent.change(email, { target: { value: "still-not-an-email" } });
    fireEvent.focusOut(email);
    expect(screen.getByText("Enter a valid email address.")).toBeDefined();

    fireEvent.change(email, { target: { value: "person@example.com" } });
    fireEvent.focusOut(email);
    expect(screen.queryByText("Enter a valid email address.")).toBeNull();
  });

  test("register is noValidate and re-checks fields on blur after submit", () => {
    const { container } = render(
      <RegisterForm onRegistered={() => undefined} onError={() => undefined} />,
    );
    const form = container.querySelector("form");
    expect(form?.noValidate).toBe(true);
    const email = container.querySelector('input[name="email"]') as HTMLInputElement;

    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(screen.getByText("Enter your full name.")).toBeDefined();
    expect(screen.getByText("Enter a valid email address.")).toBeDefined();

    fireEvent.change(email, { target: { value: "person@example.com" } });
    fireEvent.focusOut(email);
    expect(screen.queryByText("Enter a valid email address.")).toBeNull();

    fireEvent.change(email, { target: { value: "broken" } });
    fireEvent.focusOut(email);
    expect(screen.getByText("Enter a valid email address.")).toBeDefined();
    expect(email.getAttribute("aria-describedby")).toContain("register-email-error");
  });
});
