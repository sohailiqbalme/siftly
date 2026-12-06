import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import App from "./App";
import "./i18n";

describe("App", () => {
  test("shows the app title in English by default", () => {
    render(<App />);
    expect(screen.getByRole("heading", { name: "Investment Analysis" })).toBeDefined();
  });
});
