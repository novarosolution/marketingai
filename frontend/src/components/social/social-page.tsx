"use client";

import { useCallback, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useAuth } from "@/contexts/auth-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  Paginated,
  SocialAccount,
  SocialInteraction,
  SocialPost,
  SocialReplyCommentResponse,
  SocialWeekPostsResponse,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

const TABS = ["Calendar", "Compose", "Inbox", "Accounts"] as const;
const PLAT_LABEL: Record<string, string> = {
  ig: "Instagram",
  fb: "Facebook",
  linkedin: "LinkedIn",
  google: "Google",
};
const PLAT_COLOR: Record<string, string> = {
  ig: "from-pink-500/20 to-purple-500/20 border-pink-500/30",
  fb: "from-blue-500/20 to-blue-600/20 border-blue-500/30",
  linkedin: "from-sky-500/20 to-sky-600/20 border-sky-500/30",
  google: "from-red-500/20 to-yellow-500/20 border-red-500/30",
};

function startOfWeek(d: Date) {
  const x = new Date(d);
  x.setDate(x.getDate() - x.getDay() + 1);
  x.setHours(0, 0, 0, 0);
  return x;
}

function addDays(d: Date, n: number) {
  const x = new Date(d);
  x.setDate(x.getDate() + n);
  return x;
}

function PlatformPreview({ platform, content }: { platform: string; content: string }) {
  return (
    <div
      className={cn(
        "rounded-card border bg-gradient-to-br p-3 text-sm",
        PLAT_COLOR[platform] || "border-border-hairline bg-navy-deep/40"
      )}
    >
      <p className="text-[10px] font-semibold uppercase text-text-muted mb-1">
        {PLAT_LABEL[platform] || platform}
      </p>
      <p className="whitespace-pre-wrap text-text-primary line-clamp-6">{content || "…"}</p>
    </div>
  );
}

