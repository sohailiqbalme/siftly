import { themes, tokens, type ThemeMode } from "./tokens";

/** Write the monochrome token values onto the document root as CSS variables.
 * Light (white ground, black ink) is the default theme. */
export function applyTheme(mode: ThemeMode = "light"): void {
  if (typeof document === "undefined") {
    return;
  }
  const palette = themes[mode];
  const root = document.documentElement;
  root.dataset.theme = mode;
  const vars: Record<string, string> = {
    "--color-bg": palette.background,
    "--color-bg-secondary": palette.backgroundSecondary,
    "--color-panel": palette.panel,
    "--color-panel-elevated": palette.panelElevated,
    "--color-border": palette.border,
    "--color-text": palette.text,
    "--color-text-muted": palette.textMuted,
    "--color-company-dot": palette.companyDot,
    "--color-peer-median": palette.peerMedian,
    "--color-above-median": palette.aboveMedian,
    "--color-below-median": palette.belowMedian,
    "--color-focus": palette.focus,
    "--color-skeleton": palette.skeleton,
    "--color-error": palette.error,
    "--color-danger-bg": palette.dangerBg,
    "--color-on-danger": palette.dangerText,
    "--color-accent-btn-bg": palette.accentButtonBg,
    "--color-accent-btn-text": palette.accentButtonText,
    "--color-sidebar-from": palette.sidebarFrom,
    "--color-sidebar-to": palette.sidebarTo,
    "--color-sidebar-panel": palette.sidebarPanel,
    "--color-sidebar-text": palette.sidebarText,
    "--color-sidebar-muted": palette.sidebarMuted,
    "--color-gold": palette.gold,
    "--color-sage": palette.sage,
    "--color-olive": palette.olive,
    "--color-soft-fill": palette.softFill,
    "--color-beige": palette.beige,
    "--color-tape-green": palette.tapeGreen,
    "--color-tape-red": palette.tapeRed,
    "--color-accent": palette.accentButtonBg,
    "--color-on-accent": palette.accentButtonText,
    "--color-improving": palette.aboveMedian,
    "--radius-card": `${tokens.radius.card}px`,
    "--radius-panel": `${tokens.radius.panel}px`,
    "--radius-tile": `${tokens.radius.tile}px`,
    "--radius-pill": `${tokens.radius.pill}px`,
    "--font-display": tokens.font.display,
    "--font-body": tokens.font.body,
    "--font-mono": tokens.font.mono,
    "--font-urdu": tokens.font.urdu,
    "--space-xs": `${tokens.spacing.xs}px`,
    "--space-sm": `${tokens.spacing.sm}px`,
    "--space-md": `${tokens.spacing.md}px`,
    "--space-lg": `${tokens.spacing.lg}px`,
    "--space-xl": `${tokens.spacing.xl}px`,
    "--space-xxl": `${tokens.spacing.xxl}px`,
    "--spacing-md": `${tokens.spacing.md}px`,
    "--type-headline": `${tokens.type.headline}px`,
    "--type-ticker": `${tokens.type.ticker}px`,
    "--type-section-heading": `${tokens.type.sectionHeading}px`,
    "--type-body": `${tokens.type.body}px`,
    "--type-small": `${tokens.type.small}px`,
    "--sidebar-width": `${tokens.layout.sidebar}px`,
  };
  for (const [name, value] of Object.entries(vars)) {
    root.style.setProperty(name, value);
  }
}
