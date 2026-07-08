import { cn } from "@/lib/cn";

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn("skeleton-shimmer rounded-card", className)}
      aria-hidden
    />
  );
}

export function KpiSkeleton() {
  return (
    <div className="glass-card p-5" aria-busy="true" aria-label="Loading">
      <Skeleton className="h-3 w-24" />
      <Skeleton className="mt-3 h-9 w-32" />
      <Skeleton className="mt-2.5 h-3 w-20" />
    </div>
  );
}

export function PanelSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="glass-card p-5" aria-busy="true" aria-label="Loading">
      <Skeleton className="mb-4 h-4 w-36" />
      <div className="space-y-2.5">
        {Array.from({ length: rows }).map((_, i) => (
          <Skeleton key={i} className="h-11 w-full" />
        ))}
      </div>
    </div>
  );
}

export function ChartSkeleton() {
  return (
    <div className="glass-card overflow-hidden" aria-busy="true" aria-label="Loading chart">
      <div className="border-b border-divider px-5 py-4">
        <Skeleton className="h-4 w-40" />
        <Skeleton className="mt-2 h-3 w-56" />
      </div>
      <div className="p-5">
        <Skeleton className="h-56 w-full rounded-card-lg" />
      </div>
    </div>
  );
}

export function TableRowSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="glass-card divide-y divide-divider overflow-hidden" aria-busy="true">
      <div className="bg-navy-raised/30 px-4 py-3">
        <Skeleton className="h-3 w-full max-w-md" />
      </div>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex gap-4 px-4 py-3">
          <Skeleton className="h-4 w-1/4" />
          <Skeleton className="h-4 w-1/3" />
          <Skeleton className="hidden h-4 w-1/5 sm:block" />
        </div>
      ))}
    </div>
  );
}
