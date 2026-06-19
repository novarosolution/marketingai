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

const VARIANTS: Record<BadgeVariant, string> = {
  default:
    "bg-accent-royal/15 text-accent-cyan border-accent-royal/30",
  accent:
    "bg-accent-cyan/10 text-accent-cyan border-accent-cyan/30",
  success:
    "bg-status-green/15 text-status-green border-status-green/30",
  warning:
    "bg-status-amber/15 text-status-amber border-status-amber/30",
  danger:
    "bg-status-red/15 text-status-red border-status-red/30",
  info:
    "bg-status-info/15 text-status-info border-status-info/30",
  muted:
    "bg-navy-raised text-text-muted border-border-hairline",
  live:
    "bg-status-green/15 text-status-green border-status-green/30",
};

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  size?: "sm" | "md";
  dot?: boolean;
  children: React.ReactNode;
  className?: string;
}

export function Badge({
  variant = "default",
  size = "md",
  dot = false,
  children,
  className,
  ...props
}: BadgeProps) {
  return (
    <span
      {...props}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border font-medium capitalize",
        size === "sm" ? "px-2 py-0.5 text-[10px]" : "px-2.5 py-0.5 text-xs",
        VARIANTS[variant],
        className
      )}
    >
      {dot && (
        <span
          className={cn(
            "h-1.5 w-1.5 rounded-full",
            variant === "live" || variant === "success"
              ? "bg-status-green animate-pulse"
              : "bg-current opacity-70"
          )}
          aria-hidden
        />
      )}
      {children}
    </span>
  );
}
