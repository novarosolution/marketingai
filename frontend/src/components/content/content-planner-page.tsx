"use client";

import Link from "next/link";
import { useMemo, useState, useEffect, useRef } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { addWeeksISO, weekStartISO } from "@/lib/ai";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { AITrace, ContentItem, Paginated } from "@/lib/types";
import { AiPageShell } from "@/components/ai/ai-page-shell";
import { AiModelBadge } from "@/components/ai/ai-model-badge";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { QueryError } from "@/components/ui/query-error";
import { useConfirm } from "@/components/ui/modal";
import { getPref, setPref, PREF_KEYS } from "@/lib/user-prefs";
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

const GENERATE_TRACE: AITrace = { mode: "draft+finalize", draftProvider: "Groq", finalProvider: "Claude" };

export function ContentPlannerPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();

  const [weekOf, setWeekOf] = useState(() => weekStartISO());
  const [editing, setEditing] = useState<ContentItem | null>(null);
  const [editCaption, setEditCaption] = useState("");
  const [editIdea, setEditIdea] = useState("");
  const [scheduleAt, setScheduleAt] = useState("");
  const [lastGenerateTrace, setLastGenerateTrace] = useState<AITrace | null>(null);
  const [lastGeneratePreview, setLastGeneratePreview] = useState("");

  const router = useRouter();
  const searchParams = useSearchParams();
  const createHandled = useRef(false);

  const itemsQ = useQuery({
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
    for (const item of itemsQ.data ?? []) {
      map[item.day]?.push(item);
    }
    return map;
  }, [itemsQ.data]);

  const scheduledCount = (itemsQ.data ?? []).filter((i) => i.status === "scheduled").length;
  const ideaCount = (itemsQ.data ?? []).filter((i) => i.status === "idea").length;

  const generateMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post("/ai/content-week", { clientId });
      return data;
    },
    onSuccess: (data) => {
      setLastGenerateTrace(GENERATE_TRACE);
      const preview =
        data.week
          ?.map(
            (d: { day: string; posts: { platform: string; idea: string }[] }) =>
              `${d.day}: ${d.posts.map((p) => `${p.platform} — ${p.idea}`).join("; ")}`
          )
          .join("\n") || `${data.savedCount} posts generated`;
      setLastGeneratePreview(preview);
      toast(`${data.savedCount} posts generated`, "success");
      queryClient.invalidateQueries({ queryKey: ["content", clientId, weekOf] });
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const createMutation = useMutation({
    mutationFn: async (day: (typeof DAYS)[number]) => {
      const platform = getPref(PREF_KEYS.contentPlatform, "ig");
      await api.post("/content", {
        clientId,
        weekOf,
        day,
        platform,
        idea: "New post idea",
        caption: "",
        status: "idea",
      });
      setPref(PREF_KEYS.contentDay, day);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["content", clientId, weekOf] });
      toast("Post added", "success");
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  useEffect(() => {
    if (searchParams.get("create") !== "content" || !clientId || createHandled.current) return;
    createHandled.current = true;
    const day = getPref<(typeof DAYS)[number]>(PREF_KEYS.contentDay, "MON");
    createMutation.mutate(day);
    router.replace("/content", { scroll: false });
  }, [searchParams, clientId, createMutation, router]);

  const updateMutation = useMutation({
    mutationFn: async (payload: {
      id: string;
      idea?: string;
      caption?: string;
      status?: ContentItem["status"];
      scheduledAt?: string | null;
    }) => {
      const { id, ...body } = payload;
      await api.patch<ContentItem>(`/content/${id}`, body);
    },
    onSuccess: () => {
      toast("Post updated", "success");
      setEditing(null);
      queryClient.invalidateQueries({ queryKey: ["content", clientId, weekOf] });
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const deleteMutation = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/content/${id}`);
    },
    onSuccess: () => {
      toast("Post removed", "success");
      setEditing(null);
      queryClient.invalidateQueries({ queryKey: ["content", clientId, weekOf] });
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const pushToSocial = useMutation({
    mutationFn: async (item: ContentItem) => {
      await api.post("/studio/send-to", {
        clientId,
        destination: "social",
        content: item.caption || item.idea,
        meta: { platform: item.platform, contentId: item._id },
      });
    },
    onSuccess: () => toast("Social draft created — approve before publishing", "success"),
    onError: (e) => toast(getErrorMessage(e)),
  });

  const openEdit = (item: ContentItem) => {
    setEditing(item);
    setEditIdea(item.idea);
    setEditCaption(item.caption);
    setScheduleAt(item.scheduledAt ? new Date(item.scheduledAt).toISOString().slice(0, 16) : "");
  };

  const handleDelete = async (item: ContentItem) => {
    const ok = await confirm({
      title: "Delete post?",
      message: "This removes the calendar entry permanently.",
      confirmLabel: "Delete",
    });
    if (ok) deleteMutation.mutate(item._id);
  };

  const handlePushSocial = async (item: ContentItem) => {
    const ok = await confirm({
      title: "Push to social?",
      message: "Creates a draft in Social — manager approval required before publishing.",
      confirmLabel: "Create draft",
    });
    if (ok) pushToSocial.mutate(item);
  };

  return (
    <AiPageShell
      testId="content-planner-page"
      title="Content Planner"
      subtitle="Weekly calendar — generate with AI, refine in Studio, push to social with approval"
      action={
        <div className="flex gap-2">
          <Btn
            variant="primary"
            data-testid="content-generate-week"
            disabled={generateMutation.isPending}
            onClick={() => generateMutation.mutate()}
          >
            {generateMutation.isPending ? "Generating…" : "Generate week with AI"}
          </Btn>
          <Link href="/studio">
            <Btn variant="ghost" className="text-xs">Studio</Btn>
          </Link>
        </div>
      }
      toolbar={
        <div className="flex flex-wrap items-center gap-2">
          <Btn variant="ghost" onClick={() => setWeekOf(addWeeksISO(weekOf, -1))}>
            ← Prev week
          </Btn>
          <span className="type-caption text-text-muted">Week of {weekOf}</span>
          <Btn variant="ghost" onClick={() => setWeekOf(addWeeksISO(weekOf, 1))}>
            Next week →
          </Btn>
          <Btn variant="ghost" onClick={() => setWeekOf(weekStartISO())}>
            This week
          </Btn>
        </div>
      }
    >
      <div className="grid gap-4 sm:grid-cols-3">
        <Panel title="Posts this week">
          <p className="font-heading text-3xl font-bold text-accent-cyan">{itemsQ.data?.length ?? "—"}</p>
        </Panel>
        <Panel title="Scheduled">
          <p className="font-heading text-3xl font-bold text-status-green">{scheduledCount}</p>
        </Panel>
        <Panel title="Ideas">
          <p className="font-heading text-3xl font-bold">{ideaCount}</p>
        </Panel>
      </div>

      {lastGenerateTrace && (
        <div className="rounded-card border border-border-hairline bg-navy-deep/40 p-3">
          <p className="type-caption text-text-muted mb-1">Last AI generation</p>
          <AiModelBadge trace={lastGenerateTrace} />
          {lastGeneratePreview && (
            <AiFeedbackBar
              className="mt-2"
              content={lastGeneratePreview}
              feature="content"
              prompt="Generate week with AI"
              clientId={clientId}
            />
          )}
        </div>
      )}

      {itemsQ.isLoading ? null : itemsQ.isError ? (
        <QueryError onRetry={() => itemsQ.refetch()} />
      ) : !(itemsQ.data ?? []).length ? (
        <ModuleEmptyState
          preset="content-empty"
          action={
            <div className="flex flex-col gap-2 sm:flex-row">
              <Btn
                variant="primary"
                disabled={generateMutation.isPending}
                onClick={() => generateMutation.mutate()}
              >
                {generateMutation.isPending ? "Generating…" : "Generate week with AI"}
              </Btn>
              <Btn variant="ghost" onClick={() => createMutation.mutate("MON")}>
                Add single post
              </Btn>
            </div>
          }
        />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7" data-testid="content-calendar">
          {DAYS.map((day, di) => (
            <motion.div
              key={day}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: di * 0.04 }}
              className="glass-card flex min-h-[200px] flex-col"
            >
              <div className="flex items-center justify-between border-b border-border-hairline px-3 py-2">
                <p className="type-label text-text-primary">{day}</p>
                <button type="button" className="text-xs text-accent-cyan" onClick={() => createMutation.mutate(day)}>
                  +
                </button>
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
                      <p className="mt-0.5 line-clamp-2 text-xs text-text-primary">{item.idea}</p>
                      <p className="mt-1 text-[10px] capitalize text-text-muted">{item.status}</p>
                    </button>
                  ))
                )}
              </div>
            </motion.div>
          ))}
        </div>
      )}

      {editing && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 p-4 sm:items-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="glass-card w-full max-w-lg p-5"
            data-testid="content-edit-modal"
          >
            <h3 className="type-h3 text-text-primary">Edit post</h3>
            <p className="type-caption text-text-muted mt-1">
              {client?.name} · {editing.day} · {PLATFORMS[editing.platform]}
            </p>
            <div className="mt-4 space-y-3">
              <div>
                <label className="type-caption text-text-muted">Idea</label>
                <input
                  value={editIdea}
                  onChange={(e) => setEditIdea(e.target.value)}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="type-caption text-text-muted">Caption</label>
                <textarea
                  value={editCaption}
                  onChange={(e) => setEditCaption(e.target.value)}
                  rows={3}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="type-caption text-text-muted">Schedule at</label>
                <input
                  type="datetime-local"
                  value={scheduleAt}
                  onChange={(e) => setScheduleAt(e.target.value)}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div className="mt-5 flex flex-wrap gap-2">
              <Btn
                onClick={() =>
                  updateMutation.mutate({ id: editing._id, idea: editIdea, caption: editCaption })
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
              <Btn variant="ghost" onClick={() => handlePushSocial(editing)}>
                Push to social
              </Btn>
              <Link href="/studio">
                <Btn variant="ghost">Refine in Studio</Btn>
              </Link>
              <Btn variant="ghost" className="text-status-red" onClick={() => handleDelete(editing)}>
                Delete
              </Btn>
              <Btn variant="ghost" onClick={() => setEditing(null)}>
                Cancel
              </Btn>
            </div>
          </motion.div>
        </div>
      )}
    </AiPageShell>
  );
}
