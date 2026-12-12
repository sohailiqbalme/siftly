import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { EvidenceChip } from "./EvidenceChip";

initI18n();

describe("EvidenceChip", () => {
  test("renders a plain span, not a button, when no opener is supplied", () => {
    render(<EvidenceChip source="SEC EDGAR" filedDate="2025-11-03" />);
    expect(screen.getByText("SEC EDGAR · filed 3 Nov 2025")).toBeDefined();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText("SEC EDGAR · filed 3 Nov 2025").tagName).toBe("SPAN");
  });

  test("renders a button naming the figure when an opener is supplied", () => {
    const onOpen = vi.fn();
    render(
      <EvidenceChip source="SEC EDGAR" filedDate="2025-11-03" onOpen={onOpen} figureName="P/E" />,
    );
    const chip = screen.getByRole("button", { name: "P/E: SEC EDGAR · filed 3 Nov 2025" });
    fireEvent.click(chip);
    expect(onOpen).toHaveBeenCalledTimes(1);
  });

  test("renders a button named by the source alone when no figure name is given", () => {
    const onOpen = vi.fn();
    render(<EvidenceChip source="SEC EDGAR" filedDate={null} onOpen={onOpen} />);
    expect(screen.getByRole("button", { name: "SEC EDGAR" })).toBeDefined();
  });
});
