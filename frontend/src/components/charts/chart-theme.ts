import type { CSSProperties } from "react";

/** Shared Recharts styling — aligned with globals.css chart tokens. */
export const CHART_COLORS = {
  cyan: "var(--chart-cyan)",
  royal: "var(--chart-royal)",
  green: "var(--chart-green)",
  amber: "var(--chart-amber)",
  red: "var(--chart-red)",
  grid: "var(--chart-grid)",
  axis: "var(--chart-axis)",
  tooltipBg: "var(--surface-card)",
  tooltipBorder: "var(--border-hairline)",
  cursor: "var(--chart-cursor)",
};

/** Hex fallbacks for SVG props — refreshed from CSS vars at runtime. */
export const CHART_HEX = {
  cyan: "#34D4F5",
  royal: "#8578F2",
  green: "#2DD4A0",
  amber: "#F5B942",
  red: "#F87171",
  grid: "rgba(148, 168, 210, 0.07)",
  axis: "#70829A",
};

function readCssVar(name: string, fallback: string): string {
  if (typeof window === "undefined") return fallback;
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

/** Sync CHART_HEX from computed theme tokens (call after theme or accent change). */
export function refreshChartTheme() {
  CHART_HEX.cyan = readCssVar("--chart-cyan", CHART_HEX.cyan);
  CHART_HEX.royal = readCssVar("--chart-royal", CHART_HEX.royal);
  CHART_HEX.green = readCssVar("--chart-green", CHART_HEX.green);
  CHART_HEX.amber = readCssVar("--chart-amber", CHART_HEX.amber);
  CHART_HEX.red = readCssVar("--chart-red", CHART_HEX.red);
  CHART_HEX.grid = readCssVar("--chart-grid", CHART_HEX.grid);
  CHART_HEX.axis = readCssVar("--chart-axis", CHART_HEX.axis);
}

export function getChartPalette(): string[] {
  refreshChartTheme();
  return [CHART_HEX.cyan, CHART_HEX.royal, CHART_HEX.green, CHART_HEX.amber, CHART_HEX.red];
}

/** @deprecated use getChartPalette() for theme-aware palette */
export const CHART_PALETTE = [
  CHART_HEX.cyan,
  CHART_HEX.royal,
  CHART_HEX.green,
  CHART_HEX.amber,
  CHART_HEX.red,
];

export const chartMargin = { top: 8, right: 8, left: 0, bottom: 0 };

export function getChartTooltipStyle(): CSSProperties {
  refreshChartTheme();
  return {
    background: readCssVar("--surface-card", "#0A1222"),
    border: `1px solid ${readCssVar("--border-hairline", "rgba(148, 168, 210, 0.13)")}`,
    borderRadius: 10,
    fontSize: 12,
    color: readCssVar("--text-primary", "#EDF2FA"),
    boxShadow: readCssVar("--shadow-panel", "0 4px 24px rgba(0, 0, 0, 0.18)"),
    padding: "8px 12px",
  };
}

/** @deprecated use getChartTooltipStyle() */
export const chartTooltipStyle: CSSProperties = {
  background: "#0A1222",
  border: "1px solid rgba(148, 168, 210, 0.13)",
  borderRadius: 10,
  fontSize: 12,
  color: "#EDF2FA",
  boxShadow: "0 4px 24px rgba(0, 0, 0, 0.26), 0 0 20px rgba(133, 120, 242, 0.12)",
  padding: "8px 12px",
};

export function getChartLegendStyle(): CSSProperties {
  refreshChartTheme();
  return { fontSize: 12, color: CHART_HEX.axis };
}

/** @deprecated use getChartLegendStyle() */
export const chartLegendStyle: CSSProperties = {
  fontSize: 12,
  color: CHART_HEX.axis,
};

export function getChartAxisTick() {
  refreshChartTheme();
  return { fill: CHART_HEX.axis, fontSize: 11 };
}

/** @deprecated use getChartAxisTick() */
export const chartAxisTick = {
  fill: CHART_HEX.axis,
  fontSize: 11,
};
