"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { AIPromptDashboard, AIPromptFeatureSummary } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";

function FeaturePromptRow({
  row,
  onRefresh,
}: {
  row: AIPromptFeatureSummary;
  onRefresh: () => void;
}) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const threshold = 0.55;
  const live = row.liveVersion;
  const stats = live?.stats;
  const lowAcceptance =
    stats && stats.total >= 8 && stats.acceptanceRate < threshold;

  const propose = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ proposedVersionId?: string; skipped?: boolean; reason?: string }>(
        `/settings/ai/prompts/features/${row.feature}/propose`,
        null,
        { params: { force: lowAcceptance } }
      );
      return data;
    },
    onSuccess: (data) => {
      if (data.skipped) {
        toast(data.reason || "No proposal created", "info");
      } else {
        toast("Improved prompt proposed — review below", "success");
      }
      queryClient.invalidateQueries({ queryKey: ["ai-prompt-dashboard"] });
      onRefresh();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const approve = useMutation({
    mutationFn: async (versionId: string) => {
      await api.post(`/settings/ai/prompts/versions/${versionId}/approve`, {
        startAbTest: true,
        notes: "Approved from AI Settings",
      });
    },
    onSuccess: () => {
      toast("Prompt approved — A/B test started", "success");
      queryClient.invalidateQueries({ queryKey: ["ai-prompt-dashboard"] });
      onRefresh();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const promote = useMutation({
    mutationFn: async ({ testId, winner }: { testId: string; winner: "control" | "challenger" }) => {
      await api.post(`/settings/ai/prompts/ab-tests/${testId}/promote`, { winner });
    },
    onSuccess: () => {
      toast("A/B winner promoted to live", "success");
      queryClient.invalidateQueries({ queryKey: ["ai-prompt-dashboard"] });
      onRefresh();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const pending = row.versions.find((v) => v.status === "pending_review");
  const ab = row.activeAbTest;

  return (
    <div className="rounded-card border border-border-hairline bg-navy-deep/30 p-3 text-xs">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium text-text-primary">{row.featureLabel}</p>
          <p className="text-text-muted font-mono">{row.feature}</p>
        </div>
        {live && stats && (
          <div className="text-right">
            <p className={cn(lowAcceptance ? "text-status-amber" : "text-status-green")}>
              {(stats.acceptanceRate * 100).toFixed(0)}% accepted
            </p>
            <p className="text-text-muted">
              {(stats.editRate * 100).toFixed(0)}% edited · {stats.total} signals
            </p>
          </div>
        )}
      </div>

      {live && (
        <p className="mt-2 text-text-muted line-clamp-2" title={live.template}>
          Live v{live.version}: {live.template.slice(0, 120)}…
        </p>
      )}

      {pending && (
        <div className="mt-2 rounded border border-accent-cyan/30 bg-accent-cyan/5 p-2">
          <p className="font-medium text-accent-cyan">Pending review · v{pending.version}</p>
          <p className="mt-1 text-text-muted line-clamp-3">{pending.template.slice(0, 200)}…</p>
          <p className="mt-1 text-[10px] text-text-muted">{pending.improvementNotes}</p>
          <Btn
            variant="ghost"
            className="mt-2 text-xs"
            onClick={() => approve.mutate(pending.id)}
            disabled={approve.isPending}
          >
            Approve &amp; A/B test
          </Btn>
        </div>
      )}

      {ab && (
        <div className="mt-2 rounded border border-border-hairline p-2">
          <p className="font-medium">A/B test · {ab.status}</p>
          <div className="mt-1 grid grid-cols-2 gap-2">
            <div>
              <p className="text-text-muted">Control</p>
              <p>{(ab.controlStats.acceptanceRate * 100).toFixed(0)}% ({ab.controlStats.total})</p>
            </div>
            <div>
              <p className="text-text-muted">Challenger</p>
              <p>{(ab.challengerStats.acceptanceRate * 100).toFixed(0)}% ({ab.challengerStats.total})</p>
            </div>
          </div>
          {ab.winner && (
            <p className="mt-1 text-status-green">Suggested winner: {ab.winner}</p>
          )}
          {(ab.status === "ready_to_promote" || ab.winner) && (
            <Btn
              variant="ghost"
              className="mt-2 text-xs"
              onClick={() =>
                promote.mutate({
                  testId: ab.id,
                  winner: (ab.winner as "control" | "challenger") || "challenger",
                })
              }
              disabled={promote.isPending}
            >
              Promote winner
            </Btn>
          )}
        </div>
      )}

      <Btn
        variant="ghost"
        className="mt-2 text-xs"
        onClick={() => propose.mutate()}
        disabled={propose.isPending}
      >
        {propose.isPending ? "Analyzing…" : "Auto-improve prompt"}
      </Btn>
    </div>
  );
}

export function AiPromptSettingsPanel() {
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["ai-prompt-dashboard"],
    queryFn: async () => {
      const { data: dash } = await api.get<AIPromptDashboard>("/settings/ai/prompts");
      return dash;
    },
  });

  const runJob = useMutation({
    mutationFn: async () => {
      const { data: results } = await api.post<unknown[]>("/settings/ai/prompts/auto-improve");
      return results;
    },
    onSuccess: (results) => {
      toast(`${(results as unknown[]).length} prompt(s) proposed`, "success");
      queryClient.invalidateQueries({ queryKey: ["ai-prompt-dashboard"] });
      refetch();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const evaluate = useMutation({
    mutationFn: async () => {
      const { data: res } = await api.post<{ updated: unknown[] }>("/settings/ai/prompts/ab-tests/evaluate");
      return res;
    },
    onSuccess: (res) => {
      toast(`${res.updated.length} test(s) ready to promote`, "success");
      refetch();
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (isLoading) {
    return <p className="text-sm text-text-muted">Loading prompt versions…</p>;
  }

  const featured = (data?.features ?? []).filter(
    (f) =>
      f.liveVersion?.stats?.total ||
      f.versions.some((v) => v.status === "pending_review") ||
      f.activeAbTest
  );
  const showRows = featured.length
    ? featured
    : (data?.features ?? []).filter((f) =>
        ["email", "chat", "social", "studio", "assistant_command"].includes(f.feature)
      );

  return (
    <Panel
      title="Prompt versions & A/B tests"
      subtitle="Versioned system prompts per feature. Low acceptance triggers auto-improve proposals — you approve before anything goes live."
    >
      <div className="flex flex-wrap gap-2 mb-4">
        <Btn variant="ghost" className="text-xs" onClick={() => runJob.mutate()} disabled={runJob.isPending}>
          Run auto-improve job
        </Btn>
        <Btn variant="ghost" className="text-xs" onClick={() => evaluate.mutate()} disabled={evaluate.isPending}>
          Evaluate A/B tests
        </Btn>
      </div>
      <div className="space-y-3 max-h-[480px] overflow-y-auto">
        {showRows.map((row) => (
          <FeaturePromptRow key={row.feature} row={row} onRefresh={() => refetch()} />
        ))}
      </div>
    </Panel>
  );
}
