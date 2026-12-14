import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { SavedScreen } from "./SavedScreen";
import { initI18n } from "@siftly/shared";

initI18n();

describe("SavedScreen", () => {
  afterEach(cleanup);

  test("fails closed naming the missing saved-list backend", () => {
    const onBrowse = vi.fn();
    render(<SavedScreen onBrowseCompanies={onBrowse} />);
    // One empty message only: the card naming the missing backend.
    expect(screen.queryByText("You have no saved analyses yet.")).toBeNull();
    expect(
      screen.getByText("Not available yet — saved analyses are not stored by the backend."),
    ).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Browse companies" }));
    expect(onBrowse).toHaveBeenCalled();
  });
});
