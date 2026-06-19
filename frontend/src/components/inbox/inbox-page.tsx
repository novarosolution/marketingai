"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  AudienceSegment,
  DraftReplyResponse,
  Message,
  MessageThread,
  Paginated,
  WhatsAppTemplate,
  WriteBroadcastResponse,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

type ChannelFilter = "all" | "whatsapp" | "sms";

function channelBadge(channel: string) {
  return channel === "whatsapp" ? "WA" : "SMS";
}

export function InboxPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const bottomRef = useRef<HTMLDivElement>(null);

  const [filter, setFilter] = useState<ChannelFilter>("all");
  const [selected, setSelected] = useState<{ contactId: string; channel: string } | null>(null);
  const [draft, setDraft] = useState("");
  const [showBroadcast, setShowBroadcast] = useState(false);
  const [broadcastBody, setBroadcastBody] = useState("");
  const [broadcastChannel, setBroadcastChannel] = useState<"whatsapp" | "sms">("whatsapp");
  const [broadcastSegmentId, setBroadcastSegmentId] = useState("");
  const [broadcastOffer, setBroadcastOffer] = useState("");

  const channelParam = filter === "all" ? undefined : filter;

  const { data: threads, isLoading: threadsLoading } = useQuery({
    queryKey: ["message-threads", clientId, filter],
    queryFn: async () => {
      const { data } = await api.get<MessageThread[]>("/messages/threads", {
        params: { clientId, ...(channelParam ? { channel: channelParam } : {}) },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const { data: messages, isLoading: messagesLoading } = useQuery({
    queryKey: ["messages", clientId, selected?.contactId, selected?.channel],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Message>>("/messages", {
        params: {
          clientId,
          contactId: selected!.contactId,
          channel: selected!.channel,
          pageSize: 100,
        },
      });
      return data.items;
    },
    enabled: !!clientId && !!selected,
  });

  const { data: segments } = useQuery({
    queryKey: ["segments", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AudienceSegment>>("/segments", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId && showBroadcast,
  });

  const { data: waTemplates } = useQuery({
    queryKey: ["wa-templates", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<WhatsAppTemplate>>("/messages/templates", {
        params: { clientId },
      });
      return data.items;
    },
    enabled: !!clientId && showBroadcast,
  });

  const markRead = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ updated: number }>(
        `/messages/threads/${selected!.contactId}/read`,
        null,
        { params: { clientId, channel: selected!.channel } }
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["message-threads", clientId] });
    },
  });

  useEffect(() => {
    if (selected && messages?.length) {
      markRead.mutate();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected?.contactId, selected?.channel, messages?.length]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages?.length]);

  const sendMutation = useMutation({
    mutationFn: async (body: string) => {
      const { data } = await api.post<Message>("/messages/send", {
        contactId: selected!.contactId,
        channel: selected!.channel,
        body,
      }, { params: { clientId } });
      return data;
    },
    onSuccess: () => {
      setDraft("");
      queryClient.invalidateQueries({ queryKey: ["messages", clientId] });
      queryClient.invalidateQueries({ queryKey: ["message-threads", clientId] });
      toast("Message sent", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const draftReplyMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<DraftReplyResponse>("/ai/messaging/draft-reply", {
        clientId,
        contactId: selected!.contactId,
        channel: selected!.channel,
      });
      return data;
    },
    onSuccess: (data) => {
      setDraft(data.reply);
      toast("AI draft ready", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const writeBroadcastMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<WriteBroadcastResponse>("/ai/messaging/write-broadcast", {
        clientId,
        offer: broadcastOffer,
        channel: broadcastChannel,
      });
      return data;
    },
    onSuccess: (data) => {
      setBroadcastBody(data.body);
      toast("Broadcast copy generated", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const broadcastMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ sent: number; skipped: number; errors: string[] }>(
        "/messages/broadcast",
        {
          clientId,
          segmentId: broadcastSegmentId,
          channel: broadcastChannel,
          body: broadcastBody,
        }
      );
      return data;
    },
    onSuccess: (data) => {
      toast(`Broadcast sent to ${data.sent} contacts (${data.skipped} skipped)`, "success");
      setShowBroadcast(false);
      queryClient.invalidateQueries({ queryKey: ["message-threads", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const activeThread = useMemo(
    () => threads?.find((t) => t.contactId === selected?.contactId && t.channel === selected?.channel),
    [threads, selected]
  );

  const handleSend = useCallback(() => {
    if (!draft.trim() || !selected) return;
    sendMutation.mutate(draft.trim());
  }, [draft, selected, sendMutation]);

  if (!clientId) {
    return <EmptyState title="Select a client" description="Choose a client to view the inbox." />;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2">
          {(["all", "whatsapp", "sms"] as ChannelFilter[]).map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFilter(f)}
              className={cn(
                "rounded-card px-3 py-1.5 text-sm capitalize",
                filter === f
                  ? "bg-accent-royal/20 text-text-primary border border-accent-royal/40"
                  : "text-text-secondary hover:text-text-primary"
              )}
            >
              {f === "all" ? "All channels" : f}
            </button>
          ))}
        </div>
        <Btn variant="ghost" onClick={() => setShowBroadcast(true)}>
          Broadcast to segment
        </Btn>
      </div>

      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Panel className="max-h-[70vh] overflow-y-auto p-0">
          {threadsLoading ? (
            <PanelSkeleton rows={6} />
          ) : !threads?.length ? (
            <EmptyState title="No conversations" description="Inbound WhatsApp and SMS will appear here." />
          ) : (
            <ul>
              {threads.map((t) => {
                const active =
                  selected?.contactId === t.contactId && selected?.channel === t.channel;
                return (
                  <li key={`${t.contactId}-${t.channel}`}>
                    <button
                      type="button"
                      onClick={() => setSelected({ contactId: t.contactId, channel: t.channel })}
                      className={cn(
                        "flex w-full gap-3 border-b border-border-hairline px-4 py-3 text-left transition-colors",
                        active ? "bg-accent-royal/10" : "hover:bg-navy-deep/40"
                      )}
                    >
                      <span
                        className={cn(
                          "mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-[10px] font-bold",
                          t.channel === "whatsapp"
                            ? "bg-green-500/20 text-green-400"
                            : "bg-accent-cyan/20 text-accent-cyan"
                        )}
                      >
                        {channelBadge(t.channel)}
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-2">
                          <p className="truncate font-medium text-text-primary">{t.contactName}</p>
                          {t.unread > 0 && (
                            <span className="rounded-full bg-accent-royal px-1.5 py-0.5 text-[10px] text-white">
                              {t.unread}
                            </span>
                          )}
                        </div>
                        <p className="truncate text-xs text-text-muted">{t.lastBody}</p>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </Panel>

        <Panel className="flex min-h-[70vh] flex-col">
          {!selected ? (
            <EmptyState
              title="Select a conversation"
              description="Pick a thread to view messages and reply."
            />
          ) : (
            <>
              <div className="border-b border-border-hairline pb-3">
                <p className="font-heading font-medium text-text-primary">
                  {activeThread?.contactName ?? "Contact"}
                </p>
                <p className="text-xs text-text-muted">
                  {channelBadge(selected.channel)} · {activeThread?.phone}
                </p>
              </div>

              <div className="flex-1 space-y-3 overflow-y-auto py-4">
                {messagesLoading ? (
                  <PanelSkeleton rows={4} />
                ) : (
                  messages?.map((m) => (
                    <div
                      key={m._id}
                      className={cn(
                        "max-w-[85%] rounded-card px-3 py-2 text-sm",
                        m.direction === "outbound"
                          ? "ml-auto bg-accent-royal/25 text-text-primary"
                          : "bg-navy-deep/60 text-text-secondary"
                      )}
                    >
                      <p className="whitespace-pre-wrap">{m.body}</p>
                      <p className="mt-1 text-[10px] text-text-muted">
                        {new Date(m.createdAt).toLocaleString("en-IN", {
                          hour: "2-digit",
                          minute: "2-digit",
                          day: "numeric",
                          month: "short",
                        })}
                        {m.status !== "sent" && m.status !== "received" ? ` · ${m.status}` : ""}
                      </p>
                    </div>
                  ))
                )}
                <div ref={bottomRef} />
              </div>

              <div className="border-t border-border-hairline pt-3 space-y-2">
                <textarea
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  rows={3}
                  placeholder="Type a reply…"
                  className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) handleSend();
                  }}
                />
                <div className="flex flex-wrap gap-2">
                  <Btn
                    variant="ghost"
                    onClick={() => draftReplyMutation.mutate()}
                    disabled={draftReplyMutation.isPending}
                  >
                    {draftReplyMutation.isPending ? "Drafting…" : "Draft a reply"}
                  </Btn>
                  <Btn
                    onClick={handleSend}
                    disabled={!draft.trim() || sendMutation.isPending}
                  >
                    {sendMutation.isPending ? "Sending…" : "Send"}
                  </Btn>
                </div>
              </div>
            </>
          )}
        </Panel>
      </div>

      {showBroadcast && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <Panel className="w-full max-w-lg space-y-4">
            <h2 className="font-heading text-lg font-semibold">Broadcast (DPDP consent required)</h2>
            <p className="text-xs text-text-muted">
              Only contacts with marketing + channel consent receive messages.
            </p>
            <select
              value={broadcastChannel}
              onChange={(e) => setBroadcastChannel(e.target.value as "whatsapp" | "sms")}
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
            >
              <option value="whatsapp">WhatsApp</option>
              <option value="sms">SMS</option>
            </select>
            <select
              value={broadcastSegmentId}
              onChange={(e) => setBroadcastSegmentId(e.target.value)}
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
            >
              <option value="">Select segment…</option>
              {segments?.map((s) => (
                <option key={s._id} value={s._id}>
                  {s.name}
                </option>
              ))}
            </select>
            <input
              value={broadcastOffer}
              onChange={(e) => setBroadcastOffer(e.target.value)}
              placeholder="Offer for AI (e.g. 20% off Meta ads audit)"
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
            />
            <Btn
              variant="ghost"
              onClick={() => writeBroadcastMutation.mutate()}
              disabled={!broadcastOffer.trim() || writeBroadcastMutation.isPending}
            >
              Write a broadcast for offer
            </Btn>
            <textarea
              value={broadcastBody}
              onChange={(e) => setBroadcastBody(e.target.value)}
              rows={4}
              placeholder="Broadcast message — use {{name}} for personalization"
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
            />
            {waTemplates?.length ? (
              <p className="text-xs text-text-muted">
                Approved WA templates: {waTemplates.map((t) => t.name).join(", ")}
              </p>
            ) : null}
            <div className="flex justify-end gap-2">
              <Btn variant="ghost" onClick={() => setShowBroadcast(false)}>
                Cancel
              </Btn>
              <Btn
                onClick={() => broadcastMutation.mutate()}
                disabled={
                  !broadcastSegmentId || !broadcastBody.trim() || broadcastMutation.isPending
                }
              >
                {broadcastMutation.isPending ? "Sending…" : "Send broadcast"}
              </Btn>
            </div>
          </Panel>
        </div>
      )}
    </div>
  );
}
