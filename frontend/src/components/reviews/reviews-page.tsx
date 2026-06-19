"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { Paginated, Review, ReviewReplyDraftResponse, ReviewStats } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/cn";

type SourceFilter = "all" | "google" | "fb";

function RatingStars({ rating }: { rating: number }) {
  return (
    <span className="text-status-amber text-sm">
      {"★".repeat(rating)}
      <span className="text-text-muted">{"★".repeat(Math.max(0, 5 - rating))}</span>
    </span>
  );
}

function TrendChart({ trend }: { trend: ReviewStats["trend"] }) {
  if (!trend.length) {
    return <p className="text-sm text-text-muted">No trend data yet.</p>;
  }
  const max = Math.max(...trend.map((t) => t.avgRating), 5);
  const w = 280;
  const h = 80;
  const points = trend
    .map((t, i) => {
      const x = (i / Math.max(trend.length - 1, 1)) * w;
      const y = h - (t.avgRating / max) * h;
      return `${x},${y}`;
    })
    .join(" ");

  return (
    <div>
      <svg width={w} height={h + 20} className="overflow-visible">
        <polyline
          fill="none"
          stroke="#22d3ff"
          strokeWidth={2}
          strokeLinejoin="round"
          points={points}
        />
        {trend.map((t, i) => {
          const x = (i / Math.max(trend.length - 1, 1)) * w;
          const y = h - (t.avgRating / max) * h;
          return <circle key={t.date} cx={x} cy={y} r={3} fill="#22d3ff" />;
        })}
      </svg>
      <div className="flex justify-between text-[10px] text-text-muted mt-1 max-w-[280px]">
        <span>{trend[0]?.date.slice(5)}</span>
        <span>{trend[trend.length - 1]?.date.slice(5)}</span>
      </div>
    </div>
  );
}

export function ReviewsPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [filter, setFilter] = useState<SourceFilter>("all");
  const [unrepliedOnly, setUnrepliedOnly] = useState(false);
  const [selected, setSelected] = useState<Review | null>(null);
  const [replyDraft, setReplyDraft] = useState("");

  const { data: stats, isLoading: statsLoading } = useQuery({
    queryKey: ["review-stats", clientId],
    queryFn: async () => {
      const { data } = await api.get<ReviewStats>("/reviews/stats", {
        params: { clientId, days: 90 },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const { data: reviews, isLoading: reviewsLoading } = useQuery({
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
    enabled: !!clientId,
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

  const selectedReview = useMemo(
    () => reviews?.find((r) => r._id === selected?._id) ?? selected,
    [reviews, selected]
  );

  if (!clientId) {
    return <EmptyState title="Select a client" description="Choose a client to manage reviews." />;
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title="Average rating">
          {statsLoading ? (
            <PanelSkeleton rows={2} />
          ) : (
            <div className="flex items-end gap-3">
              <p className="font-heading text-4xl font-bold text-accent-cyan">
                {stats?.avgRating.toFixed(1) ?? "—"}
              </p>
              <p className="text-sm text-text-muted pb-1">
                {stats?.total ?? 0} reviews · {stats?.unreplied ?? 0} need reply
              </p>
            </div>
          )}
        </Panel>
        <Panel title="Rating trend (90d)" className="lg:col-span-2">
          {statsLoading ? (
            <PanelSkeleton rows={2} />
          ) : (
            <TrendChart trend={stats?.trend ?? []} />
          )}
        </Panel>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {(["all", "google", "fb"] as const).map((f) => (
          <button
            key={f}
            type="button"
            onClick={() => setFilter(f)}
            className={cn(
              "rounded-card px-3 py-1.5 text-xs capitalize",
              filter === f
                ? "bg-accent-royal/20 text-accent-cyan border border-accent-royal/30"
                : "text-text-muted border border-transparent"
            )}
          >
            {f === "fb" ? "Facebook" : f}
          </button>
        ))}
        <label className="flex items-center gap-2 text-xs text-text-muted ml-2">
          <input
            type="checkbox"
            checked={unrepliedOnly}
            onChange={(e) => setUnrepliedOnly(e.target.checked)}
          />
          Unreplied only
        </label>
        <Btn
          variant="ghost"
          className="ml-auto"
          onClick={() => syncReviews.mutate()}
          disabled={syncReviews.isPending}
        >
          {syncReviews.isPending ? "Syncing…" : "Sync Google/FB"}
        </Btn>
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <Panel title="Inbox" className="lg:col-span-2">
          {reviewsLoading ? (
            <PanelSkeleton />
          ) : !reviews?.length ? (
            <EmptyState title="No reviews" description="Sync from Google and Facebook." />
          ) : (
            <ul className="space-y-2 max-h-[520px] overflow-y-auto">
              {reviews.map((r) => (
                <li key={r._id}>
                  <button
                    type="button"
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
                    <p className="text-xs text-text-muted mt-0.5 capitalize">
                      {r.source === "fb" ? "Facebook" : "Google"}
                      {!r.repliedAt && " · needs reply"}
                    </p>
                    <p className="text-xs text-text-secondary line-clamp-2 mt-1">{r.text}</p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel title="Reply" className="lg:col-span-3">
          {!selectedReview ? (
            <p className="text-sm text-text-muted">Select a review to draft or publish a reply.</p>
          ) : (
            <div className="space-y-4 text-sm">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-medium">{selectedReview.author}</span>
                  <RatingStars rating={selectedReview.rating} />
                </div>
                <p className="mt-2 text-text-secondary whitespace-pre-wrap">{selectedReview.text}</p>
                {selectedReview.repliedAt && (
                  <p className="mt-3 text-xs text-text-muted border-l-2 border-accent-royal/40 pl-2">
                    Replied {new Date(selectedReview.repliedAt).toLocaleDateString()}
                  </p>
                )}
              </div>
              <textarea
                value={replyDraft}
                onChange={(e) => setReplyDraft(e.target.value)}
                rows={5}
                placeholder="Write a public reply…"
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
              />
              <div className="flex flex-wrap gap-2">
                <Btn variant="ghost" onClick={() => aiDraft.mutate()} disabled={aiDraft.isPending}>
                  {aiDraft.isPending ? "Drafting…" : "AI draft reply"}
                </Btn>
                <Btn
                  onClick={() => publishReply.mutate()}
                  disabled={!replyDraft.trim() || publishReply.isPending}
                >
                  {publishReply.isPending ? "Publishing…" : "Publish reply"}
                </Btn>
              </div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
