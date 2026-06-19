"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  GbpPostWriteResponse,
  GbpProfile,
  Paginated,
  RankHistoryPoint,
  SeoAuditResult,
  SeoKeyword,
  SuggestKeywordsResponse,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { CHART_HEX } from "@/components/charts/chart-theme";
import { cn } from "@/lib/cn";

const TABS = ["Rank Tracker", "Audit", "GBP Manager"] as const;

function RankSparkline({ history }: { history: RankHistoryPoint[] }) {
  const points = useMemo(() => {
    if (!history.length) return "";
    const ranks = history.map((h) => h.rank);
    const min = Math.min(...ranks) - 1;
    const max = Math.max(...ranks) + 1;
    const w = 72;
    const h = 24;
    const span = max - min || 1;
    return history
      .map((pt, i) => {
        const x = (i / Math.max(history.length - 1, 1)) * w;
        const y = ((pt.rank - min) / span) * h;
        return `${x},${y}`;
      })
      .join(" ");
  }, [history]);

  const trend = history.length >= 2 ? history[0].rank - history[history.length - 1].rank : 0;
  const stroke =
    trend > 0 ? CHART_HEX.green : trend < 0 ? CHART_HEX.red : CHART_HEX.axis;

  if (!history.length) {
    return <span className="text-text-muted text-xs">—</span>;
  }

  return (
    <svg width={72} height={24} className="overflow-visible">
      <polyline
        fill="none"
        stroke={stroke}
        strokeWidth={1.5}
        strokeLinejoin="round"
        strokeLinecap="round"
        points={points}
      />
    </svg>
  );
}

function ChangeBadge({ change }: { change: number }) {
  if (change === 0) {
    return <span className="text-text-muted text-xs">—</span>;
  }
  const up = change > 0;
  return (
    <Badge variant={up ? "success" : "danger"} size="sm">
      {up ? "▲" : "▼"} {Math.abs(change)}
    </Badge>
  );
}

function ScoreRing({ score }: { score: number }) {
  const color =
    score >= 80
      ? "text-status-green"
      : score >= 60
        ? "text-status-amber"
        : "text-status-red";
  return (
    <div className="flex flex-col items-center justify-center rounded-full border-4 border-border-hairline w-24 h-24">
      <span className={cn("font-heading text-2xl font-bold", color)}>{score}</span>
      <span className="text-[10px] text-text-muted uppercase tracking-wide">Score</span>
    </div>
  );
}

