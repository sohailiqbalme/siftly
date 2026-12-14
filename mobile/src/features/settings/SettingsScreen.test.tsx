import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { SettingsScreen } from "./SettingsScreen";
import { ThemeProvider } from "../../theme/ThemeContext";
import { initI18n } from "@siftly/shared";

initI18n();

describe("SettingsScreen", () => {
  afterEach(cleanup);

  test("theme choices switch the app theme and sign out is offered when signed in", () => {
    const onSignOut = vi.fn();
    render(
      <ThemeProvider>
        <SettingsScreen
          signedIn
          signingOut={false}
          onSwitchLanguage={vi.fn()}
          onOpenAccount={vi.fn()}
          onSignOut={onSignOut}
        />
      </ThemeProvider>,
    );
    const dark = screen.getByRole("button", { name: "Dark (forest)" });
    expect(dark.getAttribute("aria-selected")).not.toBe("true");
    fireEvent.click(dark);
    expect(
      screen.getByRole("button", { name: "Dark (forest)" }).getAttribute("aria-selected"),
    ).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(onSignOut).toHaveBeenCalled();
  });

  test("sign out is disabled while signing out", () => {
    const onSignOut = vi.fn();
    render(
      <ThemeProvider>
        <SettingsScreen
          signedIn
          signingOut
          onSwitchLanguage={vi.fn()}
          onOpenAccount={vi.fn()}
          onSignOut={onSignOut}
        />
      </ThemeProvider>,
    );
    const row = screen.getByRole("button", { name: "Please wait…" }) as HTMLButtonElement;
    expect(row.disabled).toBe(true);
    fireEvent.click(row);
    expect(onSignOut).not.toHaveBeenCalled();
  });
});
