"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { apiUrl } from "@/lib/api-base";
import { authHeaders } from "@/lib/auth-token";
import { streamChat, streamResearch } from "@/lib/ai";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { AITrace, ChatMessage, Conversation, MemoryRecallItem, Paginated } from "@/lib/types";
import { AiAnswerBody } from "@/components/ai/ai-answer-body";
import { Markdown } from "@/components/ui/markdown";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { OrchestratorPath } from "@/components/ai/orchestrator-path";
import { ResearchSources } from "@/components/ai/research-sources";
import { MemoryUsedExpander } from "@/components/ai/memory-used-expander";
import { AiModelBadge } from "@/components/ai/ai-model-badge";
import { AiToolsUsed } from "@/components/ai/ai-tools-used";
import { AiModelPicker } from "@/components/ai/ai-model-picker";
import { AiPageShell } from "@/components/ai/ai-page-shell";
import { BrainSources } from "@/components/strategist/brain-sources";
import { ProposalCards } from "@/components/strategist/proposal-cards";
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

const SUGGESTED = [
  "What should we focus on this week?",
  "Find my 5 deals most at risk and draft a re-engagement email for each",
  "How can we improve ROAS on Meta?",
  "Summarize last month's performance",
];

function NovaroOnlyBanner() {
  return (
    <div
      className="rounded-card border border-status-green/20 bg-status-green/5 px-3 py-1.5 type-caption text-text-muted"
      data-testid="novaro-only-banner"
    >
      <span className="font-medium text-status-green">Brain only</span> — no external AI unless you opt in.
    </div>
  );
}

