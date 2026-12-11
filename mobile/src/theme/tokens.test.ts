import { describe, expect, it } from "vitest";
import { fontCandidates, themes, tokens, type ThemeMode } from "./tokens";

function relativeLuminance(hex: string): number {
  const clean = hex.replace("#", "");
  const [r, g, b] = [0, 2, 4].map((offset) => {
    const s = parseInt(clean.slice(offset, offset + 2), 16) / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrastRatio(a: string, b: string): number {
  const [lighter, darker] = [relativeLuminance(a), relativeLuminance(b)].sort((x, y) => y - x);
  return (lighter + 0.05) / (darker + 0.05);
}

describe("mobile v6 design tokens", () => {
  it("carries the same sage/cream/forest values as the web (T02)", () => {
    expect(themes.light.background).toBe("#f4f1e7");
    expect(themes.light.panel).toBe("#fffdf6");
    expect(themes.light.text).toBe("#262b23");
    expect(themes.light.sidebarFrom).toBe("#22382a");
    expect(themes.light.sidebarTo).toBe("#15261b");
    expect(themes.light.gold).toBe("#c9a45c");
    expect(themes.light.sage).toBe("#7d8b74");
    expect(themes.light.olive).toBe("#5f7052");
    expect(themes.dark.background).toBe("#141a15");
    expect(themes.dark.panel).toBe("#1c241d");
    expect(themes.dark.text).toBe("#e9eee0");
    // The forest chrome is the same in both themes, as on the web.
    expect(themes.dark.sidebarFrom).toBe(themes.light.sidebarFrom);
    expect(themes.dark.sidebarTo).toBe(themes.light.sidebarTo);
    expect(tokens.radius.card).toBe(16);
    expect(tokens.layout.minTarget).toBe(44);
  });

  it("meets WCAG AA (>= 4.5:1) for text pairs in both themes", () => {
    for (const mode of ["light", "dark"] as ThemeMode[]) {
      const palette = themes[mode];
      expect(contrastRatio(palette.text, palette.background)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.text, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.textMuted, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.textMuted, palette.background)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.error, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(
        contrastRatio(palette.accentButtonText, palette.accentButtonBg),
      ).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.sidebarText, palette.sidebarFrom)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.sidebarMuted, palette.sidebarFrom)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.gold, palette.sidebarTo)).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("uses honest platform font fallbacks (web fonts are not bundled)", () => {
    expect(fontCandidates.display.ios).toBe("Georgia");
    expect(fontCandidates.display.android).toBe("serif");
    expect(fontCandidates.mono.android).toBe("monospace");
  });
});
