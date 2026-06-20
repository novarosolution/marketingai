"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";

export const TEXT_PROVIDERS = [
  { id: "auto", label: "Auto (best for task)" },
  { id: "groq", label: "Groq Llama" },
  { id: "gemini", label: "Gemini Flash" },
  { id: "bedrock", label: "AWS Bedrock Nova" },
  { id: "claude", label: "Claude" },
  { id: "huggingface_text", label: "Hugging Face" },
  { id: "openrouter", label: "OpenRouter" },
];

const STORAGE_PREFIX = "novaro-ai-provider-";

type Props = {
  feature: string;
  value?: string;
  onChange?: (provider: string) => void;
  className?: string;
  /** Enable multi-select for compare mode */
  compareMode?: boolean;
  compareProviders?: string[];
  onCompareChange?: (providers: string[]) => void;
};

export function AiModelPicker({
  feature,
  value,
  onChange,
  className,
  compareMode,
  compareProviders = [],
  onCompareChange,
}: Props) {
  const qc = useQueryClient();
  const [local, setLocal] = useState(value || "auto");

  const { data: routing } = useQuery({
    queryKey: ["ai-routing", feature],
    queryFn: async () => {
      const { data } = await api.get<{
        recommendedLabel: string;
        recommendedReason: string;
      }>(`/ai/routing/${feature}`);
      return data;
    },
  });

  const saveOverride = useMutation({
    mutationFn: async (provider: string) => {
      await api.put("/ai/provider-override", { feature, provider });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["ai-routing"] }),
  });

  useEffect(() => {
    const stored = localStorage.getItem(`${STORAGE_PREFIX}${feature}`);
    if (stored && !value) {
      setLocal(stored);
      onChange?.(stored);
    }
  }, [feature, value, onChange]);

  const pick = (id: string) => {
    setLocal(id);
    localStorage.setItem(`${STORAGE_PREFIX}${feature}`, id);
    onChange?.(id);
    saveOverride.mutate(id);
  };

  const toggleCompare = (id: string) => {
    if (id === "auto") return;
    const next = compareProviders.includes(id)
      ? compareProviders.filter((p) => p !== id)
      : [...compareProviders, id].slice(0, 5);
    onCompareChange?.(next);
  };

  return (
    <div className={cn("space-y-2", className)} data-testid="ai-model-picker">
      {routing?.recommendedLabel ? (
        <p className="text-[10px] text-accent-cyan">
          Best for this: <strong>{routing.recommendedLabel}</strong> — {routing.recommendedReason}
        </p>
      ) : null}
      <div className="flex flex-wrap gap-1">
        {TEXT_PROVIDERS.map((p) => {
          const active = compareMode
            ? compareProviders.includes(p.id)
            : local === p.id;
          return (
            <button
              key={p.id}
              type="button"
              onClick={() => (compareMode ? toggleCompare(p.id) : pick(p.id))}
              className={cn(
                "rounded-full border px-2 py-0.5 text-[10px]",
                active ? "border-accent-cyan bg-accent-cyan/15" : "border-border-hairline"
              )}
            >
              {p.label}
            </button>
          );
        })}
      </div>
      {compareMode && compareProviders.length > 0 ? (
        <p className="text-[10px] text-text-muted">
          Compare: {compareProviders.join(", ")}
        </p>
      ) : null}
      {!compareMode && local !== "auto" ? (
        <button type="button" className="text-[10px] text-text-muted underline" onClick={() => pick("auto")}>
          Reset to Auto
        </button>
      ) : null}
    </div>
  );
}
