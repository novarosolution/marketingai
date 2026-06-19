"use client";

import { cn } from "@/lib/cn";
import type { RangeKey } from "@/lib/types";

const RANGES: { key: RangeKey; label: string }[] = [
  { key: "7d", label: "7D" },
  { key: "30d", label: "30D" },
  { key: "90d", label: "90D" },
  { key: "6m", label: "6M" },
];

export function RangeToggle({
  value,
  onChange,
  className,
  "aria-label": ariaLabel = "Date range",
}: {
  value: RangeKey;
  onChange: (range: RangeKey) => void;
  className?: string;
  "aria-label"?: string;
}) {
  return (
    <div
      role="group"
      aria-label={ariaLabel}
      className={cn(
        "inline-flex rounded-full border border-border-hairline bg-navy-deep/60 p-0.5",
        className
      )}
    >
      {RANGES.map(({ key, label }) => (
        <button
          key={key}
          type="button"
          data-testid={`range-${key}`}
          onClick={() => onChange(key)}
          className={cn(
            "interactive rounded-full px-3 py-1 text-xs font-medium active:scale-100",
            value === key
              ? "bg-gradient-to-r from-accent-cyan/20 to-accent-royal/20 text-text-primary shadow-glow"
              : "text-text-muted hover:bg-navy-raised/40 hover:text-text-secondary"
          )}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
