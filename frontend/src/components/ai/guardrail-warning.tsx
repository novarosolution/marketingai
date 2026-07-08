"use client";

import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { GuardrailFixResponse, GuardrailReport } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";

type Props = {
  guardrails: GuardrailReport | null | undefined;
  text: string;
  feature?: string;
  clientId?: string | null;
  contentType?: "generic" | "email" | "social" | "sms" | "ads";
  onFixed?: (result: GuardrailFixResponse) => void;
  className?: string;
};

export function GuardrailWarning({
  guardrails,
  text,
  feature = "email",
  clientId,
  contentType = "email",
  onFixed,
  className,
}: Props) {
  const { toast } = useToast();

  const fixMutation = useMutation({
    mutationFn: async () => {
      if (!guardrails?.issues.length) throw new Error("No issues to fix");
      const { data } = await api.post<GuardrailFixResponse>("/ai/guardrails/fix", {
        text,
        feature,
        clientId,
        contentType,
        issues: guardrails.issues,
      });
      return data;
    },
    onSuccess: (data) => {
      toast(
        data.guardrails.passed
          ? "Fixed draft passed guardrails — review before sending"
          : "Fixed draft still has warnings — review before sending",
        data.guardrails.passed ? "success" : "info"
      );
      onFixed?.(data);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (!guardrails || guardrails.passed) return null;

  const blocks = guardrails.issues.filter((i) => i.severity === "block");
  const warns = guardrails.issues.filter((i) => i.severity === "warn");

  return (
    <div
      className={cn(
        "rounded-card border border-status-amber/40 bg-status-amber/10 p-3 space-y-2",
        className
      )}
      data-testid="guardrail-warning"
      role="alert"
    >
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="warning" size="sm">
          Guardrail review
        </Badge>
        <Badge variant="default" size="sm">
          Estimate
        </Badge>
        {guardrails.requiresReview && (
          <span className="text-[10px] text-status-amber">
            Approval required before client delivery
          </span>
        )}
      </div>

      <p className="text-xs text-text-secondary">{guardrails.summary}</p>

      <ul className="text-xs space-y-1.5 list-none">
        {blocks.map((issue, i) => (
          <li key={`b-${issue.kind}-${i}`} className="text-status-red">
            <span className="font-medium">[{issue.kind}]</span> {issue.message}
            {issue.fixHint && (
              <span className="block text-text-muted mt-0.5">Fix: {issue.fixHint}</span>
            )}
          </li>
        ))}
        {warns.map((issue, i) => (
          <li key={`w-${issue.kind}-${i}`} className="text-status-amber">
            <span className="font-medium">[{issue.kind}]</span> {issue.message}
            {issue.fixHint && (
              <span className="block text-text-muted mt-0.5">Fix: {issue.fixHint}</span>
            )}
          </li>
        ))}
      </ul>

      <Btn
        variant="ghost"
        className="text-xs"
        data-testid="guardrail-fix-btn"
        disabled={fixMutation.isPending || !guardrails.issues.length}
        onClick={() => fixMutation.mutate()}
      >
        {fixMutation.isPending ? "Fixing…" : "Fix it (re-generate)"}
      </Btn>
    </div>
  );
}
