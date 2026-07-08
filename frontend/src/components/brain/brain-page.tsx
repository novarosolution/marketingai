"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useAuth } from "@/contexts/auth-context";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import type {
  BrainConflictPair,
  BrainDashboardStats,
  BrainDocument,
  BrainKnowledgeEntry,
  BrainSettings,
  Client,
  Paginated,
} from "@/lib/types";
import { AiPageShell } from "@/components/ai/ai-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { QueryError } from "@/components/ui/query-error";
import { EmptyState } from "@/components/ui/empty-state";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { Table, type TableColumn } from "@/components/ui/table";
import { Pagination } from "@/components/ui/pagination";
import { Modal } from "@/components/ui/modal";
import { useConfirm } from "@/components/ui/modal";
import { FileUpload } from "@/components/studio/file-upload";
import { MemoryPage } from "@/components/memory/memory-page";
import { cn } from "@/lib/cn";

const PAGE_SIZE = 20;

const KIND_OPTIONS = [
  { value: "", label: "All types" },
  { value: "qa", label: "Q&A" },
  { value: "web", label: "Web" },
  { value: "marketing", label: "Template" },
  { value: "brand", label: "Manual" },
  { value: "document", label: "Document" },
];

const QUALITY_OPTIONS = [
  { value: "", label: "All quality" },
  { value: "accepted", label: "Good" },
  { value: "edited", label: "Corrected" },
  { value: "pending", label: "Pending" },
  { value: "rejected", label: "Bad" },
];

const SORT_OPTIONS = [
  { value: "-recency", label: "Newest first" },
  { value: "recency_asc", label: "Oldest first" },
  { value: "-reuse", label: "Most reused" },
  { value: "-rating", label: "Highest rating" },
  { value: "-confidence", label: "Highest confidence" },
];

const TASK_FEATURES = [
  "generic",
  "caption",
  "social",
  "email",
  "seo",
  "ads",
  "chat",
  "content",
  "strategy",
  "analyze",
  "translate",
  "summarize",
];

function fmtDate(v?: string | null) {
  if (!v) return "—";
  try {
    return new Date(v).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
  } catch {
    return "—";
  }
}

function QualityBadge({ quality, label }: { quality: string; label?: string }) {
  const text = label || quality;
  return (
    <span
      className={cn(
        "rounded-full px-2 py-0.5 text-[10px] font-medium",
        quality === "accepted" || quality === "edited"
          ? "bg-status-green/15 text-status-green"
          : quality === "rejected"
            ? "bg-status-red/15 text-status-red"
            : "bg-status-amber/15 text-status-amber"
      )}
    >
      {text}
    </span>
  );
}

