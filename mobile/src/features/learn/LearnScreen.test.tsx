import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { LearnScreen } from "./LearnScreen";
import { initI18n } from "@siftly/shared";

initI18n();

describe("LearnScreen", () => {
  afterEach(cleanup);

  test("lists all 14 lessons with number, title and aim", () => {
    render(<LearnScreen />);
    expect(screen.getByText("The 14 lessons")).toBeDefined();
    expect(screen.getByText("Lesson 1")).toBeDefined();
    expect(screen.getByText("Lesson 14")).toBeDefined();
    expect(screen.getByRole("heading", { name: "How the system works" })).toBeDefined();
  });
});
