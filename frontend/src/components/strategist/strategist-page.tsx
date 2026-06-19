"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { streamChat } from "@/lib/ai";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { ChatMessage, Conversation, Paginated, Strategy } from "@/lib/types";
import { Markdown } from "@/components/ui/markdown";
import { Btn } from "@/components/ui/btn";
import { Panel } from "@/components/ui/panel";
import { EmptyState } from "@/components/ui/empty-state";
import { cn } from "@/lib/cn";

const QUICK_ACTIONS = [
  {
    id: "strategy",
    label: "Generate full strategy",
    description: "30-day plan saved to Strategies",
    kind: "strategy" as const,
  },
  {
    id: "adapt",
    label: "It's not working — change it",
    description: "Plan B from active strategy",
    kind: "adapt" as const,
  },
  {
    id: "content",
    label: "Plan a week of content",
    description: "7-day calendar via AI",
    kind: "content" as const,
  },
  {
    id: "campaign",
    label: "Draft an ad campaign",
    description: "Structured campaign brief",
    kind: "campaign" as const,
  },
  {
    id: "analyze",
    label: "Improve from my data",
    description: "Analyze metrics & insights",
    kind: "analyze" as const,
  },
];

function TypingIndicator() {
  return (
    <div className="flex gap-1 px-4 py-3">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          className="h-2 w-2 rounded-full bg-accent-cyan"
          animate={{ opacity: [0.3, 1, 0.3] }}
          transition={{ duration: 1, repeat: Infinity, delay: i * 0.2 }}
        />
      ))}
    </div>
  );
}

