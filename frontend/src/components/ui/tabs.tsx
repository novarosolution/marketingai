"use client";

import { motion } from "framer-motion";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/cn";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";
import { motionTransition } from "@/lib/motion-presets";
import { MOTION } from "@/lib/tokens";
import { FadeTabPanel } from "@/components/ui/motion";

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
  const reduced = usePrefersReducedMotion();

  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={cn(
        "relative inline-flex flex-wrap gap-1 rounded-full border border-border-hairline bg-navy-deep/60 p-0.5",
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
              "interactive relative z-10 rounded-full px-3 py-1.5 text-xs font-medium transition-colors duration-fast",
              active
                ? "text-text-primary"
                : "text-text-muted hover:text-text-secondary"
            )}
          >
            {active && !reduced && (
              <motion.span
                layoutId="tab-active-pill"
                className="absolute inset-0 rounded-full bg-gradient-to-r from-accent-cyan/15 to-accent-royal/15 shadow-glow-sm"
                transition={motionTransition(reduced, MOTION.normal)}
                aria-hidden
              />
            )}
            {active && reduced && (
              <span
                className="absolute inset-0 rounded-full bg-accent-royal/15"
                aria-hidden
              />
            )}
            <span className="relative inline-flex items-center gap-1.5">
              {tab.label}
              {tab.badge !== undefined && tab.badge > 0 && (
                <Badge variant="accent" size="sm" className="align-middle">
                  {tab.badge}
                </Badge>
              )}
            </span>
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
  animate = false,
}: {
  id: string;
  labelledBy: string;
  hidden: boolean;
  children: React.ReactNode;
  className?: string;
  /** Crossfade panel content when switching tabs */
  animate?: boolean;
}) {
  if (animate) {
    return (
      <div
        role="tabpanel"
        id={id}
        aria-labelledby={labelledBy}
        hidden={hidden}
        className={cn(className)}
      >
        <FadeTabPanel active={!hidden}>{children}</FadeTabPanel>
      </div>
    );
  }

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
