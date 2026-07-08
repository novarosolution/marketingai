"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Reorder, useDragControls, motion } from "framer-motion";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { usePermissions } from "@/hooks/use-permissions";
import type {
  AudienceSegment,
  LeadForm,
  Paginated,
  WorkflowBuildResponse,
  WorkflowEnrollment,
  WorkflowStep,
  WorkflowStepType,
  WorkflowTriggerType,
  MarketingWorkflow,
} from "@/lib/types";
import { EngagePageShell } from "@/components/engage/engage-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { QueryError } from "@/components/ui/query-error";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { Table } from "@/components/ui/table";
import { useConfirm } from "@/components/ui/modal";
import { cn } from "@/lib/cn";

const TRIGGER_TYPES: WorkflowTriggerType[] = [
  "form_submit",
  "tag_added",
  "stage_change",
  "new_contact",
  "datetime",
  "webhook",
];

const STEP_TYPES: WorkflowStepType[] = ["action", "delay", "condition", "branch"];

const ACTION_TYPES = [
  "send_email",
  "send_sms",
  "send_whatsapp",
  "add_tag",
  "remove_tag",
  "change_stage",
  "create_task",
  "notify_team",
  "call_webhook",
];

const TRIGGER_ICON: Record<WorkflowTriggerType, string> = {
  form_submit: "📋",
  tag_added: "🏷️",
  stage_change: "📈",
  new_contact: "👤",
  datetime: "🕐",
  webhook: "🔗",
};

const STEP_ICON: Record<WorkflowStepType, string> = {
  action: "⚡",
  delay: "⏳",
  condition: "❓",
  branch: "🔀",
};

const STEP_COLOR: Record<WorkflowStepType, string> = {
  action: "border-accent-royal/40 bg-accent-royal/10",
  delay: "border-text-muted/40 bg-navy-deep/60",
  condition: "border-status-green/40 bg-status-green/10",
  branch: "border-accent-cyan/40 bg-accent-cyan/10",
};

function newStep(type: WorkflowStepType): WorkflowStep {
  const defaults: Record<WorkflowStepType, Record<string, string>> = {
    action: { action: "add_tag", tag: "workflow" },
    delay: { duration: "1h" },
    condition: { field: "lifecycleStage", op: "eq", value: "lead" },
    branch: { trueStepId: "", falseStepId: "" },
  };
  return {
    id: `s_${Date.now().toString(36)}`,
    type,
    label: type.charAt(0).toUpperCase() + type.slice(1),
    config: defaults[type],
  };
}

function Connector() {
  return (
    <div className="flex flex-col items-center py-1">
      <div className="h-6 w-0.5 bg-gradient-to-b from-accent-royal/50 to-accent-cyan/50" />
      <span className="text-[10px] text-text-muted">↓</span>
    </div>
  );
}

