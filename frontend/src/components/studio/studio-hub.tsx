"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { Asset, BrandKit, FolderSummary, Paginated } from "@/lib/types";
import { AiPageShell } from "@/components/ai/ai-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";
import { STUDIO_TABS, type ContentKind } from "./studio-config";
import { StudioTextCreator } from "./studio-text-creator";
import { StudioImageCreator } from "./studio-image-creator";
import { StudioHistory } from "./studio-history";
import { StudioTemplates } from "./studio-templates";
import { FileUpload } from "./file-upload";

export function StudioHub() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<(typeof STUDIO_TABS)[number]>("Create");
  const [reuseDraft, setReuseDraft] = useState<{
    kind?: ContentKind;
    topic?: string;
    platform?: string;
    context?: string;
  } | null>(null);
  const [folder, setFolder] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [uploadFolder, setUploadFolder] = useState("general");
  const [kit, setKit] = useState<BrandKit | null>(null);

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
        params: { clientId, folder: uploadFolder },
        headers: { "Content-Type": "multipart/form-data" },
      });
      return data;
    },
    onSuccess: () => {
      toast("Uploaded to asset library", "success");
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

  if (!clientId) {
    return <EmptyState title="Select a client" description="Choose a client to open the AI Studio." />;
  }

  const activeKit = kit || brandKit;

  const applyTemplate = (settings: {
    kind?: ContentKind;
    topic?: string;
    platform?: string;
    context?: string;
  }) => {
    setReuseDraft(settings);
    setTab("Create");
    toast("Template applied — switch to Create tab", "success");
  };

  return (
    <AiPageShell
      testId="studio-page"
      title="AI Studio"
      subtitle="Brand-aware content and image creation — model picker, compare, templates, and export"
      toolbar={
        <div className="flex gap-1 overflow-x-auto rounded-full border border-border-hairline bg-navy-deep/60 p-0.5">
          {STUDIO_TABS.map((t) => (
            <button
              key={t}
              type="button"
              data-testid={`studio-tab-${t.toLowerCase().replace(/\s+/g, "-")}`}
              onClick={() => setTab(t)}
              className={cn(
                "shrink-0 rounded-full px-3 py-1.5 type-caption",
                tab === t ? "bg-accent-royal/20 text-text-primary" : "text-text-secondary"
              )}
            >
              {t}
            </button>
          ))}
        </div>
      }
    >
      {tab === "Create" && (
        <StudioTextCreator clientId={clientId} initialDraft={reuseDraft} onDraftConsumed={() => setReuseDraft(null)} />
      )}
      {tab === "Images" && <StudioImageCreator clientId={clientId} />}
      {tab === "History" && (
        <StudioHistory
          clientId={clientId}
          onReuse={(item) => {
            const out = item.outputData as { output?: string; kind?: string; platform?: string };
            setReuseDraft({
              kind: (item.contentType as ContentKind) || "social_caption",
              topic: out.output?.slice(0, 120) ?? "",
              platform: String(item.inputData?.platform ?? "ig"),
              context: "",
            });
            setTab("Create");
          }}
        />
      )}
      {tab === "Templates" && <StudioTemplates clientId={clientId} onApply={applyTemplate} />}

      {tab === "Library" && (
        <div className="grid gap-4 lg:grid-cols-[200px_1fr]">
          <Panel className="p-3">
            <p className="mb-2 text-xs font-semibold uppercase text-text-muted">Folders</p>
            <button type="button" onClick={() => setFolder(null)} className={cn("mb-1 w-full rounded-card px-2 py-1.5 text-left text-sm", !folder && "bg-accent-royal/15")}>
              All files
            </button>
            {folders?.map((f) => (
              <button key={f.folder} type="button" onClick={() => setFolder(f.folder)} className={cn("mb-1 flex w-full justify-between rounded-card px-2 py-1.5 text-left text-sm capitalize", folder === f.folder && "bg-accent-royal/15")}>
                {f.folder}
                <span className="text-[10px] text-text-muted">{f.count}</span>
              </button>
            ))}
          </Panel>
          <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search assets…" className="min-w-[180px] flex-1 rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm" />
              <input value={uploadFolder} onChange={(e) => setUploadFolder(e.target.value)} placeholder="Folder" className="w-28 rounded-card border border-border-hairline bg-navy-base/40 px-2 py-2 text-sm" />
            </div>
            <FileUpload onFile={(f) => uploadMutation.mutate(f)} disabled={uploadMutation.isPending} label={uploadMutation.isPending ? "Uploading…" : "Upload to asset library (S3)"} />
            {assetsLoading ? (
              <PanelSkeleton rows={6} />
            ) : !assets?.length ? (
              <EmptyState title="No assets" description="Upload files or generate images — they save here automatically." />
            ) : (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {assets.map((a) => (
                  <Panel key={a._id} className="overflow-hidden p-0">
                    <div className="flex aspect-video items-center justify-center bg-navy-deep/60">
                      {a.type === "image" ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img src={a.url} alt={a.name} className="h-full w-full object-cover" />
                      ) : (
                        <span className="text-3xl">{a.type === "video" ? "🎬" : "📄"}</span>
                      )}
                    </div>
                    <div className="p-2">
                      <p className="truncate text-xs font-medium">{a.name}</p>
                      <p className="text-[10px] capitalize text-text-muted">{a.folder} · {a.type}</p>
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
              <textarea value={activeKit.voice} onChange={(e) => setKit({ ...activeKit, voice: e.target.value })} rows={3} className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm" placeholder="Brand voice" />
              <Btn onClick={() => saveKitMutation.mutate()} disabled={saveKitMutation.isPending}>Save brand kit</Btn>
            </>
          )}
        </Panel>
      )}
    </AiPageShell>
  );
}
