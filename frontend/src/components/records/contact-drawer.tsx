"use client";

import { useCallback, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useAuth } from "@/contexts/auth-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { usePermissions } from "@/hooks/use-permissions";
import type {
  Activity,
  ActivityType,
  Contact,
  ContactSummarizeResponse,
  Deal,
  LeadScorePrediction,
  LifecycleStage,
  Paginated,
} from "@/lib/types";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { ActivityTimeline } from "@/components/ui/activity-timeline";
import { TextAreaField } from "@/components/ui/form-field";
import { InlineEditField } from "@/components/ui/inline-edit-field";
import { useConfirm } from "@/components/ui/modal";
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
import { LeadStageBadge } from "@/components/ui/status-badge";
import { BADGE_VARIANT_CLASSES } from "@/components/ui/badge";
import { LEAD_STAGE } from "@/lib/status-system";
import { cn } from "@/lib/cn";

const STAGES: LifecycleStage[] = ["lead", "mql", "sql", "customer", "lost"];

const ACTIVITY_ICON: Record<ActivityType, string> = {
  note: "📝",
  call: "📞",
  email: "✉️",
  whatsapp: "💬",
  meeting: "📅",
  status: "🔄",
};

function ScoreBar({ score }: { score: number }) {
  return (
    <div className="mt-1 flex items-center gap-2">
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-navy-deep/60">
        <div
          className="h-full rounded-full bg-accent-gradient transition-all"
          style={{ width: `${Math.min(100, score)}%` }}
        />
      </div>
      <span className="type-data text-sm font-medium text-text-primary">{score}</span>
    </div>
  );
}

