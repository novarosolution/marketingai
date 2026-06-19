"use client";

import { useCallback, useMemo, useRef, useState } from "react";
import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  AnimatePresence,
  motion,
  type PanInfo,
} from "framer-motion";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  Deal,
  DealStats,
  DealsAtRiskResponse,
  Paginated,
  Pipeline,
} from "@/lib/types";
import { formatINR, formatShortDate } from "@/lib/format";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { KpiCard } from "@/components/ui/kpi-card";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

function DealCard({
  deal,
  onDragEnd,
  onDrag,
  dragging,
  setDragging,
}: {
  deal: Deal;
  onDragEnd: (dealId: string, info: PanInfo) => void;
  onDrag: (dealId: string, info: PanInfo) => void;
  dragging: string | null;
  setDragging: (id: string | null) => void;
}) {
  const reducedMotion = useReducedMotion();
  const overdue =
    deal.expectedClose &&
    deal.status === "open" &&
    new Date(deal.expectedClose) < new Date();

  return (
    <motion.div
      layout
      layoutId={`deal-${deal._id}`}
      drag={!reducedMotion}
      dragElastic={0.12}
      dragSnapToOrigin
      onDragStart={() => setDragging(deal._id)}
      onDrag={(_, info) => onDrag(deal._id, info)}
      onDragEnd={(_, info) => {
        setDragging(null);
        onDragEnd(deal._id, info);
      }}
      whileDrag={
        reducedMotion
          ? undefined
          : { scale: 1.04, zIndex: 50, boxShadow: "0 12px 40px rgba(42,107,255,0.35)" }
      }
      className={cn(
        "cursor-grab rounded-card-lg border border-border-hairline bg-navy-deep/70 p-3 active:cursor-grabbing",
        dragging === deal._id && "opacity-90 ring-2 ring-accent-cyan/40",
        overdue && "border-status-amber/40"
      )}
      data-testid={`deal-card-${deal._id}`}
    >
      <p className="font-heading text-sm font-medium text-text-primary line-clamp-2">
        {deal.title}
      </p>
      {deal.contactName && (
        <p className="mt-1 text-xs text-text-muted">{deal.contactName}</p>
      )}
      <div className="mt-2 flex items-center justify-between gap-2">
        <span className="font-heading text-sm font-semibold text-accent-cyan">
          {formatINR(deal.value, true)}
        </span>
        <span className="rounded-full bg-accent-royal/15 px-2 py-0.5 text-[10px] text-accent-cyan">
          {deal.probability}%
        </span>
      </div>
      {deal.expectedClose && (
        <p
          className={cn(
            "mt-1.5 text-[10px]",
            overdue ? "text-status-amber" : "text-text-muted"
          )}
        >
          Close: {formatShortDate(deal.expectedClose)}
          {overdue ? " · overdue" : ""}
        </p>
      )}
    </motion.div>
  );
}

function KanbanColumn({
  stage,
  deals,
  onDragEnd,
  onDrag,
  dragging,
  setDragging,
  highlight,
}: {
  stage: string;
  deals: Deal[];
  onDragEnd: (dealId: string, info: PanInfo) => void;
  onDrag: (dealId: string, info: PanInfo) => void;
  dragging: string | null;
  setDragging: (id: string | null) => void;
  highlight: boolean;
}) {
  const columnTotal = deals.reduce((s, d) => s + d.value, 0);

  return (
    <div
      data-stage={stage}
      className={cn(
        "flex min-w-[240px] flex-1 flex-col rounded-card-lg border border-border-hairline bg-navy-base/40 transition-colors",
        highlight && "border-accent-cyan/50 bg-accent-royal/5"
      )}
    >
      <div className="border-b border-border-hairline px-3 py-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-heading text-xs font-semibold uppercase tracking-wider text-text-primary">
            {stage}
          </h3>
          <span className="rounded-full bg-navy-deep/80 px-2 py-0.5 text-[10px] text-text-muted">
            {deals.length}
          </span>
        </div>
        <p className="mt-1 text-[10px] text-text-muted">
          {formatINR(columnTotal, true)}
        </p>
      </div>
      <div className="flex flex-1 flex-col gap-2 overflow-y-auto p-2 min-h-[120px]">
        <AnimatePresence mode="popLayout">
          {deals.map((deal) => (
            <DealCard
              key={deal._id}
              deal={deal}
              onDragEnd={onDragEnd}
              onDrag={onDrag}
              dragging={dragging}
              setDragging={setDragging}
            />
          ))}
        </AnimatePresence>
        {deals.length === 0 && (
          <p className="py-6 text-center text-[11px] text-text-muted">
            Drop deals here
          </p>
        )}
      </div>
    </div>
  );
}

