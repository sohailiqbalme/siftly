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
  it("uses the v6 sage/cream/forest palette, light by default", () => {
    expect(tokens.color.background).toBe("#f4f1e7");
    expect(tokens.color.panel).toBe("#fffdf6");
    expect(tokens.color.text).toBe("#262b23");
    expect(tokens.color.forest).toBe("#22382a");
    expect(tokens.color.forestDeep).toBe("#15261b");
    expect(tokens.color.gold).toBe("#c9a45c");
    expect(tokens.color.sage).toBe("#7d8b74");
    expect(tokens.color.olive).toBe("#5f7052");
    expect(tokens.color.aboveMedian).toBe("#1e7a3c");
    expect(tokens.color.belowMedian).toBe("#c0392b");
    expect(tokens.color.accent).toBe("#22382a");
    expect(tokens.color.onAccent).toBe("#fffdf6");
    expect(themes.light.background).toBe("#f4f1e7");
    expect(themes.dark.background).toBe("#141a15");
    expect(themes.dark.panel).toBe("#1c241d");
    expect(themes.dark.text).toBe("#e9eee0");
    // The forest sidebar is the same in both themes.
    expect(themes.dark.sidebarFrom).toBe(themes.light.sidebarFrom);
    expect(themes.dark.sidebarTo).toBe(themes.light.sidebarTo);
    expect(tokens.font.display).toContain("Playfair Display");
    expect(tokens.font.mono).toContain("IBM Plex Mono");
    expect(tokens.font.urdu).toContain("Noto Nastaliq Urdu");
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
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#f4f1e7");

    applyTheme("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#141a15");
  });
});
