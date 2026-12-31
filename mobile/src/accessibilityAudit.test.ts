// Code-level accessibility audit (P03-031 touch targets, P03-032
// screen-reader labels). This proves every pressable in source carries
// a role + label and interactive styles meet the 44pt minimum; real
// screen-reader/device verification remains a separate native step.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, test } from "vitest";

function sourceFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return sourceFiles(path);
    return entry.name.endsWith(".tsx") && !entry.name.includes(".test.") ? [path] : [];
  });
}

const files = [...sourceFiles(join(process.cwd(), "src")), join(process.cwd(), "App.tsx")];

describe("mobile accessibility audit", () => {
  test("every Pressable carries accessibilityRole and accessibilityLabel", () => {
    const offenders: string[] = [];
    for (const file of files) {
      const source = readFileSync(file, "utf8");
      let index = source.indexOf("<Pressable");
      while (index !== -1) {
        const chunk = source.slice(index, index + 900);
        if (!chunk.includes("accessibilityRole") || !chunk.includes("accessibilityLabel")) {
          offenders.push(`${file}:${source.slice(0, index).split("\n").length}`);
        }
        index = source.indexOf("<Pressable", index + 1);
      }
    }
    expect(offenders).toEqual([]);
  });

  test("interactive minHeight values meet the 44pt target", () => {
    const offenders: string[] = [];
    for (const file of files) {
      const source = readFileSync(file, "utf8");
      for (const match of source.matchAll(/minHeight:\s*(\d+)/g)) {
        const value = Number(match[1]);
        // The ticker strip (32) is a non-interactive container; its
        // retry pressable carries its own 44.
        if (value < 44) {
          const before = source.slice(Math.max(0, match.index - 80), match.index);
          if (!before.includes("strip:")) offenders.push(`${file}: minHeight ${value}`);
        }
      }
    }
    expect(offenders).toEqual([]);
  });

  test("loading states announce politely where screens load data", () => {
    const withLiveRegion = files.filter((file) =>
      readFileSync(file, "utf8").includes('accessibilityLiveRegion="polite"'),
    );
    expect(withLiveRegion.length).toBeGreaterThanOrEqual(3);
  });
});
