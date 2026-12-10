import { themes, tokens, type ThemeMode } from "./tokens";

export function applyTheme(mode: ThemeMode = "dark"): void {
  if (typeof document === "undefined") {
    return;
  }
  const palette = themes[mode];
  const root = document.documentElement;
  root.dataset.theme = mode;

  root.style.setProperty("--color-bg", palette.background);
  root.style.setProperty("--color-bg-secondary", palette.backgroundSecondary);
  root.style.setProperty("--color-panel", palette.panel);
  root.style.setProperty("--color-panel-elevated", palette.panelElevated);
  root.style.setProperty("--color-glass-bg", palette.glassBg);
  root.style.setProperty("--color-glass-border", palette.glassBorder);
  root.style.setProperty("--color-clay-bg", palette.clayBg);
  root.style.setProperty("--color-clay-highlight", palette.clayHighlight);
  root.style.setProperty("--color-clay-shadow-dark", palette.clayShadowDark);
  root.style.setProperty("--color-clay-shadow-light", palette.clayShadowLight);
  root.style.setProperty("--color-border", palette.border);
  root.style.setProperty("--color-text", palette.text);
  root.style.setProperty("--color-text-muted", palette.textMuted);
  root.style.setProperty("--color-company-dot", palette.companyDot);
  root.style.setProperty("--color-peer-median", palette.peerMedian);
  root.style.setProperty("--color-above-median", palette.aboveMedian);
  root.style.setProperty("--color-below-median", palette.belowMedian);
  root.style.setProperty("--color-focus", palette.focus);
  root.style.setProperty("--color-skeleton", palette.skeleton);
  root.style.setProperty("--color-error", palette.error);

  root.style.setProperty("--accent-indigo", palette.accentIndigo);
  root.style.setProperty("--accent-purple", palette.accentPurple);
  root.style.setProperty("--accent-cyan", palette.accentCyan);
  root.style.setProperty("--accent-coral", palette.accentCoral);
  root.style.setProperty("--accent-mint", palette.accentMint);
  root.style.setProperty("--accent-lavender", palette.accentLavender);
  root.style.setProperty("--color-accent-btn-bg", palette.accentButtonBg);
  root.style.setProperty("--color-accent-btn-text", palette.accentButtonText);

  // Accent, on-accent and improving have no light/dark palette entry
  // (M-P3-16): they come from the shared tokens so the stylesheet never
  // falls back to hard-coded colours for them.
  root.style.setProperty("--color-accent", tokens.color.accent);
  root.style.setProperty("--color-on-accent", tokens.color.onAccent);
  root.style.setProperty("--color-improving", tokens.color.improving);

  root.style.setProperty("--radius-panel", `${tokens.radius.panel}px`);
  root.style.setProperty("--radius-card", `${tokens.radius.card}px`);
  root.style.setProperty("--radius-pill", `${tokens.radius.pill}px`);
  root.style.setProperty("--font-display", tokens.font.display);
  root.style.setProperty("--font-body", tokens.font.body);

  root.style.setProperty("--space-xs", `${tokens.spacing.xs}px`);
  root.style.setProperty("--space-sm", `${tokens.spacing.sm}px`);
  root.style.setProperty("--space-md", `${tokens.spacing.md}px`);
  root.style.setProperty("--space-lg", `${tokens.spacing.lg}px`);
  root.style.setProperty("--space-xl", `${tokens.spacing.xl}px`);
  root.style.setProperty("--space-xxl", `${tokens.spacing.xxl}px`);

  root.style.setProperty("--spacing-md", `${tokens.spacing.md}px`);
  root.style.setProperty("--type-headline", `${tokens.type.headline}px`);
  root.style.setProperty("--type-ticker", `${tokens.type.ticker}px`);
  root.style.setProperty("--type-section-heading", `${tokens.type.sectionHeading}px`);
  root.style.setProperty("--type-body", `${tokens.type.body}px`);
  root.style.setProperty("--type-small", `${tokens.type.small}px`);
}
