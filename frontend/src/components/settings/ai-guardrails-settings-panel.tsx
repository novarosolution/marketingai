"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { GuardrailChecksConfig, GuardrailFeatureConfig } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";

const FEATURE_ROWS = [
  { key: "email", label: "Email copy" },
  { key: "social", label: "Social posts" },
  { key: "studio", label: "Studio / captions" },
  { key: "messaging_broadcast", label: "SMS / WhatsApp broadcasts" },
  { key: "chat", label: "Strategist chat" },
];

const CHECK_LABELS: { key: keyof GuardrailChecksConfig; label: string }[] = [
  { key: "factCheck", label: "Fact-check" },
  { key: "brandSafety", label: "Brand + tone" },
  { key: "hallucination", label: "Hallucination" },
  { key: "compliance", label: "Compliance" },
];

function defaultFeatureConfig(): GuardrailFeatureConfig {
  return {
    enabled: true,
    checks: {
      factCheck: true,
      brandSafety: true,
      hallucination: true,
      compliance: true,
    },
  };
}

export function AiGuardrailsSettingsPanel() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [enabled, setEnabled] = useState(true);
  const [features, setFeatures] = useState<Record<string, GuardrailFeatureConfig>>({});

  const { data, isLoading } = useQuery({
    queryKey: ["ai-guardrails-config"],
    queryFn: async () => {
      const { data } = await api.get<{
        guardrailsEnabled: boolean;
        guardrailFeatures: Record<string, GuardrailFeatureConfig>;
      }>("/ai/guardrails/config");
      return data;
    },
  });

  useEffect(() => {
    if (data) {
      setEnabled(data.guardrailsEnabled);
      setFeatures(data.guardrailFeatures || {});
    }
  }, [data]);

  const save = useMutation({
    mutationFn: async () => {
      await api.put("/ai/guardrails/config", {
        guardrailsEnabled: enabled,
        guardrailFeatures: features,
      });
    },
    onSuccess: () => {
      toast("Guardrail settings saved", "success");
      queryClient.invalidateQueries({ queryKey: ["ai-guardrails-config"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const cfg = (key: string): GuardrailFeatureConfig => features[key] || defaultFeatureConfig();

  const patchFeature = (key: string, patch: Partial<GuardrailFeatureConfig>) => {
    setFeatures((prev) => ({
      ...prev,
      [key]: { ...cfg(key), ...patch },
    }));
  };

  const patchCheck = (featureKey: string, checkKey: keyof GuardrailChecksConfig, value: boolean) => {
    const c = cfg(featureKey);
    patchFeature(featureKey, {
      checks: { ...c.checks, [checkKey]: value },
    });
  };

  return (
    <Panel
      title="Quality guardrails"
      subtitle="Automatic checks before AI output reaches you or clients — configurable per feature"
      action={
        <Btn variant="ghost" size="sm" disabled={save.isPending} onClick={() => save.mutate()}>
          {save.isPending ? "Saving…" : "Save guardrails"}
        </Btn>
      }
    >
      {isLoading ? (
        <p className="text-xs text-text-muted">Loading…</p>
      ) : (
        <div className="space-y-4 text-xs">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={enabled}
              onChange={(e) => setEnabled(e.target.checked)}
            />
            <span>Enable guardrails globally</span>
          </label>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="text-text-muted border-b border-divider">
                  <th className="py-2 pr-3 font-medium">Feature</th>
                  <th className="py-2 px-2 font-medium">On</th>
                  {CHECK_LABELS.map((c) => (
                    <th key={c.key} className="py-2 px-2 font-medium whitespace-nowrap">
                      {c.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {FEATURE_ROWS.map((row) => {
                  const c = cfg(row.key);
                  return (
                    <tr key={row.key} className="border-b border-divider/50">
                      <td className="py-2 pr-3 text-text-secondary">{row.label}</td>
                      <td className="py-2 px-2">
                        <input
                          type="checkbox"
                          checked={c.enabled}
                          disabled={!enabled}
                          onChange={(e) => patchFeature(row.key, { enabled: e.target.checked })}
                        />
                      </td>
                      {CHECK_LABELS.map((check) => (
                        <td key={check.key} className="py-2 px-2">
                          <input
                            type="checkbox"
                            checked={c.checks[check.key] ?? true}
                            disabled={!enabled || !c.enabled}
                            onChange={(e) => patchCheck(row.key, check.key, e.target.checked)}
                          />
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <p className={cn("text-text-muted italic")}>
            Guardrail results are estimates — failed outputs require review; use Fix it to re-generate.
          </p>
        </div>
      )}
    </Panel>
  );
}
