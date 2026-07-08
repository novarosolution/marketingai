"use client";

import Link from "next/link";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useAuth } from "@/contexts/auth-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  AdAccount,
  AdCampaign,
  AdSet,
  AdsOptimizeResponse,
  ContextUsedSummary,
  Insight,
  OverviewResponse,
  Paginated,
  PacingAlert,
  AdForecastPrediction,
  RangeKey,
  TimeseriesResponse,
} from "@/lib/types";
import { formatINR, formatNumber } from "@/lib/format";
import { AnalyzePageShell } from "@/components/analyze/analyze-page-shell";
import { Panel } from "@/components/ui/panel";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { Btn } from "@/components/ui/btn";
import { Chip } from "@/components/ui/chip";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { useConfirm } from "@/components/ui/modal";
import { RangeToggle } from "@/components/ui/range-toggle";
import { ChartWrapper, LazyLineChart } from "@/components/ui/chart-wrapper";
import { DashboardKpiCard } from "@/components/dashboard/dashboard-kpi-card";
import { DashboardInsightNote } from "@/components/charts/dashboard-insight-note";
import { alignPriorSeries } from "@/lib/chart-export";
import { CHART_COLORS, CHART_HEX } from "@/components/charts/chart-theme";
import { cn } from "@/lib/cn";
import { PredictionCard } from "@/components/predictions/prediction-card";

const TABS = ["Campaigns", "Pacing", "Optimization"] as const;

function PacingBar({ pct, status }: { pct: number; status: string }) {
  const color =
    status === "overspending"
      ? "bg-status-red"
      : status === "underspending"
        ? "bg-status-amber"
        : "bg-status-green";
  return (
    <div className="w-full">
      <div className="flex justify-between text-[10px] text-text-muted mb-1">
        <span>Pacing</span>
        <span>{pct}%</span>
      </div>
      <div className="h-2 rounded-full bg-navy-deep/80 overflow-hidden">
        <div
          className={cn("h-full rounded-full transition-all", color)}
          style={{ width: `${Math.min(pct, 150)}%` }}
        />
      </div>
    </div>
  );
}

