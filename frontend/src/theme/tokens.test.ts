import { describe, expect, it } from "vitest";
import { applyTheme } from "./applyTheme";
import { themes, tokens, type ThemeMode } from "./tokens";

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace("#", "");
  return [
    parseInt(clean.slice(0, 2), 16),
    parseInt(clean.slice(2, 4), 16),
    parseInt(clean.slice(4, 6), 16),
  ];
}

function relativeLuminance(hex: string): number {
  const [r, g, b] = hexToRgb(hex).map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrastRatio(a: string, b: string): number {
  const l1 = relativeLuminance(a);
  const l2 = relativeLuminance(b);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

describe("design tokens", () => {
  it("uses the black-and-white palette, light by default", () => {
    expect(tokens.color.background).toBe("#f7f7f7");
    expect(tokens.color.panel).toBe("#ffffff");
    expect(tokens.color.text).toBe("#111111");
    expect(tokens.color.forest).toBe("#111111");
    expect(tokens.color.forestDeep).toBe("#000000");
    expect(tokens.color.gold).toBe("#7a7a7a");
    expect(tokens.color.sage).toBe("#8a8a8a");
    expect(tokens.color.olive).toBe("#262626");
    expect(tokens.color.aboveMedian).toBe("#111111");
    expect(tokens.color.belowMedian).toBe("#595959");
    expect(tokens.color.accent).toBe("#000000");
    expect(tokens.color.onAccent).toBe("#ffffff");
    expect(themes.light.background).toBe("#f7f7f7");
    expect(themes.dark.background).toBe("#0a0a0a");
    expect(themes.dark.panel).toBe("#161616");
    expect(themes.dark.text).toBe("#f5f5f5");
    // The black sidebar is the same in both themes.
    expect(themes.dark.sidebarFrom).toBe(themes.light.sidebarFrom);
    expect(themes.dark.sidebarTo).toBe(themes.light.sidebarTo);
    expect(tokens.font.display).toContain("Playfair Display");
    expect(tokens.font.mono).toContain("IBM Plex Mono");
    expect(tokens.font.urdu).toContain("Noto Nastaliq Urdu");
  });

  it("is fully monochrome: every palette value is black, white, or grey", () => {
    for (const mode of ["dark", "light"] as ThemeMode[]) {
      for (const value of Object.values(themes[mode])) {
        const [r, g, b] = hexToRgb(value);
        expect(r).toBe(g);
        expect(g).toBe(b);
      }
    }
  });

  it("meets WCAG AA contrast ratio (>= 4.5:1) for text pairs in dark and light themes", () => {
    for (const mode of ["dark", "light"] as ThemeMode[]) {
      const palette = themes[mode];
      expect(contrastRatio(palette.text, palette.background)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.text, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.textMuted, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.companyDot, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.peerMedian, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.aboveMedian, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.belowMedian, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(
        contrastRatio(palette.accentButtonText, palette.accentButtonBg),
      ).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.textMuted, palette.background)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.sidebarText, palette.sidebarFrom)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.sidebarMuted, palette.sidebarFrom)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.sidebarText, palette.sidebarPanel)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.gold, palette.sidebarTo)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.tapeGreen, palette.sidebarTo)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.tapeRed, palette.sidebarTo)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.error, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.dangerText, palette.dangerBg)).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("keeps accent text readable on the accent background", () => {
    expect(contrastRatio(tokens.color.onAccent, tokens.color.accent)).toBeGreaterThanOrEqual(4.5);
  });

  it("uses 16px cards, 12px sidebar panels and pill buttons (brief section 3)", () => {
    expect(tokens.radius.card).toBe(16);
    expect(tokens.radius.panel).toBe(12);
    expect(tokens.radius.tile).toBe(9);
    expect(tokens.radius.pill).toBe(999);
    expect(tokens.layout.sidebar).toBe(232);
    expect(tokens.layout.minTarget).toBe(44);
  });

  it("applies selected theme mode to document root", () => {
    applyTheme();
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#f7f7f7");

    applyTheme("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#0a0a0a");
  });
});
