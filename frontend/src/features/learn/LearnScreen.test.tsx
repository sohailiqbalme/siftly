import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test } from "vitest";
import { initI18n } from "@siftly/shared";
import { en, ur } from "@siftly/i18n";
import { LearnScreen } from "./LearnScreen";
import { LESSON_STRUCTURE } from "./lessonCatalogue";

const i18n = initI18n();

type LessonShape = {
  id: string;
  title: string;
  aim: string;
  note?: string;
  question: string;
  options: string[];
  answer: number;
  why: string;
};

const enLessons = (en as { learn: { lessons: LessonShape[] } }).learn.lessons;
const urLessons = (ur as { learn: { lessons: LessonShape[] } }).learn.lessons;
const enFormulas = (en as { docs: { formulas: { id: string }[] } }).docs.formulas;
const enRules = (en as { docs: { riskRules: { id: string }[] } }).docs.riskRules;

describe("LearnScreen", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(async () => {
    cleanup();
    window.localStorage.clear();
    await i18n.changeLanguage("en");
  });

  test("path shows all 14 lessons, honest device-only progress, and the glossary", () => {
    render(<LearnScreen />);
    expect(screen.getByText("Learn path")).toBeDefined();
    expect(screen.getByText("0 of 14 lessons done")).toBeDefined();
    expect(screen.getByText(/saved on this device only/)).toBeDefined();
    const path = screen.getByRole("region", { name: "The 14 lessons" });
    expect(within(path).getAllByRole("listitem")).toHaveLength(14);
    for (const lesson of enLessons) {
      expect(within(path).getByText(lesson.title)).toBeDefined();
    }
    // Glossary: tap a term, its catalogue definition appears.
    const glossary = screen.getByRole("region", { name: "Glossary" });
    fireEvent.click(within(glossary).getByRole("button", { name: "Gross margin" }));
    expect(
      within(glossary).getByText(
        /How much of each rupee\/dollar of sales is left after the direct cost/,
      ),
    ).toBeDefined();
    fireEvent.click(within(glossary).getByRole("button", { name: "Liquidity risk" }));
    expect(
      within(glossary).getByText(/Checks whether the company can pay its short-term bills/),
    ).toBeDefined();
  });

  test("a lesson renders catalogue content unchanged, checks the answer, and saves progress on this device", () => {
    render(<LearnScreen />);
    const path = screen.getByRole("region", { name: "The 14 lessons" });
    const growthItem = within(path).getByText("Growth: sales and profit").closest("li");
    expect(growthItem).not.toBeNull();
    fireEvent.click(
      within(growthItem as HTMLElement).getByRole("button", { name: /Start lesson/ }),
    );

    // Formula cards come from the catalogue, wording unchanged.
    expect(screen.getByText("Revenue growth")).toBeDefined();
    expect(screen.getByText(/How fast sales are growing/)).toBeDefined();
    expect(screen.getByText(/\(Revenue this period - Revenue last period\)/)).toBeDefined();
    expect(screen.getAllByText(/Illustrative numbers, not a real company/)).toHaveLength(2);

    // Wrong answer first: no explanation given away.
    fireEvent.click(screen.getByRole("button", { name: "10.0%" }));
    expect(screen.getByText(/Not quite/)).toBeDefined();
    // Correct answer: explanation from the worked example.
    fireEvent.click(screen.getByRole("button", { name: "11.1%" }));
    expect(screen.getByText(/Correct\. \(1,000 - 900\) \/ 900 = 11\.1%/)).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: /Mark this lesson done/ }));
    expect(screen.getByText("Lesson marked done on this device.")).toBeDefined();
    expect(JSON.parse(window.localStorage.getItem("siftly-learn-progress") ?? "[]")).toEqual([
      "growth",
    ]);

    fireEvent.click(screen.getByRole("button", { name: /Back to the lesson path/ }));
    expect(screen.getByText("1 of 14 lessons done")).toBeDefined();
    expect(screen.getByRole("progressbar").getAttribute("aria-valuenow")).toBe("1");

    // Reset clears device progress.
    fireEvent.click(screen.getByRole("button", { name: "Reset progress on this device" }));
    expect(screen.getByText("0 of 14 lessons done")).toBeDefined();
    expect(window.localStorage.getItem("siftly-learn-progress")).toBeNull();
  });

  test("valuation lesson names the missing price provider instead of showing figures", () => {
    render(<LearnScreen />);
    const path = screen.getByRole("region", { name: "The 14 lessons" });
    const item = within(path)
      .getByText("Valuation: price compared with figures")
      .closest("li") as HTMLElement;
    fireEvent.click(within(item).getByRole("button", { name: /Start lesson/ }));
    expect(screen.getByText(/free end-of-day price provider/)).toBeDefined();
    expect(screen.getByText(/show as Not available in the app/)).toBeDefined();
    expect(screen.getByText("Price-to-earnings (P/E)")).toBeDefined();
  });

  test("structure covers every formula once and every risk rule, in both languages", () => {
    expect(LESSON_STRUCTURE).toHaveLength(14);
    const formulaIds = LESSON_STRUCTURE.flatMap((entry) => entry.formulaIds);
    expect(formulaIds).toHaveLength(26);
    expect(new Set(formulaIds).size).toBe(26);
    expect([...formulaIds].sort()).toEqual(enFormulas.map((f) => f.id).sort());
    const ruleIds = new Set(LESSON_STRUCTURE.flatMap((entry) => entry.riskRuleIds));
    for (const rule of enRules) {
      expect(ruleIds.has(rule.id)).toBe(true);
    }
    // EN and UR lessons line up: same ids, same answer positions.
    expect(urLessons.map((l) => l.id)).toEqual(enLessons.map((l) => l.id));
    expect(urLessons.map((l) => l.answer)).toEqual(enLessons.map((l) => l.answer));
    for (const lesson of [...enLessons, ...urLessons]) {
      expect(lesson.options).toHaveLength(3);
      expect(lesson.answer).toBeGreaterThanOrEqual(0);
      expect(lesson.answer).toBeLessThan(lesson.options.length);
      expect(lesson.title.length).toBeGreaterThan(0);
      expect(lesson.why.length).toBeGreaterThan(0);
    }
    expect(LESSON_STRUCTURE.map((entry) => entry.id)).toEqual(enLessons.map((l) => l.id));
  });

  test("Urdu path renders the Urdu lesson titles", async () => {
    await i18n.changeLanguage("ur");
    render(<LearnScreen />);
    expect(screen.getByText("سیکھنے کا راستہ")).toBeDefined();
    expect(screen.getByText(urLessons[0].title)).toBeDefined();
    expect(screen.getByText(urLessons[13].title)).toBeDefined();
  });
});
