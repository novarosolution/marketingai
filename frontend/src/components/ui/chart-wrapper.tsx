"use client";

import dynamic from "next/dynamic";
import { Suspense } from "react";
import { cn } from "@/lib/cn";
import { ChartSkeleton } from "@/components/ui/skeleton";

type ChartWrapperProps = {
  title?: string;
  subtitle?: string;
  height?: number;
  children?: React.ReactNode;
  className?: string;
  loading?: boolean;
};

/** Lazy-loaded chart container with consistent padding, title, and skeleton fallback. */
export function ChartWrapper({
  title,
  subtitle,
  height = 280,
  children,
  className,
  loading = false,
}: ChartWrapperProps) {
  if (loading) {
    return <ChartSkeleton />;
  }

  return (
    <div
      className={cn("glass-card flex flex-col", className)}
      data-testid="chart-wrapper"
      style={{ minHeight: height }}
    >
      {(title || subtitle) && (
        <div className="border-b border-divider px-5 py-4">
          {title && <h3 className="type-h3 text-text-primary">{title}</h3>}
          {subtitle && (
            <p className="mt-0.5 type-caption text-text-muted">{subtitle}</p>
          )}
        </div>
      )}
      <div className="flex-1 p-4 sm:p-5">{children}</div>
    </div>
  );
}

/** Suspense boundary for dynamically imported charts. */
export function LazyChartBoundary({
  children,
  height = 280,
}: {
  children: React.ReactNode;
  height?: number;
}) {
  return (
    <Suspense fallback={<ChartSkeleton />}>
      <div style={{ minHeight: height }}>{children}</div>
    </Suspense>
  );
}

export const LazyLineChart = dynamic(
  () => import("@/components/charts/line-chart").then((m) => m.LineChart),
  { ssr: false, loading: () => <ChartSkeleton /> }
);

export const LazyDonutChart = dynamic(
  () => import("@/components/charts/donut-chart").then((m) => m.DonutChart),
  { ssr: false, loading: () => <ChartSkeleton /> }
);

export const LazyFunnelChart = dynamic(
  () => import("@/components/charts/funnel-chart").then((m) => m.FunnelChart),
  { ssr: false, loading: () => <ChartSkeleton /> }
);
