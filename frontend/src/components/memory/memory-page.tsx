"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/contexts/auth-context";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import type { MemoryEntry, MemoryListResponse } from "@/lib/types";
import { AiPageShell } from "@/components/ai/ai-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { QueryError } from "@/components/ui/query-error";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { Modal } from "@/components/ui/modal";
import { useConfirm } from "@/components/ui/modal";
import { cn } from "@/lib/cn";

const SCOPE_OPTIONS = [
  { value: "", label: "All scopes" },
  { value: "user", label: "My preferences" },
  { value: "client", label: "Client" },
  { value: "agency", label: "Agency" },
];

function fmtDate(v?: string | null) {
  if (!v) return "—";
  try {
    return new Date(v).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  } catch {
    return "—";
  }
}

export function MemoryPage({ embedded = false }: { embedded?: boolean }) {
  const { user } = useAuth();
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const confirm = useConfirm();
  const qc = useQueryClient();
  const [scope, setScope] = useState("");
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search, 300);
  const [page, setPage] = useState(1);
  const [editEntry, setEditEntry] = useState<MemoryEntry | null>(null);
  const [editContent, setEditContent] = useState("");

  const isManager = user?.role === "manager" || user?.role === "founder";

  const listQ = useQuery({
    queryKey: ["memory", scope, clientId, debouncedSearch, page],
    queryFn: async () => {
      const params = new URLSearchParams({ page: String(page), pageSize: "20" });
      if (scope) params.set("scope", scope);
      if (clientId && (scope === "client" || !scope)) params.set("clientId", clientId);
      if (debouncedSearch) params.set("search", debouncedSearch);
      const { data } = await api.get<MemoryListResponse>(`/memory?${params}`);
      return data;
    },
  });

  const patchM = useMutation({
    mutationFn: async ({ id, ...body }: { id: string; content?: string; pinned?: boolean }) => {
      await api.patch(`/memory/${id}`, body);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["memory"] });
      setEditEntry(null);
      toast("Memory updated", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteM = useMutation({
    mutationFn: async (id: string) => api.delete(`/memory/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["memory"] });
      toast("Memory deleted", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const resetM = useMutation({
    mutationFn: async () => {
      if (!clientId) return;
      await api.post(`/memory/reset-client?clientId=${clientId}`);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["memory"] });
      toast("Client memories reset", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const resolveM = useMutation({
    mutationFn: async ({ keepId, discardId }: { keepId: string; discardId: string }) => {
      await api.post(`/memory/conflicts/resolve?keepId=${keepId}&discardId=${discardId}`);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["memory"] });
      toast("Conflict resolved", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const [showCreate, setShowCreate] = useState(false);
  const [newContent, setNewContent] = useState("");
  const [newScope, setNewScope] = useState<"user" | "client" | "agency">("user");
  const [newPinned, setNewPinned] = useState(false);

  const createM = useMutation({
    mutationFn: async () => {
      await api.post("/memory", {
        content: newContent.trim(),
        scope: newScope,
        clientId: newScope === "client" ? clientId : undefined,
        source: "explicit",
        pinned: newPinned,
        importance: 0.85,
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["memory"] });
      setShowCreate(false);
      setNewContent("");
      toast("Memory saved — will apply in future answers", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const content = (
    <div className="space-y-4">
      <Panel className="p-4 space-y-3" data-testid="memory-create-panel">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-text-muted">
            Say <strong className="text-text-secondary">remember that…</strong> in Strategist, or add a memory here.
          </p>
          <Btn variant="ghost" size="sm" onClick={() => setShowCreate((v) => !v)}>
            {showCreate ? "Cancel" : "+ Add memory"}
          </Btn>
        </div>
        {showCreate && (
          <div className="space-y-2 border-t border-border-hairline pt-3">
            <select
              value={newScope}
              onChange={(e) => setNewScope(e.target.value as "user" | "client" | "agency")}
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-2 text-sm"
            >
              <option value="user">My preferences</option>
              <option value="client" disabled={!clientId}>Client {client?.name ? `(${client.name})` : ""}</option>
              <option value="agency" disabled={!isManager}>Agency norms (manager)</option>
            </select>
            <textarea
              value={newContent}
              onChange={(e) => setNewContent(e.target.value)}
              placeholder="e.g. Always use formal Hindi for WhatsApp messages"
              rows={3}
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
              data-testid="memory-create-content"
            />
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={newPinned} onChange={(e) => setNewPinned(e.target.checked)} />
              Pin (always apply when relevant)
            </label>
            <Btn
              variant="primary"
              size="sm"
              disabled={!newContent.trim() || (newScope === "client" && !clientId) || createM.isPending}
              onClick={() => createM.mutate()}
              data-testid="memory-create-submit"
            >
              {createM.isPending ? "Saving…" : "Save to memory"}
            </Btn>
          </div>
        )}
      </Panel>

      {listQ.data?.conflicts?.length ? (
        <Panel className="border-status-amber/30 bg-status-amber/5 p-4 space-y-2">
          <p className="text-sm font-medium text-status-amber">Conflicting memories — resolve to keep one</p>
          {listQ.data.conflicts.map((c, i) => (
            <div key={i} className="text-xs space-y-1 border-t border-border-hairline/40 pt-2 first:border-0 first:pt-0">
              <p>A: {c.memoryA.content}</p>
              <p>B: {c.memoryB.content}</p>
              <div className="flex gap-2">
                <Btn variant="ghost" className="text-[10px]" onClick={() => resolveM.mutate({ keepId: c.memoryA._id, discardId: c.memoryB._id })}>Keep A</Btn>
                <Btn variant="ghost" className="text-[10px]" onClick={() => resolveM.mutate({ keepId: c.memoryB._id, discardId: c.memoryA._id })}>Keep B</Btn>
              </div>
            </div>
          ))}
        </Panel>
      ) : null}

      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-start sm:justify-between">
        <ListToolbar
          search={search}
          onSearchChange={setSearch}
          searchPlaceholder="Search memories…"
          filters={[
            {
              id: "scope",
              label: "Scope",
              value: scope,
              options: SCOPE_OPTIONS,
              onChange: (v) => {
                setScope(v);
                setPage(1);
              },
            },
          ]}
          className="flex-1 min-w-0"
        />
        {isManager && clientId ? (
          <Btn
            variant="ghost"
            className="text-xs text-status-red shrink-0"
            onClick={async () => {
              if (
                await confirm({
                  title: "Reset client memory?",
                  message: `Remove all memories for ${client?.name}. This cannot be undone.`,
                  confirmLabel: "Reset",
                  variant: "danger",
                })
              )
                resetM.mutate();
            }}
          >
            Reset client memory
          </Btn>
        ) : null}
      </div>

      {listQ.isError ? (
        <QueryError onRetry={() => listQ.refetch()} />
      ) : listQ.isLoading ? (
        <p className="text-sm text-text-muted">Loading memories…</p>
      ) : !listQ.data?.items.length ? (
        <ModuleEmptyState
          preset="memory-empty"
          action={
            <Link href="/strategist">
              <Btn variant="primary">Open Strategist</Btn>
            </Link>
          }
        />
      ) : (
        <div className="space-y-2">
          {listQ.data.items.map((m) => (
            <Panel key={m._id} className="p-3 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap gap-1.5 mb-1">
                  <span className={cn("rounded-full px-2 py-0.5 text-[10px] font-medium uppercase", m.scope === "user" ? "bg-accent-cyan/15 text-accent-cyan" : m.scope === "client" ? "bg-accent-royal/15 text-accent-royal" : "bg-status-amber/15 text-status-amber")}>
                    {m.scope}
                  </span>
                  <span className="text-[10px] text-text-muted">{m.source} · imp {Math.round(m.importance * 100)}%</span>
                  {m.pinned && <span className="text-[10px] text-accent-cyan">pinned</span>}
                  {m.conflictWith && <span className="text-[10px] text-status-amber">conflict</span>}
                </div>
                <p className="text-sm text-text-primary">{m.content}</p>
                <p className="text-[10px] text-text-muted mt-1">Used {m.useCount}× · last {fmtDate(m.lastUsedAt)} · created {fmtDate(m.createdAt)}</p>
              </div>
              <div className="flex shrink-0 gap-1">
                <Btn variant="ghost" className="text-[10px]" onClick={() => patchM.mutate({ id: m._id, pinned: !m.pinned })}>{m.pinned ? "Unpin" : "Pin"}</Btn>
                <Btn variant="ghost" className="text-[10px]" onClick={() => { setEditEntry(m); setEditContent(m.content); }}>Edit</Btn>
                <Btn variant="ghost" className="text-[10px] text-status-red" onClick={async () => { if (await confirm({ title: "Delete memory?", message: "This memory will be permanently removed.", confirmLabel: "Delete", variant: "danger" })) deleteM.mutate(m._id); }}>Delete</Btn>
              </div>
            </Panel>
          ))}
          {listQ.data.total > 20 && (
            <div className="flex justify-center gap-2 pt-2">
              <Btn variant="ghost" className="text-xs" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Prev</Btn>
              <span className="text-xs text-text-muted self-center">Page {page}</span>
              <Btn variant="ghost" className="text-xs" disabled={page * 20 >= listQ.data.total} onClick={() => setPage((p) => p + 1)}>Next</Btn>
            </div>
          )}
        </div>
      )}

      <Modal open={!!editEntry} onClose={() => setEditEntry(null)} title="Edit memory">
        <textarea value={editContent} onChange={(e) => setEditContent(e.target.value)} className="w-full min-h-[100px] rounded-card border border-border-hairline bg-navy-deep/60 p-2 text-sm" />
        <div className="mt-3 flex justify-end gap-2">
          <Btn variant="ghost" onClick={() => setEditEntry(null)}>Cancel</Btn>
          <Btn variant="primary" onClick={() => editEntry && patchM.mutate({ id: editEntry._id, content: editContent })}>Save</Btn>
        </div>
      </Modal>
    </div>
  );

  if (embedded) return content;

  return (
    <AiPageShell title="Memory" subtitle="Long-term context across all sessions" requireClient={false} showClientSwitcher>
      {content}
      {!embedded && isManager && (
        <p className="text-xs text-text-muted mt-4">
          Also manage in <Link href="/brain" className="text-accent-cyan hover:underline">Novaro Brain</Link> admin → Memory tab.
        </p>
      )}
    </AiPageShell>
  );
}