function DashboardPanel({ data }: { data: BrainDashboardStats }) {
  const maxTrend = Math.max(...data.trend.map((t) => t.brainPct), 1);
  return (
    <div className="grid gap-4 lg:grid-cols-12">
      <Panel title="Brain performance" className="lg:col-span-8">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 text-sm mb-6">
          <StatCard label="Answered by Brain" value={`${data.brainPct.toFixed(1)}%`} accent="green" sub={`${data.brainAnswered} / ${data.totalInteractions}`} />
          <StatCard label="External calls saved" value={String(data.externalCallsSaved)} sub="Brain hits" />
          <StatCard label="Est. savings" value={`₹${data.estimatedSavingsInr.toFixed(2)}`} sub="vs external AI" />
          <StatCard label="Knowledge entries" value={String(data.knowledgeEntries)} sub={`${data.needsReview} need review`} />
        </div>
        <p className="type-caption text-text-muted mb-2">Brain hit rate — last 14 days</p>
        <div className="flex items-end gap-1 h-20">
          {data.trend.map((t) => (
            <div key={t.date} className="flex-1 flex flex-col items-center gap-1" title={`${t.date}: ${t.brainPct}%`}>
              <div
                className="w-full rounded-t-sm bg-accent-cyan/70 min-h-[2px]"
                style={{ height: `${Math.max(4, (t.brainPct / maxTrend) * 100)}%` }}
              />
              <span className="text-[8px] text-text-muted rotate-0 hidden sm:block">{t.date.slice(5)}</span>
            </div>
          ))}
        </div>
      </Panel>
      <div className="lg:col-span-4 space-y-4">
        <Panel title="Coverage by task">
          <ul className="space-y-1.5 text-xs">
            {data.coverageByTask.slice(0, 6).map((c) => (
              <li key={c.taskType} className="flex justify-between gap-2">
                <span className="text-text-secondary capitalize">{c.taskType}</span>
                <span className="text-text-muted">{c.count}</span>
              </li>
            ))}
            {!data.coverageByTask.length && <li className="text-text-muted">No entries yet</li>}
          </ul>
        </Panel>
        {(data.acceptanceRates?.length ?? 0) > 0 && (
          <Panel title="Acceptance rates" subtitle="Auto mode prefers higher-rated providers">
            <ul className="space-y-1.5 text-xs">
              {data.acceptanceRates!.slice(0, 6).map((r) => (
                <li key={`${r.feature}-${r.provider}`} className="flex justify-between gap-2">
                  <span className="text-text-secondary truncate">
                    {r.feature} · {r.provider}
                  </span>
                  <span className="text-status-green shrink-0">{(r.acceptanceRate * 100).toFixed(0)}%</span>
                </li>
              ))}
            </ul>
            {data.avgAcceptanceRate != null && (
              <p className="mt-2 text-[10px] text-text-muted">
                Team avg: {data.avgAcceptanceRate.toFixed(1)}% · {data.feedbackCount ?? 0} feedback events
              </p>
            )}
          </Panel>
        )}
        <Panel title="Low-confidence gaps" subtitle="Topics that still escalate">
          <ul className="space-y-1.5 text-xs">
            {data.lowConfidenceGaps.slice(0, 5).map((g) => (
              <li key={g.feature} className="flex justify-between gap-2">
                <span className="text-text-secondary">{g.feature}</span>
                <span className="text-status-amber">{g.escalations} escalations</span>
              </li>
            ))}
            {!data.lowConfidenceGaps.length && <li className="text-text-muted">No gaps detected</li>}
          </ul>
        </Panel>
      </div>
    </div>
  );
}

function StatCard({ label, value, sub, accent }: { label: string; value: string; sub?: string; accent?: string }) {
  return (
    <div className="rounded-card border border-border-hairline bg-navy-deep/40 p-3">
      <p className="text-text-muted text-xs">{label}</p>
      <p className={cn("text-xl font-semibold mt-0.5", accent === "green" && "text-status-green")}>{value}</p>
      {sub && <p className="text-[10px] text-text-muted mt-0.5">{sub}</p>}
    </div>
  );
}

