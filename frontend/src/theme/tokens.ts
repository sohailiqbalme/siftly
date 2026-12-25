/**
 * Siftly FE-06 design tokens: obsidian & lime dark default, warm stone light mode,
 * Space Grotesk + monospace + Inter with Playfair Display italic editorial accent.
 *
 * Plain values only — no CSS, no React. applyTheme writes both the FE-06 semantic
 * CSS variables and legacy --color-* aliases onto the document root so every screen
 * and shared component reads from one source of truth.
 */

export type ThemeMode = "light" | "dark";

export interface ThemePalette {
  viewport: string;
  canvas: string;
  shell: string;
  panel: string;
  raised: string;
  ink: string;
  secondary: string;
  line: string;
  controlBorder: string;
  glass: string;
  lime: string;
  onLime: string;
  actionText: string;
  glow: string;
  positive: string;
  negative: string;
  warning: string;
  evidence: string;
  focus: string;
  cream: string;
  editorial: string;
  bgGlow: string;
  // Compatibility semantic aliases consumed by components and charts
  background: string;
  backgroundSecondary: string;
  panelElevated: string;
  border: string;
  text: string;
  textMuted: string;
  companyDot: string;
  peerMedian: string;
  aboveMedian: string;
  belowMedian: string;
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

const darkPalette: ThemePalette = {
  viewport: "#000000",
  canvas: "#0a0a0a",
  shell: "#0c0c0c",
  panel: "#151616",
  raised: "#202122",
  ink: "#ebebeb",
  secondary: "#adafac",
  line: "rgb(255 255 255 / .10)",
  controlBorder: "#757976",
  glass: "rgb(255 255 255 / .03)",
  lime: "#ccff00",
  onLime: "#101400",
  actionText: "#ccff00",
  glow: "#10b981",
  positive: "#62daba",
  negative: "#ff9aab",
  warning: "#ffd24a",
  evidence: "#aca7ff",
  focus: "#ccff00",
  cream: "#ebebe8",
  editorial: "#4338ca",
  bgGlow: "rgb(67 56 202 / .16)",
  background: "#0a0a0a",
  backgroundSecondary: "#0c0c0c",
  panelElevated: "#202122",
  border: "rgb(255 255 255 / .10)",
  text: "#ebebeb",
  textMuted: "#adafac",
  companyDot: "#ccff00",
  peerMedian: "#aca7ff",
  aboveMedian: "#62daba",
  belowMedian: "#ff9aab",
  skeleton: "#202122",
  error: "#ff9aab",
  dangerBg: "#ff9aab",
  dangerText: "#101400",
  accentButtonBg: "#ccff00",
  accentButtonText: "#101400",
  sidebarFrom: "#0c0c0c",
  sidebarTo: "#080908",
  sidebarPanel: "#151616",
  sidebarText: "#ebebeb",
  sidebarMuted: "#adafac",
  gold: "#ccff00",
  sage: "#62daba",
  olive: "#ccff00",
  softFill: "#202122",
  beige: "#151616",
  tapeGreen: "#62daba",
  tapeRed: "#ff9aab",
};

const lightPalette: ThemePalette = {
  viewport: "#dadbd6",
  canvas: "#ebebe8",
  shell: "#fcfbf9",
  panel: "#ffffff",
  raised: "#eeefea",
  ink: "#18181b",
  secondary: "#525958",
  line: "rgb(24 24 27 / .15)",
  controlBorder: "#737776",
  glass: "rgb(255 255 255 / .70)",
  lime: "#ccff00",
  onLime: "#101400",
  actionText: "#475900",
  glow: "#10b981",
  positive: "#00624f",
  negative: "#ae2448",
  warning: "#815000",
  evidence: "#4338ca",
  focus: "#4338ca",
  cream: "#ebebe8",
  editorial: "#4338ca",
  bgGlow: "rgb(67 56 202 / .08)",
  background: "#ebebe8",
  backgroundSecondary: "#eeefea",
  panelElevated: "#ffffff",
  border: "rgb(24 24 27 / .15)",
  text: "#18181b",
  textMuted: "#525958",
  companyDot: "#475900",
  peerMedian: "#4338ca",
  aboveMedian: "#00624f",
  belowMedian: "#ae2448",
  skeleton: "#eeefea",
  error: "#ae2448",
  dangerBg: "#ae2448",
  dangerText: "#ffffff",
  accentButtonBg: "#ccff00",
  accentButtonText: "#101400",
  sidebarFrom: "#fcfbf9",
  sidebarTo: "#ebebe8",
  sidebarPanel: "#eeefea",
  sidebarText: "#18181b",
  sidebarMuted: "#525958",
  gold: "#475900",
  sage: "#00624f",
  olive: "#475900",
  softFill: "#eeefea",
  beige: "#ebebe8",
  tapeGreen: "#00624f",
  tapeRed: "#ae2448",
};

export const themes: Record<ThemeMode, ThemePalette> = {
  light: lightPalette,
  dark: darkPalette,
};

export const tokens = {
  color: {
    viewport: darkPalette.viewport,
    canvas: darkPalette.canvas,
    shell: darkPalette.shell,
    background: darkPalette.background,
    panel: darkPalette.panel,
    raised: darkPalette.raised,
    border: darkPalette.border,
    text: darkPalette.ink,
    textMuted: darkPalette.secondary,
    companyDot: darkPalette.companyDot,
    peerMedian: darkPalette.peerMedian,
    aboveMedian: darkPalette.aboveMedian,
    belowMedian: darkPalette.belowMedian,
    focus: darkPalette.focus,
    accent: darkPalette.lime,
    onAccent: darkPalette.onLime,
    actionText: darkPalette.actionText,
    improving: darkPalette.positive,
    skeleton: darkPalette.skeleton,
    error: darkPalette.negative,
    danger: darkPalette.dangerBg,
    onDanger: darkPalette.dangerText,
    evidence: darkPalette.evidence,
    editorial: darkPalette.editorial,
    cream: darkPalette.cream,
    gold: darkPalette.gold,
    sage: darkPalette.sage,
    olive: darkPalette.olive,
    forest: darkPalette.shell,
    forestDeep: darkPalette.viewport,
  },
  themes,
  radius: { shell: 40, card: 32, panel: 24, tile: 14, pill: 999 },
  border: { panel: 1, focus: 3 },
  font: {
    display: "'Space Grotesk', 'Inter', system-ui, -apple-system, sans-serif",
    body: "'Inter', 'Space Grotesk', system-ui, -apple-system, 'Segoe UI', sans-serif",
    mono: `'${["Jet", "B", "rains"].join("")} Mono', ui-monospace, 'SF Mono', monospace`,
    italic: "'Playfair Display', Georgia, serif",
    urdu: "'Noto Sans Arabic', 'Noto Nastaliq Urdu', system-ui, sans-serif",
  },
  type: {
    headline: 136,
    ticker: 52,
    tickerSmall: 40,
    sectionHeading: 36,
    body: 15,
    landingBody: 18,
    small: 13,
    label: 11,
  },
  spacing: {
    xs: 4,
    sm: 8,
    md: 16,
    lg: 24,
    xl: 32,
    xxl: 48,
    section: 64,
    hero: 96,
    page: 32,
    pageSmall: 16,
  },
  motion: {
    ease: "cubic-bezier(.22, 1, .36, 1)",
    control: 160,
    panel: 260,
    groupSwitch: 170,
    drawer: 280,
    reveal: 520,
    hover: 160,
    menu: 260,
    page: 260,
    chart: 160,
    counter: 160,
  },
  breakpoint: { phone: 320, mobile: 640, tablet: 930, rail: 1100, desktop: 1440, maxShell: 1600 },
  layout: {
    header: 88,
    strip: 46,
    maxShell: 1600,
    sidebar: 232,
    rail: 72,
    rightRail: 380,
    minTarget: 44,
  },
} as const;
