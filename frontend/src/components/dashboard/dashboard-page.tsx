"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { liveQueryOptions } from "@/lib/live-polling";
import { formatINR, formatNumber } from "@/lib/format";
import { alignPriorSeries } from "@/lib/chart-export";
import type {
  ChannelsResponse,
  CrmSummary,
  FunnelResponse,
  OverviewResponse,
  RangeKey,
  Task,
  Paginated,
  TimeseriesResponse,
} from "@/lib/types";
import { useClient } from "@/contexts/client-context";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { LiveBadge } from "@/components/ui/live-badge";
import { DownloadReportBtn } from "@/components/ui/download-report-btn";
import { AiBriefingPanel } from "@/components/ai/ai-briefing-panel";
import { RangeToggle } from "@/components/ui/range-toggle";
import { QueryError } from "@/components/ui/query-error";
import { EmptyState } from "@/components/ui/empty-state";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { Tooltip } from "@/components/ui/tooltip";
import { CHART_COLORS, CHART_HEX } from "@/components/charts/chart-theme";
import { DashboardInsightNote } from "@/components/charts/dashboard-insight-note";
import {
  ChartWrapper,
  LazyBarChart,
  LazyFunnelChart,
  LazyLineChart,
} from "@/components/ui/chart-wrapper";
import { DashboardKpiCard } from "@/components/dashboard/dashboard-kpi-card";
import { cn } from "@/lib/cn";
import {
  ChartSkeleton,
  KpiSkeleton,
  PanelSkeleton,
} from "@/components/ui/skeleton";

const RANGE_STORAGE_KEY = "novaro-dashboard-range";

const QUICK_ACTIONS = [
  { href: "/contacts", label: "New contact", desc: "Add CRM lead", icon: "👤" },
  { href: "/deals", label: "New deal", desc: "Pipeline opportunity", icon: "💼" },
  { href: "/campaigns", label: "New campaign", desc: "Launch paid/organic", icon: "📣" },
  { href: "/studio", label: "Generate content", desc: "AI Studio", icon: "✨" },
] as const;

