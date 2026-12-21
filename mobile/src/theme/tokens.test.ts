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

describe("mobile black-and-white design tokens", () => {
  it("carries the same black-and-white values as the web", () => {
    expect(themes.light.background).toBe("#f7f7f7");
    expect(themes.light.panel).toBe("#ffffff");
    expect(themes.light.text).toBe("#111111");
    expect(themes.light.sidebarFrom).toBe("#111111");
    expect(themes.light.sidebarTo).toBe("#000000");
    expect(themes.light.gold).toBe("#7a7a7a");
    expect(themes.light.sage).toBe("#8a8a8a");
    expect(themes.light.olive).toBe("#262626");
    expect(themes.dark.background).toBe("#0a0a0a");
    expect(themes.dark.panel).toBe("#161616");
    expect(themes.dark.text).toBe("#f5f5f5");
    // The black chrome is the same in both themes, as on the web.
    expect(themes.dark.sidebarFrom).toBe(themes.light.sidebarFrom);
    expect(themes.dark.sidebarTo).toBe(themes.light.sidebarTo);
    expect(tokens.radius.card).toBe(16);
    expect(tokens.layout.minTarget).toBe(44);
  });

  it("is fully monochrome: every palette value is black, white, or grey", () => {
    for (const mode of ["light", "dark"] as ThemeMode[]) {
      for (const value of Object.values(themes[mode])) {
        const clean = value.replace("#", "");
        expect(clean.slice(0, 2)).toBe(clean.slice(2, 4));
        expect(clean.slice(2, 4)).toBe(clean.slice(4, 6));
      }
    }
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
