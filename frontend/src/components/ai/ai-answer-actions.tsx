"use client";

import { useState, type ReactNode } from "react";
import { motion } from "framer-motion";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";
import { motionPresets } from "@/lib/motion-presets";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";

export const ANSWER_ACTIONS = [
  { id: "copy", label: "Copy" },
  { id: "regenerate", label: "Regenerate" },
  { id: "shorter", label: "Shorter" },
  { id: "longer", label: "Longer" },
  { id: "change_tone", label: "Change tone" },
  { id: "translate_hi", label: "Hindi" },
  { id: "translate_gu", label: "Gujarati" },
] as const;

export type AnswerActionId = (typeof ANSWER_ACTIONS)[number]["id"];

type Props = {
  content: string;
  clientId?: string | null;
  className?: string;
  disabled?: boolean;
  onContentChange?: (text: string) => void;
  onRegenerate?: () => void;
  extraActions?: ReactNode;
};

export function AiAnswerActions({
  content,
  clientId,
  className,
  disabled,
  onContentChange,
  onRegenerate,
  extraActions,
}: Props) {
  const { toast } = useToast();
  const reduced = usePrefersReducedMotion();
  const [tone, setTone] = useState("warm and professional");
  const [showTone, setShowTone] = useState(false);
  const [copied, setCopied] = useState(false);

  const transform = useMutation({
    mutationFn: async ({ action, tone: t }: { action: string; tone?: string }) => {
      const { data } = await api.post<{ text: string }>("/strategist/transform", {
        text: content,
        action,
        clientId: clientId ?? undefined,
        tone: t,
      });
      return data.text;
    },
    onSuccess: (text) => {
      onContentChange?.(text);
      toast("Updated", "success");
      setShowTone(false);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const busy = disabled || transform.isPending;

  const run = (id: AnswerActionId) => {
    if (id === "copy") {
      navigator.clipboard.writeText(content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1400);
      toast("Copied", "success");
      return;
    }
    if (id === "regenerate") {
      onRegenerate?.();
      return;
    }
    if (id === "change_tone") {
      setShowTone((s) => !s);
      return;
    }
    transform.mutate({ action: id });
  };

  return (
    <div className={cn("space-y-2", className)} data-testid="ai-answer-actions">
      <div className="flex flex-wrap gap-1 items-center">
        {ANSWER_ACTIONS.map((a) => {
          const isCopy = a.id === "copy";
          const pop = motionPresets.successPop(reduced);
          return (
            <Btn
              key={a.id}
              variant="ghost"
              className={cn(
                "text-[10px] px-2 py-1 min-h-0 h-auto",
                isCopy && copied && "border-status-green/30 text-status-green"
              )}
              disabled={busy || (a.id === "regenerate" && !onRegenerate)}
              onClick={() => run(a.id)}
            >
              {isCopy && copied ? (
                <motion.span
                  key="copied"
                  initial={pop.initial}
                  animate={pop.animate}
                  className="inline-flex items-center gap-1"
                >
                  <span aria-hidden>✓</span>
                  Copied
                </motion.span>
              ) : (
                a.label
              )}
            </Btn>
          );
        })}
        {extraActions}
      </div>
      {showTone && (
        <div className="flex flex-wrap items-center gap-2">
          <input
            value={tone}
            onChange={(e) => setTone(e.target.value)}
            placeholder="e.g. warm, direct, clinical"
            className="flex-1 min-w-[160px] rounded-card border border-border-hairline bg-navy-deep/60 px-2 py-1 text-xs"
          />
          <Btn
            variant="primary"
            className="text-xs min-h-0 h-auto py-1"
            disabled={busy}
            onClick={() => transform.mutate({ action: "change_tone", tone })}
          >
            Apply tone
          </Btn>
        </div>
      )}
    </div>
  );
}
