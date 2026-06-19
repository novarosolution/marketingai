"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { weekStartISO } from "@/lib/ai";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { ContentItem, Paginated } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

const DAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"] as const;
const PLATFORMS: Record<string, string> = {
  ig: "Instagram",
  fb: "Facebook",
  wa: "WhatsApp",
  google: "Google",
};

const STATUS_COLORS: Record<string, string> = {
  idea: "border-text-muted/40 bg-navy-base/40",
  scheduled: "border-accent-royal/40 bg-accent-royal/10",
  posted: "border-status-green/40 bg-status-green/10",
};

export function ContentPlannerPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const weekOf = weekStartISO();
  const [editing, setEditing] = useState<ContentItem | null>(null);
  const [editCaption, setEditCaption] = useState("");
  const [editIdea, setEditIdea] = useState("");
  const [scheduleAt, setScheduleAt] = useState("");

  const { data: items, isLoading } = useQuery({
    queryKey: ["content", clientId, weekOf],
    queryFn: async () => {
      const { data } = await api.get<Paginated<ContentItem>>("/content", {
        params: { clientId, weekOf, pageSize: 100 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const byDay = useMemo(() => {
    const map: Record<string, ContentItem[]> = {};
    for (const d of DAYS) map[d] = [];
    for (const item of items ?? []) {
      map[item.day]?.push(item);
    }
    return map;
  }, [items]);

  const generateMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post("/ai/content-week", { clientId });
      return data;
    },
    onSuccess: (data) => {
      toast(`${data.savedCount} posts generated`, "success");
      queryClient.invalidateQueries({ queryKey: ["content", clientId, weekOf] });
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const updateMutation = useMutation({
    mutationFn: async (payload: {
      id: string;
      idea?: string;
      caption?: string;
      status?: ContentItem["status"];
      scheduledAt?: string | null;
    }) => {
      const { id, ...body } = payload;
      const { data } = await api.patch<ContentItem>(`/content/${id}`, body);
      return data;
    },
    onSuccess: () => {
      toast("Post updated", "success");
      setEditing(null);
      queryClient.invalidateQueries({ queryKey: ["content", clientId, weekOf] });
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const openEdit = (item: ContentItem) => {
    setEditing(item);
    setEditIdea(item.idea);
    setEditCaption(item.caption);
    setScheduleAt(
      item.scheduledAt
        ? new Date(item.scheduledAt).toISOString().slice(0, 16)
        : ""
    );
  };

  if (!clientId) {
    return (
      <EmptyState
        title="No client selected"
        description="Pick a client to view the content calendar."
      />
    );
  }

  return (
    <div className="space-y-6">
      <Panel
        title="Generate week"
        subtitle={`Week of ${weekOf} · ${client?.name}`}
        action={
          <Btn
            disabled={generateMutation.isPending}
            onClick={() => generateMutation.mutate()}
          >
            {generateMutation.isPending ? "Generating…" : "Generate week with AI"}
          </Btn>
        }
      >
        <p className="text-sm text-text-muted">
          Fills this week&apos;s calendar via{" "}
          <code className="text-accent-cyan">POST /api/ai/content-week</code>. Existing
          posts remain; new ideas are appended.
        </p>
      </Panel>

      {isLoading ? (
        <PanelSkeleton rows={6} />
      ) : (items ?? []).length === 0 ? (
        <EmptyState
          title="Calendar is empty"
          description="Generate a week of content or add posts manually."
          action={
            <Btn
              disabled={generateMutation.isPending}
              onClick={() => generateMutation.mutate()}
            >
              Generate week
            </Btn>
          }
        />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
          {DAYS.map((day, di) => (
            <motion.div
              key={day}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: di * 0.04 }}
              className="glass-card flex min-h-[200px] flex-col"
            >
              <div className="border-b border-border-hairline px-3 py-2">
                <p className="font-heading text-sm font-semibold text-text-primary">
                  {day}
                </p>
              </div>
              <div className="flex-1 space-y-2 p-2">
                {(byDay[day] ?? []).length === 0 ? (
                  <p className="py-4 text-center text-xs text-text-muted">—</p>
                ) : (
                  (byDay[day] ?? []).map((item) => (
                    <button
                      key={item._id}
                      type="button"
                      onClick={() => openEdit(item)}
                      className={cn(
                        "w-full rounded-card border p-2 text-left transition-colors hover:border-accent-royal/50",
                        STATUS_COLORS[item.status]
                      )}
                    >
                      <p className="text-[10px] uppercase text-text-muted">
                        {PLATFORMS[item.platform] ?? item.platform}
                      </p>
                      <p className="mt-0.5 line-clamp-2 text-xs text-text-primary">
                        {item.idea}
                      </p>
                      <p className="mt-1 text-[10px] capitalize text-text-muted">
                        {item.status}
                      </p>
                    </button>
                  ))
                )}
              </div>
            </motion.div>
          ))}
        </div>
      )}

      {/* Edit modal */}
      {editing && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 p-4 sm:items-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="glass-card w-full max-w-lg p-5"
          >
            <h3 className="font-heading text-lg font-semibold text-text-primary">
              Edit post
            </h3>
            <div className="mt-4 space-y-3">
              <div>
                <label className="text-xs text-text-muted">Idea</label>
                <input
                  value={editIdea}
                  onChange={(e) => setEditIdea(e.target.value)}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm text-text-primary outline-none"
                />
              </div>
              <div>
                <label className="text-xs text-text-muted">Caption</label>
                <textarea
                  value={editCaption}
                  onChange={(e) => setEditCaption(e.target.value)}
                  rows={3}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm text-text-primary outline-none"
                />
              </div>
              <div>
                <label className="text-xs text-text-muted">Schedule at</label>
                <input
                  type="datetime-local"
                  value={scheduleAt}
                  onChange={(e) => setScheduleAt(e.target.value)}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm text-text-primary outline-none"
                />
              </div>
            </div>
            <div className="mt-5 flex flex-wrap gap-2">
              <Btn
                onClick={() =>
                  updateMutation.mutate({
                    id: editing._id,
                    idea: editIdea,
                    caption: editCaption,
                  })
                }
                disabled={updateMutation.isPending}
              >
                Save
              </Btn>
              <Btn
                variant="ghost"
                onClick={() =>
                  updateMutation.mutate({
                    id: editing._id,
                    status: "scheduled",
                    scheduledAt: scheduleAt
                      ? new Date(scheduleAt).toISOString()
                      : new Date().toISOString(),
                  })
                }
                disabled={updateMutation.isPending}
              >
                Schedule
              </Btn>
              <Btn variant="ghost" onClick={() => setEditing(null)}>
                Cancel
              </Btn>
            </div>
          </motion.div>
        </div>
      )}
    </div>
  );
}
