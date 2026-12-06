import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { I18nManager } from "react-native";
import { en, ur } from "@siftly/i18n";
import type { paths } from "@siftly/api-types";
import App from "../App";

describe("Mobile App", () => {
  test("renders universal English subtitle and switches to Urdu RTL", async () => {
    const healthPath: keyof paths = "/health";
    expect(healthPath).toBe("/health");

    render(<App />);
    expect(screen.getByText(en.app.title)).toBeDefined();
    expect(screen.getByText(en.app.subtitle)).toBeDefined();
    expect(screen.getByRole("region", { name: "direction-ltr" })).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: en.app.switchLanguage }));
    await waitFor(() => {
      expect(screen.getByRole("region", { name: "direction-rtl" })).toBeDefined();
    });
    expect(I18nManager.isRTL).toBe(true);
    expect(screen.getByText(ur.app.subtitle)).toBeDefined();
  });
});
