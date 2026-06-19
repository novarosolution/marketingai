"use client";

import { cn } from "@/lib/cn";
import { formatDelta } from "@/lib/format";

type TrendDirection = "up" | "down" | "neutral";

function trendFromValue(value: number | null | undefined): TrendDirection {
  if (value === null || value === undefined) return "neutral";
  if (value > 0) return "up";
  if (value < 0) return "down";
  return "neutral";
}

const TREND_COLOR: Record<TrendDirection, string> = {
  up: "text-status-green",
  down: "text-status-red",
  neutral: "text-text-muted",
};

type StatTrendProps = {
  label: string;
  value: string | number;
  trend?: number | null;
  trendLabel?: string;
  hint?: string;
  size?: "sm" | "md" | "lg";
  className?: string;
};

/** Reusable stat + trend indicator for KPI rows and dashboards. */
export function StatTrend({
  label,
  value,
  trend,
  trendLabel = "vs prior period",
  hint,
  size = "md",
  className,
}: StatTrendProps) {
  const direction = trendFromValue(trend);
  const valueClass =
    size === "lg" ? "text-3xl" : size === "sm" ? "text-xl" : "text-2xl";

  return (
    <div className={cn("space-y-1", className)} data-testid="stat-trend">
      <p className="type-micro uppercase tracking-wider text-text-muted">{label}</p>
      <p className={cn("font-heading font-bold text-text-primary", valueClass)}>
        {typeof value === "number" ? value.toLocaleString("en-IN") : value}
      </p>
      {trend !== undefined && (
        <p className={cn("type-caption", TREND_COLOR[direction])}>
          {formatDelta(trend)} {trendLabel}
        </p>
      )}
      {hint && !trend && (
        <p className="type-caption text-text-muted">{hint}</p>
      )}
    </div>
  );
}