export function ContactDrawer({
  contact,
  open,
  onClose,
  listQueryKey,
  loading,
}: {
  contact: Contact | null;
  open: boolean;
  onClose: () => void;
  listQueryKey: unknown[];
  loading?: boolean;
}) {
  const { user } = useAuth();
  const { canManage } = usePermissions();
  const confirm = useConfirm();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<RecordDetailTab>("overview");
  const [noteBody, setNoteBody] = useState("");
  const [callBody, setCallBody] = useState("");
  const [waMsg, setWaMsg] = useState("Hi! Following up from Novaro.");
  const [aiResult, setAiResult] = useState<ContactSummarizeResponse | null>(null);
  const [quickAction, setQuickAction] = useState<"note" | "call" | "whatsapp" | null>(null);

  useEffect(() => {
    if (open) {
      setTab("overview");
      setAiResult(null);
    }
  }, [open, contact?._id]);

  const { data: activities, isLoading: activitiesLoading } = useQuery({
    queryKey: ["activities", contact?._id],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Activity>>("/activities", {
        params: { contactId: contact!._id, pageSize: 50 },
      });
      return data.items;
    },
    enabled: open && !!contact,
  });

  const { data: relatedDeals } = useQuery({
    queryKey: ["contact-deals", contact?._id, contact?.clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Deal>>("/deals", {
        params: { clientId: contact!.clientId, pageSize: 50, status: "open" },
      });
      return data.items.filter((d) => d.contactId === contact!._id);
    },
    enabled: open && !!contact,
  });

  const { data: leadPrediction, isLoading: leadPredLoading } = useQuery({
    queryKey: ["predictions", "lead", contact?._id],
    queryFn: async () => {
      const { data } = await api.get<LeadScorePrediction>(
        `/predictions/leads/${contact!._id}`,
        { params: { includeNarrative: true } }
      );
      return data;
    },
    enabled: open && !!contact,
  });

  const invalidate = useCallback(() => {
    if (!contact) return;
    queryClient.invalidateQueries({ queryKey: ["activities", contact._id] });
    queryClient.invalidateQueries({ queryKey: listQueryKey });
  }, [queryClient, contact, listQueryKey]);

  const patchContact = useMutation({
    mutationFn: async (patch: Partial<Contact>) => {
      await api.patch(`/contacts/${contact!._id}`, patch);
    },
    onSuccess: () => {
      toast("Contact updated", "success");
      queryClient.invalidateQueries({ queryKey: listQueryKey });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const stageMutation = useMutation({
    mutationFn: async (lifecycleStage: LifecycleStage) => {
      const { data } = await api.patch<Contact>(`/contacts/${contact!._id}`, {
        lifecycleStage,
      });
      return data;
    },
    onSuccess: async (updated) => {
      await api.post("/activities", {
        contactId: contact!._id,
        type: "status",
        body: `Stage updated to ${updated.lifecycleStage}`,
      });
      toast("Lifecycle stage updated", "success");
      invalidate();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: async () => api.delete(`/contacts/${contact!._id}`),
    onSuccess: () => {
      toast("Contact deleted", "success");
      queryClient.invalidateQueries({ queryKey: listQueryKey });
      onClose();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const activityMutation = useMutation({
    mutationFn: async (payload: { type: ActivityType; body: string }) => {
      await api.post("/activities", {
        contactId: contact!._id,
        type: payload.type,
        body: payload.body,
      });
    },
    onSuccess: () => {
      toast("Activity logged", "success");
      setNoteBody("");
      setCallBody("");
      setQuickAction(null);
      invalidate();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const summarizeMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<ContactSummarizeResponse>(
        "/ai/crm/summarize-contact",
        { contactId: contact!._id }
      );
      return data;
    },
    onSuccess: (data) => {
      setAiResult(data);
      toast("AI summary ready — review before acting", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const sendWhatsApp = async () => {
    if (!contact) return;
    const phone = (contact.whatsapp || contact.phone).replace(/\D/g, "");
    if (!phone) {
      toast("No WhatsApp number on file", "error");
      return;
    }
    const ok = await confirm({
      title: "Open WhatsApp?",
      message: "Opens WhatsApp to send a message. The conversation is logged as activity.",
      confirmLabel: "Open WhatsApp",
    });
    if (!ok) return;
    window.open(
      `https://wa.me/91${phone.replace(/^91/, "")}?text=${encodeURIComponent(waMsg)}`,
      "_blank",
      "noopener,noreferrer"
    );
    activityMutation.mutate({ type: "whatsapp", body: waMsg });
  };

  if (!contact && !loading) return null;

  const timelineItems = (activities ?? []).map((a) => ({
    id: a._id,
    type: a.type,
    at: a.at,
    body: a.body,
    by: a.by,
    icon: ACTIVITY_ICON[a.type],
  }));

  const tabs = [
    { id: "overview" as const, label: "Overview" },
    { id: "activity" as const, label: "Activity", badge: activities?.length },
    { id: "ai" as const, label: "AI" },
    { id: "related" as const, label: "Related", badge: relatedDeals?.length },
  ];

  return (
    <RecordDetailShell
      open={open}
      onClose={onClose}
      title={contact?.name ?? "Contact"}
      subtitle={contact?.email || contact?.phone || contact?.source}
      testId="contact-drawer"
      loading={loading || !contact}
      headerMeta={
        contact && (
          <>
            <LeadStageBadge stage={contact.lifecycleStage} />
            <span className="rounded-full border border-border-hairline bg-navy-deep/50 px-2 py-0.5 type-micro normal-case tracking-normal text-text-muted">
              Score {contact.score}
            </span>
          </>
        )
      }
      headerActions={
        contact ? (
          <Btn
            variant="ghost"
            className="hidden text-xs sm:inline-flex"
            data-testid="ai-summarize-btn"
            loading={summarizeMutation.isPending}
            onClick={() => {
              setTab("ai");
              summarizeMutation.mutate();
            }}
          >
            {summarizeMutation.isPending ? "Analyzing…" : "AI"}
          </Btn>
        ) : undefined
      }
      footer={
        contact && canManage ? (
          <div className="flex items-center justify-between gap-2">
            {user && (
              <span className="type-caption text-text-muted">Viewing as {user.name}</span>
            )}
            <Btn
              variant="ghost"
              className="ml-auto text-xs text-status-red"
              onClick={async () => {
                const ok = await confirm({
                  title: "Delete contact?",
                  message: `Permanently removes ${contact.name} and all activity.`,
                  confirmLabel: "Delete",
                  variant: "danger",
                });
                if (ok) deleteMutation.mutate();
              }}
            >
              Delete
            </Btn>
          </div>
        ) : undefined
      }
      tabs={tabs}
      activeTab={tab}
      onTabChange={setTab}
      panels={{
        overview: contact ? (
          <div className="space-y-5">
            <DetailSection title="Lifecycle">
              <div className="flex flex-wrap gap-1.5">
                {STAGES.map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => stageMutation.mutate(s)}
                    disabled={stageMutation.isPending}
                    className={cn(
                      "rounded-full border px-2.5 py-1 type-micro normal-case tracking-normal",
                      BADGE_VARIANT_CLASSES[LEAD_STAGE[s].variant],
                      contact.lifecycleStage === s && "ring-2 ring-accent-cyan/50",
                      stageMutation.isPending && "opacity-60"
                    )}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </DetailSection>

            <DetailFieldGrid>
              <InlineEditField
                label="Email"
                value={contact.email ?? ""}
                type="email"
                onSave={(email) => patchContact.mutate({ email })}
              />
              <InlineEditField
                label="Phone"
                value={contact.phone ?? ""}
                onSave={(phone) => patchContact.mutate({ phone })}
              />
              <InlineEditField
                label="WhatsApp"
                value={contact.whatsapp ?? ""}
                onSave={(whatsapp) => patchContact.mutate({ whatsapp })}
              />
              <InlineEditField
                label="Source"
                value={contact.source ?? ""}
                onSave={(source) => patchContact.mutate({ source })}
              />
            </DetailFieldGrid>

            <DetailSection title="Lead score">
              <ScoreBar score={contact.score} />
              {leadPredLoading ? (
                <PanelSkeleton rows={2} />
              ) : leadPrediction ? (
                <PredictionCard
                  prediction={leadPrediction}
                  clientId={contact.clientId}
                  entityId={contact._id}
                />
              ) : null}
            </DetailSection>

            {contact.tags.length > 0 && (
              <DetailSection title="Tags">
                <div className="flex flex-wrap gap-1.5">
                  {contact.tags.map((t) => (
                    <span
                      key={t}
                      className="rounded-full border border-border-hairline bg-navy-deep/50 px-2 py-0.5 type-caption text-text-secondary"
                    >
                      {t}
                    </span>
                  ))}
                </div>
              </DetailSection>
            )}

            <DetailSection title="Quick actions">
              <div className="flex flex-wrap gap-2">
                <Btn variant="ghost" className="text-xs" onClick={() => setQuickAction(quickAction === "call" ? null : "call")}>Log call</Btn>
                <Btn variant="ghost" className="text-xs" onClick={() => setQuickAction(quickAction === "note" ? null : "note")}>Add note</Btn>
                <Btn variant="ghost" className="text-xs" onClick={() => setQuickAction(quickAction === "whatsapp" ? null : "whatsapp")}>WhatsApp</Btn>
              </div>
              {quickAction === "note" && (
                <div className="mt-3 space-y-2">
                  <TextAreaField label="Note" name="note" value={noteBody} onChange={(e) => setNoteBody(e.target.value)} rows={3} />
                  <Btn variant="primary" className="text-xs" disabled={!noteBody.trim()} onClick={() => activityMutation.mutate({ type: "note", body: noteBody.trim() })}>Save note</Btn>
                </div>
              )}
              {quickAction === "call" && (
                <div className="mt-3 space-y-2">
                  <TextAreaField label="Call notes" name="call" value={callBody} onChange={(e) => setCallBody(e.target.value)} rows={3} />
                  <Btn variant="primary" className="text-xs" disabled={!callBody.trim()} onClick={() => activityMutation.mutate({ type: "call", body: callBody.trim() })}>Log call</Btn>
                </div>
              )}
              {quickAction === "whatsapp" && (
                <div className="mt-3 space-y-2">
                  <TextAreaField label="Message" name="wa" value={waMsg} onChange={(e) => setWaMsg(e.target.value)} rows={2} />
                  <Btn variant="primary" className="text-xs" onClick={sendWhatsApp}>Open WhatsApp</Btn>
                </div>
              )}
            </DetailSection>
          </div>
        ) : null,
        activity: (
          <ActivityTimeline
            items={timelineItems}
            loading={activitiesLoading}
            emptyMessage="No activity logged yet — add a note or log a call from Overview."
          />
        ),
        ai: (
          <>
            <AiSafetyNote />
            {summarizeMutation.isPending ? (
              <PanelSkeleton rows={4} />
            ) : summarizeMutation.isError ? (
              <QueryError message="Could not generate summary." onRetry={() => summarizeMutation.mutate()} />
            ) : aiResult ? (
              <div className="space-y-3" data-testid="ai-summary">
                <p className="type-body text-text-secondary">{aiResult.summary}</p>
                <DetailSection title="Suggested next step">
                  <p className="type-body text-text-primary">{aiResult.nextStep}</p>
                </DetailSection>
                <AiResultMeta
                  contextUsed={aiResult.contextUsed}
                  feedback={{
                    content: `${aiResult.summary}\n\nNext step: ${aiResult.nextStep}`,
                    feature: "crm_summarize",
                    clientId: contact?.clientId,
                  }}
                />
              </div>
            ) : (
              <EmptyState
                title="No AI summary yet"
                description="Generate a summary from the header or below."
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
        related: contact ? (
          <div className="space-y-2">
            <RelatedRecordLink href="/inbox" label="Open inbox" meta="WhatsApp & SMS threads" icon="💬" />
            {relatedDeals?.length ? (
              relatedDeals.map((d) => (
                <RelatedRecordLink
                  key={d._id}
                  href={`/deals?deal=${d._id}`}
                  label={d.title}
                  meta={`${d.stage} · ₹${d.value.toLocaleString("en-IN")}`}
                  icon="💰"
                />
              ))
            ) : (
              <RelatedRecordLink href="/deals" label="Pipeline" meta="No open deals linked" icon="💰" />
            )}
            <RelatedRecordLink
              href={`/clients/profile?clientId=${contact.clientId}`}
              label="Client profile"
              meta="Brand, services, portal settings"
              icon="🏢"
            />
          </div>
        ) : null,
      }}
    />
  );
}
