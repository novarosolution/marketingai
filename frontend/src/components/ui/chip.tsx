import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { cn } from "@/lib/cn";

type ChipVariant = "live" | "optimizing" | "draft" | "ended" | "good" | "warn" | "act";

const VARIANT_MAP: Record<ChipVariant, BadgeVariant> = {
  live: "live",
  optimizing: "warning",
  draft: "muted",
  ended: "muted",
  good: "success",
  warn: "warning",
  act: "danger",
};

interface ChipProps {
  variant: ChipVariant;
  label?: string;
  className?: string;
}

/** @deprecated Prefer Badge — Chip wraps Badge for backward compatibility. */
export function Chip({ variant, label, className }: ChipProps) {
  return (
    <Badge
      variant={VARIANT_MAP[variant]}
      dot={variant === "live"}
      className={cn(className)}
    >
      {label ?? variant}
    </Badge>
  );
}
