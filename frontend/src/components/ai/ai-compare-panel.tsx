"use client";

import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { Btn } from "@/components/ui/btn";
import { Panel } from "@/components/ui/panel";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { AiModelBadge } from "@/components/ai/ai-model-badge";
import type { AICompareResult, AITrace } from "@/lib/types";
import { cn } from "@/lib/cn";

type Props = {
  clientId: string;
  prompt: string;
  system?: string;
  results: AICompareResult[];
  onPick: (output: string, trace?: AITrace) => void;
  onMerged: (output: string, trace?: AITrace) => void;
};

export function AiComparePanel({ clientId, prompt, system, results, onPick, onMerged }: Props) {
  const { toast } = useToast();

  const merge = useMutation({
    mutationFn: async () => {
      const drafts = results.filter((r) => r.ok && r.output).map((r) => ({
        provider: r.provider,
        providerLabel: r.providerLabel,
        output: r.output,
      }));
      const { data } = await api.post<{
        output: string;
        mergedBy: string;
        mergedModel: string;
        latencyMs: number;
        trace: AITrace;
      }>("/ai/compare/merge", {
        clientId,
        prompt,
        system,
        drafts,
      });
      return data;
    },
    onSuccess: (data) => {
      toast(`Merged by ${data.mergedBy}`, "success");
      onMerged(data.output, {
        mode: "merged",
        finalProvider: data.mergedBy,
        finalModel: data.mergedModel,
        latencyMs: data.latencyMs,
        ...data.trace,
      });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (!results.length) return null;

  return (
    <div className="space-y-3" data-testid="ai-compare-panel">
      <p className="text-xs font-semibold text-text-muted">Multi-AI compare</p>
      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        {results.map((r) => (
          <Panel key={r.provider} className={cn("p-3", !r.ok && "opacity-60")}>
            <div className="mb-2 flex items-center justify-between gap-2">
              <span className="text-xs font-medium">{r.providerLabel || r.provider}</span>
              {r.latencyMs != null ? (
                <span className="text-[10px] text-text-muted">{(r.latencyMs / 1000).toFixed(1)}s</span>
              ) : null}
            </div>
            {r.ok ? (
              <>
                <AiModelBadge
                  trace={{
                    mode: "compare",
                    finalProvider: r.provider,
                    finalModel: r.model,
                    latencyMs: r.latencyMs,
                  }}
                  className="mb-2"
                />
                <p className="line-clamp-6 whitespace-pre-wrap text-xs">{r.output}</p>
                <AiFeedbackBar
                  className="mt-2"
                  content={r.output}
                  feature="studio"
                  prompt={prompt}
                  clientId={clientId}
                  compact
                  trace={{
                    mode: "forced",
                    finalProvider: r.provider,
                    finalModel: r.model,
                    latencyMs: r.latencyMs,
                  }}
                />
                <Btn
                  variant="ghost"
                  size="sm"
                  className="mt-2"
                  onClick={() =>
                    onPick(r.output, {
                      mode: "forced",
                      finalProvider: r.provider,
                      finalModel: r.model,
                      latencyMs: r.latencyMs,
                    })
                  }
                >
                  Pick this one
                </Btn>
              </>
            ) : (
              <p className="text-xs text-status-red">{r.error || "Failed"}</p>
            )}
          </Panel>
        ))}
      </div>
      {results.filter((r) => r.ok).length >= 2 && (
        <Btn onClick={() => merge.mutate()} disabled={merge.isPending} data-testid="ai-merge-best">
          {merge.isPending ? "Merging…" : "Merge best (Bedrock/Claude)"}
        </Btn>
      )}
      {merge.data && (
        <Panel className="p-3">
          <AiModelBadge
            trace={{
              mode: "merged",
              finalProvider: merge.data.mergedBy,
              finalModel: merge.data.mergedModel,
              latencyMs: merge.data.latencyMs,
            }}
          />
          <p className="mt-2 whitespace-pre-wrap text-sm">{merge.data.output}</p>
          <AiFeedbackBar
            className="mt-2"
            content={merge.data.output}
            feature="studio"
            prompt={prompt}
            clientId={clientId}
            trace={{
              mode: "merged",
              finalProvider: merge.data.mergedBy,
              finalModel: merge.data.mergedModel,
              latencyMs: merge.data.latencyMs,
              ...merge.data.trace,
            }}
          />
        </Panel>
      )}
    </div>
  );
}
