"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { StudioEnhancePromptResponse, StudioImageGenerateResponse, StudioVideoGenerateResponse } from "@/lib/types";
import { Btn } from "@/components/ui/btn";
import { Panel } from "@/components/ui/panel";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { AiModelBadge } from "@/components/ai/ai-model-badge";
import { cn } from "@/lib/cn";
import { ASPECT_PRESETS, STYLE_PRESETS } from "./studio-config";
import { GeneratedImageCard } from "./generated-image-card";
import { downloadImagesZip } from "./studio-export-utils";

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
  const [premium, setPremium] = useState(false);
  const [result, setResult] = useState<StudioImageGenerateResponse | null>(null);
  const [error, setError] = useState("");
  const [imageCompare, setImageCompare] = useState(false);
  const [imageCompareProviders, setImageCompareProviders] = useState(["cloudflare", "pollinations", "fal"]);
  const [videoPrompt, setVideoPrompt] = useState("");
  const [videoResult, setVideoResult] = useState<StudioVideoGenerateResponse | null>(null);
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
      toast(`Prompt enhanced from brand kit (${data.modelProvider})`, "success");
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

  const runGenerate = async (opts?: { seed?: number; prompt?: string; variations?: number }) => {
    const { data } = await api.post<StudioImageGenerateResponse>("/studio/generate-image", {
      clientId,
      brief,
      prompt: opts?.prompt ?? (prompt || undefined),
      aspectRatio: aspect,
      width: aspectPreset.w,
      height: aspectPreset.h,
      negativePrompt,
      style,
      seed: opts?.seed ?? (seed ? parseInt(seed, 10) : undefined),
      variationCount: opts?.variations ?? variations,
      brandOverlay,
      skipEnhance: !!(opts?.prompt ?? prompt),
      upscale,
      premium,
    });
    return data;
  };

  const generate = useMutation({
    mutationFn: () => runGenerate(),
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

  const generateVideo = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<StudioVideoGenerateResponse>("/studio/generate-video", {
        clientId,
        prompt: videoPrompt || prompt || brief,
        duration: 5,
        aspectRatio: aspect === "9:16" ? "9:16" : "16:9",
      });
      return data;
    },
    onSuccess: (data) => {
      setVideoResult(data);
      toast(`Video ready via ${data.videoProvider} — saved to library`, "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const images = result?.images?.length
    ? result.images
    : result
      ? [
          {
            assetId: result.assetId,
            url: result.url,
            thumbnailUrl: result.thumbnailUrl,
            caption: result.caption,
            altText: result.altText,
          },
        ]
      : [];

  return (
    <div className="grid gap-4 xl:grid-cols-[1fr_1.2fr]">
      <Panel className="space-y-3 p-4" data-testid="studio-image-panel">
        <p className="text-xs text-text-muted">
          Text models enhance prompts &amp; write captions — image providers render pixels.
          Chain: best available → Pollinations (always) → HF FLUX → Cloudflare. Saved to S3 + asset library.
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
            {enhance.isPending ? "Enhancing…" : "✨ Enhance prompt (brand)"}
          </Btn>
        </div>
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          rows={3}
          placeholder="Enhanced prompt (optional — auto-generated from brief + brand kit)"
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
            Style preset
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
        <label className="flex items-center gap-2 text-xs" title="Routes hero / text-in-image to paid models first">
          <input type="checkbox" checked={premium} onChange={(e) => setPremium(e.target.checked)} />
          HD / premium (Fal → Bedrock first — for hero banners &amp; text-in-image)
        </label>
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" checked={imageCompare} onChange={(e) => setImageCompare(e.target.checked)} />
          Compare image models side-by-side
        </label>
        {imageCompare && (
          <div className="flex flex-wrap gap-1">
            {["cloudflare", "fal", "pollinations", "bedrock", "huggingface"].map((p) => (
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
          <div
            className="rounded-card border border-status-red/40 bg-status-red/10 p-3 text-sm text-status-red"
            role="alert"
            data-testid="studio-image-error"
          >
            <strong>Generation failed:</strong> {error}
          </div>
        )}
      </Panel>

      <Panel title="AI Video" className="p-4 space-y-3">
        <p className="text-xs text-text-muted">
          Generate short video clips via Cloudflare (or Fal.ai). Saved to asset library.
        </p>
        <textarea
          value={videoPrompt}
          onChange={(e) => setVideoPrompt(e.target.value)}
          rows={2}
          placeholder="Video prompt — or uses image brief above"
          className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
          data-testid="studio-video-prompt"
        />
        <Btn
          onClick={() => generateVideo.mutate()}
          disabled={generateVideo.isPending || (!videoPrompt.trim() && !brief.trim() && !prompt.trim())}
          data-testid="studio-video-generate"
        >
          {generateVideo.isPending ? "Generating video…" : "Generate video (5s)"}
        </Btn>
        {videoResult && (
          <div className="space-y-2" data-testid="studio-video-result">
            <p className="text-xs text-text-muted">Provider: {videoResult.videoProvider}</p>
            <video src={videoResult.url} controls className="w-full rounded-card border border-border-hairline" />
            <Btn variant="ghost" size="sm" onClick={() => window.open(videoResult.url, "_blank")}>
              Open / download
            </Btn>
          </div>
        )}
      </Panel>

      <Panel className="p-4 xl:col-span-2">
        <h3 className="font-heading text-sm font-semibold">Preview</h3>
        {generate.isPending ? (
          <div className="mt-4 flex h-64 items-center justify-center rounded-card bg-navy-deep/50">
            <p className="animate-pulse text-sm text-text-muted">Rendering… (fallback chain active, up to 2 min)</p>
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
          <p className="mt-4 text-sm text-text-muted">Images appear here with per-image download &amp; actions.</p>
        ) : (
          <div className="mt-3 space-y-4" data-testid="studio-image-result">
            <AiModelBadge
              trace={result.trace}
              modelProvider={result.imageProvider}
              model={result.trace?.finalModel}
            />
            <div className={cn("grid gap-3", images.length > 1 ? "sm:grid-cols-2" : "max-w-lg")}>
              {result &&
                images.map((img, i) => (
                  <GeneratedImageCard
                    key={img.assetId || i}
                    image={img}
                    clientId={clientId}
                    result={result}
                    generatePending={generate.isPending}
                    onRegenerate={async (opts) => {
                      try {
                        const data = await runGenerate(opts);
                        setResult(data);
                        toast("Regenerated", "success");
                      } catch (e) {
                        toast(getErrorMessage(e), "error");
                      }
                    }}
                    onEditPrompt={(p) => {
                      setPrompt(p);
                      toast("Prompt loaded — edit and regenerate", "success");
                    }}
                    onUpscaled={(item) => {
                      setResult((prev) =>
                        prev
                          ? {
                              ...prev,
                              images: [...(prev.images || []), item],
                            }
                          : prev
                      );
                    }}
                  />
                ))}
            </div>
            {result.caption && (
              <>
                <p className="text-sm whitespace-pre-wrap">{result.caption}</p>
                <AiFeedbackBar
                  content={result.caption}
                  feature="studio"
                  prompt={prompt}
                  clientId={clientId}
                  trace={result.trace}
                />
              </>
            )}
            {images.length > 1 && (
              <Btn
                variant="ghost"
                size="sm"
                onClick={() =>
                  downloadImagesZip(images.map((i) => i.assetId).filter(Boolean))
                }
              >
                ZIP all variations
              </Btn>
            )}
            {result.providerAttempts?.some((a) => !a.ok) && (
              <details className="text-[11px] text-text-muted">
                <summary className="cursor-pointer">Provider fallback log</summary>
                <ul className="mt-1 space-y-1">
                  {result.providerAttempts.map((a) => (
                    <li key={a.provider}>
                      {a.provider}: {a.ok ? "✓" : a.error || "failed"}
                    </li>
                  ))}
                </ul>
              </details>
            )}
            <ContextUsedExpander contextUsed={result.contextUsed} />
          </div>
        )}
      </Panel>
    </div>
  );
}
