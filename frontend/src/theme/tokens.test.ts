import { describe, expect, it } from "vitest";
import { tokens } from "./tokens";

/** WCAG relative luminance of an #rrggbb colour. */
function luminance(hex: string): number {
  const channels = [1, 3, 5].map((at) => {
    const value = parseInt(hex.slice(at, at + 2), 16) / 255;
    return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

function contrastRatio(foreground: string, background: string): number {
  const lighter = Math.max(luminance(foreground), luminance(background));
  const darker = Math.min(luminance(foreground), luminance(background));
  return (lighter + 0.05) / (darker + 0.05);
}

describe("design tokens", () => {
  it("uses the brief's dark violet-ink palette", () => {
    expect(tokens.color.background).toBe("#0c0a1d");
    expect(tokens.color.panel).toBe("#15122b");
    expect(tokens.color.border).toBe("#2a2650");
    expect(tokens.color.companyDot).toBe("#9fb0ff");
    expect(tokens.color.peerMedian).toBe("#ffb454");
    expect(tokens.color.aboveMedian).toBe("#5fe0b7");
    expect(tokens.color.belowMedian).toBe("#ff7a6b");
    // Accent, on-accent and improving are tokens too (M-P3-16): the
    // stylesheet must not fall back to hard-coded colours for them.
    expect(tokens.color.accent).toBe("#ffb454");
    expect(tokens.color.onAccent).toBe("#0c0a1d");
    expect(tokens.color.improving).toBe("#5fe0b7");
  });

  it("keeps text contrast at least 4.5:1 on background and panels", () => {
    for (const foreground of [
      tokens.color.text,
      tokens.color.textMuted,
      tokens.color.companyDot,
      tokens.color.peerMedian,
      tokens.color.aboveMedian,
      tokens.color.belowMedian,
    ]) {
      expect(contrastRatio(foreground, tokens.color.background)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(foreground, tokens.color.panel)).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("keeps accent text readable on the accent background", () => {
    expect(contrastRatio(tokens.color.onAccent, tokens.color.accent)).toBeGreaterThanOrEqual(
      4.5,
    );
  });

  it("uses 10px panel radius and pill buttons", () => {
    expect(tokens.radius.panel).toBe(10);
    expect(tokens.radius.pill).toBe(999);
  });
});
