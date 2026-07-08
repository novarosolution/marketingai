"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Reorder, useDragControls, motion } from "framer-motion";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { usePermissions } from "@/hooks/use-permissions";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import {
  optimisticListUpdate,
  rollbackListUpdate,
} from "@/lib/optimistic-mutation";
import type {
  FunnelDesignResponse,
  FunnelStats,
  FunnelStep,
  FunnelStepType,
  LandingPage,
  LeadForm,
  MarketingFunnel,
  Paginated,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { Pagination } from "@/components/ui/pagination";
import { QueryError } from "@/components/ui/query-error";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { useConfirm } from "@/components/ui/modal";
import { GrowPageShell } from "@/components/grow/grow-page-shell";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { cn } from "@/lib/cn";

const PAGE_SIZE = 10;
const STEP_TYPES: FunnelStepType[] = ["page", "form", "email", "wait", "condition"];

const STEP_ICON: Record<FunnelStepType, string> = {
  page: "📄",
  form: "📋",
  email: "✉️",
  wait: "⏳",
  condition: "🔀",
};

const STEP_COLOR: Record<FunnelStepType, string> = {
  page: "border-accent-royal/40 bg-accent-royal/10",
  form: "border-accent-cyan/40 bg-accent-cyan/10",
  email: "border-status-amber/40 bg-status-amber/10",
  wait: "border-text-muted/40 bg-navy-deep/60",
  condition: "border-status-green/40 bg-status-green/10",
};

function newStep(type: FunnelStepType): FunnelStep {
  return {
    id: `s_${Date.now().toString(36)}`,
    type,
    ref: "",
    label: type.charAt(0).toUpperCase() + type.slice(1),
  };
}

function validateStepsClient(
  steps: FunnelStep[],
  pages: LandingPage[],
  forms: LeadForm[]
): string | null {
  if (!steps.length) return "Add at least one step";
  const slugs = new Set(pages.map((p) => p.slug));
  const formIds = new Set(forms.map((f) => f._id));
  for (let i = 0; i < steps.length; i++) {
    const s = steps[i];
    if (!s.ref.trim()) {
      return `Step ${i + 1} (${s.type}) needs a reference`;
    }
    if (s.type === "page" && pages.length && !slugs.has(s.ref)) {
      return `Step ${i + 1}: unknown page slug "${s.ref}"`;
    }
    if (s.type === "form" && forms.length && !formIds.has(s.ref)) {
      return `Step ${i + 1}: form not found`;
    }
  }
  return null;
}

function Connector({ conversion }: { conversion: number | null | undefined }) {
  return (
    <div className="flex shrink-0 flex-col items-center justify-center px-1 md:px-2">
      <div className="hidden h-0.5 w-8 bg-gradient-to-r from-accent-royal/50 to-accent-cyan/50 md:block md:w-12" />
      <span className="mt-1 whitespace-nowrap text-[10px] font-medium text-accent-cyan">
        {conversion != null ? `${conversion.toFixed(1)}%` : "—"}
      </span>
      <span className="text-[9px] text-text-muted">→</span>
    </div>
  );
}

function StepNode({
  step,
  stats,
  index,
  reducedMotion,
}: {
  step: FunnelStep;
  stats?: FunnelStats["steps"][0];
  index: number;
  reducedMotion: boolean;
}) {
  return (
    <motion.div
      layout={!reducedMotion}
      initial={reducedMotion ? false : { opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={reducedMotion ? { duration: 0 } : { delay: index * 0.06 }}
      className={cn(
        "flex min-w-[140px] max-w-[160px] flex-col rounded-card-lg border p-3",
        STEP_COLOR[step.type]
      )}
      data-testid={`funnel-step-${index}`}
    >
      <div className="flex items-center gap-1.5">
        <span>{STEP_ICON[step.type]}</span>
        <span className="text-[10px] font-semibold uppercase tracking-wide text-text-muted">
          {step.type}
        </span>
      </div>
      <p className="mt-1 font-heading text-sm font-medium text-text-primary line-clamp-2">
        {step.label || step.type}
      </p>
      {step.ref && (
        <p className="mt-0.5 truncate text-[10px] text-text-muted">{step.ref}</p>
      )}
      {stats && (
        <div className="mt-2 border-t border-border-hairline/60 pt-2 text-[10px]">
          <p className="text-text-secondary">
            <span className="font-semibold text-text-primary">{stats.entered}</span> entered
          </p>
          <p className="text-text-muted">
            {stats.completed} completed · {stats.conversionFromStart.toFixed(1)}% of start
          </p>
        </div>
      )}
    </motion.div>
  );
}

function StepEditorRow({
  step,
  pages,
  forms,
  onChange,
  onRemove,
  canWrite,
}: {
  step: FunnelStep;
  pages: LandingPage[];
  forms: LeadForm[];
  onChange: (s: FunnelStep) => void;
  onRemove: () => void;
  canWrite: boolean;
}) {
  const controls = useDragControls();

  return (
    <Reorder.Item
      value={step}
      dragListener={false}
      dragControls={controls}
      className="rounded-card border border-border-hairline bg-navy-deep/40 p-3"
    >
      <div className="flex items-center gap-2">
        {canWrite && (
          <button
            type="button"
            onPointerDown={(e) => controls.start(e)}
            className="cursor-grab text-text-muted"
            aria-label="Drag to reorder"
          >
            ⠿
          </button>
        )}
        <select
          value={step.type}
          disabled={!canWrite}
          onChange={(e) =>
            onChange({ ...step, type: e.target.value as FunnelStepType, ref: "" })
          }
          className="rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
        >
          {STEP_TYPES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <input
          value={step.label}
          disabled={!canWrite}
          onChange={(e) => onChange({ ...step, label: e.target.value })}
          placeholder="Label"
          className="flex-1 rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-sm"
        />
        {canWrite && (
          <button
            type="button"
            onClick={onRemove}
            className="text-xs text-status-red"
            aria-label="Remove step"
          >
            ✕
          </button>
        )}
      </div>
      <div className="mt-2">
        {step.type === "page" ? (
          <select
            value={step.ref}
            disabled={!canWrite}
            onChange={(e) => onChange({ ...step, ref: e.target.value })}
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
          >
            <option value="">Page slug…</option>
            {pages.map((p) => (
              <option key={p._id} value={p.slug}>
                {p.slug}
              </option>
            ))}
          </select>
        ) : step.type === "form" ? (
          <select
            value={step.ref}
            disabled={!canWrite}
            onChange={(e) => onChange({ ...step, ref: e.target.value })}
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
          >
            <option value="">Form…</option>
            {forms.map((f) => (
              <option key={f._id} value={f._id}>
                {f.name}
              </option>
            ))}
          </select>
        ) : (
          <input
            value={step.ref}
            disabled={!canWrite}
            onChange={(e) => onChange({ ...step, ref: e.target.value })}
            placeholder={
              step.type === "wait"
                ? "e.g. 2d"
                : step.type === "condition"
                  ? "e.g. has_tag:form-lead"
                  : "e.g. welcome-email"
            }
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
          />
        )}
      </div>
    </Reorder.Item>
  );
}

export function FunnelsPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { canWrite, canManage } = usePermissions();
  const reducedMotion = useReducedMotion();

  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search, 300);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [steps, setSteps] = useState<FunnelStep[]>([]);
  const [name, setName] = useState("");
  const [goal, setGoal] = useState("");
  const [aiRationale, setAiRationale] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);

  const listQueryKey = useMemo(
    () => ["funnels", clientId, page, debouncedSearch] as const,
    [clientId, page, debouncedSearch]
  );

  const {
    data: listData,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: listQueryKey,
    queryFn: async () => {
      const { data } = await api.get<Paginated<MarketingFunnel>>("/funnels", {
        params: {
          clientId,
          page,
          pageSize: PAGE_SIZE,
          ...(debouncedSearch ? { q: debouncedSearch } : {}),
        },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const funnels = useMemo(() => listData?.items ?? [], [listData?.items]);

  const { data: pages } = useQuery({
    queryKey: ["landing-pages", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<LandingPage>>("/landing-pages", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const { data: forms } = useQuery({
    queryKey: ["forms", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<LeadForm>>("/forms", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const loadFunnel = useCallback((f: MarketingFunnel) => {
    setSelectedId(f._id);
    setSteps(f.steps);
    setName(f.name);
    setAiRationale("");
    setValidationError(null);
  }, []);

  useEffect(() => {
    if (!funnels.length) {
      if (selectedId) setSelectedId(null);
      return;
    }
    if (!selectedId || !funnels.some((f) => f._id === selectedId)) {
      loadFunnel(funnels[0]);
    }
  }, [funnels, selectedId, loadFunnel]);

  const selected = funnels.find((f) => f._id === selectedId) ?? null;

  const {
    data: stats,
    isLoading: statsLoading,
    isError: statsError,
    error: statsErr,
    refetch: refetchStats,
  } = useQuery({
    queryKey: ["funnel-stats", selectedId],
    queryFn: async () => {
      const { data } = await api.get<FunnelStats>(`/funnels/${selectedId}/stats`);
      return data;
    },
    enabled: !!selectedId,
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!selected) throw new Error("No funnel selected");
      const { data } = await api.patch<MarketingFunnel>(`/funnels/${selected._id}`, {
        name: name.trim(),
        steps,
      });
      return data;
    },
    onMutate: async () => {
      if (!selected) return;
      return optimisticListUpdate<MarketingFunnel>({
        queryClient,
        queryKey: listQueryKey,
        itemId: selected._id,
        patch: { name: name.trim(), steps },
      });
    },
    onSuccess: () => {
      toast("Funnel saved", "success");
      queryClient.invalidateQueries({ queryKey: ["funnel-stats"] });
      setValidationError(null);
    },
    onError: (e, _v, ctx) => {
      rollbackListUpdate(queryClient, listQueryKey, ctx?.previous);
      toast(getErrorMessage(e), "error");
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: listQueryKey });
    },
  });

  const designMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<FunnelDesignResponse>("/ai/funnels/design", {
        clientId,
        goal: goal.trim() || "Generate more qualified leads via WhatsApp",
      });
      return data;
    },
    onSuccess: (data) => {
      setName(data.name);
      setSteps(data.steps);
      setAiRationale(data.rationale);
      toast("Funnel designed — save to keep", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<MarketingFunnel>("/funnels", {
        clientId,
        name: name.trim() || "New funnel",
        steps: steps.length ? steps : [newStep("page"), newStep("form")],
      });
      return data;
    },
    onSuccess: (data) => {
      toast("Funnel created", "success");
      queryClient.invalidateQueries({ queryKey: ["funnels", clientId] });
      loadFunnel(data);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: async (funnelId: string) => {
      await api.delete(`/funnels/${funnelId}`);
    },
    onSuccess: () => {
      toast("Funnel deleted", "success");
      setSelectedId(null);
      queryClient.invalidateQueries({ queryKey: ["funnels", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handleSave = () => {
    if (!name.trim()) {
      setValidationError("Funnel name is required");
      return;
    }
    const stepErr = validateStepsClient(steps, pages ?? [], forms ?? []);
    if (stepErr) {
      setValidationError(stepErr);
      return;
    }
    setValidationError(null);
    if (selected) saveMutation.mutate();
    else createMutation.mutate();
  };

  const handleRemoveStep = async (step: FunnelStep) => {
    const ok = await confirm({
      title: "Remove step?",
      message: `"${step.label || step.type}" will be removed from this funnel.`,
      confirmLabel: "Remove",
      variant: "danger",
    });
    if (ok) setSteps((prev) => prev.filter((x) => x.id !== step.id));
  };

  const handleDeleteFunnel = async () => {
    if (!selected) return;
    const ok = await confirm({
      title: "Delete funnel?",
      message: `"${selected.name}" and all its tracking events will be permanently removed.`,
      confirmLabel: "Delete",
      variant: "danger",
    });
    if (ok) deleteMutation.mutate(selected._id);
  };

  if (!clientId) {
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

  const dropOffSteps = stats?.steps.filter(
    (s, i) => i > 0 && (s.conversionFromPrevious ?? 100) < 70
  );

  return (
    <GrowPageShell
      testId="funnels-page"
      title="Marketing funnels"
      subtitle="Visual funnel builder with step-by-step conversion and drop-off analytics"
      toolbar={
        <ListToolbar
          search={search}
          onSearchChange={(v) => {
            setSearch(v);
            setPage(1);
          }}
          searchPlaceholder="Search funnels…"
          testId="funnels-search"
        />
      }
    >
      <Panel
        title="Funnels"
        subtitle="Connected steps with step-by-step conversion tracking"
        action={
          canWrite ? (
            <div className="flex flex-wrap gap-2">
              <Btn
                variant="ghost"
                className="text-xs"
                data-testid="new-funnel-btn"
                onClick={() => {
                  setSelectedId(null);
                  setName("");
                  setSteps([newStep("page"), newStep("form")]);
                  setAiRationale("");
                }}
                disabled={createMutation.isPending}
              >
                + New funnel
              </Btn>
              <Btn
                className="text-xs"
                data-testid="save-funnel-btn"
                onClick={handleSave}
                disabled={saveMutation.isPending || createMutation.isPending || !steps.length}
              >
                {saveMutation.isPending || createMutation.isPending ? "Saving…" : "Save"}
              </Btn>
              {canManage && selected && (
                <Btn
                  variant="danger"
                  className="text-xs"
                  data-testid="delete-funnel-btn"
                  onClick={handleDeleteFunnel}
                  disabled={deleteMutation.isPending}
                >
                  Delete
                </Btn>
              )}
            </div>
          ) : undefined
        }
      >
        {isLoading ? (
          <PanelSkeleton rows={5} />
        ) : isError ? (
          <QueryError message={getErrorMessage(error)} onRetry={() => refetch()} />
        ) : !funnels.length && !selectedId ? (
          <ModuleEmptyState
            preset={debouncedSearch ? undefined : "funnels-empty"}
            icon={debouncedSearch ? "search" : undefined}
            title={debouncedSearch ? "No funnels match" : undefined}
            whatIs={debouncedSearch ? "Try a different search term." : undefined}
            description={
              debouncedSearch
                ? "Clear search or create a new funnel."
                : "Design a funnel with AI or create one manually."
            }
            action={
              canWrite ? (
                <Btn variant="primary" data-testid="create-funnel-btn" onClick={() => createMutation.mutate()}>
                  Create funnel
                </Btn>
              ) : undefined
            }
          />
        ) : (
          <>
            {listData && listData.total > PAGE_SIZE && (
              <Pagination
                page={page}
                pageSize={PAGE_SIZE}
                total={listData.total}
                onPageChange={setPage}
                className="mb-4"
              />
            )}

            <div className="mb-4 flex flex-wrap gap-2">
              {funnels.map((f) => (
                <button
                  key={f._id}
                  type="button"
                  onClick={() => loadFunnel(f)}
                  className={cn(
                    "rounded-full border px-3 py-1 text-xs transition-colors",
                    selectedId === f._id
                      ? "border-accent-cyan text-accent-cyan"
                      : "border-border-hairline text-text-muted hover:border-accent-cyan/40"
                  )}
                  data-testid={`funnel-tab-${f._id}`}
                >
                  {f.name}
                </button>
              ))}
            </div>

            <FormField label="Funnel name" name="funnelName" required error={validationError ?? undefined}>
              <Input
                id="funnelName"
                name="funnelName"
                value={name}
                disabled={!canWrite}
                onChange={(e) => {
                  setName(e.target.value);
                  if (validationError) setValidationError(null);
                }}
                placeholder="Funnel name"
                data-testid="funnel-name-input"
              />
            </FormField>

            {statsLoading ? (
              <div className="my-4">
                <PanelSkeleton rows={1} />
              </div>
            ) : statsError ? (
              <QueryError
                message={getErrorMessage(statsErr)}
                onRetry={() => refetchStats()}
                className="my-4"
              />
            ) : stats ? (
              <div className="my-4 space-y-3">
                <div className="flex flex-wrap items-center gap-4 text-sm">
                  <span className="text-text-muted">
                    Overall conversion:{" "}
                    <span className="font-semibold text-accent-cyan">
                      {stats.overallConversion.toFixed(1)}%
                    </span>
                  </span>
                </div>
                {dropOffSteps && dropOffSteps.length > 0 && (
                  <div
                    className="rounded-card border border-status-amber/30 bg-status-amber/5 p-3"
                    data-testid="funnel-dropoff"
                  >
                    <p className="type-caption font-semibold text-status-amber">
                      Stage drop-off alerts
                    </p>
                    <ul className="mt-2 space-y-1 text-xs text-text-secondary">
                      {stats.steps.map((s, i) => {
                        if (i === 0) return null;
                        const drop = 100 - (s.conversionFromPrevious ?? 100);
                        return (
                          <li key={s.index} className="flex flex-wrap items-center gap-2">
                            <span>{steps[i]?.label ?? `Step ${i + 1}`}</span>
                            <Badge
                              variant={drop > 30 ? "danger" : drop > 15 ? "warning" : "muted"}
                              size="sm"
                            >
                              {drop.toFixed(0)}% drop from previous
                            </Badge>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                )}
              </div>
            ) : null}

            <div className="mb-8 overflow-x-auto pb-2" data-testid="funnel-flow">
              <div className="flex min-w-min items-center gap-0 px-1">
                {steps.map((step, i) => (
                  <div key={step.id} className="flex items-center">
                    <StepNode
                      step={step}
                      stats={stats?.steps[i]}
                      index={i}
                      reducedMotion={reducedMotion}
                    />
                    {i < steps.length - 1 && (
                      <Connector conversion={stats?.steps[i + 1]?.conversionFromPrevious} />
                    )}
                  </div>
                ))}
              </div>
            </div>

            {canWrite && (
              <div className="mb-6 rounded-card-lg border border-accent-royal/25 bg-accent-royal/5 p-4">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-accent-cyan">
                  AI: Design a funnel
                </p>
                <div className="mt-2 flex flex-col gap-2 sm:flex-row">
                  <input
                    value={goal}
                    onChange={(e) => setGoal(e.target.value)}
                    placeholder="Design a funnel to achieve… e.g. 100 gym sign-ups in Q3"
                    className="flex-1 rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
                    data-testid="funnel-goal-input"
                  />
                  <Btn
                    variant="ghost"
                    className="text-xs shrink-0"
                    data-testid="funnel-design-btn"
                    onClick={() => designMutation.mutate()}
                    disabled={designMutation.isPending}
                  >
                    {designMutation.isPending ? "Designing…" : "✨ Design funnel"}
                  </Btn>
                </div>
                {aiRationale && (
                  <>
                    <p className="mt-2 text-xs text-text-secondary">{aiRationale}</p>
                    <AiFeedbackBar
                      className="mt-2"
                      content={`${name}\n${aiRationale}`}
                      feature="generic"
                      prompt={goal}
                      clientId={clientId}
                    />
                  </>
                )}
              </div>
            )}

            <div className="space-y-2">
              {canWrite && (
                <div className="mb-2 flex flex-wrap gap-1">
                  {STEP_TYPES.map((t) => (
                    <Btn
                      key={t}
                      variant="ghost"
                      className="text-[10px] px-2 py-1 capitalize"
                      onClick={() => setSteps((prev) => [...prev, newStep(t)])}
                    >
                      + {t}
                    </Btn>
                  ))}
                </div>
              )}
              <Reorder.Group
                axis="y"
                values={steps}
                onReorder={setSteps}
                className="space-y-2"
              >
                {steps.map((step) => (
                  <StepEditorRow
                    key={step.id}
                    step={step}
                    pages={pages ?? []}
                    forms={forms ?? []}
                    canWrite={canWrite}
                    onChange={(s) =>
                      setSteps((prev) => prev.map((x) => (x.id === s.id ? s : x)))
                    }
                    onRemove={() => handleRemoveStep(step)}
                  />
                ))}
              </Reorder.Group>
            </div>

            {steps.some((s) => s.type === "page" && s.ref) && selectedId && (
              <p className="mt-4 text-xs text-text-muted">
                Track page visits:{" "}
                <Link
                  href={`/p/${steps.find((s) => s.type === "page")?.ref}?funnel=${selectedId}&step=0`}
                  className="text-accent-cyan hover:underline"
                  target="_blank"
                >
                  /p/{steps.find((s) => s.type === "page")?.ref}
                </Link>
              </p>
            )}
          </>
        )}
      </Panel>
    </GrowPageShell>
  );
}
