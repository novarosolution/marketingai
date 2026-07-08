/**
 * Premium Design Standard — Novaro AI
 * TypeScript mirror of CSS variables in globals.css.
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
  7: "1.75rem",
  8: "2rem",
  10: "2.5rem",
  12: "3rem",
  16: "4rem",
} as const;

export const RADIUS = {
  xs: "4px",
  sm: "6px",
  md: "10px",
  lg: "14px",
  xl: "20px",
  full: "9999px",
} as const;

export const SURFACES = {
  bg: "var(--surface-bg)",
  card: "var(--surface-card)",
  raised: "var(--surface-raised)",
  overlay: "var(--surface-overlay)",
} as const;

export const SEMANTIC = {
  success: "#2DD4A0",
  warning: "#F5B942",
  danger: "#F87171",
  info: "#6BA3FF",
} as const;

export const LAYOUT = {
  pageMaxWidth: "80rem",
  sidebarWidth: "15.5rem",
} as const;

export const CHART_PALETTE = [
  "#34D4F5",
  "#8578F2",
  "#2DD4A0",
  "#F5B942",
  "#F87171",
] as const;

export const PREMIUM_DESIGN_RULES = {
  hierarchy: "Status, KPIs, and next action above the fold.",
  primaryAction: "One primary action per screen; destructive actions confirm.",
  accessibility: "Keyboard navigable, visible focus rings, mobile stacks cleanly.",
  motion: "Use motion tokens; respect prefers-reduced-motion.",
  tokens: "Shared kit + CSS variables only — no one-off colors.",
} as const;