export function StrategistPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const qc = useQueryClient();
  const searchParams = useSearchParams();

  const [conversationId, setConversationId] = useState<string | null>(() =>
    typeof window !== "undefined" ? localStorage.getItem("novaro_conversation_id") : null
  );
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [streamBuffer, setStreamBuffer] = useState("");
  const [streamTrace, setStreamTrace] = useState<AITrace | null>(null);
  const [streamMemories, setStreamMemories] = useState<MemoryRecallItem[]>([]);
  const [streamStatus, setStreamStatus] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [researchMode, setResearchMode] = useState(false);
  const [brainOnlyMode, setBrainOnlyMode] = useState(false);
  const [researchProgress, setResearchProgress] = useState<string | null>(null);
  const [forcedProvider, setForcedProvider] = useState("auto");
  const [recording, setRecording] = useState(false);
  const [showSidebar, setShowSidebar] = useState(true);
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [editText, setEditText] = useState("");
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameText, setRenameText] = useState("");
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

  const conversationsQ = useQuery({
    queryKey: ["conversations", search],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Conversation>>("/conversations", {
        params: { pageSize: 40, kind: "strategist", search: search || undefined },
      });
      return data.items;
    },
  });

  const loadConversation = useCallback(
    async (id: string) => {
      const { data } = await api.get<Conversation>(`/conversations/${id}`);
      setConversationId(id);
      localStorage.setItem("novaro_conversation_id", id);
      setMessages(data.messages);
    },
    []
  );

  useEffect(() => {
    if (conversationId) loadConversation(conversationId).catch((e) => toast(getErrorMessage(e)));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const q = searchParams.get("q");
    if (q) setInput(q);
  }, [searchParams]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamBuffer, streaming, researchProgress]);

  const stopStream = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setStreaming(false);
    setStreamStatus(null);
  };

  const sendMessage = async (
    text: string,
    opts?: { regenerate?: boolean; editResend?: boolean; messageIndex?: number; optInFullAi?: boolean }
  ) => {
    const body = text.trim() || (attachmentIds.length ? "Please review the attached file(s)." : "");
    if ((!body && attachmentIds.length === 0) || streaming) return;

    if (researchMode) {
      setStreaming(true);
      setResearchProgress("Starting research…");
      setMessages((m) => [...m, { role: "user", content: body }, { role: "assistant", content: "" }]);
      setInput("");
      abortRef.current = new AbortController();
      try {
        await streamResearch({
          topic: body,
          clientId,
          clientName: client?.name,
          signal: abortRef.current.signal,
          onProgress: setResearchProgress,
          onDone: (data) => {
            const report = data.reportMarkdown;
            setMessages((m) => {
              const copy = [...m];
              copy[copy.length - 1] = {
                role: "assistant",
                content: report,
                aiTrace: {
                  mode: "deep-research",
                  finalProvider: "strategist",
                  finalModel: "Deep Research",
                  webResearchUsed: true,
                  webSources: data.sources,
                  orchestratorPath: "Web search · Deep research report",
                },
              };
              return copy;
            });
            setResearchProgress(null);
            setStreaming(false);
            toast(data.assetId ? "Research saved to client assets" : "Research complete", "success");
          },
          onError: (err) => {
            toast(err, "error");
            setResearchProgress(null);
            setStreaming(false);
          },
        });
      } catch (e) {
        toast(getErrorMessage(e), "error");
        setStreaming(false);
      }
      return;
    }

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
        forcedProvider,
        attachmentIds,
        mode: brainOnlyMode && !opts?.optInFullAi ? "novaro-only" : "standard",
        optInFullAi: opts?.optInFullAi,
        regenerate: opts?.regenerate,
        editResend: opts?.editResend,
        messageIndex: opts?.messageIndex,
        signal: abortRef.current.signal,
        onChunk: (chunk) => setStreamBuffer((b) => b + chunk),
        onTrace: setStreamTrace,
        onMemories: setStreamMemories,
        onStatus: setStreamStatus,
        onSaved: (id) => {
          setConversationId(id);
          localStorage.setItem("novaro_conversation_id", id);
          qc.invalidateQueries({ queryKey: ["conversations"] });
        },
        onDone: (id, fullText, contextUsed, aiTrace, toolsUsed, proposedActions, memoriesUsed) => {
          setConversationId(id);
          localStorage.setItem("novaro_conversation_id", id);
          setMessages((m) => {
            const base = opts?.regenerate || opts?.editResend ? m.slice(0, opts.messageIndex ?? m.length) : m;
            return [
              ...base,
              {
                role: "assistant",
                content: fullText,
                contextUsed: contextUsed ?? null,
                memoriesUsed: memoriesUsed ?? [],
                aiTrace: aiTrace ?? undefined,
                toolsUsed: toolsUsed ?? [],
                proposedActions: proposedActions ?? [],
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


  const pinMutation = useMutation({
    mutationFn: async ({ id, pinned }: { id: string; pinned: boolean }) => {
      await api.patch(`/conversations/${id}`, { pinned });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["conversations"] }),
  });

  const renameMutation = useMutation({
    mutationFn: async ({ id, title }: { id: string; title: string }) => {
      await api.patch(`/conversations/${id}`, { title });
    },
    onSuccess: () => {
      setRenamingId(null);
      qc.invalidateQueries({ queryKey: ["conversations"] });
      toast("Thread renamed", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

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

  const renderUnknownActions = (userQuestion: string) => (
    <div className="mt-3 flex flex-wrap gap-2" data-testid="unknown-actions">
      <Btn variant="primary" className="text-xs" data-testid="teach-me-btn" onClick={() => openTeach(userQuestion)}>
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

  const deleteMutation = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/conversations/${id}`);
    },
    onSuccess: (_, id) => {
      if (conversationId === id) {
        setConversationId(null);
        localStorage.removeItem("novaro_conversation_id");
        setMessages([]);
      }
      qc.invalidateQueries({ queryKey: ["conversations"] });
    },
  });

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
        toast("Transcribed", "success");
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

  const handleVoiceToggle = () => {
    if (recordingRef.current) stopVoice();
    else void startVoice();
  };

  const handleAddFiles = (files: File[]) => {
    if (!clientId) {
      toast("Select a client first", "info");
      return;
    }
    void addFiles(files);
  };

  const exportResearchPdf = async (topic: string) => {
    try {
      const res = await fetch(apiUrl("/api/strategist/research/export-pdf"), {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ topic, clientId, clientName: client?.name }),
      });
      if (!res.ok) throw new Error("Export failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "research-report.pdf";
      a.click();
      URL.revokeObjectURL(url);
      toast("PDF downloaded", "success");
    } catch (e) {
      toast(getErrorMessage(e), "error");
    }
  };

  const newChat = () => {
    setConversationId(null);
    localStorage.removeItem("novaro_conversation_id");
    setMessages([]);
    clearAttachments();
  };

  return (
    <AiPageShell
      testId="strategist-page"
      title="Strategist"
      subtitle="Brain-first chat · tools · approval-gated drafts"
      toolbar={
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1.5 text-xs text-text-muted cursor-pointer">
            <input
              type="checkbox"
              checked={brainOnlyMode}
              onChange={(e) => {
                setBrainOnlyMode(e.target.checked);
                if (e.target.checked) setResearchMode(false);
              }}
              data-testid="brain-only-toggle"
            />
            Novaro Brain only
          </label>
          <label className="flex items-center gap-1.5 text-xs text-text-muted cursor-pointer">
            <input
              type="checkbox"
              checked={researchMode}
              onChange={(e) => {
                setResearchMode(e.target.checked);
                if (e.target.checked) setBrainOnlyMode(false);
              }}
            />
            Research mode (deep report + PDF)
          </label>
          <Btn variant="ghost" className="lg:hidden text-xs" onClick={() => setShowSidebar((v) => !v)}>
            {showSidebar ? "Hide threads" : "Threads"}
          </Btn>
        </div>
      }
    >
      <div className="flex min-h-[calc(100vh-11rem)] gap-3 lg:h-[calc(100vh-9rem)]">
        {showSidebar && (
          <Panel title="Threads" className="hidden w-56 shrink-0 flex-col lg:flex xl:w-64">
            <Btn variant="ghost" className="mb-2 w-full text-xs" onClick={newChat} data-testid="strategist-new-chat">
              + New chat
            </Btn>
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search…"
              className="mb-2 w-full rounded-card border border-border-hairline bg-navy-deep/40 px-2 py-1 text-xs"
            />
            {conversationsQ.isError ? (
              <QueryError onRetry={() => conversationsQ.refetch()} />
            ) : (
              <ul className="flex-1 space-y-0.5 overflow-y-auto text-xs">
                {(conversationsQ.data ?? []).map((c) => (
                  <li key={c._id} className="group flex items-center gap-1">
                    {renamingId === c._id ? (
                      <form
                        className="flex flex-1 gap-1"
                        onSubmit={(e) => {
                          e.preventDefault();
                          renameMutation.mutate({ id: c._id, title: renameText.trim() || c.title });
                        }}
                      >
                        <input
                          value={renameText}
                          onChange={(e) => setRenameText(e.target.value)}
                          className="flex-1 rounded-card border border-border-hairline bg-navy-deep/40 px-1 py-0.5 text-xs"
                          autoFocus
                        />
                        <button type="submit" className="text-[10px] text-accent-cyan">✓</button>
                      </form>
                    ) : (
                      <button
                        type="button"
                        onClick={() => loadConversation(c._id)}
                        className={cn(
                          "flex-1 truncate rounded-card px-2 py-1.5 text-left",
                          conversationId === c._id ? "bg-accent-royal/20 text-text-primary" : "text-text-muted hover:text-text-secondary"
                        )}
                      >
                        {c.pinned ? "📌 " : ""}{c.title}
                      </button>
                    )}
                    <button type="button" className="opacity-0 group-hover:opacity-100 text-text-muted px-1" title="Rename" onClick={() => { setRenamingId(c._id); setRenameText(c.title); }}>✎</button>
                    <button type="button" className="opacity-0 group-hover:opacity-100 text-text-muted px-1" title="Pin" onClick={() => pinMutation.mutate({ id: c._id, pinned: !c.pinned })}>📌</button>
                    <button type="button" className="opacity-0 group-hover:opacity-100 text-status-red px-1" title="Delete" onClick={() => deleteMutation.mutate(c._id)}>×</button>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        )}

        <div className="flex min-w-0 flex-1 flex-col glass-card overflow-hidden shadow-panel">
          <div className="border-b border-divider bg-navy-base/30 p-4 space-y-3">
            {brainOnlyMode && <NovaroOnlyBanner />}
            <AiModelPicker feature="chat" value={forcedProvider} onChange={setForcedProvider} />
            {messages.length === 0 && !streaming && (
              <div className="flex flex-wrap gap-2">
                {SUGGESTED.map((p) => (
                  <button key={p} type="button" data-testid="strategist-suggested-prompt" onClick={() => sendMessage(p)} className="rounded-full border border-border-hairline bg-navy-deep/30 px-3 py-1.5 type-caption transition-colors hover:border-accent-royal/35 hover:bg-accent-royal/8">{p}</button>
                ))}
              </div>
            )}
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-5 sm:p-5" data-testid="strategist-messages">
            {messages.length === 0 && !streaming && (
              <ModuleEmptyState
                preset="strategist-empty"
                description={
                  client
                    ? `Try a suggested prompt below or ask anything about ${client.name}.`
                    : "Select a client from the header to start."
                }
              />
            )}
            {messages.map((msg, i) => (
              <motion.div
                key={`msg-${i}-${msg.role}`}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.2 }}
              >
                <ChatMessageShell role={msg.role === "user" ? "user" : "assistant"}>
                {msg.role === "assistant" ? (
                  <>
                    <AiModelBadge trace={msg.aiTrace} className="mb-2" />
                    <OrchestratorPath trace={msg.aiTrace} className="mb-2" />
                    <ResearchSources trace={msg.aiTrace} className="mb-2" />
                    <BrainSources trace={msg.aiTrace} className="mb-2" />
                    <AiAnswerBody
                      content={msg.content || "…"}
                      clientId={clientId}
                      feedback={{ trace: msg.aiTrace, feature: "chat", prompt: messages[i - 1]?.content }}
                      onContentChange={(text) =>
                        setMessages((m) => m.map((row, j) => (j === i ? { ...row, content: text } : row)))
                      }
                      onRegenerate={() =>
                        sendMessage(messages[i - 1]?.content ?? msg.content, {
                          regenerate: true,
                          messageIndex: i,
                        })
                      }
                      extraActions={
                        msg.aiTrace?.mode === "deep-research" || msg.aiTrace?.webResearchUsed ? (
                          <Btn
                            variant="ghost"
                            className="text-[10px] px-2 py-1 min-h-0 h-auto"
                            onClick={() => exportResearchPdf(messages[i - 1]?.content ?? "research")}
                          >
                            Export PDF
                          </Btn>
                        ) : undefined
                      }
                    />
                    {(msg.aiTrace?.unknown || msg.aiTrace?.offers?.includes("teach")) &&
                      renderUnknownActions(messages[i - 1]?.content ?? "")}
                    <ProposalCards proposals={msg.proposedActions ?? []} />
                    <AiToolsUsed tools={msg.toolsUsed ?? []} className="mt-2" />
                    <MemoryUsedExpander memories={msg.memoriesUsed} />
                    <ContextUsedExpander contextUsed={msg.contextUsed} />
                  </>
                ) : editingIndex === i ? (
                  <div className="space-y-2">
                    <textarea value={editText} onChange={(e) => setEditText(e.target.value)} className="w-full rounded-card border border-border-hairline bg-navy-deep/60 p-2 text-sm min-h-[80px]" />
                    <div className="flex gap-2">
                      <Btn variant="primary" className="text-xs" onClick={() => { setEditingIndex(null); sendMessage(editText, { editResend: true, messageIndex: i }); }}>Resend</Btn>
                      <Btn variant="ghost" className="text-xs" onClick={() => setEditingIndex(null)}>Cancel</Btn>
                    </div>
                  </div>
                ) : (
                  <>
                    <p className="type-body whitespace-pre-wrap text-text-primary">{msg.content}</p>
                    <Btn variant="ghost" size="sm" className="mt-2 text-[10px]" onClick={() => { setEditingIndex(i); setEditText(msg.content); }}>Edit</Btn>
                  </>
                )}
                </ChatMessageShell>
              </motion.div>
            ))}
            {streaming && streamBuffer && (
              <ChatStreamingShell>
                {streamTrace ? <AiModelBadge trace={streamTrace ?? undefined} className="mb-2" /> : null}
                {streamTrace ? <OrchestratorPath trace={streamTrace} className="mb-2" /> : null}
                <MemoryUsedExpander memories={streamMemories} />
                {streamStatus && <p className="text-[10px] text-accent-cyan mb-1">{streamStatus}</p>}
                {researchProgress && <p className="text-xs text-text-muted mb-2">{researchProgress}</p>}
                <Markdown content={streamBuffer} />
              </ChatStreamingShell>
            )}
            {streaming && !streamBuffer && !researchProgress && <ChatTypingIndicator />}
            <div ref={bottomRef} />
          </div>

          <ChatComposer
            value={input}
            onChange={setInput}
            onSubmit={() => sendMessage(input)}
            onStop={stopStream}
            streaming={streaming}
            placeholder={researchMode ? "Research topic…" : "Ask Strategist…"}
            disabled={!clientId}
            attachments={attachmentItems}
            onAddFiles={handleAddFiles}
            onRemoveAttachment={removeAttachment}
            onVoiceToggle={handleVoiceToggle}
            recording={recording}
            footer={
              <p className="type-micro text-text-muted">Drafts need approval before send or spend.</p>
            }
          />
        </div>
      </div>

      <Modal open={teachOpen} onClose={() => setTeachOpen(false)} title="Teach Novaro Brain">
        <p className="mb-2 text-xs text-text-muted">Question: {teachQuestion}</p>
        <textarea
          value={teachAnswer}
          onChange={(e) => setTeachAnswer(e.target.value)}
          placeholder="Your answer — stored in Brain for future recall"
          rows={5}
          className="w-full rounded-card border border-border-hairline bg-navy-deep/40 p-2 text-sm"
        />
        <div className="mt-3 flex gap-2">
          <Btn variant="primary" disabled={!teachAnswer.trim() || teachMutation.isPending} onClick={() => teachMutation.mutate()}>
            {teachMutation.isPending ? "Saving…" : "Save to Brain"}
          </Btn>
          <Btn variant="ghost" onClick={() => setTeachOpen(false)}>Cancel</Btn>
        </div>
      </Modal>
    </AiPageShell>
  );
}
