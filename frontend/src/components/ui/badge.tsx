import { cn } from "@/lib/cn";

export type BadgeVariant =
  | "default"
  | "accent"
  | "success"
  | "warning"
  | "danger"
  | "info"
  | "muted"
  | "live";

export const BADGE_VARIANT_CLASSES: Record<BadgeVariant, string> = {
  default: "bg-accent-royal/12 text-accent-cyan border-accent-royal/25",
  accent: "bg-accent-cyan/8 text-accent-cyan border-accent-cyan/22",
  success: "bg-status-green/12 text-status-green border-status-green/28",
  warning: "bg-status-amber/12 text-status-amber border-status-amber/28",
  danger: "bg-status-red/12 text-status-red border-status-red/28",
  info: "bg-status-info/12 text-status-info border-status-info/28",
  muted: "bg-navy-raised/80 text-text-muted border-border-hairline",
  live: "bg-status-green/12 text-status-green border-status-green/28",
};

const VARIANTS = BADGE_VARIANT_CLASSES;

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  size?: "sm" | "md";
  dot?: boolean;
  icon?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}

export function Badge({
  variant = "default",
  size = "md",
  dot = false,
  icon,
  children,
  className,
  ...props
}: BadgeProps) {
  return (
    <span
      {...props}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border font-medium",
        size === "sm" ? "px-2 py-0.5 text-[10px] tracking-wide" : "px-2.5 py-0.5 text-xs tracking-wide",
        VARIANTS[variant],
        className
      )}
    >
      {icon}
      {dot && (
        <span
          className={cn(
            "h-1.5 w-1.5 rounded-full",
            variant === "live" || variant === "success"
              ? "bg-status-green motion-safe:animate-pulse"
              : "bg-current opacity-70"
          )}
          aria-hidden
        />
      )}
      {children}
    </span>
  );
}
