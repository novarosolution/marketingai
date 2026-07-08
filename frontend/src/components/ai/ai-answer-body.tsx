"use client";

import type { ReactNode } from "react";
import { Markdown } from "@/components/ui/markdown";
import { AiAnswerActions } from "@/components/ai/ai-answer-actions";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import type { AITrace } from "@/lib/types";
import { cn } from "@/lib/cn";

type Props = {
  content: string;
  clientId?: string | null;
  className?: string;
  markdownClassName?: string;
  onContentChange?: (text: string) => void;
  onRegenerate?: () => void;
  extraActions?: ReactNode;
  showActions?: boolean;
  feedback?: {
    trace?: AITrace | null;
    feature?: string;
    prompt?: string;
  };
};

/** Markdown body + per-answer actions (copy, transforms, feedback). */
export function AiAnswerBody({
  content,
  clientId,
  className,
  markdownClassName,
  onContentChange,
  onRegenerate,
  extraActions,
  showActions = true,
  feedback,
}: Props) {
  const hasContent = Boolean(content && content !== "…");

  return (
    <div className={cn("space-y-3", className)} data-testid="ai-answer-body">
      <Markdown content={content || "…"} className={markdownClassName} />
      {showActions && hasContent && (
        <div className="space-y-2 border-t border-border-hairline/40 pt-3">
          <AiAnswerActions
            content={content}
            clientId={clientId}
            onContentChange={onContentChange}
            onRegenerate={onRegenerate}
            extraActions={extraActions}
          />
          {feedback && (
            <AiFeedbackBar
              compact
              inline
              content={content}
              trace={feedback.trace}
              feature={feedback.feature}
              prompt={feedback.prompt}
              clientId={clientId}
              onEdited={onContentChange}
            />
          )}
        </div>
      )}
    </div>
  );
}