function TriggerNode({
  trigger,
  onChange,
}: {
  trigger: { type: WorkflowTriggerType; config: Record<string, string> };
  onChange: (t: { type: WorkflowTriggerType; config: Record<string, string> }) => void;
}) {
  return (
    <motion.div
      layout
      className="rounded-card-lg border-2 border-accent-cyan/50 bg-accent-cyan/10 p-4"
    >
      <p className="text-[10px] font-semibold uppercase tracking-wide text-accent-cyan">
        Trigger
      </p>
      <div className="mt-2 flex items-center gap-2">
        <span className="text-xl">{TRIGGER_ICON[trigger.type]}</span>
        <select
          value={trigger.type}
          onChange={(e) =>
            onChange({ type: e.target.value as WorkflowTriggerType, config: {} })
          }
          className="flex-1 rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
        >
          {TRIGGER_TYPES.map((t) => (
            <option key={t} value={t}>
              {t.replace(/_/g, " ")}
            </option>
          ))}
        </select>
      </div>
      <div className="mt-2 space-y-1">
        {trigger.type === "form_submit" && (
          <input
            placeholder="Form ID (optional)"
            value={trigger.config.formId || ""}
            onChange={(e) =>
              onChange({ ...trigger, config: { ...trigger.config, formId: e.target.value } })
            }
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
          />
        )}
        {trigger.type === "tag_added" && (
          <input
            placeholder="Tag name"
            value={trigger.config.tag || ""}
            onChange={(e) =>
              onChange({ ...trigger, config: { ...trigger.config, tag: e.target.value } })
            }
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
          />
        )}
        {trigger.type === "stage_change" && (
          <>
            <input
              placeholder="To stage (e.g. mql)"
              value={trigger.config.toStage || ""}
              onChange={(e) =>
                onChange({ ...trigger, config: { ...trigger.config, toStage: e.target.value } })
              }
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
            />
            <input
              placeholder="From stage (optional)"
              value={trigger.config.fromStage || ""}
              onChange={(e) =>
                onChange({
                  ...trigger,
                  config: { ...trigger.config, fromStage: e.target.value },
                })
              }
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
            />
          </>
        )}
        {trigger.type === "datetime" && (
          <>
            <input
              placeholder="Time (09:00)"
              value={trigger.config.at || "09:00"}
              onChange={(e) =>
                onChange({ ...trigger, config: { ...trigger.config, at: e.target.value } })
              }
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
            />
            <input
              placeholder="Segment ID"
              value={trigger.config.segmentId || ""}
              onChange={(e) =>
                onChange({
                  ...trigger,
                  config: { ...trigger.config, segmentId: e.target.value },
                })
              }
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
            />
          </>
        )}
        {trigger.type === "webhook" && (
          <input
            placeholder="Webhook key (secret)"
            value={trigger.config.key || ""}
            onChange={(e) =>
              onChange({ ...trigger, config: { ...trigger.config, key: e.target.value } })
            }
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
          />
        )}
      </div>
    </motion.div>
  );
}

function StepNode({ step }: { step: WorkflowStep }) {
  return (
    <motion.div
      layout
      className={cn(
        "rounded-card-lg border p-3 min-w-[200px] max-w-[240px]",
        STEP_COLOR[step.type]
      )}
    >
      <div className="flex items-center gap-1.5">
        <span>{STEP_ICON[step.type]}</span>
        <span className="text-[10px] font-semibold uppercase tracking-wide text-text-muted">
          {step.type}
        </span>
      </div>
      <p className="mt-1 font-heading text-sm font-medium text-text-primary line-clamp-2">
        {step.label}
      </p>
      {step.type === "action" && step.config.action && (
        <p className="mt-0.5 text-[10px] text-text-muted">{String(step.config.action)}</p>
      )}
      {step.type === "delay" && (
        <p className="mt-0.5 text-[10px] text-text-muted">{step.config.duration || "1h"}</p>
      )}
    </motion.div>
  );
}

