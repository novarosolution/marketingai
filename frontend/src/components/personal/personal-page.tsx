"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { streamChat } from "@/lib/ai";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { AITrace, ChatMessage, Conversation, MemoryRecallItem, Paginated } from "@/lib/types";
import { AiAnswerBody } from "@/components/ai/ai-answer-body";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { MemoryUsedExpander } from "@/components/ai/memory-used-expander";
import { AiModelBadge } from "@/components/ai/ai-model-badge";
import { AiToolsUsed } from "@/components/ai/ai-tools-used";
import { AiPageShell } from "@/components/ai/ai-page-shell";
import { BrainSources } from "@/components/strategist/brain-sources";
import { ChatComposer } from "@/components/chat/chat-composer";
import { ChatMessageShell, ChatStreamingShell } from "@/components/chat/chat-message-shell";
import { ChatTypingIndicator } from "@/components/chat/chat-typing-indicator";
import { useChatAttachments } from "@/hooks/use-chat-attachments";
import { Btn } from "@/components/ui/btn";
import { Panel } from "@/components/ui/panel";
import { Modal } from "@/components/ui/modal";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { QueryError } from "@/components/ui/query-error";
import { cn } from "@/lib/cn";

const STORAGE_KEY = "novaro_personal_conversation_id";

const SUGGESTED = [
  "What do you know?",
  "How do I teach you?",
  "What have you learned about marketing?",
];

function NovaroOnlyBanner() {
  return (
    <div
      className="rounded-card border border-status-green/20 bg-status-green/5 px-3 py-1.5 type-caption text-text-muted"
      data-testid="novaro-only-banner"
    >
      <span className="font-medium text-status-green">Brain only</span> — teach me or opt in to full AI when needed.
    </div>
  );
}

