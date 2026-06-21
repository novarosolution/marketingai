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
  tooltipBg: "var(--navy-base)",
  tooltipBorder: "var(--border-hairline)",
};

/** Hex fallbacks for SVG props that don't accept CSS vars reliably. */
export const CHART_HEX = {
  cyan: "#34D4F5",
  royal: "#8578F2",
  green: "#2DD4A0",
  amber: "#F5B942",
  red: "#F87171",
  grid: "rgba(148, 168, 210, 0.07)",
  axis: "#70829A",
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
  background: "#0A1222",
  border: "1px solid rgba(148, 168, 210, 0.13)",
  borderRadius: 10,
  fontSize: 12,
  color: "#EDF2FA",
  boxShadow: "0 4px 24px rgba(0, 0, 0, 0.26), 0 0 20px rgba(133, 120, 242, 0.12)",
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
