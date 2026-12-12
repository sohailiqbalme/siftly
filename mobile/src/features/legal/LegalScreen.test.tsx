import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { LegalScreen } from "./LegalScreen";
import { initI18n } from "@siftly/shared";

initI18n();

describe("LegalScreen", () => {
  afterEach(cleanup);

  test("renders the full privacy text with its last-updated date", () => {
    render(<LegalScreen kind="privacy" />);
    expect(screen.getByRole("heading", { name: "Privacy" })).toBeDefined();
    expect(screen.getByText(/Last updated:/)).toBeDefined();
    expect(screen.getByRole("heading", { name: "Information you give us" })).toBeDefined();
  });

  test("renders terms and disclosures from the same shared text", () => {
    render(<LegalScreen kind="terms" />);
    expect(screen.getByRole("heading", { name: "Terms of use" })).toBeDefined();
    cleanup();
    render(<LegalScreen kind="disclosures" />);
    expect(screen.getByRole("heading", { name: "Disclosures" })).toBeDefined();
  });
});
