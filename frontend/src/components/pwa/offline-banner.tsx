"use client";

import { cn } from "@/lib/cn";
import { useOnlineStatus } from "@/hooks/use-offline";

export function OfflineBanner() {
  const online = useOnlineStatus();
  if (online) return null;

  return (
    <div
      className={cn(
        "fixed left-0 right-0 top-0 z-50 flex items-center justify-center gap-2",
        "bg-status-amber/95 px-3 py-2 text-xs font-medium text-navy-deep",
        "pt-[calc(0.5rem+env(safe-area-inset-top))]"
      )}
      data-testid="offline-banner"
      role="status"
    >
      <span aria-hidden>📡</span>
      Offline — showing cached data. Actions will sync when you&apos;re back online.
    </div>
  );
}