export function SeoPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<(typeof TABS)[number]>("Rank Tracker");
  const [newKeyword, setNewKeyword] = useState("");
  const [auditUrl, setAuditUrl] = useState("");
  const [auditResult, setAuditResult] = useState<SeoAuditResult | null>(null);
  const [aiSeed, setAiSeed] = useState("");
  const [suggested, setSuggested] = useState<SuggestKeywordsResponse["keywords"]>([]);
  const [gbpTopic, setGbpTopic] = useState("");
  const [gbpOffer, setGbpOffer] = useState("");
  const [postSummary, setPostSummary] = useState("");
  const [postCta, setPostCta] = useState("LEARN_MORE");

  const { data: keywords, isLoading: kwLoading } = useQuery({
    queryKey: ["seo-keywords", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<SeoKeyword>>("/seo/keywords", {
        params: { clientId, pageSize: 100 },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Rank Tracker",
  });

  const { data: gbpProfile, isLoading: gbpLoading } = useQuery({
    queryKey: ["gbp-profile", clientId],
    queryFn: async () => {
      const { data } = await api.get<GbpProfile>("/seo/gbp/profile", { params: { clientId } });
      return data;
    },
    enabled: !!clientId && tab === "GBP Manager",
  });

  const addKeyword = useMutation({
    mutationFn: async (keyword: string) => {
      await api.post("/seo/keywords", { clientId, keyword });
    },
    onSuccess: () => {
      toast("Keyword added", "success");
      setNewKeyword("");
      queryClient.invalidateQueries({ queryKey: ["seo-keywords", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const deleteKeyword = useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/seo/keywords/${id}`);
    },
    onSuccess: () => {
      toast("Keyword removed", "success");
      queryClient.invalidateQueries({ queryKey: ["seo-keywords", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const refreshRanks = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ updated: number }>("/seo/keywords/refresh", null, {
        params: { clientId },
      });
      return data;
    },
    onSuccess: (data) => {
      toast(`Updated ${data.updated} keyword ranks`, "success");
      queryClient.invalidateQueries({ queryKey: ["seo-keywords", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const runAudit = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<SeoAuditResult>("/seo/audit", {
        clientId,
        url: auditUrl,
      });
      return data;
    },
    onSuccess: (data) => {
      setAuditResult(data);
      toast("Audit complete", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const syncGbp = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<GbpProfile>("/seo/gbp/sync", null, { params: { clientId } });
      return data;
    },
    onSuccess: () => {
      toast("GBP synced", "success");
      queryClient.invalidateQueries({ queryKey: ["gbp-profile", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const publishPost = useMutation({
    mutationFn: async () => {
      await api.post("/seo/gbp/posts", { summary: postSummary, callToAction: postCta }, {
        params: { clientId },
      });
    },
    onSuccess: () => {
      toast("GBP post published", "success");
      setPostSummary("");
      queryClient.invalidateQueries({ queryKey: ["gbp-profile", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const suggestKeywords = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<SuggestKeywordsResponse>("/ai/seo/suggest-keywords", {
        clientId,
        seed: aiSeed,
      });
      return data;
    },
    onSuccess: (data) => {
      setSuggested(data.keywords);
      toast(`Suggested ${data.keywords.length} keywords`, "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const writeGbpPost = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<GbpPostWriteResponse>("/ai/seo/gbp-post", {
        clientId,
        topic: gbpTopic,
        offer: gbpOffer,
      });
      return data;
    },
    onSuccess: (data) => {
      setPostSummary(data.summary);
      setPostCta(data.callToAction || "LEARN_MORE");
      toast("GBP post draft ready", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const addSuggested = async (keyword: string) => {
    try {
      await api.post("/seo/keywords", { clientId, keyword });
      toast(`Added "${keyword}"`, "success");
      queryClient.invalidateQueries({ queryKey: ["seo-keywords", clientId] });
    } catch (e) {
      toast(getErrorMessage(e), "error");
    }
  };

  if (!clientId) {
    return <EmptyState title="Select a client" description="Choose a client to manage SEO." />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={cn(
              "rounded-card px-4 py-2 text-sm font-medium transition-colors",
              tab === t
                ? "bg-accent-royal/20 text-accent-cyan border border-accent-royal/30"
                : "text-text-secondary hover:text-text-primary border border-transparent"
            )}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "Rank Tracker" && (
        <div className="space-y-4">
          <Panel title="Tracked keywords">
            <div className="mb-4 flex flex-wrap gap-2">
              <input
                value={newKeyword}
                onChange={(e) => setNewKeyword(e.target.value)}
                placeholder="Add keyword…"
                className="flex-1 min-w-[200px] rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
              />
              <Btn
                onClick={() => addKeyword.mutate(newKeyword.trim())}
                disabled={!newKeyword.trim() || addKeyword.isPending}
              >
                Add
              </Btn>
              <Btn
                variant="ghost"
                onClick={() => refreshRanks.mutate()}
                disabled={refreshRanks.isPending}
              >
                {refreshRanks.isPending ? "Refreshing…" : "Refresh ranks"}
              </Btn>
            </div>

            <div className="mb-4 rounded-card border border-accent-royal/20 bg-accent-royal/5 p-4">
              <p className="text-sm font-medium text-text-primary mb-2">AI: Suggest keywords</p>
              <div className="flex flex-wrap gap-2">
                <input
                  value={aiSeed}
                  onChange={(e) => setAiSeed(e.target.value)}
                  placeholder="Seed topic (e.g. dental clinic Ahmedabad)"
                  className="flex-1 min-w-[200px] rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                />
                <Btn
                  onClick={() => suggestKeywords.mutate()}
                  disabled={suggestKeywords.isPending}
                >
                  {suggestKeywords.isPending ? "Suggesting…" : "Suggest keywords"}
                </Btn>
              </div>
              {suggested.length > 0 && (
                <ul className="mt-3 space-y-1">
                  {suggested.map((k) => (
                    <li
                      key={k.keyword}
                      className="flex items-center justify-between gap-2 rounded-card bg-navy-deep/40 px-3 py-2 text-sm"
                    >
                      <span>
                        {k.keyword}
                        {k.volume != null && (
                          <span className="ml-2 text-text-muted text-xs">vol {k.volume}</span>
                        )}
                      </span>
                      <button
                        type="button"
                        onClick={() => addSuggested(k.keyword)}
                        className="text-xs text-accent-cyan hover:underline"
                      >
                        Add
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {kwLoading ? (
              <PanelSkeleton />
            ) : !keywords?.length ? (
              <EmptyState title="No keywords" description="Add keywords to start rank tracking." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border-hairline text-left text-text-muted">
                      <th className="pb-2 pr-4 font-medium">Keyword</th>
                      <th className="pb-2 pr-4 font-medium">Rank</th>
                      <th className="pb-2 pr-4 font-medium">Change</th>
                      <th className="pb-2 pr-4 font-medium">Volume</th>
                      <th className="pb-2 pr-4 font-medium">Trend</th>
                      <th className="pb-2 font-medium" />
                    </tr>
                  </thead>
                  <tbody>
                    {keywords.map((kw) => (
                      <tr key={kw._id} className="border-b border-border-hairline/50">
                        <td className="py-3 pr-4 font-medium text-text-primary">{kw.keyword}</td>
                        <td className="py-3 pr-4">#{kw.rank}</td>
                        <td className="py-3 pr-4">
                          <ChangeBadge change={kw.change} />
                        </td>
                        <td className="py-3 pr-4 text-text-secondary">
                          {kw.volume.toLocaleString()}
                        </td>
                        <td className="py-3 pr-4">
                          <RankSparkline history={kw.history || []} />
                        </td>
                        <td className="py-3 text-right">
                          <button
                            type="button"
                            onClick={() => deleteKeyword.mutate(kw._id)}
                            className="text-xs text-text-muted hover:text-status-red"
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        </div>
      )}

      {tab === "Audit" && (
        <Panel title="On-page SEO audit">
          <div className="flex flex-wrap gap-2 mb-6">
            <input
              value={auditUrl}
              onChange={(e) => setAuditUrl(e.target.value)}
              placeholder="https://example.com/page"
              className="flex-1 min-w-[240px] rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
            />
            <Btn
              onClick={() => runAudit.mutate()}
              disabled={!auditUrl.trim() || runAudit.isPending}
            >
              {runAudit.isPending ? "Auditing…" : "Run audit"}
            </Btn>
          </div>

          {auditResult && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-start gap-6">
                <ScoreRing score={auditResult.score} />
                <div className="flex-1 min-w-[200px] space-y-2 text-sm">
                  <p>
                    <span className="text-text-muted">URL:</span>{" "}
                    <span className="text-text-primary break-all">{auditResult.url}</span>
                  </p>
                  <p>
                    <span className="text-text-muted">Title:</span>{" "}
                    {auditResult.title || "—"}
                  </p>
                  <p>
                    <span className="text-text-muted">Meta:</span>{" "}
                    {auditResult.metaDescription || "—"}
                  </p>
                  <p>
                    <span className="text-text-muted">H1 count:</span> {auditResult.h1Count}
                  </p>
                </div>
              </div>

              {auditResult.issues.length > 0 && (
                <div>
                  <p className="text-sm font-medium mb-2">Issues</p>
                  <ul className="space-y-2">
                    {auditResult.issues.map((issue, i) => (
                      <li
                        key={i}
                        className={cn(
                          "rounded-card border px-3 py-2 text-sm",
                          issue.severity === "error"
            ? "border-status-red/30 bg-status-red/10 text-status-red"
                            : issue.severity === "warn"
                              ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                              : "border-border-hairline bg-navy-deep/40"
                        )}
                      >
                        {issue.message}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {Object.keys(auditResult.checks).length > 0 && (
                <div>
                  <p className="text-sm font-medium mb-2">Checks</p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {Object.entries(auditResult.checks).map(([key, val]) => (
                      <div
                        key={key}
                        className="rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-sm"
                      >
                        <span className="text-text-muted">{key}:</span>{" "}
                        <span className="text-text-primary">{String(val)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </Panel>
      )}

      {tab === "GBP Manager" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Panel title="Google Business Profile">
            {gbpLoading ? (
              <PanelSkeleton />
            ) : gbpProfile ? (
              <div className="space-y-4 text-sm">
                <div>
                  <p className="font-medium text-text-primary">{gbpProfile.locationName}</p>
                  <p className="text-text-muted text-xs">Account: {gbpProfile.gbpAccountId}</p>
                </div>
                <Btn
                  variant="ghost"
                  onClick={() => syncGbp.mutate()}
                  disabled={syncGbp.isPending}
                >
                  {syncGbp.isPending ? "Syncing…" : "Sync from Google"}
                </Btn>

                <div className="grid grid-cols-3 gap-2">
                  {(
                    [
                      ["views", "Views"],
                      ["searches", "Searches"],
                      ["actions", "Actions"],
                    ] as const
                  ).map(([key, label]) => (
                    <div
                      key={key}
                      className="rounded-card border border-border-hairline bg-navy-deep/40 p-3 text-center"
                    >
                      <p className="font-heading text-lg font-bold text-accent-cyan">
                        {gbpProfile.insights[key]?.toLocaleString() ?? 0}
                      </p>
                      <p className="text-[10px] uppercase text-text-muted">{label}</p>
                    </div>
                  ))}
                </div>
                <p className="text-xs text-text-muted">
                  Period: {gbpProfile.insights.period}
                </p>
              </div>
            ) : null}
          </Panel>

          <Panel title="Publish post">
            <div className="mb-4 rounded-card border border-accent-royal/20 bg-accent-royal/5 p-4 space-y-2">
              <p className="text-sm font-medium">AI: Write GBP post</p>
              <input
                value={gbpTopic}
                onChange={(e) => setGbpTopic(e.target.value)}
                placeholder="Topic (e.g. monsoon offer)"
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
              />
              <input
                value={gbpOffer}
                onChange={(e) => setGbpOffer(e.target.value)}
                placeholder="Offer details (optional)"
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
              />
              <Btn
                onClick={() => writeGbpPost.mutate()}
                disabled={writeGbpPost.isPending || !gbpTopic.trim()}
              >
                {writeGbpPost.isPending ? "Writing…" : "Write with AI"}
              </Btn>
            </div>
            <textarea
              value={postSummary}
              onChange={(e) => setPostSummary(e.target.value)}
              rows={5}
              placeholder="Post summary (max 1500 chars)"
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm mb-2"
            />
            <select
              value={postCta}
              onChange={(e) => setPostCta(e.target.value)}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm mb-3"
            >
              <option value="LEARN_MORE">Learn more</option>
              <option value="BOOK">Book</option>
              <option value="CALL">Call</option>
              <option value="ORDER">Order</option>
              <option value="SIGN_UP">Sign up</option>
            </select>
            <Btn
              onClick={() => publishPost.mutate()}
              disabled={!postSummary.trim() || publishPost.isPending}
            >
              {publishPost.isPending ? "Publishing…" : "Publish post"}
            </Btn>
          </Panel>

          <Panel title="Recent posts" className="lg:col-span-2">
            {!gbpProfile?.posts?.length ? (
              <p className="text-sm text-text-muted">No posts yet.</p>
            ) : (
              <ul className="space-y-3">
                {gbpProfile.posts.map((post) => (
                  <li
                    key={post.id}
                    className="rounded-card border border-border-hairline bg-navy-deep/40 p-3 text-sm"
                  >
                    <p className="whitespace-pre-wrap">{post.summary}</p>
                    <p className="mt-2 text-xs text-text-muted">
                      {post.state} · {post.callToAction || "LEARN_MORE"}
                      {post.createdAt && ` · ${new Date(post.createdAt).toLocaleDateString()}`}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </Panel>

          <Panel title="Reviews" className="lg:col-span-2">
            {!gbpProfile?.reviews?.length ? (
              <p className="text-sm text-text-muted">No reviews yet. Sync from Google.</p>
            ) : (
              <ul className="space-y-3">
                {gbpProfile.reviews.map((rev) => (
                  <li
                    key={rev.id}
                    className="rounded-card border border-border-hairline bg-navy-deep/40 p-3 text-sm"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium">{rev.author}</span>
                      <span className="text-status-amber">{"★".repeat(rev.rating)}</span>
                    </div>
                    <p className="mt-1 text-text-secondary">{rev.comment}</p>
                    {rev.reply && (
                      <p className="mt-2 text-xs text-text-muted border-l-2 border-accent-royal/40 pl-2">
                        Reply: {rev.reply}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      )}
    </div>
  );
}
