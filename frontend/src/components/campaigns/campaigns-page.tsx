"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { Campaign, CampaignBrief, Paginated } from "@/lib/types";
import { formatINR, formatNumber } from "@/lib/format";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Chip } from "@/components/ui/chip";
import { EmptyState } from "@/components/ui/empty-state";
import { Markdown } from "@/components/ui/markdown";
import { PanelSkeleton } from "@/components/ui/skeleton";

export function CampaignsPage() {
  const { clientId, client } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [goal, setGoal] = useState("");
  const [brief, setBrief] = useState<CampaignBrief | null>(null);

  const { data: campaigns, isLoading } = useQuery({
    queryKey: ["campaigns", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Campaign>>("/campaigns", {
        params: { clientId, pageSize: 50 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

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
    onError: (e) => toast(getErrorMessage(e)),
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
    onError: (e) => toast(getErrorMessage(e)),
  });

  if (!clientId) {
    return (
      <EmptyState
        title="No client selected"
        description="Pick a client from the top bar to view campaigns."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-3">
        {/* New AI campaign */}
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
            className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm text-text-primary outline-none focus:border-accent-royal/50"
          />
          <Btn
            className="mt-3 w-full"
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

        {/* Campaign grid */}
        <div className="lg:col-span-2">
          {isLoading ? (
            <PanelSkeleton rows={4} />
          ) : (campaigns ?? []).length === 0 ? (
            <EmptyState
              title="No campaigns yet"
              description="Generate an AI brief and save it as a draft, or check back after seeding."
            />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {(campaigns ?? []).map((c, i) => (
                <motion.div
                  key={c._id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.04 }}
                  className="glass-card flex flex-col p-5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-heading text-base font-semibold text-text-primary">
                      {c.name}
                    </h3>
                    <Chip variant={c.status as "live" | "optimizing" | "draft" | "ended"} />
                  </div>
                  <p className="mt-1 text-xs capitalize text-text-muted">{c.channel}</p>
                  <p className="mt-2 line-clamp-2 text-sm text-text-secondary">
                    {c.objective}
                  </p>
                  <div className="mt-4 grid grid-cols-3 gap-2 border-t border-border-hairline pt-4 text-center">
                    <div>
                      <p className="text-[10px] uppercase text-text-muted">Spend</p>
                      <p className="text-sm font-medium text-text-primary">
                        {formatINR(c.spend, true)}
                      </p>
                    </div>
                    <div>
                      <p className="text-[10px] uppercase text-text-muted">ROAS</p>
                      <p className="text-sm font-medium text-text-primary">
                        {c.kpis.roas.toFixed(2)}x
                      </p>
                    </div>
                    <div>
                      <p className="text-[10px] uppercase text-text-muted">Leads</p>
                      <p className="text-sm font-medium text-text-primary">
                        {formatNumber(c.kpis.leads)}
                      </p>
                    </div>
                  </div>
                </motion.div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
