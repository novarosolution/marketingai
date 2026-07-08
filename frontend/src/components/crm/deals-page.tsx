"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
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
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { useDrawerUrl } from "@/hooks/use-drawer-url";
import { usePermissions } from "@/hooks/use-permissions";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import type {
  Deal,
  DealsAtRiskResponse,
  DealsPredictionResponse,
  DealStats,
  Paginated,
  Pipeline,
  RottingDeal,
} from "@/lib/types";
import { formatINR, formatShortDate } from "@/lib/format";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { KpiCard } from "@/components/ui/kpi-card";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { ListToolbar, type ListViewMode } from "@/components/ui/list-toolbar";
import { Pagination } from "@/components/ui/pagination";
import { AsyncContent } from "@/components/ui/loading-state";
import { DealStatusBadge } from "@/components/ui/status-badge";
import { Table } from "@/components/ui/table";
import { GrowPageShell } from "@/components/grow/grow-page-shell";
import { useConfirm } from "@/components/ui/modal";
import { cn } from "@/lib/cn";
import { AiResultMeta } from "@/components/ai/ai-result-meta";
import { PredictionCard } from "@/components/predictions/prediction-card";
import {
  CreateDealModal,
  DealDrawer,
  LostReasonModal,
} from "@/components/crm/deals-modals";

function DealCard({
  deal,
  onOpen,
  onDragEnd,
  onDrag,
  dragging,
  setDragging,
}: {
  deal: Deal;
  onOpen: () => void;
  onDragEnd: (dealId: string, info: PanInfo) => void;
  onDrag: (dealId: string, info: PanInfo) => void;
  dragging: string | null;
  setDragging: (id: string | null) => void;
}) {
  const reducedMotion = useReducedMotion();

  return (
    <motion.div
      layout
      layoutId={`deal-${deal._id}`}
      drag={!reducedMotion && deal.status === "open" ? true : false}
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
        deal.isRotting && "border-status-amber/50"
      )}
      data-testid={`deal-card-${deal._id}`}
    >
      <button type="button" className="w-full text-left" onClick={onOpen}>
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
        {deal.isRotting && (
          <p className="mt-1.5 text-[10px] text-status-amber">
            Rotting · {deal.daysStale}d in stage
          </p>
        )}
        {deal.expectedClose && (
          <p className="mt-1 text-[10px] text-text-muted">
            Close: {formatShortDate(deal.expectedClose)}
          </p>
        )}
      </button>
    </motion.div>
  );
}

function KanbanColumn({
  stage,
  deals,
  onOpenDeal,
  onDragEnd,
  onDrag,
  dragging,
  setDragging,
  highlight,
}: {
  stage: string;
  deals: Deal[];
  onOpenDeal: (deal: Deal) => void;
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
        <p className="mt-1 text-[10px] text-text-muted">{formatINR(columnTotal, true)}</p>
      </div>
      <div className="flex min-h-[120px] flex-1 flex-col gap-2 overflow-y-auto p-2">
        <AnimatePresence mode="popLayout">
          {deals.map((deal) => (
            <DealCard
              key={deal._id}
              deal={deal}
              onOpen={() => onOpenDeal(deal)}
              onDragEnd={onDragEnd}
              onDrag={onDrag}
              dragging={dragging}
              setDragging={setDragging}
            />
          ))}
        </AnimatePresence>
        {deals.length === 0 && (
          <p className="py-6 text-center text-[11px] text-text-muted">Drop deals here</p>
        )}
      </div>
    </div>
  );
}

