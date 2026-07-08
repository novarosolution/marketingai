"use client";

import type { AITrace, ContextUsedSummary, GuardrailReport } from "@/lib/types";
import { AiModelBadge } from "@/components/ai/ai-model-badge";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { GuardrailWarning } from "@/components/ai/guardrail-warning";
import { AiAnswerBody } from "@/components/ai/ai-answer-body";
import { cn } from "@/lib/cn";

/** Fallback when API omits trace metadata (draft+finalize cascade). */
export const DEFAULT_AI_TRACE: AITrace = {
  mode: "draft+finalize",
  finalProvider: "Premium AI",
  finalModel: "Auto-routed",
};

export type AiFeedbackProps = {
  content: string;
  feature?: string;
  prompt?: string;
  clientId?: string | null;
  onUse?: (text: string) => void;
  onEdited?: (text: string) => void;
};

export type AiAnswerActionsProps = {
  content: string;
  clientId?: string | null;
  onContentChange?: (text: string) => void;
  onRegenerate?: () => void;
};

type Props = {
  trace?: AITrace | null;
  modelProvider?: string;
  model?: string;
  contextUsed?: ContextUsedSummary | null;
  guardrails?: GuardrailReport | null;
  guardrailText?: string;
  guardrailFeature?: string;
  guardrailClientId?: string | null;
  onGuardrailFixed?: (text: string) => void;
  className?: string;
  feedback?: AiFeedbackProps | null;
  answerActions?: AiAnswerActionsProps | null;
  answerMarkdown?: string | null;
};

/** Model badge + feedback + context expander for any AI-generated result. */
export function AiResultMeta({
  trace,
  modelProvider,
  model,
  contextUsed,
  guardrails,
  guardrailText,
  guardrailFeature,
  guardrailClientId,
  onGuardrailFixed,
  className,
  feedback,
  answerActions,
  answerMarkdown,
}: Props) {
  const showBadge = trace || modelProvider || model;
  const showContext = !!contextUsed;
  const showFeedback = !!feedback?.content;
  const showGuardrails = !!guardrails && !guardrails.passed && !!guardrailText;
  const showAnswer = !!(answerMarkdown ?? answerActions?.content);

  if (!showBadge && !showContext && !showFeedback && !showGuardrails && !showAnswer) return null;

  return (
    <div className={cn("space-y-2", className)} data-testid="ai-result-meta">
      {showGuardrails && (
        <GuardrailWarning
          guardrails={guardrails}
          text={guardrailText}
          feature={guardrailFeature}
          clientId={guardrailClientId}
          onFixed={(res) => onGuardrailFixed?.(res.text)}
        />
      )}
      {showBadge && (
        <AiModelBadge
          trace={trace ?? (modelProvider ? DEFAULT_AI_TRACE : undefined)}
          modelProvider={modelProvider}
          model={model}
        />
      )}
      {showFeedback && (
        <AiFeedbackBar
          content={feedback.content}
          trace={trace}
          feature={feedback.feature}
          prompt={feedback.prompt}
          clientId={feedback.clientId}
          onUse={feedback.onUse}
          onEdited={feedback.onEdited}
        />
      )}
      {showAnswer && (
        <AiAnswerBody
          content={answerMarkdown ?? answerActions?.content ?? ""}
          clientId={answerActions?.clientId}
          onContentChange={answerActions?.onContentChange}
          onRegenerate={answerActions?.onRegenerate}
        />
      )}
      {showContext && <ContextUsedExpander contextUsed={contextUsed} />}
    </div>
  );
}
