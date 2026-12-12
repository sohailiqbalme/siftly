import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { MoreScreen } from "./MoreScreen";
import { initI18n } from "@siftly/shared";

initI18n();

describe("MoreScreen", () => {
  afterEach(cleanup);

  test("lists Saved, Learn, Docs, Sources, Settings and Legal entries", () => {
    const onOpen = vi.fn();
    render(<MoreScreen onOpen={onOpen} />);
    for (const label of [
      "Saved",
      "Learn",
      "Documentation",
      "Sources",
      "Settings",
      "Privacy",
      "Terms",
      "Disclosures",
    ]) {
      expect(screen.getByRole("button", { name: label })).toBeDefined();
    }
    fireEvent.click(screen.getByRole("button", { name: "Sources" }));
    expect(onOpen).toHaveBeenCalledWith("sources");
  });
});
