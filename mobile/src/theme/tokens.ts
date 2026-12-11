/**
 * Siftly design tokens, v6 (sage / cream / serif) — mobile copy of the
 * plain values chosen for the web in T02 (frontend/src/theme/tokens.ts).
 * The two files must carry identical palette values; tokens.test.ts here
 * pins the v6 values and the AA text pairs. A shared tokens package is
 * the phase-two cleanup (see tasks.md T15 parity note).
 *
 * Fonts: Playfair Display / Inter / IBM Plex Mono are NOT bundled with
 * the mobile app (no font files added), so the roles below use honest
 * platform fallbacks — Georgia/serif for display, the system sans for
 * body, Menlo/monospace for figures. Bundling the licensed web fonts is
 * a phase-two item.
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
  radius: { card: 16, panel: 12, tile: 9, pill: 999 },
  spacing: { xs: 4, sm: 8, md: 16, lg: 22, xl: 28, xxl: 36, page: 20 },
  type: { headline: 32, sectionHeading: 22, body: 15, small: 13, label: 11 },
  layout: { minTarget: 44, tabBar: 60, tape: 32 },
} as const;

/** Font roles (platform fallbacks, see header). `Platform.select` picks
 * per OS in ThemeContext; these are the candidate names. */
export const fontCandidates = {
  display: { ios: "Georgia", android: "serif", default: "serif" },
  body: { ios: "System", android: "sans-serif", default: "sans-serif" },
  mono: { ios: "Menlo", android: "monospace", default: "monospace" },
} as const;
