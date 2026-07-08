"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { Contact, Paginated, Review, ReviewReplyDraftResponse, ReviewStats } from "@/lib/types";
import { AnalyzePageShell } from "@/components/analyze/analyze-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { useConfirm } from "@/components/ui/modal";
import { CHART_COLORS } from "@/components/charts/chart-theme";
import { ChartWrapper, LazyLineChart } from "@/components/ui/chart-wrapper";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { cn } from "@/lib/cn";

type SourceFilter = "all" | "google" | "fb";
const TABS = ["Inbox", "Request reviews"] as const;

function RatingStars({ rating }: { rating: number }) {
  return (
    <span className="text-status-amber text-sm">
      {"★".repeat(rating)}
      <span className="text-text-muted">{"★".repeat(Math.max(0, 5 - rating))}</span>
    </span>
  );
}

export function ReviewsPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();

  const [tab, setTab] = useState<(typeof TABS)[number]>("Inbox");
  const [filter, setFilter] = useState<SourceFilter>("all");
  const [unrepliedOnly, setUnrepliedOnly] = useState(false);
  const [selected, setSelected] = useState<Review | null>(null);
  const [replyDraft, setReplyDraft] = useState("");
  const [requestContactId, setRequestContactId] = useState("");
  const [requestChannel, setRequestChannel] = useState<"whatsapp" | "sms" | "email">("whatsapp");

  const statsQ = useQuery({
    queryKey: ["review-stats", clientId],
    queryFn: async () => {
      const { data } = await api.get<ReviewStats>("/reviews/stats", {
        params: { clientId, days: 90 },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const reviewsQ = useQuery({
    queryKey: ["reviews", clientId, filter, unrepliedOnly],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Review>>("/reviews", {
        params: {
          clientId,
          pageSize: 50,
          ...(filter !== "all" ? { source: filter } : {}),
          ...(unrepliedOnly ? { unrepliedOnly: true } : {}),
        },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Inbox",
  });

  const contactsQ = useQuery({
    queryKey: ["contacts-picker", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Contact>>("/contacts", {
        params: { clientId, pageSize: 100 },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Request reviews",
  });

  const syncReviews = useMutation({
    mutationFn: async () => {
      const { data } = await api.post("/reviews/sync", null, { params: { clientId } });
      return data;
    },
    onSuccess: (data) => {
      toast(`Synced ${data.total ?? 0} reviews`, "success");
      queryClient.invalidateQueries({ queryKey: ["reviews", clientId] });
      queryClient.invalidateQueries({ queryKey: ["review-stats", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const aiDraft = useMutation({
    mutationFn: async () => {
      if (!selected) throw new Error("No review selected");
      const { data } = await api.post<ReviewReplyDraftResponse>("/ai/reviews/draft-reply", {
        clientId,
        reviewId: selected._id,
      });
      return data;
    },
    onSuccess: (data) => {
      setReplyDraft(data.reply);
      toast("AI reply drafted", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const publishReply = useMutation({
    mutationFn: async () => {
      if (!selected) throw new Error("No review selected");
      await api.post(`/reviews/${selected._id}/reply`, { reply: replyDraft });
    },
    onSuccess: () => {
      toast("Reply published", "success");
      setReplyDraft("");
      setSelected(null);
      queryClient.invalidateQueries({ queryKey: ["reviews", clientId] });
      queryClient.invalidateQueries({ queryKey: ["review-stats", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const sendRequest = useMutation({
    mutationFn: async () => {
      await api.post("/reviews/requests", {
        clientId,
        contactId: requestContactId,
        channels: [requestChannel],
        trigger: "purchase",
      });
    },
    onSuccess: () => {
      toast("Review request sent", "success");
      setRequestContactId("");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const selectedReview = useMemo(
    () => reviewsQ.data?.find((r) => r._id === selected?._id) ?? selected,
    [reviewsQ.data, selected]
  );

  const trendSeries = useMemo(
    () =>
      (statsQ.data?.trend ?? []).map((t) => ({
        date: t.date,
        value: t.avgRating,
      })),
    [statsQ.data?.trend]
  );

  const handlePublish = async () => {
    const ok = await confirm({
      title: replyDraft ? "Publish reply?" : "Publish empty reply?",
      message: "This will post publicly on Google or Facebook.",
      confirmLabel: "Publish",
    });
    if (ok) publishReply.mutate();
  };

  return (
    <AnalyzePageShell
      testId="reviews-page"
      title="Reviews"
      subtitle="Review feed, stats, AI-drafted replies, and review requests"
      action={
        <Btn
          variant="ghost"
          data-testid="reviews-sync-btn"
          onClick={() => syncReviews.mutate()}
          disabled={syncReviews.isPending}
        >
          {syncReviews.isPending ? "Syncing…" : "Sync Google/FB"}
        </Btn>
      }
      toolbar={
        <div className="inline-flex rounded-full border border-border-hairline bg-navy-deep/60 p-0.5">
          {TABS.map((t) => (
            <button
              key={t}
              type="button"
              data-testid={`reviews-tab-${t === "Inbox" ? "inbox" : "request"}`}
              onClick={() => setTab(t)}
              className={cn(
                "interactive rounded-full px-3 py-1.5 type-caption",
                tab === t ? "bg-accent-royal/20 text-text-primary" : "text-text-muted"
              )}
            >
              {t}
            </button>
          ))}
        </div>
      }
    >
      <div className="grid gap-4 sm:grid-cols-3">
        <Panel title="Average rating">
          <div data-testid="reviews-kpi-rating">
          {statsQ.isLoading ? (
            <p className="font-heading text-4xl font-bold text-accent-cyan">—</p>
          ) : statsQ.isError ? (
            <QueryError onRetry={() => statsQ.refetch()} />
          ) : (
            <div className="flex items-end gap-3">
              <p className="font-heading text-4xl font-bold text-accent-cyan">
                {statsQ.data?.avgRating.toFixed(1) ?? "—"}
              </p>
              <p className="type-caption text-text-muted pb-1">
                {statsQ.data?.total ?? 0} reviews · {statsQ.data?.unreplied ?? 0} need reply
              </p>
            </div>
          )}
          </div>
        </Panel>
        <div className="sm:col-span-2">
          <ChartWrapper
            title="Rating trend"
            subtitle="90-day average rating"
            loading={statsQ.isLoading}
          >
            {statsQ.isError ? (
              <QueryError onRetry={() => statsQ.refetch()} />
            ) : !trendSeries.length ? (
              <EmptyState title="No trend data" description="Sync reviews to see rating history." className="py-4" />
            ) : (
              <LazyLineChart
                series={[
                  {
                    key: "rating",
                    name: "Avg rating",
                    color: CHART_COLORS.cyan,
                    data: trendSeries,
                  },
                ]}
                height={120}
                valueFormatter={(v) => v.toFixed(1)}
              />
            )}
          </ChartWrapper>
        </div>
      </div>

      {tab === "Inbox" && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            {(["all", "google", "fb"] as const).map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setFilter(f)}
                className={cn(
                  "rounded-card px-3 py-1.5 type-caption capitalize",
                  filter === f
                    ? "bg-accent-royal/20 text-accent-cyan border border-accent-royal/30"
                    : "text-text-muted border border-transparent"
                )}
              >
                {f === "fb" ? "Facebook" : f}
              </button>
            ))}
            <label className="flex items-center gap-2 type-caption text-text-muted ml-2">
              <input
                type="checkbox"
                checked={unrepliedOnly}
                onChange={(e) => setUnrepliedOnly(e.target.checked)}
              />
              Unreplied only
            </label>
          </div>

          <div className="grid gap-4 lg:grid-cols-5">
            <Panel title="Feed" className="lg:col-span-2">
              {reviewsQ.isLoading ? null : reviewsQ.isError ? (
                <QueryError onRetry={() => reviewsQ.refetch()} />
              ) : !reviewsQ.data?.length ? (
                <EmptyState title="No reviews" description="Sync from Google and Facebook." />
              ) : (
                <ul className="space-y-2 max-h-[520px] overflow-y-auto">
                  {reviewsQ.data.map((r) => (
                    <li key={r._id}>
                      <button
                        type="button"
                        data-testid={`review-item-${r._id}`}
                        onClick={() => {
                          setSelected(r);
                          setReplyDraft(r.replyText || "");
                        }}
                        className={cn(
                          "w-full text-left rounded-card border px-3 py-2 text-sm transition-colors",
                          selected?._id === r._id
                            ? "border-accent-cyan bg-accent-royal/10"
                            : "border-border-hairline bg-navy-deep/40 hover:border-accent-royal/30"
                        )}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium truncate">{r.author}</span>
                          <RatingStars rating={r.rating} />
                        </div>
                        <p className="type-caption text-text-muted mt-0.5 capitalize">
                          {r.source === "fb" ? "Facebook" : "Google"}
                          {!r.repliedAt && " · needs reply"}
                        </p>
                        <p className="type-caption text-text-secondary line-clamp-2 mt-1">{r.text}</p>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>

            <Panel title="Reply" className="lg:col-span-3">
              {!selectedReview ? (
                <p className="type-body text-text-muted">Select a review to draft or publish a reply.</p>
              ) : (
                <div className="space-y-4 text-sm">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-medium">{selectedReview.author}</span>
                      <RatingStars rating={selectedReview.rating} />
                    </div>
                    <p className="mt-2 text-text-secondary whitespace-pre-wrap">{selectedReview.text}</p>
                    {selectedReview.repliedAt && (
                      <p className="mt-3 type-caption text-text-muted border-l-2 border-accent-royal/40 pl-2">
                        Replied {new Date(selectedReview.repliedAt).toLocaleDateString()}
                      </p>
                    )}
                  </div>
                  <textarea
                    value={replyDraft}
                    onChange={(e) => setReplyDraft(e.target.value)}
                    rows={5}
                    data-testid="reviews-reply-draft"
                    placeholder="Write a public reply…"
                    className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                  />
                  {replyDraft.trim() && (
                    <AiFeedbackBar
                      content={replyDraft}
                      feature="social"
                      prompt={selectedReview.text}
                      clientId={clientId}
                    />
                  )}
                  <div className="flex flex-wrap gap-2">
                    <Btn
                      variant="ghost"
                      data-testid="reviews-ai-draft-btn"
                      onClick={() => aiDraft.mutate()}
                      disabled={aiDraft.isPending}
                    >
                      {aiDraft.isPending ? "Drafting…" : "AI draft reply"}
                    </Btn>
                    <Btn
                      data-testid="reviews-publish-btn"
                      onClick={handlePublish}
                      disabled={!replyDraft.trim() || publishReply.isPending}
                    >
                      {publishReply.isPending ? "Publishing…" : "Publish reply"}
                    </Btn>
                  </div>
                </div>
              )}
            </Panel>
          </div>
        </>
      )}

      {tab === "Request reviews" && (
        <Panel title="Send review request" subtitle="Ask happy customers to leave a Google or Facebook review">
          {contactsQ.isError ? (
            <QueryError onRetry={() => contactsQ.refetch()} />
          ) : (
            <div className="space-y-3 max-w-md">
              <select
                value={requestContactId}
                onChange={(e) => setRequestContactId(e.target.value)}
                data-testid="reviews-request-contact"
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
              >
                <option value="">Select contact…</option>
                {(contactsQ.data ?? []).map((c) => (
                  <option key={c._id} value={c._id}>
                    {c.name || c.email || c.phone}
                  </option>
                ))}
              </select>
              <select
                value={requestChannel}
                onChange={(e) => setRequestChannel(e.target.value as typeof requestChannel)}
                data-testid="reviews-request-channel"
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
              >
                <option value="whatsapp">WhatsApp</option>
                <option value="sms">SMS</option>
                <option value="email">Email</option>
              </select>
              <Btn
                data-testid="reviews-request-send"
                onClick={() => sendRequest.mutate()}
                disabled={!requestContactId || sendRequest.isPending}
              >
                {sendRequest.isPending ? "Sending…" : "Send request"}
              </Btn>
            </div>
          )}
        </Panel>
      )}
    </AnalyzePageShell>
  );
}
