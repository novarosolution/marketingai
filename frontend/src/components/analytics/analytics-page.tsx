"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  AnalyzeResponse,
  ChannelsResponse,
  FunnelResponse,
  SourcesResponse,
  TimeseriesResponse,
} from "@/lib/types";
import { formatINR } from "@/lib/format";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { Markdown } from "@/components/ui/markdown";
import { CHART_COLORS } from "@/components/charts/chart-theme";
import {
  ChartSkeleton,
  PanelSkeleton,
} from "@/components/ui/skeleton";

const BarChart = dynamic(
  () => import("@/components/charts/bar-chart").then((m) => ({ default: m.BarChart })),
  { ssr: false, loading: () => <ChartSkeleton /> }
);
const DonutChart = dynamic(
  () => import("@/components/charts/donut-chart").then((m) => ({ default: m.DonutChart })),
  { ssr: false, loading: () => <ChartSkeleton /> }
);
const FunnelChart = dynamic(
  () => import("@/components/charts/funnel-chart").then((m) => ({ default: m.FunnelChart })),
  { ssr: false, loading: () => <PanelSkeleton rows={4} /> }
);
const LineChart = dynamic(
  () => import("@/components/charts/line-chart").then((m) => ({ default: m.LineChart })),
  { ssr: false, loading: () => <ChartSkeleton /> }
);

const RANGE = "30d";
const LONG_RANGE = "6m";

export function AnalyticsPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const [question, setQuestion] = useState("");
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);

  const { data: channels, isLoading: channelsLoading } = useQuery({
    queryKey: ["analytics", "channels", clientId, RANGE],
    queryFn: async () => {
      const { data } = await api.get<ChannelsResponse>("/analytics/channels", {
        params: { clientId, range: RANGE },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const { data: sources, isLoading: sourcesLoading } = useQuery({
    queryKey: ["analytics", "sources", clientId, RANGE],
    queryFn: async () => {
      const { data } = await api.get<SourcesResponse>("/analytics/sources", {
        params: { clientId, range: RANGE },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const { data: funnel, isLoading: funnelLoading } = useQuery({
    queryKey: ["analytics", "funnel", clientId, RANGE],
    queryFn: async () => {
      const { data } = await api.get<FunnelResponse>("/analytics/funnel", {
        params: { clientId, range: RANGE },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const { data: revenueSeries, isLoading: seriesLoading } = useQuery({
    queryKey: ["analytics", "timeseries", clientId, "revenue", LONG_RANGE],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>("/analytics/timeseries", {
        params: { clientId, metric: "revenue", range: LONG_RANGE },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const analyzeMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<AnalyzeResponse>("/ai/analyze", { clientId });
      return data;
    },
    onSuccess: (data) => {
      setAnalysis({
        ...data,
        summary: question.trim()
          ? `**Your question:** ${question.trim()}\n\n${data.summary}`
          : data.summary,
      });
      toast("Analysis complete", "success");
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  if (!clientId) {
    return (
      <EmptyState
        title="No client selected"
        description="Select a client to view analytics."
      />
    );
  }

  const roiData =
    channels?.channels.map((c) => ({
      label: c.channel,
      value: c.roas,
    })) ?? [];

  const sourceData =
    sources?.sources.map((s) => ({
      name: s.source,
      value: s.clicks,
    })) ?? [];

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-2">
        {channelsLoading ? (
          <ChartSkeleton />
        ) : roiData.length === 0 ? (
          <Panel title="Channel ROI">
            <EmptyState
              title="No channel data"
              description="Connect integrations or check seeded metrics."
              className="py-8"
            />
          </Panel>
        ) : (
          <Panel title="Channel ROI" subtitle={`ROAS by channel · ${RANGE}`}>
            <BarChart
              data={roiData}
              color={CHART_COLORS.cyan}
              valueFormatter={(v) => `${v.toFixed(2)}x`}
            />
          </Panel>
        )}

        {sourcesLoading ? (
          <ChartSkeleton />
        ) : sourceData.length === 0 ? (
          <Panel title="Traffic sources">
            <EmptyState title="No source data" description="No traffic breakdown yet." className="py-8" />
          </Panel>
        ) : (
          <Panel title="Traffic sources" subtitle="Click share by source">
            <DonutChart data={sourceData} />
            <ul className="mt-3 space-y-1">
              {sources?.sources.map((s) => (
                <li
                  key={s.source}
                  className="flex justify-between text-xs text-text-secondary"
                >
                  <span className="capitalize">{s.source}</span>
                  <span>{s.share.toFixed(1)}%</span>
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {funnelLoading ? (
          <PanelSkeleton rows={5} />
        ) : (
          <Panel title="Conversion funnel" subtitle={`${RANGE} funnel stages`}>
            {(funnel?.funnel ?? []).length === 0 ? (
              <EmptyState title="No funnel data" description="Metrics not available yet." className="py-8" />
            ) : (
              <FunnelChart stages={funnel!.funnel} />
            )}
          </Panel>
        )}

        {seriesLoading ? (
          <ChartSkeleton />
        ) : (
          <Panel title="6-month revenue" subtitle="Daily revenue trend">
            <LineChart
              series={[
                {
                  key: "revenue",
                  name: "Revenue",
                  color: CHART_COLORS.royal,
                  data: revenueSeries?.series ?? [],
                },
              ]}
              valueFormatter={(v) => formatINR(v, true)}
            />
          </Panel>
        )}
      </div>

      <Panel title="Ask AI about this data" subtitle="Powered by /api/ai/analyze">
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="What should we improve this month?"
          rows={2}
          className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm text-text-primary outline-none focus:border-accent-royal/50"
        />
        <Btn
          className="mt-3"
          disabled={analyzeMutation.isPending}
          onClick={() => analyzeMutation.mutate()}
        >
          {analyzeMutation.isPending ? "Analyzing…" : "Analyze"}
        </Btn>

        {analysis && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-4 rounded-card border border-border-hairline bg-navy-deep/40 p-4"
          >
            <Markdown
              content={`${analysis.summary}\n\n**Recommended actions:**\n${analysis.actions.map((a) => `- **[${a.type.toUpperCase()}]** ${a.text}`).join("\n")}`}
            />
          </motion.div>
        )}
      </Panel>
    </div>
  );
}
