/**
 * Premium Design Standard — Novaro AI
 * TypeScript mirror of CSS variables in globals.css.
 * Refer to this as "the Premium Design Standard" in future section styling work.
 */

export const MOTION = {
  instant: 0.08,
  fast: 0.15,
  normal: 0.2,
  slow: 0.35,
  spring: { type: "spring" as const, stiffness: 320, damping: 32 },
} as const;

export const Z = {
  chrome: 0,
  sticky: 20,
  sidebar: 30,
  drawerBackdrop: 40,
  drawer: 50,
  modalBackdrop: 100,
  modal: 101,
  confirmBackdrop: 110,
  confirm: 111,
  toast: 120,
  skipLink: 200,
} as const;

export const SPACING = {
  0: "0",
  1: "0.25rem",
  2: "0.5rem",
  3: "0.75rem",
  4: "1rem",
  5: "1.25rem",
  6: "1.5rem",
  8: "2rem",
  10: "2.5rem",
  12: "3rem",
  16: "4rem",
} as const;

export const RADIUS = {
  xs: "4px",
  sm: "6px",
  md: "12px",
  lg: "18px",
  xl: "24px",
  full: "9999px",
} as const;

export const SURFACES = {
  bg: "var(--surface-bg)",
  card: "var(--surface-card)",
  raised: "var(--surface-raised)",
  overlay: "var(--surface-overlay)",
} as const;

export const SEMANTIC = {
  success: "#28E07A",
  warning: "#FFB43C",
  danger: "#FF6B6B",
  info: "#5B9CFF",
} as const;

export const LAYOUT = {
  pageMaxWidth: "80rem",
  sidebarWidth: "15rem",
} as const;

export const CHART_PALETTE = [
  "#22D3FF",
  "#2A6BFF",
  "#28E07A",
  "#FFB43C",
  "#FF6B6B",
] as const;

/** Consistency rules — enforce when styling section pages. */
export const PREMIUM_DESIGN_RULES = {
  hierarchy: "Most valuable info first: status, KPIs, next action above the fold.",
  primaryAction: "One obvious primary action per screen; destructive actions always confirm.",
  accessibility:
    "Keyboard accessible, visible focus rings, mobile layouts stack cleanly.",
  motion: "Use motion tokens; respect prefers-reduced-motion.",
  tokens: "Use shared kit components and CSS variables — no one-off colors or spacing.",
} as const;
