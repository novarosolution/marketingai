"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { StudioEnhancePromptResponse, StudioImageGenerateResponse } from "@/lib/types";
import { Btn } from "@/components/ui/btn";
import { Panel } from "@/components/ui/panel";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { AiModelBadge } from "@/components/ai/ai-model-badge";
import { cn } from "@/lib/cn";
import { ASPECT_PRESETS, STYLE_PRESETS } from "./studio-config";
import {
  copyImageToClipboard,
  downloadImageAsset,
  downloadImagesZip,
} from "./studio-export-utils";

type Props = { clientId: string };

export function StudioImageCreator({ clientId }: Props) {
  const { toast } = useToast();
  const [brief, setBrief] = useState("");
  const [prompt, setPrompt] = useState("");
  const [negativePrompt, setNegativePrompt] = useState("");
  const [aspect, setAspect] = useState("1:1");
  const [style, setStyle] = useState("");
  const [seed, setSeed] = useState<string>("");
  const [variations, setVariations] = useState(1);
  const [brandOverlay, setBrandOverlay] = useState(false);
  const [upscale, setUpscale] = useState(false);
  const [result, setResult] = useState<StudioImageGenerateResponse | null>(null);
  const [error, setError] = useState("");
  const [imageCompare, setImageCompare] = useState(false);
  const [imageCompareProviders, setImageCompareProviders] = useState(["pollinations", "bedrock"]);
  const [imageCompareResults, setImageCompareResults] = useState<
    { provider: string; providerLabel?: string; imageBase64?: string; mimeType?: string; ok: boolean; error?: string; latencyMs?: number }[]
  >([]);

  const aspectPreset = ASPECT_PRESETS.find((a) => a.id === aspect) || ASPECT_PRESETS[0];

  const enhance = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<StudioEnhancePromptResponse>("/studio/enhance-prompt", {
        clientId,
        brief,
        style,
      });
      return data;
    },
    onSuccess: (data) => {
      setPrompt(data.prompt);
      if (data.negativePrompt) setNegativePrompt(data.negativePrompt);
      toast(`Prompt enhanced (${data.modelProvider})`, "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const compareImages = useMutation({
    mutationFn: async () => {
      const promptText = prompt || brief;
      const { data } = await api.post<{ results: typeof imageCompareResults }>("/ai/compare/images", {
        prompt: promptText,
        providers: imageCompareProviders,
        width: aspectPreset.w,
        height: aspectPreset.h,
      });
      return data.results;
    },
    onSuccess: (results) => {
      setImageCompareResults(results);
      toast(`${results.filter((r) => r.ok).length} image model(s) rendered`, "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const generate = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<StudioImageGenerateResponse>("/studio/generate-image", {
        clientId,
        brief,
        prompt: prompt || undefined,
        aspectRatio: aspect,
        width: aspectPreset.w,
        height: aspectPreset.h,
        negativePrompt,
        style,
        seed: seed ? parseInt(seed, 10) : undefined,
        variationCount: variations,
        brandOverlay,
        skipEnhance: !!prompt,
        upscale,
      });
      return data;
    },
    onSuccess: (data) => {
      setResult(data);
      setError("");
      toast(`Image ready via ${data.imageProvider}`, "success");
    },
    onError: (e) => {
      const msg = getErrorMessage(e);
      setError(msg);
      setResult(null);
      toast(msg, "error");
    },
  });

  const images = result?.images?.length ? result.images : result ? [result] : [];

  return (
    <div className="grid gap-4 xl:grid-cols-[1fr_1.2fr]">
      <Panel className="space-y-3 p-4" data-testid="studio-image-panel">
        <p className="text-xs text-text-muted">
          Bedrock Titan → Pollinations → HF → Cloudflare. Images always render or show a clear error.
        </p>
        <textarea
          value={brief}
          onChange={(e) => setBrief(e.target.value)}
          rows={3}
          placeholder="Rough idea — e.g. wellness clinic Instagram post, warm tones…"
          className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
          data-testid="studio-image-brief"
        />
        <div className="flex flex-wrap gap-2">
          <Btn
            variant="ghost"
            size="sm"
            onClick={() => enhance.mutate()}
            disabled={enhance.isPending || !brief.trim()}
            data-testid="studio-enhance-prompt"
          >
            {enhance.isPending ? "Enhancing…" : "✨ Enhance prompt"}
          </Btn>
        </div>
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          rows={3}
          placeholder="Enhanced prompt (optional — auto-generated from brief)"
          className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
        />
        <input
          value={negativePrompt}
          onChange={(e) => setNegativePrompt(e.target.value)}
          placeholder="Negative prompt (optional)"
          className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
        />
        <div className="grid gap-2 sm:grid-cols-2">
          <label className="text-xs text-text-muted">
            Aspect ratio
            <select
              value={aspect}
              onChange={(e) => setAspect(e.target.value)}
              className="mt-1 w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-2 text-sm"
            >
              {ASPECT_PRESETS.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.label}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-text-muted">
            Style
            <select
              value={style}
              onChange={(e) => setStyle(e.target.value)}
              className="mt-1 w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-2 text-sm"
            >
              {STYLE_PRESETS.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-text-muted">
            Seed
            <input
              value={seed}
              onChange={(e) => setSeed(e.target.value)}
              placeholder="Random"
              className="mt-1 w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-2 text-sm"
            />
          </label>
          <label className="text-xs text-text-muted">
            Variations (1–4)
            <input
              type="number"
              min={1}
              max={4}
              value={variations}
              onChange={(e) => setVariations(Math.min(4, Math.max(1, +e.target.value || 1)))}
              className="mt-1 w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-2 text-sm"
            />
          </label>
        </div>
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" checked={brandOverlay} onChange={(e) => setBrandOverlay(e.target.checked)} />
          Brand color frame overlay
        </label>
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" checked={upscale} onChange={(e) => setUpscale(e.target.checked)} />
          Upscale 1.5× after generation
        </label>
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" checked={imageCompare} onChange={(e) => setImageCompare(e.target.checked)} />
          Compare image models side-by-side
        </label>
        {imageCompare && (
          <div className="flex flex-wrap gap-1">
            {["pollinations", "bedrock", "huggingface", "cloudflare"].map((p) => (
              <button
                key={p}
                type="button"
                onClick={() =>
                  setImageCompareProviders((prev) =>
                    prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p]
                  )
                }
                className={cn(
                  "rounded-full border px-2 py-0.5 text-[10px] capitalize",
                  imageCompareProviders.includes(p) ? "border-accent-cyan bg-accent-cyan/15" : "border-border-hairline"
                )}
              >
                {p}
              </button>
            ))}
          </div>
        )}
        {imageCompare ? (
          <Btn
            onClick={() => compareImages.mutate()}
            disabled={compareImages.isPending || (!brief.trim() && !prompt.trim())}
            data-testid="studio-image-compare"
          >
            {compareImages.isPending ? "Comparing…" : "Compare image models"}
          </Btn>
        ) : (
          <Btn
            onClick={() => generate.mutate()}
            disabled={generate.isPending || (!brief.trim() && !prompt.trim())}
            data-testid="studio-image-generate"
          >
            {generate.isPending ? "Generating…" : `Generate ${variations > 1 ? `${variations} images` : "image"}`}
          </Btn>
        )}
        {error && (
          <div className="rounded-card border border-status-red/40 bg-status-red/10 p-3 text-sm text-status-red" role="alert" data-testid="studio-image-error">
            {error}
          </div>
        )}
      </Panel>

      <Panel className="p-4">
        <h3 className="font-heading text-sm font-semibold">Preview</h3>
        {generate.isPending ? (
          <div className="mt-4 flex h-64 items-center justify-center rounded-card bg-navy-deep/50">
            <p className="animate-pulse text-sm text-text-muted">Rendering… (up to 2 min)</p>
          </div>
        ) : imageCompareResults.length > 0 ? (
          <div className="mt-3 grid gap-3 sm:grid-cols-2" data-testid="studio-image-compare-grid">
            {imageCompareResults.map((img) => (
              <div key={img.provider} className="overflow-hidden rounded-card border border-border-hairline p-2">
                <p className="mb-1 text-xs font-medium capitalize">
                  {img.providerLabel || img.provider}
                  {img.latencyMs != null ? ` · ${(img.latencyMs / 1000).toFixed(1)}s` : ""}
                </p>
                {img.ok && img.imageBase64 ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={`data:${img.mimeType || "image/jpeg"};base64,${img.imageBase64}`}
                    alt={img.provider}
                    className="w-full object-cover"
                  />
                ) : (
                  <p className="text-xs text-status-red">{img.error || "Failed"}</p>
                )}
              </div>
            ))}
          </div>
        ) : !result ? (
          <p className="mt-4 text-sm text-text-muted">Images appear here with download options.</p>
        ) : (
          <div className="mt-3 space-y-4" data-testid="studio-image-result">
            <AiModelBadge
              trace={result.trace}
              modelProvider={result.imageProvider}
              model={result.trace?.finalModel}
            />
            <div className={cn("grid gap-3", images.length > 1 ? "sm:grid-cols-2" : "")}>
              {images.map((img, i) => (
                <div key={img.assetId || i} className="overflow-hidden rounded-card border border-border-hairline">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={img.url} alt={img.altText || result.altText || "AI generated"} className="w-full object-cover" />
                </div>
              ))}
            </div>
            {result.caption && <p className="text-sm whitespace-pre-wrap">{result.caption}</p>}
            {result.altText && <p className="text-xs text-text-muted">Alt: {result.altText}</p>}
            <div className="flex flex-wrap gap-1.5">
              <Btn variant="ghost" size="sm" onClick={() => downloadImageAsset(result.assetId, "png")} data-testid="studio-download-png">
                Download PNG
              </Btn>
              <Btn variant="ghost" size="sm" onClick={() => downloadImageAsset(result.assetId, "jpg")}>
                JPG
              </Btn>
              <Btn variant="ghost" size="sm" onClick={() => downloadImageAsset(result.assetId, "webp")}>
                WebP
              </Btn>
              {images.length > 1 && (
                <Btn
                  variant="ghost"
                  size="sm"
                  onClick={() =>
                    downloadImagesZip(images.map((i) => i.assetId).filter(Boolean))
                  }
                >
                  ZIP all
                </Btn>
              )}
              <Btn
                variant="ghost"
                size="sm"
                onClick={async () => {
                  try {
                    await copyImageToClipboard(result.url);
                    toast("Copied to clipboard", "success");
                  } catch {
                    toast("Clipboard not supported", "error");
                  }
                }}
              >
                Copy image
              </Btn>
              <Btn variant="ghost" size="sm" onClick={() => generate.mutate()} disabled={generate.isPending}>
                Regenerate
              </Btn>
            </div>
            {result.providerAttempts?.some((a) => !a.ok) && (
              <ul className="space-y-1 text-[11px] text-text-muted">
                {result.providerAttempts.filter((a) => !a.ok).map((a) => (
                  <li key={a.provider}>{a.provider}: {a.error || "failed"}</li>
                ))}
              </ul>
            )}
            <ContextUsedExpander contextUsed={result.contextUsed} />
          </div>
        )}
      </Panel>
    </div>
  );
}
