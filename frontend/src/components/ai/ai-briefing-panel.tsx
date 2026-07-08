"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { AIProposal, BriefingRead, Paginated } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Chip } from "@/components/ui/chip";
import { Markdown } from "@/components/ui/markdown";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { ContextUsedExpander } from "@/components/ai/context-used-expander";
import { PanelSkeleton } from "@/components/ui/skeleton";

export function AiBriefingPanel() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const { data: briefing, isLoading } = useQuery({
    queryKey: ["ai-briefing", clientId],
    queryFn: async () => {
      const { data } = await api.get<BriefingRead | null>(
        "/ai/assistant/briefing/latest",
        { params: { clientId } }
      );
      return data;
    },
    enabled: !!clientId,
  });

  const { data: proposals } = useQuery({
    queryKey: ["ai-proposals", clientId, "pending"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AIProposal>>("/ai/proposals", {
        params: { clientId, status: "pending", pageSize: 5 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const generate = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<BriefingRead>("/ai/assistant/briefing/generate", {
        clientId,
        force: !!briefing,
      });
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["ai-briefing", clientId] });
      queryClient.invalidateQueries({ queryKey: ["insights", clientId] });
      queryClient.invalidateQueries({ queryKey: ["ai-proposals"] });
      toast("Daily briefing generated", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const approve = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/ai/proposals/${id}/approve`, { note: "" });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["ai-proposals"] });
      toast("Proposal approved", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (!clientId) return null;

  return (
    <Panel
      title="AI Daily Briefing"
      subtitle="Prioritized insights + Plan B for underperformance"
      action={
        <Btn
          variant="ghost"
          className="text-xs"
          disabled={generate.isPending}
          onClick={() => generate.mutate()}
        >
          {briefing ? "Refresh" : "Generate"}
        </Btn>
      }
    >
      {isLoading ? (
        <PanelSkeleton rows={4} />
      ) : !briefing ? (
        <p className="text-sm text-text-muted">
          No briefing yet today. Generate one to get prioritized actions and a Plan B.
        </p>
      ) : (
        <div className="space-y-4">
          <Markdown content={briefing.summary} />
          <AiFeedbackBar content={briefing.summary} feature="briefing" clientId={clientId} className="mt-2" />
          <ContextUsedExpander contextUsed={briefing.contextUsed} />
          <ul className="space-y-2">
            {briefing.priorities.map((p) => (
              <li
                key={p.rank}
                className="flex gap-2 rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-sm"
              >
                <Chip variant={p.type} label={p.type} className="shrink-0 text-[10px]" />
                <div>
                  <p className="font-medium">{p.title}</p>
                  <p className="text-xs text-text-muted mt-0.5">{p.detail}</p>
                </div>
              </li>
            ))}
          </ul>
          {briefing.planB && (
            <div className="rounded-card border border-status-amber/30 bg-status-amber/5 p-3 text-sm">
              <p className="font-medium text-amber-300">Plan B</p>
              <p className="text-xs text-text-muted mt-1">
                When: {briefing.planB.trigger}
              </p>
              <p className="mt-1">{briefing.planB.action}</p>
            </div>
          )}
        </div>
      )}

      {proposals && proposals.length > 0 && (
        <div className="mt-4 border-t border-border-hairline pt-3">
          <p className="text-xs font-medium text-text-muted mb-2">
            Awaiting approval
          </p>
          <ul className="space-y-1">
            {proposals.map((p) => (
              <li
                key={p._id}
                className="flex items-center justify-between gap-2 text-xs"
              >
                <span>{p.action.label}</span>
                <Btn
                  variant="ghost"
                  className="text-[10px] px-2 py-0.5"
                  onClick={() => approve.mutate(p._id)}
                >
                  Approve
                </Btn>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Panel>
  );
}
