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
  it("uses cosmic indigo and soft lavender dual-theme palette", () => {
    expect(tokens.color.background).toBe("#0c0a1d");
    expect(tokens.color.panel).toBe("#15122b");
    expect(tokens.color.text).toBe("#f4f2ff");
    expect(tokens.color.companyDot).toBe("#9fb0ff");
    expect(tokens.color.aboveMedian).toBe("#5fe0b7");
    expect(tokens.color.belowMedian).toBe("#ff7a6b");
    // Accent, on-accent and improving are tokens too (M-P3-16): the
    // stylesheet must not fall back to hard-coded colours for them.
    expect(tokens.color.accent).toBe("#ffb454");
    expect(tokens.color.onAccent).toBe("#0c0a1d");
    expect(tokens.color.improving).toBe("#5fe0b7");
    expect(themes.light.background).toBe("#f3effd");
    expect(themes.light.panel).toBe("#faf8ff");
    expect(themes.light.text).toBe("#1a1438");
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
    }
  });

  it("keeps accent text readable on the accent background", () => {
    expect(contrastRatio(tokens.color.onAccent, tokens.color.accent)).toBeGreaterThanOrEqual(4.5);
  });

  // The panel radius is 20px in the Mac's clay rework (acef153), not the
  // 10px of the v3 brief: the token test follows the built design.
  it("uses 20px panel radius and pill buttons", () => {
    expect(tokens.radius.panel).toBe(20);
    expect(tokens.radius.pill).toBe(999);
  });

  it("applies selected theme mode to document root", () => {
    applyTheme("light");
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#f3effd");

    applyTheme("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#0c0a1d");
  });
  });
});
