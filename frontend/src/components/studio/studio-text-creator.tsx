"use client";

import { useEffect, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { AICompareResult, AITrace, StudioGenerateResponse } from "@/lib/types";
import { Btn } from "@/components/ui/btn";
import { Panel } from "@/components/ui/panel";
import { cn } from "@/lib/cn";
import { CONTENT_TYPES, PLATFORMS, type ContentKind } from "./studio-config";
import { StudioResultPanel } from "./studio-result-panel";
import { AiModelPicker } from "@/components/ai/ai-model-picker";
import { AiComparePanel } from "@/components/ai/ai-compare-panel";

type Props = {
  clientId: string;
  initialDraft?: {
    kind?: ContentKind;
    topic?: string;
    platform?: string;
    context?: string;
  } | null;
  onDraftConsumed?: () => void;
};

export function StudioTextCreator({ clientId, initialDraft, onDraftConsumed }: Props) {
  const { toast } = useToast();
  const [kind, setKind] = useState<ContentKind>("social_caption");
  const [topic, setTopic] = useState("");
  const [context, setContext] = useState("");
  const [platform, setPlatform] = useState("ig");
  const [forcedProvider, setForcedProvider] = useState("auto");
  const [compareMode, setCompareMode] = useState(false);
  const [compareProviders, setCompareProviders] = useState<string[]>(["groq", "gemini", "bedrock"]);
  const [output, setOutput] = useState("");
  const [variants, setVariants] = useState<string[]>([]);
  const [meta, setMeta] = useState<Partial<StudioGenerateResponse>>({});
  const [compareResults, setCompareResults] = useState<AICompareResult[]>([]);
  const [aiTrace, setAiTrace] = useState<AITrace | undefined>();

  const spec = CONTENT_TYPES.find((c) => c.id === kind);

  useEffect(() => {
    if (!initialDraft) return;
    if (initialDraft.kind) setKind(initialDraft.kind);
    if (initialDraft.topic) setTopic(initialDraft.topic);
    if (initialDraft.platform) setPlatform(initialDraft.platform);
    if (initialDraft.context) setContext(initialDraft.context);
    onDraftConsumed?.();
  }, [initialDraft, onDraftConsumed]);

  const buildPrompt = () => {
    const plat = PLATFORMS.find((p) => p.id === platform);
    return `Platform: ${platform}${plat?.limit ? ` (max ${plat.limit} chars)` : ""}\nTopic: ${topic}\nContext: ${context}`;
  };

  const generate = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<StudioGenerateResponse>("/studio/generate", {
        clientId,
        kind,
        topic,
        context,
        platform,
        forcedProvider,
      });
      return data;
    },
    onSuccess: (data) => {
      setOutput(data.output);
      setVariants(data.variants || []);
      setMeta(data);
      setAiTrace(data.aiTrace);
      setCompareResults([]);
      toast(`Generated via ${data.modelProvider || "AI"}`, "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const compare = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ results: AICompareResult[] }>("/ai/compare/text", {
        clientId,
        prompt: buildPrompt(),
        providers: compareProviders,
        feature: "studio",
      });
      return data.results;
    },
    onSuccess: (results) => {
      setCompareResults(results);
      toast(`Compared ${results.filter((r) => r.ok).length} models`, "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const sendTo = useMutation({
    mutationFn: async (destination: "email" | "social" | "calendar") => {
      const { data } = await api.post<{ proposalId: string }>("/studio/send-to", {
        clientId,
        destination,
        content: output,
      });
      return data;
    },
    onSuccess: () => toast("Draft created — approve before sending", "success"),
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Panel className="space-y-3 p-4" data-testid="studio-text-panel">
        <AiModelPicker
          feature="studio"
          value={forcedProvider}
          onChange={setForcedProvider}
          compareMode={compareMode}
          compareProviders={compareProviders}
          onCompareChange={setCompareProviders}
        />
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" checked={compareMode} onChange={(e) => setCompareMode(e.target.checked)} />
          Multi-AI compare mode
        </label>
        <div className="flex flex-wrap gap-1.5 max-h-32 overflow-y-auto">
          {CONTENT_TYPES.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => setKind(c.id)}
              className={cn(
                "rounded-full border px-2.5 py-1 text-[11px]",
                kind === c.id ? "border-accent-cyan bg-accent-cyan/15" : "border-border-hairline"
              )}
            >
              {c.label}
            </button>
          ))}
        </div>
        {spec?.showPlatform && (
          <select
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
          >
            {PLATFORMS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>
        )}
        <input
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          placeholder={spec?.placeholder}
          className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
          data-testid="studio-text-topic"
        />
        <textarea
          value={context}
          onChange={(e) => setContext(e.target.value)}
          rows={3}
          placeholder="Extra context…"
          className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
        />
        {compareMode ? (
          <Btn
            onClick={() => compare.mutate()}
            disabled={compare.isPending || !topic.trim() || compareProviders.length < 2}
            data-testid="studio-compare-generate"
          >
            {compare.isPending ? "Comparing…" : `Compare ${compareProviders.length} models`}
          </Btn>
        ) : (
          <Btn
            onClick={() => generate.mutate()}
            disabled={generate.isPending || !topic.trim()}
            data-testid="studio-text-generate"
          >
            {generate.isPending ? "Generating…" : "Generate"}
          </Btn>
        )}
      </Panel>
      <div className="space-y-3">
        {compareResults.length > 0 && (
          <AiComparePanel
            clientId={clientId}
            prompt={buildPrompt()}
            results={compareResults}
            onPick={(text, trace) => {
              setOutput(text);
              setAiTrace(trace);
            }}
            onMerged={(text, trace) => {
              setOutput(text);
              setAiTrace(trace);
            }}
          />
        )}
        <StudioResultPanel
          clientId={clientId}
          output={output}
          variants={variants}
          modelProvider={meta.modelProvider}
          model={meta.model}
          aiTrace={aiTrace || meta.aiTrace}
          contextUsed={meta.contextUsed}
          feature={kind}
          prompt={topic}
          onOutputChange={setOutput}
          onRegenerate={() => generate.mutate()}
          regenerating={generate.isPending}
          onSendTo={(d) => sendTo.mutate(d)}
        />
      </div>
    </div>
  );
}
