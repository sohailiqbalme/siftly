export type ThemeMode = "dark" | "light";

export interface ThemePalette {
  background: string;
  backgroundSecondary: string;
  panel: string;
  panelElevated: string;
  glassBg: string;
  glassBorder: string;
  clayBg: string;
  clayHighlight: string;
  clayShadowDark: string;
  clayShadowLight: string;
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
  accentIndigo: string;
  accentPurple: string;
  accentCyan: string;
  accentCoral: string;
  accentMint: string;
  accentLavender: string;
  accentButtonBg: string;
  accentButtonText: string;
}

const darkPalette: ThemePalette = {
  background: "#0c0a1d",
  backgroundSecondary: "#13102a",
  panel: "#15122b",
  panelElevated: "#1e193d",
  glassBg: "rgba(24, 20, 48, 0.72)",
  glassBorder: "rgba(184, 179, 217, 0.18)",
  clayBg: "#1a1636",
  clayHighlight: "rgba(196, 181, 253, 0.14)",
  clayShadowDark: "rgba(4, 3, 14, 0.78)",
  clayShadowLight: "rgba(129, 140, 248, 0.12)",
  border: "#2a2650",
  text: "#f4f2ff",
  textMuted: "#b8b3d9",
  companyDot: "#9fb0ff",
  peerMedian: "#ffb454",
  aboveMedian: "#5fe0b7",
  belowMedian: "#ff7a6b",
  focus: "#ffb454",
  skeleton: "#241f42",
  error: "#ff7a6b",
  accentIndigo: "#6366f1",
  accentPurple: "#a855f7",
  accentCyan: "#22d3ee",
  accentCoral: "#ff7a6b",
  accentMint: "#5fe0b7",
  accentLavender: "#c4b5fd",
  accentButtonBg: "#4f46e5",
  accentButtonText: "#ffffff",
};

const lightPalette: ThemePalette = {
  background: "#f3effd",
  backgroundSecondary: "#ebe4fc",
  panel: "#faf8ff",
  panelElevated: "#ffffff",
  glassBg: "rgba(255, 255, 255, 0.76)",
  glassBorder: "rgba(99, 102, 241, 0.22)",
  clayBg: "#ffffff",
  clayHighlight: "rgba(255, 255, 255, 0.92)",
  clayShadowDark: "rgba(88, 74, 148, 0.18)",
  clayShadowLight: "rgba(255, 255, 255, 0.95)",
  border: "#d5ccf0",
  text: "#1a1438",
  textMuted: "#4c4470",
  companyDot: "#4338ca",
  peerMedian: "#b45309",
  aboveMedian: "#047857",
  belowMedian: "#be123c",
  focus: "#4f46e5",
  skeleton: "#e2daf8",
  error: "#be123c",
  accentIndigo: "#4f46e5",
  accentPurple: "#7e22ce",
  accentCyan: "#0e7490",
  accentCoral: "#be123c",
  accentMint: "#047857",
  accentLavender: "#8b5cf6",
  accentButtonBg: "#4f46e5",
  accentButtonText: "#ffffff",
};

export const themes: Record<ThemeMode, ThemePalette> = {
  dark: darkPalette,
  light: lightPalette,
};

export const tokens = {
  color: {
    /** Page background: dark violet-ink. */
    background: "#0c0a1d",
    /** Panel background. */
    panel: "#15122b",
    /** Panel border. */
    border: "#2a2650",
    /** Primary text on background and panels. */
    text: "#f4f2ff",
    /** Secondary text on background and panels. */
    textMuted: "#b8b3d9",
    /** The company being viewed: periwinkle dot. */
    companyDot: "#9fb0ff",
    /** Peer median line: amber. */
    peerMedian: "#ffb454",
    /** Above the median / improving: mint. */
    aboveMedian: "#5fe0b7",
    /** Below the median / worsening: coral. */
    belowMedian: "#ff7a6b",
    /** Keyboard focus outline: amber, 2px. */
    focus: "#ffb454",
    /** Accent: amber, for pressed pills and accent buttons. */
    accent: "#ffb454",
    /** Text on an accent background. */
    onAccent: "#0c0a1d",
    /** Improving / live status: mint. */
    improving: "#5fe0b7",
    /** Skeleton blocks while content loads. */
    skeleton: "#241f42",
    /** Error / not-available accent (coral, same as below-median). */
    error: "#ff7a6b",
  },
  themes,
  radius: {
    panel: 20,
    card: 22,
    pill: 999,
  },
  border: {
    panel: 1,
    focus: 2,
  },
  font: {
    display: "'Bricolage Grotesque', 'Inter', system-ui, sans-serif",
    body: "'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif",
  },
  type: {
    headline: 52,
    ticker: 96,
    sectionHeading: 28,
    body: 16,
    small: 13,
  },
  spacing: {
    xs: 4,
    sm: 8,
    md: 16,
    lg: 24,
    xl: 32,
    xxl: 48,
  },
  breakpoint: {
    phone: 360,
    tablet: 768,
    desktop: 1280,
  },
} as const;
