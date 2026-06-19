/** Canonical design tokens — mirror CSS vars in globals.css */

export const MOTION = {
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

export const CHART_PALETTE = [
  "#22D3FF",
  "#2A6BFF",
  "#28E07A",
  "#FFB43C",
  "#FF6B6B",
] as const;