export function AdsPage() {
  const { clientId } = useClient();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const isManager = user?.role === "founder" || user?.role === "manager";

  const [tab, setTab] = useState<(typeof TABS)[number]>("Campaigns");
  const [expandedCamp, setExpandedCamp] = useState<string | null>(null);
  const [optimizeSummary, setOptimizeSummary] = useState("");
  const [optimizeContextUsed, setOptimizeContextUsed] = useState<ContextUsedSummary | null>(null);
  const [range, setRange] = useState<RangeKey>("30d");
  const [spendCompare, setSpendCompare] = useState(false);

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

  const spendTsQ = useQuery({
    queryKey: ["timeseries", clientId, "spend", range, spendCompare],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>("/analytics/timeseries", {
        params: { clientId, metric: "spend", range, includePrior: spendCompare },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const { data: accounts } = useQuery({
    queryKey: ["ad-accounts", clientId],
    queryFn: async () => {
      const { data } = await api.get<AdAccount[]>("/ads/accounts", { params: { clientId } });
      return data;
    },
    enabled: !!clientId,
  });

  const { data: campaigns, isLoading: campLoading, isError: campError, refetch: refetchCampaigns } = useQuery({
    queryKey: ["ad-campaigns", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AdCampaign>>("/ads/campaigns", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Campaigns",
  });

  const { data: adSets } = useQuery({
    queryKey: ["ad-sets", clientId, expandedCamp],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AdSet>>("/ads/ad-sets", {
        params: { clientId, campaignId: expandedCamp, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId && !!expandedCamp,
  });

  const { data: pacingAlerts, isLoading: pacingLoading, isError: pacingError, refetch: refetchPacing } = useQuery({
    queryKey: ["ads-pacing", clientId],
    queryFn: async () => {
      const { data } = await api.get<PacingAlert[]>("/ads/pacing", { params: { clientId } });
      return data;
    },
    enabled: !!clientId && tab === "Pacing",
  });

  const { data: adsForecast, isLoading: adsForecastLoading } = useQuery({
    queryKey: ["predictions", "ads", clientId],
    queryFn: async () => {
      const { data } = await api.get<AdForecastPrediction>("/predictions/ads", {
        params: { clientId, includeNarrative: true },
      });
      return data;
    },
    enabled: !!clientId && tab === "Pacing",
  });

  const { data: queue, isLoading: queueLoading } = useQuery({
    queryKey: ["ads-optimization-queue", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Insight>>("/insights", {
        params: {
          clientId,
          approvalStatus: "pending",
          category: "ads_optimizer",
          pageSize: 20,
        },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Optimization",
  });

  const pacingByCampaign = useMemo(() => {
    const map = new Map<string, PacingAlert>();
    for (const a of pacingAlerts || []) {
      if (a.entityType === "campaign") map.set(a.entityId, a);
    }
    return map;
  }, [pacingAlerts]);

  const syncAds = useMutation({
    mutationFn: async () => {
      const { data } = await api.post("/ads/sync", null, { params: { clientId } });
      return data;
    },
    onSuccess: (data) => {
      toast(`Synced ${data.campaigns ?? 0} campaigns`, "success");
      queryClient.invalidateQueries({ queryKey: ["ad-campaigns", clientId] });
      queryClient.invalidateQueries({ queryKey: ["ads-pacing", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const optimize = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<AdsOptimizeResponse>("/ai/ads/optimize", {
        clientId,
        focus: "roas",
      });
      return data;
    },
    onSuccess: (data) => {
      setOptimizeSummary(data.summary);
      setOptimizeContextUsed(data.contextUsed ?? null);
      toast(`Created ${data.insightIds.length} optimization proposals`, "success");
      queryClient.invalidateQueries({ queryKey: ["ads-optimization-queue", clientId] });
      setTab("Optimization");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const approveInsight = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/insights/${id}/approve`, { note: "Approved from Ads Manager" });
    },
    onSuccess: () => {
      toast("Approved — ready to execute", "success");
      queryClient.invalidateQueries({ queryKey: ["ads-optimization-queue", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const rejectInsight = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/insights/${id}/reject`, { note: "Rejected from Ads Manager" });
    },
    onSuccess: () => {
      toast("Proposal rejected", "success");
      queryClient.invalidateQueries({ queryKey: ["ads-optimization-queue", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const executeInsight = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/insights/${id}/execute`, { confirm: true });
    },
    onSuccess: () => {
      toast("Optimization applied", "success");
      queryClient.invalidateQueries({ queryKey: ["ads-optimization-queue", clientId] });
      queryClient.invalidateQueries({ queryKey: ["ad-campaigns", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const pauseCampaign = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/ads/campaigns/${id}/pause`, { confirm: true });
    },
    onSuccess: () => {
      toast("Campaign paused", "success");
      queryClient.invalidateQueries({ queryKey: ["ad-campaigns", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handlePause = async (camp: AdCampaign) => {
    const ok = await confirm({
      title: "Pause campaign?",
      message: `This will pause "${camp.name}" on ${camp.provider}. Live spend will stop.`,
      confirmLabel: "Pause",
    });
    if (ok) pauseCampaign.mutate(camp._id);
  };

  const handleExecute = async (id: string) => {
    const ok = await confirm({
      title: "Apply optimization?",
      message:
        "This will push the approved change to Meta/Google. This cannot be undone automatically.",
      confirmLabel: "Apply",
    });
    if (ok) executeInsight.mutate(id);
  };

  return (
    <AnalyzePageShell
      testId="ads-page"
      title="Ads"
      subtitle="Ad accounts, campaigns, pacing insights, and AI optimization"
      action={
        <div className="flex gap-2">
          <Btn
            variant="ghost"
            data-testid="ads-sync-btn"
            onClick={() => syncAds.mutate()}
            disabled={syncAds.isPending}
          >
            {syncAds.isPending ? "Syncing…" : "Sync from Meta/Google"}
          </Btn>
          <Btn data-testid="ads-ai-optimize-btn" onClick={() => optimize.mutate()} disabled={optimize.isPending}>
            {optimize.isPending ? "Analyzing…" : "AI Optimize"}
          </Btn>
        </div>
      }
      toolbar={
        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-full border border-border-hairline bg-navy-deep/60 p-0.5">
            {TABS.map((t) => (
              <button
                key={t}
                type="button"
                data-testid={`ads-tab-${t.toLowerCase()}`}
                onClick={() => setTab(t)}
                className={cn(
                  "interactive rounded-full px-3 py-1.5 type-caption",
                  tab === t ? "bg-accent-royal/20 text-text-primary" : "text-text-muted"
                )}
              >
                {t}
              </button>
            ))}
          </div>
          <RangeToggle value={range} onChange={setRange} />
        </div>
      }
    >
      {!!accounts?.length && (
        <div className="flex flex-wrap gap-2">
          {accounts.map((a) => (
            <div
              key={a._id}
              className="rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 type-caption"
            >
              <span className="font-medium text-text-primary">{a.name}</span>
              <span className="text-text-muted ml-2 capitalize">{a.provider}</span>
            </div>
          ))}
        </div>
      )}

      {overviewQ.data && (
        <>
          <DashboardInsightNote range={range} overview={overviewQ.data} autoAi={false} />
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <DashboardKpiCard
              label="Spend"
              value={overviewQ.data.kpis.spend}
              format={(n) => formatINR(n, true)}
              delta={overviewQ.data.deltas.spend}
              higherIsBetter={false}
              sparkline={spendTsQ.data?.series}
              sparkColor={CHART_COLORS.amber}
              testId="ads-kpi-spend"
            />
            <DashboardKpiCard
              label="ROAS"
              value={overviewQ.data.kpis.roas}
              format={(n) => n.toFixed(2)}
              suffix="x"
              delta={overviewQ.data.deltas.roas}
              testId="ads-kpi-roas"
            />
            <DashboardKpiCard
              label="Leads"
              value={overviewQ.data.kpis.leads}
              format={formatNumber}
              delta={overviewQ.data.deltas.leads}
              testId="ads-kpi-leads"
            />
            <DashboardKpiCard
              label="Revenue"
              value={overviewQ.data.kpis.revenue}
              format={(n) => formatINR(n, true)}
              delta={overviewQ.data.deltas.revenue}
              testId="ads-kpi-revenue"
            />
          </div>
          <ChartWrapper
            title="Ad spend trend"
            subtitle={`Daily spend · ${range}`}
            loading={spendTsQ.isLoading}
            range={range}
            onRangeChange={setRange}
            compare={spendCompare}
            onCompareChange={setSpendCompare}
            showCompare
            exportFilename={`ads-spend-${range}`}
            exportData={(spendTsQ.data?.series ?? []).map((p) => ({
              label: p.date,
              value: p.value,
            }))}
          >
            {spendTsQ.isError ? (
              <QueryError onRetry={() => spendTsQ.refetch()} />
            ) : (
              <LazyLineChart
                series={[
                  {
                    key: "spend",
                    name: "Spend",
                    color: CHART_COLORS.amber,
                    data: spendTsQ.data?.series ?? [],
                  },
                  ...(spendCompare && spendTsQ.data?.priorSeries?.length
                    ? [
                        {
                          key: "prior",
                          name: "Prior period",
                          color: CHART_HEX.axis,
                          dashed: true,
                          data: alignPriorSeries(
                            spendTsQ.data.series,
                            spendTsQ.data.priorSeries
                          ),
                        },
                      ]
                    : []),
                ]}
                valueFormatter={(v) => formatINR(v, true)}
              />
            )}
          </ChartWrapper>
        </>
      )}

      {optimizeSummary && tab !== "Optimization" && (
        <div className="border-l-2 border-accent-cyan pl-3">
          <p className="text-sm text-text-secondary">{optimizeSummary}</p>
          <ContextUsedExpander contextUsed={optimizeContextUsed} />
        </div>
      )}

      {tab === "Campaigns" && (
        <Panel title="Platform campaigns">
          {campLoading ? (
            <PanelSkeleton />
          ) : campError ? (
            <QueryError onRetry={() => refetchCampaigns()} />
          ) : !campaigns?.length ? (
            <ModuleEmptyState
              preset="ads-empty"
              action={
                <Link href="/settings">
                  <Btn variant="primary">Connect ads</Btn>
                </Link>
              }
            />
          ) : (
            <div className="space-y-3">
              {campaigns.map((camp) => {
                const pacing = pacingByCampaign.get(camp._id);
                const expanded = expandedCamp === camp._id;
                return (
                  <div
                    key={camp._id}
                    className="rounded-card border border-border-hairline bg-navy-deep/40 overflow-hidden"
                  >
                    <button
                      type="button"
                      className="w-full text-left p-4"
                      onClick={() => setExpandedCamp(expanded ? null : camp._id)}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <div className="flex items-center gap-2">
                            <p className="font-medium text-text-primary">{camp.name}</p>
                            <Chip variant="draft" label={camp.provider} />
                            <Chip
                              variant={camp.status === "active" ? "live" : "ended"}
                              label={camp.status}
                            />
                          </div>
                          <p className="text-xs text-text-muted mt-1">
                            {camp.objective} · Daily {formatINR(camp.dailyBudget)}
                          </p>
                        </div>
                        <div className="grid grid-cols-4 gap-4 text-right text-sm">
                          <div>
                            <p className="text-text-muted text-[10px] uppercase">Spend</p>
                            <p className="font-medium">{formatINR(camp.spend)}</p>
                          </div>
                          <div>
                            <p className="text-text-muted text-[10px] uppercase">ROAS</p>
                            <p className="font-medium">{camp.roas.toFixed(1)}x</p>
                          </div>
                          <div>
                            <p className="text-text-muted text-[10px] uppercase">Conv.</p>
                            <p className="font-medium">{formatNumber(camp.conversions)}</p>
                          </div>
                          <div className="w-24">
                            {pacing ? (
                              <PacingBar
                                pct={pacing.pacing.pacingPct}
                                status={pacing.pacing.status}
                              />
                            ) : (
                              <PacingBar
                                pct={Math.round(
                                  (camp.spend / Math.max(camp.dailyBudget * 14, 1)) * 100
                                )}
                                status="on_track"
                              />
                            )}
                          </div>
                        </div>
                      </div>
                    </button>

                    {expanded && (
                      <div className="border-t border-border-hairline px-4 py-3 space-y-2">
                        {adSets?.map((set) => (
                          <div
                            key={set._id}
                            className="flex flex-wrap items-center justify-between gap-2 rounded-card bg-navy-base/40 px-3 py-2 text-sm"
                          >
                            <div>
                              <p className="font-medium">{set.name}</p>
                              <p className="text-xs text-text-muted">{set.targetingSummary}</p>
                            </div>
                            <div className="flex items-center gap-4 text-xs">
                              <span>{formatINR(set.spend)}</span>
                              <span>{set.roas.toFixed(1)}x ROAS</span>
                              <span>CPA {formatINR(set.cpa)}</span>
                              <Chip
                                variant={set.status === "active" ? "live" : "ended"}
                                label={set.status}
                              />
                            </div>
                          </div>
                        ))}
                        {isManager && camp.status === "active" && (
                          <Btn variant="ghost" className="mt-2" onClick={() => handlePause(camp)}>
                            Pause campaign
                          </Btn>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </Panel>
      )}

      {tab === "Pacing" && (
        <div className="space-y-4">
          {(adsForecastLoading || adsForecast) && (
            <Panel
              title="Spend forecast (7 days)"
              subtitle="Estimate from current daily spend rate"
              data-testid="ads-forecast-panel"
            >
              {adsForecastLoading ? (
                <PanelSkeleton rows={4} />
              ) : adsForecast ? (
                <div className="space-y-3">
                  <PredictionCard prediction={adsForecast} clientId={clientId!} />
                  {adsForecast.campaigns.length > 0 && (
                    <ul className="text-xs text-text-secondary space-y-1">
                      {adsForecast.campaigns.slice(0, 4).map((c) => (
                        <li key={c.entityId}>
                          {c.name}: ~{formatINR(c.forecastSpend7d)} · pacing {c.pacingPct}%
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ) : null}
            </Panel>
          )}
        <Panel title="Budget pacing alerts">
          {pacingLoading ? (
            <PanelSkeleton />
          ) : pacingError ? (
            <QueryError onRetry={() => refetchPacing()} />
          ) : !pacingAlerts?.length ? (
            <EmptyState title="On track" description="No overspend or underspend alerts." />
          ) : (
            <ul className="space-y-3">
              {pacingAlerts.map((alert) => (
                <li
                  key={`${alert.entityType}-${alert.entityId}`}
                  className={cn(
                    "rounded-card border p-4 text-sm",
                    alert.severity === "act"
                      ? "border-status-red/30 bg-status-red/10"
                      : "border-amber-500/30 bg-amber-500/10"
                  )}
                >
                  <p className="font-medium">{alert.name}</p>
                  <p className="text-text-secondary mt-1">{alert.message}</p>
                  <div className="mt-3 max-w-xs">
                    <PacingBar
                      pct={alert.pacing.pacingPct}
                      status={alert.pacing.status}
                    />
                  </div>
                  <p className="text-xs text-text-muted mt-2">
                    Expected {formatINR(alert.pacing.expectedSpend)} · Actual{" "}
                    {formatINR(alert.pacing.actualSpend)}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </Panel>
        </div>
      )}

      {tab === "Optimization" && (
        <Panel title="AI optimization queue">
          <p className="text-sm text-text-muted mb-4">
            Proposals require manager approval before any live changes are applied.
          </p>
          {optimizeSummary && (
            <div className="mb-4 border-l-2 border-accent-cyan pl-3">
              <p className="text-sm text-text-secondary">{optimizeSummary}</p>
              <AiFeedbackBar content={optimizeSummary} feature="ads_optimize" clientId={clientId} className="mt-2" />
              <ContextUsedExpander contextUsed={optimizeContextUsed} />
            </div>
          )}
          {queueLoading ? (
            <PanelSkeleton />
          ) : !queue?.length ? (
            <EmptyState
              title="Queue empty"
              description='Click "AI Optimize" to analyze ad sets and generate proposals.'
            />
          ) : (
            <ul className="space-y-3">
              {queue.map((item) => (
                <li
                  key={item._id}
                  className="rounded-card border border-border-hairline bg-navy-deep/40 p-4"
                >
                  <div className="flex items-start justify-between gap-2">
                    <Chip variant={item.type === "act" ? "act" : "warn"} label={item.type} />
                    {item.action?.kind && (
                      <span className="text-[10px] uppercase text-text-muted">
                        {item.action.kind} · {item.action.targetType}
                      </span>
                    )}
                  </div>
                  <p className="text-sm mt-2">{item.text}</p>
                  {isManager && (
                    <div className="flex flex-wrap gap-2 mt-3">
                      <Btn
                        variant="ghost"
                        onClick={() => rejectInsight.mutate(item._id)}
                        disabled={rejectInsight.isPending}
                      >
                        Reject
                      </Btn>
                      <Btn
                        variant="ghost"
                        onClick={() => approveInsight.mutate(item._id)}
                        disabled={approveInsight.isPending}
                      >
                        Approve
                      </Btn>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}

          {isManager && (
            <div className="mt-6 border-t border-border-hairline pt-4">
              <p className="text-sm font-medium mb-2">Approved — ready to execute</p>
              <ApprovedExecuteList clientId={clientId!} onExecute={handleExecute} />
            </div>
          )}
        </Panel>
      )}
    </AnalyzePageShell>
  );
}

function ApprovedExecuteList({
  clientId,
  onExecute,
}: {
  clientId: string;
  onExecute: (id: string) => void;
}) {
  const { data } = useQuery({
    queryKey: ["ads-approved-queue", clientId],
    queryFn: async () => {
      const { data: res } = await api.get<Paginated<Insight>>("/insights", {
        params: {
          clientId,
          approvalStatus: "approved",
          category: "ads_optimizer",
          pageSize: 10,
        },
      });
      return res.items.filter((i) => i.execution?.status === "pending");
    },
    enabled: !!clientId,
  });

  if (!data?.length) {
    return <p className="text-sm text-text-muted">No approved items waiting.</p>;
  }

  return (
    <ul className="space-y-2">
      {data.map((item) => (
        <li
          key={item._id}
          className="flex items-center justify-between gap-2 rounded-card bg-navy-base/40 px-3 py-2 text-sm"
        >
          <span className="line-clamp-1">{item.text}</span>
          <Btn onClick={() => onExecute(item._id)}>Execute</Btn>
        </li>
      ))}
    </ul>
  );
}
