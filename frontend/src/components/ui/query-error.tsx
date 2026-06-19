import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";

export function QueryError({
  message = "Something went wrong loading data.",
  onRetry,
  className,
}: {
  message?: string;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-card border border-status-red/30 bg-status-red/5 px-4 py-8 text-center",
        className
      )}
      role="alert"
    >
      <p className="text-sm text-status-red">{message}</p>
      {onRetry && (
        <Btn variant="ghost" className="mt-3 text-xs" onClick={onRetry}>
          Try again
        </Btn>
      )}
    </div>
  );
}
