import { cn } from "@/lib/cn";
import { Card } from "@/components/ui/card";

interface PanelProps {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  variant?: "glass" | "default" | "raised";
  padding?: "none" | "sm" | "md" | "lg";
}

export function Panel({
  title,
  subtitle,
  action,
  children,
  className,
  variant = "glass",
  padding = "none",
}: PanelProps) {
  return (
    <Card variant={variant} padding={padding} className={cn("flex flex-col", className)}>
      {(title || action) && (
        <div className="flex items-start justify-between gap-4 border-b border-divider px-5 py-4">
          <div>
            {title && <h3 className="type-h3 text-text-primary">{title}</h3>}
            {subtitle && (
              <p className="mt-1 type-caption text-text-muted">{subtitle}</p>
            )}
          </div>
          {action}
        </div>
      )}
      <div className={cn("flex-1", padding === "none" ? "" : "p-5")}>{children}</div>
    </Card>
  );
}
