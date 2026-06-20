"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { streamChat } from "@/lib/ai";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { AITrace, ChatMessage, Conversation, Paginated, Strategy } from "@/lib/types";
import { Markdown } from "@/components/ui/markdown";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { AiModelBadge } from "@/components/ai/ai-model-badge";
import { AiPageShell } from "@/components/ai/ai-page-shell";
import { Btn } from "@/components/ui/btn";
import { Panel } from "@/components/ui/panel";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { cn } from "@/lib/cn";

const CHAT_TRACE: AITrace = {
  mode: "claude-only",
  finalProvider: "Claude",
  finalModel: "Strategist chat",
};

const DRAFT_FINALIZE_TRACE: AITrace = {
  mode: "draft+finalize",
  draftProvider: "Groq",
  finalProvider: "Claude",
};

const SUGGESTED_PROMPTS = [
  "What should we focus on this week?",
  "How can we improve ROAS on Meta?",
  "Draft a 30-day growth plan for Gujarat market",
  "What content should we post next?",
  "Summarize last month's performance",
];

const QUICK_ACTIONS = [
  { id: "strategy", label: "Generate full strategy", description: "30-day plan saved to Strategies", kind: "strategy" as const },
  { id: "adapt", label: "It's not working — change it", description: "Plan B from active strategy", kind: "adapt" as const },
  { id: "content", label: "Plan a week of content", description: "7-day calendar via AI", kind: "content" as const },
  { id: "campaign", label: "Draft an ad campaign", description: "Structured campaign brief", kind: "campaign" as const },
  { id: "analyze", label: "Improve from my data", description: "Analyze metrics & insights", kind: "analyze" as const },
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

function HistoryList({
  conversations,
  conversationId,
  onSelect,
  onNew,
}: {
  conversations: Conversation[] | undefined;
  conversationId: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
}) {
  return (
    <>
      <Btn variant="ghost" className="mb-3 w-full text-xs" onClick={onNew} data-testid="strategist-new-chat">
        + New chat
      </Btn>
      <ul className="max-h-[50vh] space-y-1 overflow-y-auto text-xs lg:max-h-[60vh]">
        {(conversations ?? []).map((c) => (
          <li key={c._id}>
            <button
              type="button"
              onClick={() => onSelect(c._id)}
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
        {!conversations?.length && <li className="text-text-muted">No conversations yet</li>}
      </ul>
    </>
  );
}

export function StrategistPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [conversationId, setConversationId] = useState<string | null>(() =>
    typeof window !== "undefined" ? localStorage.getItem("novaro_conversation_id") : null
  );
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [streamBuffer, setStreamBuffer] = useState("");
  const [showMobileHistory, setShowMobileHistory] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  const conversationsQ = useQuery({
    queryKey: ["conversations"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Conversation>>("/conversations", {
        params: { pageSize: 20 },
      });
      return data.items;
    },
  });

  const loadConversation = useCallback(
    async (id: string) => {
      try {
        const { data } = await api.get<Conversation>(`/conversations/${id}`);
        setConversationId(id);
        localStorage.setItem("novaro_conversation_id", id);
        setMessages(
          data.messages.map((m) =>
            m.role === "assistant" && !m.aiTrace
              ? { ...m, aiTrace: CHAT_TRACE }
              : m
          )
        );
        setShowMobileHistory(false);
      } catch (e) {
        toast(getErrorMessage(e));
      }
    },
    [toast]
  );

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
        onDone: (id, fullText, contextUsed) => {
          setConversationId(id);
          localStorage.setItem("novaro_conversation_id", id);
          setMessages((m) => [
            ...m,
            {
              role: "assistant",
              content: fullText,
              contextUsed: contextUsed ?? null,
              aiTrace: CHAT_TRACE,
            },
          ]);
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

  const appendAssistant = (content: string, trace?: AITrace, contextUsed?: ChatMessage["contextUsed"]) => {
    setMessages((m) => [
      ...m,
      { role: "assistant", content, aiTrace: trace ?? DRAFT_FINALIZE_TRACE, contextUsed },
    ]);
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
        appendAssistant(`## Strategy v${data.strategy.version}\n\n${data.planMarkdown}`, {
          mode: "claude-only",
          finalProvider: "Claude",
        });
        toast("Strategy saved", "success");
      } else if (kind === "adapt") {
        const { data: strats } = await api.get<Paginated<Strategy>>("/strategies", {
          params: { clientId, status: "active", pageSize: 1 },
        });
        const active = strats.items[0];
        if (!active) {
          toast("No active strategy — generate one first");
          return;
        }
        const { data } = await api.post("/ai/strategy/adapt", { strategyId: active._id });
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
              .join("\n"),
          DRAFT_FINALIZE_TRACE
        );
        toast(`${data.savedCount} posts added — open Content planner`, "success");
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
    setShowMobileHistory(false);
  };

  return (
    <AiPageShell
      testId="strategist-page"
      title="Strategist"
      subtitle="Streaming AI chat with client context, history, and quick actions"
      toolbar={
        <Btn variant="ghost" className="lg:hidden" onClick={() => setShowMobileHistory((v) => !v)}>
          {showMobileHistory ? "Hide history" : "History"}
        </Btn>
      }
    >
      <div className="flex min-h-[calc(100vh-12rem)] flex-col gap-4 lg:h-[calc(100vh-10rem)] lg:flex-row">
        <Panel title="History" className="hidden w-52 shrink-0 lg:flex lg:flex-col">
          {conversationsQ.isError ? (
            <QueryError onRetry={() => conversationsQ.refetch()} />
          ) : (
            <HistoryList
              conversations={conversationsQ.data}
              conversationId={conversationId}
              onSelect={loadConversation}
              onNew={newChat}
            />
          )}
        </Panel>

        {showMobileHistory && (
          <Panel title="History" className="lg:hidden">
            <HistoryList
              conversations={conversationsQ.data}
              conversationId={conversationId}
              onSelect={loadConversation}
              onNew={newChat}
            />
          </Panel>
        )}

        <div className="flex min-w-0 flex-1 flex-col glass-card">
          {messages.length === 0 && !streaming && (
            <div className="border-b border-border-hairline p-3">
              <p className="type-caption text-text-muted mb-2">Suggested prompts</p>
              <div className="flex flex-wrap gap-2">
                {SUGGESTED_PROMPTS.map((p) => (
                  <button
                    key={p}
                    type="button"
                    data-testid="strategist-suggested-prompt"
                    onClick={() => sendStream(p)}
                    className="rounded-full border border-border-hairline px-3 py-1 type-caption hover:border-accent-cyan/50"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="flex-1 overflow-y-auto p-4 space-y-4" data-testid="strategist-messages">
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
                  <>
                    <AiModelBadge trace={msg.aiTrace} className="mb-2" />
                    <Markdown content={msg.content} />
                    <ContextUsedExpander contextUsed={msg.contextUsed} />
                    <div className="mt-2 flex gap-2">
                      <Btn
                        variant="ghost"
                        className="text-xs"
                        onClick={() => {
                          navigator.clipboard.writeText(msg.content);
                          toast("Copied", "success");
                        }}
                      >
                        Copy
                      </Btn>
                    </div>
                  </>
                ) : (
                  <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                )}
              </motion.div>
            ))}
            {streaming && streamBuffer && (
              <div className="mr-auto max-w-[90%] rounded-card-lg border border-border-hairline bg-navy-deep/50 px-4 py-3">
                <AiModelBadge trace={CHAT_TRACE} className="mb-2" />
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

        <div className="w-full shrink-0 lg:w-64">
          <Panel title="Quick Actions" subtitle="Premium AI workflows">
            <ul className="space-y-2">
              {QUICK_ACTIONS.map((action) => (
                <li key={action.id}>
                  <button
                    type="button"
                    disabled={streaming}
                    data-testid={`strategist-action-${action.id}`}
                    onClick={() => runQuickAction(action.kind)}
                    className="w-full rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2.5 text-left transition-colors hover:border-accent-royal/40 disabled:opacity-50"
                  >
                    <p className="text-sm font-medium text-text-primary">{action.label}</p>
                    <p className="mt-0.5 text-[11px] text-text-muted">{action.description}</p>
                  </button>
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      </div>
    </AiPageShell>
  );
}
