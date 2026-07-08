import { cn } from "@/lib/cn";
import { EMPTY_PRESETS, type EmptyPresetId } from "@/lib/module-guides";
import { EmptyState, type EmptyIcon } from "@/components/ui/empty-state";

type ModuleEmptyStateProps = {
  preset?: EmptyPresetId;
  /** Override preset fields */
  icon?: EmptyIcon;
  title?: string;
  whatIs?: string;
  description?: string;
  action?: React.ReactNode;
  secondaryAction?: React.ReactNode;
  className?: string;
};

/** First-run empty screen — icon, what-it-is line, description, primary CTA. */
export function ModuleEmptyState({
  preset,
  icon,
  title,
  description,
  action,
  secondaryAction,
  className,
}: ModuleEmptyStateProps) {
  const base = preset ? EMPTY_PRESETS[preset] : undefined;

  return (
    <EmptyState
      icon={icon ?? base?.icon ?? "inbox"}
      title={title ?? base?.title ?? "Nothing here yet"}
      description={
        description ??
        base?.description ??
        base?.whatIs ??
        "Get started with the action below."
      }
      action={
        action || secondaryAction ? (
          <div className="flex flex-col items-center gap-2 sm:flex-row sm:justify-center">
            {action}
            {secondaryAction}
          </div>
        ) : undefined
      }
      className={cn("py-14", className)}
      data-testid={preset ? `empty-${preset}` : "module-empty-state"}
    />
  );
}