export function DealsPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const { canWrite, canManage } = usePermissions();
  const confirm = useConfirm();
  const reducedMotion = useReducedMotion();

  const [view, setView] = useState<ListViewMode>("kanban");
  const [pipelineId, setPipelineId] = useState<string>("");
  const [search, setSearch] = useState("");
  const [stageFilter, setStageFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<"" | "open" | "won" | "lost">("");
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebouncedValue(search, 300);

  const [dragging, setDragging] = useState<string | null>(null);
  const [dropTarget, setDropTarget] = useState<string | null>(null);
  const [aiResult, setAiResult] = useState<DealsAtRiskResponse | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const router = useRouter();
  const searchParams = useSearchParams();
  const [lostDeal, setLostDeal] = useState<Deal | null>(null);
  const boardRef = useRef<HTMLDivElement>(null);

  const { data: pipelines, isLoading: pipelinesLoading, error: pipelinesError } = useQuery({
    queryKey: ["pipelines", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Pipeline>>("/pipelines", {
        params: { clientId, pageSize: 20 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const pipeline = useMemo(
    () => pipelines?.find((p) => p._id === pipelineId) ?? pipelines?.[0],
    [pipelines, pipelineId]
  );

  const dealDrawer = useDrawerUrl<Deal>({
    paramKey: "deal",
    fetchById: async (id) => {
      const { data } = await api.get<Deal>(`/deals/${id}`);
      return data;
    },
    enabled: !!clientId,
  });

  useEffect(() => {
    if (searchParams.get("create") === "deal" && clientId && pipeline) {
      setCreateOpen(true);
      router.replace("/deals", { scroll: false });
    }
  }, [searchParams, clientId, pipeline, router]);

  useEffect(() => {
    if (pipelines?.length && !pipelineId) {
      setPipelineId(pipelines[0]._id);
    }
  }, [pipelines, pipelineId]);

  const { data: dealPredictions, isLoading: dealPredLoading } = useQuery({
    queryKey: ["predictions", "deals", clientId],
    queryFn: async () => {
      const { data } = await api.get<DealsPredictionResponse>("/predictions/deals", {
        params: { clientId, includeNarrative: true },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const kanbanKey = ["deals-kanban", clientId, pipeline?._id] as const;
  const listKey = [
    "deals-list",
    clientId,
    pipeline?._id,
    page,
    debouncedSearch,
    stageFilter,
    statusFilter,
  ] as const;

  const {
    data: kanbanDeals,
    isLoading: kanbanLoading,
    error: kanbanError,
    refetch: refetchKanban,
  } = useQuery({
    queryKey: kanbanKey,
    queryFn: async () => {
      const { data } = await api.get<Paginated<Deal>>("/deals", {
        params: {
          clientId,
          pipelineId: pipeline?._id,
          status: "open",
          pageSize: 200,
        },
      });
      return data.items;
    },
    enabled: !!clientId && !!pipeline?._id,
  });

  const {
    data: listData,
    isLoading: listLoading,
    error: listError,
    refetch: refetchList,
  } = useQuery({
    queryKey: listKey,
    queryFn: async () => {
      const { data } = await api.get<Paginated<Deal>>("/deals", {
        params: {
          clientId,
          pipelineId: pipeline?._id,
          page,
          pageSize: 20,
          q: debouncedSearch || undefined,
          stage: stageFilter || undefined,
          status: statusFilter || undefined,
        },
      });
      return data;
    },
    enabled: !!clientId && !!pipeline?._id && view === "list",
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

  const { data: rotting } = useQuery({
    queryKey: ["deals-rotting", clientId, pipeline?._id],
    queryFn: async () => {
      const { data } = await api.get<RottingDeal[]>("/deals/rotting", {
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
    onMutate: async ({ dealId, stage }) => {
      await queryClient.cancelQueries({ queryKey: kanbanKey });
      const previous = queryClient.getQueryData<Deal[]>(kanbanKey);
      if (previous) {
        queryClient.setQueryData<Deal[]>(
          kanbanKey,
          previous.map((d) => (d._id === dealId ? { ...d, stage } : d))
        );
      }
      return { previous };
    },
    onError: (e, _v, ctx) => {
      if (ctx?.previous) queryClient.setQueryData(kanbanKey, ctx.previous);
      toast(getErrorMessage(e), "error");
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      queryClient.invalidateQueries({ queryKey: ["deals-stats"] });
      queryClient.invalidateQueries({ queryKey: ["deals-rotting"] });
      toast(`Moved to ${data.stage}`, "success");
    },
  });

  const markWon = useMutation({
    mutationFn: async (dealId: string) => {
      const { data } = await api.patch<Deal>(`/deals/${dealId}`, {
        status: "won",
      });
      return data;
    },
    onSuccess: () => {
      toast("Deal marked won", "success");
      dealDrawer.close();
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      queryClient.invalidateQueries({ queryKey: ["deals-stats"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteDeal = useMutation({
    mutationFn: async (dealId: string) => {
      await api.delete(`/deals/${dealId}`);
    },
    onSuccess: () => {
      toast("Deal deleted", "success");
      queryClient.invalidateQueries({ queryKey: ["deals"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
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
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const openDeals = useMemo(() => kanbanDeals ?? [], [kanbanDeals]);
  const dealsByStage = useMemo(() => {
    const map: Record<string, Deal[]> = {};
    pipeline?.stages.forEach((s) => {
      map[s] = [];
    });
    openDeals.forEach((d) => {
      if (map[d.stage]) map[d.stage].push(d);
      else if (pipeline?.stages[0]) (map[pipeline.stages[0]] ??= []).push(d);
    });
    return map;
  }, [openDeals, pipeline?.stages]);

  const resolveDropStage = useCallback((info: PanInfo): string | null => {
    const el = document.elementFromPoint(info.point.x, info.point.y);
    return el?.closest("[data-stage]")?.getAttribute("data-stage") ?? null;
  }, []);

  const handleDragEnd = useCallback(
    (dealId: string, info: PanInfo) => {
      setDropTarget(null);
      const newStage = resolveDropStage(info);
      if (!newStage) return;
      const deal = openDeals.find((d) => d._id === dealId);
      if (!deal || deal.stage === newStage) return;
      moveMutation.mutate({ dealId, stage: newStage });
    },
    [openDeals, moveMutation, resolveDropStage]
  );

  const handleDelete = async (deal: Deal) => {
    const ok = await confirm({
      title: "Delete deal?",
      message: `"${deal.title}" will be permanently removed.`,
      confirmLabel: "Delete",
      variant: "danger",
    });
    if (ok) deleteDeal.mutate(deal._id);
  };

  const loading = pipelinesLoading || (view === "kanban" ? kanbanLoading : listLoading);
  const error = pipelinesError || (view === "kanban" ? kanbanError : listError);

  return (
    <GrowPageShell
      testId="deals-page"
      title="Pipeline & deals"
      subtitle="Kanban pipeline, weighted forecast, rotting alerts, and invoice handoff"
      action={
        canWrite && pipeline ? (
          <Btn variant="primary" className="text-xs" data-testid="new-deal-btn" onClick={() => setCreateOpen(true)}>
            New deal
          </Btn>
        ) : undefined
      }
      toolbar={
        <ListToolbar
          search={search}
          onSearchChange={(v) => {
            setSearch(v);
            setPage(1);
          }}
          searchPlaceholder="Search deals…"
          testId="deals-search"
          viewMode={view}
          viewModes={["kanban", "list"]}
          onViewModeChange={setView}
          filters={[
            ...(pipelines && pipelines.length > 1
              ? [
                  {
                    id: "pipeline",
                    label: "Pipeline",
                    value: pipelineId,
                    options: pipelines.map((p) => ({ value: p._id, label: p.name })),
                    onChange: (v: string) => {
                      setPipelineId(v);
                      setPage(1);
                    },
                  },
                ]
              : []),
            {
              id: "stage",
              label: "Stage",
              value: stageFilter,
              options: [
                { value: "", label: "All stages" },
                ...(pipeline?.stages.map((s) => ({ value: s, label: s })) ?? []),
              ],
              onChange: (v) => {
                setStageFilter(v);
                setPage(1);
              },
            },
            {
              id: "status",
              label: "Status",
              value: statusFilter,
              options: [
                { value: "", label: "All statuses" },
                { value: "open", label: "Open" },
                { value: "won", label: "Won" },
                { value: "lost", label: "Lost" },
              ],
              onChange: (v) => {
                setStatusFilter(v as typeof statusFilter);
                setPage(1);
              },
            },
          ]}
        />
      }
    >
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Pipeline value"
          value={stats?.pipelineValue ?? 0}
          format={(n) => formatINR(n, true)}
          index={0}
        />
        <KpiCard
          label="Weighted forecast"
          value={stats?.weightedForecast ?? stats?.forecast ?? 0}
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
        <KpiCard
          label="Rotting deals"
          value={stats?.rottingCount ?? rotting?.length ?? 0}
          format={(n) => String(n)}
          index={3}
        />
      </div>

      {rotting && rotting.length > 0 && (
        <div
          className="rounded-card border border-status-amber/30 bg-status-amber/10 p-4"
          data-testid="rotting-alerts"
        >
          <p className="text-sm font-medium text-status-amber">
            {rotting.length} deal{rotting.length > 1 ? "s" : ""} need attention
          </p>
          <ul className="mt-2 space-y-1 text-xs text-text-secondary">
            {rotting.slice(0, 5).map((r) => (
              <li key={r.dealId}>
                {r.title} · {r.stage} · {r.daysStale}d (
                {r.reason === "overdue_close" ? "overdue close" : "stale stage"})
              </li>
            ))}
          </ul>
        </div>
      )}

      {(dealPredLoading || (dealPredictions?.items.length ?? 0) > 0) && (
        <Panel
          title="Win probability & at-risk deals"
          subtitle="Estimates from pipeline data + Brain"
          data-testid="deals-predictions-panel"
        >
          {dealPredLoading ? (
            <PanelSkeleton rows={4} />
          ) : (
            <div className="space-y-3">
              {dealPredictions?.items
                .filter((d) => d.atRisk || d.winProbability >= 60)
                .slice(0, 4)
                .map((item) => (
                  <PredictionCard
                    key={item.entityId}
                    prediction={item}
                    clientId={clientId!}
                    entityId={item.entityId}
                    compact
                  />
                ))}
              {!dealPredictions?.items.some((d) => d.atRisk || d.winProbability >= 60) && (
                <p className="text-sm text-text-muted">No high-priority deal signals right now.</p>
              )}
            </div>
          )}
        </Panel>
      )}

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
            {aiMutation.isPending ? "Analyzing…" : "✨ At-risk AI"}
          </Btn>
        }
      >
        <AsyncContent
          isLoading={loading}
          isError={!!error}
          errorMessage={getErrorMessage(error)}
          onRetry={() => (view === "kanban" ? refetchKanban() : refetchList())}
          skeletonRows={5}
        >
        {!pipeline ? (
          <ModuleEmptyState
            preset="deals-no-pipeline"
            action={
              canWrite ? (
                <Btn variant="primary" onClick={() => setCreateOpen(true)}>
                  Create deal
                </Btn>
              ) : undefined
            }
          />
        ) : view === "kanban" && openDeals.length === 0 && !debouncedSearch && !stageFilter ? (
          <ModuleEmptyState
            preset="deals-empty"
            action={
              canWrite ? (
                <Btn variant="primary" data-testid="create-deal-btn" onClick={() => setCreateOpen(true)}>
                  Create your first deal
                </Btn>
              ) : undefined
            }
          />
        ) : view === "kanban" ? (
          <>
            <div
              ref={boardRef}
              className="flex gap-3 overflow-x-auto pb-2"
              data-testid="deals-kanban"
            >
              {pipeline.stages.map((stage) => (
                <KanbanColumn
                  key={stage}
                  stage={stage}
                  deals={
                    stageFilter && stageFilter !== stage
                      ? []
                      : (dealsByStage[stage] ?? []).filter((d) =>
                          debouncedSearch
                            ? d.title.toLowerCase().includes(debouncedSearch.toLowerCase())
                            : true
                        )
                  }
                  onOpenDeal={(d) => dealDrawer.openRecord(d)}
                  onDragEnd={handleDragEnd}
                  onDrag={(_, info) => setDropTarget(resolveDropStage(info))}
                  dragging={dragging}
                  setDragging={(id) => {
                    setDragging(id);
                    if (!id) setDropTarget(null);
                  }}
                  highlight={dropTarget === stage && !!dragging}
                />
              ))}
            </div>
            {!reducedMotion && dragging && (
              <p className="mt-3 text-center text-[11px] text-text-muted">
                Drag a deal card into another column to update its stage
              </p>
            )}
          </>
        ) : listData && listData.items.length === 0 ? (
          <ModuleEmptyState
            preset={debouncedSearch || stageFilter || statusFilter ? "deals-filtered" : "deals-empty"}
            action={
              canWrite ? (
                <Btn variant="primary" onClick={() => setCreateOpen(true)}>
                  {debouncedSearch || stageFilter || statusFilter ? "Create deal" : "Create your first deal"}
                </Btn>
              ) : undefined
            }
          />
        ) : (
          <>
            <Table<Deal>
              data={listData?.items ?? []}
              keyFn={(d) => d._id}
              stickyHeader
              columns={[
                {
                  key: "title",
                  header: "Deal",
                  render: (deal) => (
                    <button
                      type="button"
                      className="text-left text-text-primary hover:text-accent-cyan"
                      onClick={() => dealDrawer.openRecord(deal)}
                    >
                      {deal.title}
                    </button>
                  ),
                },
                {
                  key: "stage",
                  header: "Stage",
                  render: (deal) => deal.stage,
                },
                {
                  key: "value",
                  header: "Value",
                  render: (deal) => formatINR(deal.value, true),
                },
                {
                  key: "probability",
                  header: "Prob.",
                  render: (deal) => `${deal.probability}%`,
                },
                {
                  key: "status",
                  header: "Status",
                  render: (deal) => (
                    <DealStatusBadge status={deal.status} rotting={deal.isRotting} />
                  ),
                },
                {
                  key: "actions",
                  header: "",
                  render: (deal) =>
                    canManage ? (
                      <Btn
                        variant="ghost"
                        className="text-xs text-status-red"
                        onClick={() => handleDelete(deal)}
                      >
                        Delete
                      </Btn>
                    ) : null,
                },
              ]}
            />
            {listData && listData.total > 20 && (
              <Pagination
                page={page}
                pageSize={20}
                total={listData.total}
                onPageChange={setPage}
                className="mt-4"
              />
            )}
          </>
        )}
        </AsyncContent>
      </Panel>

      {aiResult && (
        <motion.div
          initial={reducedMotion ? false : { opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-card p-5"
          data-testid="deals-at-risk-result"
        >
          <h3 className="font-heading text-base font-semibold">At-risk deals (AI)</h3>
          <AiResultMeta
            contextUsed={aiResult.contextUsed}
            feedback={{ content: aiResult.summary, feature: "deals_at_risk", clientId }}
          />
        </motion.div>
      )}

      {pipeline && clientId && (
        <CreateDealModal
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          clientId={clientId}
          pipeline={pipeline}
        />
      )}

      <DealDrawer
        deal={dealDrawer.record}
        open={dealDrawer.open}
        onClose={dealDrawer.close}
        loading={dealDrawer.loading}
        pipeline={pipeline}
        onMarkWon={(d) => markWon.mutate(d._id)}
        onMarkLost={(d) => {
          setLostDeal(d);
          dealDrawer.close();
        }}
      />

      <LostReasonModal
        open={!!lostDeal}
        deal={lostDeal}
        onClose={() => setLostDeal(null)}
        onSaved={() => queryClient.invalidateQueries({ queryKey: ["deals"] })}
      />
    </GrowPageShell>
  );
}
