"use client";

import { cn } from "@/lib/cn";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";

type BtnVariant = "primary" | "secondary" | "ghost" | "danger";
type BtnSize = "sm" | "md" | "lg";

interface BtnProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: BtnVariant;
  size?: BtnSize;
  loading?: boolean;
  iconOnly?: boolean;
  children: React.ReactNode;
}

const SIZE: Record<BtnSize, string> = {
  sm: "min-h-[32px] px-3 py-1.5 type-micro rounded-sm",
  md: "min-h-[40px] px-4 py-2 type-body rounded-card",
  lg: "min-h-[44px] px-5 py-2.5 type-body rounded-card",
};

const ICON_SIZE: Record<BtnSize, string> = {
  sm: "min-h-[32px] min-w-[32px] p-0 rounded-sm",
  md: "min-h-[40px] min-w-[40px] p-0 rounded-card",
  lg: "min-h-[44px] min-w-[44px] p-0 rounded-card-lg",
};

const VARIANT: Record<BtnVariant, string> = {
  primary:
    "bg-accent-gradient text-navy-deep shadow-glow-sm hover:shadow-glow hover:brightness-105 active:brightness-95 border border-transparent",
  secondary:
    "border border-accent-royal/30 bg-accent-royal/12 text-accent-cyan hover:border-accent-royal/45 hover:bg-accent-royal/18 active:bg-accent-royal/22",
  ghost:
    "border border-border-hairline bg-navy-base/50 text-text-secondary hover:border-accent-royal/30 hover:bg-navy-raised/60 hover:text-text-primary active:bg-navy-raised/80",
  danger:
    "bg-danger-gradient text-white shadow-glow-sm hover:shadow-glow hover:brightness-110 active:brightness-95 border border-transparent",
};

export function Btn({
  variant = "primary",
  size = "md",
  loading = false,
  iconOnly = false,
  className,
  children,
  disabled,
  ...props
}: BtnProps) {
  const reduced = usePrefersReducedMotion();
  const isDisabled = disabled || loading;

  return (
    <button
      type="button"
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={cn(
        "interactive inline-flex items-center justify-center gap-2 font-heading font-medium",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan focus-visible:ring-offset-2 focus-visible:ring-offset-navy-base",
        !reduced && !isDisabled && "active:scale-[0.97]",
        iconOnly ? ICON_SIZE[size] : SIZE[size],
        VARIANT[variant],
        isDisabled && "pointer-events-none opacity-50 active:scale-100",
        className
      )}
      {...props}
    >
      {loading && (
        <span
          className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent motion-reduce:animate-none"
          aria-hidden
        />
      )}
      <span className={cn(loading && !iconOnly && "opacity-80")}>{children}</span>
    </button>
  );
}

export type { BtnVariant, BtnSize };
