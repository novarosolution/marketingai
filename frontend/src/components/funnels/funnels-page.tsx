"use client";

import { useCallback, useEffect, useState } from "react";
import { Reorder, useDragControls, motion } from "framer-motion";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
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
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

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

function Connector({
  conversion,
}: {
  conversion: number | null | undefined;
}) {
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
}: {
  step: FunnelStep;
  stats?: FunnelStats["steps"][0];
  index: number;
}) {
  return (
    <motion.div
      layout
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ delay: index * 0.06 }}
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
            {stats.conversionFromStart.toFixed(1)}% of start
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
}: {
  step: FunnelStep;
  pages: LandingPage[];
  forms: LeadForm[];
  onChange: (s: FunnelStep) => void;
  onRemove: () => void;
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
        <button
          type="button"
          onPointerDown={(e) => controls.start(e)}
          className="cursor-grab text-text-muted"
        >
          ⠿
        </button>
        <select
          value={step.type}
          onChange={(e) =>
            onChange({ ...step, type: e.target.value as FunnelStepType })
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
          onChange={(e) => onChange({ ...step, label: e.target.value })}
          placeholder="Label"
          className="flex-1 rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-sm"
        />
        <button type="button" onClick={onRemove} className="text-xs text-status-red">
          ✕
        </button>
      </div>
      <div className="mt-2">
        {step.type === "page" ? (
          <select
            value={step.ref}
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
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [steps, setSteps] = useState<FunnelStep[]>([]);
  const [name, setName] = useState("");
  const [goal, setGoal] = useState("");
  const [aiRationale, setAiRationale] = useState("");

  const { data: funnels, isLoading } = useQuery({
    queryKey: ["funnels", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<MarketingFunnel>>("/funnels", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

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
  }, []);

  useEffect(() => {
    if (funnels?.length && !selectedId) {
      loadFunnel(funnels[0]);
    }
  }, [funnels, selectedId, loadFunnel]);

  const selected = funnels?.find((f) => f._id === selectedId) ?? null;

  const { data: stats } = useQuery({
    queryKey: ["funnel-stats", selectedId],
    queryFn: async () => {
      const { data } = await api.get<FunnelStats>(`/funnels/${selectedId}/stats`);
      return data;
    },
    enabled: !!selectedId,
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!selected) return;
      const { data } = await api.patch<MarketingFunnel>(`/funnels/${selected._id}`, {
        name,
        steps,
      });
      return data;
    },
    onSuccess: () => {
      toast("Funnel saved", "success");
      queryClient.invalidateQueries({ queryKey: ["funnels", clientId] });
      queryClient.invalidateQueries({ queryKey: ["funnel-stats"] });
    },
    onError: (e) => toast(getErrorMessage(e)),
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
    onError: (e) => toast(getErrorMessage(e)),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<MarketingFunnel>("/funnels", {
        clientId,
        name: name || "New funnel",
        steps: steps.length ? steps : [newStep("page"), newStep("form")],
      });
      return data;
    },
    onSuccess: (data) => {
      toast("Funnel created", "success");
      queryClient.invalidateQueries({ queryKey: ["funnels", clientId] });
      loadFunnel(data);
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  if (!clientId) {
    return (
      <EmptyState title="No client selected" description="Pick a client to manage funnels." />
    );
  }

  return (
    <div className="space-y-6" data-testid="funnels-page">
      <Panel
        title="Funnels"
        subtitle="Connected steps with step-by-step conversion tracking"
        action={
          <div className="flex flex-wrap gap-2">
            <Btn variant="ghost" className="text-xs" onClick={() => createMutation.mutate()}>
              + New funnel
            </Btn>
            <Btn
              className="text-xs"
              onClick={() => (selected ? saveMutation.mutate() : createMutation.mutate())}
              disabled={!steps.length}
            >
              Save
            </Btn>
          </div>
        }
      >
        {isLoading ? (
          <PanelSkeleton />
        ) : !funnels?.length && !steps.length ? (
          <EmptyState
            title="No funnels yet"
            description="Design a funnel with AI or create one manually."
            action={<Btn onClick={() => createMutation.mutate()}>Create funnel</Btn>}
          />
        ) : (
          <>
            <div className="mb-4 flex flex-wrap gap-2">
              {funnels?.map((f) => (
                <button
                  key={f._id}
                  type="button"
                  onClick={() => loadFunnel(f)}
                  className={cn(
                    "rounded-full border px-3 py-1 text-xs",
                    selectedId === f._id
                      ? "border-accent-cyan text-accent-cyan"
                      : "border-border-hairline text-text-muted"
                  )}
                >
                  {f.name}
                </button>
              ))}
            </div>

            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mb-4 w-full max-w-md rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 font-heading text-sm"
              placeholder="Funnel name"
            />

            {stats && (
              <div className="mb-6 flex items-center gap-4 text-sm">
                <span className="text-text-muted">
                  Overall conversion:{" "}
                  <span className="font-semibold text-accent-cyan">
                    {stats.overallConversion.toFixed(1)}%
                  </span>
                </span>
              </div>
            )}

            <div
              className="mb-8 overflow-x-auto pb-2"
              data-testid="funnel-flow"
            >
              <div className="flex min-w-min items-center gap-0 px-1">
                {steps.map((step, i) => (
                  <div key={step.id} className="flex items-center">
                    <StepNode
                      step={step}
                      stats={stats?.steps[i]}
                      index={i}
                    />
                    {i < steps.length - 1 && (
                      <Connector
                        conversion={stats?.steps[i + 1]?.conversionFromPrevious}
                      />
                    )}
                  </div>
                ))}
              </div>
            </div>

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
                <p className="mt-2 text-xs text-text-secondary">{aiRationale}</p>
              )}
            </div>

            <div className="space-y-2">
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
              <Reorder.Group axis="y" values={steps} onReorder={setSteps} className="space-y-2">
                {steps.map((step) => (
                  <StepEditorRow
                    key={step.id}
                    step={step}
                    pages={pages ?? []}
                    forms={forms ?? []}
                    onChange={(s) =>
                      setSteps((prev) => prev.map((x) => (x.id === s.id ? s : x)))
                    }
                    onRemove={() =>
                      setSteps((prev) => prev.filter((x) => x.id !== step.id))
                    }
                  />
                ))}
              </Reorder.Group>
            </div>

            {steps.some((s) => s.type === "page" && s.ref) && (
              <p className="mt-4 text-xs text-text-muted">
                Track page visits:{" "}
                <Link
                  href={`/p/${steps.find((s) => s.type === "page")?.ref}?funnel=${selectedId ?? ""}&step=0`}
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
    </div>
  );
}
