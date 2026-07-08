import { cn } from "@/lib/cn";
import { QueryError } from "@/components/ui/query-error";
import { PanelSkeleton } from "@/components/ui/skeleton";

export function LoadingState({
  message = "Loading…",
  className,
  compact,
}: {
  message?: string;
  className?: string;
  compact?: boolean;
}) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-live="polite"
      data-testid="loading-state"
      className={cn(
        "flex flex-col items-center justify-center rounded-card-lg border border-border-hairline bg-navy-base/40 px-6 text-center",
        compact ? "py-8" : "py-12",
        className
      )}
    >
      <span
        className="mb-3 inline-block h-8 w-8 animate-spin rounded-full border-2 border-accent-cyan/30 border-t-accent-cyan motion-reduce:animate-none"
        aria-hidden
      />
      <p className="type-body text-text-secondary">{message}</p>
    </div>
  );
}

export function AsyncContent({
  isLoading,
  isError,
  errorMessage,
  onRetry,
  isEmpty,
  empty,
  loading,
  skeletonRows,
  loadingMessage,
  children,
  className,
}: {
  isLoading: boolean;
  isError?: boolean;
  errorMessage?: string;
  onRetry?: () => void;
  isEmpty?: boolean;
  empty?: React.ReactNode;
  loading?: React.ReactNode;
  skeletonRows?: number;
  loadingMessage?: string;
  children: React.ReactNode;
  className?: string;
}) {
  if (isLoading) {
    if (loading) {
      return <div className={className}>{loading}</div>;
    }
    if (skeletonRows != null) {
      return (
        <div className={className}>
          <PanelSkeleton rows={skeletonRows} />
        </div>
      );
    }
    return (
      <div className={className}>
        <LoadingState message={loadingMessage} />
      </div>
    );
  }

  if (isError) {
    return (
      <div className={className}>
        <QueryError message={errorMessage} onRetry={onRetry} />
      </div>
    );
  }

  if (isEmpty) {
    return <div className={className}>{empty}</div>;
  }

  return <>{children}</>;
}
