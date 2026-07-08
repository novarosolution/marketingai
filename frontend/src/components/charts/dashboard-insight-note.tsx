"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import type { AnalyzeResponse, OverviewResponse, RangeKey } from "@/lib/types";
import { buildDeltaSummary, summarizeDeltas } from "@/lib/metric-insights";
import { formatDelta } from "@/lib/format";
import { cn } from "@/lib/cn";
import { Skeleton } from "@/components/ui/skeleton";

type DashboardInsightNoteProps = {
  range?: RangeKey;
  overview?: OverviewResponse | null;
  /** Auto-fetch AI narrative via cascade (cached 10 min). */
  autoAi?: boolean;
  className?: string;
};

/** Short "what changed" note — instant delta highlights + optional AI summary. */
export function DashboardInsightNote({
  range = "30d",
  overview,
  autoAi = true,
  className,
}: DashboardInsightNoteProps) {
  const { clientId } = useClient();
  const deltas = overview?.deltas;
  const summary = buildDeltaSummary(deltas);
  const highlights = summarizeDeltas(deltas).filter((h) => h.notable).slice(0, 4);

  const aiQ = useQuery({
    queryKey: ["dashboard-insight", clientId, range],
    queryFn: async () => {
      const { data } = await api.post<AnalyzeResponse>("/ai/analyze", { clientId, range });
      return data;
    },
    enabled: autoAi && !!clientId,
    staleTime: 10 * 60_000,
    retry: 1,
  });

  const aiSnippet = aiQ.data?.summary
    ? aiQ.data.summary.split("\n").find((l) => l.trim().length > 20)?.slice(0, 280)
    : null;

  return (
    <div
      className={cn(
        "rounded-card border border-border-hairline bg-navy-deep/50 px-4 py-3 sm:px-5",
        className
      )}
      data-testid="dashboard-insight-note"
    >
      <p className="type-micro uppercase tracking-wider text-accent-cyan">What changed</p>
      <p className="mt-1.5 type-body text-text-secondary">{summary}</p>

      {highlights.length > 0 && (
        <ul className="mt-3 flex flex-wrap gap-2">
          {highlights.map((h) => (
            <li
              key={h.label}
              className={cn(
                "rounded-full px-2.5 py-1 type-micro border",
                h.direction === "up"
                  ? "border-status-green/30 bg-status-green/10 text-status-green"
                  : "border-status-red/30 bg-status-red/10 text-status-red"
              )}
            >
              {h.label} {h.direction === "up" ? "↑" : "↓"} {formatDelta(h.delta)}
            </li>
          ))}
        </ul>
      )}

      {autoAi && (
        <div className="mt-3 border-t border-divider pt-3">
          {aiQ.isLoading ? (
            <Skeleton className="h-4 w-full max-w-lg" />
          ) : aiSnippet ? (
            <p className="type-caption text-text-muted italic">{aiSnippet}…</p>
          ) : aiQ.isError ? null : (
            <p className="type-caption text-text-muted">
              AI insight will appear when metrics are available.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
