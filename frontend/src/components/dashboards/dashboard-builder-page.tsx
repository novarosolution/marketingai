"use client";

import { useCallback, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  ChannelsResponse,
  CustomDashboard,
  DashboardWidget,
  FunnelResponse,
  OverviewResponse,
  Paginated,
  RangeKey,
  TimeseriesResponse,
} from "@/lib/types";
import { formatINR, formatNumber } from "@/lib/format";
import { alignPriorSeries } from "@/lib/chart-export";
import { AnalyzePageShell } from "@/components/analyze/analyze-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { RangeToggle } from "@/components/ui/range-toggle";
import { Table } from "@/components/ui/table";
import { useConfirm } from "@/components/ui/modal";
import {
  ChartWrapper,
  LazyFunnelChart,
  LazyLineChart,
} from "@/components/ui/chart-wrapper";
import { DashboardKpiCard } from "@/components/dashboard/dashboard-kpi-card";
import { CHART_COLORS, CHART_HEX } from "@/components/charts/chart-theme";
import { cn } from "@/lib/cn";

const WIDGET_TYPES = [
  { type: "kpi" as const, label: "KPI", defaultTitle: "Metric", config: { metric: "roas" } },
  { type: "chart" as const, label: "Chart", defaultTitle: "Trend", config: { metric: "revenue" } },
  { type: "table" as const, label: "Table", defaultTitle: "Channels", config: { source: "channels" } },
  { type: "funnel" as const, label: "Funnel", defaultTitle: "Funnel", config: {} },
];

