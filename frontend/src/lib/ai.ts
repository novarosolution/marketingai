import { apiUrl } from "@/lib/api-base";
import { authHeaders } from "@/lib/auth-token";
import type { ContextUsedSummary } from "@/lib/types";

export interface StreamChatOptions {
  message: string;
  conversationId?: string | null;
  clientId?: string | null;
  onChunk: (text: string) => void;
  onDone: (
    conversationId: string,
    fullText: string,
    contextUsed?: ContextUsedSummary | null
  ) => void;
  onError: (error: string) => void;
}

export async function streamChat({
  message,
  conversationId,
  clientId,
  onChunk,
  onDone,
  onError,
}: StreamChatOptions): Promise<void> {
  const res = await fetch(apiUrl("/api/ai/chat"), {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({
      message,
      conversationId: conversationId ?? undefined,
      clientId: clientId ?? undefined,
      stream: true,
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
        };
        if (payload.error) {
          onError(payload.error);
          return;
        }
        if (payload.text) {
          fullText += payload.text;
          onChunk(payload.text);
        }
        if (payload.done && payload.conversationId) {
          onDone(payload.conversationId, fullText, payload.contextUsed ?? null);
        }
      } catch {
        /* skip malformed */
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
