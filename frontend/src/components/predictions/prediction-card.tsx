"use client";

import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { DraftActionResponse, PredictionBase } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";

type Props = {
  prediction: PredictionBase;
  clientId: string;
  entityId?: string;
  channel?: "email" | "social";
  compact?: boolean;
  className?: string;
  testId?: string;
};

function confidenceVariant(c: string): "success" | "warning" | "default" {
  if (c === "high") return "success";
  if (c === "medium") return "warning";
  return "default";
}

export function PredictionCard({
  prediction,
  clientId,
  entityId,
  channel,
  compact = false,
  className,
  testId = "prediction-card",
}: Props) {
  const { toast } = useToast();

  const draftMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<DraftActionResponse>("/predictions/draft-action", {
        clientId,
        predictionKind: prediction.kind,
        entityId: entityId ?? prediction.entityId,
        channel,
      });
      return data;
    },
    onSuccess: (data) => {
      toast(`Draft created: ${data.label} — approve in AI Proposals`, "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const scoreLabel =
    prediction.kind === "churn"
      ? `${Math.round(prediction.score ?? 0)}% churn risk`
      : prediction.kind === "deal"
        ? `${Math.round(prediction.score ?? 0)}% win`
        : prediction.kind === "lead_score"
          ? `Score ~${Math.round(prediction.score ?? 0)}`
          : null;

  return (
    <div
      className={cn(
        "rounded-card border border-accent-cyan/20 bg-navy-deep/40 p-3 space-y-2",
        className
      )}
      data-testid={testId}
    >
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="default" size="sm">
          Estimate
        </Badge>
        <Badge variant={confidenceVariant(prediction.confidence)} size="sm">
          {prediction.confidence} confidence
        </Badge>
        {scoreLabel && (
          <span className="text-xs font-medium tabular-nums text-text-primary">{scoreLabel}</span>
        )}
      </div>

      {!compact && prediction.patternSummary && (
        <p className="text-xs text-text-muted">{prediction.patternSummary}</p>
      )}

      {prediction.reasons.length > 0 && (
        <ul className="text-xs text-text-secondary space-y-0.5 list-disc pl-4">
          {prediction.reasons.slice(0, compact ? 2 : 5).map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}

      {prediction.recommendation && !compact && (
        <p className="text-sm text-text-primary">{prediction.recommendation}</p>
      )}

      <p className="text-[10px] text-text-muted italic">
        Predictions are estimates from your data + Brain — not guarantees.
      </p>

      {prediction.suggestedAction && (
        <Btn
          variant="ghost"
          className="text-xs"
          data-testid="prediction-draft-btn"
          disabled={draftMutation.isPending}
          onClick={() => draftMutation.mutate()}
        >
          {draftMutation.isPending ? "Creating draft…" : `Draft: ${prediction.suggestedAction.label}`}
        </Btn>
      )}
    </div>
  );
}

export function PredictionEstimateLabel({ className }: { className?: string }) {
  return (
    <span className={cn("text-[10px] text-text-muted italic", className)}>
      Estimates from your data — not guarantees
    </span>
  );
}
