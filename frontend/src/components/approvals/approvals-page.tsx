"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { AnimatePresence } from "framer-motion";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { AIProposal, ApprovalRequest, Paginated } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { Badge } from "@/components/ui/badge";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { QueryError } from "@/components/ui/query-error";
import { PullToRefresh } from "@/components/ui/pull-to-refresh";
import { BottomSheet } from "@/components/ui/bottom-sheet";
import { ContentReveal, AnimatedListItem, HoverLift } from "@/components/ui/motion";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { useState } from "react";
import { enqueueAction } from "@/lib/offline-queue";
import { useOnlineStatus } from "@/hooks/use-offline";
import { cn } from "@/lib/cn";

function ApproveBtn({
  pending,
  success,
  onClick,
  className,
}: {
  pending: boolean;
  success: boolean;
  onClick: (e: React.MouseEvent) => void;
  className?: string;
}) {
  return (
    <Btn
      variant="primary"
      className={cn(
        "min-h-[44px] flex-1 text-xs transition-colors duration-fast",
        success && "border-status-green/40 bg-status-green/15 text-status-green shadow-none",
        className
      )}
      disabled={pending || success}
      onClick={onClick}
    >
      {success ? (
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden>✓</span>
          Approved
        </span>
      ) : pending ? (
        "Approving…"
      ) : (
        "Approve"
      )}
    </Btn>
  );
}

