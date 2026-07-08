"use client";

import { cn } from "@/lib/cn";

export function Toggle({
  checked,
  onChange,
  label,
  description,
  disabled,
  className,
  id,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  description?: string;
  disabled?: boolean;
  className?: string;
  id?: string;
}) {
  const inputId = id ?? label.toLowerCase().replace(/\s+/g, "-");

  return (
    <label
      htmlFor={inputId}
      className={cn(
        "flex cursor-pointer items-start justify-between gap-3 rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2.5 transition-colors duration-fast",
        "hover:border-accent-royal/25 hover:bg-navy-deep/55",
        disabled && "cursor-not-allowed opacity-50",
        className
      )}
    >
      <span className="min-w-0">
        <span className="block type-body font-medium text-text-primary">{label}</span>
        {description && (
          <span className="mt-0.5 block type-caption text-text-muted">{description}</span>
        )}
      </span>
      <span className="relative inline-flex h-6 w-11 shrink-0 items-center">
        <input
          id={inputId}
          type="checkbox"
          role="switch"
          checked={checked}
          disabled={disabled}
          onChange={(e) => onChange(e.target.checked)}
          className="peer sr-only"
        />
        <span
          aria-hidden
          className={cn(
            "absolute inset-0 rounded-full border border-border-hairline bg-navy-raised transition-colors duration-fast",
            "peer-checked:border-accent-royal/40 peer-checked:bg-accent-royal/25",
            "peer-focus-visible:ring-2 peer-focus-visible:ring-accent-cyan peer-focus-visible:ring-offset-2"
          )}
        />
        <span
          aria-hidden
          className={cn(
            "pointer-events-none absolute left-0.5 h-5 w-5 rounded-full bg-text-primary shadow-1 transition-transform duration-fast",
            "peer-checked:translate-x-5 peer-checked:bg-accent-cyan"
          )}
        />
      </span>
    </label>
  );
}
