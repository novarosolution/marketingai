"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Reorder, useDragControls } from "framer-motion";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  AudienceSegment,
  EmailBlock,
  EmailBlockType,
  EmailCampaign,
  EmailWriteResponse,
  Paginated,
  SegmentPreview,
  SubjectLinesResponse,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { KpiCard } from "@/components/ui/kpi-card";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

const BLOCK_TYPES: EmailBlockType[] = ["header", "text", "button", "image", "divider"];
const TABS = ["Builder", "Audience", "Schedule", "Results"] as const;

function newBlock(type: EmailBlockType): EmailBlock {
  const defaults: Record<EmailBlockType, Record<string, string>> = {
    header: { text: "Email headline" },
    text: { content: "Hi {{name}},\n\nYour message here." },
    button: { label: "Learn more", url: "https://novaro.in" },
    image: { url: "", alt: "Image" },
    divider: {},
  };
  return { id: `e_${Date.now().toString(36)}`, type, props: defaults[type] };
}

function compilePreview(blocks: EmailBlock[]): string {
  return blocks
    .map((b) => {
      const p = b.props;
      switch (b.type) {
        case "header":
          return `<div style="background:#2A6BFF;color:#fff;padding:16px;text-align:center;font-weight:bold">${p.text}</div>`;
        case "text":
          return `<div style="padding:16px;white-space:pre-wrap">${p.content?.replace(/\n/g, "<br>")}</div>`;
        case "button":
          return `<div style="padding:16px;text-align:center"><a href="${p.url}" style="background:#2A6BFF;color:#fff;padding:10px 20px;border-radius:6px;text-decoration:none">${p.label}</a></div>`;
        case "image":
          return p.url ? `<div style="padding:12px;text-align:center"><img src="${p.url}" alt="${p.alt}" style="max-width:100%"/></div>` : "";
        case "divider":
          return `<hr style="margin:16px 24px;border-color:#e2e8f0"/>`;
        default:
          return "";
      }
    })
    .join("");
}

function BlockRow({
  block,
  selected,
  onSelect,
  onChange,
  onRemove,
}: {
  block: EmailBlock;
  selected: boolean;
  onSelect: () => void;
  onChange: (b: EmailBlock) => void;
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
        <button type="button" onPointerDown={(e) => controls.start(e)} className="cursor-grab text-text-muted">⠿</button>
        <button type="button" onClick={onSelect} className="flex-1 text-left capitalize text-sm">{block.type}</button>
        <button type="button" onClick={onRemove} className="text-xs text-status-red">✕</button>
      </div>
      {selected && (
        <div className="mt-2 space-y-2">
          {Object.entries(block.props).map(([k, v]) => (
            <textarea
              key={k}
              value={v}
              onChange={(e) =>
                onChange({ ...block, props: { ...block.props, [k]: e.target.value } })
              }
              placeholder={k}
              rows={k === "content" ? 4 : 1}
              className="w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm"
            />
          ))}
        </div>
      )}
    </Reorder.Item>
  );
}