export function ApprovalsPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const qc = useQueryClient();
  const online = useOnlineStatus();
  const [selected, setSelected] = useState<AIProposal | null>(null);
  const [justApproved, setJustApproved] = useState<string | null>(null);

  const flashApproved = (id: string) => {
    setJustApproved(id);
    window.setTimeout(() => setJustApproved((cur) => (cur === id ? null : cur)), 1400);
  };

  const proposalsQ = useQuery({
    queryKey: ["ai-proposals-pending", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AIProposal>>("/ai/proposals", {
        params: { status: "pending", pageSize: 50, clientId: clientId || undefined },
      });
      return data.items;
    },
    refetchInterval: 20_000,
  });

  const approvalsQ = useQuery({
    queryKey: ["approvals-pending", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<ApprovalRequest>>("/approvals", {
        params: { status: "pending", pageSize: 50, clientId: clientId || undefined },
      });
      return data.items;
    },
    refetchInterval: 20_000,
  });

  const approveProposal = useMutation({
    mutationFn: async (id: string) => {
      if (!online) {
        await enqueueAction({ method: "POST", url: `/ai/proposals/${id}/approve`, body: { note: "" } });
        return { offline: true };
      }
      await api.post(`/ai/proposals/${id}/approve`, { note: "" });
    },
    onSuccess: (res, id) => {
      flashApproved(id);
      qc.invalidateQueries({ queryKey: ["ai-proposals-pending"] });
      qc.invalidateQueries({ queryKey: ["command-center"] });
      toast(res && "offline" in res ? "Queued — will approve when online" : "Approved — execute when ready", "success");
      setSelected(null);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const rejectProposal = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/ai/proposals/${id}/reject`, { note: "" });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["ai-proposals-pending"] });
      setSelected(null);
      toast("Rejected", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const reviewApproval = useMutation({
    mutationFn: async ({ id, action }: { id: string; action: "approve" | "reject" }) => {
      if (!online) {
        await enqueueAction({ method: "POST", url: `/approvals/${id}/${action}`, body: { note: "" } });
        return { offline: true };
      }
      await api.post(`/approvals/${id}/${action}`, { note: "" });
    },
    onSuccess: (res, { id, action }) => {
      if (action === "approve") flashApproved(id);
      qc.invalidateQueries({ queryKey: ["approvals-pending"] });
      toast(res && "offline" in res ? "Queued for sync" : "Updated", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const loading = proposalsQ.isLoading || approvalsQ.isLoading;
  const proposals = proposalsQ.data ?? [];
  const approvals = approvalsQ.data ?? [];
  const total = proposals.length + approvals.length;

  const refresh = async () => {
    await Promise.all([proposalsQ.refetch(), approvalsQ.refetch()]);
  };

  if (proposalsQ.isError || approvalsQ.isError) {
    return <QueryError onRetry={refresh} />;
  }

  return (
    <PullToRefresh onRefresh={refresh} className="pb-16" disabled={loading}>
      <div data-testid="approvals-page">
        <div className="mb-4 flex items-center justify-between gap-2">
          <div>
            <p className="type-h3 text-text-primary">Queue</p>
            <p className="type-caption text-text-muted">AI drafts and requests — approval-gated before send/spend</p>
          </div>
          <Badge>{total}</Badge>
        </div>

        <ContentReveal
          loading={loading}
          skeleton={
            <div className="space-y-3">
              <PanelSkeleton rows={2} />
              <PanelSkeleton rows={2} />
            </div>
          }
        >
          {total === 0 ? (
            <ModuleEmptyState preset="approvals-clear" />
          ) : (
            <div className="space-y-4">
              {proposals.length > 0 && (
                <section>
                  <h2 className="mb-2 type-label">AI proposals</h2>
                  <div className="space-y-2">
                    <AnimatePresence initial={false}>
                      {proposals.map((p) => (
                        <AnimatedListItem key={p._id}>
                          <HoverLift>
                            <div
                              role="button"
                              tabIndex={0}
                              className="glass-card cursor-pointer rounded-card p-4 min-h-[72px] outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan"
                              onClick={() => setSelected(p)}
                              onKeyDown={(e) => {
                                if (e.key === "Enter" || e.key === " ") {
                                  e.preventDefault();
                                  setSelected(p);
                                }
                              }}
                              data-testid="approval-proposal-card"
                            >
                              <p className="text-[10px] text-text-muted uppercase">{p.action?.kind?.replace(/_/g, " ") ?? "proposal"}</p>
                              <p className="text-sm font-medium mt-0.5">{p.action?.label || "Pending draft"}</p>
                              <p className="text-xs text-text-muted mt-1 line-clamp-2">{p.source}</p>
                              <div className="mt-3 flex gap-2">
                                <ApproveBtn
                                  pending={approveProposal.isPending}
                                  success={justApproved === p._id}
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    approveProposal.mutate(p._id);
                                  }}
                                />
                                <Btn
                                  variant="ghost"
                                  className="min-h-[44px] text-xs"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    setSelected(p);
                                  }}
                                >
                                  Review
                                </Btn>
                              </div>
                            </div>
                          </HoverLift>
                        </AnimatedListItem>
                      ))}
                    </AnimatePresence>
                  </div>
                </section>
              )}

              {approvals.length > 0 && (
                <section>
                  <h2 className="mb-2 type-label">Requests</h2>
                  <div className="space-y-2">
                    <AnimatePresence initial={false}>
                      {approvals.map((a) => (
                        <AnimatedListItem key={a._id}>
                          <Panel className="p-4 min-h-[72px]" data-testid="approval-request-card">
                            <p className="text-sm font-medium">{a.resourceLabel}</p>
                            <p className="text-xs text-text-muted mt-1">{a.resourceType} · {a.status}</p>
                            <div className="mt-3 flex gap-2">
                              <ApproveBtn
                                pending={reviewApproval.isPending}
                                success={justApproved === a._id}
                                className="min-h-[44px]"
                                onClick={() => reviewApproval.mutate({ id: a._id, action: "approve" })}
                              />
                              <Btn
                                variant="ghost"
                                className="min-h-[44px] text-xs"
                                onClick={() => reviewApproval.mutate({ id: a._id, action: "reject" })}
                              >
                                Reject
                              </Btn>
                            </div>
                          </Panel>
                        </AnimatedListItem>
                      ))}
                    </AnimatePresence>
                  </div>
                </section>
              )}
            </div>
          )}
        </ContentReveal>

        <BottomSheet open={!!selected} onClose={() => setSelected(null)} title="Review proposal" testId="approval-bottom-sheet">
          {selected && (
            <div className="space-y-3">
              <p className="text-sm font-medium">{selected.action?.label || "Proposal"}</p>
              <p className="text-xs text-text-secondary">Source: {selected.source} · Risk: {selected.action?.risk}</p>
              {selected.action?.payload && (
                <pre className="max-h-40 overflow-auto rounded-card bg-navy-deep/50 p-2 text-[10px] text-text-muted">
                  {JSON.stringify(selected.action.payload, null, 2)}
                </pre>
              )}
              <p className="text-[10px] text-text-muted italic">Approving does not send — execute separately after review.</p>
            </div>
          )}
          {selected && (
            <div className="mt-4 flex gap-2">
              <ApproveBtn
                pending={approveProposal.isPending}
                success={justApproved === selected._id}
                className="min-h-[48px]"
                onClick={() => approveProposal.mutate(selected._id)}
              />
              <Btn variant="ghost" className="min-h-[48px]" onClick={() => rejectProposal.mutate(selected._id)}>
                Reject
              </Btn>
            </div>
          )}
        </BottomSheet>

        <p className="mt-6 text-center text-[10px] text-text-muted">
          <Link href="/" className="text-accent-cyan">Command center</Link> · All sends remain approval-gated
        </p>
      </div>
    </PullToRefresh>
  );
}