export function SocialPage() {
  const { clientId } = useClient();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const isManager = user?.role === "founder" || user?.role === "manager";

  const [tab, setTab] = useState<(typeof TABS)[number]>("Calendar");
  const [view, setView] = useState<"week" | "month">("week");
  const [cursor, setCursor] = useState(() => startOfWeek(new Date()));
  const [content, setContent] = useState("");
  const [selectedAccounts, setSelectedAccounts] = useState<string[]>([]);
  const [scheduleAt, setScheduleAt] = useState("");
  const [aiTheme, setAiTheme] = useState("");
  const [selectedInbox, setSelectedInbox] = useState<SocialInteraction | null>(null);
  const [replyDraft, setReplyDraft] = useState("");

  const range = useMemo(() => {
    const from = cursor;
    const days = view === "week" ? 7 : 30;
    const to = addDays(from, days);
    return { from: from.toISOString(), to: to.toISOString() };
  }, [cursor, view]);

  const { data: accounts, isLoading: accountsLoading } = useQuery({
    queryKey: ["social-accounts", clientId],
    queryFn: async () => {
      const { data } = await api.get<SocialAccount[]>("/social/accounts", {
        params: { clientId },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const { data: calendarPosts, isLoading: calLoading } = useQuery({
    queryKey: ["social-calendar", clientId, range.from, range.to],
    queryFn: async () => {
      const { data } = await api.get<SocialPost[]>("/social/posts/calendar", {
        params: { clientId, from: range.from, to: range.to },
      });
      return data;
    },
    enabled: !!clientId && tab === "Calendar",
  });

  const { data: pendingPosts } = useQuery({
    queryKey: ["social-pending", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<SocialPost>>("/social/posts", {
        params: { clientId, status: "pending_approval", pageSize: 20 },
      });
      return data.items;
    },
    enabled: !!clientId && isManager,
  });

  const { data: inbox, isLoading: inboxLoading } = useQuery({
    queryKey: ["social-inbox", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<SocialInteraction>>("/social/inbox", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Inbox",
  });

  const createPost = useMutation({
    mutationFn: async (opts: { submitApproval?: boolean; schedule?: boolean }) => {
      const { data: post } = await api.post<SocialPost>("/social/posts", {
        clientId,
        accountIds: selectedAccounts,
        content,
        media: [],
        scheduledAt: scheduleAt ? new Date(scheduleAt).toISOString() : null,
        status: "draft",
      });
      if (opts.submitApproval) {
        await api.post(`/social/posts/${post._id}/submit-approval`);
      } else if (opts.schedule && scheduleAt) {
        await api.post(`/social/posts/${post._id}/schedule`);
      }
      return post;
    },
    onSuccess: () => {
      toast("Post saved", "success");
      setContent("");
      setScheduleAt("");
      queryClient.invalidateQueries({ queryKey: ["social-calendar", clientId] });
      queryClient.invalidateQueries({ queryKey: ["social-pending", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const aiWeek = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<SocialWeekPostsResponse>("/ai/social/week-posts", {
        clientId,
        theme: aiTheme,
        startDate: cursor.toISOString().slice(0, 10),
      });
      return data;
    },
    onSuccess: (data) => {
      toast(`Generated ${data.savedCount} draft posts`, "success");
      queryClient.invalidateQueries({ queryKey: ["social-calendar", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const aiReply = useMutation({
    mutationFn: async () => {
      if (!selectedInbox) throw new Error("No comment selected");
      const { data } = await api.post<SocialReplyCommentResponse>("/ai/social/reply-comment", {
        clientId,
        commentBody: selectedInbox.body,
        platform: selectedInbox.platform,
      });
      return data;
    },
    onSuccess: (data) => {
      setReplyDraft(data.reply);
      toast("AI reply ready", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const sendReply = useMutation({
    mutationFn: async () => {
      if (!selectedInbox) throw new Error("No comment selected");
      await api.post(`/social/inbox/${selectedInbox._id}/reply`, { body: replyDraft });
    },
    onSuccess: () => {
      toast("Reply sent", "success");
      setReplyDraft("");
      queryClient.invalidateQueries({ queryKey: ["social-inbox", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const approvePost = useMutation({
    mutationFn: (postId: string) => api.post(`/social/posts/${postId}/approve`, { note: "" }),
    onSuccess: () => {
      toast("Approved", "success");
      queryClient.invalidateQueries({ queryKey: ["social-pending", clientId] });
      queryClient.invalidateQueries({ queryKey: ["social-calendar", clientId] });
    },
  });

  const mockConnect = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<SocialAccount[]>("/social/accounts/mock-connect", null, {
        params: { clientId },
      });
      return data;
    },
    onSuccess: () => {
      toast("Demo accounts connected", "success");
      queryClient.invalidateQueries({ queryKey: ["social-accounts", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const syncInbox = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ imported: number }>("/social/inbox/sync", null, {
        params: { clientId },
      });
      return data;
    },
    onSuccess: (d) => {
      toast(`Synced ${d.imported} items`, "success");
      queryClient.invalidateQueries({ queryKey: ["social-inbox", clientId] });
    },
  });

  const toggleAccount = useCallback((id: string) => {
    setSelectedAccounts((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  }, []);

  const days = view === "week" ? 7 : 30;
  const dayCols = Array.from({ length: days }, (_, i) => addDays(cursor, i));

  const postsByDay = useMemo(() => {
    const map = new Map<string, SocialPost[]>();
    for (const p of calendarPosts || []) {
      if (!p.scheduledAt) continue;
      const key = new Date(p.scheduledAt).toDateString();
      map.set(key, [...(map.get(key) || []), p]);
    }
    return map;
  }, [calendarPosts]);

  const previewPlatforms = useMemo(() => {
    const plats = new Set<string>();
    for (const id of selectedAccounts) {
      const acc = accounts?.find((a) => a._id === id);
      if (acc) plats.add(acc.platform);
    }
    return Array.from(plats);
  }, [selectedAccounts, accounts]);

  if (!clientId) {
    return <EmptyState title="Select a client" description="Choose a client for social publishing." />;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1 rounded-card border border-border-hairline p-1">
          {TABS.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={cn(
                "rounded-card px-3 py-1.5 text-sm",
                tab === t ? "bg-accent-royal/20 text-text-primary" : "text-text-secondary"
              )}
            >
              {t}
              {t === "Inbox" && inbox?.some((i) => i.status === "unread") ? (
                <span className="ml-1 rounded-full bg-accent-royal px-1.5 text-[10px] text-white">
                  {inbox.filter((i) => i.status === "unread").length}
                </span>
              ) : null}
            </button>
          ))}
        </div>
        {isManager && pendingPosts && pendingPosts.length > 0 && (
          <span className="text-xs text-status-amber">
            {pendingPosts.length} awaiting approval
          </span>
        )}
      </div>

      {tab === "Calendar" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <Btn variant="ghost" onClick={() => setCursor(addDays(cursor, view === "week" ? -7 : -30))}>
              ←
            </Btn>
            <Btn variant="ghost" onClick={() => setCursor(startOfWeek(new Date()))}>
              Today
            </Btn>
            <Btn variant="ghost" onClick={() => setCursor(addDays(cursor, view === "week" ? 7 : 30))}>
              →
            </Btn>
            <select
              value={view}
              onChange={(e) => setView(e.target.value as "week" | "month")}
              className="rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-sm"
            >
              <option value="week">Week</option>
              <option value="month">Month</option>
            </select>
            <input
              value={aiTheme}
              onChange={(e) => setAiTheme(e.target.value)}
              placeholder="Theme for AI week (optional)"
              className="flex-1 min-w-[180px] rounded-card border border-border-hairline bg-navy-base/40 px-3 py-1.5 text-sm"
            />
            <Btn variant="ghost" onClick={() => aiWeek.mutate()} disabled={aiWeek.isPending}>
              {aiWeek.isPending ? "Generating…" : "Generate a week of posts"}
            </Btn>
          </div>

          {calLoading ? (
            <PanelSkeleton rows={4} />
          ) : (
            <div
              className={cn(
                "grid gap-2",
                view === "week" ? "grid-cols-7" : "grid-cols-7 sm:grid-cols-7"
              )}
            >
              {dayCols.map((day) => {
                const posts = postsByDay.get(day.toDateString()) || [];
                const isToday = day.toDateString() === new Date().toDateString();
                return (
                  <Panel
                    key={day.toISOString()}
                    className={cn("min-h-[120px] p-2", isToday && "ring-1 ring-accent-cyan/40")}
                  >
                    <p className="text-[10px] font-semibold text-text-muted">
                      {day.toLocaleDateString("en-IN", { weekday: "short", day: "numeric" })}
                    </p>
                    <div className="mt-1 space-y-1">
                      {posts.map((p) => (
                        <div
                          key={p._id}
                          className="rounded border border-border-hairline/60 bg-navy-deep/50 p-1.5 text-[10px]"
                        >
                          <p className="line-clamp-2 text-text-primary">{p.content}</p>
                          <p className="mt-0.5 capitalize text-text-muted">{p.status}</p>
                        </div>
                      ))}
                    </div>
                  </Panel>
                );
              })}
            </div>
          )}

          {isManager && pendingPosts && pendingPosts.length > 0 && (
            <Panel className="p-4">
              <h3 className="font-heading text-sm font-semibold">Approval queue</h3>
              <ul className="mt-2 space-y-2">
                {pendingPosts.map((p) => (
                  <li
                    key={p._id}
                    className="flex items-start justify-between gap-3 rounded-card border border-border-hairline p-3"
                  >
                    <p className="text-sm line-clamp-2">{p.content}</p>
                    <div className="flex shrink-0 gap-2">
                      <Btn variant="ghost" onClick={() => approvePost.mutate(p._id)}>
                        Approve
                      </Btn>
                    </div>
                  </li>
                ))}
              </ul>
            </Panel>
          )}
        </div>
      )}

      {tab === "Compose" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Panel className="space-y-3 p-4">
            <h3 className="font-heading text-sm font-semibold">Composer</h3>
            <textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              rows={6}
              placeholder="Write your post…"
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
            />
            <div>
              <p className="mb-1 text-xs text-text-muted">Accounts</p>
              <div className="flex flex-wrap gap-2">
                {accounts?.map((a) => (
                  <button
                    key={a._id}
                    type="button"
                    onClick={() => toggleAccount(a._id)}
                    className={cn(
                      "rounded-full border px-2 py-1 text-xs",
                      selectedAccounts.includes(a._id)
                        ? "border-accent-cyan bg-accent-cyan/15"
                        : "border-border-hairline"
                    )}
                  >
                    {PLAT_LABEL[a.platform] || a.platform}
                  </button>
                ))}
              </div>
            </div>
            <input
              type="datetime-local"
              value={scheduleAt}
              onChange={(e) => setScheduleAt(e.target.value)}
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
            />
            <div className="flex flex-wrap gap-2">
              <Btn
                onClick={() => createPost.mutate({})}
                disabled={!content.trim() || createPost.isPending}
              >
                Save draft
              </Btn>
              <Btn
                variant="ghost"
                onClick={() => createPost.mutate({ submitApproval: true })}
                disabled={!content.trim() || createPost.isPending}
              >
                Submit for approval
              </Btn>
              <Btn
                variant="ghost"
                onClick={() => createPost.mutate({ schedule: true })}
                disabled={!content.trim() || !scheduleAt || createPost.isPending}
              >
                Schedule
              </Btn>
            </div>
          </Panel>
          <Panel className="space-y-3 p-4">
            <h3 className="font-heading text-sm font-semibold">Platform previews</h3>
            {previewPlatforms.length === 0 ? (
              <p className="text-sm text-text-muted">Select accounts to preview</p>
            ) : (
              previewPlatforms.map((p) => (
                <PlatformPreview key={p} platform={p} content={content} />
              ))
            )}
          </Panel>
        </div>
      )}

      {tab === "Inbox" && (
        <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
          <Panel className="max-h-[70vh] overflow-y-auto p-0">
            <div className="flex items-center justify-between border-b border-border-hairline p-3">
              <span className="text-sm font-medium">Comments & DMs</span>
              <Btn variant="ghost" onClick={() => syncInbox.mutate()} disabled={syncInbox.isPending}>
                Sync
              </Btn>
            </div>
            {inboxLoading ? (
              <PanelSkeleton rows={5} />
            ) : !inbox?.length ? (
              <EmptyState title="Inbox empty" description="Sync to pull comments from connected accounts." />
            ) : (
              <ul>
                {inbox.map((item) => (
                  <li key={item._id}>
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedInbox(item);
                        setReplyDraft("");
                      }}
                      className={cn(
                        "w-full border-b border-border-hairline px-4 py-3 text-left",
                        selectedInbox?._id === item._id ? "bg-accent-royal/10" : "hover:bg-navy-deep/40"
                      )}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-medium">{item.authorName}</span>
                        {item.status === "unread" && (
                          <span className="h-2 w-2 rounded-full bg-accent-royal" />
                        )}
                      </div>
                      <p className="mt-0.5 line-clamp-2 text-xs text-text-muted">{item.body}</p>
                      <p className="mt-1 text-[10px] text-text-muted">
                        {item.type} · {PLAT_LABEL[item.platform] || item.platform}
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
          <Panel className="flex min-h-[400px] flex-col p-4">
            {!selectedInbox ? (
              <EmptyState title="Select a message" description="Pick a comment or DM to reply." />
            ) : (
              <>
                <p className="font-medium">{selectedInbox.authorName}</p>
                <p className="mt-2 rounded-card bg-navy-deep/60 p-3 text-sm">{selectedInbox.body}</p>
                <textarea
                  value={replyDraft}
                  onChange={(e) => setReplyDraft(e.target.value)}
                  rows={4}
                  placeholder="Your reply…"
                  className="mt-4 w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
                />
                <div className="mt-2 flex gap-2">
                  <Btn variant="ghost" onClick={() => aiReply.mutate()} disabled={aiReply.isPending}>
                    Reply to this comment
                  </Btn>
                  <Btn
                    onClick={() => sendReply.mutate()}
                    disabled={!replyDraft.trim() || sendReply.isPending}
                  >
                    Send
                  </Btn>
                </div>
              </>
            )}
          </Panel>
        </div>
      )}

      {tab === "Accounts" && (
        <Panel className="p-4">
          <div className="mb-4 flex flex-wrap gap-2">
            <Btn variant="ghost" onClick={() => mockConnect.mutate()} disabled={mockConnect.isPending}>
              Connect demo accounts
            </Btn>
            <a href={`/api/social/accounts/meta/connect?clientId=${clientId}`}>
              <Btn variant="ghost">Connect Meta (IG/FB)</Btn>
            </a>
            <a href={`/api/social/accounts/linkedin/connect?clientId=${clientId}`}>
              <Btn variant="ghost">Connect LinkedIn</Btn>
            </a>
          </div>
          {accountsLoading ? (
            <PanelSkeleton rows={4} />
          ) : !accounts?.length ? (
            <EmptyState title="No accounts" description="Connect Instagram, Facebook, or LinkedIn." />
          ) : (
            <ul className="space-y-2">
              {accounts.map((a) => (
                <li
                  key={a._id}
                  className="flex items-center justify-between rounded-card border border-border-hairline p-3"
                >
                  <div>
                    <p className="font-medium">{a.displayName}</p>
                    <p className="text-xs text-text-muted">
                      {PLAT_LABEL[a.platform]} · {a.status}
                    </p>
                  </div>
                  <span
                    className={cn(
                      "rounded-full px-2 py-0.5 text-[10px]",
                      a.status === "connected" ? "bg-status-green/20 text-status-green" : "bg-navy-deep"
                    )}
                  >
                    {a.status}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      )}
    </div>
  );
}
