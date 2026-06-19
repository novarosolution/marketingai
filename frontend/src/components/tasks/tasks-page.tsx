"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useAuth } from "@/contexts/auth-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  ApprovalRequest,
  FeedItem,
  Paginated,
  RecordComment,
  Task,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

const STATUSES = ["todo", "in_progress", "done"] as const;
const STATUS_LABELS: Record<string, string> = {
  todo: "To do",
  in_progress: "In progress",
  done: "Done",
};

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
      await api.post("/comments", {
        clientId,
        resourceType,
        resourceId,
        body,
      });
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
          <span className="text-text-muted ml-1">
            {new Date(c.createdAt).toLocaleString()}
          </span>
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
        <Btn
          variant="ghost"
          className="text-xs px-2"
          disabled={!body.trim() || post.isPending}
          onClick={() => post.mutate()}
        >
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
  const [expandedTask, setExpandedTask] = useState<string | null>(null);
  const [newTitle, setNewTitle] = useState("");

  const { data: tasks, isLoading } = useQuery({
    queryKey: ["tasks", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Task>>("/tasks", {
        params: { clientId, pageSize: 200 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const { data: feed } = useQuery({
    queryKey: ["team-feed", clientId],
    queryFn: async () => {
      const { data } = await api.get<{ items: FeedItem[] }>("/team-feed", {
        params: { clientId },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const { data: approvals } = useQuery({
    queryKey: ["approvals", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<ApprovalRequest>>("/approvals", {
        params: { clientId, status: "pending" },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const byStatus = useMemo(() => {
    const map: Record<string, Task[]> = { todo: [], in_progress: [], done: [] };
    for (const t of tasks || []) {
      if (map[t.status]) map[t.status].push(t);
      else if (t.status === "cancelled") map.done.push(t);
    }
    return map;
  }, [tasks]);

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
    mutationFn: async ({ id, status }: { id: string; status: string }) => {
      await api.patch(`/tasks/${id}`, { status });
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["tasks", clientId] }),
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

  if (!clientId) {
    return <EmptyState title="Select a client" description="Choose a client to view tasks." />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-2">
        <input
          value={newTitle}
          onChange={(e) => setNewTitle(e.target.value)}
          placeholder="New task title…"
          className="flex-1 min-w-[200px] rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
          onKeyDown={(e) => e.key === "Enter" && newTitle.trim() && createTask.mutate()}
        />
        <Btn onClick={() => createTask.mutate()} disabled={!newTitle.trim() || createTask.isPending}>
          Add task
        </Btn>
      </div>

      {approvals && approvals.length > 0 && (
        <Panel title="Approval requests">
          <ul className="space-y-2">
            {approvals.map((a) => (
              <li
                key={a._id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-sm"
              >
                <div>
                  <p className="font-medium">{a.resourceLabel || a.resourceType}</p>
                  <p className="text-xs text-text-muted">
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

      {isLoading ? (
        <PanelSkeleton />
      ) : (
        <div className="grid gap-4 md:grid-cols-3">
          {STATUSES.map((status) => (
            <div key={status} className="rounded-card border border-border-hairline bg-navy-deep/30 p-3">
              <h3 className="text-sm font-medium text-text-muted mb-3 uppercase tracking-wide">
                {STATUS_LABELS[status]} ({byStatus[status]?.length || 0})
              </h3>
              <ul className="space-y-2 min-h-[120px]">
                {(byStatus[status] || []).map((task) => (
                  <li
                    key={task._id}
                    className={cn(
                      "rounded-card border border-border-hairline bg-navy-base/60 p-3 border-l-4",
                      PRIORITY_COLORS[task.priority] || PRIORITY_COLORS.medium
                    )}
                  >
                    <p className="text-sm font-medium">{task.title}</p>
                    <p className="text-xs text-text-muted mt-1">
                      {task.assigneeName || "Unassigned"}
                      {task.due && ` · due ${new Date(task.due).toLocaleDateString()}`}
                    </p>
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
                      <button
                        type="button"
                        className="text-[10px] text-text-muted ml-auto"
                        onClick={() =>
                          setExpandedTask(expandedTask === task._id ? null : task._id)
                        }
                      >
                        {expandedTask === task._id ? "Hide" : "Comments"}
                      </button>
                    </div>
                    {expandedTask === task._id && (
                      <CommentsPanel
                        resourceType="task"
                        resourceId={task._id}
                        clientId={clientId}
                      />
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}

      <Panel title="Team activity feed">
        {!feed?.length ? (
          <p className="text-sm text-text-muted">No recent activity.</p>
        ) : (
          <ul className="space-y-2">
            {feed.map((item, i) => (
              <li key={i} className="flex gap-3 text-sm border-b border-border-hairline/50 pb-2">
                <span className="text-[10px] uppercase text-text-muted w-16 shrink-0 pt-0.5">
                  {item.kind}
                </span>
                <div>
                  <p>{item.title}</p>
                  <p className="text-xs text-text-muted">
                    {item.at ? new Date(item.at).toLocaleString() : ""}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
}