function EntryDetailModal({
  entryId,
  open,
  onClose,
  onUpdated,
}: {
  entryId: string | null;
  open: boolean;
  onClose: () => void;
  onUpdated: () => void;
}) {
  const { toast } = useToast();
  const [editAnswer, setEditAnswer] = useState("");
  const [editNote, setEditNote] = useState("");

  const detailQ = useQuery({
    queryKey: ["brain-entry", entryId],
    queryFn: async () => {
      const { data } = await api.get<BrainKnowledgeEntry>(`/brain/knowledge/${entryId}`);
      return data;
    },
    enabled: !!entryId && open,
  });

  const save = useMutation({
    mutationFn: async () => {
      await api.put(`/brain/knowledge/${entryId}`, {
        answer: editAnswer,
        note: editNote,
        verified: true,
      });
    },
    onSuccess: () => {
      toast("Verified answer saved — Brain re-embedded", "success");
      onUpdated();
      onClose();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const action = useMutation({
    mutationFn: async (kind: string) => {
      if (kind === "delete") await api.delete(`/brain/knowledge/${entryId}`);
      else if (kind === "reject") await api.post(`/brain/knowledge/${entryId}/reject`);
      else if (kind === "refresh") await api.post(`/brain/knowledge/${entryId}/refresh`);
      else if (kind === "pin") await api.patch(`/brain/knowledge/${entryId}`, { pinned: true, verified: true });
      else if (kind === "exclude") await api.patch(`/brain/knowledge/${entryId}`, { excludeFromAuto: true });
      else if (kind === "approve") await api.patch(`/brain/knowledge/${entryId}`, { quality: "accepted", verified: true });
    },
    onSuccess: () => {
      toast("Entry updated", "success");
      onUpdated();
      onClose();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const entry = detailQ.data;

  useEffect(() => {
    if (entry?.answer) setEditAnswer(entry.answer);
  }, [entry?._id, entry?.answer]);

  if (!open) return null;

  return (
    <Modal open={open} onClose={onClose} title="Knowledge entry" size="lg">
      {detailQ.isLoading ? (
        <p className="text-sm text-text-muted">Loading…</p>
      ) : detailQ.isError ? (
        <QueryError onRetry={() => detailQ.refetch()} />
      ) : entry ? (
        <div className="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
          <div className="flex flex-wrap gap-2">
            <span className="rounded-full bg-accent-royal/15 px-2 py-0.5 text-[10px]">{entry.kindLabel || entry.kind}</span>
            <QualityBadge quality={entry.quality} label={entry.qualityLabel} />
            {entry.pinned && <span className="text-[10px] text-accent-cyan">Pinned</span>}
            {entry.verified && <span className="text-[10px] text-status-green">Verified</span>}
            {entry.stale && <span className="text-[10px] text-status-amber">Stale — refresh web facts</span>}
          </div>
          <div>
            <p className="type-caption text-text-muted mb-1">Question</p>
            <p className="text-sm font-medium">{entry.question}</p>
          </div>
          <div>
            <p className="type-caption text-text-muted mb-1">Answer (edit to teach the Brain)</p>
            <textarea
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 p-3 text-sm min-h-[120px]"
              value={editAnswer || entry.answer || ""}
              onChange={(e) => setEditAnswer(e.target.value)}
            />
            <input
              className="mt-2 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-xs"
              placeholder="Edit note (optional)"
              value={editNote}
              onChange={(e) => setEditNote(e.target.value)}
            />
          </div>
          {(entry.sourceProvider || entry.sourceModel) && (
            <p className="text-xs text-text-muted">
              Source: {entry.sourceProvider || "—"} · {entry.sourceModel || "—"} · {entry.sourceMode || "—"}
            </p>
          )}
          {entry.sources && entry.sources.length > 0 && (
            <div>
              <p className="type-caption text-text-muted mb-1">Sources</p>
              <ul className="text-xs space-y-1">
                {entry.sources.map((s, i) => (
                  <li key={i}>
                    {s.url ? (
                      <a href={s.url} target="_blank" rel="noreferrer" className="text-accent-cyan hover:underline">
                        {s.title || s.url}
                      </a>
                    ) : (
                      s.title || s.type
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {entry.editHistory && entry.editHistory.length > 0 && (
            <div>
              <p className="type-caption text-text-muted mb-1">Edit history</p>
              <ul className="text-xs space-y-2 text-text-secondary">
                {entry.editHistory.map((h, i) => (
                  <li key={i} className="border-l-2 border-border-hairline pl-2">
                    {fmtDate(h.editedAt as string)} — {h.note || "Edited"}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {entry.reuses && entry.reuses.length > 0 && (
            <div>
              <p className="type-caption text-text-muted mb-1">Reuse history</p>
              <ul className="text-xs space-y-1">
                {entry.reuses.map((r) => (
                  <li key={r.interactionId} className="text-text-secondary">
                    {r.feature} · {r.route} · {fmtDate(r.createdAt as string)}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div className="flex flex-wrap gap-2 pt-2 border-t border-border-hairline">
            <Btn onClick={() => save.mutate()} disabled={save.isPending}>
              Save verified
            </Btn>
            <Btn variant="ghost" className="text-xs" onClick={() => action.mutate("approve")}>
              Approve
            </Btn>
            <Btn variant="ghost" className="text-xs" onClick={() => action.mutate("pin")}>
              Pin
            </Btn>
            <Btn variant="ghost" className="text-xs" onClick={() => action.mutate("exclude")}>
              Exclude from auto
            </Btn>
            {entry.kind === "web" && (
              <Btn variant="ghost" className="text-xs" onClick={() => action.mutate("refresh")}>
                Refresh web
              </Btn>
            )}
            <Btn variant="ghost" className="text-xs text-status-red" onClick={() => action.mutate("reject")}>
              Reject
            </Btn>
            <Btn variant="ghost" className="text-xs text-status-red" onClick={() => action.mutate("delete")}>
              Delete
            </Btn>
          </div>
        </div>
      ) : null}
    </Modal>
  );
}

export function BrainPage() {
  const { user } = useAuth();
  const { clientId } = useClient();
  const { toast } = useToast();
  const confirm = useConfirm();
  const queryClient = useQueryClient();

  const isManager = user?.role === "founder" || user?.role === "manager";
  const isFounder = user?.role === "founder";

  const [search, setSearch] = useState("");
  const [searchMode, setSearchMode] = useState<"keyword" | "semantic">("keyword");
  const [kind, setKind] = useState("");
  const [quality, setQuality] = useState("");
  const [scopeClient, setScopeClient] = useState("");
  const [needsReview, setNeedsReview] = useState(false);
  const [sort, setSort] = useState("-recency");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [detailId, setDetailId] = useState<string | null>(null);
  const [tab, setTab] = useState<"knowledge" | "memory" | "teach" | "controls">("knowledge");

  const [addQ, setAddQ] = useState("");
  const [addA, setAddA] = useState("");
  const [addKind, setAddKind] = useState("brand");
  const [importText, setImportText] = useState("");
  const [importTitle, setImportTitle] = useState("Pasted document");
  const [importScope, setImportScope] = useState<"global" | "client">("global");

  const debouncedSearch = useDebouncedValue(search, 350);

  const dashboardQ = useQuery({
    queryKey: ["brain-dashboard"],
    queryFn: async () => {
      const { data } = await api.get<BrainDashboardStats>("/brain/dashboard");
      return data;
    },
    enabled: isManager,
  });

  const listQ = useQuery({
    queryKey: ["brain-knowledge", debouncedSearch, searchMode, kind, quality, scopeClient, needsReview, sort, page],
    queryFn: async () => {
      const { data } = await api.get<{ items: BrainKnowledgeEntry[]; total: number; page: number; pageSize: number }>(
        "/brain/knowledge",
        {
          params: {
            q: debouncedSearch || undefined,
            searchMode,
            kind: kind || undefined,
            quality: quality || undefined,
            clientId: scopeClient || undefined,
            needsReview: needsReview || undefined,
            sort,
            page,
            pageSize: PAGE_SIZE,
          },
        }
      );
      return data;
    },
    enabled: isManager,
  });

  const clientsQ = useQuery({
    queryKey: ["clients-brain"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Client>>("/clients", { params: { pageSize: 100 } });
      return data.items;
    },
    enabled: isManager,
  });

  const conflictsQ = useQuery({
    queryKey: ["brain-conflicts"],
    queryFn: async () => {
      const { data } = await api.get<{ items: BrainConflictPair[] }>("/brain/conflicts");
      return data.items;
    },
    enabled: isManager && tab === "knowledge",
  });

  const settingsQ = useQuery({
    queryKey: ["brain-settings"],
    queryFn: async () => {
      const { data } = await api.get<BrainSettings>("/brain/settings");
      return data;
    },
    enabled: isManager && tab === "controls",
  });

  const [threshold, setThreshold] = useState(0.78);
  const [features, setFeatures] = useState<string[]>(TASK_FEATURES);

  useEffect(() => {
    if (settingsQ.data) {
      setThreshold(settingsQ.data.confidenceThreshold);
      setFeatures(settingsQ.data.autoAnswerFeatures);
    }
  }, [settingsQ.data]);

  const invalidate = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: ["brain-knowledge"] });
    queryClient.invalidateQueries({ queryKey: ["brain-dashboard"] });
    queryClient.invalidateQueries({ queryKey: ["brain-stats"] });
    queryClient.invalidateQueries({ queryKey: ["brain-conflicts"] });
  }, [queryClient]);

  const bulk = useMutation({
    mutationFn: async (action: string) => {
      await api.post("/brain/knowledge/bulk", { entryIds: Array.from(selected), action });
    },
    onSuccess: () => {
      setSelected(new Set());
      invalidate();
      toast("Bulk action complete", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const addKnowledge = useMutation({
    mutationFn: async () => {
      await api.post("/brain/knowledge", {
        question: addQ,
        answer: addA,
        kind: addKind,
        clientId: clientId || "global",
      });
    },
    onSuccess: () => {
      setAddQ("");
      setAddA("");
      invalidate();
      toast("Knowledge added and embedded", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const importKnowledge = useMutation({
    mutationFn: async (text: string) => {
      const { data } = await api.post<{ chunkCount: number; documentId: string; deduplicated?: boolean }>(
        "/brain/import",
        {
          text,
          title: importTitle,
          clientId: importScope === "client" ? clientId || undefined : "global",
          scope: importScope,
        }
      );
      return data;
    },
    onSuccess: (data) => {
      setImportText("");
      invalidate();
      queryClient.invalidateQueries({ queryKey: ["brain-documents"] });
      toast(
        data.deduplicated
          ? "Document already indexed (deduplicated)"
          : `Indexed ${data.chunkCount} chunks from document`,
        "success"
      );
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const documentsQ = useQuery({
    queryKey: ["brain-documents", scopeClient],
    queryFn: async () => {
      const { data } = await api.get<{ items: BrainDocument[] }>("/brain/documents", {
        params: { clientId: scopeClient || undefined },
      });
      return data.items;
    },
    enabled: isManager && tab === "teach",
  });

  const ingestFile = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      form.append("scope", importScope);
      if (importScope === "client" && clientId) form.append("clientId", clientId);
      const { data } = await api.post<{ chunkCount: number; deduplicated?: boolean }>(
        "/brain/documents/ingest",
        form,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      return data;
    },
    onSuccess: (data) => {
      invalidate();
      queryClient.invalidateQueries({ queryKey: ["brain-documents"] });
      toast(
        data.deduplicated ? "Already indexed" : `Ingested ${data.chunkCount} chunks`,
        "success"
      );
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const docAction = useMutation({
    mutationFn: async ({ id, action }: { id: string; action: "reindex" | "delete" | "exclude" | "include" }) => {
      if (action === "reindex") await api.post(`/brain/documents/${id}/reindex`);
      else if (action === "delete") await api.delete(`/brain/documents/${id}`);
      else
        await api.patch(`/brain/documents/${id}/scope`, {
          excludeFromRag: action === "exclude",
        });
    },
    onSuccess: () => {
      invalidate();
      queryClient.invalidateQueries({ queryKey: ["brain-documents"] });
      toast("Document updated", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const saveSettings = useMutation({
    mutationFn: async () => {
      await api.put("/brain/settings", { confidenceThreshold: threshold, autoAnswerFeatures: features });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["brain-settings"] });
      toast("Brain controls saved", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const merge = useMutation({
    mutationFn: async ({ keepId, mergeId }: { keepId: string; mergeId: string }) => {
      await api.post("/brain/conflicts/merge", { keepId, mergeId });
    },
    onSuccess: () => {
      invalidate();
      toast("Merged duplicate", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const toggleSelect = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const columns: TableColumn<BrainKnowledgeEntry>[] = useMemo(
    () => [
      {
        key: "select",
        header: "",
        className: "w-8",
        render: (row) => (
          <input
            type="checkbox"
            checked={selected.has(row._id)}
            onChange={() => toggleSelect(row._id)}
            aria-label={`Select ${row.question}`}
          />
        ),
      },
      {
        key: "question",
        header: "Question / topic",
        sortable: true,
        sortKey: "recency",
        render: (row) => (
          <button type="button" className="text-left hover:text-accent-cyan" onClick={() => setDetailId(row._id)}>
            <span className="line-clamp-2 font-medium text-text-primary">{row.question}</span>
            <span className="line-clamp-1 text-[10px] text-text-muted mt-0.5">{row.answerPreview}</span>
          </button>
        ),
      },
      { key: "kind", header: "Type", render: (r) => r.kindLabel || r.kind },
      { key: "scope", header: "Scope", render: (r) => r.clientName || "Global" },
      {
        key: "source",
        header: "Model",
        render: (r) => (r.sourceProvider ? `${r.sourceProvider}` : "—"),
      },
      { key: "quality", header: "Quality", render: (r) => <QualityBadge quality={r.quality} label={r.qualityLabel} /> },
      {
        key: "confidence",
        header: "Conf.",
        sortable: true,
        sortKey: "confidence",
        render: (r) => `${((r.confidence ?? 0) * (r.confidence && r.confidence <= 1 ? 100 : 1)).toFixed(0)}%`,
      },
      {
        key: "reuse",
        header: "Reuse",
        sortable: true,
        sortKey: "reuse",
        render: (r) => r.reuseCount ?? 0,
      },
      {
        key: "rating",
        header: "Rating",
        sortable: true,
        sortKey: "rating",
        render: (r) => (r.rating ?? 0).toFixed(1),
      },
      { key: "lastUsed", header: "Last used", render: (r) => fmtDate(r.lastUsedAt as string) },
      { key: "created", header: "Created", render: (r) => fmtDate(r.createdAt) },
    ],
    [selected]
  );

  if (!isManager) {
    return (
      <AiPageShell title="Novaro Brain" subtitle="Founder/manager access required" requireClient={false} showClientSwitcher={false}>
        <EmptyState title="Access restricted" description="Brain admin is available to founders and managers only." />
      </AiPageShell>
    );
  }

  return (
    <AiPageShell
      testId="brain-page"
      title="Novaro Brain"
      subtitle="Full control over what the Brain knows — curate, teach, and tune quality"
      requireClient={false}
      showClientSwitcher={false}
      action={
        <div className="flex gap-2">
          <Link href="/brain/analytics">
            <Btn variant="ghost" className="text-xs">
              Analytics & ROI
            </Btn>
          </Link>
          {(["knowledge", "memory", "teach", "controls"] as const).map((t) => (
            <Btn key={t} variant={tab === t ? "primary" : "ghost"} className="text-xs capitalize" onClick={() => setTab(t)}>
              {t}
            </Btn>
          ))}
        </div>
      }
    >
      <div className="space-y-6">
        {dashboardQ.isError ? (
          <QueryError onRetry={() => dashboardQ.refetch()} />
        ) : dashboardQ.data ? (
          <DashboardPanel data={dashboardQ.data} />
        ) : (
          <p className="text-sm text-text-muted">Loading dashboard…</p>
        )}

        {tab === "knowledge" && (
          <>
            <Panel title="Knowledge library" subtitle="Semantic + keyword search · bulk curate · audit trail on every edit">
              <ListToolbar
                search={search}
                onSearchChange={(v) => {
                  setSearch(v);
                  setPage(1);
                }}
                searchPlaceholder={searchMode === "semantic" ? "Semantic search — e.g. Meta ads in Gujarat" : "Keyword search…"}
                filters={[
                  {
                    id: "mode",
                    label: "Search mode",
                    value: searchMode,
                    options: [
                      { value: "keyword", label: "Keyword" },
                      { value: "semantic", label: "Semantic" },
                    ],
                    onChange: (v) => setSearchMode(v as "keyword" | "semantic"),
                  },
                  {
                    id: "kind",
                    label: "Type",
                    value: kind,
                    options: KIND_OPTIONS,
                    onChange: setKind,
                  },
                  {
                    id: "quality",
                    label: "Quality",
                    value: quality,
                    options: QUALITY_OPTIONS,
                    onChange: setQuality,
                  },
                  {
                    id: "client",
                    label: "Client",
                    value: scopeClient,
                    options: [
                      { value: "", label: "All scopes" },
                      { value: "global", label: "Global only" },
                      ...(clientsQ.data ?? []).map((c) => ({ value: c._id, label: c.name })),
                    ],
                    onChange: setScopeClient,
                  },
                  {
                    id: "review",
                    label: "Review",
                    value: needsReview ? "yes" : "",
                    options: [
                      { value: "", label: "All entries" },
                      { value: "yes", label: "Needs review" },
                    ],
                    onChange: (v) => setNeedsReview(v === "yes"),
                  },
                ]}
                sort={sort}
                sortOptions={SORT_OPTIONS}
                onSortChange={setSort}
                selectedCount={selected.size}
                bulkActions={
                  <>
                    <Btn variant="ghost" className="text-xs" onClick={() => bulk.mutate("approve")}>
                      Approve
                    </Btn>
                    <Btn variant="ghost" className="text-xs" onClick={() => bulk.mutate("re_embed")}>
                      Re-embed
                    </Btn>
                    <Btn
                      variant="ghost"
                      className="text-xs text-status-red"
                      onClick={async () => {
                        if (await confirm({ title: "Delete selected?", message: "Entries will be removed from Brain search.", variant: "danger" })) {
                          bulk.mutate("delete");
                        }
                      }}
                    >
                      Delete
                    </Btn>
                  </>
                }
              />

              {listQ.isLoading ? (
                <p className="text-sm text-text-muted py-8 text-center">Loading entries…</p>
              ) : listQ.isError ? (
                <QueryError onRetry={() => listQ.refetch()} />
              ) : !listQ.data?.items.length ? (
                <ModuleEmptyState
                  preset="brain-empty"
                  action={
                    <Btn variant="primary" onClick={() => setTab("teach")}>
                      Open Teach tab
                    </Btn>
                  }
                />
              ) : (
                <>
                  <Table
                    columns={columns}
                    data={listQ.data.items}
                    keyFn={(r) => r._id}
                    stickyHeader
                    density="compact"
                    sortKey={sort.replace("-", "").replace("_asc", "")}
                    sortDir={sort.includes("_asc") ? "asc" : "desc"}
                    onSortChange={(key) => {
                      if (key === "reuse") setSort(sort === "-reuse" ? "reuse_asc" : "-reuse");
                      else if (key === "confidence") setSort("-confidence");
                      else if (key === "rating") setSort("-rating");
                      else setSort(sort === "-recency" ? "recency_asc" : "-recency");
                    }}
                  />
                  {listQ.data.total > PAGE_SIZE && (
                    <Pagination
                      page={page}
                      pageSize={PAGE_SIZE}
                      total={listQ.data.total}
                      onPageChange={setPage}
                      className="mt-4"
                    />
                  )}
                </>
              )}
            </Panel>

            {conflictsQ.data && conflictsQ.data.length > 0 && (
              <Panel title="Possible conflicts" subtitle="Near-duplicate or contradictory entries">
                <ul className="space-y-3">
                  {conflictsQ.data.slice(0, 5).map((pair, i) => (
                    <li key={i} className="rounded-card border border-status-amber/30 bg-status-amber/5 p-3 text-xs">
                      <p className="text-status-amber mb-2">Similarity {(pair.score * 100).toFixed(0)}%</p>
                      <p className="font-medium">{pair.entryA.question}</p>
                      <p className="text-text-muted mt-1 line-clamp-2">A: {pair.entryA.answerPreview}</p>
                      <p className="text-text-muted line-clamp-2">B: {pair.entryB.answerPreview}</p>
                      <Btn
                        variant="ghost"
                        className="text-xs mt-2"
                        onClick={() => merge.mutate({ keepId: pair.entryA._id, mergeId: pair.entryB._id })}
                      >
                        Keep A, merge B
                      </Btn>
                    </li>
                  ))}
                </ul>
              </Panel>
            )}
          </>
        )}

        {tab === "memory" && (
          <MemoryPage embedded />
        )}

        {tab === "teach" && (
          <div className="grid gap-6 lg:grid-cols-2">
            <Panel title="Add knowledge" subtitle="Manually teach Q&A, brand rules, or templates — embedded immediately">
              <div className="space-y-3">
                <label className="block text-xs text-text-muted">
                  Kind
                  <select
                    className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                    value={addKind}
                    onChange={(e) => setAddKind(e.target.value)}
                  >
                    <option value="brand">Manual / brand rule</option>
                    <option value="marketing">Template</option>
                    <option value="qa">Q&A</option>
                  </select>
                </label>
                <textarea
                  className="w-full rounded-card border border-border-hairline bg-navy-deep/60 p-3 text-sm"
                  rows={2}
                  placeholder="Question or topic"
                  value={addQ}
                  onChange={(e) => setAddQ(e.target.value)}
                />
                <textarea
                  className="w-full rounded-card border border-border-hairline bg-navy-deep/60 p-3 text-sm min-h-[100px]"
                  placeholder="Answer or fact"
                  value={addA}
                  onChange={(e) => setAddA(e.target.value)}
                />
                <Btn onClick={() => addKnowledge.mutate()} disabled={addKnowledge.isPending || addQ.length < 5}>
                  Add to Brain
                </Btn>
              </div>
            </Panel>
            <Panel title="Import document" subtitle="PDF, DOCX, CSV, transcripts, brand guides — chunked, embedded, and cited in AI answers">
              <div className="grid gap-3 sm:grid-cols-2 mb-3">
                <label className="text-xs text-text-muted">
                  Title
                  <input
                    className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                    value={importTitle}
                    onChange={(e) => setImportTitle(e.target.value)}
                  />
                </label>
                <label className="text-xs text-text-muted">
                  Scope
                  <select
                    className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                    value={importScope}
                    onChange={(e) => setImportScope(e.target.value as "global" | "client")}
                  >
                    <option value="global">Agency-wide (all clients)</option>
                    <option value="client">Current client only</option>
                  </select>
                </label>
              </div>
              <textarea
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 p-3 text-sm min-h-[120px] mb-3"
                placeholder="Paste brand guidelines, campaign notes, call transcripts, or FAQs…"
                value={importText}
                onChange={(e) => setImportText(e.target.value)}
              />
              <Btn
                variant="ghost"
                className="mb-4"
                onClick={() => importKnowledge.mutate(importText)}
                disabled={importText.length < 20 || importKnowledge.isPending}
              >
                Ingest pasted text
              </Btn>
              <FileUpload
                accept=".txt,.md,.csv,.pdf,.doc,.docx"
                label="Upload PDF, DOCX, CSV, or text (max 12MB)"
                disabled={ingestFile.isPending}
                onFile={(file) => ingestFile.mutate(file)}
              />
            </Panel>
            <Panel title="Indexed documents" subtitle="Re-index, delete, or exclude from RAG">
              {!documentsQ.data?.length ? (
                <p className="text-sm text-text-muted">No documents ingested yet.</p>
              ) : (
                <ul className="space-y-2 text-xs">
                  {documentsQ.data.map((doc) => (
                    <li
                      key={doc.id}
                      className="rounded-card border border-border-hairline bg-navy-deep/40 p-3"
                    >
                      <p className="font-medium">{doc.filename}</p>
                      <p className="text-text-muted mt-1">
                        {doc.chunkCount} chunks · {doc.scope} · {doc.sourceType}
                        {doc.documentDate ? ` · ${doc.documentDate}` : ""}
                        {doc.excludeFromRag ? " · excluded from RAG" : ""}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        <Btn variant="ghost" className="text-[10px]" onClick={() => docAction.mutate({ id: doc.id, action: "reindex" })}>
                          Re-index
                        </Btn>
                        <Btn
                          variant="ghost"
                          className="text-[10px]"
                          onClick={() =>
                            docAction.mutate({
                              id: doc.id,
                              action: doc.excludeFromRag ? "include" : "exclude",
                            })
                          }
                        >
                          {doc.excludeFromRag ? "Include in RAG" : "Exclude from RAG"}
                        </Btn>
                        <Btn variant="ghost" className="text-[10px] text-status-amber" onClick={() => docAction.mutate({ id: doc.id, action: "delete" })}>
                          Delete
                        </Btn>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        )}

        {tab === "controls" && (
          <Panel title="Brain controls" subtitle="Confidence threshold and which tasks can auto-answer from stored knowledge">
            {settingsQ.isLoading ? (
              <p className="text-sm text-text-muted">Loading…</p>
            ) : (
              <div className="space-y-6 max-w-xl">
                <label className="block text-sm">
                  <span className="text-text-muted">Confidence threshold — answer from Brain above</span>
                  <div className="flex items-center gap-3 mt-2">
                    <input
                      type="range"
                      min={0.5}
                      max={0.95}
                      step={0.01}
                      value={threshold}
                      onChange={(e) => setThreshold(Number(e.target.value))}
                      className="flex-1"
                    />
                    <span className="w-12 text-right font-medium">{(threshold * 100).toFixed(0)}%</span>
                  </div>
                </label>
                <div>
                  <p className="text-sm text-text-muted mb-2">Auto-answer allowed for task types</p>
                  <div className="flex flex-wrap gap-2">
                    {TASK_FEATURES.map((f) => (
                      <button
                        key={f}
                        type="button"
                        onClick={() =>
                          setFeatures((prev) => (prev.includes(f) ? prev.filter((x) => x !== f) : [...prev, f]))
                        }
                        className={cn(
                          "rounded-full border px-3 py-1 text-xs capitalize transition-colors",
                          features.includes(f)
                            ? "border-accent-cyan text-accent-cyan bg-accent-cyan/10"
                            : "border-border-hairline text-text-muted"
                        )}
                      >
                        {f}
                      </button>
                    ))}
                  </div>
                </div>
                <Btn onClick={() => saveSettings.mutate()} disabled={saveSettings.isPending}>
                  Save controls
                </Btn>
                {isFounder && (
                  <p className="text-xs text-text-muted border-t border-border-hairline pt-4">
                    Fine-tune export (future work): high-quality JSONL for optional model training — not an instant Claude
                    replacement. Download from Settings → AI or{" "}
                    <a href="/api/brain/export/jsonl" className="text-accent-cyan hover:underline">
                      export endpoint
                    </a>
                    .
                  </p>
                )}
              </div>
            )}
          </Panel>
        )}
      </div>

      <EntryDetailModal
        entryId={detailId}
        open={!!detailId}
        onClose={() => setDetailId(null)}
        onUpdated={invalidate}
      />
    </AiPageShell>
  );
}
