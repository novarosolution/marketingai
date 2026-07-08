"use client";

import { cn } from "@/lib/cn";
import type { TimeseriesPoint } from "@/lib/types";

type SparklineProps = {
  data: TimeseriesPoint[];
  color?: string;
  height?: number;
  className?: string;
};

/** Minimal inline trend chart for KPI cards. */
export function Sparkline({
  data,
  color = "var(--accent-cyan)",
  height = 36,
  className,
}: SparklineProps) {
  if (!data.length) {
    return (
      <svg
        viewBox={`0 0 120 ${height}`}
        className={cn("w-full opacity-30", className)}
        aria-hidden
      >
        <line x1="0" y1={height / 2} x2="120" y2={height / 2} stroke={color} strokeWidth="1" />
      </svg>
    );
  }

  const values = data.map((d) => d.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const width = 120;
  const pad = 2;

  const points = values
    .map((v, i) => {
      const x = pad + (i / Math.max(values.length - 1, 1)) * (width - pad * 2);
      const y = pad + (1 - (v - min) / range) * (height - pad * 2);
      return `${x},${y}`;
    })
    .join(" ");

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className={cn("w-full", className)}
      aria-hidden
      data-testid="sparkline"
    >
      <polyline
        fill="none"
        stroke={color}
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={points}
      />
    </svg>
  );
}
