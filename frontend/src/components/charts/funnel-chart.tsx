"use client";

import { cn } from "@/lib/cn";

interface FunnelChartProps {
  stages: { stage: string; value: number; rate: number }[];
  className?: string;
}

export function FunnelChart({ stages, className }: FunnelChartProps) {
  const max = Math.max(...stages.map((s) => s.value), 1);

  return (
    <div className={cn("space-y-2", className)}>
      {stages.map((stage, i) => (
        <div key={stage.stage}>
          <div className="mb-1 flex items-center justify-between text-xs">
            <span className="capitalize text-text-secondary">{stage.stage}</span>
            <span className="text-text-muted">
              {stage.value.toLocaleString("en-IN")}
              {i > 0 && (
                <span className="ml-2 text-accent-cyan">{stage.rate.toFixed(1)}%</span>
              )}
            </span>
          </div>
          <div className="h-7 overflow-hidden rounded-card bg-navy-base/60">
            <div
              className="flex h-full items-center rounded-card bg-accent-gradient px-2 text-[10px] font-medium text-navy-deep transition-all"
              style={{ width: `${Math.max((stage.value / max) * 100, 8)}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}
