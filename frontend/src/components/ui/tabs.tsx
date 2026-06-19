"use client";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/cn";

export function Tabs<T extends string>({
  tabs,
  value,
  onChange,
  className,
  "aria-label": ariaLabel = "Tabs",
}: {
  tabs: { id: T; label: string; badge?: number }[];
  value: T;
  onChange: (id: T) => void;
  className?: string;
  "aria-label"?: string;
}) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={cn(
        "inline-flex flex-wrap gap-1 rounded-full border border-border-hairline bg-navy-deep/60 p-0.5",
        className
      )}
    >
      {tabs.map((tab) => {
        const active = tab.id === value;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={active}
            data-testid={`tab-${tab.id}`}
            onClick={() => onChange(tab.id)}
            className={cn(
              "interactive relative rounded-full px-3 py-1.5 text-xs font-medium active:scale-100",
              active
                ? "bg-gradient-to-r from-accent-cyan/20 to-accent-royal/20 text-text-primary shadow-glow"
                : "text-text-muted hover:bg-navy-raised/40 hover:text-text-secondary"
            )}
          >
            {tab.label}
            {tab.badge !== undefined && tab.badge > 0 && (
              <Badge variant="accent" size="sm" className="ml-1.5 align-middle">
                {tab.badge}
              </Badge>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function TabPanel({
  id,
  labelledBy,
  hidden,
  children,
  className,
}: {
  id: string;
  labelledBy: string;
  hidden: boolean;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      role="tabpanel"
      id={id}
      aria-labelledby={labelledBy}
      hidden={hidden}
      className={cn(hidden && "hidden", className)}
    >
      {children}
    </div>
  );
}
