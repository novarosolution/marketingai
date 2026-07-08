"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import type { Campaign, CampaignBrief, Paginated } from "@/lib/types";
import { formatINR, formatNumber } from "@/lib/format";
import { GrowPageShell } from "@/components/grow/grow-page-shell";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Chip } from "@/components/ui/chip";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { KpiCard } from "@/components/ui/kpi-card";
import { Markdown } from "@/components/ui/markdown";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { QueryError } from "@/components/ui/query-error";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { Table } from "@/components/ui/table";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";

export function CampaignsPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [goal, setGoal] = useState("");
  const [brief, setBrief] = useState<CampaignBrief | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const debouncedSearch = useDebouncedValue(search, 300);

  const {
    data: campaigns,
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ["campaigns", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Campaign>>("/campaigns", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const filtered = useMemo(() => {
    let rows = campaigns ?? [];
    if (statusFilter) rows = rows.filter((c) => c.status === statusFilter);
    if (debouncedSearch) {
      const q = debouncedSearch.toLowerCase();
      rows = rows.filter(
        (c) => c.name.toLowerCase().includes(q) || c.channel.toLowerCase().includes(q)
      );
    }
    return rows;
  }, [campaigns, statusFilter, debouncedSearch]);

  const totals = useMemo(() => {
    const rows = campaigns ?? [];
    return {
      spend: rows.reduce((s, c) => s + c.spend, 0),
      leads: rows.reduce((s, c) => s + c.kpis.leads, 0),
      live: rows.filter((c) => c.status === "live").length,
    };
  }, [campaigns]);

  const briefMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<CampaignBrief>("/ai/campaign-brief", {
        clientId,
        goal: goal.trim() || `Grow ${client?.name ?? "client"} with paid social + search`,
      });
      return data;
    },
    onSuccess: (data) => {
      setBrief(data);
      toast("Campaign brief generated", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const saveDraftMutation = useMutation({
    mutationFn: async () => {
      if (!brief || !clientId) throw new Error("No brief");
      const totalBudget = brief.channelsBudget.reduce((s, c) => s + c.budgetInr, 0);
      const primaryChannel = brief.channelsBudget[0]?.channel ?? "meta";
      const { data } = await api.post<Campaign>("/campaigns", {
        clientId,
        name: brief.name,
        channel: primaryChannel,
        objective: brief.objective,
        status: "draft",
        budget: totalBudget,
        spend: 0,
      });
      return data;
    },
    onSuccess: () => {
      toast("Draft campaign saved", "success");
      setBrief(null);
      setGoal("");
      queryClient.invalidateQueries({ queryKey: ["campaigns", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <GrowPageShell
      testId="campaigns-page"
      title="Cross-channel campaigns"
      subtitle="Goals, channels, budget, AI briefs, and results across paid media"
      toolbar={
        <ListToolbar
          search={search}
          onSearchChange={setSearch}
          searchPlaceholder="Search campaigns…"
          testId="campaigns-search"
          filters={[
            {
              id: "status",
              label: "Status",
              value: statusFilter,
              onChange: setStatusFilter,
              options: [
                { value: "", label: "All statuses" },
                { value: "draft", label: "Draft" },
                { value: "live", label: "Live" },
                { value: "optimizing", label: "Optimizing" },
                { value: "ended", label: "Ended" },
              ],
            },
          ]}
        />
      }
    >
      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Total spend" value={totals.spend} format={(n) => formatINR(n, true)} index={0} />
        <KpiCard label="Total leads" value={totals.leads} index={1} />
        <KpiCard label="Live campaigns" value={totals.live} index={2} />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Panel
          title="New AI campaign"
          subtitle="Generates a structured brief via backend AI"
          className="lg:col-span-1"
        >
          <textarea
            value={goal}
            onChange={(e) => setGoal(e.target.value)}
            placeholder={`e.g. Launch monsoon offer for ${client?.name ?? "client"} on Meta + Google`}
            rows={3}
            data-testid="campaign-goal-input"
            className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm text-text-primary outline-none focus:border-accent-royal/50"
          />
          <Btn
            className="mt-3 w-full"
            data-testid="campaign-brief-btn"
            disabled={briefMutation.isPending}
            onClick={() => briefMutation.mutate()}
          >
            {briefMutation.isPending ? "Generating…" : "Generate brief"}
          </Btn>

          {brief && (
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className="mt-4 space-y-3 border-t border-border-hairline pt-4"
            >
              <Markdown
                content={`## ${brief.name}\n\n**Objective:** ${brief.objective}\n\n**Audience:** ${brief.audience}\n\n**Offer:** ${brief.offer}\n\n**Timeline:** ${brief.timeline}\n\n**Key KPI:** ${brief.keyKpi}\n\n**Budget:**\n${brief.channelsBudget.map((c) => `- ${c.channel}: ${formatINR(c.budgetInr)} — ${c.rationale}`).join("\n")}\n\n**Ad angles:**\n${brief.adAngles.map((a) => `- ${a}`).join("\n")}`}
              />
              <AiFeedbackBar
                content={`${brief.name}\nObjective: ${brief.objective}\nAudience: ${brief.audience}\nOffer: ${brief.offer}`}
                feature="campaign_brief"
                clientId={clientId}
              />
              <Btn
                className="w-full"
                disabled={saveDraftMutation.isPending}
                onClick={() => saveDraftMutation.mutate()}
              >
                {saveDraftMutation.isPending ? "Saving…" : "Save as draft campaign"}
              </Btn>
            </motion.div>
          )}
        </Panel>

        <div className="lg:col-span-2">
          {isLoading ? (
            <PanelSkeleton rows={4} />
          ) : isError ? (
            <QueryError onRetry={() => refetch()} />
          ) : !filtered.length ? (
            <ModuleEmptyState
              preset={campaigns?.length ? undefined : "campaigns-empty"}
              icon={campaigns?.length ? "search" : undefined}
              title={campaigns?.length ? "No matches" : undefined}
              whatIs={campaigns?.length ? "Adjust filters to find campaigns." : undefined}
              description={
                campaigns?.length
                  ? "Try clearing search or status filters."
                  : "Generate an AI brief in the panel, then save it as a draft campaign."
              }
            />
          ) : (
            <Panel title="Campaign results" subtitle="Cross-channel performance">
              <Table<Campaign>
                data={filtered}
                keyFn={(c) => c._id}
                stickyHeader
                columns={[
                  { key: "name", header: "Campaign", render: (c) => c.name },
                  {
                    key: "channel",
                    header: "Channel",
                    render: (c) => <span className="capitalize">{c.channel}</span>,
                  },
                  {
                    key: "status",
                    header: "Status",
                    render: (c) => <Chip variant={c.status as "live" | "optimizing" | "draft" | "ended"} />,
                  },
                  {
                    key: "budget",
                    header: "Budget",
                    render: (c) => formatINR(c.budget, true),
                  },
                  {
                    key: "spend",
                    header: "Spend",
                    render: (c) => formatINR(c.spend, true),
                  },
                  {
                    key: "roas",
                    header: "ROAS",
                    render: (c) => `${c.kpis.roas.toFixed(2)}x`,
                  },
                  {
                    key: "leads",
                    header: "Leads",
                    render: (c) => formatNumber(c.kpis.leads),
                  },
                ]}
              />
            </Panel>
          )}
        </div>
      </div>
    </GrowPageShell>
  );
}