export function PersonalPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const qc = useQueryClient();

  const [conversationId, setConversationId] = useState<string | null>(() =>
    typeof window !== "undefined" ? localStorage.getItem(STORAGE_KEY) : null
  );
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [streamBuffer, setStreamBuffer] = useState("");
  const [streamTrace, setStreamTrace] = useState<AITrace | null>(null);
  const [streamMemories, setStreamMemories] = useState<MemoryRecallItem[]>([]);
  const [streamStatus, setStreamStatus] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [showSidebar, setShowSidebar] = useState(true);
  const [recording, setRecording] = useState(false);

  const [teachOpen, setTeachOpen] = useState(false);
  const [teachQuestion, setTeachQuestion] = useState("");
  const [teachAnswer, setTeachAnswer] = useState("");

  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const recordingRef = useRef<MediaRecorder | null>(null);

  const {
    items: attachmentItems,
    assetIds: attachmentIds,
    addFiles,
    remove: removeAttachment,
    clear: clearAttachments,
  } = useChatAttachments(clientId);

  const settingsQ = useQuery({
    queryKey: ["personal-settings"],
    queryFn: async () => {
      const { data } = await api.get<{
        localComposeEnabled: boolean;
        localComposeConfigured: boolean;
        localComposeModel: string;
      }>("/ai/personal/settings");
      return data;
    },
  });

  const conversationsQ = useQuery({
    queryKey: ["conversations", "personal", search],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Conversation>>("/conversations", {
        params: { pageSize: 40, kind: "personal", search: search || undefined },
      });
      return data.items;
    },
  });

  const loadConversation = useCallback(async (id: string) => {
    const { data } = await api.get<Conversation>(`/conversations/${id}`);
    setConversationId(id);
    localStorage.setItem(STORAGE_KEY, id);
    setMessages(data.messages);
  }, []);

  useEffect(() => {
    if (conversationId) loadConversation(conversationId).catch((e) => toast(getErrorMessage(e)));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamBuffer, streaming]);

  const stopStream = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setStreaming(false);
    setStreamStatus(null);
  };

  const sendMessage = async (
    text: string,
    opts?: { optInFullAi?: boolean; regenerate?: boolean; messageIndex?: number }
  ) => {
    const body = text.trim() || (attachmentIds.length ? "Please review the attached file(s)." : "");
    if ((!body && attachmentIds.length === 0) || streaming) return;

    if (!opts?.regenerate) {
      setMessages((m) => [...m, { role: "user", content: body }]);
    }
    setInput("");
    setStreaming(true);
    setStreamBuffer("");
    setStreamTrace(null);
    setStreamMemories([]);
    setStreamStatus(null);
    abortRef.current = new AbortController();

    try {
      await streamChat({
        message: body,
        conversationId,
        clientId,
        attachmentIds,
        mode: "novaro-only",
        optInFullAi: opts?.optInFullAi,
        regenerate: opts?.regenerate,
        messageIndex: opts?.messageIndex,
        signal: abortRef.current.signal,
        onChunk: (chunk) => setStreamBuffer((b) => b + chunk),
        onTrace: setStreamTrace,
        onMemories: setStreamMemories,
        onStatus: setStreamStatus,
        onSaved: (id) => {
          setConversationId(id);
          localStorage.setItem(STORAGE_KEY, id);
          qc.invalidateQueries({ queryKey: ["conversations"] });
        },
        onDone: (id, fullText, contextUsed, aiTrace, toolsUsed, _proposed, memoriesUsed) => {
          setConversationId(id);
          localStorage.setItem(STORAGE_KEY, id);
          setMessages((m) => {
            const base = opts?.regenerate ? m.slice(0, opts.messageIndex ?? m.length) : m;
            return [
              ...base,
              {
                role: "assistant",
                content: fullText,
                contextUsed: contextUsed ?? null,
                memoriesUsed: memoriesUsed ?? [],
                aiTrace: aiTrace ?? undefined,
                toolsUsed: toolsUsed ?? [],
              },
            ];
          });
          setStreamBuffer("");
          setStreamTrace(null);
          setStreamMemories([]);
          setStreamStatus(null);
          setStreaming(false);
          clearAttachments();
          qc.invalidateQueries({ queryKey: ["conversations"] });
        },
        onError: (err) => {
          toast(err, "error");
          setStreaming(false);
          setStreamBuffer("");
        },
      });
    } catch (e) {
      toast(getErrorMessage(e), "error");
      setStreaming(false);
    }
  };

  const teachMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ entryId: string; message: string }>("/ai/personal/teach", {
        question: teachQuestion,
        answer: teachAnswer,
        clientId,
        conversationId,
      });
      return data;
    },
    onSuccess: (data) => {
      toast(data.message, "success");
      setTeachOpen(false);
      setTeachAnswer("");
      sendMessage(teachQuestion);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const openTeach = (question: string) => {
    setTeachQuestion(question);
    setTeachAnswer("");
    setTeachOpen(true);
  };

  const newChat = () => {
    setConversationId(null);
    localStorage.removeItem(STORAGE_KEY);
    setMessages([]);
    clearAttachments();
  };

  const startVoice = async () => {
    if (!clientId) {
      toast("Select a client for voice input", "info");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        const blob = new Blob(chunks, { type: "audio/webm" });
        const form = new FormData();
        form.append("file", blob, "voice.webm");
        const { data } = await api.post<{ text: string }>(
          `/ai/transcribe?clientId=${clientId}`,
          form,
          { headers: { "Content-Type": "multipart/form-data" } }
        );
        setInput((v) => (v ? `${v} ${data.text}` : data.text));
      };
      rec.start();
      recordingRef.current = rec;
      setRecording(true);
    } catch {
      toast("Microphone access denied", "error");
    }
  };

  const stopVoice = () => {
    recordingRef.current?.stop();
    recordingRef.current = null;
    setRecording(false);
  };

  const handleAddFiles = (files: File[]) => {
    if (!clientId) {
      toast("Select a client first", "info");
      return;
    }
    void addFiles(files);
  };

  const renderUnknownActions = (userQuestion: string) => (
    <div className="mt-3 flex flex-wrap gap-2" data-testid="unknown-actions">
      <Btn
        variant="primary"
        className="text-xs"
        data-testid="teach-me-btn"
        onClick={() => openTeach(userQuestion)}
      >
        Teach me the answer
      </Btn>
      <Btn
        variant="ghost"
        className="text-xs border border-border-hairline"
        data-testid="research-opt-in-btn"
        onClick={() => sendMessage(userQuestion, { optInFullAi: true })}
      >
        Research with full AI
      </Btn>
    </div>
  );

  return (
    <AiPageShell
      testId="personal-page"
      title="Personal"
      subtitle="Private Brain chat"
      requireClient={false}
      toolbar={
        <div className="flex flex-wrap items-center gap-2">
          {settingsQ.data?.localComposeEnabled ? (
            <span className="rounded-full bg-accent-royal/15 px-2 py-0.5 text-[10px] text-accent-cyan">
              Local compose · {settingsQ.data.localComposeModel}
            </span>
          ) : settingsQ.data?.localComposeConfigured ? (
            <span className="text-[10px] text-text-muted" title="Enable NOVARO_LOCAL_COMPOSE_ENABLED">
              Local compose available (advanced)
            </span>
          ) : null}
        </div>
      }
    >
      <NovaroOnlyBanner />

      <div className="mt-4 flex min-h-[calc(100vh-14rem)] flex-col gap-4 lg:flex-row">
        {showSidebar && (
          <Panel className="flex w-full shrink-0 flex-col lg:w-64 xl:w-72">
            <div className="flex items-center justify-between gap-2 border-b border-border-hairline p-3">
              <span className="type-caption font-medium text-text-secondary">History</span>
              <Btn variant="ghost" className="text-xs" onClick={newChat} data-testid="personal-new-chat">
                New
              </Btn>
            </div>
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search…"
              className="mx-3 mt-2 rounded-card border border-border-hairline bg-navy-deep/40 px-2 py-1.5 text-xs"
            />
            <div className="flex-1 overflow-y-auto p-2">
              {conversationsQ.isError ? (
                <QueryError onRetry={() => conversationsQ.refetch()} />
              ) : conversationsQ.isLoading ? (
                <p className="p-2 text-xs text-text-muted">Loading…</p>
              ) : (
                conversationsQ.data?.map((c) => (
                  <button
                    key={c._id}
                    type="button"
                    onClick={() => loadConversation(c._id)}
                    className={cn(
                      "mb-1 w-full rounded-card px-2 py-2 text-left text-xs transition-colors",
                      conversationId === c._id
                        ? "bg-accent-royal/15 text-text-primary"
                        : "text-text-secondary hover:bg-navy-deep/50"
                    )}
                  >
                    {c.title || "Personal chat"}
                  </button>
                ))
              )}
            </div>
          </Panel>
        )}

        <Panel className="flex min-h-[480px] flex-1 flex-col overflow-hidden">
          <div className="flex items-center justify-between border-b border-border-hairline px-4 py-2">
            <Btn variant="ghost" className="text-xs lg:hidden" onClick={() => setShowSidebar((v) => !v)}>
              {showSidebar ? "Hide history" : "Show history"}
            </Btn>
            {messages.length === 0 && !streaming && (
              <div className="flex flex-wrap gap-2 py-2">
                {SUGGESTED.map((p) => (
                  <button
                    key={p}
                    type="button"
                    data-testid="personal-suggested-prompt"
                    onClick={() => sendMessage(p)}
                    className="rounded-full border border-border-hairline bg-navy-deep/30 px-3 py-1.5 type-caption transition-colors hover:border-status-green/35 hover:bg-status-green/8"
                  >
                    {p}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-5 sm:p-5" data-testid="personal-messages">
            {messages.length === 0 && !streaming && (
              <ModuleEmptyState
                preset="strategist-empty"
                title="Personal Novaro Brain"
                description="Ask from stored knowledge. Teach me when I don't know."
              />
            )}
            {messages.map((msg, i) => (
              <motion.div
                key={`msg-${i}-${msg.role}`}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
              >
                <ChatMessageShell role={msg.role === "user" ? "user" : "assistant"}>
                {msg.role === "assistant" ? (
                  <>
                    <AiModelBadge trace={msg.aiTrace} className="mb-2" />
                    <BrainSources trace={msg.aiTrace} className="mb-2" />
                    <AiAnswerBody
                      content={msg.content || "…"}
                      clientId={clientId}
                      feedback={{ trace: msg.aiTrace, feature: "personal_chat", prompt: messages[i - 1]?.content }}
                      onContentChange={(text) =>
                        setMessages((m) => m.map((row, j) => (j === i ? { ...row, content: text } : row)))
                      }
                      onRegenerate={() =>
                        sendMessage(messages[i - 1]?.content ?? msg.content, {
                          regenerate: true,
                          messageIndex: i,
                        })
                      }
                    />
                    {(msg.aiTrace?.unknown || msg.aiTrace?.offers?.includes("teach")) &&
                      renderUnknownActions(messages[i - 1]?.content ?? "")}
                    <AiToolsUsed tools={msg.toolsUsed ?? []} className="mt-2" />
                    <MemoryUsedExpander memories={msg.memoriesUsed} />
                    <ContextUsedExpander contextUsed={msg.contextUsed} />
                  </>
                ) : (
                  <p className="type-body whitespace-pre-wrap text-text-primary">{msg.content}</p>
                )}
                </ChatMessageShell>
              </motion.div>
            ))}

            {streaming && (
              <ChatStreamingShell>
                {streamTrace ? <AiModelBadge trace={streamTrace} className="mb-2" /> : null}
                {streamStatus ? (
                  <p className="mb-2 type-caption text-text-muted">{streamStatus}</p>
                ) : null}
                {streamBuffer ? (
                  <AiAnswerBody content={streamBuffer} clientId={clientId} showActions={false} />
                ) : (
                  <ChatTypingIndicator />
                )}
                <MemoryUsedExpander memories={streamMemories} />
              </ChatStreamingShell>
            )}
            <div ref={bottomRef} />
          </div>

          <ChatComposer
            value={input}
            onChange={setInput}
            onSubmit={() => sendMessage(input)}
            onStop={stopStream}
            streaming={streaming}
            placeholder="Ask Novaro Brain…"
            attachments={attachmentItems}
            onAddFiles={handleAddFiles}
            onRemoveAttachment={removeAttachment}
            onVoiceToggle={() => (recordingRef.current ? stopVoice() : void startVoice())}
            recording={recording}
            inputTestId="personal-input"
            sendTestId="personal-send"
          />
        </Panel>
      </div>

      <Modal
        open={teachOpen}
        onClose={() => setTeachOpen(false)}
        title="Teach Novaro Brain"
        size="lg"
        footer={
          <div className="flex justify-end gap-2">
            <Btn variant="ghost" onClick={() => setTeachOpen(false)}>
              Cancel
            </Btn>
            <Btn
              variant="primary"
              data-testid="teach-submit"
              disabled={teachMutation.isPending || teachAnswer.trim().length < 3}
              onClick={() => teachMutation.mutate()}
            >
              {teachMutation.isPending ? "Saving…" : "Save to Brain"}
            </Btn>
          </div>
        }
      >
        <div className="space-y-3">
          <div>
            <label className="type-caption text-text-muted">Question</label>
            <p className="mt-1 rounded-card border border-border-hairline bg-navy-deep/30 p-2 text-sm">
              {teachQuestion}
            </p>
          </div>
          <div>
            <label className="type-caption text-text-muted" htmlFor="teach-answer">
              Your answer
            </label>
            <textarea
              id="teach-answer"
              value={teachAnswer}
              onChange={(e) => setTeachAnswer(e.target.value)}
              rows={6}
              className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/40 p-3 text-sm"
              placeholder="Type the answer Novaro should remember…"
              data-testid="teach-answer-input"
            />
          </div>
        </div>
      </Modal>
    </AiPageShell>
  );
}
