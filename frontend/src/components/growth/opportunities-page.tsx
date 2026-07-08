"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { usePermissions } from "@/hooks/use-permissions";
import type { GrowthOpportunity, Paginated } from "@/lib/types";
import { GrowPageShell } from "@/components/grow/grow-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { QueryError } from "@/components/ui/query-error";
import { ListToolbar, type ListFilter } from "@/components/ui/list-toolbar";
import { useConfirm } from "@/components/ui/modal";

const KIND_LABEL: Record<string, string> = {
  untapped_channel: "Untapped channel",
  upsell: "Upsell",
  cross_sell: "Cross-sell",
  paused_campaign: "Paused campaign",
  reviews_to_chase: "Reviews to chase",
  cold_leads: "Cold leads",
};

const KIND_BADGE: Record<string, "accent" | "info" | "warning" | "success"> = {
  untapped_channel: "info",
  upsell: "success",
  cross_sell: "accent",
  paused_campaign: "warning",
  reviews_to_chase: "warning",
  cold_leads: "accent",
};

function priorityVariant(p: number): "danger" | "warning" | "muted" {
  if (p >= 8) return "danger";
  if (p >= 5) return "warning";
  return "muted";
}

export function OpportunitiesPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { canWrite } = usePermissions();
  const [kindFilter, setKindFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ["growth-opportunities", clientId],
    queryFn: async () => {
      const { data: res } = await api.get<Paginated<GrowthOpportunity>>("/growth/opportunities", {
        params: { clientId, pageSize: 50 },
      });
      return res.items;
    },
    enabled: !!clientId,
  });

  const scan = useMutation({
    mutationFn: async (force: boolean) => {
      const { data: res } = await api.post<{ opportunities?: unknown[]; trace?: { cached?: boolean } }>(
        "/growth/opportunities/scan",
        null,
        { params: { clientId, force } }
      );
      return res;
    },
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["growth-opportunities", clientId] });
      toast(
        res.trace?.cached
          ? "Showing this week's cached scan"
          : `Found ${res.opportunities?.length ?? 0} opportunities`,
        "success"
      );
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const draft = useMutation({
    mutationFn: async (id: string) => {
      const { data: res } = await api.post<{ proposalId: string; proposalLabel: string }>(
        `/growth/opportunities/${id}/draft-action`
      );
      return res;
    },
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["growth-opportunities", clientId] });
      queryClient.invalidateQueries({ queryKey: ["ai-proposals", clientId] });
      toast(`Draft created — approve before sending: ${res.proposalLabel}`, "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const dismiss = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/growth/opportunities/${id}/dismiss`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["growth-opportunities", clientId] });
      toast("Dismissed", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const filtered = useMemo(() => {
    let rows = data ?? [];
    if (kindFilter) rows = rows.filter((o) => o.kind === kindFilter);
    if (statusFilter) rows = rows.filter((o) => o.status === statusFilter);
    return rows;
  }, [data, kindFilter, statusFilter]);

  const kindOptions = useMemo(() => {
    const kinds = new Set((data ?? []).map((o) => o.kind));
    return [
      { value: "", label: "All types" },
      ...Array.from(kinds).map((k) => ({
        value: k,
        label: KIND_LABEL[k] ?? k,
      })),
    ];
  }, [data]);

  const filters: ListFilter[] = [
    {
      id: "kind",
      label: "Type",
      value: kindFilter,
      onChange: setKindFilter,
      options: kindOptions,
    },
    {
      id: "status",
      label: "Status",
      value: statusFilter,
      onChange: setStatusFilter,
      options: [
        { value: "", label: "All statuses" },
        { value: "open", label: "Open" },
        { value: "drafted", label: "Drafted" },
        { value: "dismissed", label: "Dismissed" },
      ],
    },
  ];

  return (
    <GrowPageShell
      testId="opportunities-page"
      title="Growth opportunities"
      subtitle="Weekly AI scan — patterns from client data. Draft actions require approval."
      requireClient
      action={
        <div className="flex flex-wrap gap-2">
          <Btn
            variant="ghost"
            size="sm"
            disabled={scan.isPending || isFetching}
            onClick={() => scan.mutate(false)}
          >
            {isFetching ? "Refreshing…" : "Refresh"}
          </Btn>
          {canWrite && (
            <Btn
              size="sm"
              disabled={scan.isPending}
              data-testid="opportunities-scan-btn"
              onClick={() => scan.mutate(true)}
            >
              {scan.isPending ? "Scanning…" : "Run scan"}
            </Btn>
          )}
        </div>
      }
      toolbar={<ListToolbar filters={filters} testId="opportunities-filters" />}
    >
      <Panel title="AI opportunity cards" subtitle="Each card includes reasoning and a one-click draft action">
        {isLoading ? (
          <PanelSkeleton rows={4} />
        ) : isError ? (
          <QueryError onRetry={() => refetch()} />
        ) : !filtered.length ? (
          <EmptyState
            title={data?.length ? "No matches" : "No opportunities yet"}
            description={
              data?.length
                ? "Try clearing filters."
                : "Run a scan to surface untapped channels, cold leads, reviews to chase, and upsells."
            }
            action={
              canWrite ? (
                <Btn onClick={() => scan.mutate(true)} disabled={scan.isPending}>
                  Run first scan
                </Btn>
              ) : undefined
            }
            icon="chart"
          />
        ) : (
          <ul className="grid gap-4 lg:grid-cols-2" data-testid="opportunities-list">
            {filtered.map((opp) => (
              <li
                key={opp._id}
                className="glass-card flex flex-col gap-3 p-4"
                data-testid={`opportunity-card-${opp._id}`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="space-y-1">
                    <Badge variant={KIND_BADGE[opp.kind] ?? "default"} size="sm">
                      {KIND_LABEL[opp.kind] ?? opp.kind}
                    </Badge>
                    <p className="type-h3 text-text-primary">{opp.title}</p>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    <Badge variant={priorityVariant(opp.priority)} size="sm">
                      P{opp.priority}
                    </Badge>
                    <Badge
                      variant={
                        opp.status === "open"
                          ? "warning"
                          : opp.status === "drafted"
                            ? "success"
                            : "muted"
                      }
                      size="sm"
                    >
                      {opp.status}
                    </Badge>
                  </div>
                </div>

                <p className="type-body text-text-secondary">{opp.reasoning}</p>
                <p className="type-body">
                  <span className="text-text-muted">Recommended: </span>
                  {opp.recommendation}
                </p>

                {opp.signals?.length > 0 && (
                  <ul className="type-caption text-text-muted list-disc space-y-0.5 pl-4">
                    {opp.signals.slice(0, 4).map((s) => (
                      <li key={s}>{s}</li>
                    ))}
                  </ul>
                )}

                <div className="mt-auto flex flex-wrap gap-2 pt-1">
                  {opp.status === "open" && canWrite && (
                    <>
                      <Btn
                        size="sm"
                        data-testid={`opportunity-draft-${opp._id}`}
                        disabled={draft.isPending}
                        onClick={() => draft.mutate(opp._id)}
                      >
                        {draft.isPending ? "Drafting…" : "Draft action"}
                      </Btn>
                      <Btn
                        variant="ghost"
                        size="sm"
                        onClick={async () => {
                          const ok = await confirm({
                            title: "Dismiss opportunity?",
                            message: "This removes the card from your active list.",
                            confirmLabel: "Dismiss",
                            variant: "danger",
                          });
                          if (ok) dismiss.mutate(opp._id);
                        }}
                      >
                        Dismiss
                      </Btn>
                    </>
                  )}
                  {opp.status === "drafted" && opp.proposalId && (
                    <Link href="/tasks">
                      <Btn variant="ghost" size="sm">
                        View in approvals
                      </Btn>
                    </Link>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </GrowPageShell>
  );
}
