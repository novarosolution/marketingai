import { cn } from "@/lib/cn";
import { Btn } from "@/components/ui/btn";

export function ErrorState({
  title = "Something went wrong",
  description = "We couldn't load this content. Try again or contact support if the problem persists.",
  onRetry,
  action,
  className,
}: {
  title?: string;
  description?: string;
  onRetry?: () => void;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center justify-center rounded-card-lg border border-status-red/20 bg-status-red/5 px-6 py-12 text-center",
        className
      )}
      data-testid="error-state"
    >
      <div
        className="mb-4 flex h-12 w-12 items-center justify-center rounded-full border border-status-red/25 bg-status-red/10 font-heading text-lg font-bold text-status-red"
        aria-hidden
      >
        !
      </div>
      <p className="type-h3 text-text-primary">{title}</p>
      <p className="mt-2 max-w-md type-body text-text-muted">{description}</p>
      <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
        {onRetry && (
          <Btn variant="primary" onClick={onRetry}>
            Try again
          </Btn>
        )}
        {action}
      </div>
    </div>
  );
}