function WidgetPreview({
  widget,
  clientId,
  range,
}: {
  widget: DashboardWidget;
  clientId: string;
  range: RangeKey;
}) {
  const metric = (widget.config.metric as string) || "roas";
  const [compare, setCompare] = useState(false);

  const overviewQ = useQuery({
    queryKey: ["dash-overview", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<OverviewResponse>("/analytics/overview", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: widget.type === "kpi" && !!clientId,
  });

  const tsQ = useQuery({
    queryKey: ["dash-ts", clientId, metric, range, compare],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>("/analytics/timeseries", {
        params: { clientId, metric, range, includePrior: compare },
      });
      return data;
    },
    enabled: widget.type === "chart" && !!clientId,
  });

  const channelsQ = useQuery({
    queryKey: ["dash-channels", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<ChannelsResponse>("/analytics/channels", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: widget.type === "table" && !!clientId,
  });

  const funnelQ = useQuery({
    queryKey: ["dash-funnel", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<FunnelResponse>("/analytics/funnel", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: widget.type === "funnel" && !!clientId,
  });

  if (widget.type === "kpi") {
    if (overviewQ.isError) return <QueryError onRetry={() => overviewQ.refetch()} />;
    if (overviewQ.isLoading || !overviewQ.data) return <ChartWrapper loading height={120} />;
    const kpis = overviewQ.data.kpis as Record<string, number>;
    const deltas = overviewQ.data.deltas as Record<string, number | null>;
    const val = kpis[metric] ?? 0;
    const delta = deltas[metric];
    const isCurrency = metric === "revenue" || metric === "spend";
    return (
      <DashboardKpiCard
        label={widget.title}
        value={val}
        format={
          metric === "roas"
            ? (n) => n.toFixed(2)
            : isCurrency
              ? (n) => formatINR(n, true)
              : formatNumber
        }
        suffix={metric === "roas" ? "x" : metric === "conversionRate" ? "%" : ""}
        delta={delta}
        higherIsBetter={metric !== "spend"}
        sparkline={undefined}
      />
    );
  }

  if (widget.type === "chart") {
    if (tsQ.isError) return <QueryError onRetry={() => tsQ.refetch()} />;
    if (tsQ.isLoading) return <ChartWrapper loading height={180} />;
    const isCurrency = metric === "revenue" || metric === "spend";
    return (
      <ChartWrapper
        height={200}
        compare={compare}
        onCompareChange={setCompare}
        showCompare
        exportFilename={`${metric}-${range}`}
        exportData={(tsQ.data?.series ?? []).map((p) => ({ label: p.date, value: p.value }))}
      >
        <LazyLineChart
          series={[
            {
              key: metric,
              name: widget.title,
              color: CHART_COLORS.cyan,
              data: tsQ.data?.series ?? [],
            },
            ...(compare && tsQ.data?.priorSeries?.length
              ? [
                  {
                    key: "prior",
                    name: "Prior",
                    color: CHART_HEX.axis,
                    dashed: true,
                    data: alignPriorSeries(tsQ.data.series, tsQ.data.priorSeries),
                  },
                ]
              : []),
          ]}
          height={160}
          valueFormatter={(v) => (isCurrency ? formatINR(v, true) : formatNumber(v))}
        />
      </ChartWrapper>
    );
  }

  if (widget.type === "table") {
    if (channelsQ.isError) return <QueryError onRetry={() => channelsQ.refetch()} />;
    if (channelsQ.isLoading || !channelsQ.data) return null;
    return (
      <Table
        data={channelsQ.data.channels.slice(0, 5)}
        keyFn={(c) => c.channel}
        columns={[
          { key: "channel", header: "Channel", render: (c) => c.channel },
          { key: "roas", header: "ROAS", render: (c) => `${c.roas.toFixed(1)}x` },
        ]}
      />
    );
  }

  if (widget.type === "funnel") {
    if (funnelQ.isError) return <QueryError onRetry={() => funnelQ.refetch()} />;
    if (funnelQ.isLoading) return <ChartWrapper loading />;
    if (!funnelQ.data?.funnel.length) {
      return <EmptyState title="No funnel data" description="No funnel stages available." className="py-4" />;
    }
    return <LazyFunnelChart stages={funnelQ.data.funnel} />;
  }

  return null;
}

export function DashboardBuilderPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();

  const [widgets, setWidgets] = useState<DashboardWidget[]>([]);
  const [dashId, setDashId] = useState<string | null>(null);
  const [dragIdx, setDragIdx] = useState<number | null>(null);
  const [name, setName] = useState("Executive Overview");
  const [range, setRange] = useState<RangeKey>("30d");

  const dashboardsQ = useQuery({
    queryKey: ["custom-dashboards", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<CustomDashboard>>("/dashboards", {
        params: { clientId, pageSize: 10 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const loadDashboard = useCallback((d: CustomDashboard) => {
    setDashId(d._id);
    setName(d.name);
    setWidgets(d.widgets);
    if (d.defaultRange) setRange(d.defaultRange);
  }, []);

  useEffect(() => {
    if (!dashId && dashboardsQ.data?.length && !widgets.length) {
      loadDashboard(dashboardsQ.data[0]);
    }
  }, [dashId, dashboardsQ.data, widgets.length, loadDashboard]);

  const save = useMutation({
    mutationFn: async () => {
      const layout = widgets.map((w, i) => ({ i: w.id, x: 0, y: i * 2, w: 6, h: 2 }));
      if (dashId) {
        const { data } = await api.patch<CustomDashboard>(`/dashboards/${dashId}`, {
          name,
          widgets,
          layout,
          defaultRange: range,
        });
        return data;
      }
      const { data } = await api.post<CustomDashboard>("/dashboards", {
        clientId,
        name,
        widgets,
        layout,
        defaultRange: range,
      });
      return data;
    },
    onSuccess: (data) => {
      setDashId(data._id);
      toast("Dashboard saved", "success");
      queryClient.invalidateQueries({ queryKey: ["custom-dashboards", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteDash = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/dashboards/${id}`);
    },
    onSuccess: () => {
      toast("Dashboard deleted", "success");
      setDashId(null);
      setWidgets([]);
      queryClient.invalidateQueries({ queryKey: ["custom-dashboards", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const addWidget = (t: (typeof WIDGET_TYPES)[number]) => {
    const id = `w-${Date.now()}`;
    setWidgets((prev) => [
      ...prev,
      { id, type: t.type, title: t.defaultTitle, config: { ...t.config } },
    ]);
  };

  const removeWidget = (id: string) => {
    setWidgets((prev) => prev.filter((w) => w.id !== id));
  };

  const onDrop = (targetIdx: number) => {
    if (dragIdx === null || dragIdx === targetIdx) return;
    setWidgets((prev) => {
      const next = [...prev];
      const [moved] = next.splice(dragIdx, 1);
      next.splice(targetIdx, 0, moved);
      return next;
    });
    setDragIdx(null);
  };

  const handleDeleteDash = async (id: string, dashName: string) => {
    const ok = await confirm({
      title: "Delete dashboard?",
      message: `"${dashName}" will be permanently removed.`,
      confirmLabel: "Delete",
    });
    if (ok) deleteDash.mutate(id);
  };

  const canvasWidgets = widgets.length ? widgets : dashboardsQ.data?.[0]?.widgets ?? [];

  return (
    <AnalyzePageShell
      testId="dashboards-page"
      title="Dashboards"
      subtitle="Custom dashboard builder — add, remove, and arrange KPI and chart widgets"
      action={
        <Btn
          data-testid="dashboards-save-btn"
          onClick={() => save.mutate()}
          disabled={save.isPending || !canvasWidgets.length}
        >
          {save.isPending ? "Saving…" : "Save dashboard"}
        </Btn>
      }
      toolbar={<RangeToggle value={range} onChange={setRange} />}
    >
      <div className="flex flex-wrap gap-2 items-center">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          data-testid="dashboards-name-input"
          className="rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm min-w-[200px]"
        />
        {dashboardsQ.isError ? (
          <QueryError onRetry={() => dashboardsQ.refetch()} />
        ) : (
          dashboardsQ.data?.map((d) => (
            <div key={d._id} className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => loadDashboard(d)}
                className={cn(
                  "rounded-card px-3 py-1.5 type-caption border",
                  dashId === d._id
                    ? "border-accent-cyan text-accent-cyan"
                    : "border-border-hairline text-text-muted"
                )}
              >
                {d.name}
              </button>
              <button
                type="button"
                aria-label={`Delete ${d.name}`}
                onClick={() => handleDeleteDash(d._id, d.name)}
                className="type-caption text-text-muted hover:text-status-red px-1"
              >
                ×
              </button>
            </div>
          ))
        )}
      </div>

      <Panel title="Add widgets">
        <div className="flex flex-wrap gap-2">
          {WIDGET_TYPES.map((t) => (
            <Btn
              key={t.type}
              variant="ghost"
              data-testid={`dashboards-add-${t.type}`}
              onClick={() => addWidget(t)}
            >
              + {t.label}
            </Btn>
          ))}
        </div>
      </Panel>

      {dashboardsQ.isLoading && !canvasWidgets.length ? (
        <EmptyState title="Loading…" description="Loading saved dashboards." />
      ) : !canvasWidgets.length ? (
        <EmptyState
          title="Build your first dashboard"
          description="Pick KPI, chart, table, or funnel widgets above — then drag cards to reorder and save."
          icon="chart"
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2" data-testid="dashboards-canvas">
          {(widgets.length ? widgets : canvasWidgets).map((w, idx) => (
            <div
              key={w.id}
              draggable
              onDragStart={() => setDragIdx(idx)}
              onDragOver={(e) => e.preventDefault()}
              onDrop={() => onDrop(idx)}
              className={cn(
                "glass-card p-4 cursor-grab active:cursor-grabbing transition-shadow",
                dragIdx === idx && "ring-1 ring-accent-cyan/40 shadow-glow-sm"
              )}
              data-testid={`dashboard-widget-${w.id}`}
            >
              <div className="flex items-start justify-between gap-2 mb-3">
                <div className="flex items-start gap-2">
                  <span className="mt-0.5 text-text-muted select-none" aria-hidden>
                    ⠿
                  </span>
                  <div>
                    <p className="type-caption text-text-muted uppercase">{w.type}</p>
                    <p className="font-medium text-sm">{w.title}</p>
                  </div>
                </div>
                {widgets.length > 0 && (
                  <button
                    type="button"
                    onClick={() => removeWidget(w.id)}
                    className="type-caption text-text-muted hover:text-status-red"
                  >
                    Remove
                  </button>
                )}
              </div>
              <WidgetPreview widget={w} clientId={clientId!} range={range} />
            </div>
          ))}
        </div>
      )}
    </AnalyzePageShell>
  );
}
