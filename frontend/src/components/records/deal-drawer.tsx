"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { usePermissions } from "@/hooks/use-permissions";
import type {
  Activity,
  Deal,
  DealInvoiceHandoff,
  DealPredictionItem,
  DealSummarizeResponse,
  DealsPredictionResponse,
  Paginated,
  Pipeline,
} from "@/lib/types";
import { formatINR, formatShortDate } from "@/lib/format";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { ActivityTimeline } from "@/components/ui/activity-timeline";
import { InlineEditField } from "@/components/ui/inline-edit-field";
import { TextAreaField } from "@/components/ui/form-field";
import { QueryError } from "@/components/ui/query-error";
import { PredictionCard } from "@/components/predictions/prediction-card";
import { AiResultMeta } from "@/components/ai/ai-result-meta";
import { RecordDetailShell } from "@/components/records/record-detail-shell";
import {
  AiSafetyNote,
  DetailFieldGrid,
  DetailSection,
  RelatedRecordLink,
  type RecordDetailTab,
} from "@/components/records/record-detail-primitives";
import { DealStatusBadge } from "@/components/ui/status-badge";
import { cn } from "@/lib/cn";

export function DealDrawer({
  deal,
  open,
  onClose,
  onMarkWon,
  onMarkLost,
  pipeline,
  loading,
}: {
  deal: Deal | null;
  open: boolean;
  onClose: () => void;
  onMarkWon: (deal: Deal) => void;
  onMarkLost: (deal: Deal) => void;
  pipeline?: Pipeline | null;
  loading?: boolean;
}) {
  const router = useRouter();
  const { toast } = useToast();
  const { canManage, canWrite } = usePermissions();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<RecordDetailTab>("overview");
  const [aiResult, setAiResult] = useState<DealSummarizeResponse | null>(null);
  const [noteBody, setNoteBody] = useState("");

  useEffect(() => {
    if (open) {
      setTab("overview");
      setAiResult(null);
    }
  }, [open, deal?._id]);

  const { data: activities, isLoading: activitiesLoading } = useQuery({
    queryKey: ["deal-activities", deal?._id, deal?.contactId],
    queryFn: async () => {
      if (!deal?.contactId) return [];
      const { data } = await api.get<Paginated<Activity>>("/activities", {
        params: { contactId: deal.contactId, pageSize: 30 },
      });
      return data.items;
    },
    enabled: open && !!deal?.contactId,
  });

  const { data: dealPrediction, isLoading: predictionLoading } = useQuery({
    queryKey: ["predictions", "deals", deal?.clientId],
    queryFn: async () => {
      const { data } = await api.get<DealsPredictionResponse>("/predictions/deals", {
        params: { clientId: deal!.clientId, includeNarrative: true },
      });
      return data.items.find((i) => i.entityId === deal!._id) ?? null;
    },
    enabled: open && !!deal,
  });

  const patchDeal = useMutation({
    mutationFn: async (patch: Record<string, unknown>) => {
      const { data } = await api.patch<Deal>(`/deals/${deal!._id}`, patch);
      return data;
    },
    onSuccess: () => {
      toast("Deal updated", "success");
      queryClient.invalidateQueries({ queryKey: ["deals"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const stageMutation = useMutation({
    mutationFn: async (stage: string) => {
      const { data } = await api.patch<Deal>(`/deals/${deal!._id}`, { stage });
      return data;
    },
    onSuccess: () => {
      toast("Stage updated", "success");
      queryClient.invalidateQueries({ queryKey: ["deals"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const logNote = useMutation({
    mutationFn: async (body: string) => {
      if (!deal?.contactId) throw new Error("Link a contact to log activity");
      await api.post("/activities", {
        contactId: deal.contactId,
        type: "note",
        body: `[Deal: ${deal.title}] ${body}`,
      });
    },
    onSuccess: () => {
      toast("Note logged on contact timeline", "success");
      setNoteBody("");
      queryClient.invalidateQueries({ queryKey: ["deal-activities", deal?._id] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const summarizeMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<DealSummarizeResponse>("/ai/crm/summarize-deal", {
        dealId: deal!._id,
      });
      return data;
    },
    onSuccess: (data) => {
      setAiResult(data);
      toast("AI summary ready — review before acting", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const invoice = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<DealInvoiceHandoff>(
        `/deals/${deal!._id}/create-invoice`
      );
      return data;
    },
    onSuccess: (data) => {
      toast(`Invoice ${data.invoiceNumber} created (draft)`, "success");
      queryClient.invalidateQueries({ queryKey: ["deals"] });
      router.push("/invoices");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (!deal && !loading) return null;

  const stages = pipeline?.stages ?? (deal ? [deal.stage] : []);
  const timelineItems = (activities ?? []).map((a) => ({
    id: a._id,
    type: a.type,
    at: a.at,
    body: a.body,
    by: a.by,
  }));

  const tabs = [
    { id: "overview" as const, label: "Overview" },
    { id: "activity" as const, label: "Activity", badge: activities?.length },
    { id: "ai" as const, label: "AI" },
    { id: "related" as const, label: "Related" },
  ];

  return (
    <RecordDetailShell
      open={open}
      onClose={onClose}
      title={deal?.title ?? "Deal"}
      subtitle={
        deal
          ? `${formatINR(deal.value, true)} · ${deal.stage}${deal.contactName ? ` · ${deal.contactName}` : ""}`
          : undefined
      }
      testId="deal-drawer"
      loading={loading || !deal}
      headerMeta={
        deal && (
          <>
            <DealStatusBadge status={deal.status} rotting={deal.isRotting} />
            <span className="rounded-full border border-border-hairline bg-navy-deep/50 px-2 py-0.5 type-micro normal-case tracking-normal text-text-muted">
              {deal.probability}% prob
            </span>
            {deal.isRotting && deal.status === "open" && (
              <span className="rounded-full border border-status-amber/40 bg-status-amber/10 px-2 py-0.5 type-micro normal-case tracking-normal text-status-amber">
                {deal.daysStale}d stale
              </span>
            )}
          </>
        )
      }
      headerActions={
        deal && canWrite && deal.status === "open" ? (
          <>
            <Btn variant="primary" className="text-xs" onClick={() => onMarkWon(deal)}>
              Won
            </Btn>
            <Btn variant="ghost" className="text-xs" onClick={() => onMarkLost(deal)}>
              Lost
            </Btn>
          </>
        ) : deal ? (
          <Btn
            variant="ghost"
            className="hidden text-xs sm:inline-flex"
            disabled={summarizeMutation.isPending}
            onClick={() => {
              setTab("ai");
              summarizeMutation.mutate();
            }}
          >
            AI
          </Btn>
        ) : undefined
      }
      tabs={tabs}
      activeTab={tab}
      onTabChange={setTab}
      panels={{
        overview: deal ? (
          <div className="space-y-5">
            {deal.isRotting && (
              <p className="rounded-card border border-status-amber/30 bg-status-amber/10 px-3 py-2 type-caption text-status-amber">
                Rotting — {deal.daysStale ?? 0} days in stage without movement
              </p>
            )}

            {deal.status === "open" && stages.length > 0 && (
              <DetailSection title="Pipeline stage">
                <div className="flex flex-wrap gap-1.5">
                  {stages.map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => stageMutation.mutate(s)}
                      disabled={stageMutation.isPending}
                      className={cn(
                        "rounded-full border border-border-hairline px-2.5 py-1 type-micro normal-case tracking-normal",
                        deal.stage === s
                          ? "bg-accent-royal/15 text-accent-cyan ring-2 ring-accent-cyan/40"
                          : "text-text-muted hover:text-text-secondary"
                      )}
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </DetailSection>
            )}

            <DetailFieldGrid>
              <InlineEditField
                label="Title"
                value={deal.title}
                onSave={(title) => patchDeal.mutate({ title })}
                disabled={!canWrite}
              />
              <InlineEditField
                label="Value (₹)"
                value={String(deal.value)}
                type="number"
                onSave={(v) => patchDeal.mutate({ value: Number(v) || 0 })}
                disabled={!canWrite}
              />
              <InlineEditField
                label="Expected close"
                value={deal.expectedClose ? deal.expectedClose.slice(0, 10) : ""}
                type="date"
                onSave={(expectedClose) =>
                  patchDeal.mutate({ expectedClose: expectedClose || null })
                }
                disabled={!canWrite}
                placeholder="Set close date…"
              />
              <div className="space-y-1">
                <p className="type-label text-text-secondary">Weighted</p>
                <p className="type-data font-medium text-accent-cyan">
                  {formatINR(Math.round((deal.value * deal.probability) / 100), true)}
                </p>
              </div>
            </DetailFieldGrid>

            {predictionLoading ? (
              <PanelSkeleton rows={3} />
            ) : dealPrediction ? (
              <DetailSection title="Win prediction">
                <PredictionCard
                  prediction={dealPrediction as DealPredictionItem}
                  clientId={deal.clientId}
                  entityId={deal._id}
                />
              </DetailSection>
            ) : null}

            {deal.lostReason && (
              <DetailSection title="Lost reason">
                <p className="type-body text-text-muted">{deal.lostReason}</p>
              </DetailSection>
            )}

            {deal.contactId && (
              <DetailSection title="Log note">
                <TextAreaField
                  label="Note (saved to contact timeline)"
                  name="deal-note"
                  value={noteBody}
                  onChange={(e) => setNoteBody(e.target.value)}
                  rows={2}
                  placeholder="Follow-up notes, objections, next steps…"
                />
                <Btn
                  variant="ghost"
                  className="mt-2 text-xs"
                  disabled={!noteBody.trim() || logNote.isPending}
                  onClick={() => logNote.mutate(noteBody.trim())}
                >
                  Save note
                </Btn>
              </DetailSection>
            )}

            {canManage && deal.status === "won" && !deal.invoiceId && (
              <Btn
                data-testid="create-invoice-from-deal"
                disabled={invoice.isPending}
                onClick={() => invoice.mutate()}
              >
                Create invoice from deal
              </Btn>
            )}
          </div>
        ) : null,
        activity: (
          <>
            {!deal?.contactId ? (
              <EmptyState
                title="No contact linked"
                description="Link a contact to see their activity timeline here."
                className="py-8"
              />
            ) : (
              <ActivityTimeline
                items={timelineItems}
                loading={activitiesLoading}
                emptyMessage="No activity on the linked contact yet."
              />
            )}
          </>
        ),
        ai: (
          <>
            <AiSafetyNote />
            {summarizeMutation.isPending ? (
              <PanelSkeleton rows={4} />
            ) : summarizeMutation.isError ? (
              <QueryError message="Could not generate summary." onRetry={() => summarizeMutation.mutate()} />
            ) : aiResult ? (
              <div className="space-y-3" data-testid="deal-ai-summary">
                <p className="type-body text-text-secondary">{aiResult.summary}</p>
                <DetailSection title="Suggested next step">
                  <p className="type-body text-text-primary">{aiResult.nextStep}</p>
                </DetailSection>
                <AiResultMeta
                  contextUsed={aiResult.contextUsed}
                  feedback={{
                    content: `${aiResult.summary}\n\nNext step: ${aiResult.nextStep}`,
                    feature: "crm_summarize",
                    clientId: deal?.clientId,
                  }}
                />
              </div>
            ) : (
              <EmptyState
                title="No AI summary yet"
                description="Get a deal summary and recommended next step."
                action={
                  <Btn variant="ghost" className="text-xs" onClick={() => summarizeMutation.mutate()}>
                    Generate summary
                  </Btn>
                }
                className="py-8"
              />
            )}
          </>
        ),
        related: deal ? (
          <div className="space-y-2">
            {deal.contactId && deal.contactName && (
              <RelatedRecordLink
                href={`/contacts?contact=${deal.contactId}`}
                label={deal.contactName}
                meta="View contact profile & messages"
                icon="👤"
              />
            )}
            {deal.invoiceId ? (
              <RelatedRecordLink
                href="/invoices"
                label="Linked invoice"
                meta="View in Invoicing"
                icon="🧾"
              />
            ) : null}
            <RelatedRecordLink
              href="/approvals"
              label="Approvals"
              meta="AI drafts tied to this client"
              icon="✓"
            />
            {deal.expectedClose && (
              <RelatedRecordLink
                href="/appointments"
                label="Appointments"
                meta={`Close target ${formatShortDate(deal.expectedClose)}`}
                icon="📅"
              />
            )}
          </div>
        ) : null,
      }}
    />
  );
}
