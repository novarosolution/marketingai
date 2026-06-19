import type { CSSProperties } from "react";

/** Shared Recharts styling — reads CSS vars where possible. */
export const CHART_COLORS = {
  cyan: "var(--chart-cyan)",
  royal: "var(--chart-royal)",
  green: "var(--chart-green)",
  amber: "var(--chart-amber)",
  red: "var(--chart-red)",
  grid: "var(--chart-grid)",
  axis: "var(--chart-axis)",
  tooltipBg: "var(--navy-base)",
  tooltipBorder: "var(--border-hairline)",
};

/** Hex fallbacks for SVG props that don't accept CSS vars reliably. */
export const CHART_HEX = {
  cyan: "#22D3FF",
  royal: "#2A6BFF",
  green: "#28E07A",
  amber: "#FFB43C",
  red: "#FF6B6B",
  grid: "rgba(140,170,220,0.08)",
  axis: "#75889F",
};

export const CHART_PALETTE = [
  CHART_HEX.cyan,
  CHART_HEX.royal,
  CHART_HEX.green,
  CHART_HEX.amber,
  CHART_HEX.red,
];

export const chartMargin = { top: 8, right: 8, left: 0, bottom: 0 };

export const chartTooltipStyle: CSSProperties = {
  background: "#0B1426",
  border: "1px solid rgba(140,170,220,0.13)",
  borderRadius: 12,
  fontSize: 12,
  color: "#EEF4FF",
  boxShadow: "0 0 24px rgba(42, 107, 255, 0.15)",
  padding: "8px 12px",
};

export const chartLegendStyle: CSSProperties = {
  fontSize: 12,
  color: CHART_HEX.axis,
};

export const chartAxisTick = {
  fill: CHART_HEX.axis,
  fontSize: 11,
};
