"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  AnalyzeResponse,
  AttributionResult,
  ChannelsResponse,
  FunnelResponse,
  OverviewResponse,
  RangeKey,
  SourcesResponse,
  TimeseriesResponse,
} from "@/lib/types";
import { formatINR } from "@/lib/format";
import { alignPriorSeries } from "@/lib/chart-export";
import { AnalyzePageShell } from "@/components/analyze/analyze-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { Markdown } from "@/components/ui/markdown";
import { AiResultMeta } from "@/components/ai/ai-result-meta";
import { QueryError } from "@/components/ui/query-error";
import { RangeToggle } from "@/components/ui/range-toggle";
import { DownloadReportBtn } from "@/components/ui/download-report-btn";
import { Table } from "@/components/ui/table";
import {
  ChartWrapper,
  LazyBarChart,
  LazyDonutChart,
  LazyFunnelChart,
  LazyLineChart,
} from "@/components/ui/chart-wrapper";
import { DashboardKpiCard } from "@/components/dashboard/dashboard-kpi-card";
import { DashboardInsightNote } from "@/components/charts/dashboard-insight-note";
import { CHART_HEX } from "@/components/charts/chart-theme";
import { cn } from "@/lib/cn";

const RANGE_STORAGE_KEY = "novaro-analytics-range";
const VIEWS = ["Performance", "Attribution"] as const;
const ATTR_MODELS = ["first", "last", "linear"] as const;

