"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useAuth } from "@/contexts/auth-context";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { usePermissions } from "@/hooks/use-permissions";
import { useSavedViews } from "@/hooks/use-saved-views";
import {
  optimisticListUpdate,
  rollbackListUpdate,
} from "@/lib/optimistic-mutation";
import type {
  Activity,
  ActivityType,
  Contact,
  ContactSummarizeResponse,
  LeadScorePrediction,
  LifecycleStage,
  Paginated,
} from "@/lib/types";
import { formatShortDate } from "@/lib/format";
import { Panel } from "@/components/ui/panel";
import { PageActionsBar } from "@/components/ui/page-shell";
import { Btn } from "@/components/ui/btn";
import { Table } from "@/components/ui/table";
import { EmptyState } from "@/components/ui/empty-state";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { Drawer } from "@/components/ui/drawer";
import { Tabs, TabPanel } from "@/components/ui/tabs";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { Pagination } from "@/components/ui/pagination";
import { ActivityTimeline } from "@/components/ui/activity-timeline";
import { TextAreaField } from "@/components/ui/form-field";
import { useConfirm } from "@/components/ui/modal";
import { QueryError } from "@/components/ui/query-error";
import { PredictionCard } from "@/components/predictions/prediction-card";
import { AiResultMeta } from "@/components/ai/ai-result-meta";
import { cn } from "@/lib/cn";
import {
  CreateContactModal,
  DedupModal,
  FieldBuilderModal,
  ImportMapperModal,
} from "@/components/crm/crm-modals";
import type { AudienceSegment } from "@/lib/types";

const STAGES: LifecycleStage[] = ["lead", "mql", "sql", "customer", "lost"];

const STAGE_STYLE: Record<LifecycleStage, string> = {
  lead: "bg-accent-royal/15 text-accent-cyan border-accent-royal/30",
  mql: "bg-status-amber/15 text-status-amber border-status-amber/30",
  sql: "bg-accent-cyan/10 text-accent-cyan border-accent-cyan/30",
  customer: "bg-status-green/15 text-status-green border-status-green/30",
  lost: "bg-text-muted/15 text-text-muted border-border-hairline",
};

const ACTIVITY_ICON: Record<ActivityType, string> = {
  note: "📝",
  call: "📞",
  email: "✉️",
  whatsapp: "💬",
  meeting: "📅",
  status: "🔄",
};

type ContactFilters = {
  search: string;
  stage: LifecycleStage | "";
  tag: string;
  ownerFilter: "" | "mine";
  segmentId: string;
  sortBy: string;
};

const SORT_OPTIONS = [
  { value: "score", label: "Score (high → low)" },
  { value: "activity", label: "Last activity" },
  { value: "name", label: "Name (A → Z)" },
  { value: "created", label: "Newest first" },
];

function StageBadge({ stage }: { stage: LifecycleStage }) {
  return (
    <span
      className={cn(
        "inline-flex rounded-full border px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide",
        STAGE_STYLE[stage]
      )}
    >
      {stage}
    </span>
  );
}

function ScoreBar({ score }: { score: number }) {
  const pct = Math.min(100, Math.max(0, score));
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-navy-base">
        <div
          className="h-full rounded-full bg-accent-gradient"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs tabular-nums text-text-secondary">{score}</span>
    </div>
  );
}

