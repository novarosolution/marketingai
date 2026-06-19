"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { liveQueryOptions } from "@/lib/live-polling";
import { formatINR, formatNumber, formatRelativeTime } from "@/lib/format";
import type {
  Campaign,
  ChannelsResponse,
  Insight,
  OverviewResponse,
  Paginated,
  RangeKey,
  Task,
  TeamFeedItem,
  TimeseriesResponse,
} from "@/lib/types";
import { useClient } from "@/contexts/client-context";
import { KpiCard } from "@/components/ui/kpi-card";
import { Panel } from "@/components/ui/panel";
import { Chip } from "@/components/ui/chip";
import { Btn } from "@/components/ui/btn";
import { Table } from "@/components/ui/table";
import { LiveBadge } from "@/components/ui/live-badge";
import { DownloadReportBtn } from "@/components/ui/download-report-btn";
import { AiBriefingPanel } from "@/components/ai/ai-briefing-panel";
import { RangeToggle } from "@/components/ui/range-toggle";
import { QueryError } from "@/components/ui/query-error";
import { EmptyState } from "@/components/ui/empty-state";
import { CHART_COLORS } from "@/components/charts/chart-theme";
import {
  ChartSkeleton,
  KpiSkeleton,
  PanelSkeleton,
} from "@/components/ui/skeleton";

const LineChart = dynamic(
  () =>
    import("@/components/charts/line-chart").then((m) => ({
      default: m.LineChart,
    })),
  { ssr: false, loading: () => <ChartSkeleton /> }
);

const DonutChart = dynamic(
  () =>
    import("@/components/charts/donut-chart").then((m) => ({
      default: m.DonutChart,
    })),
  { ssr: false, loading: () => <ChartSkeleton /> }
);

const RANGE_STORAGE_KEY = "novaro-dashboard-range";

const QUICK_ACTIONS = [
  { href: "/campaigns", label: "New campaign", desc: "Brief + launch" },
  { href: "/contacts", label: "Add contact", desc: "CRM lead" },
  { href: "/tasks", label: "Create task", desc: "Assign work" },
  { href: "/strategist", label: "Ask AI", desc: "Strategist chat" },
] as const;

