"use client";

import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { ProposedActionSummary } from "@/lib/types";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/cn";

export function ProposalCards({
  proposals,
  className,
}: {
  proposals: ProposedActionSummary[];
  className?: string;
}) {
  const { toast } = useToast();
  const qc = useQueryClient();

  const approve = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/ai/proposals/${id}/approve`, { note: "Approved from Strategist" });
    },
    onSuccess: () => {
      toast("Proposal approved — execute from AI Proposals when ready", "success");
      qc.invalidateQueries({ queryKey: ["ai-proposals"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (!proposals.length) return null;

  return (
    <div className={cn("space-y-2 mt-3", className)} data-testid="proposal-cards">
      <p className="type-label text-status-amber">
        Draft actions — approval required
      </p>
      {proposals.map((p) => (
        <div
          key={p._id}
          className="rounded-card border border-status-amber/30 bg-status-amber/5 p-3 type-caption"
        >
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <span className="type-label text-text-primary">{p.label}</span>
            <Badge variant="warning" size="sm">
              {p.risk}
            </Badge>
          </div>
          <div className="flex flex-wrap gap-2 mt-2">
            <Btn
              variant="ghost"
              className="text-xs"
              disabled={approve.isPending}
              onClick={() => approve.mutate(p._id)}
            >
              Approve draft
            </Btn>
            <Link href="/settings?tab=ai" className="text-accent-cyan hover:underline self-center">
              View all proposals
            </Link>
          </div>
        </div>
      ))}
    </div>
  );
}