function ContactDrawer({
  contact,
  open,
  onClose,
  listQueryKey,
}: {
  contact: Contact | null;
  open: boolean;
  onClose: () => void;
  listQueryKey: unknown[];
}) {
  const { user } = useAuth();
  const { canManage } = usePermissions();
  const confirm = useConfirm();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"overview" | "activity" | "ai">("overview");
  const [noteBody, setNoteBody] = useState("");
  const [callBody, setCallBody] = useState("");
  const [waMsg, setWaMsg] = useState("Hi! Following up from Novaro.");
  const [aiResult, setAiResult] = useState<ContactSummarizeResponse | null>(null);
  const [quickAction, setQuickAction] = useState<"note" | "call" | "whatsapp" | null>(
    null
  );

  useEffect(() => {
    if (open) setTab("overview");
  }, [open, contact?._id]);

  const { data: activities, isLoading: activitiesLoading } = useQuery({
    queryKey: ["activities", contact?._id],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Activity>>("/activities", {
        params: { contactId: contact!._id, pageSize: 50 },
      });
      return data.items;
    },
    enabled: open && !!contact,
  });

  const { data: leadPrediction, isLoading: leadPredLoading } = useQuery({
    queryKey: ["predictions", "lead", contact?._id],
    queryFn: async () => {
      const { data } = await api.get<LeadScorePrediction>(
        `/predictions/leads/${contact!._id}`,
        { params: { includeNarrative: true } }
      );
      return data;
    },
    enabled: open && !!contact,
  });

  const invalidate = useCallback(() => {
    if (!contact) return;
    queryClient.invalidateQueries({ queryKey: ["activities", contact._id] });
    queryClient.invalidateQueries({ queryKey: listQueryKey });
  }, [queryClient, contact, listQueryKey]);

  const stageMutation = useMutation({
    mutationFn: async (lifecycleStage: LifecycleStage) => {
      const { data } = await api.patch<Contact>(`/contacts/${contact!._id}`, {
        lifecycleStage,
      });
      return data;
    },
    onMutate: async (lifecycleStage) => {
      if (!contact) return;
      await queryClient.cancelQueries({ queryKey: listQueryKey });
      const previous = queryClient.getQueryData<Paginated<Contact>>(listQueryKey);
      optimisticListUpdate<Contact>({
        queryClient,
        queryKey: listQueryKey,
        itemId: contact._id,
        patch: { lifecycleStage },
      });
      return { previous };
    },
    onSuccess: async (updated) => {
      await api.post("/activities", {
        contactId: contact!._id,
        type: "status",
        body: `Stage updated to ${updated.lifecycleStage}`,
      });
      toast("Lifecycle stage updated", "success");
      invalidate();
    },
    onError: (e, _, ctx) => {
      rollbackListUpdate(queryClient, listQueryKey, ctx?.previous);
      toast(getErrorMessage(e), "error");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async () => {
      await api.delete(`/contacts/${contact!._id}`);
    },
    onSuccess: () => {
      toast("Contact deleted", "success");
      queryClient.invalidateQueries({ queryKey: listQueryKey });
      onClose();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handleDelete = async () => {
    const ok = await confirm({
      title: "Delete contact?",
      message: `This permanently removes ${contact?.name} and all activity history. This cannot be undone.`,
      confirmLabel: "Delete",
      variant: "danger",
    });
    if (ok) deleteMutation.mutate();
  };

  const activityMutation = useMutation({
    mutationFn: async (payload: { type: ActivityType; body: string }) => {
      const { data } = await api.post<Activity>("/activities", {
        contactId: contact!._id,
        type: payload.type,
        body: payload.body,
      });
      return data;
    },
    onSuccess: () => {
      toast("Activity logged", "success");
      setNoteBody("");
      setCallBody("");
      setQuickAction(null);
      invalidate();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const summarizeMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<ContactSummarizeResponse>(
        "/ai/crm/summarize-contact",
        { contactId: contact!._id }
      );
      return data;
    },
    onSuccess: (data) => {
      setAiResult(data);
      toast("AI summary ready — review before acting", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const sendWhatsApp = async () => {
    if (!contact) return;
    const phone = (contact.whatsapp || contact.phone).replace(/\D/g, "");
    if (!phone) {
      toast("No WhatsApp number on file", "error");
      return;
    }
    const ok = await confirm({
      title: "Open WhatsApp?",
      message: "This opens WhatsApp to send a message. The conversation will be logged as activity.",
      confirmLabel: "Open WhatsApp",
    });
    if (!ok) return;
    const url = `https://wa.me/91${phone.replace(/^91/, "")}?text=${encodeURIComponent(waMsg)}`;
    window.open(url, "_blank", "noopener,noreferrer");
    activityMutation.mutate({ type: "whatsapp", body: waMsg });
  };

  const handleDpdpExport = async () => {
    if (!contact) return;
    try {
      const res = await api.get(`/contacts/${contact._id}/export`, {
        responseType: "blob",
      });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `contact-${contact._id}-export.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast("DPDP export downloaded", "success");
    } catch (e) {
      toast(getErrorMessage(e), "error");
    }
  };

  const handleDpdpErase = async () => {
    if (!contact) return;
    const ok = await confirm({
      title: "Erase contact data (DPDP)?",
      message:
        "Permanently deletes this contact and all linked messages/activities. Deals may remain anonymized. Cannot be undone.",
      confirmLabel: "Erase data",
      variant: "danger",
    });
    if (!ok) return;
    try {
      await api.post(`/contacts/${contact._id}/erase`);
      toast("Contact data erased per DPDP request", "success");
      queryClient.invalidateQueries({ queryKey: listQueryKey });
      onClose();
    } catch (e) {
      toast(getErrorMessage(e), "error");
    }
  };

  if (!contact) return null;

  const timelineItems = (activities ?? []).map((a) => ({
    id: a._id,
    type: a.type,
    at: a.at,
    body: a.body,
    by: a.by,
    icon: ACTIVITY_ICON[a.type],
  }));

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title={contact.name}
      subtitle={contact.email || contact.phone || contact.source}
      testId="contact-drawer"
      footer={
        <div className="flex items-center justify-between gap-2">
          {user && (
            <span className="text-[11px] text-text-muted">Viewing as {user.name}</span>
          )}
          {canManage && (
            <div className="flex items-center gap-2 ml-auto">
              <Btn variant="ghost" className="text-xs" onClick={handleDpdpExport}>
                Export (DPDP)
              </Btn>
              <Btn
                variant="ghost"
                className="text-xs text-status-red"
                disabled={deleteMutation.isPending}
                onClick={handleDpdpErase}
              >
                Erase (DPDP)
              </Btn>
              <Btn
                variant="ghost"
                className="text-xs text-status-red"
                disabled={deleteMutation.isPending}
                onClick={handleDelete}
              >
                Delete
              </Btn>
            </div>
          )}
        </div>
      }
    >
      <Tabs
        tabs={[
          { id: "overview", label: "Overview" },
          { id: "activity", label: "Activity", badge: activities?.length },
          { id: "ai", label: "AI" },
        ]}
        value={tab}
        onChange={setTab}
        className="mb-4"
      />

      <TabPanel id="tab-overview" labelledBy="tab-overview" hidden={tab !== "overview"}>
        <div className="space-y-5">
          <section>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-text-muted">Lifecycle</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {STAGES.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => stageMutation.mutate(s)}
                  disabled={stageMutation.isPending}
                  className={cn(
                    "rounded-full border px-2.5 py-1 text-[10px] font-medium uppercase tracking-wide transition-opacity focus-visible:ring-2 focus-visible:ring-accent-cyan",
                    STAGE_STYLE[s],
                    contact.lifecycleStage === s && "ring-2 ring-accent-cyan/50",
                    stageMutation.isPending && "opacity-50"
                  )}
                >
                  {s}
                </button>
              ))}
            </div>
          </section>

          <section className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <p className="text-[10px] uppercase text-text-muted">Score</p>
              <ScoreBar score={contact.score} />
            </div>
            <div>
              <p className="text-[10px] uppercase text-text-muted">Source</p>
              <p className="text-text-secondary">{contact.source || "—"}</p>
            </div>
            <div>
              <p className="text-[10px] uppercase text-text-muted">Phone</p>
              <p className="text-text-secondary">{contact.phone || "—"}</p>
            </div>
            <div>
              <p className="text-[10px] uppercase text-text-muted">WhatsApp</p>
              <p className="text-text-secondary">{contact.whatsapp || "—"}</p>
            </div>
          </section>

          <section data-testid="lead-score-prediction">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-text-muted mb-2">
              Predictive lead score
            </p>
            {leadPredLoading ? (
              <PanelSkeleton rows={3} />
            ) : leadPrediction ? (
              <PredictionCard
                prediction={leadPrediction}
                clientId={contact.clientId}
                entityId={contact._id}
              />
            ) : null}
          </section>

          {contact.tags.length > 0 && (
            <section>
              <p className="text-[10px] font-semibold uppercase tracking-wider text-text-muted">Tags</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {contact.tags.map((t) => (
                  <span key={t} className="rounded-full border border-border-hairline bg-navy-deep/50 px-2 py-0.5 text-xs text-text-secondary">{t}</span>
                ))}
              </div>
            </section>
          )}

          <section>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-text-muted">Quick actions</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Btn variant="ghost" className="text-xs" onClick={() => setQuickAction(quickAction === "call" ? null : "call")}>Log call</Btn>
              <Btn variant="ghost" className="text-xs" onClick={() => setQuickAction(quickAction === "note" ? null : "note")}>Add note</Btn>
              <Btn variant="ghost" className="text-xs" onClick={() => setQuickAction(quickAction === "whatsapp" ? null : "whatsapp")}>Send WhatsApp</Btn>
              <Btn variant="ghost" className="text-xs" data-testid="ai-summarize-btn" onClick={() => { setTab("ai"); summarizeMutation.mutate(); }} disabled={summarizeMutation.isPending}>
                {summarizeMutation.isPending ? "Summarizing…" : "AI summarize"}
              </Btn>
            </div>

            {quickAction === "note" && (
              <div className="mt-3 space-y-2">
                <TextAreaField label="Note" name="note" value={noteBody} onChange={(e) => setNoteBody(e.target.value)} placeholder="Add a note…" rows={3} />
                <Btn variant="primary" className="text-xs" disabled={!noteBody.trim() || activityMutation.isPending} onClick={() => activityMutation.mutate({ type: "note", body: noteBody.trim() })}>Save note</Btn>
              </div>
            )}

            {quickAction === "call" && (
              <div className="mt-3 space-y-2">
                <TextAreaField label="Call notes" name="call" value={callBody} onChange={(e) => setCallBody(e.target.value)} placeholder="Call notes — outcome, budget, next steps…" rows={3} />
                <Btn variant="primary" className="text-xs" disabled={!callBody.trim() || activityMutation.isPending} onClick={() => activityMutation.mutate({ type: "call", body: callBody.trim() })}>Log call</Btn>
              </div>
            )}

            {quickAction === "whatsapp" && (
              <div className="mt-3 space-y-2">
                <TextAreaField label="WhatsApp message" name="whatsapp" value={waMsg} onChange={(e) => setWaMsg(e.target.value)} rows={2} />
                <Btn variant="primary" className="text-xs" onClick={sendWhatsApp}>Open WhatsApp</Btn>
              </div>
            )}
          </section>
        </div>
      </TabPanel>

      <TabPanel id="tab-activity" labelledBy="tab-activity" hidden={tab !== "activity"}>
        <ActivityTimeline items={timelineItems} loading={activitiesLoading} emptyMessage="No activity logged yet." />
      </TabPanel>

      <TabPanel id="tab-ai" labelledBy="tab-ai" hidden={tab !== "ai"}>
        <p className="mb-3 text-[11px] text-text-muted">
          Suggestions only — nothing is sent or spent automatically. You choose whether to act.
        </p>
        {summarizeMutation.isPending ? (
          <PanelSkeleton rows={4} />
        ) : summarizeMutation.isError ? (
          <QueryError
            message="Could not generate AI summary."
            onRetry={() => summarizeMutation.mutate()}
          />
        ) : aiResult ? (
          <div className="space-y-3 text-sm" data-testid="ai-summary">
            <p className="text-text-secondary">{aiResult.summary}</p>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-accent-cyan">Suggested next step</p>
            <p className="text-text-secondary">{aiResult.nextStep}</p>
            <AiResultMeta
              contextUsed={aiResult.contextUsed}
              feedback={{
                content: `${aiResult.summary}\n\nNext step: ${aiResult.nextStep}`,
                feature: "crm_summarize",
                clientId: contact?.clientId,
              }}
            />
          </div>
        ) : (
          <EmptyState title="No AI summary yet" description="Generate a summary from Overview or click below." action={<Btn variant="ghost" className="text-xs" onClick={() => summarizeMutation.mutate()}>Generate summary</Btn>} className="py-8" />
        )}
      </TabPanel>
    </Drawer>
  );
}


export function ContactsPage() {
  const { clientId } = useClient();
  const { user } = useAuth();
  const { canWrite, canManage } = usePermissions();
  const confirm = useConfirm();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [stage, setStage] = useState<LifecycleStage | "">("");
  const [tag, setTag] = useState("");
  const [ownerFilter, setOwnerFilter] = useState<"" | "mine">("");
  const [segmentId, setSegmentId] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Contact | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [importOpen, setImportOpen] = useState(false);
  const [dedupOpen, setDedupOpen] = useState(false);
  const [fieldsOpen, setFieldsOpen] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [sortBy, setSortBy] = useState("score");
  const router = useRouter();
  const searchParams = useSearchParams();
  const [bulkDeleting, setBulkDeleting] = useState(false);
  const pageSize = 20;

  const debouncedSearch = useDebouncedValue(search);
  const { views, activeViewId, setActiveViewId, saveView } =
    useSavedViews<ContactFilters>("contacts");

  useEffect(() => {
    if (searchParams.get("create") === "contact" && clientId) {
      setCreateOpen(true);
      router.replace("/contacts", { scroll: false });
    }
  }, [searchParams, clientId, router]);

  useEffect(() => {
    if (activeViewId) {
      const view = views.find((v) => v.id === activeViewId);
      if (view) {
        setSearch(view.filters.search);
        setStage(view.filters.stage);
        setTag(view.filters.tag);
        setOwnerFilter(view.filters.ownerFilter);
        setSegmentId(view.filters.segmentId ?? "");
        setSortBy(view.filters.sortBy ?? "score");
        setPage(1);
      }
    }
  }, [activeViewId, views]);

  const listQueryKey = [
    "contacts",
    clientId,
    debouncedSearch,
    stage,
    tag,
    ownerFilter,
    segmentId,
    sortBy,
    page,
  ];

  const { data: segments } = useQuery({
    queryKey: ["segments", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AudienceSegment>>("/segments", {
        params: { clientId, pageSize: 100 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: listQueryKey,
    queryFn: async () => {
      const { data: res } = await api.get<Paginated<Contact>>("/contacts", {
        params: {
          clientId,
          page,
          pageSize,
          q: debouncedSearch || undefined,
          lifecycleStage: stage || undefined,
          tag: tag || undefined,
          ownerId: ownerFilter === "mine" && user?._id ? user._id : undefined,
          segmentId: segmentId || undefined,
          sortBy,
        },
      });
      return res;
    },
    enabled: !!clientId,
  });

  const tagOptions = useMemo(() => {
    const tags = new Set<string>();
    data?.items.forEach((c) => c.tags.forEach((t) => tags.add(t)));
    return Array.from(tags).sort();
  }, [data?.items]);

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleSelectAll = () => {
    if (!data?.items.length) return;
    const allSelected = data.items.every((c) => selectedIds.has(c._id));
    if (allSelected) setSelectedIds(new Set());
    else setSelectedIds(new Set(data.items.map((c) => c._id)));
  };

  const bulkDelete = async () => {
    const ok = await confirm({
      title: `Delete ${selectedIds.size} contacts?`,
      message: "This permanently removes selected contacts and their activity. Cannot be undone.",
      confirmLabel: "Delete all",
      variant: "danger",
    });
    if (!ok) return;
    setBulkDeleting(true);
    try {
      await Promise.all(
        Array.from(selectedIds).map((id) => api.delete(`/contacts/${id}`))
      );
      toast(`Deleted ${selectedIds.size} contacts`, "success");
      setSelectedIds(new Set());
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
    } catch (e) {
      toast(getErrorMessage(e), "error");
    } finally {
      setBulkDeleting(false);
    }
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

  const noContactFilters =
    !search && !stage && !tag && !ownerFilter && !segmentId;
  const isFirstRunContacts =
    !isLoading && !isError && noContactFilters && (data?.total ?? 0) === 0;

  return (
    <div className="space-y-5" data-testid="contacts-page">
      {canWrite && (
        <PageActionsBar
          action={
            <div className="flex flex-wrap items-center gap-2">
              <Btn variant="primary" data-testid="add-contact-btn" onClick={() => setCreateOpen(true)}>
                Add contact
              </Btn>
              <div className="relative">
                <Btn variant="ghost" className="text-xs" onClick={() => setMoreOpen((o) => !o)} aria-expanded={moreOpen}>
                  More
                </Btn>
                {moreOpen && (
                  <div className="absolute right-0 top-full z-20 mt-1 w-44 rounded-card border border-border-hairline bg-navy-base py-1 shadow-3">
                    <button type="button" className="block w-full px-3 py-2 text-left text-xs hover:bg-navy-raised/60" onClick={() => { setImportOpen(true); setMoreOpen(false); }}>Import CSV</button>
                    {canManage && (
                      <>
                        <button type="button" className="block w-full px-3 py-2 text-left text-xs hover:bg-navy-raised/60" onClick={() => { setDedupOpen(true); setMoreOpen(false); }}>Find duplicates</button>
                        <button type="button" className="block w-full px-3 py-2 text-left text-xs hover:bg-navy-raised/60" onClick={() => { setFieldsOpen(true); setMoreOpen(false); }}>Custom fields</button>
                      </>
                    )}
                  </div>
                )}
              </div>
            </div>
          }
        />
      )}
      <Panel padding="none">
        <ListToolbar
          testId="contacts-search"
          search={search}
          onSearchChange={(v) => {
            setSearch(v);
            setPage(1);
          }}
          searchPlaceholder="Search contacts…"
          filters={[
            {
              id: "stage",
              label: "Lifecycle stage",
              value: stage,
              onChange: (v) => {
                setStage(v as LifecycleStage | "");
                setPage(1);
              },
              options: [
                { value: "", label: "All stages" },
                ...STAGES.map((s) => ({ value: s, label: s.toUpperCase() })),
              ],
            },
            {
              id: "tag",
              label: "Tag",
              value: tag,
              onChange: (v) => {
                setTag(v);
                setPage(1);
              },
              options: [
                { value: "", label: "All tags" },
                ...tagOptions.map((t) => ({ value: t, label: t })),
              ],
            },
            {
              id: "segment",
              label: "Segment",
              value: segmentId,
              onChange: (v) => {
                setSegmentId(v);
                setPage(1);
              },
              options: [
                { value: "", label: "All contacts" },
                ...(segments ?? []).map((s) => ({ value: s._id, label: s.name })),
              ],
            },
            {
              id: "owner",
              label: "Owner",
              value: ownerFilter,
              onChange: (v) => {
                setOwnerFilter(v as "" | "mine");
                setPage(1);
              },
              options: [
                { value: "", label: "All owners" },
                { value: "mine", label: "Assigned to me" },
              ],
            },
          ]}
          sort={sortBy}
          sortOptions={SORT_OPTIONS}
          onSortChange={(v) => {
            setSortBy(v);
            setPage(1);
          }}
          savedViews={views}
          activeViewId={activeViewId}
          onViewChange={setActiveViewId}
          onSaveView={() => {
            const name = window.prompt("Name this view");
            if (name?.trim()) {
              saveView(name.trim(), { search, stage, tag, ownerFilter, segmentId, sortBy });
              toast("View saved", "success");
            }
          }}
          selectedCount={selectedIds.size}
          bulkActions={
            canManage ? (
              <Btn
                variant="ghost"
                className="text-xs text-status-red"
                loading={bulkDeleting}
                onClick={bulkDelete}
              >
                Delete selected
              </Btn>
            ) : undefined
          }
          className="mb-4"
        />

        {isError ? (
          <QueryError onRetry={() => refetch()} />
        ) : isLoading ? (
          <PanelSkeleton />
        ) : isFirstRunContacts ? (
          <ModuleEmptyState
            preset="contacts-empty"
            action={
              canWrite ? (
                <>
                  <Btn variant="primary" data-testid="add-contact-btn" onClick={() => setCreateOpen(true)}>
                    Add contact
                  </Btn>
                  <Btn variant="ghost" onClick={() => setImportOpen(true)}>
                    Import CSV
                  </Btn>
                </>
              ) : undefined
            }
          />
        ) : (
          <>
            <Table<Contact>
              data={data?.items ?? []}
              keyFn={(c) => c._id}
              stickyHeader
              emptyMessage="No contacts match your filters."
              emptyAction={
                <Btn variant="ghost" className="text-xs" onClick={() => { setSearch(""); setStage(""); setTag(""); setOwnerFilter(""); setSegmentId(""); setPage(1); }}>
                  Clear filters
                </Btn>
              }
              columns={[
                {
                  key: "select",
                  header: (
                    <input
                      type="checkbox"
                      aria-label="Select all on page"
                      checked={
                        !!data?.items.length &&
                        data.items.every((c) => selectedIds.has(c._id))
                      }
                      onChange={toggleSelectAll}
                      className="rounded border-border-hairline"
                    />
                  ),
                  render: (c) => (
                    <input
                      type="checkbox"
                      aria-label={`Select ${c.name}`}
                      checked={selectedIds.has(c._id)}
                      onChange={() => toggleSelect(c._id)}
                      className="rounded border-border-hairline"
                    />
                  ),
                },
                {
                  key: "name",
                  header: "Name",
                  render: (c) => (
                    <button
                      type="button"
                      onClick={() => setSelected(c)}
                      className="font-medium text-text-primary hover:text-accent-cyan focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan rounded"
                    >
                      {c.name}
                    </button>
                  ),
                },
                {
                  key: "stage",
                  header: "Stage",
                  render: (c) => <StageBadge stage={c.lifecycleStage} />,
                },
                {
                  key: "score",
                  header: "Score",
                  render: (c) => <ScoreBar score={c.score} />,
                },
                {
                  key: "source",
                  header: "Source",
                  render: (c) => (
                    <span className="text-text-muted">{c.source || "—"}</span>
                  ),
                },
                {
                  key: "tags",
                  header: "Tags",
                  render: (c) => (
                    <span className="text-xs text-text-muted">
                      {c.tags.slice(0, 2).join(", ")}
                      {c.tags.length > 2 ? ` +${c.tags.length - 2}` : ""}
                    </span>
                  ),
                },
                {
                  key: "last",
                  header: "Last activity",
                  render: (c) =>
                    c.lastActivityAt ? (
                      <span className="text-text-muted">
                        {formatShortDate(c.lastActivityAt)}
                      </span>
                    ) : (
                      "—"
                    ),
                },
              ]}
            />
            <Pagination
              page={page}
              pageSize={pageSize}
              total={data?.total ?? 0}
              onPageChange={setPage}
              className="mt-4"
            />
          </>
        )}
      </Panel>

      <ContactDrawer
        contact={selected}
        open={!!selected}
        onClose={() => setSelected(null)}
        listQueryKey={listQueryKey}
      />

      <CreateContactModal open={createOpen} onClose={() => setCreateOpen(false)} clientId={clientId} />
      <ImportMapperModal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        clientId={clientId}
      />
      <DedupModal open={dedupOpen} onClose={() => setDedupOpen(false)} clientId={clientId} />
      <FieldBuilderModal open={fieldsOpen} onClose={() => setFieldsOpen(false)} clientId={clientId} />
    </div>
  );
}
