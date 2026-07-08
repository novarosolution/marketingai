"use client";

import { useCallback, useRef, useState } from "react";
import { cn } from "@/lib/cn";

export function PullToRefresh({
  onRefresh,
  children,
  className,
  disabled,
}: {
  onRefresh: () => Promise<unknown>;
  children: React.ReactNode;
  className?: string;
  disabled?: boolean;
}) {
  const startY = useRef(0);
  const [pull, setPull] = useState(0);
  const [refreshing, setRefreshing] = useState(false);

  const onTouchStart = useCallback((e: React.TouchEvent) => {
    if (disabled || refreshing) return;
    if (window.scrollY <= 0) startY.current = e.touches[0].clientY;
  }, [disabled, refreshing]);

  const onTouchMove = useCallback((e: React.TouchEvent) => {
    if (disabled || refreshing || startY.current === 0) return;
    const dy = e.touches[0].clientY - startY.current;
    if (dy > 0 && window.scrollY <= 0) setPull(Math.min(dy * 0.4, 72));
  }, [disabled, refreshing]);

  const onTouchEnd = useCallback(async () => {
    if (pull >= 56 && !refreshing) {
      setRefreshing(true);
      try {
        await onRefresh();
      } finally {
        setRefreshing(false);
      }
    }
    setPull(0);
    startY.current = 0;
  }, [onRefresh, pull, refreshing]);

  return (
    <div
      className={cn("relative", className)}
      data-testid="pull-to-refresh"
      onTouchStart={onTouchStart}
      onTouchMove={onTouchMove}
      onTouchEnd={onTouchEnd}
    >
      <div
        className={cn(
          "pointer-events-none absolute inset-x-0 top-0 flex justify-center transition-opacity",
          pull > 8 || refreshing ? "opacity-100" : "opacity-0"
        )}
        style={{ height: Math.max(pull, refreshing ? 40 : 0) }}
        aria-hidden
      >
        <span className="mt-2 text-xs text-accent-cyan">
          {refreshing ? "Refreshing…" : pull >= 56 ? "Release to refresh" : "Pull to refresh"}
        </span>
      </div>
      <div style={{ transform: pull ? `translateY(${pull}px)` : undefined, transition: refreshing ? "transform 0.2s" : undefined }}>
        {children}
      </div>
    </div>
  );
}
