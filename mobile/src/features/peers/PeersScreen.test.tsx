import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { PeersScreen } from "./PeersScreen";
import { initI18n } from "@siftly/shared";

initI18n();

describe("PeersScreen", () => {
  afterEach(cleanup);

  test("without a company it says so and offers company choice", () => {
    const onChoose = vi.fn();
    render(<PeersScreen company={null} onChooseCompany={onChoose} />);
    expect(screen.getByText(/median and range, never a ranking/)).toBeDefined();
    expect(screen.getByText("Choose a company from Search first to open this view.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Choose a company" }));
    expect(onChoose).toHaveBeenCalled();
  });
});