export function DashboardPage() {
  const { client, clientId, loading: clientLoading } = useClient();
  const queryClient = useQueryClient();
  const [range, setRange] = useState<RangeKey>("30d");
  const [refreshing, setRefreshing] = useState(false);
  const [revenueCompare, setRevenueCompare] = useState(false);

  useEffect(() => {
    const stored = localStorage.getItem(RANGE_STORAGE_KEY) as RangeKey | null;
    if (stored && ["7d", "30d", "90d", "6m"].includes(stored)) setRange(stored);
  }, []);

  const handleRangeChange = (next: RangeKey) => {
    setRange(next);
    localStorage.setItem(RANGE_STORAGE_KEY, next);
  };

  const refreshAll = useCallback(async () => {
    setRefreshing(true);
    await queryClient.invalidateQueries({ queryKey: ["overview"] });
    await queryClient.invalidateQueries({ queryKey: ["timeseries"] });
    await queryClient.invalidateQueries({ queryKey: ["crm-summary"] });
    await queryClient.invalidateQueries({ queryKey: ["analytics"] });
    await queryClient.invalidateQueries({ queryKey: ["tasks"] });
    await queryClient.invalidateQueries({ queryKey: ["ai-briefing"] });
    setRefreshing(false);
  }, [queryClient]);

  const enabled = !!clientId;

  const overviewQ = useQuery({
    queryKey: ["overview", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<OverviewResponse>("/analytics/overview", {
        params: { clientId, range },
      });
      return data;
    },
    enabled,
    ...liveQueryOptions,
  });

  const crmQ = useQuery({
    queryKey: ["crm-summary", clientId],
    queryFn: async () => {
      const { data } = await api.get<CrmSummary>("/analytics/crm-summary", {
        params: { clientId },
      });
      return data;
    },
    enabled,
    ...liveQueryOptions,
  });

  const leadsTsQ = useQuery({
    queryKey: ["timeseries", clientId, "leads", range],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>("/analytics/timeseries", {
        params: { clientId, metric: "leads", range },
      });
      return data;
    },
    enabled,
    ...liveQueryOptions,
  });

  const revenueTsQ = useQuery({
    queryKey: ["timeseries", clientId, "revenue", range, revenueCompare],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>("/analytics/timeseries", {
        params: { clientId, metric: "revenue", range, includePrior: revenueCompare },
      });
      return data;
    },
    enabled,
    ...liveQueryOptions,
  });

  const spendTsQ = useQuery({
    queryKey: ["timeseries", clientId, "spend", range],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>("/analytics/timeseries", {
        params: { clientId, metric: "spend", range },
      });
      return data;
    },
    enabled,
    ...liveQueryOptions,
  });

  const channelsQ = useQuery({
    queryKey: ["analytics", "channels", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<ChannelsResponse>("/analytics/channels", {
        params: { clientId, range },
      });
      return data;
    },
    enabled,
    ...liveQueryOptions,
  });

  const funnelQ = useQuery({
    queryKey: ["analytics", "funnel", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<FunnelResponse>("/analytics/funnel", {
        params: { clientId, range },
      });
      return data;
    },
    enabled,
    ...liveQueryOptions,
  });

  const tasksQ = useQuery({
    queryKey: ["tasks", "due", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Task>>("/tasks", {
        params: { clientId, pageSize: 50 },
      });
      const week = new Date();
      week.setDate(week.getDate() + 7);
      return data.items
        .filter(
          (t) =>
            t.status !== "done" &&
            t.status !== "cancelled" &&
            t.due &&
            new Date(t.due) <= week
        )
        .slice(0, 6);
    },
    enabled,
    ...liveQueryOptions,
  });

  const overview = overviewQ.data;
  const crm = crmQ.data;
  const kpisLoading = clientLoading || overviewQ.isLoading || crmQ.isLoading;
  const isLive = enabled && (overviewQ.isFetching || !overviewQ.isLoading);

  if (!clientLoading && !clientId) {
    return (
      <ModuleEmptyState
        preset="no-client"
        action={
          <Link href="/clients">
            <Btn variant="primary">Add a client</Btn>
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-6" data-testid="dashboard-page">
      {/* Toolbar */}
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          {client && (
            <span className="type-body text-text-muted">
              Command center for{" "}
              <span className="font-medium text-text-primary">{client.name}</span>
            </span>
          )}
          <LiveBadge active={isLive} />
          {overview?.dataSource && (
            <Badge variant="muted" size="sm">
              {overview.dataSource} data
            </Badge>
          )}
          {crm && crm.pendingApprovals > 0 && (
            <Link href="/tasks">
              <Badge variant="warning" size="sm" dot>
                {crm.pendingApprovals} pending approval{crm.pendingApprovals !== 1 ? "s" : ""}
              </Badge>
            </Link>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Tooltip content="Compare KPIs and charts across 7 days to 6 months">
            <RangeToggle value={range} onChange={handleRangeChange} />
          </Tooltip>
          <Tooltip content="Pull latest metrics from connected integrations">
            <Btn variant="ghost" size="sm" onClick={() => void refreshAll()} disabled={refreshing}>
              {refreshing ? "Refreshing…" : "Refresh"}
            </Btn>
          </Tooltip>
          {client && (
            <DownloadReportBtn
              clientId={client._id}
              clientName={client.name}
              range={range}
              className="text-xs"
            />
          )}
        </div>
      </div>

      {overview && !overviewQ.isLoading && (
        <DashboardInsightNote range={range} overview={overview} />
      )}

      {/* KPI row — revenue first */}
      <div
        className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6"
        data-testid="dashboard-kpis"
      >
        {overviewQ.isError ? (
          <div className="col-span-full">
            <QueryError onRetry={() => overviewQ.refetch()} />
          </div>
        ) : kpisLoading ? (
          Array.from({ length: 6 }).map((_, i) => <KpiSkeleton key={i} />)
        ) : overview && crm ? (
          <>
            <DashboardKpiCard
              testId="kpi-revenue"
              index={0}
              label="Revenue"
              value={overview.kpis.revenue}
              format={(n) => formatINR(n, true)}
              delta={overview.deltas.revenue}
              sparkline={revenueTsQ.data?.series}
              sparkColor={CHART_COLORS.royal}
            />
            <DashboardKpiCard
              testId="kpi-leads"
              index={1}
              label="Leads"
              value={overview.kpis.leads}
              format={formatNumber}
              delta={overview.deltas.leads}
              sparkline={leadsTsQ.data?.series}
              sparkColor={CHART_COLORS.cyan}
            />
            <DashboardKpiCard
              testId="kpi-deals"
              index={2}
              label="Open deals"
              value={crm.openDeals}
              format={formatNumber}
              sparkline={undefined}
            />
            <DashboardKpiCard
              testId="kpi-mql"
              index={3}
              label="MQL"
              value={crm.mqlCount}
              format={formatNumber}
            />
            <DashboardKpiCard
              testId="kpi-sql"
              index={4}
              label="SQL"
              value={crm.sqlCount}
              format={formatNumber}
            />
            <DashboardKpiCard
              testId="kpi-spend"
              index={5}
              label="Campaign spend"
              value={overview.kpis.spend}
              format={(n) => formatINR(n, true)}
              delta={overview.deltas.spend}
              higherIsBetter={false}
              sparkline={spendTsQ.data?.series}
              sparkColor={CHART_COLORS.amber}
            />
          </>
        ) : null}
      </div>

      {/* Quick actions */}
      <div
        className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4"
        data-testid="dashboard-quick-actions"
      >
        {QUICK_ACTIONS.map((action) => (
          <Link
            key={action.href}
            href={action.href}
            className={cn(
              "interactive group flex items-center gap-3 rounded-card border border-border-hairline",
              "bg-navy-base/40 px-4 py-3 hover:border-accent-cyan/30 hover:bg-navy-base/70 active:scale-[0.99]"
            )}
          >
            <span className="text-lg" aria-hidden>
              {action.icon}
            </span>
            <div>
              <span className="type-body font-medium text-text-primary group-hover:text-accent-cyan">
                {action.label}
              </span>
              <p className="type-caption text-text-muted">{action.desc}</p>
            </div>
          </Link>
        ))}
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <AiBriefingPanel />

          {leadsTsQ.isError || revenueTsQ.isError ? (
            <QueryError
              onRetry={() => {
                void leadsTsQ.refetch();
                void revenueTsQ.refetch();
              }}
            />
          ) : leadsTsQ.isLoading || revenueTsQ.isLoading ? (
            <ChartSkeleton />
          ) : (
            <ChartWrapper
              title="Revenue & leads"
              subtitle={`Last ${range} · daily`}
              range={range}
              onRangeChange={handleRangeChange}
              compare={revenueCompare}
              onCompareChange={setRevenueCompare}
              showCompare
              exportFilename={`dashboard-revenue-${range}`}
              exportData={(revenueTsQ.data?.series ?? []).map((p) => ({
                label: p.date,
                value: p.value,
              }))}
            >
              <LazyLineChart
                series={[
                  {
                    key: "revenue",
                    name: "Revenue",
                    color: CHART_COLORS.royal,
                    data: revenueTsQ.data?.series ?? [],
                  },
                  {
                    key: "leads",
                    name: "Leads",
                    color: CHART_COLORS.cyan,
                    data: leadsTsQ.data?.series ?? [],
                  },
                  ...(revenueCompare && revenueTsQ.data?.priorSeries?.length
                    ? [
                        {
                          key: "priorRevenue",
                          name: "Prior revenue",
                          color: CHART_HEX.axis,
                          dashed: true,
                          data: alignPriorSeries(
                            revenueTsQ.data.series,
                            revenueTsQ.data.priorSeries
                          ),
                        },
                      ]
                    : []),
                ]}
                valueFormatter={(v) => formatINR(v, true)}
              />
            </ChartWrapper>
          )}

          {funnelQ.isLoading ? (
            <ChartSkeleton />
          ) : funnelQ.isError ? (
            <QueryError onRetry={() => funnelQ.refetch()} />
          ) : (
            <ChartWrapper
              title="Pipeline funnel"
              subtitle="Reach → customers"
              exportFilename={`funnel-${range}`}
              exportData={(funnelQ.data?.funnel ?? []).map((s) => ({
                label: s.stage,
                value: s.value,
              }))}
            >
              <LazyFunnelChart stages={funnelQ.data?.funnel ?? []} />
            </ChartWrapper>
          )}
        </div>

        <div className="space-y-6">
          {channelsQ.isLoading ? (
            <ChartSkeleton />
          ) : channelsQ.isError ? (
            <QueryError onRetry={() => channelsQ.refetch()} />
          ) : channelsQ.data && channelsQ.data.channels.length > 0 ? (
            <ChartWrapper
              title="Channel ROAS"
              subtitle={`By channel · ${range}`}
              exportFilename={`channels-${range}`}
              exportData={channelsQ.data.channels.map((c) => ({
                label: c.channel,
                value: c.roas,
              }))}
            >
              <LazyBarChart
                data={channelsQ.data.channels.map((c) => ({
                  label: c.channel,
                  value: c.roas,
                }))}
                valueFormatter={(v) => `${v.toFixed(2)}x`}
                height={180}
              />
              <ul className="mt-3 space-y-1">
                {channelsQ.data.channels.slice(0, 5).map((c) => (
                  <li
                    key={c.channel}
                    className="flex justify-between type-caption text-text-muted"
                  >
                    <span className="capitalize">{c.channel}</span>
                    <span>
                      {formatINR(c.spend, true)} · {c.roas.toFixed(1)}x
                    </span>
                  </li>
                ))}
              </ul>
            </ChartWrapper>
          ) : (
            <EmptyState
              title="No channel data"
              description="Connect ad integrations or run campaigns to see channel performance."
              icon="chart"
              className="py-8"
            />
          )}

          <Panel
            title="Today's tasks"
            subtitle="Due within 7 days"
            action={
              <Link href="/tasks" className="type-caption text-accent-cyan hover:underline">
                All tasks
              </Link>
            }
          >
            {tasksQ.isLoading ? (
              <PanelSkeleton rows={3} />
            ) : tasksQ.isError ? (
              <QueryError onRetry={() => tasksQ.refetch()} />
            ) : (tasksQ.data ?? []).length === 0 ? (
              <EmptyState
                title="All clear"
                description="No tasks due this week."
                icon="inbox"
                className="py-6"
              />
            ) : (
              <ul className="space-y-2">
                {tasksQ.data!.map((t) => (
                  <li key={t._id}>
                    <Link
                      href="/tasks"
                      className="flex items-start justify-between gap-2 rounded-card border border-divider bg-navy-deep/30 px-3 py-2 hover:border-accent-cyan/30"
                    >
                      <span className="type-body text-text-secondary">{t.title}</span>
                      <Badge
                        variant={
                          t.priority === "urgent"
                            ? "danger"
                            : t.priority === "high"
                              ? "warning"
                              : "muted"
                        }
                        size="sm"
                      >
                        {t.priority}
                      </Badge>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Panel>

          {crm && (
            <Panel title="Pipeline snapshot" subtitle="Open deal value">
              <p className="font-heading text-2xl font-bold text-text-primary">
                {formatINR(crm.pipelineValue)}
              </p>
              <p className="mt-1 type-caption text-text-muted">
                {crm.openDeals} open deal{crm.openDeals !== 1 ? "s" : ""} ·{" "}
                {crm.mqlCount} MQL · {crm.sqlCount} SQL
              </p>
              <Link href="/deals" className="mt-3 inline-block">
                <Btn variant="ghost" size="sm">
                  Open pipeline
                </Btn>
              </Link>
            </Panel>
          )}
        </div>
      </div>
    </div>
  );
}
