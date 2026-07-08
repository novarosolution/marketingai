"use client";

import { cn } from "@/lib/cn";
import { ErrorState } from "@/components/ui/error-state";

export function QueryError({
  message,
  title,
  description,
  onRetry,
  className,
}: {
  message?: string;
  title?: string;
  description?: string;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <ErrorState
      className={cn(className)}
      title={title ?? "Couldn't load data"}
      description={description ?? message ?? "Something went wrong while fetching. Check your connection and try again."}
      onRetry={onRetry}
    />
  );
}
