"use client";

import { formatShortDate } from "@/lib/format";
import { CHART_HEX } from "./chart-theme";

type TooltipEntry = {
  color?: string;
  value?: number | string;
  name?: string;
  dataKey?: string | number;
};

type RichTooltipProps = {
  active?: boolean;
  payload?: TooltipEntry[];
  label?: string | number;
  valueFormatter?: (v: number) => string;
  labelFormatter?: (label: string) => string;
};

/** Branded Recharts tooltip with exact values and series colors. */
export function RichChartTooltip({
  active,
  payload,
  label,
  valueFormatter = (v) => v.toLocaleString("en-IN"),
  labelFormatter = formatShortDate,
}: RichTooltipProps) {
  if (!active || !payload?.length) return null;

  const labelText =
    typeof label === "string" ? labelFormatter(label) : String(label ?? "");

  return (
    <div
      className="rounded-card border border-border-hairline bg-navy-base px-3 py-2 shadow-glow-sm"
      style={{ pointerEvents: "none" }}
    >
      <p className="type-micro mb-1.5 text-text-muted">{labelText}</p>
      <ul className="space-y-1">
        {payload.map((entry) => {
          const color = entry.color ?? CHART_HEX.cyan;
          const raw = entry.value;
          const value =
            raw !== undefined && raw !== null ? valueFormatter(Number(raw)) : "—";
          return (
            <li key={String(entry.dataKey)} className="flex items-center gap-2 text-xs">
              <span
                className="inline-block h-2 w-2 shrink-0 rounded-full"
                style={{ background: color }}
                aria-hidden
              />
              <span className="text-text-secondary">{entry.name ?? entry.dataKey}</span>
              <span className="ml-auto font-medium tabular-nums text-text-primary">{value}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
