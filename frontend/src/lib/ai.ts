import { apiUrl } from "@/lib/api-base";
import { authHeaders } from "@/lib/auth-token";
import type { AITrace, ContextUsedSummary, MemoryRecallItem, ProposedActionSummary } from "@/lib/types";

export interface StreamChatOptions {
  message: string;
  conversationId?: string | null;
  clientId?: string | null;
  forcedProvider?: string;
  attachmentIds?: string[];
  regenerate?: boolean;
  editResend?: boolean;
  messageIndex?: number;
  /** Novaro Brain only — no external AI */
  mode?: "standard" | "novaro-only";
  /** One-time opt-in to full AI cascade (personal chat unknown answers) */
  optInFullAi?: boolean;
  signal?: AbortSignal;
  onChunk: (text: string) => void;
  onTrace?: (trace: AITrace) => void;
  onStatus?: (status: string) => void;
  onMemories?: (memories: MemoryRecallItem[]) => void;
  onDone: (
    conversationId: string,
    fullText: string,
    contextUsed?: ContextUsedSummary | null,
    aiTrace?: AITrace | null,
    toolsUsed?: string[],
    proposedActions?: ProposedActionSummary[],
    memoriesUsed?: MemoryRecallItem[]
  ) => void;
  onSaved?: (conversationId: string) => void;
  onError: (error: string) => void;
}

export async function streamChat({
  message,
  conversationId,
  clientId,
  forcedProvider,
  attachmentIds,
  regenerate,
  editResend,
  messageIndex,
  mode,
  optInFullAi,
  signal,
  onChunk,
  onTrace,
  onStatus,
  onMemories,
  onDone,
  onSaved,
  onError,
}: StreamChatOptions): Promise<void> {
  const res = await fetch(apiUrl("/api/ai/chat"), {
    method: "POST",
    credentials: "include",
    signal,
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({
      message,
      conversationId: conversationId ?? undefined,
      clientId: clientId ?? undefined,
      stream: true,
      forcedProvider: forcedProvider && forcedProvider !== "auto" ? forcedProvider : undefined,
      attachmentIds: attachmentIds?.length ? attachmentIds : undefined,
      regenerate,
      editResend,
      messageIndex,
      mode: mode ?? "standard",
      optInFullAi: optInFullAi ?? false,
    }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Chat failed" }));
    onError(typeof err.detail === "string" ? err.detail : "Chat failed");
    return;
  }

  const reader = res.body?.getReader();
  if (!reader) {
    onError("No response stream");
    return;
  }

  const decoder = new TextDecoder();
  let buffer = "";
  let fullText = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      if (!line.startsWith("data: ")) continue;
      try {
        const payload = JSON.parse(line.slice(6)) as {
          text?: string;
          error?: string;
          done?: boolean;
          conversationId?: string;
          contextUsed?: ContextUsedSummary | null;
          aiTrace?: AITrace | null;
          toolsUsed?: string[];
          proposedActions?: ProposedActionSummary[];
          memoriesUsed?: MemoryRecallItem[];
          saved?: boolean;
          status?: string;
        };
        if (payload.saved && payload.conversationId && !payload.done) {
          onSaved?.(payload.conversationId);
          continue;
        }
        if (payload.error) {
          onError(payload.error);
          return;
        }
        if (payload.status) onStatus?.(payload.status);
        if (payload.aiTrace) onTrace?.(payload.aiTrace);
        if (payload.memoriesUsed?.length) onMemories?.(payload.memoriesUsed);
        if (payload.text) {
          fullText += payload.text;
          onChunk(payload.text);
        }
        if (payload.done && payload.conversationId) {
          onDone(
            payload.conversationId,
            fullText,
            payload.contextUsed ?? null,
            payload.aiTrace ?? null,
            payload.toolsUsed ?? [],
            payload.proposedActions ?? [],
            payload.memoriesUsed ?? []
          );
        }
      } catch {
        /* skip malformed */
      }
    }
  }
}

export interface ResearchStreamOptions {
  topic: string;
  clientId?: string | null;
  clientName?: string;
  onProgress: (msg: string) => void;
  onDone: (data: {
    reportMarkdown: string;
    sources: { title?: string; url?: string; type?: string }[];
    assetId?: string;
  }) => void;
  onError: (err: string) => void;
  signal?: AbortSignal;
}

export async function streamResearch(opts: ResearchStreamOptions): Promise<void> {
  const res = await fetch(apiUrl("/api/strategist/research"), {
    method: "POST",
    credentials: "include",
    signal: opts.signal,
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({
      topic: opts.topic,
      clientId: opts.clientId,
      clientName: opts.clientName,
      saveToClient: true,
    }),
  });
  if (!res.ok) {
    opts.onError("Research failed");
    return;
  }
  const reader = res.body?.getReader();
  if (!reader) {
    opts.onError("No stream");
    return;
  }
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (!line.startsWith("data: ")) continue;
      try {
        const p = JSON.parse(line.slice(6));
        if (p.error) opts.onError(p.error);
        if (p.progress) opts.onProgress(p.progress);
        if (p.done) opts.onDone(p);
      } catch {
        /* skip */
      }
    }
  }
}

export function weekStartISO(d = new Date()): string {
  const date = new Date(d);
  const day = date.getDay();
  const diff = date.getDate() - day + (day === 0 ? -6 : 1);
  date.setDate(diff);
  return date.toISOString().slice(0, 10);
}

export function addWeeksISO(iso: string, weeks: number): string {
  const date = new Date(iso);
  date.setDate(date.getDate() + weeks * 7);
  return date.toISOString().slice(0, 10);
}
