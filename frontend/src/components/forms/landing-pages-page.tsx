"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Reorder, useDragControls } from "framer-motion";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { usePermissions } from "@/hooks/use-permissions";
import type {
  BlockType,
  ContextUsedSummary,
  LandingPage,
  LandingPageCopyResponse,
  LeadForm,
  PageBlock,
  Paginated,
} from "@/lib/types";
import { GrowPageShell } from "@/components/grow/grow-page-shell";
import { Panel } from "@/components/ui/panel";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { QueryError } from "@/components/ui/query-error";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { useConfirm } from "@/components/ui/modal";
import { LandingPageView } from "@/components/public/landing-page-view";
import { cn } from "@/lib/cn";

const BLOCK_TYPES: BlockType[] = ["hero", "text", "image", "form", "cta"];

function defaultProps(type: BlockType, formId?: string): Record<string, string> {
  switch (type) {
    case "hero":
      return { headline: "Headline", subheadline: "Subheadline", ctaText: "Get started" };
    case "text":
      return { content: "Your message here." };
    case "image":
      return { url: "", alt: "Image", caption: "" };
    case "form":
      return { formId: formId ?? "", headline: "Get in touch" };
    case "cta":
      return { headline: "Ready?", buttonText: "Contact us", buttonUrl: "#" };
    default:
      return {};
  }
}

function newBlock(type: BlockType, formId?: string): PageBlock {
  return {
    id: `b_${Date.now().toString(36)}`,
    type,
    props: defaultProps(type, formId),
  };
}

function BlockEditor({
  block,
  forms,
  onChange,
}: {
  block: PageBlock;
  forms: LeadForm[];
  onChange: (b: PageBlock) => void;
}) {
  const setProp = (key: string, value: string) =>
    onChange({ ...block, props: { ...block.props, [key]: value } });

  return (
    <div className="mt-2 space-y-2 border-t border-border-hairline pt-2">
      {Object.entries(block.props).map(([key, val]) => {
        if (key === "formId") {
          return (
            <select
              key={key}
              value={val}
              onChange={(e) => setProp(key, e.target.value)}
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
            >
              <option value="">Select form…</option>
              {forms.map((f) => (
                <option key={f._id} value={f._id}>
                  {f.name}
                </option>
              ))}
            </select>
          );
        }
        return (
          <input
            key={key}
            value={val}
            onChange={(e) => setProp(key, e.target.value)}
            placeholder={key}
            className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
          />
        );
      })}
    </div>
  );
}

function BlockRow({
  block,
  forms,
  selected,
  onSelect,
  onChange,
  onRemove,
}: {
  block: PageBlock;
  forms: LeadForm[];
  selected: boolean;
  onSelect: () => void;
  onChange: (b: PageBlock) => void;
  onRemove: () => void;
}) {
  const controls = useDragControls();

  return (
    <Reorder.Item
      value={block}
      dragListener={false}
      dragControls={controls}
      className={cn(
        "rounded-card border bg-navy-deep/50 p-3",
        selected ? "border-accent-cyan/50" : "border-border-hairline"
      )}
    >
      <div className="flex items-center gap-2">
        <button
          type="button"
          onPointerDown={(e) => controls.start(e)}
          className="cursor-grab touch-none px-1 text-text-muted"
        >
          ⠿
        </button>
        <button type="button" onClick={onSelect} className="flex-1 text-left capitalize">
          {block.type}
        </button>
        <button type="button" onClick={onRemove} className="text-xs text-status-red">
          Remove
        </button>
      </div>
      {selected && <BlockEditor block={block} forms={forms} onChange={onChange} />}
    </Reorder.Item>
  );
}

