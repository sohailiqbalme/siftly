/**
 * Siftly design tokens: black and white (monochrome) — mobile copy of the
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
