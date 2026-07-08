"use client";

import dynamic from "next/dynamic";
import { Suspense, useCallback, useId, useRef } from "react";
import { cn } from "@/lib/cn";
import { ChartSkeleton } from "@/components/ui/skeleton";
import { ContentReveal } from "@/components/ui/motion";
import { RangeToggle } from "@/components/ui/range-toggle";
import { Btn } from "@/components/ui/btn";
import { downloadChartCsv, downloadChartPng } from "@/lib/chart-export";
import type { RangeKey } from "@/lib/types";

export type ChartExportRow = { label: string; value: number | string };

type ChartWrapperProps = {
  title?: string;
  subtitle?: string;
  height?: number;
  children?: React.ReactNode;
  className?: string;
  loading?: boolean;
  footer?: React.ReactNode;
  /** Per-chart date range (optional — hide toolbar segment when omitted). */
  range?: RangeKey;
  onRangeChange?: (range: RangeKey) => void;
  /** Compare to prior period toggle. */
  compare?: boolean;
  onCompareChange?: (enabled: boolean) => void;
  showCompare?: boolean;
  /** CSV rows for export; when omitted, export button is hidden. */
  exportData?: ChartExportRow[];
  exportFilename?: string;
  testId?: string;
};

function ChartToolbar({
  range,
  onRangeChange,
  compare,
  onCompareChange,
  showCompare,
  exportData,
  exportFilename,
  chartBodyRef,
}: {
  range?: RangeKey;
  onRangeChange?: (range: RangeKey) => void;
  compare?: boolean;
  onCompareChange?: (enabled: boolean) => void;
  showCompare?: boolean;
  exportData?: ChartExportRow[];
  exportFilename?: string;
  chartBodyRef: React.RefObject<HTMLDivElement | null>;
}) {
  const filename = exportFilename ?? "chart";

  const handlePng = useCallback(() => {
    downloadChartPng(chartBodyRef.current, filename);
  }, [chartBodyRef, filename]);

  const handleCsv = useCallback(() => {
    if (exportData?.length) downloadChartCsv(exportData, filename);
  }, [exportData, filename]);

  const hasControls =
    (range && onRangeChange) || showCompare || (exportData && exportData.length > 0);

  if (!hasControls) return null;

  return (
    <div
      className="flex flex-wrap items-center justify-end gap-2 border-b border-divider px-4 py-2 sm:px-5"
      data-testid="chart-toolbar"
    >
      {showCompare && onCompareChange && (
        <button
          type="button"
          onClick={() => onCompareChange(!compare)}
          className={cn(
            "interactive rounded-full px-2.5 py-1 type-micro border",
            compare
              ? "border-accent-cyan/40 bg-accent-cyan/10 text-accent-cyan"
              : "border-border-hairline text-text-muted hover:text-text-secondary"
          )}
          aria-pressed={compare}
        >
          vs prior
        </button>
      )}
      {range && onRangeChange && (
        <RangeToggle
          value={range}
          onChange={onRangeChange}
          aria-label="Chart date range"
        />
      )}
      {exportData && exportData.length > 0 && (
        <div className="flex gap-1">
          <Btn variant="ghost" className="!px-2 !py-1 text-xs" onClick={handlePng}>
            PNG
          </Btn>
          <Btn variant="ghost" className="!px-2 !py-1 text-xs" onClick={handleCsv}>
            CSV
          </Btn>
        </div>
      )}
    </div>
  );
}

/** Lazy-loaded chart container with toolbar, skeleton, and export. */
export function ChartWrapper({
  title,
  subtitle,
  height = 280,
  children,
  className,
  loading = false,
  footer,
  range,
  onRangeChange,
  compare = false,
  onCompareChange,
  showCompare = false,
  exportData,
  exportFilename,
  testId,
}: ChartWrapperProps) {
  const chartBodyRef = useRef<HTMLDivElement>(null);
  const titleId = useId();

  return (
    <ContentReveal loading={loading} skeleton={<ChartSkeleton />}>
      <div
        className={cn("glass-card flex flex-col overflow-hidden", className)}
        data-testid={testId ?? "chart-wrapper"}
        style={{ minHeight: height }}
        role="figure"
        aria-labelledby={title ? titleId : undefined}
      >
        {(title || subtitle) && (
          <div className="border-b border-divider px-5 py-4">
            {title && (
              <h3 id={titleId} className="type-h3 text-text-primary">
                {title}
              </h3>
            )}
            {subtitle && (
              <p className="mt-1 type-caption text-text-muted">{subtitle}</p>
            )}
          </div>
        )}
        <ChartToolbar
          range={range}
          onRangeChange={onRangeChange}
          compare={compare}
          onCompareChange={onCompareChange}
          showCompare={showCompare}
          exportData={exportData}
          exportFilename={exportFilename}
          chartBodyRef={chartBodyRef}
        />
        <div
          ref={chartBodyRef}
          className="flex flex-1 items-center justify-center p-3 sm:p-5 touch-pan-y"
        >
          {children}
        </div>
        {footer && (
          <div className="border-t border-divider px-5 py-3 type-caption text-text-muted">
            {footer}
          </div>
        )}
      </div>
    </ContentReveal>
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

export const LazyBarChart = dynamic(
  () => import("@/components/charts/bar-chart").then((m) => m.BarChart),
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
