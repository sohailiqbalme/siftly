/**
 * Siftly design tokens: black and white (monochrome) with serif display type.
 *
 * Plain values only — no CSS, no React — so the mobile app can consume
 * the same numbers later (T15) without a shared package today. This file
 * is the single source: components and index.css read these values
 * through applyTheme's CSS variables, never hard-coded colours.
 *
 * Light is white/off-white with black ink; dark inverts to a black
 * ground with white ink. The black sidebar is the same in both. Every text pair meets WCAG AA (>= 4.5:1) in
 * both themes — tokens.test.ts checks the pairs. Where a brief colour
 * is too light for small text (mid greys), it stays a decorative /
 * graphical token and the text role uses its darker sibling.
 */

export type ThemeMode = "light" | "dark";

export interface ThemePalette {
  background: string;
  backgroundSecondary: string;
  panel: string;
  panelElevated: string;
  border: string;
  text: string;
  textMuted: string;
  companyDot: string;
  peerMedian: string;
  aboveMedian: string;
  belowMedian: string;
  focus: string;
  skeleton: string;
  error: string;
  dangerBg: string;
  dangerText: string;
  accentButtonBg: string;
  accentButtonText: string;
  sidebarFrom: string;
  sidebarTo: string;
  sidebarPanel: string;
  sidebarText: string;
  sidebarMuted: string;
  gold: string;
  sage: string;
  olive: string;
  softFill: string;
  beige: string;
  tapeGreen: string;
  tapeRed: string;
}

const lightPalette: ThemePalette = {
  background: "#f7f7f7",
  backgroundSecondary: "#efefef",
  panel: "#ffffff",
  panelElevated: "#ffffff",
  border: "#d9d9d9",
  text: "#111111",
  textMuted: "#4d4d4d",
  companyDot: "#111111",
  peerMedian: "#595959",
  aboveMedian: "#111111",
  belowMedian: "#595959",
  focus: "#000000",
  skeleton: "#e0e0e0",
  error: "#111111",
  dangerBg: "#000000",
  dangerText: "#ffffff",
  accentButtonBg: "#000000",
  accentButtonText: "#ffffff",
  sidebarFrom: "#111111",
  sidebarTo: "#000000",
  sidebarPanel: "#262626",
  sidebarText: "#f5f5f5",
  sidebarMuted: "#bdbdbd",
  gold: "#7a7a7a",
  sage: "#8a8a8a",
  olive: "#262626",
  softFill: "#f0f0f0",
  beige: "#e8e8e8",
  tapeGreen: "#ffffff",
  tapeRed: "#a6a6a6",
};

const darkPalette: ThemePalette = {
  background: "#0a0a0a",
  backgroundSecondary: "#111111",
  panel: "#161616",
  panelElevated: "#1f1f1f",
  border: "#2e2e2e",
  text: "#f5f5f5",
  textMuted: "#b8b8b8",
  companyDot: "#ffffff",
  peerMedian: "#d4d4d4",
  aboveMedian: "#ffffff",
  belowMedian: "#a6a6a6",
  focus: "#ffffff",
  skeleton: "#2e2e2e",
  error: "#ffffff",
  dangerBg: "#f5f5f5",
  dangerText: "#000000",
  accentButtonBg: "#f5f5f5",
  accentButtonText: "#000000",
  sidebarFrom: "#111111",
  sidebarTo: "#000000",
  sidebarPanel: "#262626",
  sidebarText: "#f5f5f5",
  sidebarMuted: "#bdbdbd",
  gold: "#8a8a8a",
  sage: "#737373",
  olive: "#d4d4d4",
  softFill: "#1f1f1f",
  beige: "#262626",
  tapeGreen: "#ffffff",
  tapeRed: "#a6a6a6",
};

export const themes: Record<ThemeMode, ThemePalette> = {
  light: lightPalette,
  dark: darkPalette,
};

export const tokens = {
  color: {
    background: lightPalette.background,
    panel: lightPalette.panel,
    border: lightPalette.border,
    text: lightPalette.text,
    textMuted: lightPalette.textMuted,
    companyDot: lightPalette.companyDot,
    peerMedian: lightPalette.peerMedian,
    aboveMedian: lightPalette.aboveMedian,
    belowMedian: lightPalette.belowMedian,
    focus: lightPalette.focus,
    accent: lightPalette.accentButtonBg,
    onAccent: lightPalette.accentButtonText,
    improving: lightPalette.aboveMedian,
    skeleton: lightPalette.skeleton,
    error: lightPalette.error,
    danger: lightPalette.dangerBg,
    onDanger: lightPalette.dangerText,
    gold: lightPalette.gold,
    sage: lightPalette.sage,
    olive: lightPalette.olive,
    forest: lightPalette.sidebarFrom,
    forestDeep: lightPalette.sidebarTo,
  },
  themes,
  radius: { card: 16, panel: 12, tile: 9, pill: 999 },
  border: { panel: 1, focus: 2 },
  font: {
    display: "'Playfair Display', Georgia, serif",
    body: "'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif",
    mono: "'IBM Plex Mono', ui-monospace, 'SF Mono', monospace",
    urdu: "'Noto Nastaliq Urdu', serif",
  },
  type: {
    headline: 52,
    ticker: 52,
    tickerSmall: 40,
    sectionHeading: 28,
    body: 14,
    landingBody: 16,
    small: 13,
    label: 11,
  },
  spacing: { xs: 4, sm: 8, md: 16, lg: 22, xl: 28, xxl: 36, page: 34, pageSmall: 20 },
  motion: { hover: 120, menu: 160, page: 220, chart: 700, counter: 600, tapePxPerSecond: 40 },
  breakpoint: { phone: 360, tablet: 768, rail: 1100, desktop: 1280 },
  layout: { sidebar: 232, rail: 72, rightRail: 348, minTarget: 44 },
} as const;
