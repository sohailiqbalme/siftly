/**
 * Design tokens for the Siftly web frontend (v3 brief, section 4).
 * Every colour, spacing, radius and type size in the app comes from here.
 * No colour or size is hard-coded in a component.
 */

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
  radius: {
    /** Panels. */
    panel: 10,
    /** Buttons and pills. */
    pill: 999,
  },
  border: {
    /** Panel border width. */
    panel: 1,
    /** Focus outline width. */
    focus: 2,
  },
  font: {
    /** Headlines and every number (tabular numerals). */
    display: "'Bricolage Grotesque', 'Inter', system-ui, sans-serif",
    /** Body text. */
    body: "'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif",
  },
  type: {
    /** Desktop headline size. */
    headline: 52,
    /** Company ticker size on the company page. */
    ticker: 96,
    /** Section heading size. */
    sectionHeading: 28,
    /** Body text size. */
    body: 16,
    /** Small text (chips, footnotes, request ids). */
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
    /** Smallest supported phone width. */
    phone: 360,
    tablet: 768,
    desktop: 1280,
  },
} as const;

export type Tokens = typeof tokens;
