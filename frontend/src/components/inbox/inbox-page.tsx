"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { usePermissions } from "@/hooks/use-permissions";
import type {
  AudienceSegment,
  DraftReplyResponse,
  Message,
  MessageThread,
  Paginated,
  WhatsAppTemplate,
  WriteBroadcastResponse,
} from "@/lib/types";
import { EngagePageShell } from "@/components/engage/engage-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { useConfirm, Modal } from "@/components/ui/modal";
import { cn } from "@/lib/cn";

type ChannelFilter = "all" | "whatsapp" | "sms";

function channelBadge(channel: string) {
  return channel === "whatsapp" ? "WA" : "SMS";
}

export function InboxPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { canWrite } = usePermissions();
  const bottomRef = useRef<HTMLDivElement>(null);

  const [filter, setFilter] = useState<ChannelFilter>("all");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<{ contactId: string; channel: string } | null>(null);
  const [draft, setDraft] = useState("");
  const [aiDrafted, setAiDrafted] = useState(false);
  const [showBroadcast, setShowBroadcast] = useState(false);
  const [broadcastBody, setBroadcastBody] = useState("");
  const [broadcastChannel, setBroadcastChannel] = useState<"whatsapp" | "sms">("whatsapp");
  const [broadcastSegmentId, setBroadcastSegmentId] = useState("");
  const [broadcastOffer, setBroadcastOffer] = useState("");
  const debouncedSearch = useDebouncedValue(search, 300);

  const channelParam = filter === "all" ? undefined : filter;
  const threadsKey = ["message-threads", clientId, filter] as const;
  const messagesKey = ["messages", clientId, selected?.contactId, selected?.channel] as const;

  const {
    data: threads,
    isLoading: threadsLoading,
    isError: threadsError,
    refetch: refetchThreads,
  } = useQuery({
    queryKey: threadsKey,
    queryFn: async () => {
      const { data } = await api.get<MessageThread[]>("/messages/threads", {
        params: { clientId, ...(channelParam ? { channel: channelParam } : {}) },
      });
      return data;
    },
    enabled: !!clientId,
    refetchInterval: 20_000,
  });

  const filteredThreads = useMemo(() => {
    if (!threads) return [];
    if (!debouncedSearch) return threads;
    const q = debouncedSearch.toLowerCase();
    return threads.filter(
      (t) =>
        t.contactName.toLowerCase().includes(q) ||
        t.lastBody.toLowerCase().includes(q) ||
        t.phone.includes(q)
    );
  }, [threads, debouncedSearch]);

  const {
    data: messages,
    isLoading: messagesLoading,
    isError: messagesError,
    refetch: refetchMessages,
  } = useQuery({
    queryKey: messagesKey,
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
    refetchInterval: selected ? 15_000 : false,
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
    onMutate: async (body) => {
      await queryClient.cancelQueries({ queryKey: messagesKey });
      const previous = queryClient.getQueryData<Message[]>(messagesKey);
      const optimistic: Message = {
        _id: `opt_${Date.now()}`,
        clientId: clientId!,
        contactId: selected!.contactId,
        channel: selected!.channel as Message["channel"],
        direction: "outbound",
        body,
        status: "sending",
        createdAt: new Date().toISOString(),
      };
      if (previous) {
        queryClient.setQueryData<Message[]>(messagesKey, [...previous, optimistic]);
      }
      return { previous };
    },
    onSuccess: () => {
      setDraft("");
      setAiDrafted(false);
      queryClient.invalidateQueries({ queryKey: messagesKey });
      queryClient.invalidateQueries({ queryKey: threadsKey });
      toast("Message sent", "success");
    },
    onError: (e, _v, ctx) => {
      if (ctx?.previous) queryClient.setQueryData(messagesKey, ctx.previous);
      toast(getErrorMessage(e), "error");
    },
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
      setAiDrafted(true);
      toast("AI draft ready — review before sending", "success");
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

  const handleSend = useCallback(async () => {
    if (!draft.trim() || !selected) return;
    const ok = await confirm({
      title: aiDrafted ? "Send AI-drafted reply?" : "Send message?",
      message: aiDrafted
        ? "Review the AI suggestion before sending. This will go to the contact immediately."
        : "This message will be sent immediately.",
      confirmLabel: "Send",
    });
    if (ok) sendMutation.mutate(draft.trim());
  }, [draft, selected, sendMutation, confirm, aiDrafted]);

  const handleBroadcast = async () => {
    const seg = segments?.find((s) => s._id === broadcastSegmentId);
    const ok = await confirm({
      title: "Send broadcast?",
      message: `Send to segment "${seg?.name ?? "selected"}" via ${broadcastChannel.toUpperCase()}. Only consented contacts receive messages.`,
      confirmLabel: "Send broadcast",
      variant: "danger",
    });
    if (ok) broadcastMutation.mutate();
  };

  return (
    <EngagePageShell
      testId="inbox-page"
      title="Unified inbox"
      subtitle="WhatsApp, SMS, and social threads — AI drafts require approval before send"
      action={
        canWrite ? (
          <Btn variant="ghost" size="sm" data-testid="inbox-broadcast-btn" onClick={() => setShowBroadcast(true)}>
            Broadcast
          </Btn>
        ) : undefined
      }
      toolbar={
        <ListToolbar
          search={search}
          onSearchChange={setSearch}
          searchPlaceholder="Search conversations…"
          testId="inbox-search"
          filters={[
            {
              id: "channel",
              label: "Channel",
              value: filter,
              onChange: (v) => setFilter(v as ChannelFilter),
              options: [
                { value: "all", label: "All channels" },
                { value: "whatsapp", label: "WhatsApp" },
                { value: "sms", label: "SMS" },
              ],
            },
          ]}
        />
      }
    >
      <div className="grid gap-4 lg:grid-cols-[320px_1fr]" data-testid="inbox-layout">
        <Panel className="max-h-[70vh] overflow-y-auto p-0">
          {threadsLoading ? (
            <PanelSkeleton rows={6} />
          ) : threadsError ? (
            <QueryError onRetry={() => refetchThreads()} />
          ) : !filteredThreads.length ? (
            <ModuleEmptyState
              preset="inbox-empty"
              action={
                <Link href="/settings">
                  <Btn variant="primary">Connect messaging</Btn>
                </Link>
              }
            />
          ) : (
            <ul data-testid="inbox-thread-list">
              {filteredThreads.map((t) => {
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
                            <Badge variant="accent" size="sm">
                              {t.unread}
                            </Badge>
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

        <Panel className="flex min-h-[70vh] flex-col" data-testid="inbox-conversation">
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
                  {activeThread && activeThread.unread > 0 && (
                    <Badge variant="warning" size="sm" className="ml-2">
                      {activeThread.unread} unread
                    </Badge>
                  )}
                </p>
              </div>

              <div className="flex-1 space-y-3 overflow-y-auto py-4">
                {messagesLoading ? (
                  <PanelSkeleton rows={4} />
                ) : messagesError ? (
                  <QueryError onRetry={() => refetchMessages()} />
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
                {aiDrafted && (
                  <p className="type-caption text-status-amber">AI draft — review and approve before sending</p>
                )}
                <textarea
                  value={draft}
                  onChange={(e) => {
                    setDraft(e.target.value);
                    setAiDrafted(false);
                  }}
                  rows={3}
                  placeholder="Type a reply…"
                  data-testid="inbox-compose"
                  className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) handleSend();
                  }}
                />
                {aiDrafted && draft.trim() && (
                  <AiFeedbackBar
                    content={draft}
                    feature="social"
                    clientId={clientId}
                    prompt="Draft reply"
                  />
                )}
                <div className="flex flex-wrap gap-2">
                  <Btn
                    variant="ghost"
                    data-testid="inbox-ai-draft-btn"
                    onClick={() => draftReplyMutation.mutate()}
                    disabled={draftReplyMutation.isPending}
                  >
                    {draftReplyMutation.isPending ? "Drafting…" : "✨ Draft reply"}
                  </Btn>
                  <Btn
                    data-testid="inbox-send-btn"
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

      <Modal
        open={showBroadcast}
        onClose={() => setShowBroadcast(false)}
        title="Broadcast (DPDP consent required)"
        size="lg"
        footer={
          <div className="flex justify-end gap-2">
            <Btn variant="ghost" onClick={() => setShowBroadcast(false)}>Cancel</Btn>
            <Btn
              data-testid="inbox-broadcast-send-btn"
              onClick={handleBroadcast}
              disabled={
                !broadcastSegmentId || !broadcastBody.trim() || broadcastMutation.isPending
              }
            >
              {broadcastMutation.isPending ? "Sending…" : "Send broadcast"}
            </Btn>
          </div>
        }
      >
        <div className="space-y-3">
          <p className="type-caption text-text-muted">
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
          {broadcastBody.trim() && (
            <AiFeedbackBar
              content={broadcastBody}
              feature="social"
              prompt={broadcastOffer}
              clientId={clientId}
            />
          )}
          {waTemplates?.length ? (
            <p className="text-xs text-text-muted">
              Approved WA templates: {waTemplates.map((t) => t.name).join(", ")}
            </p>
          ) : null}
        </div>
      </Modal>
    </EngagePageShell>
  );
}
