"use client";

import { useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useAuth } from "@/contexts/auth-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  AnalyzeResponse,
  ApprovalRequest,
  FeedItem,
  Paginated,
  RecordComment,
  Task,
  TaskPriority,
  User,
} from "@/lib/types";
import { RunPageShell } from "@/components/run/run-page-shell";
import { AiResultMeta } from "@/components/ai/ai-result-meta";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { Panel } from "@/components/ui/panel";
import { QueryError } from "@/components/ui/query-error";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { Table } from "@/components/ui/table";
import { useConfirm } from "@/components/ui/modal";
import { cn } from "@/lib/cn";

const STATUSES = ["todo", "in_progress", "done"] as const;
const STATUS_LABELS: Record<string, string> = {
  todo: "To do",
  in_progress: "In progress",
  done: "Done",
};
const PRIORITIES: TaskPriority[] = ["urgent", "high", "medium", "low"];
const PRIORITY_COLORS: Record<string, string> = {
  urgent: "border-l-status-red",
  high: "border-l-status-amber",
  medium: "border-l-accent-cyan",
  low: "border-l-text-muted",
};

function CommentsPanel({
  resourceType,
  resourceId,
  clientId,
}: {
  resourceType: string;
  resourceId: string;
  clientId: string;
}) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [body, setBody] = useState("");

  const { data: comments } = useQuery({
    queryKey: ["comments", clientId, resourceType, resourceId],
    queryFn: async () => {
      const { data } = await api.get<RecordComment[]>("/comments", {
        params: { clientId, resourceType, resourceId },
      });
      return data;
    },
  });

  const post = useMutation({
    mutationFn: async () => {
      await api.post("/comments", { clientId, resourceType, resourceId, body });
    },
    onSuccess: () => {
      setBody("");
      queryClient.invalidateQueries({ queryKey: ["comments", clientId, resourceType, resourceId] });
      queryClient.invalidateQueries({ queryKey: ["team-feed", clientId] });
      toast("Comment posted", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <div className="mt-2 space-y-2 border-t border-border-hairline pt-2">
      {(comments || []).map((c) => (
        <div key={c._id} className="text-xs">
          <span className="font-medium">{c.authorName}</span>
          <span className="text-text-muted ml-1">{new Date(c.createdAt).toLocaleString()}</span>
          <p className="text-text-secondary mt-0.5">{c.body}</p>
        </div>
      ))}
      <div className="flex gap-1">
        <input
          value={body}
          onChange={(e) => setBody(e.target.value)}
          placeholder="Add comment… use @name to mention"
          className="flex-1 rounded-card border border-border-hairline bg-navy-deep/60 px-2 py-1 text-xs"
        />
        <Btn variant="ghost" className="text-xs px-2" disabled={!body.trim() || post.isPending} onClick={() => post.mutate()}>
          Post
        </Btn>
      </div>
    </div>
  );
}

export function TasksPage() {
  const { clientId } = useClient();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();

  const [view, setView] = useState<"board" | "list">("board");
  const [search, setSearch] = useState("");
  const [expandedTask, setExpandedTask] = useState<string | null>(null);
  const [newTitle, setNewTitle] = useState("");
  const [aiSuggestions, setAiSuggestions] = useState<AnalyzeResponse | null>(null);

  const tasksQ = useQuery({
    queryKey: ["tasks", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Task>>("/tasks", {
        params: { clientId, pageSize: 200 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const teamQ = useQuery({
    queryKey: ["settings-team"],
    queryFn: async () => {
      const { data } = await api.get<User[]>("/settings/team");
      return data;
    },
    enabled: !!clientId,
  });

  const feedQ = useQuery({
    queryKey: ["team-feed", clientId],
    queryFn: async () => {
      const { data } = await api.get<{ items: FeedItem[] }>("/team-feed", { params: { clientId } });
      return data.items;
    },
    enabled: !!clientId,
  });

  const approvalsQ = useQuery({
    queryKey: ["approvals", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<ApprovalRequest>>("/approvals", {
        params: { clientId, status: "pending" },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return tasksQ.data ?? [];
    return (tasksQ.data ?? []).filter(
      (t) =>
        t.title.toLowerCase().includes(q) ||
        t.assigneeName?.toLowerCase().includes(q) ||
        t.priority.includes(q)
    );
  }, [tasksQ.data, search]);

  const byStatus = useMemo(() => {
    const map: Record<string, Task[]> = { todo: [], in_progress: [], done: [] };
    for (const t of filtered) {
      if (map[t.status]) map[t.status].push(t);
      else if (t.status === "cancelled") map.done.push(t);
    }
    return map;
  }, [filtered]);

  const createTask = useMutation({
    mutationFn: async () => {
      await api.post("/tasks", {
        clientId,
        title: newTitle,
        assigneeId: user?._id || "",
        priority: "medium",
        status: "todo",
      });
    },
    onSuccess: () => {
      setNewTitle("");
      queryClient.invalidateQueries({ queryKey: ["tasks", clientId] });
      toast("Task created", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const updateTask = useMutation({
    mutationFn: async (payload: { id: string; status?: string; priority?: TaskPriority; assigneeId?: string; due?: string }) => {
      await api.patch(`/tasks/${payload.id}`, payload);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["tasks", clientId] }),
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteTask = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/tasks/${id}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tasks", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const pendingDeleteRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const aiPrioritize = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<AnalyzeResponse>("/ai/analyze", { clientId, range: "7d" });
      return data;
    },
    onSuccess: (data) => {
      setAiSuggestions(data);
      toast("Priority suggestions ready", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const reviewApproval = useMutation({
    mutationFn: async ({ id, action }: { id: string; action: "approve" | "reject" }) => {
      await api.post(`/approvals/${id}/${action}`, { note: "" });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["approvals", clientId] });
      queryClient.invalidateQueries({ queryKey: ["team-feed", clientId] });
      toast("Updated", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handleDelete = async (task: Task) => {
    const ok = await confirm({
      title: "Delete task?",
      message: `"${task.title}" will be permanently removed.`,
      confirmLabel: "Delete",
    });
    if (!ok) return;

    if (pendingDeleteRef.current) clearTimeout(pendingDeleteRef.current);

    toast(`"${task.title}" deleted`, {
      type: "success",
      undo: {
        label: "Undo",
        onUndo: () => {
          if (pendingDeleteRef.current) {
            clearTimeout(pendingDeleteRef.current);
            pendingDeleteRef.current = null;
          }
        },
      },
    });

    pendingDeleteRef.current = setTimeout(() => {
      deleteTask.mutate(task._id);
      pendingDeleteRef.current = null;
    }, 5000);
  };

  const renderTaskCard = (task: Task, status: string) => (
    <li
      key={task._id}
      className={cn(
        "rounded-card border border-border-hairline bg-navy-base/60 p-3 border-l-4",
        PRIORITY_COLORS[task.priority] || PRIORITY_COLORS.medium
      )}
      data-testid={`task-${task._id}`}
    >
      <p className="text-sm font-medium">{task.title}</p>
      <div className="mt-2 flex flex-wrap gap-2 text-xs">
        <select
          value={task.priority}
          onChange={(e) =>
            updateTask.mutate({ id: task._id, priority: e.target.value as TaskPriority })
          }
          className="rounded-card border border-border-hairline bg-navy-deep/60 px-1 py-0.5"
        >
          {PRIORITIES.map((p) => (
            <option key={p} value={p}>
              {p}
            </option>
          ))}
        </select>
        <select
          value={task.assigneeId}
          onChange={(e) => updateTask.mutate({ id: task._id, assigneeId: e.target.value })}
          className="rounded-card border border-border-hairline bg-navy-deep/60 px-1 py-0.5 max-w-[120px]"
        >
          {(teamQ.data ?? []).map((m) => (
            <option key={m._id} value={m._id}>
              {m.name}
            </option>
          ))}
        </select>
        <input
          type="date"
          value={task.due?.slice(0, 10) ?? ""}
          onChange={(e) =>
            updateTask.mutate({
              id: task._id,
              due: e.target.value ? new Date(e.target.value).toISOString() : undefined,
            })
          }
          className="rounded-card border border-border-hairline bg-navy-deep/60 px-1 py-0.5"
        />
      </div>
      <div className="flex flex-wrap gap-1 mt-2">
        {STATUSES.filter((s) => s !== status).map((s) => (
          <button
            key={s}
            type="button"
            className="text-[10px] text-accent-cyan"
            onClick={() => updateTask.mutate({ id: task._id, status: s })}
          >
            → {STATUS_LABELS[s]}
          </button>
        ))}
        <button type="button" className="text-[10px] text-text-muted ml-auto" onClick={() => setExpandedTask(expandedTask === task._id ? null : task._id)}>
          {expandedTask === task._id ? "Hide" : "Comments"}
        </button>
        <button type="button" className="text-[10px] text-status-red" onClick={() => handleDelete(task)}>
          Delete
        </button>
      </div>
      {expandedTask === task._id && clientId && (
        <CommentsPanel resourceType="task" resourceId={task._id} clientId={clientId} />
      )}
    </li>
  );

  return (
    <RunPageShell
      testId="tasks-page"
      title="Tasks"
      subtitle="Board and list views, assignment, priorities, comments, and AI suggestions"
      action={
        <Btn
          variant="ghost"
          data-testid="tasks-ai-prioritize"
          onClick={() => aiPrioritize.mutate()}
          disabled={aiPrioritize.isPending}
        >
          {aiPrioritize.isPending ? "Analyzing…" : "AI prioritize"}
        </Btn>
      }
      toolbar={
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
          <div className="inline-flex rounded-full border border-border-hairline bg-navy-deep/60 p-0.5">
            {(["board", "list"] as const).map((v) => (
              <button
                key={v}
                type="button"
                data-testid={`tasks-view-${v}`}
                onClick={() => setView(v)}
                className={cn(
                  "interactive rounded-full px-3 py-1.5 type-caption capitalize",
                  view === v ? "bg-accent-royal/20 text-text-primary" : "text-text-muted"
                )}
              >
                {v}
              </button>
            ))}
          </div>
          <ListToolbar search={search} onSearchChange={setSearch} searchPlaceholder="Search tasks…" />
        </div>
      }
    >
      <div className="flex flex-wrap gap-2">
        <input
          value={newTitle}
          onChange={(e) => setNewTitle(e.target.value)}
          placeholder="New task title…"
          data-testid="tasks-new-input"
          className="flex-1 min-w-[200px] rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
          onKeyDown={(e) => e.key === "Enter" && newTitle.trim() && createTask.mutate()}
        />
        <Btn data-testid="tasks-add-btn" onClick={() => createTask.mutate()} disabled={!newTitle.trim() || createTask.isPending}>
          Add task
        </Btn>
      </div>

      {aiSuggestions && (
        <Panel title="AI priority suggestions" subtitle="Based on recent performance — focus on act items first">
          <p className="type-body text-text-secondary whitespace-pre-wrap mb-3">{aiSuggestions.summary}</p>
          <AiResultMeta
            feedback={{
              content: `${aiSuggestions.summary}\n${aiSuggestions.actions.map((a) => `[${a.type}] ${a.text}`).join("\n")}`,
              feature: "analyze",
              clientId,
            }}
          />
          <ul className="space-y-1 text-sm">
            {aiSuggestions.actions.map((a) => (
              <li key={a.text} className={cn(a.type === "act" && "text-status-amber")}>
                [{a.type.toUpperCase()}] {a.text}
              </li>
            ))}
          </ul>
        </Panel>
      )}

      {approvalsQ.data && approvalsQ.data.length > 0 && (
        <Panel title="Approval requests">
          <ul className="space-y-2">
            {approvalsQ.data.map((a) => (
              <li key={a._id} className="flex flex-wrap items-center justify-between gap-2 rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-sm">
                <div>
                  <p className="font-medium">{a.resourceLabel || a.resourceType}</p>
                  <p className="type-caption text-text-muted">
                    Requested by {a.requestedByName} → {a.assigneeName || "team"}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Btn variant="ghost" onClick={() => reviewApproval.mutate({ id: a._id, action: "approve" })}>
                    Approve
                  </Btn>
                  <Btn variant="ghost" onClick={() => reviewApproval.mutate({ id: a._id, action: "reject" })}>
                    Reject
                  </Btn>
                </div>
              </li>
            ))}
          </ul>
        </Panel>
      )}

      {tasksQ.isLoading ? null : tasksQ.isError ? (
        <QueryError onRetry={() => tasksQ.refetch()} />
      ) : view === "board" ? (
        <div className="grid gap-4 md:grid-cols-3" data-testid="tasks-board">
          {STATUSES.map((status) => (
            <div key={status} className="rounded-card border border-border-hairline bg-navy-deep/30 p-3">
              <h3 className="type-caption font-medium text-text-muted mb-3 uppercase tracking-wide">
                {STATUS_LABELS[status]} ({byStatus[status]?.length || 0})
              </h3>
              <ul className="space-y-2 min-h-[120px]">
                {(byStatus[status] || []).map((task) => renderTaskCard(task, status))}
              </ul>
            </div>
          ))}
        </div>
      ) : (
        <Table
          data={filtered}
          keyFn={(t) => t._id}
          stickyHeader
          emptyMessage="No tasks match your search."
          columns={[
            { key: "title", header: "Task", render: (t) => t.title },
            { key: "status", header: "Status", render: (t) => STATUS_LABELS[t.status] ?? t.status },
            { key: "priority", header: "Priority", render: (t) => t.priority },
            { key: "assignee", header: "Assignee", render: (t) => t.assigneeName || "—" },
            {
              key: "due",
              header: "Due",
              render: (t) => (t.due ? new Date(t.due).toLocaleDateString() : "—"),
            },
          ]}
        />
      )}

      <Panel title="Team activity feed">
        {feedQ.isError ? (
          <QueryError onRetry={() => feedQ.refetch()} />
        ) : !feedQ.data?.length ? (
          <EmptyState title="No activity" description="Task updates and comments appear here." className="py-4" />
        ) : (
          <ul className="space-y-2">
            {feedQ.data.map((item, i) => (
              <li key={i} className="flex gap-3 text-sm border-b border-border-hairline/50 pb-2">
                <span className="type-caption uppercase text-text-muted w-16 shrink-0 pt-0.5">{item.kind}</span>
                <div>
                  <p>{item.title}</p>
                  <p className="type-caption text-text-muted">{item.at ? new Date(item.at).toLocaleString() : ""}</p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </RunPageShell>
  );
}
