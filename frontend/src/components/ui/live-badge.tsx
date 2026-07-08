import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/cn";

export function LiveBadge({
  active = true,
  className,
}: {
  active?: boolean;
  className?: string;
}) {
  if (!active) return null;

  return (
    <Badge
      variant="live"
      dot
      size="sm"
      className={cn("uppercase tracking-wider", className)}
      aria-live="polite"
      aria-label="Live data — auto-refreshes every 45 seconds"
    >
      Live
    </Badge>
  );
}
