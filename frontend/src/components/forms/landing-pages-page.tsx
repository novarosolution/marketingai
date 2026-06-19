"use client";

import { useCallback, useEffect, useState } from "react";
import { Reorder, useDragControls } from "framer-motion";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  BlockType,
  LandingPage,
  LandingPageCopyResponse,
  LeadForm,
  PageBlock,
  Paginated,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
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
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [blocks, setBlocks] = useState<PageBlock[]>([]);
  const [slug, setSlug] = useState("");
  const [published, setPublished] = useState(false);
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null);
  const [preview, setPreview] = useState(false);

  const { data: pages, isLoading } = useQuery({
    queryKey: ["landing-pages", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<LandingPage>>("/landing-pages", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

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
    onError: (e) => toast(getErrorMessage(e)),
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
      toast("AI copy applied to blocks", "success");
    },
    onError: (e) => toast(getErrorMessage(e)),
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
        theme: { primaryColor: "#2A6BFF", background: "#060B18", accent: "#22D3FF", font: "sans" },
        formId: fid,
      });
      return data;
    },
    onSuccess: (data) => {
      toast("Page created", "success");
      queryClient.invalidateQueries({ queryKey: ["landing-pages", clientId] });
      loadPage(data);
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const previewPage: LandingPage | null =
    selected && preview
      ? { ...selected, blocks, slug, published }
      : null;

  const previewForm = forms?.find(
    (f) =>
      f._id ===
      (blocks.find((b) => b.type === "form")?.props.formId || selected?.formId)
  );

  if (!clientId) {
    return (
      <EmptyState title="No client selected" description="Pick a client to build landing pages." />
    );
  }

  return (
    <div className="space-y-6" data-testid="landing-pages-page">
      <Panel
        title="Landing page builder"
        subtitle="Block-based pages · publish at /p/{slug}"
        action={
          <div className="flex flex-wrap gap-2">
            <Btn variant="ghost" className="text-xs" onClick={() => createMutation.mutate()}>
              + New page
            </Btn>
            <Btn
              variant="ghost"
              className="text-xs"
              onClick={() => setPreview((p) => !p)}
            >
              {preview ? "Edit" : "Preview"}
            </Btn>
            <Btn
              variant="ghost"
              className="text-xs"
              data-testid="page-ai-copy"
              onClick={() => aiMutation.mutate()}
              disabled={!selected || aiMutation.isPending}
            >
              {aiMutation.isPending ? "Writing…" : "✨ Write copy"}
            </Btn>
            <Btn className="text-xs" onClick={() => saveMutation.mutate()} disabled={!selected}>
              Save
            </Btn>
          </div>
        }
      >
        {isLoading ? (
          <PanelSkeleton />
        ) : !pages?.length ? (
          <EmptyState
            title="No landing pages"
            description="Create a page and publish it at /p/your-slug"
            action={<Btn onClick={() => createMutation.mutate()}>Create page</Btn>}
          />
        ) : preview && previewPage ? (
          <div className="rounded-card-lg border border-border-hairline overflow-hidden">
            <LandingPageView page={previewPage} form={previewForm ?? null} />
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <div>
              <div className="mb-3 flex flex-wrap gap-2">
                {pages.map((p) => (
                  <button
                    key={p._id}
                    type="button"
                    onClick={() => loadPage(p)}
                    className={cn(
                      "rounded-full border px-3 py-1 text-xs",
                      selected?._id === p._id
                        ? "border-accent-cyan text-accent-cyan"
                        : "border-border-hairline text-text-muted"
                    )}
                  >
                    {p.name}
                  </button>
                ))}
              </div>
              <div className="mb-3 flex flex-wrap items-center gap-3">
                <input
                  value={slug}
                  onChange={(e) => setSlug(e.target.value)}
                  placeholder="slug"
                  className="rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
                />
                <label className="flex items-center gap-2 text-xs text-text-muted">
                  <input
                    type="checkbox"
                    checked={published}
                    onChange={(e) => setPublished(e.target.checked)}
                  />
                  Published
                </label>
                {published && slug && (
                  <Link
                    href={`/p/${slug}`}
                    target="_blank"
                    className="text-xs text-accent-cyan hover:underline"
                  >
                    Open /p/{slug}
                  </Link>
                )}
              </div>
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
              <p className="font-semibold text-text-primary">Block types</p>
              <ul className="mt-2 list-inside list-disc space-y-1 text-xs">
                <li><strong>Hero</strong> — headline, subheadline, CTA badge</li>
                <li><strong>Text</strong> — body paragraph</li>
                <li><strong>Image</strong> — URL, alt, caption</li>
                <li><strong>Form</strong> — linked lead form with DPDP consent</li>
                <li><strong>CTA</strong> — button link (e.g. WhatsApp)</li>
              </ul>
              <p className="mt-4 text-xs">
                Exit-intent popups use the linked form&apos;s settings (enable in Form builder).
              </p>
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}