function StepEditorRow({
  step,
  allSteps,
  onChange,
  onRemove,
}: {
  step: WorkflowStep;
  allSteps: WorkflowStep[];
  onChange: (s: WorkflowStep) => void;
  onRemove: () => void;
}) {
  const controls = useDragControls();
  const cfg = step.config;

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
          onChange={(e) => {
            const ns = newStep(e.target.value as WorkflowStepType);
            onChange({ ...ns, id: step.id, label: step.label || ns.label });
          }}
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
          className="flex-1 rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-sm"
          placeholder="Label"
        />
        <button type="button" onClick={onRemove} className="text-xs text-status-red">
          ✕
        </button>
      </div>

      <div className="mt-2 space-y-1 pl-6">
        {step.type === "action" && (
          <>
            <select
              value={String(cfg.action || "add_tag")}
              onChange={(e) =>
                onChange({ ...step, config: { ...cfg, action: e.target.value } })
              }
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
            >
              {ACTION_TYPES.map((a) => (
                <option key={a} value={a}>
                  {a.replace(/_/g, " ")}
                </option>
              ))}
            </select>
            {["add_tag", "remove_tag"].includes(String(cfg.action)) && (
              <input
                placeholder="Tag"
                value={String(cfg.tag || "")}
                onChange={(e) =>
                  onChange({ ...step, config: { ...cfg, tag: e.target.value } })
                }
                className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
              />
            )}
            {cfg.action === "change_stage" && (
              <input
                placeholder="Stage (lead/mql/sql/customer)"
                value={String(cfg.stage || "")}
                onChange={(e) =>
                  onChange({ ...step, config: { ...cfg, stage: e.target.value } })
                }
                className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
              />
            )}
            {["send_email", "send_sms", "send_whatsapp"].includes(String(cfg.action)) && (
              <textarea
                placeholder="Message body (use {{name}})"
                value={String(cfg.body || cfg.subject || "")}
                onChange={(e) =>
                  onChange({
                    ...step,
                    config: {
                      ...cfg,
                      body: e.target.value,
                      subject: cfg.action === "send_email" ? e.target.value : cfg.subject,
                    },
                  })
                }
                rows={2}
                className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
              />
            )}
            {cfg.action === "create_task" && (
              <>
                <input
                  placeholder="Task title"
                  value={String(cfg.title || "")}
                  onChange={(e) =>
                    onChange({ ...step, config: { ...cfg, title: e.target.value } })
                  }
                  className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
                />
                <textarea
                  placeholder="Task body"
                  value={String(cfg.body || "")}
                  onChange={(e) =>
                    onChange({ ...step, config: { ...cfg, body: e.target.value } })
                  }
                  rows={2}
                  className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
                />
              </>
            )}
            {cfg.action === "notify_team" && (
              <input
                placeholder="Notification message"
                value={String(cfg.message || "")}
                onChange={(e) =>
                  onChange({ ...step, config: { ...cfg, message: e.target.value } })
                }
                className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
              />
            )}
            {cfg.action === "call_webhook" && (
              <input
                placeholder="Webhook URL"
                value={String(cfg.url || "")}
                onChange={(e) =>
                  onChange({ ...step, config: { ...cfg, url: e.target.value } })
                }
                className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
              />
            )}
          </>
        )}
        {step.type === "delay" && (
          <input
            placeholder="Duration (30m, 1h, 1d)"
            value={String(cfg.duration || "1h")}
            onChange={(e) =>
              onChange({ ...step, config: { ...cfg, duration: e.target.value } })
            }
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
          />
        )}
        {step.type === "condition" && (
          <>
            <input
              placeholder="Field"
              value={String(cfg.field || "lifecycleStage")}
              onChange={(e) =>
                onChange({ ...step, config: { ...cfg, field: e.target.value } })
              }
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
            />
            <input
              placeholder="Value"
              value={String(cfg.value || "")}
              onChange={(e) =>
                onChange({ ...step, config: { ...cfg, value: e.target.value } })
              }
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
            />
          </>
        )}
        {step.type === "branch" && (
          <>
            <select
              value={String(cfg.trueStepId || "")}
              onChange={(e) =>
                onChange({ ...step, config: { ...cfg, trueStepId: e.target.value } })
              }
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
            >
              <option value="">True → next</option>
              {allSteps.filter((s) => s.id !== step.id).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label} ({s.id})
                </option>
              ))}
            </select>
            <select
              value={String(cfg.falseStepId || "")}
              onChange={(e) =>
                onChange({ ...step, config: { ...cfg, falseStepId: e.target.value } })
              }
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
            >
              <option value="">False → next</option>
              {allSteps.filter((s) => s.id !== step.id).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label} ({s.id})
                </option>
              ))}
            </select>
          </>
        )}
      </div>
    </Reorder.Item>
  );
}