export function DealsPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const reducedMotion = useReducedMotion();
  const [dragging, setDragging] = useState<string | null>(null);
  const [dropTarget, setDropTarget] = useState<string | null>(null);
  const [aiResult, setAiResult] = useState<DealsAtRiskResponse | null>(null);
  const boardRef = useRef<HTMLDivElement>(null);

  const { data: pipelines, isLoading: pipelinesLoading } = useQuery({
    queryKey: ["pipelines", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Pipeline>>("/pipelines", {
        params: { clientId, pageSize: 20 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const pipeline = pipelines?.[0];

  const { data: deals, isLoading: dealsLoading } = useQuery({
    queryKey: ["deals", clientId, pipeline?._id],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Deal>>("/deals", {
        params: {
          clientId,
          pipelineId: pipeline?._id,
          pageSize: 200,
        },
      });
      return data.items.filter((d) => d.status === "open");
    },
    enabled: !!clientId && !!pipeline?._id,
  });

  const { data: stats } = useQuery({
    queryKey: ["deals-stats", clientId, pipeline?._id],
    queryFn: async () => {
      const { data } = await api.get<DealStats>("/deals/stats", {
        params: { clientId, pipelineId: pipeline?._id },
      });
      return data;
    },
    enabled: !!clientId && !!pipeline?._id,
  });

  const moveMutation = useMutation({
    mutationFn: async ({ dealId, stage }: { dealId: string; stage: string }) => {
      const { data } = await api.patch<Deal>(`/deals/${dealId}`, { stage });
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      queryClient.invalidateQueries({ queryKey: ["deals-stats"] });
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const aiMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<DealsAtRiskResponse>(
        "/ai/crm/deals-at-risk",
        { clientId, pipelineId: pipeline?._id }
      );
      return data;
    },
    onSuccess: (data) => {
      setAiResult(data);
      toast("At-risk analysis ready", "success");
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const dealsByStage = useMemo(() => {
    const map: Record<string, Deal[]> = {};
    pipeline?.stages.forEach((s) => {
      map[s] = [];
    });
    deals?.forEach((d) => {
      if (map[d.stage]) map[d.stage].push(d);
      else if (pipeline?.stages[0]) {
        (map[pipeline.stages[0]] ??= []).push(d);
      }
    });
    return map;
  }, [deals, pipeline?.stages]);

  const resolveDropStage = useCallback((info: PanInfo): string | null => {
    const el = document.elementFromPoint(info.point.x, info.point.y);
    const column = el?.closest("[data-stage]");
    return column?.getAttribute("data-stage") ?? null;
  }, []);

  const handleDragEnd = useCallback(
    (dealId: string, info: PanInfo) => {
      setDropTarget(null);
      const newStage = resolveDropStage(info);
      if (!newStage) return;
      const deal = deals?.find((d) => d._id === dealId);
      if (!deal || deal.stage === newStage) return;
      moveMutation.mutate({ dealId, stage: newStage });
      toast(`Moved to ${newStage}`, "success");
    },
    [deals, moveMutation, resolveDropStage, toast]
  );

  const handleDrag = useCallback(
    (_dealId: string, info: PanInfo) => {
      const stage = resolveDropStage(info);
      setDropTarget(stage);
    },
    [resolveDropStage]
  );

  if (!clientId) {
    return (
      <EmptyState
        title="No client selected"
        description="Pick a client from the top bar to view the deals pipeline."
      />
    );
  }

  const loading = pipelinesLoading || dealsLoading;

  return (
    <div className="space-y-6" data-testid="deals-page">
      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard
          label="Pipeline value"
          value={stats?.pipelineValue ?? 0}
          format={(n) => formatINR(n, true)}
          index={0}
        />
        <KpiCard
          label="Forecast"
          value={stats?.forecast ?? 0}
          format={(n) => formatINR(n, true)}
          index={1}
        />
        <KpiCard
          label="Win rate"
          value={stats?.winRate ?? 0}
          format={(n) => n.toFixed(1)}
          suffix="%"
          index={2}
        />
      </div>

      <Panel
        title={pipeline?.name ?? "Deals pipeline"}
        subtitle={`${client?.name ?? "Client"} · ${stats?.openCount ?? 0} open · ${stats?.wonCount ?? 0} won · ${stats?.lostCount ?? 0} lost`}
        action={
          <Btn
            variant="ghost"
            className="text-xs"
            data-testid="deals-at-risk-btn"
            onClick={() => aiMutation.mutate()}
            disabled={aiMutation.isPending || !pipeline}
          >
            {aiMutation.isPending ? "Analyzing…" : "✨ Which deals are at risk?"}
          </Btn>
        }
      >
        {loading ? (
          <PanelSkeleton />
        ) : !pipeline ? (
          <EmptyState
            title="No pipeline"
            description="Seed data or create a pipeline for this client."
          />
        ) : (
          <div
            ref={boardRef}
            className="flex gap-3 overflow-x-auto pb-2"
            data-testid="deals-kanban"
          >
            {pipeline.stages.map((stage) => (
              <KanbanColumn
                key={stage}
                stage={stage}
                deals={dealsByStage[stage] ?? []}
                onDragEnd={handleDragEnd}
                onDrag={handleDrag}
                dragging={dragging}
                setDragging={(id) => {
                  setDragging(id);
                  if (!id) setDropTarget(null);
                }}
                highlight={dropTarget === stage && !!dragging}
              />
            ))}
          </div>
        )}

        {!reducedMotion && dragging && (
          <p className="mt-3 text-center text-[11px] text-text-muted">
            Drag a deal card into another column to update its stage
          </p>
        )}
      </Panel>

      {aiResult && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-card p-5"
          data-testid="deals-at-risk-result"
        >
          <h3 className="font-heading text-base font-semibold text-text-primary">
            At-risk deals
          </h3>
          <p className="mt-2 text-sm text-text-secondary">{aiResult.summary}</p>

          {aiResult.atRiskDeals.length > 0 && (
            <ul className="mt-4 space-y-3">
              {aiResult.atRiskDeals.map((d) => (
                <li
                  key={`${d.dealId}-${d.title}`}
                  className="rounded-card border border-border-hairline bg-navy-deep/40 p-3"
                >
                  <p className="font-medium text-text-primary">{d.title}</p>
                  <p className="mt-1 text-xs text-status-amber">{d.risk}</p>
                  <p className="mt-1 text-sm text-text-secondary">
                    → {d.recommendation}
                  </p>
                </li>
              ))}
            </ul>
          )}

          {aiResult.actions.length > 0 && (
            <div className="mt-4 border-t border-border-hairline pt-4">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-text-muted">
                Recommended actions
              </p>
              <ul className="mt-2 list-inside list-disc space-y-1 text-sm text-text-secondary">
                {aiResult.actions.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            </div>
          )}
        </motion.div>
      )}
    </div>
  );
}
