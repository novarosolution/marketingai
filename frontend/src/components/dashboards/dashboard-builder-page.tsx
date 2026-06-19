"use client";

import { useCallback, useState } from "react";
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
import { AnalyzePageShell } from "@/components/analyze/analyze-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { RangeToggle } from "@/components/ui/range-toggle";
import { Table } from "@/components/ui/table";
import { useConfirm } from "@/components/ui/modal";
import { CHART_COLORS } from "@/components/charts/chart-theme";
import {
  ChartWrapper,
  LazyFunnelChart,
  LazyLineChart,
} from "@/components/ui/chart-wrapper";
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
    queryKey: ["dash-ts", clientId, metric, range],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>("/analytics/timeseries", {
        params: { clientId, metric, range },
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
    if (overviewQ.isLoading || !overviewQ.data) return null;
    const kpis = overviewQ.data.kpis as Record<string, number>;
    const val = kpis[metric] ?? 0;
    const display =
      metric === "roas"
        ? `${val.toFixed(1)}x`
        : metric === "revenue" || metric === "spend"
          ? formatINR(val)
          : formatNumber(val);
    return <p className="font-heading text-2xl font-bold text-accent-cyan">{display}</p>;
  }

  if (widget.type === "chart") {
    if (tsQ.isError) return <QueryError onRetry={() => tsQ.refetch()} />;
    if (tsQ.isLoading) return <ChartWrapper loading />;
    return (
      <LazyLineChart
        series={[
          {
            key: metric,
            name: widget.title,
            color: CHART_COLORS.cyan,
            data: tsQ.data?.series ?? [],
          },
        ]}
        height={160}
        valueFormatter={(v) =>
          metric === "revenue" || metric === "spend" ? formatINR(v) : formatNumber(v)
        }
      />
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
  }, []);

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
        <EmptyState title="Empty canvas" description="Add KPI, chart, table, or funnel widgets." />
      ) : (
        <div className="grid gap-4 md:grid-cols-2" data-testid="dashboards-canvas">
          {(widgets.length ? widgets : canvasWidgets).map((w, idx) => (
            <div
              key={w.id}
              draggable
              onDragStart={() => setDragIdx(idx)}
              onDragOver={(e) => e.preventDefault()}
              onDrop={() => onDrop(idx)}
              className="glass-card p-4 cursor-grab active:cursor-grabbing"
              data-testid={`dashboard-widget-${w.id}`}
            >
              <div className="flex items-start justify-between gap-2 mb-3">
                <div>
                  <p className="type-caption text-text-muted uppercase">{w.type}</p>
                  <p className="font-medium text-sm">{w.title}</p>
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
