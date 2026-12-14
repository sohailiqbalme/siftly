/**
 * Siftly design tokens, v6 (sage / cream / serif; brief section 3).
 *
 * Plain values only — no CSS, no React — so the mobile app can consume
 * the same numbers later (T15) without a shared package today. This file
 * is the single source: components and index.css read these values
 * through applyTheme's CSS variables, never hard-coded colours.
 *
 * Light cream is the default theme; dark keeps the same roles with the
 * forest sidebar unchanged. Every text pair meets WCAG AA (>= 4.5:1) in
 * both themes — tokens.test.ts checks the pairs. Where a brief colour
 * is too light for small text (sage, amber), it stays a decorative /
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
  background: "#f4f1e7",
  backgroundSecondary: "#f4efe0",
  panel: "#fffdf6",
  panelElevated: "#fffdf6",
  border: "#eae2cb",
  text: "#262b23",
  textMuted: "#55654a",
  companyDot: "#43573a",
  peerMedian: "#8a5f1d",
  aboveMedian: "#1e7a3c",
  belowMedian: "#c0392b",
  focus: "#43573a",
  skeleton: "#eae2cb",
  error: "#b02a1e",
  dangerBg: "#c0392b",
  dangerText: "#fffdf6",
  accentButtonBg: "#22382a",
  accentButtonText: "#fffdf6",
  sidebarFrom: "#22382a",
  sidebarTo: "#15261b",
  sidebarPanel: "#2e4a38",
  sidebarText: "#d7e2cf",
  sidebarMuted: "#9db894",
  gold: "#c9a45c",
  sage: "#7d8b74",
  olive: "#5f7052",
  softFill: "#f4efe0",
  beige: "#f0ead6",
  tapeGreen: "#4ade80",
  tapeRed: "#f87171",
};

const darkPalette: ThemePalette = {
  background: "#141a15",
  backgroundSecondary: "#1a211b",
  panel: "#1c241d",
  panelElevated: "#232e25",
  border: "#2c362b",
  text: "#e9eee0",
  textMuted: "#aebfa5",
  companyDot: "#a8bf97",
  peerMedian: "#d9a84e",
  aboveMedian: "#4ade80",
  belowMedian: "#f87171",
  focus: "#c9a45c",
  skeleton: "#2c362b",
  error: "#f87171",
  dangerBg: "#b02a1e",
  dangerText: "#fffdf6",
  accentButtonBg: "#2e4a38",
  accentButtonText: "#e9eee0",
  sidebarFrom: "#22382a",
  sidebarTo: "#15261b",
  sidebarPanel: "#2e4a38",
  sidebarText: "#d7e2cf",
  sidebarMuted: "#9db894",
  gold: "#c9a45c",
  sage: "#7d8b74",
  olive: "#9db894",
  softFill: "#232e25",
  beige: "#2c362b",
  tapeGreen: "#4ade80",
  tapeRed: "#f87171",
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
