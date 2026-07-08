"use client";

import { cn } from "@/lib/cn";
import { useTheme } from "@/contexts/theme-context";

type ThemeToggleProps = {
  className?: string;
  compact?: boolean;
};

/** Quick light/dark toggle — persists via theme context. */
export function ThemeToggle({ className, compact }: ThemeToggleProps) {
  const { resolved, toggleResolved } = useTheme();
  const isDark = resolved === "dark";

  return (
    <button
      type="button"
      onClick={toggleResolved}
      className={cn(
        "interactive-subtle flex min-h-[44px] items-center justify-center rounded-card border border-border-hairline",
        compact ? "min-w-[44px] px-2" : "gap-2 px-3",
        "text-text-muted hover:border-accent-royal/30 hover:text-text-secondary",
        className
      )}
      aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
      title={isDark ? "Light mode" : "Dark mode"}
      data-testid="theme-toggle"
    >
      <span className="text-base leading-none" aria-hidden>
        {isDark ? "☀️" : "🌙"}
      </span>
      {!compact && (
        <span className="type-caption hidden sm:inline">{isDark ? "Light" : "Dark"}</span>
      )}
    </button>
  );
}
