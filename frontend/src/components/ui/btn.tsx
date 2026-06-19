"use client";

import { cn } from "@/lib/cn";

type BtnVariant = "primary" | "ghost" | "danger";
type BtnSize = "sm" | "md" | "lg";

interface BtnProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: BtnVariant;
  size?: BtnSize;
  loading?: boolean;
  children: React.ReactNode;
}

const SIZE: Record<BtnSize, string> = {
  sm: "px-3 py-1.5 type-micro rounded-sm",
  md: "px-4 py-2 type-body rounded-card",
  lg: "px-5 py-2.5 type-body rounded-card",
};

export function Btn({
  variant = "primary",
  size = "md",
  loading = false,
  className,
  children,
  disabled,
  ...props
}: BtnProps) {
  const isDisabled = disabled || loading;

  return (
    <button
      type="button"
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={cn(
        "interactive inline-flex items-center justify-center gap-2 font-heading font-medium",
        SIZE[size],
        variant === "primary" &&
          "bg-accent-gradient text-navy-deep shadow-glow hover:shadow-glow-lg hover:brightness-110 active:brightness-95",
        variant === "ghost" &&
          "border border-border-hairline bg-navy-base/40 text-text-secondary hover:border-accent-royal/40 hover:bg-navy-base/60 hover:text-text-primary active:bg-navy-base/80",
        variant === "danger" &&
          "bg-danger-gradient text-white shadow-glow hover:shadow-glow-lg hover:brightness-110 active:brightness-95",
        isDisabled && "active:scale-100",
        className
      )}
      {...props}
    >
      {loading && (
        <span
          className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent"
          aria-hidden
        />
      )}
      {children}
    </button>
  );
}