export function AnalyticsPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const [range, setRange] = useState<RangeKey>("30d");
  const [view, setView] = useState<(typeof VIEWS)[number]>("Performance");
  const [attrModel, setAttrModel] = useState<(typeof ATTR_MODELS)[number]>("linear");
  const [question, setQuestion] = useState("");
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);
  const [revenueCompare, setRevenueCompare] = useState(false);

  useEffect(() => {
    const stored = localStorage.getItem(RANGE_STORAGE_KEY) as RangeKey | null;
    if (stored && ["7d", "30d", "90d", "6m"].includes(stored)) setRange(stored);
  }, []);

  const handleRangeChange = (next: RangeKey) => {
    setRange(next);
    localStorage.setItem(RANGE_STORAGE_KEY, next);
  };

  const overviewQ = useQuery({
    queryKey: ["overview", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<OverviewResponse>("/analytics/overview", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const channelsQ = useQuery({
    queryKey: ["analytics", "channels", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<ChannelsResponse>("/analytics/channels", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: !!clientId && view === "Performance",
  });

  const sourcesQ = useQuery({
    queryKey: ["analytics", "sources", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<SourcesResponse>("/analytics/sources", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: !!clientId && view === "Performance",
  });

  const funnelQ = useQuery({
    queryKey: ["analytics", "funnel", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<FunnelResponse>("/analytics/funnel", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: !!clientId && view === "Performance",
  });

  const revenueQ = useQuery({
    queryKey: ["analytics", "timeseries", clientId, "revenue", range, revenueCompare],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>("/analytics/timeseries", {
        params: { clientId, metric: "revenue", range, includePrior: revenueCompare },
      });
      return data;
    },
    enabled: !!clientId && view === "Performance",
  });

  const attributionQ = useQuery({
    queryKey: ["attribution", clientId, attrModel, range],
    queryFn: async () => {
      const { data } = await api.get<AttributionResult>("/analytics/attribution", {
        params: { clientId, model: attrModel, range },
      });
      return data;
    },
    enabled: !!clientId && view === "Attribution",
  });

  const analyzeMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<AnalyzeResponse>("/ai/analyze", { clientId, range });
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
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const kpis = overviewQ.data?.kpis;
  const deltas = overviewQ.data?.deltas;

  const roiData =
    channelsQ.data?.channels.map((c) => ({
      label: c.channel,
      value: c.roas,
    })) ?? [];

  const sourceData =
    sourcesQ.data?.sources.map((s) => ({
      name: s.source,
      value: s.clicks,
    })) ?? [];

  const attrChartData =
    attributionQ.data?.credits.map((c) => ({
      name: `${c.channel}/${c.source}`,
      value: c.revenue,
    })) ?? [];

  return (
    <AnalyzePageShell
      testId="analytics-page"
      title="Analytics"
      subtitle="Performance dashboards, attribution, period comparison, and AI narrative"
      action={
        clientId && client ? (
          <DownloadReportBtn clientId={clientId} clientName={client.name} range={range} />
        ) : undefined
      }
      toolbar={
        <div className="flex flex-col gap-3 lg:flex-row lg:flex-wrap lg:items-center">
          <div className="inline-flex rounded-full border border-border-hairline bg-navy-deep/60 p-0.5">
            {VIEWS.map((v) => (
              <button
                key={v}
                type="button"
                data-testid={`analytics-view-${v.toLowerCase()}`}
                onClick={() => setView(v)}
                className={cn(
                  "interactive rounded-full px-3 py-1.5 type-caption",
                  view === v ? "bg-accent-royal/20 text-text-primary" : "text-text-muted"
                )}
              >
                {v}
              </button>
            ))}
          </div>
          <RangeToggle value={range} onChange={handleRangeChange} />
        </div>
      }
    >
      {overviewQ.isLoading ? null : overviewQ.isError ? (
        <QueryError onRetry={() => overviewQ.refetch()} />
      ) : kpis ? (
        <>
          <DashboardInsightNote range={range} overview={overviewQ.data} />
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <DashboardKpiCard label="Revenue" value={kpis.revenue} format={(n) => formatINR(n, true)} delta={deltas?.revenue} index={0} testId="kpi-revenue" sparkline={revenueQ.data?.series} sparkColor="var(--chart-royal)" />
            <DashboardKpiCard label="ROAS" value={kpis.roas} format={(n) => n.toFixed(2)} suffix="x" delta={deltas?.roas} index={1} testId="kpi-roas" />
            <DashboardKpiCard label="Leads" value={kpis.leads} delta={deltas?.leads} index={2} testId="kpi-leads" />
            <DashboardKpiCard label="Conv. rate" value={kpis.conversionRate} format={(n) => n.toFixed(1)} suffix="%" delta={deltas?.conversionRate} index={3} testId="kpi-cvr" />
            <DashboardKpiCard label="Spend" value={kpis.spend} format={(n) => formatINR(n, true)} delta={deltas?.spend} higherIsBetter={false} index={4} testId="kpi-spend" />
            <DashboardKpiCard label="Spend vs budget" value={kpis.spendVsBudget} format={(n) => n.toFixed(0)} suffix="%" index={5} testId="kpi-budget" />
          </div>
        </>
      ) : null}

      {view === "Performance" && (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            <ChartWrapper
              title="Revenue trend"
              subtitle={`Daily revenue · ${range}`}
              loading={revenueQ.isLoading}
              range={range}
              onRangeChange={handleRangeChange}
              compare={revenueCompare}
              onCompareChange={setRevenueCompare}
              showCompare
              exportFilename={`revenue-${range}`}
              exportData={(revenueQ.data?.series ?? []).map((p) => ({
                label: p.date,
                value: p.value,
              }))}
            >
              {revenueQ.isError ? (
                <QueryError onRetry={() => revenueQ.refetch()} />
              ) : (
                <LazyLineChart
                  series={[
                    {
                      key: "revenue",
                      name: "Revenue",
                      color: "var(--chart-royal)",
                      data: revenueQ.data?.series ?? [],
                    },
                    ...(revenueCompare && revenueQ.data?.priorSeries?.length
                      ? [
                          {
                            key: "prior",
                            name: "Prior period",
                            color: CHART_HEX.axis,
                            dashed: true,
                            data: alignPriorSeries(
                              revenueQ.data.series,
                              revenueQ.data.priorSeries
                            ),
                          },
                        ]
                      : []),
                  ]}
                  valueFormatter={(v) => formatINR(v, true)}
                />
              )}
            </ChartWrapper>

            <ChartWrapper
              title="Channel ROAS"
              subtitle={`Comparison by channel · ${range}`}
              loading={channelsQ.isLoading}
              exportFilename={`channel-roas-${range}`}
              exportData={roiData.map((d) => ({ label: d.label, value: d.value }))}
            >
              {channelsQ.isError ? (
                <QueryError onRetry={() => channelsQ.refetch()} />
              ) : roiData.length === 0 ? (
                <EmptyState title="No channel data" description="Connect integrations or check seeded metrics." className="py-6" />
              ) : (
                <LazyBarChart
                  data={roiData.map((d) => ({ label: d.label, value: d.value }))}
                  valueFormatter={(v) => `${v.toFixed(2)}x`}
                />
              )}
            </ChartWrapper>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <ChartWrapper title="Traffic sources" subtitle="Click share by source" loading={sourcesQ.isLoading} exportFilename={`sources-${range}`} exportData={sourceData.map((d) => ({ label: d.name, value: d.value }))}>
              {sourcesQ.isError ? (
                <QueryError onRetry={() => sourcesQ.refetch()} />
              ) : sourceData.length === 0 ? (
                <EmptyState title="No source data" description="No traffic breakdown yet." className="py-6" />
              ) : (
                <>
                  <LazyDonutChart data={sourceData} />
                  <ul className="mt-3 space-y-1">
                    {sourcesQ.data?.sources.map((s) => (
                      <li key={s.source} className="flex justify-between type-caption text-text-secondary">
                        <span className="capitalize">{s.source}</span>
                        <span>{s.share.toFixed(1)}%</span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </ChartWrapper>

            <ChartWrapper title="Conversion funnel" subtitle={`${range} funnel stages`} loading={funnelQ.isLoading} exportFilename={`funnel-${range}`} exportData={(funnelQ.data?.funnel ?? []).map((s) => ({ label: s.stage, value: s.value }))}>
              {funnelQ.isError ? (
                <QueryError onRetry={() => funnelQ.refetch()} />
              ) : !(funnelQ.data?.funnel ?? []).length ? (
                <EmptyState title="No funnel data" description="Metrics not available yet." className="py-6" />
              ) : (
                <LazyFunnelChart stages={funnelQ.data!.funnel} />
              )}
            </ChartWrapper>
          </div>
        </>
      )}

      {view === "Attribution" && (
        <Panel title="Multi-touch attribution" subtitle="Credit by channel and source">
          <div className="mb-4 flex flex-wrap gap-2">
            {ATTR_MODELS.map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setAttrModel(m)}
                className={cn(
                  "rounded-full px-3 py-1.5 type-caption capitalize",
                  attrModel === m ? "bg-accent-royal/20 text-accent-cyan" : "text-text-muted"
                )}
              >
                {m}-touch
              </button>
            ))}
          </div>
          {attributionQ.isLoading ? (
            <ChartWrapper loading />
          ) : attributionQ.isError ? (
            <QueryError onRetry={() => attributionQ.refetch()} />
          ) : !attributionQ.data?.credits.length ? (
            <EmptyState title="No attribution data" description="Touches are recorded on form submits and campaigns." />
          ) : (
            <>
              <p className="type-body text-text-muted mb-4">
                {attributionQ.data.totalConversions} conversions · {formatINR(attributionQ.data.totalRevenue)} revenue
              </p>
              {attrChartData.length > 0 && (
                <ChartWrapper title="Revenue credit" subtitle="By channel / source" className="mb-4">
                  <LazyDonutChart data={attrChartData} />
                </ChartWrapper>
              )}
              <Table
                data={attributionQ.data.credits}
                keyFn={(c) => `${c.channel}-${c.source}`}
                stickyHeader
                columns={[
                  { key: "channel", header: "Channel", render: (c) => c.channel },
                  { key: "source", header: "Source", render: (c) => c.source },
                  { key: "credit", header: "Credit", render: (c) => c.credit.toFixed(2) },
                  { key: "revenue", header: "Revenue", render: (c) => formatINR(c.revenue) },
                ]}
              />
            </>
          )}
        </Panel>
      )}

      <Panel title="AI: What changed & what to do" subtitle="Narrative analysis with recommended actions">
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="What changed this month? What should we do next?"
          rows={2}
          data-testid="analytics-ai-question"
          className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm text-text-primary outline-none focus:border-accent-royal/50"
        />
        <Btn
          className="mt-3"
          data-testid="analytics-ai-btn"
          disabled={analyzeMutation.isPending}
          onClick={() => analyzeMutation.mutate()}
        >
          {analyzeMutation.isPending ? "Analyzing…" : "Analyze performance"}
        </Btn>

        {analysis && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-4 rounded-card border border-border-hairline bg-navy-deep/40 p-4"
            data-testid="analytics-ai-result"
          >
            <AiResultMeta
              modelProvider="AI"
              className="mb-3"
              feedback={{
                content: `${analysis.summary}\n\n${analysis.actions.map((a) => a.text).join("\n")}`,
                feature: "analyze",
                prompt: question || "Analyze performance",
                clientId,
              }}
            />
            <Markdown
              content={`${analysis.summary}\n\n**Recommended actions:**\n${analysis.actions.map((a) => `- **[${a.type.toUpperCase()}]** ${a.text}`).join("\n")}`}
            />
          </motion.div>
        )}
      </Panel>
    </AnalyzePageShell>
  );
}
