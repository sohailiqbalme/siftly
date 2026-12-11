import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { SourcesScreen } from "./SourcesScreen";
import "../../i18n";

describe("SourcesScreen", () => {
  afterEach(cleanup);

  test("shows truthful source cards, adapter explainer and never list", () => {
    render(<SourcesScreen />);
    expect(screen.getByRole("heading", { name: "SEC EDGAR" })).toBeDefined();
    expect(screen.getByRole("heading", { name: "BLS / BEA / Treasury" })).toBeDefined();
    expect(screen.getByRole("heading", { name: "How a new market is added" })).toBeDefined();
    expect(screen.getByText("• No advice")).toBeDefined();
    expect(screen.queryByText(/FRED/)).toBeNull();
  });
});
