import { cn } from "@/lib/cn";

interface PanelProps {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}

export function Panel({
  title,
  subtitle,
  action,
  children,
  className,
}: PanelProps) {
  return (
    <div className={cn("glass-card flex flex-col", className)}>
      {(title || action) && (
        <div className="flex items-start justify-between gap-4 border-b border-border-hairline px-5 py-4">
          <div>
            {title && (
              <h3 className="font-heading text-base font-semibold text-text-primary">
                {title}
              </h3>
            )}
            {subtitle && (
              <p className="mt-0.5 text-xs text-text-muted">{subtitle}</p>
            )}
          </div>
          {action}
        </div>
      )}
      <div className="flex-1 p-5">{children}</div>
    </div>
  );
}
