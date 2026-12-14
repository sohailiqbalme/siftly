import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { CompaniesScreen } from "./CompaniesScreen";

initI18n();

// Synthetic candidates only; the real list comes from the backend.
beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({
        prototype_test_set: [],
        sectors: { "Synthetic Sector": ["SYN1", "SYN2"], "Other Sector": ["SYN3"] },
      }),
    })),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("CompaniesScreen", () => {
  test("search and sector filter narrow the real candidate list", async () => {
    const onSelectCompany = vi.fn();
    render(<CompaniesScreen onSelectCompany={onSelectCompany} />);
    expect(await screen.findByRole("button", { name: "Open SYN1" })).toBeDefined();
    fireEvent.change(screen.getByLabelText("Search candidate companies"), {
      target: { value: "syn3" },
    });
    expect(screen.queryByRole("button", { name: "Open SYN1" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Open SYN3" }));
    expect(onSelectCompany).toHaveBeenCalledWith("SYN3");
    fireEvent.change(screen.getByLabelText("Search candidate companies"), {
      target: { value: "" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Synthetic Sector" }));
    expect(screen.queryByRole("button", { name: "Open SYN3" })).toBeNull();
    expect(screen.getByRole("button", { name: "Open SYN2" })).toBeDefined();
    expect(screen.getByText(/Prices not shown here/)).toBeDefined();
  });

  test("shows the result count and clearing filters restores every company", async () => {
    render(<CompaniesScreen onSelectCompany={() => undefined} />);
    expect(await screen.findByText("Showing 3 companies.")).toBeDefined();
    fireEvent.change(screen.getByLabelText("Search candidate companies"), {
      target: { value: "syn1" },
    });
    expect(screen.getByText("Showing 1 company.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Clear search and sector" }));
    expect(screen.getByText("Showing 3 companies.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Open SYN3" })).toBeDefined();
  });

  test("a no-match search offers to clear the filters", async () => {
    render(<CompaniesScreen onSelectCompany={() => undefined} />);
    expect(await screen.findByRole("button", { name: "Open SYN1" })).toBeDefined();
    fireEvent.change(screen.getByLabelText("Search candidate companies"), {
      target: { value: "no-such-company" },
    });
    expect(screen.getByText("No candidate company matches that search and sector.")).toBeDefined();
    expect(screen.getByText("Showing 0 companies.")).toBeDefined();
    const clearButtons = screen.getAllByRole("button", { name: "Clear search and sector" });
    fireEvent.click(clearButtons[clearButtons.length - 1]);
    expect(screen.getByRole("button", { name: "Open SYN1" })).toBeDefined();
  });
});
