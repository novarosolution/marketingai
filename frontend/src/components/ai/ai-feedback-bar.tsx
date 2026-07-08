"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { AITrace, UserAction } from "@/lib/types";
import { cn } from "@/lib/cn";

const REJECT_REASONS = [
  { id: "inaccurate", label: "Inaccurate" },
  { id: "off-brand", label: "Off-brand" },
  { id: "too-generic", label: "Too generic" },
  { id: "wrong-format", label: "Wrong format" },
] as const;

export type AiFeedbackBarProps = {
  content: string;
  trace?: AITrace | null;
  feature?: string;
  prompt?: string;
  clientId?: string | null;
  onUse?: (text: string) => void;
  onEdited?: (text: string) => void;
  className?: string;
  compact?: boolean;
};

type FeedbackPayload = {
  interactionId?: string;
  action: UserAction;
  editedResponse?: string;
  rejectReason?: string;
  starRating?: number;
  prompt?: string;
  response?: string;
  feature?: string;
  clientId?: string | null;
  provider?: string;
  model?: string;
  mode?: string;
  knowledgeId?: string;
};

async function submitFeedback(payload: FeedbackPayload) {
  const { data } = await api.post<{ ok: boolean; knowledgeId?: string }>("/brain/feedback", payload);
  return data;
}

export function AiFeedbackBar({
  content,
  trace,
  feature,
  prompt,
  clientId: clientIdProp,
  onUse,
  onEdited,
  className,
  compact,
  inline,
}: AiFeedbackBarProps & { inline?: boolean }) {
  const { clientId: ctxClient } = useClient();
  const { toast } = useToast();
  const clientId = clientIdProp ?? ctxClient ?? null;

  const [editing, setEditing] = useState(false);
  const [editText, setEditText] = useState(content);
  const [showReasons, setShowReasons] = useState(false);
  const [stars, setStars] = useState(0);
  const [done, setDone] = useState<string | null>(null);

  const feedback = useMutation({
    mutationFn: submitFeedback,
    onSuccess: (_, vars) => {
      setDone(vars.action);
      setEditing(false);
      setShowReasons(false);
      if (vars.action === "accepted") toast("Saved to Novaro Brain", "success");
      else if (vars.action === "edited") toast("Corrected version saved as preferred", "success");
      else if (vars.action === "rejected" || vars.action === "discarded") toast("Feedback recorded", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const basePayload = (): Omit<FeedbackPayload, "action"> => ({
    interactionId: trace?.brainInteractionId,
    prompt,
    response: content,
    feature: feature || trace?.feature,
    clientId,
    provider: trace?.finalProvider,
    model: trace?.finalModel,
    mode: trace?.mode,
    knowledgeId: trace?.brainKnowledgeId,
    starRating: stars || undefined,
  });

  const send = (action: UserAction, extra?: Partial<FeedbackPayload>) => {
    feedback.mutate({ ...basePayload(), action, ...extra });
  };

  if (done) {
    return (
      <p className={cn("text-[10px] text-status-green", className)} data-testid="ai-feedback-done">
        {done === "edited" ? "Corrected & saved to Brain" : done === "accepted" ? "Accepted by Brain" : "Feedback sent"}
      </p>
    );
  }

  return (
    <div className={cn(inline ? "" : "space-y-2", className)} data-testid="ai-feedback-bar">
      <div className="flex flex-wrap items-center gap-1">
        <IconBtn title="Good answer" onClick={() => send("accepted")} disabled={feedback.isPending}>
          👍
        </IconBtn>
        <IconBtn
          title="Bad answer"
          onClick={() => setShowReasons((v) => !v)}
          disabled={feedback.isPending}
          active={showReasons}
        >
          👎
        </IconBtn>
        {!compact && (
          <>
            <IconBtn title="Use / accept" onClick={() => { send("accepted"); onUse?.(content); }} disabled={feedback.isPending}>
              ✓ Use
            </IconBtn>
            <IconBtn title="Discard" onClick={() => send("discarded")} disabled={feedback.isPending}>
              ✕
            </IconBtn>
          </>
        )}
        <IconBtn title="Edit answer" onClick={() => { setEditText(content); setEditing((v) => !v); }} active={editing}>
          ✎
        </IconBtn>
        {!compact && (
          <span className="ml-1 flex gap-0.5" aria-label="Star rating">
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                key={n}
                type="button"
                className={cn("text-[11px] opacity-60 hover:opacity-100", stars >= n && "opacity-100 text-status-amber")}
                onClick={() => setStars(n)}
                aria-label={`${n} stars`}
              >
                ★
              </button>
            ))}
          </span>
        )}
        {feedback.isPending && <span className="text-[10px] text-text-muted ml-1">Saving…</span>}
      </div>

      {showReasons && (
        <div className="flex flex-wrap gap-1">
          {REJECT_REASONS.map((r) => (
            <button
              key={r.id}
              type="button"
              className="rounded-full border border-border-hairline px-2 py-0.5 text-[10px] hover:border-status-red/50 hover:text-status-red"
              onClick={() => send("rejected", { rejectReason: r.id })}
            >
              {r.label}
            </button>
          ))}
        </div>
      )}

      {editing && (
        <div className="space-y-1">
          <textarea
            className="w-full rounded-card border border-border-hairline bg-navy-deep/60 p-2 text-xs min-h-[72px]"
            value={editText}
            onChange={(e) => setEditText(e.target.value)}
          />
          <div className="flex gap-2">
            <button
              type="button"
              className="rounded-full bg-accent-royal/20 px-3 py-1 text-[10px] font-medium hover:bg-accent-royal/30"
              disabled={feedback.isPending || !editText.trim()}
              onClick={() => {
                send("edited", { editedResponse: editText.trim() });
                onEdited?.(editText.trim());
                onUse?.(editText.trim());
              }}
            >
              Save correction
            </button>
            <button type="button" className="text-[10px] text-text-muted" onClick={() => setEditing(false)}>
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function IconBtn({
  children,
  title,
  onClick,
  disabled,
  active,
}: {
  children: React.ReactNode;
  title: string;
  onClick: () => void;
  disabled?: boolean;
  active?: boolean;
}) {
  return (
    <button
      type="button"
      title={title}
      disabled={disabled}
      onClick={onClick}
      className={cn(
        "rounded-full border border-transparent px-2 py-0.5 text-[10px] text-text-muted transition-colors hover:border-border-hairline hover:text-text-secondary",
        active && "border-accent-cyan/40 text-accent-cyan bg-accent-cyan/5",
        disabled && "opacity-40"
      )}
    >
      {children}
    </button>
  );
}
