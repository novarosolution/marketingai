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
  TimeseriesResponse,
} from "@/lib/types";
import { formatINR, formatNumber } from "@/lib/format";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { LineChart } from "@/components/charts/line-chart";
import { FunnelChart } from "@/components/charts/funnel-chart";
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
  range: string;
}) {
  const { data: overview } = useQuery({
    queryKey: ["dash-overview", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<OverviewResponse>("/analytics/overview", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: widget.type === "kpi" && !!clientId,
  });

  const metric = (widget.config.metric as string) || "roas";
  const { data: ts } = useQuery({
    queryKey: ["dash-ts", clientId, metric, range],
    queryFn: async () => {
      const { data } = await api.get<TimeseriesResponse>("/analytics/timeseries", {
        params: { clientId, metric, range },
      });
      return data;
    },
    enabled: widget.type === "chart" && !!clientId,
  });

  const { data: channels } = useQuery({
    queryKey: ["dash-channels", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<ChannelsResponse>("/analytics/channels", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: widget.type === "table" && !!clientId,
  });

  const { data: funnel } = useQuery({
    queryKey: ["dash-funnel", clientId, range],
    queryFn: async () => {
      const { data } = await api.get<FunnelResponse>("/analytics/funnel", {
        params: { clientId, range },
      });
      return data;
    },
    enabled: widget.type === "funnel" && !!clientId,
  });

  if (widget.type === "kpi" && overview) {
    const kpis = overview.kpis as Record<string, number>;
    const val = kpis[metric] ?? 0;
    const display =
      metric === "roas" ? `${val.toFixed(1)}x` : metric === "revenue" || metric === "spend" ? formatINR(val) : formatNumber(val);
    return <p className="font-heading text-2xl font-bold text-accent-cyan">{display}</p>;
  }

  if (widget.type === "chart" && ts) {
    return (
      <LineChart
        series={[{ key: metric, name: widget.title, color: "#22d3ff", data: ts.series }]}
        height={160}
        valueFormatter={(v) => (metric === "revenue" || metric === "spend" ? formatINR(v) : formatNumber(v))}
      />
    );
  }

  if (widget.type === "table" && channels) {
    return (
      <table className="w-full text-xs">
        <thead>
          <tr className="text-text-muted">
            <th className="text-left pb-1">Channel</th>
            <th className="text-right pb-1">ROAS</th>
          </tr>
        </thead>
        <tbody>
          {channels.channels.slice(0, 5).map((c) => (
            <tr key={c.channel}>
              <td className="py-1">{c.channel}</td>
              <td className="text-right">{c.roas.toFixed(1)}x</td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  }

  if (widget.type === "funnel" && funnel) {
    return <FunnelChart stages={funnel.funnel} />;
  }

  return <PanelSkeleton rows={2} />;
}

export function DashboardBuilderPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [widgets, setWidgets] = useState<DashboardWidget[]>([]);
  const [dashId, setDashId] = useState<string | null>(null);
  const [dragIdx, setDragIdx] = useState<number | null>(null);
  const [name, setName] = useState("Executive Overview");

  const { data: dashboards, isLoading } = useQuery({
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
        });
        return data;
      }
      const { data } = await api.post<CustomDashboard>("/dashboards", {
        clientId,
        name,
        widgets,
        layout,
        defaultRange: "30d",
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

  const addWidget = (t: (typeof WIDGET_TYPES)[number]) => {
    const id = `w-${Date.now()}`;
    setWidgets((prev) => [
      ...prev,
      { id, type: t.type, title: t.defaultTitle, config: { ...t.config } },
    ]);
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

  if (!clientId) {
    return <EmptyState title="Select a client" description="Choose a client to build a dashboard." />;
  }

  const activeWidgets = widgets.length ? widgets : dashboards?.[0]?.widgets ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-2 items-center">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm min-w-[200px]"
        />
        <Btn onClick={() => save.mutate()} disabled={save.isPending || !activeWidgets.length}>
          {save.isPending ? "Saving…" : "Save dashboard"}
        </Btn>
        {dashboards?.map((d) => (
          <button
            key={d._id}
            type="button"
            onClick={() => loadDashboard(d)}
            className={cn(
              "rounded-card px-3 py-1.5 text-xs border",
              dashId === d._id
                ? "border-accent-cyan text-accent-cyan"
                : "border-border-hairline text-text-muted"
            )}
          >
            {d.name}
          </button>
        ))}
      </div>

      <Panel title="Add widgets">
        <div className="flex flex-wrap gap-2">
          {WIDGET_TYPES.map((t) => (
            <Btn key={t.type} variant="ghost" onClick={() => addWidget(t)}>
              + {t.label}
            </Btn>
          ))}
        </div>
      </Panel>

      {isLoading && !activeWidgets.length ? (
        <PanelSkeleton />
      ) : !activeWidgets.length ? (
        <EmptyState title="Empty canvas" description="Add KPI, chart, table, or funnel widgets." />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {(widgets.length ? widgets : activeWidgets).map((w, idx) => (
            <div
              key={w.id}
              draggable
              onDragStart={() => setDragIdx(idx)}
              onDragOver={(e) => e.preventDefault()}
              onDrop={() => onDrop(idx)}
              className="glass-card p-4 cursor-grab active:cursor-grabbing"
            >
              <p className="text-xs text-text-muted uppercase mb-1">{w.type}</p>
              <p className="font-medium text-sm mb-3">{w.title}</p>
              <WidgetPreview widget={w} clientId={clientId} range="30d" />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
