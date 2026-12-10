import { tokens } from "./tokens";

/**
 * Writes the design tokens onto the document as CSS custom properties, so
 * the stylesheet uses the same single source of truth as the TypeScript
 * code. Called once at application start.
 */
export function applyTheme(): void {
  const root = document.documentElement;
  const set = (name: string, value: string | number) => {
    root.style.setProperty(name, String(value));
  };
  set("--color-background", tokens.color.background);
  set("--color-panel", tokens.color.panel);
  set("--color-border", tokens.color.border);
  set("--color-text", tokens.color.text);
  set("--color-text-muted", tokens.color.textMuted);
  set("--color-company-dot", tokens.color.companyDot);
  set("--color-peer-median", tokens.color.peerMedian);
  set("--color-above-median", tokens.color.aboveMedian);
  set("--color-below-median", tokens.color.belowMedian);
  set("--color-focus", tokens.color.focus);
  set("--color-accent", tokens.color.accent);
  set("--color-on-accent", tokens.color.onAccent);
  set("--color-improving", tokens.color.improving);
  set("--spacing-md", `${tokens.spacing.md}px`);
  set("--color-skeleton", tokens.color.skeleton);
  set("--color-error", tokens.color.error);
  set("--radius-panel", `${tokens.radius.panel}px`);
  set("--radius-pill", `${tokens.radius.pill}px`);
  set("--border-panel", `${tokens.border.panel}px`);
  set("--border-focus", `${tokens.border.focus}px`);
  set("--font-display", tokens.font.display);
  set("--font-body", tokens.font.body);
  set("--type-headline", `${tokens.type.headline}px`);
  set("--type-ticker", `${tokens.type.ticker}px`);
  set("--type-section-heading", `${tokens.type.sectionHeading}px`);
  set("--type-body", `${tokens.type.body}px`);
  set("--type-small", `${tokens.type.small}px`);
}
