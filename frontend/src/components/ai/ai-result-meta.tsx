"use client";

import type { AITrace, ContextUsedSummary } from "@/lib/types";
import { AiModelBadge } from "@/components/ai/ai-model-badge";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { cn } from "@/lib/cn";

/** Fallback when API omits trace metadata (draft+finalize cascade). */
export const DEFAULT_AI_TRACE: AITrace = {
  mode: "draft+finalize",
  finalProvider: "Premium AI",
  finalModel: "Auto-routed",
};

type Props = {
  trace?: AITrace | null;
  modelProvider?: string;
  model?: string;
  contextUsed?: ContextUsedSummary | null;
  className?: string;
};

/** Model badge + context expander for any AI-generated result. */
export function AiResultMeta({
  trace,
  modelProvider,
  model,
  contextUsed,
  className,
}: Props) {
  const showBadge = trace || modelProvider || model;
  const showContext = !!contextUsed;

  if (!showBadge && !showContext) return null;

  return (
    <div className={cn("space-y-2", className)} data-testid="ai-result-meta">
      {showBadge && (
        <AiModelBadge
          trace={trace ?? (modelProvider ? DEFAULT_AI_TRACE : undefined)}
          modelProvider={modelProvider}
          model={model}
        />
      )}
      {showContext && <ContextUsedExpander contextUsed={contextUsed} />}
    </div>
  );
}