export function LandingPagesPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { canWrite, canManage } = usePermissions();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [blocks, setBlocks] = useState<PageBlock[]>([]);
  const [slug, setSlug] = useState("");
  const [published, setPublished] = useState(false);
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null);
  const [preview, setPreview] = useState(false);
  const [aiContextUsed, setAiContextUsed] = useState<ContextUsedSummary | null>(null);
  const [lastLandingAiOutput, setLastLandingAiOutput] = useState("");
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search, 300);

  const {
    data: pages,
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ["landing-pages", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<LandingPage>>("/landing-pages", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const filteredPages = useMemo(() => {
    if (!pages) return [];
    if (!debouncedSearch) return pages;
    const q = debouncedSearch.toLowerCase();
    return pages.filter(
      (p) => p.name.toLowerCase().includes(q) || p.slug.toLowerCase().includes(q)
    );
  }, [pages, debouncedSearch]);

  const { data: forms } = useQuery({
    queryKey: ["forms", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<LeadForm>>("/forms", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const loadPage = useCallback((page: LandingPage) => {
    setSelectedId(page._id);
    setBlocks(page.blocks);
    setSlug(page.slug);
    setPublished(page.published);
    setSelectedBlockId(null);
    setPreview(false);
  }, []);

  const selected = pages?.find((p) => p._id === selectedId) ?? null;

  useEffect(() => {
    if (pages?.length && !selectedId) {
      loadPage(pages[0]);
    }
  }, [pages, selectedId, loadPage]);

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!selected) return;
      const { data } = await api.patch<LandingPage>(`/landing-pages/${selected._id}`, {
        blocks,
        slug,
        published,
      });
      return data;
    },
    onSuccess: () => {
      toast("Landing page saved", "success");
      queryClient.invalidateQueries({ queryKey: ["landing-pages", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const aiMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<LandingPageCopyResponse>(
        "/ai/landing-pages/write-copy",
        {
          clientId,
          pageId: selected?._id,
          name: selected?.name,
          blockTypes: blocks.map((b) => b.type),
        }
      );
      return data;
    },
    onSuccess: (data) => {
      if (data.blocks.length) {
        setBlocks(
          data.blocks.map((b, i) => ({
            id: blocks[i]?.id ?? `b_ai_${i}`,
            type: b.type as BlockType,
            props: Object.fromEntries(
              Object.entries(b.props).map(([k, v]) => [k, String(v)])
            ),
          }))
        );
      }
      setAiContextUsed(data.contextUsed ?? null);
      setLastLandingAiOutput(
        data.blocks
          .map((b) => Object.values(b.props).filter(Boolean).join(" "))
          .filter(Boolean)
          .join("\n")
      );
      toast("AI copy applied to blocks", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const fid = forms?.[0]?._id;
      const { data } = await api.post<LandingPage>("/landing-pages", {
        clientId,
        name: "New landing page",
        slug: `page-${Date.now().toString(36).slice(-5)}`,
        blocks: [newBlock("hero"), newBlock("text"), newBlock("form", fid)],
        published: false,
        theme: {
          primaryColor: "#2A6BFF",
          background: "#060B18",
          accent: "#22D3FF",
          font: "sans",
          abVariant: "A",
        },
        formId: fid,
      });
      return data;
    },
    onSuccess: (data) => {
      toast("Page created", "success");
      queryClient.invalidateQueries({ queryKey: ["landing-pages", clientId] });
      loadPage(data);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const abVariantMutation = useMutation({
    mutationFn: async () => {
      if (!selected) throw new Error("No page selected");
      const variant = selected.theme.abVariant === "B" ? "A" : "B";
      const { data } = await api.post<LandingPage>("/landing-pages", {
        clientId,
        name: `${selected.name} (${variant})`,
        slug: `${slug}-${variant.toLowerCase()}`,
        blocks,
        published: false,
        theme: {
          ...selected.theme,
          abVariant: variant,
          abParentId: selected.theme.abParentId ?? selected._id,
        },
        formId: selected.formId,
      });
      return data;
    },
    onSuccess: (data) => {
      toast(`Variant ${data.theme.abVariant} created — edit and publish to test`, "success");
      queryClient.invalidateQueries({ queryKey: ["landing-pages", clientId] });
      loadPage(data);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: async (pageId: string) => {
      await api.delete(`/landing-pages/${pageId}`);
    },
    onSuccess: () => {
      toast("Page deleted", "success");
      setSelectedId(null);
      queryClient.invalidateQueries({ queryKey: ["landing-pages", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handleDelete = async () => {
    if (!selected) return;
    const ok = await confirm({
      title: "Delete landing page?",
      message: `"${selected.name}" at /p/${selected.slug} will be permanently removed.`,
      confirmLabel: "Delete",
      variant: "danger",
    });
    if (ok) deleteMutation.mutate(selected._id);
  };

  const previewPage: LandingPage | null =
    selected && preview ? { ...selected, blocks, slug, published } : null;

  const previewForm = forms?.find(
    (f) =>
      f._id ===
      (blocks.find((b) => b.type === "form")?.props.formId || selected?.formId)
  );

  return (
    <GrowPageShell
      testId="landing-pages-page"
      title="Landing pages"
      subtitle="Page list, public preview, edit, and basic A/B variants"
      action={
        canWrite ? (
          <div className="flex flex-wrap gap-2">
            <Btn variant="ghost" size="sm" onClick={() => createMutation.mutate()}>
              + New page
            </Btn>
            <Btn variant="ghost" size="sm" onClick={() => setPreview((p) => !p)} disabled={!selected}>
              {preview ? "Edit" : "Preview"}
            </Btn>
            {!preview && (
              <>
                <Btn
                  variant="ghost"
                  size="sm"
                  data-testid="page-ai-copy"
                  onClick={() => aiMutation.mutate()}
                  disabled={!selected || aiMutation.isPending}
                >
                  {aiMutation.isPending ? "Writing…" : "✨ Write copy"}
                </Btn>
                <Btn size="sm" onClick={() => saveMutation.mutate()} disabled={!selected}>
                  Save
                </Btn>
                {selected && !selected.theme.abParentId && (
                  <Btn
                    variant="ghost"
                    size="sm"
                    data-testid="page-ab-variant"
                    onClick={() => abVariantMutation.mutate()}
                    disabled={abVariantMutation.isPending}
                  >
                    Create B variant
                  </Btn>
                )}
              </>
            )}
            {canManage && selected && !preview && (
              <Btn variant="danger" size="sm" onClick={handleDelete}>
                Delete
              </Btn>
            )}
          </div>
        ) : undefined
      }
      toolbar={
        <ListToolbar
          search={search}
          onSearchChange={setSearch}
          searchPlaceholder="Search pages…"
          testId="landing-pages-search"
        />
      }
    >
      <Panel
        title={selected?.name ?? "Landing pages"}
        subtitle="Block-based pages · publish at /p/{slug}"
      >
        <ContextUsedExpander contextUsed={aiContextUsed} className="mb-4" />
        {lastLandingAiOutput && (
          <AiFeedbackBar content={lastLandingAiOutput} feature="generic" clientId={clientId} className="mb-4" />
        )}
        {isLoading ? (
          <PanelSkeleton />
        ) : isError ? (
          <QueryError onRetry={() => refetch()} />
        ) : !pages?.length ? (
          <EmptyState
            title="No landing pages"
            description="Create a page and publish it at /p/your-slug"
            action={canWrite ? <Btn onClick={() => createMutation.mutate()}>Create page</Btn> : undefined}
          />
        ) : preview && previewPage ? (
          <div
            className="rounded-card-lg border border-border-hairline overflow-hidden"
            data-testid="landing-page-preview"
          >
            <LandingPageView page={previewPage} form={previewForm ?? null} />
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <div>
              <div className="mb-3 flex flex-wrap gap-2">
                {filteredPages.map((p) => (
                  <button
                    key={p._id}
                    type="button"
                    onClick={() => loadPage(p)}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs transition-colors",
                      selected?._id === p._id
                        ? "border-accent-cyan text-accent-cyan"
                        : "border-border-hairline text-text-muted hover:border-accent-cyan/40"
                    )}
                  >
                    {p.name}
                    {p.theme.abVariant && (
                      <Badge variant="accent" size="sm">
                        {p.theme.abVariant}
                      </Badge>
                    )}
                    {p.published && (
                      <Badge variant="success" size="sm">
                        live
                      </Badge>
                    )}
                  </button>
                ))}
              </div>
              <div className="mb-3 flex flex-wrap items-center gap-3">
                <input
                  value={slug}
                  onChange={(e) => setSlug(e.target.value)}
                  placeholder="slug"
                  disabled={!canWrite}
                  className="rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
                />
                <label className="flex items-center gap-2 text-xs text-text-muted">
                  <input
                    type="checkbox"
                    checked={published}
                    disabled={!canWrite}
                    onChange={(e) => setPublished(e.target.checked)}
                  />
                  Published
                </label>
                {slug && (
                  <Link
                    href={`/p/${slug}`}
                    target="_blank"
                    className="text-xs text-accent-cyan hover:underline"
                    data-testid="landing-page-public-link"
                  >
                    Open /p/{slug}
                  </Link>
                )}
              </div>
              {canWrite && (
                <div className="mb-2 flex flex-wrap gap-1">
                  {BLOCK_TYPES.map((t) => (
                    <Btn
                      key={t}
                      variant="ghost"
                      className="text-[10px] px-2 py-1 capitalize"
                      onClick={() =>
                        setBlocks((prev) => [...prev, newBlock(t, forms?.[0]?._id)])
                      }
                    >
                      + {t}
                    </Btn>
                  ))}
                </div>
              )}
              <Reorder.Group axis="y" values={blocks} onReorder={setBlocks} className="space-y-2">
                {blocks.map((block) => (
                  <BlockRow
                    key={block.id}
                    block={block}
                    forms={forms ?? []}
                    selected={selectedBlockId === block.id}
                    onSelect={() => setSelectedBlockId(block.id)}
                    onChange={(b) =>
                      setBlocks((prev) => prev.map((x) => (x.id === b.id ? b : x)))
                    }
                    onRemove={() =>
                      setBlocks((prev) => prev.filter((x) => x.id !== block.id))
                    }
                  />
                ))}
              </Reorder.Group>
            </div>
            <div className="text-sm text-text-muted">
              <p className="font-semibold text-text-primary">A/B testing</p>
              <p className="mt-2 text-xs">
                Create a B variant to test alternate copy or layout. Each variant gets its own slug
                and can be published independently.
              </p>
              {selected?.theme.abParentId && (
                <p className="mt-2 text-xs text-accent-cyan">
                  This is variant {selected.theme.abVariant} of an A/B test.
                </p>
              )}
              <p className="mt-4 font-semibold text-text-primary">Block types</p>
              <ul className="mt-2 list-inside list-disc space-y-1 text-xs">
                <li><strong>Hero</strong> — headline, subheadline, CTA badge</li>
                <li><strong>Text</strong> — body paragraph</li>
                <li><strong>Image</strong> — URL, alt, caption</li>
                <li><strong>Form</strong> — linked lead form with DPDP consent</li>
                <li><strong>CTA</strong> — button link (e.g. WhatsApp)</li>
              </ul>
            </div>
          </div>
        )}
      </Panel>
    </GrowPageShell>
  );
}