export function EmailCampaignsPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<(typeof TABS)[number]>("Builder");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [subject, setSubject] = useState("");
  const [blocks, setBlocks] = useState<EmailBlock[]>([]);
  const [segmentId, setSegmentId] = useState("");
  const [scheduledAt, setScheduledAt] = useState("");
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null);
  const [writeGoal, setWriteGoal] = useState("");
  const [subjectVariants, setSubjectVariants] = useState<string[]>([]);

  const { data: campaigns, isLoading } = useQuery({
    queryKey: ["email-campaigns", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<EmailCampaign>>("/email-campaigns", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const { data: segments } = useQuery({
    queryKey: ["segments", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AudienceSegment>>("/segments", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const { data: segmentPreview } = useQuery({
    queryKey: ["segment-preview", segmentId],
    queryFn: async () => {
      const { data } = await api.get<SegmentPreview>(`/segments/${segmentId}/preview`);
      return data;
    },
    enabled: !!segmentId,
  });

  const load = useCallback((c: EmailCampaign) => {
    setSelectedId(c._id);
    setName(c.name);
    setSubject(c.subject);
    setBlocks(c.blocks?.length ? c.blocks : []);
    setSegmentId(c.segmentId ?? "");
    setScheduledAt(c.scheduledAt ? c.scheduledAt.slice(0, 16) : "");
    setSubjectVariants([]);
  }, []);

  useEffect(() => {
    if (campaigns?.length && !selectedId) load(campaigns[0]);
  }, [campaigns, selectedId, load]);

  const selected = campaigns?.find((c) => c._id === selectedId) ?? null;
  const previewHtml = useMemo(() => compilePreview(blocks), [blocks]);

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!selected) throw new Error("No campaign");
      const { data } = await api.patch<EmailCampaign>(`/email-campaigns/${selected._id}`, {
        name,
        subject,
        blocks,
        segmentId: segmentId || null,
        scheduledAt: scheduledAt ? new Date(scheduledAt).toISOString() : null,
        status: scheduledAt ? "scheduled" : "draft",
      });
      return data;
    },
    onSuccess: () => {
      toast("Campaign saved", "success");
      queryClient.invalidateQueries({ queryKey: ["email-campaigns", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const sendMutation = useMutation({
    mutationFn: async () => {
      if (!selected) throw new Error("No campaign");
      await saveMutation.mutateAsync();
      const { data } = await api.post(`/email-campaigns/${selected._id}/send`);
      return data;
    },
    onSuccess: (data: { sent: number; skipped: number }) => {
      toast(`Sent to ${data.sent} contacts`, "success");
      queryClient.invalidateQueries({ queryKey: ["email-campaigns", clientId] });
      setTab("Results");
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const writeMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<EmailWriteResponse>("/ai/email/write", {
        clientId,
        goal: writeGoal || `Email for ${name}`,
        tone: "professional",
      });
      return data;
    },
    onSuccess: (data) => {
      if (data.subject) setSubject(data.subject);
      if (data.blocks?.length) setBlocks(data.blocks as EmailBlock[]);
      toast("Email written", "success");
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const subjectsMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<SubjectLinesResponse>("/ai/email/subject-lines", {
        clientId,
        context: name,
        currentSubject: subject,
      });
      return data;
    },
    onSuccess: (data) => {
      setSubjectVariants(data.variants);
      toast("Subject variants ready", "success");
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<EmailCampaign>("/email-campaigns", {
        clientId,
        name: "New email campaign",
        subject: "Your subject line",
        blocks: [newBlock("header"), newBlock("text"), newBlock("button")],
        status: "draft",
      });
      return data;
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["email-campaigns", clientId] });
      load(data);
      toast("Campaign created", "success");
    },
    onError: (e) => toast(getErrorMessage(e)),
  });

  if (!clientId) {
    return <EmptyState title="No client selected" description="Pick a client for email campaigns." />;
  }

  const stats = selected?.stats;
  const openRate = stats && stats.sent ? ((stats.opens / stats.sent) * 100).toFixed(1) : "0";
  const clickRate = stats && stats.sent ? ((stats.clicks / stats.sent) * 100).toFixed(1) : "0";

  return (
    <div className="space-y-6" data-testid="email-campaigns-page">
      <Panel
        title="Email campaigns"
        subtitle="Block builder · segments · schedule · opens/clicks tracking"
        action={
          <div className="flex flex-wrap gap-2">
            <Btn variant="ghost" className="text-xs" onClick={() => createMutation.mutate()}>+ New</Btn>
            <Btn className="text-xs" onClick={() => saveMutation.mutate()} disabled={!selected}>Save</Btn>
            {selected?.status !== "sent" && (
              <Btn className="text-xs" data-testid="send-campaign-btn" onClick={() => sendMutation.mutate()} disabled={sendMutation.isPending || !segmentId}>
                {sendMutation.isPending ? "Sending…" : "Send now"}
              </Btn>
            )}
          </div>
        }
      >
        {isLoading ? (
          <PanelSkeleton />
        ) : !campaigns?.length ? (
          <EmptyState title="No campaigns" description="Create your first email campaign." action={<Btn onClick={() => createMutation.mutate()}>Create</Btn>} />
        ) : (
          <>
            <div className="mb-4 flex flex-wrap gap-2">
              {campaigns.map((c) => (
                <button
                  key={c._id}
                  type="button"
                  onClick={() => load(c)}
                  className={cn(
                    "rounded-full border px-3 py-1 text-xs",
                    selectedId === c._id ? "border-accent-cyan text-accent-cyan" : "border-border-hairline text-text-muted"
                  )}
                >
                  {c.name} · {c.status}
                </button>
              ))}
            </div>

            <div className="mb-4 flex gap-1 border-b border-border-hairline">
              {TABS.map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTab(t)}
                  className={cn(
                    "px-4 py-2 text-sm",
                    tab === t ? "border-b-2 border-accent-cyan text-accent-cyan" : "text-text-muted"
                  )}
                >
                  {t}
                </button>
              ))}
            </div>

            {tab === "Builder" && (
              <div className="grid gap-6 lg:grid-cols-2">
                <div>
                  <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Campaign name" className="mb-3 w-full rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-sm" />
                  <div className="mb-3 flex gap-2">
                    <input value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="Subject line" className="flex-1 rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-sm" data-testid="email-subject" />
                    <Btn variant="ghost" className="text-xs shrink-0" data-testid="subject-variants-btn" onClick={() => subjectsMutation.mutate()} disabled={subjectsMutation.isPending}>
                      ✨ 3 subjects
                    </Btn>
                  </div>
                  {subjectVariants.length > 0 && (
                    <ul className="mb-3 space-y-1">
                      {subjectVariants.map((v) => (
                        <li key={v}>
                          <button type="button" className="text-left text-xs text-accent-cyan hover:underline" onClick={() => setSubject(v)}>{v}</button>
                        </li>
                      ))}
                    </ul>
                  )}
                  <div className="mb-3 rounded-card border border-accent-royal/25 bg-accent-royal/5 p-3">
                    <input value={writeGoal} onChange={(e) => setWriteGoal(e.target.value)} placeholder="Write this email to…" className="mb-2 w-full rounded-card border border-border-hairline bg-navy-base/40 px-2 py-1.5 text-sm" />
                    <Btn variant="ghost" className="text-xs" data-testid="write-email-btn" onClick={() => writeMutation.mutate()} disabled={writeMutation.isPending}>
                      {writeMutation.isPending ? "Writing…" : "✨ Write this email"}
                    </Btn>
                  </div>
                  <div className="mb-2 flex flex-wrap gap-1">
                    {BLOCK_TYPES.map((t) => (
                      <Btn key={t} variant="ghost" className="text-[10px] px-2 py-1 capitalize" onClick={() => setBlocks((p) => [...p, newBlock(t)])}>+ {t}</Btn>
                    ))}
                  </div>
                  <Reorder.Group axis="y" values={blocks} onReorder={setBlocks} className="space-y-2">
                    {blocks.map((block) => (
                      <BlockRow
                        key={block.id}
                        block={block}
                        selected={selectedBlockId === block.id}
                        onSelect={() => setSelectedBlockId(block.id)}
                        onChange={(b) => setBlocks((p) => p.map((x) => (x.id === b.id ? b : x)))}
                        onRemove={() => setBlocks((p) => p.filter((x) => x.id !== block.id))}
                      />
                    ))}
                  </Reorder.Group>
                </div>
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase text-text-muted">Preview</p>
                  <div
                    className="overflow-hidden rounded-card-lg border border-border-hairline bg-white text-navy-deep"
                    dangerouslySetInnerHTML={{ __html: previewHtml }}
                  />
                </div>
              </div>
            )}

            {tab === "Audience" && (
              <div className="max-w-md space-y-4">
                <label className="block text-sm text-text-secondary">
                  Segment
                  <select
                    value={segmentId}
                    onChange={(e) => setSegmentId(e.target.value)}
                    className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-sm"
                    data-testid="segment-picker"
                  >
                    <option value="">Select segment…</option>
                    {segments?.map((s) => (
                      <option key={s._id} value={s._id}>{s.name}</option>
                    ))}
                  </select>
                </label>
                {segmentPreview && (
                  <div className="rounded-card border border-border-hairline p-4 text-sm">
                    <p className="font-semibold text-text-primary">{segmentPreview.count} recipients</p>
                    {segmentPreview.sampleEmails.length > 0 && (
                      <p className="mt-2 text-xs text-text-muted">Sample: {segmentPreview.sampleEmails.join(", ")}</p>
                    )}
                    <p className="mt-2 text-[11px] text-text-muted">Excludes unsubscribed contacts and those without marketing consent.</p>
                  </div>
                )}
              </div>
            )}

            {tab === "Schedule" && (
              <div className="max-w-md space-y-4">
                <label className="block text-sm text-text-secondary">
                  Schedule send (optional)
                  <input
                    type="datetime-local"
                    value={scheduledAt}
                    onChange={(e) => setScheduledAt(e.target.value)}
                    className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-sm"
                  />
                </label>
                <p className="text-xs text-text-muted">Leave empty and use Send now, or set a time and save as scheduled. Provider: configured via EMAIL_PROVIDER in backend (.env).</p>
              </div>
            )}

            {tab === "Results" && selected && (
              <div>
                <div className="grid gap-4 sm:grid-cols-4">
                  <KpiCard label="Sent" value={stats?.sent ?? 0} index={0} />
                  <KpiCard label="Opens" value={stats?.opens ?? 0} index={1} />
                  <KpiCard label="Open rate" value={parseFloat(openRate)} format={(n) => n.toFixed(1)} suffix="%" index={2} />
                  <KpiCard label="Click rate" value={parseFloat(clickRate)} format={(n) => n.toFixed(1)} suffix="%" index={3} />
                </div>
                <div className="mt-4 grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
                  <div><span className="text-text-muted">Clicks</span><p className="font-semibold">{stats?.clicks ?? 0}</p></div>
                  <div><span className="text-text-muted">Unsubs</span><p className="font-semibold">{stats?.unsub ?? 0}</p></div>
                  <div><span className="text-text-muted">Status</span><p className="font-semibold capitalize">{selected.status}</p></div>
                </div>
              </div>
            )}
          </>
        )}
      </Panel>
    </div>
  );
}
