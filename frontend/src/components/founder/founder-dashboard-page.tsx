"use client";

import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useAuth } from "@/contexts/auth-context";
import type { FounderActivityItem, FounderDashboard } from "@/lib/types";
import { formatINR, formatRelativeTime } from "@/lib/format";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { Table } from "@/components/ui/table";
import { StatTrend } from "@/components/ui/stat-trend";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { KpiSkeleton, PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

type RagStatus = "green" | "amber" | "red";

function healthRag(score: number): RagStatus {
  if (score >= 75) return "green";
  if (score >= 50) return "amber";
  return "red";
}

const RAG_BADGE: Record<RagStatus, "success" | "warning" | "danger"> = {
  green: "success",
  amber: "warning",
  red: "danger",
};

const RAG_LABEL: Record<RagStatus, string> = {
  green: "Healthy",
  amber: "Watch",
  red: "At risk",
};

function RagBadge({ score }: { score: number }) {
  const rag = healthRag(score);
  return (
    <Badge variant={RAG_BADGE[rag]} size="sm" dot>
      {RAG_LABEL[rag]} · {score}
    </Badge>
  );
}

function ActivityFeed({ items }: { items: FounderActivityItem[] }) {
  if (!items.length) {
    return (
      <p className="py-6 text-center type-body text-text-muted">No recent team activity.</p>
    );
  }
  return (
    <ul className="space-y-2" aria-label="Team activity feed">
      {items.map((item, i) => (
        <li
          key={`${item.kind}-${item.at}-${i}`}
          className="rounded-card border border-divider bg-navy-deep/30 px-3 py-2"
        >
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="muted" size="sm">
              {item.kind}
            </Badge>
            {item.clientName && (
              <span className="type-caption text-accent-cyan">{item.clientName}</span>
            )}
            {item.at && (
              <span className="type-micro text-text-muted ml-auto">
                {formatRelativeTime(item.at)}
              </span>
            )}
          </div>
          <p className="mt-1 type-body text-text-secondary">{item.title}</p>
        </li>
      ))}
    </ul>
  );
}

export function FounderDashboardPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const { data, isLoading, isError, isFetching, refetch } = useQuery({
    queryKey: ["founder-dashboard"],
    queryFn: async () => {
      const { data: dash } = await api.get<FounderDashboard>("/clients/founder-dashboard", {
        params: { range: "30d" },
      });
      return dash;
    },
    enabled: user?.role === "founder",
  });

  if (user?.role !== "founder") {
    return (
      <EmptyState
        title="Founders only"
        description="The agency command center is available to founder accounts."
        action={
          <Link href="/">
            <Btn variant="primary">Back to dashboard</Btn>
          </Link>
        }
      />
    );
  }

  if (isLoading) {
    return (
      <div className="space-y-6" data-testid="founder-page">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <KpiSkeleton key={i} />
          ))}
        </div>
        <PanelSkeleton rows={8} />
      </div>
    );
  }

  if (isError) {
    return <QueryError onRetry={() => refetch()} />;
  }

  return (
    <div className="space-y-6" data-testid="founder-page">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="type-h1 text-text-primary">Founder command center</h1>
          <p className="mt-1 type-body text-text-muted">
            Agency-wide health — all clients, pipeline, invoices, and team activity
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Btn
            variant="ghost"
            size="sm"
            disabled={isFetching}
            onClick={() => {
              void refetch();
              void queryClient.invalidateQueries({ queryKey: ["founder-dashboard"] });
            }}
          >
            {isFetching ? "Refreshing…" : "Refresh"}
          </Btn>
          <Link href="/founder/readiness">
            <Btn variant="primary" size="sm">
              Setup & readiness
            </Btn>
          </Link>
        </div>
      </div>

      {data && (
        <>
          <div
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6"
            data-testid="founder-kpis"
          >
            <div className="glass-card p-4">
              <StatTrend label="Clients" value={data.clientCount} size="lg" />
            </div>
            <div className="glass-card p-4">
              <StatTrend label="Total pipeline" value={formatINR(data.totalPipelineValue)} size="lg" />
            </div>
            <div className="glass-card p-4">
              <StatTrend label="Active deals" value={data.totalActiveDeals} size="lg" />
            </div>
            <div className="glass-card p-4">
              <StatTrend
                label="Overdue invoices"
                value={data.totalOverdueInvoices}
                size="lg"
                hint={data.totalOverdueInvoices > 0 ? "Needs attention" : undefined}
              />
            </div>
            <div className="glass-card p-4">
              <StatTrend label="Pending approvals" value={data.totalPendingApprovals} size="lg" />
            </div>
            <div className="glass-card p-4">
              <StatTrend label="Avg health" value={data.avgHealthScore} size="lg" />
            </div>
          </div>

          <div className="grid gap-6 xl:grid-cols-3">
            <Panel
              className="xl:col-span-2"
              title="All clients"
              subtitle="Health (RAG), pipeline, and operational signals"
              action={
                <Link href="/clients" className="type-caption text-accent-cyan hover:underline">
                  Manage clients
                </Link>
              }
            >
              {data.clients.length === 0 ? (
                <EmptyState
                  title="No clients yet"
                  description="Create your first client to see agency health here."
                  action={
                    <Link href="/clients/setup">
                      <Btn variant="primary" size="sm">
                        Start setup wizard
                      </Btn>
                    </Link>
                  }
                  className="py-8"
                />
              ) : (
                <Table
                  data={data.clients}
                  keyFn={(r) => r.clientId}
                  stickyHeader
                  density="compact"
                  emptyMessage="No clients"
                  columns={[
                    {
                      key: "name",
                      header: "Client",
                      render: (r) => (
                        <Link
                          href={`/clients/profile?clientId=${r.clientId}`}
                          className="font-medium text-text-primary hover:text-accent-cyan"
                        >
                          {r.name}
                        </Link>
                      ),
                    },
                    {
                      key: "health",
                      header: "Health",
                      render: (r) => <RagBadge score={r.healthScore} />,
                    },
                    {
                      key: "churn",
                      header: "Churn risk",
                      render: (r) =>
                        r.churnRiskPct != null ? (
                          <span
                            className={cn(
                              "tabular-nums text-xs font-medium",
                              r.churnRiskPct >= 60
                                ? "text-status-red"
                                : r.churnRiskPct >= 35
                                  ? "text-status-amber"
                                  : "text-text-secondary"
                            )}
                            title={r.churnReasons?.join("; ")}
                          >
                            {r.churnRiskPct}% est.
                          </span>
                        ) : (
                          "—"
                        ),
                    },
                    {
                      key: "pipeline",
                      header: "Pipeline",
                      render: (r) => (
                        <span className="tabular-nums">
                          {formatINR(r.pipelineValue ?? 0, true)}
                        </span>
                      ),
                    },
                    {
                      key: "deals",
                      header: "Deals",
                      render: (r) => r.activeDeals ?? 0,
                    },
                    {
                      key: "overdue",
                      header: "Overdue",
                      render: (r) => (
                        <span
                          className={cn(
                            (r.overdueInvoices ?? 0) > 0 && "text-status-red font-medium"
                          )}
                        >
                          {r.overdueInvoices ?? 0}
                        </span>
                      ),
                    },
                    {
                      key: "approvals",
                      header: "Approvals",
                      render: (r) => r.pendingApprovals ?? 0,
                    },
                    {
                      key: "mrr",
                      header: "MRR",
                      render: (r) => formatINR(r.mrr, true),
                    },
                  ]}
                />
              )}
            </Panel>

            <Panel title="Team activity" subtitle="Latest across all clients">
              <ActivityFeed items={data.recentActivity} />
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
