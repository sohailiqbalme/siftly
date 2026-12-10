import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { Icon, ICON_NAMES } from "./Icon";

// Vitest runs with the workspace root as the working directory.
const SRC_DIR = join(process.cwd(), "src");

const BANNED_ICON_WORDS = /robot|sparkle|magic[\s-]?wand|brain|ai[- ]badge/i;
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u;

function listSourceFiles(dir: string): string[] {
  const found: string[] = [];
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) {
      if (entry !== "node_modules") {
        found.push(...listSourceFiles(full));
      }
    } else if (
      (full.endsWith(".ts") || full.endsWith(".tsx")) &&
      !full.endsWith(".test.ts") &&
      !full.endsWith(".test.tsx")
    ) {
      found.push(full);
    }
  }
  return found;
}

describe("Icon", () => {
  test("renders every allowed icon hidden from assistive technology", () => {
    for (const name of ICON_NAMES) {
      const { container, unmount } = render(<Icon name={name} />);
      expect(screen.queryByLabelText(`icon-${name}`)).toBeNull();
      expect(container.querySelector("span")?.getAttribute("aria-hidden")).toBe("true");
      expect(container.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
      unmount();
    }
    expect(ICON_NAMES).toHaveLength(12);
  });

  test("no banned icon name or emoji appears in any web source file", () => {
    const offenders: string[] = [];
    for (const file of listSourceFiles(SRC_DIR)) {
      const text = readFileSync(file, "utf-8");
      if (BANNED_ICON_WORDS.test(text) || EMOJI.test(text)) {
        offenders.push(file);
      }
    }
    expect(offenders).toEqual([]);
  });
});
