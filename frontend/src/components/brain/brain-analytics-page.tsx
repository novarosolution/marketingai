"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { apiUrl } from "@/lib/api-base";
import { authHeaders } from "@/lib/auth-token";
import { useAuth } from "@/contexts/auth-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  BrainAnalyticsResponse,
  Client,
  Paginated,
  RangeKey,
} from "@/lib/types";
import { formatINR } from "@/lib/format";
import { AiPageShell } from "@/components/ai/ai-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { RangeToggle } from "@/components/ui/range-toggle";
import { Table } from "@/components/ui/table";
import { DashboardKpiCard } from "@/components/dashboard/dashboard-kpi-card";
import { CHART_PALETTE } from "@/components/charts/chart-theme";
import {
  ChartWrapper,
  LazyDonutChart,
  LazyLineChart,
} from "@/components/ui/chart-wrapper";

const RANGE_STORAGE_KEY = "novaro-brain-analytics-range";

function pct(n: number) {
  return `${n.toFixed(1)}%`;
}

export function BrainAnalyticsPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const isManager = user?.role === "founder" || user?.role === "manager";

  const [range, setRange] = useState<RangeKey>("30d");
  const [clientFilter, setClientFilter] = useState("");
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    const stored = localStorage.getItem(RANGE_STORAGE_KEY) as RangeKey | null;
    if (stored && ["7d", "30d", "90d", "6m"].includes(stored)) setRange(stored);
  }, []);

  const handleRangeChange = (next: RangeKey) => {
    setRange(next);
    localStorage.setItem(RANGE_STORAGE_KEY, next);
  };

  const analyticsQ = useQuery({
    queryKey: ["brain-analytics", range, clientFilter],
    queryFn: async () => {
      const { data } = await api.get<BrainAnalyticsResponse>("/brain/analytics", {
        params: { range, clientId: clientFilter || undefined },
      });
      return data;
    },
    enabled: isManager,
  });

  const clientsQ = useQuery({
    queryKey: ["clients-brain-analytics"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Client>>("/clients", { params: { pageSize: 100 } });
      return data.items;
    },
    enabled: isManager,
  });

  const data = analyticsQ.data;
  const summary = data?.summary;

  const brainVsExternalSeries = useMemo(() => {
    if (!data?.trend.length) return [];
    return [
      {
        key: "brainPct",
        name: "Brain hit rate %",
        color: CHART_PALETTE[0],
        data: data.trend.map((t) => ({ date: t.date, value: t.brainPct })),
      },
    ];
  }, [data?.trend]);

  const knowledgeSeries = useMemo(() => {
    if (!data?.trend.length) return [];
    return [
      {
        key: "knowledge",
        name: "Knowledge entries",
        color: CHART_PALETTE[2],
        data: data.trend.map((t) => ({ date: t.date, value: t.knowledgeEntries })),
      },
    ];
  }, [data?.trend]);

  const savingsSeries = useMemo(() => {
    if (!data?.trend.length) return [];
    return [
      {
        key: "savings",
        name: "Est. savings (₹)",
        color: CHART_PALETTE[4],
        data: data.trend.map((t) => ({ date: t.date, value: t.estimatedSavingsInr })),
      },
    ];
  }, [data?.trend]);

  const routeDonut = useMemo(() => {
    if (!summary) return [];
    return [
      { name: "Brain", value: summary.brainAnswered },
      { name: "External AI", value: summary.externalEscalated },
    ].filter((d) => d.value > 0);
  }, [summary]);

  const exportReport = async (format: "csv" | "json") => {
    setExporting(true);
    try {
      const qs = new URLSearchParams({ range, format });
      if (clientFilter) qs.set("clientId", clientFilter);
      const res = await fetch(apiUrl(`/api/brain/analytics/export?${qs}`), {
        credentials: "include",
        headers: authHeaders(),
      });
      if (!res.ok) throw new Error("Export failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `novaro-brain-analytics.${format}`;
      a.click();
      URL.revokeObjectURL(url);
      toast("Analytics exported", "success");
    } catch (e) {
      toast(getErrorMessage(e), "error");
    } finally {
      setExporting(false);
    }
  };

  if (!isManager) {
    return (
      <AiPageShell
        title="Brain Analytics & ROI"
        subtitle="Founder/manager access required"
        requireClient={false}
        showClientSwitcher={false}
      >
        <EmptyState
          title="Access restricted"
          description="Brain analytics is available to founders and managers only."
        />
      </AiPageShell>
    );
  }

  return (
    <AiPageShell
      testId="brain-analytics-page"
      title="Brain Analytics & ROI"
      subtitle="Knowledge growth, Brain hit rate, savings, acceptance, and gaps to teach next"
      requireClient={false}
      showClientSwitcher={false}
      action={
        <div className="flex flex-wrap items-center gap-2">
          <Link href="/brain">
            <Btn variant="ghost" className="text-xs">
              ← Brain admin
            </Btn>
          </Link>
          <Btn
            variant="ghost"
            className="text-xs"
            disabled={exporting}
            onClick={() => exportReport("csv")}
            data-testid="brain-analytics-export-csv"
          >
            {exporting ? "Exporting…" : "Export CSV"}
          </Btn>
          <Btn variant="ghost" className="text-xs" disabled={exporting} onClick={() => exportReport("json")}>
            Export JSON
          </Btn>
        </div>
      }
      toolbar={
        <div className="flex flex-wrap items-center gap-3">
          <RangeToggle value={range} onChange={handleRangeChange} aria-label="Analytics date range" />
          <select
            value={clientFilter}
            onChange={(e) => setClientFilter(e.target.value)}
            className="rounded-full border border-border-hairline bg-navy-deep/60 px-3 py-1.5 text-xs"
            data-testid="brain-analytics-client-filter"
          >
            <option value="">All clients</option>
            {(clientsQ.data ?? []).map((c) => (
              <option key={c._id} value={c._id}>
                {c.name}
              </option>
            ))}
          </select>
          {data && (
            <span className="text-[10px] text-text-muted">
              {data.dateFrom} → {data.dateTo}
            </span>
          )}
        </div>
      }
    >
      {analyticsQ.isLoading ? (
        <p className="text-sm text-text-muted">Loading analytics…</p>
      ) : analyticsQ.isError ? (
        <QueryError onRetry={() => analyticsQ.refetch()} />
      ) : data && summary ? (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <DashboardKpiCard
              label="Knowledge entries"
              value={summary.knowledgeEntries}
              testId="kpi-knowledge"
            />
            <DashboardKpiCard
              label="Answered by Brain"
              value={summary.brainPct}
              format={(n) => pct(n)}
              suffix=""
              testId="kpi-brain-pct"
            />
            <DashboardKpiCard
              label="External calls saved"
              value={summary.externalCallsSaved}
              testId="kpi-calls-saved"
            />
            <DashboardKpiCard
              label="Est. money saved"
              value={summary.estimatedSavingsInr}
              format={formatINR}
              testId="kpi-savings"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-sm">
            <MiniStat label="Escalated to external AI" value={pct(summary.escalatedPct)} sub={`${summary.externalEscalated} calls`} />
            <MiniStat label="Avg acceptance rate" value={pct(summary.avgAcceptanceRate)} sub={`${summary.feedbackCount} feedback signals`} />
            <MiniStat label="Total AI interactions" value={String(summary.totalInteractions)} sub={`${summary.externalCalls} external`} />
            <MiniStat label="Brain answers" value={String(summary.brainAnswered)} sub="In selected range" />
          </div>

          <div className="grid gap-4 lg:grid-cols-12">
            <ChartWrapper
              title="Brain hit rate over time"
              subtitle="% of questions answered from stored knowledge"
              className="lg:col-span-8"
            >
              <LazyLineChart series={brainVsExternalSeries} valueFormatter={(v) => `${v}%`} />
            </ChartWrapper>
            <ChartWrapper title="Brain vs external" subtitle="Interaction split" className="lg:col-span-4">
              {routeDonut.length ? (
                <LazyDonutChart data={routeDonut} height={240} />
              ) : (
                <p className="text-sm text-text-muted py-8 text-center">No interactions in range</p>
              )}
            </ChartWrapper>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <ChartWrapper title="Knowledge base growth" subtitle="Cumulative entries">
              <LazyLineChart series={knowledgeSeries} />
            </ChartWrapper>
            <ChartWrapper title="Estimated savings (₹)" subtitle={`₹0.45 per Brain hit · ${range}`}>
              <LazyLineChart series={savingsSeries} valueFormatter={(v) => formatINR(v)} />
            </ChartWrapper>
          </div>

          <div className="grid gap-4 lg:grid-cols-12">
            <Panel title="Acceptance by feature" subtitle="Thumbs-up + edits vs rejections" className="lg:col-span-6">
              {data.acceptanceByFeature.length ? (
                <Table
                  data={data.acceptanceByFeature}
                  keyFn={(r) => r.feature}
                  columns={[
                    { key: "feature", header: "Feature", render: (r) => <span className="capitalize">{r.feature}</span> },
                    { key: "rate", header: "Acceptance", render: (r) => <span className="text-status-green">{(r.acceptanceRate * 100).toFixed(0)}%</span> },
                    { key: "total", header: "Signals", render: (r) => r.total },
                  ]}
                />
              ) : (
                <p className="text-xs text-text-muted">No feedback in this range yet.</p>
              )}
            </Panel>
            <Panel title="Acceptance by model" subtitle="Provider + model" className="lg:col-span-6">
              {data.acceptanceByModel.length ? (
                <Table
                  data={data.acceptanceByModel}
                  keyFn={(r) => `${r.provider}-${r.model}`}
                  columns={[
                    {
                      key: "model",
                      header: "Model",
                      render: (r) => (
                        <span>
                          {r.provider}
                          {r.model ? ` · ${r.model}` : ""}
                        </span>
                      ),
                    },
                    { key: "rate", header: "Acceptance", render: (r) => <span className="text-status-green">{(r.acceptanceRate * 100).toFixed(0)}%</span> },
                    { key: "total", header: "Signals", render: (r) => r.total },
                  ]}
                />
              ) : (
                <p className="text-xs text-text-muted">No model feedback in range.</p>
              )}
            </Panel>
          </div>

          <div className="grid gap-4 lg:grid-cols-12">
            <Panel title="Avg response time by source" subtitle="Brain vs external providers" className="lg:col-span-5">
              {data.latencyBySource.length ? (
                <ul className="space-y-2 text-sm">
                  {data.latencyBySource.map((r) => (
                    <li key={r.source} className="flex justify-between gap-2 rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2">
                      <span className="text-text-secondary capitalize">{r.source.replace(/_/g, " ")}</span>
                      <span className="text-text-muted">
                        {r.avgLatencyMs.toFixed(0)} ms · {r.count}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-text-muted">No latency data in range.</p>
              )}
            </Panel>
            <Panel
              title="Knowledge gaps"
              subtitle="Topics that still escalate — teach these next"
              className="lg:col-span-7"
            >
              {data.knowledgeGaps.length ? (
                <Table
                  data={data.knowledgeGaps}
                  keyFn={(r) => r.feature}
                  columns={[
                    { key: "feature", header: "Task / feature", render: (r) => <span className="capitalize font-medium">{r.feature}</span> },
                    { key: "esc", header: "Escalations", render: (r) => r.escalations },
                    { key: "pct", header: "Share", render: (r) => `${r.escalationPct}%` },
                    {
                      key: "action",
                      header: "",
                      render: (r) => (
                        <Link href={`/brain?feature=${encodeURIComponent(r.feature)}`} className="text-[10px] text-accent-cyan hover:underline">
                          Teach →
                        </Link>
                      ),
                    },
                  ]}
                />
              ) : (
                <p className="text-xs text-text-muted">No escalations — Brain is covering this range well.</p>
              )}
            </Panel>
          </div>

          <Panel title="Per-client breakdown" subtitle="Brain performance and savings by client">
            {data.byClient.length ? (
              <Table
                data={data.byClient}
                keyFn={(r) => r.clientId ?? "team"}
                columns={[
                  { key: "name", header: "Client", render: (r) => r.clientName },
                  { key: "ix", header: "Interactions", render: (r) => r.interactions },
                  { key: "brain", header: "Brain %", render: (r) => pct(r.brainPct) },
                  { key: "know", header: "Knowledge", render: (r) => r.knowledgeEntries },
                  { key: "save", header: "Est. savings", render: (r) => formatINR(r.estimatedSavingsInr) },
                ]}
              />
            ) : (
              <p className="text-xs text-text-muted">No client-scoped interactions in range.</p>
            )}
          </Panel>
        </div>
      ) : null}
    </AiPageShell>
  );
}

function MiniStat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-card border border-border-hairline bg-navy-deep/40 p-3">
      <p className="text-[10px] uppercase tracking-wide text-text-muted">{label}</p>
      <p className="text-lg font-semibold text-text-primary mt-0.5">{value}</p>
      {sub && <p className="text-[10px] text-text-muted mt-0.5">{sub}</p>}
    </div>
  );
}