export function StrategistPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [conversationId, setConversationId] = useState<string | null>(() =>
    typeof window !== "undefined"
      ? localStorage.getItem("novaro_conversation_id")
      : null
  );
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [streamBuffer, setStreamBuffer] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  const { data: conversations } = useQuery({
    queryKey: ["conversations"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Conversation>>("/conversations", {
        params: { pageSize: 20 },
      });
      return data.items;
    },
  });

  const loadConversation = useCallback(async (id: string) => {
    try {
      const { data } = await api.get<Conversation>(`/conversations/${id}`);
      setConversationId(id);
      localStorage.setItem("novaro_conversation_id", id);
      setMessages(data.messages);
    } catch (e) {
      toast(getErrorMessage(e));
    }
  }, [toast]);

  useEffect(() => {
    if (conversationId) loadConversation(conversationId);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamBuffer, streaming]);

  const sendStream = async (text: string) => {
    if (!text.trim() || streaming) return;
    const userMsg: ChatMessage = { role: "user", content: text };
    setMessages((m) => [...m, userMsg]);
    setInput("");
    setStreaming(true);
    setStreamBuffer("");

    try {
      await streamChat({
        message: text,
        conversationId,
        clientId,
        onChunk: (chunk) => setStreamBuffer((b) => b + chunk),
        onDone: (id, fullText) => {
          setConversationId(id);
          localStorage.setItem("novaro_conversation_id", id);
          setMessages((m) => [...m, { role: "assistant", content: fullText }]);
          setStreamBuffer("");
          setStreaming(false);
          queryClient.invalidateQueries({ queryKey: ["conversations"] });
        },
        onError: (err) => {
          toast(err);
          setStreaming(false);
          setStreamBuffer("");
        },
      });
    } catch (e) {
      toast(getErrorMessage(e));
      setStreaming(false);
    }
  };

  const appendAssistant = (content: string) => {
    setMessages((m) => [...m, { role: "assistant", content }]);
  };

  const runQuickAction = async (kind: string) => {
    if (!clientId) {
      toast("Select a client first", "info");
      return;
    }
    setStreaming(true);
    try {
      if (kind === "strategy") {
        const { data } = await api.post("/ai/strategy", { clientId });
        appendAssistant(
          `## Strategy v${data.strategy.version}\n\n${data.planMarkdown}`
        );
        toast("Strategy saved", "success");
      } else if (kind === "adapt") {
        const { data: strats } = await api.get<Paginated<Strategy>>(
          "/strategies",
          { params: { clientId, status: "active", pageSize: 1 } }
        );
        const active = strats.items[0];
        if (!active) {
          toast("No active strategy — generate one first");
          return;
        }
        const { data } = await api.post("/ai/strategy/adapt", {
          strategyId: active._id,
        });
        appendAssistant(`## Plan B (v${data.strategy.version})\n\n${data.planMarkdown}`);
        toast("Plan B saved", "success");
      } else if (kind === "content") {
        const { data } = await api.post("/ai/content-week", { clientId });
        appendAssistant(
          `Generated **${data.savedCount}** posts for this week.\n\n` +
            data.week
              .map(
                (d: { day: string; posts: { platform: string; idea: string }[] }) =>
                  `**${d.day}:** ${d.posts.map((p) => `${p.platform}: ${p.idea}`).join("; ")}`
              )
              .join("\n")
        );
        toast(`${data.savedCount} posts added to calendar`, "success");
      } else if (kind === "campaign") {
        const { data } = await api.post("/ai/campaign-brief", {
          clientId,
          goal: `Grow ${client?.name ?? "client"} with Meta + Google in Gujarat market`,
        });
        appendAssistant(
          `## ${data.name}\n\n**Objective:** ${data.objective}\n\n**Audience:** ${data.audience}\n\n**Offer:** ${data.offer}\n\n**Timeline:** ${data.timeline}\n\n**Key KPI:** ${data.keyKpi}\n\n**Ad angles:**\n${data.adAngles.map((a: string) => `- ${a}`).join("\n")}`
        );
      } else if (kind === "analyze") {
        const { data } = await api.post("/ai/analyze", { clientId });
        appendAssistant(
          `${data.summary}\n\n**Actions:**\n${data.actions.map((a: { type: string; text: string }) => `- [${a.type.toUpperCase()}] ${a.text}`).join("\n")}`
        );
        toast("Insights saved", "success");
      }
    } catch (e) {
      toast(getErrorMessage(e));
    } finally {
      setStreaming(false);
    }
  };

  const newChat = () => {
    setConversationId(null);
    localStorage.removeItem("novaro_conversation_id");
    setMessages([]);
  };

  return (
    <div className="flex min-h-[calc(100vh-10rem)] flex-col gap-4 lg:h-[calc(100vh-8rem)] lg:flex-row">
      {/* Conversation list — desktop */}
      <Panel title="History" className="hidden w-52 shrink-0 lg:flex lg:flex-col">
        <Btn variant="ghost" className="mb-3 w-full text-xs" onClick={newChat}>
          + New chat
        </Btn>
        <ul className="max-h-[60vh] space-y-1 overflow-y-auto text-xs">
          {(conversations ?? []).map((c) => (
            <li key={c._id}>
              <button
                type="button"
                onClick={() => loadConversation(c._id)}
                className={cn(
                  "w-full truncate rounded-card px-2 py-1.5 text-left transition-colors",
                  conversationId === c._id
                    ? "bg-accent-royal/20 text-text-primary"
                    : "text-text-muted hover:text-text-secondary"
                )}
              >
                {c.title}
              </button>
            </li>
          ))}
          {!conversations?.length && (
            <li className="text-text-muted">No conversations yet</li>
          )}
        </ul>
      </Panel>

      {/* Chat */}
      <div className="flex min-w-0 flex-1 flex-col glass-card">
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 && !streaming && (
            <EmptyState
              title="Novaro Strategist"
              description={
                client
                  ? `Ask anything about ${client.name}'s marketing — or use Quick Actions →`
                  : "Select a client and start chatting"
              }
            />
          )}
          {messages.map((msg, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className={cn(
                "max-w-[90%] rounded-card-lg px-4 py-3",
                msg.role === "user"
                  ? "ml-auto bg-accent-royal/20 text-text-primary"
                  : "mr-auto border border-border-hairline bg-navy-deep/50"
              )}
            >
              {msg.role === "assistant" ? (
                <Markdown content={msg.content} />
              ) : (
                <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
              )}
            </motion.div>
          ))}
          {streaming && streamBuffer && (
            <div className="mr-auto max-w-[90%] rounded-card-lg border border-border-hairline bg-navy-deep/50 px-4 py-3">
              <Markdown content={streamBuffer} />
            </div>
          )}
          {streaming && !streamBuffer && <TypingIndicator />}
          <div ref={bottomRef} />
        </div>
        <form
          className="border-t border-border-hairline p-4"
          onSubmit={(e) => {
            e.preventDefault();
            sendStream(input);
          }}
        >
          <div className="flex gap-2">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask Novaro Strategist…"
              disabled={streaming}
              data-testid="chat-input"
              aria-label="Chat message"
              className="flex-1 rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2.5 text-sm text-text-primary outline-none focus-visible:border-accent-royal/50 focus-visible:ring-2 focus-visible:ring-accent-cyan"
            />
            <Btn type="submit" disabled={streaming || !input.trim()} data-testid="chat-send">
              Send
            </Btn>
          </div>
        </form>
      </div>

      {/* Quick actions */}
      <div className="w-full shrink-0 lg:w-64">
        <Panel title="Quick Actions" subtitle="Runs via backend AI">
          <ul className="space-y-2">
            {QUICK_ACTIONS.map((action) => (
              <li key={action.id}>
                <button
                  type="button"
                  disabled={streaming}
                  onClick={() => runQuickAction(action.kind)}
                  className="w-full rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2.5 text-left transition-colors hover:border-accent-royal/40 disabled:opacity-50"
                >
                  <p className="text-sm font-medium text-text-primary">
                    {action.label}
                  </p>
                  <p className="mt-0.5 text-[11px] text-text-muted">
                    {action.description}
                  </p>
                </button>
              </li>
            ))}
          </ul>
        </Panel>
      </div>
    </div>
  );
}
