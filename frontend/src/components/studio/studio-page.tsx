"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  Asset,
  BrandKit,
  FolderSummary,
  Paginated,
  StudioGenerateResponse,
  StudioImageGenerateResponse,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

const TABS = ["Library", "Brand Kit", "Content Studio", "AI Images"] as const;
const STUDIO_KINDS = [
  { id: "caption", label: "Captions", endpoint: "/ai/studio/caption", placeholder: "Post topic or product…" },
  { id: "ad_copy", label: "Ad copy", endpoint: "/ai/studio/ad-copy", placeholder: "Offer or campaign goal…" },
  { id: "blog_draft", label: "Blog draft", endpoint: "/ai/studio/blog-draft", placeholder: "Blog topic…" },
  { id: "repurpose", label: "Long → short", endpoint: "/ai/studio/repurpose", placeholder: "Paste long-form content…" },
] as const;

export function StudioPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);

  const [tab, setTab] = useState<(typeof TABS)[number]>("Library");
  const [folder, setFolder] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [uploadFolder, setUploadFolder] = useState("general");
  const [uploadTags, setUploadTags] = useState("");

  const [kit, setKit] = useState<BrandKit | null>(null);
  const [studioKind, setStudioKind] = useState<(typeof STUDIO_KINDS)[number]["id"]>("caption");
  const [studioTopic, setStudioTopic] = useState("");
  const [studioContext, setStudioContext] = useState("");
  const [studioOutput, setStudioOutput] = useState<StudioGenerateResponse | null>(null);
  const [imageBrief, setImageBrief] = useState("");
  const [imageResult, setImageResult] = useState<StudioImageGenerateResponse | null>(null);
  const [imageError, setImageError] = useState("");

  const { data: folders } = useQuery({
    queryKey: ["asset-folders", clientId],
    queryFn: async () => {
      const { data } = await api.get<FolderSummary[]>("/assets/folders", { params: { clientId } });
      return data;
    },
    enabled: !!clientId,
  });

  const { data: assets, isLoading: assetsLoading } = useQuery({
    queryKey: ["assets", clientId, folder, search],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Asset>>("/assets", {
        params: { clientId, folder: folder || undefined, q: search || undefined, pageSize: 60 },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Library",
  });

  const { data: brandKit, isLoading: kitLoading } = useQuery({
    queryKey: ["brand-kit", clientId],
    queryFn: async () => {
      const { data } = await api.get<BrandKit>("/brand-kits", { params: { clientId } });
      return data;
    },
    enabled: !!clientId,
  });

  useEffect(() => {
    if (brandKit) setKit(brandKit);
  }, [brandKit]);

  const uploadMutation = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      const { data } = await api.post<Asset>("/assets/upload", form, {
        params: { clientId, folder: uploadFolder, tags: uploadTags },
        headers: { "Content-Type": "multipart/form-data" },
      });
      return data;
    },
    onSuccess: () => {
      toast("Uploaded", "success");
      queryClient.invalidateQueries({ queryKey: ["assets", clientId] });
      queryClient.invalidateQueries({ queryKey: ["asset-folders", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const saveKitMutation = useMutation({
    mutationFn: async () => {
      if (!kit) return;
      const { data } = await api.put<BrandKit>("/brand-kits", kit, { params: { clientId } });
      return data;
    },
    onSuccess: () => {
      toast("Brand kit saved", "success");
      queryClient.invalidateQueries({ queryKey: ["brand-kit", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const imageMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<StudioImageGenerateResponse>("/ai/studio/generate-image", {
        clientId,
        brief: imageBrief,
        width: 1024,
        height: 1024,
      });
      return data;
    },
    onSuccess: (data) => {
      setImageResult(data);
      setImageError("");
      toast(`Image ready via ${data.imageProvider}`, "success");
      queryClient.invalidateQueries({ queryKey: ["assets", clientId] });
      queryClient.invalidateQueries({ queryKey: ["asset-folders", clientId] });
      setTab("Library");
      setFolder("ai-generated");
    },
    onError: (e) => {
      const msg = getErrorMessage(e);
      setImageError(msg);
      setImageResult(null);
      toast(msg, "error");
    },
  });

  const studioMutation = useMutation({
    mutationFn: async () => {
      const kind = STUDIO_KINDS.find((k) => k.id === studioKind)!;
      const body = {
        clientId,
        kind: studioKind,
        topic: studioTopic,
        context: studioContext,
        longForm: studioKind === "repurpose" ? studioContext : undefined,
        platform: "ig",
      };
      const { data } = await api.post<StudioGenerateResponse>(kind.endpoint, body);
      return data;
    },
    onSuccess: (data) => {
      setStudioOutput(data);
      toast("Generated", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const onFilePick = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) uploadMutation.mutate(file);
      e.target.value = "";
    },
    [uploadMutation]
  );

  if (!clientId) {
    return <EmptyState title="Select a client" description="Choose a client to open the studio." />;
  }

  const activeKit = kit || brandKit;

  return (
    <div className="space-y-4">
      <div className="flex gap-1 rounded-card border border-border-hairline p-1">
        {TABS.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={cn(
              "rounded-card px-3 py-1.5 text-sm",
              tab === t ? "bg-accent-royal/20 text-text-primary" : "text-text-secondary"
            )}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "Library" && (
        <div className="grid gap-4 lg:grid-cols-[200px_1fr]">
          <Panel className="p-3">
            <p className="mb-2 text-xs font-semibold uppercase text-text-muted">Folders</p>
            <button
              type="button"
              onClick={() => setFolder(null)}
              className={cn(
                "mb-1 w-full rounded-card px-2 py-1.5 text-left text-sm",
                !folder && "bg-accent-royal/15"
              )}
            >
              All files
            </button>
            {folders?.map((f) => (
              <button
                key={f.folder}
                type="button"
                onClick={() => setFolder(f.folder)}
                className={cn(
                  "mb-1 flex w-full items-center justify-between rounded-card px-2 py-1.5 text-left text-sm",
                  folder === f.folder && "bg-accent-royal/15"
                )}
              >
                <span className="capitalize">{f.folder}</span>
                <span className="text-[10px] text-text-muted">{f.count}</span>
              </button>
            ))}
          </Panel>

          <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name, tags, folder…"
                className="flex-1 min-w-[180px] rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
              />
              <input
                value={uploadFolder}
                onChange={(e) => setUploadFolder(e.target.value)}
                placeholder="Upload folder"
                className="w-32 rounded-card border border-border-hairline bg-navy-base/40 px-2 py-2 text-sm"
              />
              <input
                value={uploadTags}
                onChange={(e) => setUploadTags(e.target.value)}
                placeholder="tags, comma"
                className="w-32 rounded-card border border-border-hairline bg-navy-base/40 px-2 py-2 text-sm"
              />
              <input ref={fileRef} type="file" className="hidden" onChange={onFilePick} />
              <Btn onClick={() => fileRef.current?.click()} disabled={uploadMutation.isPending}>
                {uploadMutation.isPending ? "Uploading…" : "Upload"}
              </Btn>
            </div>

            {assetsLoading ? (
              <PanelSkeleton rows={6} />
            ) : !assets?.length ? (
              <EmptyState title="No assets" description="Upload images, videos, or documents." />
            ) : (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {assets.map((a) => (
                  <Panel key={a._id} className="overflow-hidden p-0">
                    <div className="aspect-video bg-navy-deep/60 flex items-center justify-center">
                      {a.type === "image" ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img src={a.url} alt={a.name} className="h-full w-full object-cover" />
                      ) : (
                        <span className="text-3xl">{a.type === "video" ? "🎬" : "📄"}</span>
                      )}
                    </div>
                    <div className="p-2">
                      <p className="truncate text-xs font-medium">{a.name}</p>
                      <p className="text-[10px] capitalize text-text-muted">
                        {a.folder} · {a.type}
                      </p>
                      {a.tags?.length ? (
                        <p className="mt-1 text-[10px] text-accent-cyan">{a.tags.join(", ")}</p>
                      ) : null}
                    </div>
                  </Panel>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "Brand Kit" && (
        <Panel className="space-y-4 p-4">
          {kitLoading || !activeKit ? (
            <PanelSkeleton rows={5} />
          ) : (
            <>
              <div>
                <label className="text-xs text-text-muted">Brand voice</label>
                <textarea
                  value={activeKit.voice}
                  onChange={(e) => setKit({ ...activeKit, voice: e.target.value })}
                  rows={3}
                  className="mt-1 w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold text-text-muted">Colors</p>
                <div className="flex flex-wrap gap-3">
                  {activeKit.colors.map((c, i) => (
                    <div key={i} className="flex items-center gap-2">
                      <input
                        type="color"
                        value={c.hex}
                        onChange={(e) => {
                          const colors = [...activeKit.colors];
                          colors[i] = { ...c, hex: e.target.value };
                          setKit({ ...activeKit, colors });
                        }}
                        className="h-8 w-8 cursor-pointer rounded border-0"
                      />
                      <input
                        value={c.name}
                        onChange={(e) => {
                          const colors = [...activeKit.colors];
                          colors[i] = { ...c, name: e.target.value };
                          setKit({ ...activeKit, colors });
                        }}
                        className="w-24 rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
                      />
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold text-text-muted">Fonts</p>
                {activeKit.fonts.map((f, i) => (
                  <div key={i} className="mb-2 flex gap-2">
                    <input
                      value={f.role}
                      onChange={(e) => {
                        const fonts = [...activeKit.fonts];
                        fonts[i] = { ...f, role: e.target.value };
                        setKit({ ...activeKit, fonts });
                      }}
                      className="w-24 rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-xs"
                    />
                    <input
                      value={f.family}
                      onChange={(e) => {
                        const fonts = [...activeKit.fonts];
                        fonts[i] = { ...f, family: e.target.value };
                        setKit({ ...activeKit, fonts });
                      }}
                      className="flex-1 rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1 text-sm"
                    />
                  </div>
                ))}
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold text-text-muted">Logos (URL)</p>
                {activeKit.logos.map((l, i) => (
                  <input
                    key={i}
                    value={l.url}
                    onChange={(e) => {
                      const logos = [...activeKit.logos];
                      logos[i] = { ...l, url: e.target.value };
                      setKit({ ...activeKit, logos });
                    }}
                    placeholder="Logo URL"
                    className="mb-2 w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
                  />
                ))}
              </div>
              <Btn onClick={() => saveKitMutation.mutate()} disabled={saveKitMutation.isPending}>
                Save brand kit
              </Btn>
            </>
          )}
        </Panel>
      )}

      {tab === "AI Images" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Panel className="space-y-3 p-4" data-testid="studio-image-panel">
            <p className="text-xs text-text-muted">
              Uses your client brand profile for prompt + caption. Tries Bedrock Titan first, then
              Pollinations (free), then Hugging Face / Cloudflare.
            </p>
            <textarea
              value={imageBrief}
              onChange={(e) => setImageBrief(e.target.value)}
              rows={4}
              placeholder="Describe the image — e.g. Ayurvedic wellness clinic Instagram post, warm tones, doctor with herbs…"
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
              data-testid="studio-image-brief"
            />
            <Btn
              onClick={() => imageMutation.mutate()}
              disabled={imageMutation.isPending || !imageBrief.trim()}
              data-testid="studio-image-generate"
            >
              {imageMutation.isPending ? "Generating image…" : "Generate image"}
            </Btn>
            {imageError ? (
              <div
                className="rounded-card border border-status-red/40 bg-status-red/10 p-3 text-sm text-status-red"
                role="alert"
                data-testid="studio-image-error"
              >
                {imageError}
              </div>
            ) : null}
          </Panel>
          <Panel className="p-4">
            <h3 className="font-heading text-sm font-semibold">Preview</h3>
            {!imageResult && !imageMutation.isPending ? (
              <p className="mt-4 text-sm text-text-muted">Generated images appear here with provider info.</p>
            ) : imageMutation.isPending ? (
              <div className="mt-4 flex h-64 items-center justify-center rounded-card bg-navy-deep/50">
                <p className="animate-pulse text-sm text-text-muted">Rendering… (up to 2 min)</p>
              </div>
            ) : imageResult ? (
              <div className="mt-3 space-y-3" data-testid="studio-image-result">
                <div className="overflow-hidden rounded-card border border-border-hairline">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={imageResult.url}
                    alt={imageResult.altText || imageResult.caption || "AI generated"}
                    className="w-full object-cover"
                  />
                </div>
                <p className="text-xs text-accent-cyan">
                  Rendered by <strong>{imageResult.imageProvider}</strong>
                  {imageResult.providerAttempts?.length ? (
                    <span className="text-text-muted">
                      {" "}
                      (after {imageResult.providerAttempts.filter((a) => !a.ok).length} fallback
                      {imageResult.providerAttempts.filter((a) => !a.ok).length === 1 ? "" : "s"})
                    </span>
                  ) : null}
                </p>
                {imageResult.providerAttempts?.some((a) => !a.ok) ? (
                  <ul className="space-y-1 text-[11px] text-text-muted">
                    {imageResult.providerAttempts
                      .filter((a) => !a.ok)
                      .map((a) => (
                        <li key={a.provider}>
                          {a.provider}: {a.error || "skipped"}
                        </li>
                      ))}
                  </ul>
                ) : null}
                {imageResult.caption ? (
                  <p className="text-sm whitespace-pre-wrap">{imageResult.caption}</p>
                ) : null}
                {imageResult.altText ? (
                  <p className="text-xs text-text-muted">Alt: {imageResult.altText}</p>
                ) : null}
                <ContextUsedExpander contextUsed={imageResult.contextUsed} />
              </div>
            ) : null}
          </Panel>
        </div>
      )}

      {tab === "Content Studio" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Panel className="space-y-3 p-4">
            <p className="text-xs text-text-muted">
              AI uses your brand kit voice, colors, and client context automatically.
            </p>
            <div className="flex flex-wrap gap-2">
              {STUDIO_KINDS.map((k) => (
                <button
                  key={k.id}
                  type="button"
                  onClick={() => setStudioKind(k.id)}
                  className={cn(
                    "rounded-full border px-3 py-1 text-xs",
                    studioKind === k.id
                      ? "border-accent-cyan bg-accent-cyan/15"
                      : "border-border-hairline"
                  )}
                >
                  {k.label}
                </button>
              ))}
            </div>
            <input
              value={studioTopic}
              onChange={(e) => setStudioTopic(e.target.value)}
              placeholder={STUDIO_KINDS.find((k) => k.id === studioKind)?.placeholder}
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
            />
            <textarea
              value={studioContext}
              onChange={(e) => setStudioContext(e.target.value)}
              rows={studioKind === "repurpose" ? 8 : 3}
              placeholder={
                studioKind === "repurpose"
                  ? "Paste blog, transcript, or long caption…"
                  : "Extra context (audience, CTA, offer)…"
              }
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
            />
            <Btn
              onClick={() => studioMutation.mutate()}
              disabled={studioMutation.isPending || (!studioTopic.trim() && !studioContext.trim())}
            >
              {studioMutation.isPending ? "Generating…" : "Generate with AI"}
            </Btn>
          </Panel>
          <Panel className="p-4">
            <h3 className="font-heading text-sm font-semibold">Output</h3>
            {!studioOutput ? (
              <p className="mt-4 text-sm text-text-muted">Results appear here.</p>
            ) : (
              <div className="mt-3 space-y-3">
                <div className="rounded-card border border-border-hairline bg-navy-deep/50 p-3">
                  <p className="whitespace-pre-wrap text-sm">{studioOutput.output}</p>
                </div>
                {studioOutput.variants?.map((v, i) => (
                  <div
                    key={i}
                    className="rounded-card border border-border-hairline/60 bg-navy-deep/30 p-2 text-xs"
                  >
                    <p className="mb-1 text-[10px] text-text-muted">Variant {i + 1}</p>
                    <p className="whitespace-pre-wrap">{v}</p>
                  </div>
                ))}
                <ContextUsedExpander contextUsed={studioOutput.contextUsed} />
              </div>
            )}
          </Panel>
        </div>
      )}
    </div>
  );
}
