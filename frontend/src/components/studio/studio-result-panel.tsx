"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { Btn } from "@/components/ui/btn";
import { Panel } from "@/components/ui/panel";
import { AiAnswerBody } from "@/components/ai/ai-answer-body";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { AiModelBadge, AiTraceExpander } from "@/components/ai/ai-model-badge";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import type { ContextUsedSummary, StudioQuickEditResponse, AITrace } from "@/lib/types";
import { QUICK_EDIT_ACTIONS } from "./studio-config";
import { downloadText, downloadTextExport } from "./studio-export-utils";
import { cn } from "@/lib/cn";

type Props = {
  clientId: string;
  output: string;
  variants?: string[];
  modelProvider?: string;
  model?: string;
  aiTrace?: AITrace | null;
  contextUsed?: ContextUsedSummary | null;
  feature?: string;
  prompt?: string;
  onOutputChange: (text: string) => void;
  onRegenerate?: () => void;
  regenerating?: boolean;
  onSendTo?: (dest: "email" | "social" | "calendar") => void;
};

export function StudioResultPanel({
  clientId,
  output,
  variants = [],
  modelProvider,
  model,
  aiTrace,
  contextUsed,
  feature = "studio",
  prompt,
  onOutputChange,
  onRegenerate,
  regenerating,
  onSendTo,
}: Props) {
  const { toast } = useToast();
  const [tone, setTone] = useState("friendly and conversational");

  const quickEdit = useMutation({
    mutationFn: async (action: string) => {
      const { data } = await api.post<StudioQuickEditResponse>("/studio/quick-edit", {
        clientId,
        text: output,
        action,
        tone: action === "change_tone" ? tone : undefined,
      });
      return data;
    },
    onSuccess: (data) => {
      onOutputChange(data.output);
      toast(`Updated (${data.modelProvider || "AI"})`, "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (!output) {
    return (
      <Panel className="flex min-h-[280px] items-center justify-center p-6">
        <p className="text-sm text-text-muted">Generated content appears here with model info and quick edits.</p>
      </Panel>
    );
  }

  return (
    <Panel className="space-y-3 p-4" data-testid="studio-text-result">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-heading text-sm font-semibold">Result</h3>
      </div>
      <AiModelBadge trace={aiTrace} modelProvider={modelProvider} model={model} />
      <AiFeedbackBar
        content={output}
        trace={aiTrace}
        feature={feature}
        prompt={prompt}
        clientId={clientId}
        onEdited={onOutputChange}
        onUse={onOutputChange}
      />

      <AiAnswerBody
        content={output}
        clientId={clientId}
        onContentChange={onOutputChange}
        onRegenerate={onRegenerate}
        extraActions={
          <>
            <Btn variant="ghost" className="text-xs min-h-0 h-auto py-1" onClick={() => downloadText(output, "studio.txt")}>
              .txt
            </Btn>
            <Btn variant="ghost" className="text-xs min-h-0 h-auto py-1" onClick={() => downloadTextExport(output, "md")}>
              .md
            </Btn>
            {onSendTo && (
              <>
                <Btn variant="ghost" className="text-xs min-h-0 h-auto py-1" onClick={() => onSendTo("email")}>
                  → Email draft
                </Btn>
                <Btn variant="ghost" className="text-xs min-h-0 h-auto py-1" onClick={() => onSendTo("social")}>
                  → Social draft
                </Btn>
                <Btn variant="ghost" className="text-xs min-h-0 h-auto py-1" onClick={() => onSendTo("calendar")}>
                  → Content calendar
                </Btn>
              </>
            )}
          </>
        }
      />

      {variants.length > 0 && (
        <div className="space-y-2">
          <p className="text-[10px] font-semibold uppercase text-text-muted">Variants</p>
          {variants.map((v, i) => (
            <button
              key={i}
              type="button"
              onClick={() => onOutputChange(v)}
              className="w-full rounded-card border border-border-hairline/60 bg-navy-deep/30 p-2 text-left text-xs hover:border-accent-cyan/40"
            >
              {v}
            </button>
          ))}
        </div>
      )}

      <div className="flex flex-wrap gap-1.5 border-t border-border-hairline pt-3">
        {onRegenerate && (
          <Btn variant="ghost" className="text-xs" onClick={onRegenerate} disabled={regenerating}>
            {regenerating ? "…" : "Regenerate (full)"}
          </Btn>
        )}
      </div>

      <div className="rounded-card border border-border-hairline bg-navy-base/30 p-2">
        <p className="mb-2 text-[10px] font-semibold uppercase text-text-muted">Quick edit</p>
        <div className="flex flex-wrap gap-1">
          {QUICK_EDIT_ACTIONS.map((a) => (
            <button
              key={a.id}
              type="button"
              disabled={quickEdit.isPending}
              onClick={() => quickEdit.mutate(a.id)}
              className={cn(
                "rounded-full border border-border-hairline px-2.5 py-1 text-[11px] hover:border-accent-cyan/50",
                quickEdit.isPending && "opacity-50"
              )}
            >
              {a.label}
            </button>
          ))}
        </div>
        <input
          value={tone}
          onChange={(e) => setTone(e.target.value)}
          placeholder="Tone for 'Change tone'"
          className="mt-2 w-full rounded-card border border-border-hairline bg-navy-deep/40 px-2 py-1 text-xs"
        />
      </div>

      <ContextUsedExpander contextUsed={contextUsed} />
      <AiTraceExpander trace={aiTrace} />
    </Panel>
  );
}
