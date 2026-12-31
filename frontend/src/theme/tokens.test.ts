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
  it("uses the FE-06 obsidian and lime palette, dark by default, with warm stone light mode", () => {
    expect(tokens.color.background).toBe("#0a0a0a");
    expect(tokens.color.panel).toBe("#151616");
    expect(tokens.color.text).toBe("#ffffff");
    expect(tokens.color.forest).toBe("#0c0c0c");
    expect(tokens.color.forestDeep).toBe("#000000");
    expect(tokens.color.gold).toBe("#ccff00");
    expect(tokens.color.sage).toBe("#62daba");
    expect(tokens.color.olive).toBe("#ccff00");
    expect(tokens.color.aboveMedian).toBe("#62daba");
    expect(tokens.color.belowMedian).toBe("#ff9aab");
    expect(tokens.color.accent).toBe("#ccff00");
    expect(tokens.color.onAccent).toBe("#101400");
    expect(themes.dark.background).toBe("#0a0a0a");
    expect(themes.dark.panel).toBe("#151616");
    expect(themes.dark.text).toBe("#ffffff");
    expect(themes.light.background).toBe("#ebebe8");
    expect(themes.light.shell).toBe("#fcfbf9");
    expect(themes.light.backgroundSecondary).toBe("#eeefea");
    expect(themes.light.panel).toBe("#ffffff");
    expect(themes.light.text).toBe("#000000");
    expect(tokens.font.display).toContain("Space Grotesk");
    expect(tokens.font.italic).toContain("Playfair Display");
    expect(tokens.font.mono).toContain("JetBrains Mono");
    expect(tokens.font.urdu).toContain("Noto Sans Arabic");
  });

  it("uses distinct semantic accents with non-greyscale signal colors in dark and light themes", () => {
    expect(themes.dark.lime).toBe("#ccff00");
    expect(themes.dark.positive).toBe("#62daba");
    expect(themes.dark.negative).toBe("#ff9aab");
    expect(themes.light.actionText).toBe("#475900");
    expect(themes.light.positive).toBe("#00624f");
    expect(themes.light.negative).toBe("#ae2448");
  });

  it("meets WCAG AA contrast ratio (>= 4.5:1) for text pairs in dark and light themes", () => {
    for (const mode of ["dark", "light"] as ThemeMode[]) {
      const palette = themes[mode];
      expect(contrastRatio(palette.text, palette.background)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.text, palette.panel)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.textMuted, palette.panel)).toBeGreaterThanOrEqual(4.5);
      // Evidence-drawer meta grid / formula sit on the raised surface:
      // dt uses secondary, dd/pre use ink (CI run 53052110450).
      expect(contrastRatio(palette.ink, palette.raised)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(palette.secondary, palette.raised)).toBeGreaterThanOrEqual(4.5);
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

  it("uses FE-06 32px cards, 24px panels, 14px tiles and pill buttons with >= 44px touch targets", () => {
    expect(tokens.radius.shell).toBe(40);
    expect(tokens.radius.card).toBe(32);
    expect(tokens.radius.panel).toBe(24);
    expect(tokens.radius.tile).toBe(14);
    expect(tokens.radius.pill).toBe(999);
    expect(tokens.layout.minTarget).toBe(44);
  });

  it("applies selected theme mode to document root (dark default, light override)", () => {
    applyTheme();
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#0a0a0a");

    applyTheme("light");
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#ebebe8");
  });
});