function BudgetBar({
  spend,
  budget,
  spendVsBudget,
}: {
  spend: number;
  budget: number;
  spendVsBudget: number;
}) {
  const pct = Math.min(Math.max(spendVsBudget, 0), 100);
  const over = spendVsBudget > 100;
  return (
    <div className="rounded-card border border-border-hairline bg-navy-deep/40 px-4 py-3">
      <div className="flex items-center justify-between text-xs text-text-muted">
        <span>Monthly budget</span>
        <span>
          {formatINR(spend)} / {formatINR(budget)}
        </span>
      </div>
      <div className="mt-2 h-2 overflow-hidden rounded-full bg-navy-base">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${Math.min(pct, 100)}%` }}
          transition={{ duration: 0.6, ease: "easeOut" }}
          className={
            over
              ? "h-full rounded-full bg-gradient-to-r from-status-amber to-status-red"
              : "h-full rounded-full bg-gradient-to-r from-accent-cyan to-accent-royal"
          }
        />
      </div>
      {over && (
        <p className="mt-1.5 text-xs text-status-amber">
          {spendVsBudget.toFixed(0)}% of budget — review spend in Ads
        </p>
      )}
    </div>
  );
}

function feedLink(item: TeamFeedItem): string {
  if (item.kind === "task" && item.meta.taskId) return `/tasks`;
  if (item.kind === "approval") return `/settings`;
  return "/tasks";
}

export function DashboardPage() {
  const { client, clientId, loading: clientLoading } = useClient();
  const [range, setRange] = useState<RangeKey>("30d");

  useEffect(() => {
    const stored = localStorage.getItem(RANGE_STORAGE_KEY) as RangeKey | null;
    if (stored && ["7d", "30d", "90d", "6m"].includes(stored)) {
      setRange(stored);
    }
  }, []);

  const handleRangeChange = (next: RangeKey) => {
    setRange(next);
    localStorage.setItem(RANGE_STORAGE_KEY, next);
  };

  const {
    data: overview,
    isLoading: overviewLoading,
    isFetching: overviewFetching,
    isError: overviewError,
    refetch: refetchOverview,
  } = useQuery({
    queryKey: ["overview", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<OverviewResponse>("/analytics/overview", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: !!clientId,
    ...liveQueryOptions,
  });

  const {
    data: leadsSeries,
    isLoading: leadsLoading,
    isError: leadsError,
    refetch: refetchLeads,
  } = useQuery({
    queryKey: ["timeseries", clientId, "leads", range],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>(
        "/analytics/timeseries",
        { params: { clientId, metric: "leads", range } }
      );
      return data;
    },
    enabled: !!clientId,
    ...liveQueryOptions,
  });

  const {
    data: revenueSeries,
    isLoading: revenueLoading,
    isError: revenueError,
    refetch: refetchRevenue,
  } = useQuery({
    queryKey: ["timeseries", clientId, "revenue", range],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>(
        "/analytics/timeseries",
        { params: { clientId, metric: "revenue", range } }
      );
      return data;
    },
    enabled: !!clientId,
    ...liveQueryOptions,
  });

  const { data: channels, isLoading: channelsLoading } = useQuery({
    queryKey: ["analytics", "channels", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<ChannelsResponse>("/analytics/channels", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: !!clientId,
    ...liveQueryOptions,
  });

  const { data: insights, isLoading: insightsLoading } = useQuery({
    queryKey: ["insights", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Insight>>("/insights", {
        params: { clientId, pageSize: 6 },
      });
      return data.items;
    },
    enabled: !!clientId,
    ...liveQueryOptions,
  });

  const { data: campaigns, isLoading: campaignsLoading } = useQuery({
    queryKey: ["campaigns", "active", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Campaign>>("/campaigns", {
        params: { clientId, pageSize: 20 },
      });
      return data.items.filter((c) =>
        ["live", "optimizing"].includes(c.status)
      );
    },
    enabled: !!clientId,
    ...liveQueryOptions,
  });

  const { data: tasksDue } = useQuery({
    queryKey: ["tasks", "due", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Task>>("/tasks", {
        params: { clientId, pageSize: 50 },
      });
      const now = new Date();
      const week = new Date(now);
      week.setDate(week.getDate() + 7);
      return data.items
        .filter(
          (t) =>
            t.status !== "done" &&
            t.status !== "cancelled" &&
            t.due &&
            new Date(t.due) <= week
        )
        .slice(0, 5);
    },
    enabled: !!clientId,
    ...liveQueryOptions,
  });

  const { data: teamFeed, isLoading: feedLoading } = useQuery({
    queryKey: ["team-feed", clientId],
    queryFn: async () => {
      const { data } = await api.get<{ items: TeamFeedItem[] }>("/team-feed", {
        params: { clientId, limit: 8 },
      });
      return data.items;
    },
    enabled: !!clientId,
    ...liveQueryOptions,
  });

  const chartLoading = leadsLoading || revenueLoading;
  const chartError = leadsError || revenueError;
  const kpisLoading = clientLoading || overviewLoading;
  const isLive = !!clientId && (overviewFetching || !overviewLoading);

  if (!clientLoading && !clientId) {
    return (
      <EmptyState
        title="No client selected"
        description="Choose a client from the top bar to view their dashboard."
        action={
          <Link href="/clients">
            <Btn variant="primary">Manage clients</Btn>
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-6" data-testid="dashboard-page">
      {client && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-wrap items-center gap-3"
        >
          <div className="flex flex-wrap items-center gap-2 text-sm text-text-muted">
            <span>
              Viewing{" "}
              <span className="font-medium text-text-secondary">
                {client.name}
              </span>
            </span>
            <LiveBadge active={isLive} />
            {overview?.dataSource && (
              <span className="rounded-full bg-navy-base px-2 py-0.5 text-[10px] uppercase tracking-wide text-text-muted">
                {overview.dataSource} data
              </span>
            )}
          </div>
          <RangeToggle
            value={range}
            onChange={handleRangeChange}
            className="sm:ml-2"
          />
          <DownloadReportBtn
            clientId={client._id}
            clientName={client.name}
            range={range}
            className="ml-auto text-xs"
          />
        </motion.div>
      )}

      {/* Quick actions */}
      <div
        className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"
        data-testid="dashboard-quick-actions"
      >
        {QUICK_ACTIONS.map((action, i) => (
          <motion.div
            key={action.href}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.05 }}
          >
            <Link
              href={action.href}
              className="group flex flex-col rounded-card-lg border border-border-hairline bg-navy-base/40 px-4 py-3 transition-colors hover:border-accent-cyan/30 hover:bg-navy-base/70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan"
            >
              <span className="text-sm font-medium text-text-primary group-hover:text-accent-cyan">
                {action.label}
              </span>
              <span className="text-xs text-text-muted">{action.desc}</span>
            </Link>
          </motion.div>
        ))}
      </div>

      {/* KPI row */}
      <div
        className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
        data-testid="dashboard-kpis"
      >
        {overviewError ? (
          <div className="col-span-full">
            <QueryError onRetry={() => refetchOverview()} />
          </div>
        ) : kpisLoading ? (
          Array.from({ length: 4 }).map((_, i) => <KpiSkeleton key={i} />)
        ) : (
          overview && (
            <>
              <KpiCard
                index={0}
                label="ROAS"
                value={overview.kpis.roas}
                format={(n) => `${n.toFixed(2)}x`}
                delta={overview.deltas.roas}
              />
              <KpiCard
                index={1}
                label="Leads"
                value={overview.kpis.leads}
                format={formatNumber}
                delta={overview.deltas.leads}
              />
              <KpiCard
                index={2}
                label="Conversion Rate"
                value={overview.kpis.conversionRate}
                format={(n) => `${n.toFixed(1)}`}
                suffix="%"
                delta={overview.deltas.conversionRate}
              />
              <KpiCard
                index={3}
                label="Spend vs Budget"
                value={overview.kpis.spendVsBudget}
                format={(n) => `${n.toFixed(0)}`}
                suffix="%"
                delta={overview.deltas.spend}
              />
            </>
          )
        )}
      </div>

      {overview && !kpisLoading && (
        <BudgetBar
          spend={overview.kpis.spend}
          budget={overview.kpis.budget}
          spendVsBudget={overview.kpis.spendVsBudget}
        />
      )}

      <AiBriefingPanel />

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          {chartError ? (
            <QueryError
              onRetry={() => {
                refetchLeads();
                refetchRevenue();
              }}
            />
          ) : chartLoading ? (
            <ChartSkeleton />
          ) : (
            <Panel
              title="Leads & Revenue"
              subtitle={`Last ${range} daily trend`}
              action={
                <Link
                  href="/analytics"
                  className="text-xs text-accent-cyan hover:underline"
                >
                  Full analytics
                </Link>
              }
            >
              <LineChart
                series={[
                  {
                    key: "leads",
                    name: "Leads",
                    color: CHART_COLORS.cyan,
                    data: leadsSeries?.series ?? [],
                  },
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

          {campaignsLoading ? (
            <PanelSkeleton rows={5} />
          ) : (
            <Panel
              title="Active Campaigns"
              subtitle="Live and optimizing campaigns"
              action={
                <Link
                  href="/campaigns"
                  className="text-xs text-accent-cyan hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan focus-visible:ring-offset-2 focus-visible:ring-offset-navy-deep rounded"
                >
                  View all
                </Link>
              }
            >
              <Table<Campaign>
                data={campaigns ?? []}
                keyFn={(c) => c._id}
                emptyMessage="No active campaigns"
                emptyAction={
                  <Link href="/campaigns">
                    <Btn variant="ghost" className="text-xs">
                      Create campaign
                    </Btn>
                  </Link>
                }
                columns={[
                  {
                    key: "name",
                    header: "Campaign",
                    render: (c) => (
                      <Link
                        href="/campaigns"
                        className="font-medium text-text-primary hover:text-accent-cyan"
                      >
                        {c.name}
                      </Link>
                    ),
                  },
                  {
                    key: "channel",
                    header: "Channel",
                    render: (c) => (
                      <span className="capitalize">{c.channel}</span>
                    ),
                  },
                  {
                    key: "status",
                    header: "Status",
                    render: (c) => (
                      <Chip
                        variant={
                          c.status as "live" | "optimizing" | "draft" | "ended"
                        }
                      />
                    ),
                  },
                  {
                    key: "spend",
                    header: "Spend",
                    render: (c) => formatINR(c.spend),
                  },
                  {
                    key: "roas",
                    header: "ROAS",
                    render: (c) => `${c.kpis.roas.toFixed(2)}x`,
                  },
                  {
                    key: "leads",
                    header: "Leads",
                    render: (c) => formatNumber(c.kpis.leads),
                  },
                ]}
              />
            </Panel>
          )}
        </div>

        <div className="space-y-6">
          {channelsLoading ? (
            <ChartSkeleton />
          ) : channels && channels.channels.length > 0 ? (
            <Panel title="Channel mix" subtitle={`Spend share · ${range}`}>
              <DonutChart
                data={channels.channels.map((c) => ({
                  name: c.channel,
                  value: c.spend,
                }))}
                height={160}
              />
              <ul className="mt-2 space-y-1">
                {channels.channels.slice(0, 4).map((c) => (
                  <li
                    key={c.channel}
                    className="flex justify-between text-xs text-text-muted"
                  >
                    <span className="capitalize">{c.channel}</span>
                    <span>{formatINR(c.spend, true)}</span>
                  </li>
                ))}
              </ul>
            </Panel>
          ) : null}

          {insightsLoading ? (
            <PanelSkeleton rows={5} />
          ) : (
            <Panel
              title="AI Insights"
              subtitle="Auto-refreshes every 45s"
              className="h-full"
              action={
                <Link href="/strategist" className="text-xs text-accent-cyan">
                  Ask AI
                </Link>
              }
            >
              <ul className="space-y-3" aria-live="polite">
                {(insights ?? []).map((insight, i) => (
                  <motion.li
                    key={insight._id}
                    initial={{ opacity: 0, x: 8 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: i * 0.06 }}
                  >
                    <Link
                      href="/strategist"
                      className="block rounded-card border border-border-hairline bg-navy-deep/40 p-3 transition-colors hover:border-accent-cyan/30"
                    >
                      <Chip variant={insight.type} className="mb-2" />
                      <p className="text-sm leading-relaxed text-text-secondary">
                        {insight.text}
                      </p>
                    </Link>
                  </motion.li>
                ))}
                {(insights ?? []).length === 0 && (
                  <EmptyState
                    title="No insights yet"
                    description="Run Analyze from AI Strategist or generate a daily briefing."
                    action={
                      <Link href="/strategist">
                        <Btn variant="ghost" className="text-xs">
                          Open Strategist
                        </Btn>
                      </Link>
                    }
                    className="py-8"
                  />
                )}
              </ul>
            </Panel>
          )}

          <Panel
            title="Tasks due soon"
            subtitle="Next 7 days"
            action={
              <Link href="/tasks" className="text-xs text-accent-cyan">
                All tasks
              </Link>
            }
          >
            {(tasksDue ?? []).length === 0 ? (
              <p className="py-4 text-center text-sm text-text-muted">
                No upcoming tasks
              </p>
            ) : (
              <ul className="space-y-2">
                {tasksDue!.map((t) => (
                  <li key={t._id}>
                    <Link
                      href="/tasks"
                      className="flex items-start justify-between gap-2 rounded-card border border-border-hairline bg-navy-deep/30 px-3 py-2 text-sm hover:border-accent-cyan/30"
                    >
                      <span className="text-text-secondary">{t.title}</span>
                      <Chip
                        variant={
                          t.priority === "urgent"
                            ? "act"
                            : t.priority === "high"
                              ? "warn"
                              : "draft"
                        }
                        label={t.priority}
                        className="shrink-0 text-[10px]"
                      />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Panel>

          <Panel
            title="Team activity"
            subtitle="Recent updates"
            action={
              <Link href="/tasks" className="text-xs text-accent-cyan">
                View tasks
              </Link>
            }
          >
            {feedLoading ? (
              <PanelSkeleton rows={4} />
            ) : (teamFeed ?? []).length === 0 ? (
              <p className="py-4 text-center text-sm text-text-muted">
                No recent activity
              </p>
            ) : (
              <ul className="space-y-2">
                {teamFeed!.map((item, i) => (
                  <li key={`${item.kind}-${i}`}>
                    <Link
                      href={feedLink(item)}
                      className="block rounded-card border border-border-hairline bg-navy-deep/30 px-3 py-2 text-xs hover:border-accent-cyan/30"
                    >
                      <p className="font-medium text-text-secondary">
                        {item.title}
                      </p>
                      {item.at && (
                        <p className="mt-0.5 text-[10px] text-text-muted">
                          {formatRelativeTime(item.at)}
                        </p>
                      )}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
}