export function WorkflowsPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { canManage } = usePermissions();

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [active, setActive] = useState(false);
  const [search, setSearch] = useState("");
  const [activeFilter, setActiveFilter] = useState("");
  const debouncedSearch = useDebouncedValue(search, 300);
  const [trigger, setTrigger] = useState<{ type: WorkflowTriggerType; config: Record<string, string> }>({
    type: "new_contact",
    config: {},
  });
  const [steps, setSteps] = useState<WorkflowStep[]>([]);
  const [aiGoal, setAiGoal] = useState("");
  const [aiRationale, setAiRationale] = useState("");

  const { data: workflows, isLoading, isError, refetch } = useQuery({
    queryKey: ["workflows", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<MarketingWorkflow>>("/workflows", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const filteredWorkflows = useMemo(() => {
    let rows = workflows ?? [];
    if (activeFilter === "active") rows = rows.filter((w) => w.active);
    if (activeFilter === "draft") rows = rows.filter((w) => !w.active);
    if (debouncedSearch) {
      const q = debouncedSearch.toLowerCase();
      rows = rows.filter((w) => w.name.toLowerCase().includes(q));
    }
    return rows;
  }, [workflows, activeFilter, debouncedSearch]);

  const { data: enrollments } = useQuery({
    queryKey: ["workflow-enrollments", selectedId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<WorkflowEnrollment>>(
        `/workflows/${selectedId}/enrollments`,
        { params: { pageSize: 20 } }
      );
      return data.items;
    },
    enabled: !!selectedId,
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

  const { data: segments } = useQuery({
    queryKey: ["segments", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AudienceSegment>>("/segments", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const selected = workflows?.find((w) => w._id === selectedId);

  useEffect(() => {
    if (selected) {
      setName(selected.name);
      setActive(selected.active);
      setTrigger(selected.trigger as typeof trigger);
      setSteps(selected.steps);
    }
  }, [selected]);

  const saveMutation = useMutation({
    mutationFn: async () => {
      const payload = {
        clientId,
        name,
        trigger,
        steps,
        active,
      };
      if (selectedId) {
        const { data } = await api.patch<MarketingWorkflow>(`/workflows/${selectedId}`, payload);
        return data;
      }
      const { data } = await api.post<MarketingWorkflow>("/workflows", payload);
      return data;
    },
    onSuccess: (data) => {
      setSelectedId(data._id);
      queryClient.invalidateQueries({ queryKey: ["workflows", clientId] });
      toast("Workflow saved", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const aiBuildMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<WorkflowBuildResponse>("/ai/workflows/build", {
        clientId,
        goal: aiGoal,
      });
      return data;
    },
    onSuccess: (data) => {
      setName(data.name);
      setTrigger(data.trigger as typeof trigger);
      setSteps(data.steps as WorkflowStep[]);
      setAiRationale(data.rationale);
      toast("AI workflow generated — review and save", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/workflows/${id}`);
    },
    onSuccess: () => {
      toast("Workflow deleted", "success");
      setSelectedId(null);
      queryClient.invalidateQueries({ queryKey: ["workflows", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const retryEnrollment = useMutation({
    mutationFn: async (enrollmentId: string) => {
      await api.post(`/workflows/enrollments/${enrollmentId}/run`);
    },
    onSuccess: () => {
      toast("Enrollment run triggered", "success");
      queryClient.invalidateQueries({ queryKey: ["workflow-enrollments", selectedId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handleActiveToggle = async (checked: boolean) => {
    if (checked) {
      const ok = await confirm({
        title: "Activate workflow?",
        message: "Contacts matching the trigger will be enrolled automatically.",
        confirmLabel: "Activate",
      });
      if (ok) setActive(true);
    } else {
      setActive(false);
    }
  };

  const handleDelete = async () => {
    if (!selectedId) return;
    const ok = await confirm({
      title: "Delete workflow?",
      message: "This removes the automation and stops new enrollments.",
      confirmLabel: "Delete",
      variant: "danger",
    });
    if (ok) deleteMutation.mutate(selectedId);
  };

  const addStep = useCallback((type: WorkflowStepType) => {
    setSteps((prev) => [...prev, newStep(type)]);
  }, []);

  return (
    <EngagePageShell
      testId="workflows-page"
      title="Automation workflows"
      subtitle="Visual builder — triggers, conditions, actions, enrollments, and run history"
      action={
        <div className="flex flex-wrap gap-2">
          <Btn
            variant="ghost"
            size="sm"
            data-testid="new-workflow-btn"
            onClick={() => {
              setSelectedId(null);
              setName("New workflow");
              setActive(false);
              setTrigger({ type: "new_contact", config: {} });
              setSteps([]);
              setAiRationale("");
            }}
          >
            + New
          </Btn>
          <Btn size="sm" data-testid="save-workflow-btn" onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
            {saveMutation.isPending ? "Saving…" : "Save"}
          </Btn>
          {canManage && selectedId && (
            <Btn variant="danger" size="sm" onClick={handleDelete}>
              Delete
            </Btn>
          )}
        </div>
      }
      toolbar={
        <ListToolbar
          search={search}
          onSearchChange={setSearch}
          searchPlaceholder="Search workflows…"
          testId="workflows-search"
          filters={[
            {
              id: "active",
              label: "Status",
              value: activeFilter,
              onChange: setActiveFilter,
              options: [
                { value: "", label: "All" },
                { value: "active", label: "Active" },
                { value: "draft", label: "Draft" },
              ],
            },
          ]}
        />
      }
    >
    <div className="grid gap-4 xl:grid-cols-[240px_1fr_320px]">
      <Panel className="max-h-[80vh] overflow-y-auto p-3">
        <h2 className="mb-3 type-label text-text-primary">Workflows</h2>
        {isLoading ? (
          <PanelSkeleton rows={5} />
        ) : isError ? (
          <QueryError onRetry={() => refetch()} />
        ) : !filteredWorkflows.length ? (
          <ModuleEmptyState
            preset="workflows-empty"
            action={
              <Btn
                variant="primary"
                data-testid="new-workflow-btn"
                onClick={() => {
                  setSelectedId(null);
                  setName("New workflow");
                  setActive(false);
                  setTrigger({ type: "new_contact", config: {} });
                  setSteps([]);
                  setAiRationale("");
                }}
              >
                Create workflow
              </Btn>
            }
          />
        ) : (
          <ul className="space-y-1">
            {filteredWorkflows.map((w) => (
              <button
                key={w._id}
                type="button"
                onClick={() => setSelectedId(w._id)}
                className={cn(
                  "w-full rounded-card px-3 py-2 text-left text-sm",
                  selectedId === w._id
                    ? "bg-accent-royal/15 border border-accent-royal/30"
                    : "hover:bg-navy-deep/40"
                )}
              >
                <p className="font-medium truncate">{w.name}</p>
                <p className="text-[10px] text-text-muted">
                  {w.trigger.type.replace(/_/g, " ")} · {w.active ? "Active" : "Draft"}
                  {w.activeEnrollments ? ` · ${w.activeEnrollments} running` : ""}
                </p>
              </button>
            ))}
          </ul>
        )}
      </Panel>

      <Panel className="overflow-x-auto p-6">
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="flex-1 min-w-[200px] rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 font-heading text-lg font-semibold"
            placeholder="Workflow name"
          />
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={active}
              onChange={(e) => handleActiveToggle(e.target.checked)}
            />
            Active
          </label>
          <Btn onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending} className="hidden">
            {saveMutation.isPending ? "Saving…" : "Save"}
          </Btn>
        </div>

        <div className="flex flex-col items-center">
          <TriggerNode trigger={trigger} onChange={setTrigger} />
          {trigger.type === "form_submit" && forms?.length ? (
            <p className="mt-1 text-[10px] text-text-muted">
              Forms: {forms.map((f) => `${f.name} (${f._id.slice(-6)})`).join(", ")}
            </p>
          ) : null}
          {trigger.type === "datetime" && segments?.length ? (
            <p className="mt-1 text-[10px] text-text-muted">
              Segments: {segments.map((s) => `${s.name} (${s._id.slice(-6)})`).join(", ")}
            </p>
          ) : null}

          {steps.map((step) => (
            <div key={step.id} className="flex flex-col items-center">
              <Connector />
              <StepNode step={step} />
            </div>
          ))}

          <Connector />
          <div className="flex flex-wrap justify-center gap-2">
            {STEP_TYPES.map((t) => (
              <Btn key={t} variant="ghost" onClick={() => addStep(t)}>
                + {t}
              </Btn>
            ))}
          </div>
        </div>
      </Panel>

      <div className="space-y-4">
        <Panel className="p-4">
          <h3 className="font-heading text-sm font-semibold">Step editor</h3>
          <p className="mb-3 text-xs text-text-muted">Drag to reorder steps</p>
          {steps.length === 0 ? (
            <p className="text-sm text-text-muted">Add steps from the canvas</p>
          ) : (
            <Reorder.Group axis="y" values={steps} onReorder={setSteps} className="space-y-2">
              {steps.map((step) => (
                <StepEditorRow
                  key={step.id}
                  step={step}
                  allSteps={steps}
                  onChange={(s) => setSteps((prev) => prev.map((x) => (x.id === s.id ? s : x)))}
                  onRemove={() => setSteps((prev) => prev.filter((x) => x.id !== step.id))}
                />
              ))}
            </Reorder.Group>
          )}
        </Panel>

        <Panel className="p-4">
          <h3 className="font-heading text-sm font-semibold">AI builder</h3>
          <textarea
            value={aiGoal}
            onChange={(e) => setAiGoal(e.target.value)}
            rows={3}
            placeholder="Build an automation that nurtures form leads with WhatsApp after 1 hour"
            className="mt-2 w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
          />
          <Btn
            variant="ghost"
            className="mt-2 w-full"
            onClick={() => aiBuildMutation.mutate()}
            disabled={!aiGoal.trim() || aiBuildMutation.isPending}
          >
            {aiBuildMutation.isPending ? "Building…" : "Build an automation"}
          </Btn>
          {aiRationale && (
            <>
              <p className="mt-2 text-xs text-text-muted">{aiRationale}</p>
              <AiFeedbackBar
                className="mt-2"
                content={`${name}\n${aiRationale}\nSteps: ${steps.length}`}
                feature="workflow_build"
                prompt={aiGoal}
                clientId={clientId}
              />
            </>
          )}
        </Panel>

        {selectedId && enrollments && (
          <Panel className="p-4" data-testid="workflow-enrollments">
            <h3 className="font-heading text-sm font-semibold">Run history</h3>
            {enrollments.length === 0 ? (
              <p className="mt-2 text-xs text-text-muted">No enrollments yet</p>
            ) : (
              <Table<WorkflowEnrollment>
                data={enrollments}
                keyFn={(e) => e._id}
                stickyHeader
                columns={[
                  {
                    key: "status",
                    header: "Status",
                    render: (e) => (
                      <Badge
                        variant={
                          e.status === "completed"
                            ? "success"
                            : e.status === "failed"
                              ? "danger"
                              : "warning"
                        }
                        size="sm"
                      >
                        {e.status}
                      </Badge>
                    ),
                  },
                  {
                    key: "step",
                    header: "Step",
                    render: (e) => e.currentStepIndex + 1,
                  },
                  {
                    key: "started",
                    header: "Started",
                    render: (e) => new Date(e.startedAt).toLocaleString("en-IN"),
                  },
                  {
                    key: "actions",
                    header: "",
                    render: (e) =>
                      e.status === "failed" ? (
                        <Btn variant="ghost" className="text-xs" onClick={() => retryEnrollment.mutate(e._id)}>
                          Retry
                        </Btn>
                      ) : null,
                  },
                ]}
                className="mt-2"
              />
            )}
          </Panel>
        )}
      </div>
    </div>
    </EngagePageShell>
  );
}
