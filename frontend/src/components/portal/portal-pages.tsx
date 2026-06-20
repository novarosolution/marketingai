"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { usePortalBranding } from "@/contexts/portal-branding-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { Invoice, Paginated, SocialPost } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { PortalPageShell } from "@/components/portal/portal-page-shell";
import { DashboardKpiCard } from "@/components/dashboard/dashboard-kpi-card";
import { cn } from "@/lib/cn";

function fmtInr(n: number) {
  return `₹${n.toLocaleString("en-IN", { minimumFractionDigits: 0 })}`;
}

export function PortalDashboardPage() {
  const branding = usePortalBranding();
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["portal-dashboard"],
    queryFn: async () => {
      const { data } = await api.get("/portal/dashboard", { params: { range: "30d" } });
      return data as {
        overview: { kpis: Record<string, number>; deltas: Record<string, number> };
        dashboards: { name: string; widgets: { title: string; type: string }[] }[];
      };
    },
  });

  if (isLoading) return <PanelSkeleton rows={4} />;

  if (isError) return <QueryError onRetry={() => refetch()} />;

  const kpis = data?.overview?.kpis || {};
  const deltas = data?.overview?.deltas || {};

  return (
    <PortalPageShell
      testId="portal-dashboard"
      title={branding?.brandName ? `Welcome, ${branding.brandName}` : "Dashboard"}
      subtitle="Your marketing performance at a glance"
    >
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <DashboardKpiCard
          label="Revenue"
          value={kpis.revenue || 0}
          format={(n) => fmtInr(n)}
          delta={deltas.revenue}
          index={0}
          testId="portal-kpi-revenue"
        />
        <DashboardKpiCard
          label="Leads"
          value={kpis.leads || 0}
          delta={deltas.leads}
          index={1}
          testId="portal-kpi-leads"
        />
        <DashboardKpiCard
          label="ROAS"
          value={kpis.roas || 0}
          format={(n) => n.toFixed(1)}
          suffix="x"
          delta={deltas.roas}
          index={2}
          testId="portal-kpi-roas"
        />
        <DashboardKpiCard
          label="Spend"
          value={kpis.spend || 0}
          format={(n) => fmtInr(n)}
          delta={deltas.spend}
          index={3}
          testId="portal-kpi-spend"
        />
      </div>

      {(data?.dashboards || []).length > 0 ? (
        data!.dashboards.map((d) => (
          <Panel key={d.name} title={d.name} className="mt-4">
            <ul className="flex flex-wrap gap-2">
              {d.widgets.map((w) => (
                <li
                  key={w.title}
                  className="rounded-card border border-border-hairline px-3 py-2 text-xs text-text-secondary"
                >
                  {w.title}
                </li>
              ))}
            </ul>
          </Panel>
        ))
      ) : (
        <EmptyState
          icon="chart"
          title="Dashboard widgets"
          description="Your agency will add performance widgets here as campaigns run."
          className="mt-4"
        />
      )}
    </PortalPageShell>
  );
}

export function PortalReportsPage() {
  const { toast } = useToast();
  const download = useMutation({
    mutationFn: async () => {
      const res = await api.get("/portal/reports/pdf", {
        params: { range: "30d" },
        responseType: "blob",
      });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = "report.pdf";
      a.click();
      URL.revokeObjectURL(url);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <PortalPageShell
      testId="portal-reports"
      title="Reports"
      subtitle="Download your branded performance report"
    >
      <Panel title="Performance report">
        <p className="text-sm text-text-muted mb-4">
          PDF report for the last 30 days — revenue, leads, campaigns, and recommendations.
        </p>
        <Btn
          onClick={() => download.mutate()}
          disabled={download.isPending}
          loading={download.isPending}
          data-testid="portal-download-report"
        >
          Download PDF
        </Btn>
      </Panel>
    </PortalPageShell>
  );
}

export function PortalApprovalsPage() {
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["portal-approvals"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<SocialPost>>("/portal/approvals/posts");
      return data.items;
    },
  });

  const act = useMutation({
    mutationFn: async ({ id, action }: { id: string; action: "approve" | "reject" }) => {
      await api.post(`/portal/approvals/posts/${id}/${action}`, { note: "" });
    },
    onSuccess: (_, vars) => {
      toast(vars.action === "approve" ? "Approved — ready to publish" : "Changes requested", "success");
      queryClient.invalidateQueries({ queryKey: ["portal-approvals"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <PortalPageShell
      testId="portal-approvals"
      title="Content approvals"
      subtitle="Review posts before they go live — one tap to approve"
    >
      {isLoading ? (
        <PanelSkeleton rows={3} />
      ) : isError ? (
        <QueryError onRetry={() => refetch()} />
      ) : !data?.length ? (
        <EmptyState
          icon="inbox"
          title="All caught up"
          description="No posts waiting for your approval right now."
        />
      ) : (
        <div className="space-y-4">
          {data.map((post) => (
            <article
              key={post._id}
              className="rounded-card-lg border border-border-hairline bg-navy-base/40 p-4 sm:p-5 space-y-4"
              data-testid={`portal-approval-${post._id}`}
            >
              <p className="text-sm whitespace-pre-wrap leading-relaxed">{post.content}</p>
              <p className="text-xs text-text-muted">
                {post.scheduledAt
                  ? `Scheduled ${new Date(post.scheduledAt).toLocaleString()}`
                  : "Not yet scheduled"}
              </p>
              <div className="flex flex-col gap-2 sm:flex-row">
                <Btn
                  className="flex-1 sm:flex-none min-h-[44px] text-base sm:text-sm"
                  onClick={() => act.mutate({ id: post._id, action: "approve" })}
                  disabled={act.isPending}
                  data-testid="portal-approve-btn"
                >
                  ✓ Approve
                </Btn>
                <Btn
                  variant="ghost"
                  className="flex-1 sm:flex-none min-h-[44px]"
                  onClick={() => act.mutate({ id: post._id, action: "reject" })}
                  disabled={act.isPending}
                  data-testid="portal-reject-btn"
                >
                  Request changes
                </Btn>
              </div>
            </article>
          ))}
        </div>
      )}
    </PortalPageShell>
  );
}

export function PortalInvoicesPage() {
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["portal-invoices"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Invoice>>("/portal/invoices");
      return data.items;
    },
  });

  return (
    <PortalPageShell testId="portal-invoices" title="Invoices" subtitle="View and pay outstanding invoices">
      {isLoading ? (
        <PanelSkeleton rows={3} />
      ) : isError ? (
        <QueryError onRetry={() => refetch()} />
      ) : !data?.length ? (
        <EmptyState
          icon="folder"
          title="No invoices"
          description="Invoices from your agency will appear here."
        />
      ) : (
        <div className="space-y-3">
          {data.map((inv) => (
            <div
              key={inv._id}
              className="rounded-card-lg border border-border-hairline bg-navy-deep/40 p-4 flex flex-wrap justify-between gap-3 items-center"
              data-testid={`portal-invoice-${inv._id}`}
            >
              <div>
                <p className="font-medium text-sm">{inv.invoiceNumber}</p>
                <p className="text-xs text-text-muted">
                  {fmtInr(inv.amount)} · due {new Date(inv.dueDate).toLocaleDateString()}
                </p>
                <p
                  className={cn(
                    "text-xs capitalize mt-1 font-medium",
                    inv.status === "paid" ? "text-status-green" : "text-accent-cyan"
                  )}
                >
                  {inv.status}
                </p>
              </div>
              {inv.paymentLink && inv.status !== "paid" && (
                <a
                  href={inv.paymentLink}
                  target="_blank"
                  rel="noreferrer"
                  className="text-sm px-5 py-2.5 min-h-[44px] inline-flex items-center rounded-card bg-accent-gradient text-navy-deep font-medium"
                  data-testid="portal-pay-invoice"
                >
                  Pay now
                </a>
              )}
            </div>
          ))}
        </div>
      )}
    </PortalPageShell>
  );
}

export interface PortalMessage {
  _id: string;
  senderType: "client" | "agency";
  senderName: string;
  body: string;
  createdAt: string;
}

export function PortalMessagesPage() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [text, setText] = useState("");

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["portal-messages"],
    queryFn: async () => {
      const { data } = await api.get<PortalMessage[]>("/portal/messages");
      return data;
    },
  });

  const send = useMutation({
    mutationFn: async (body: string) => {
      await api.post("/portal/messages", { body });
    },
    onSuccess: () => {
      setText("");
      queryClient.invalidateQueries({ queryKey: ["portal-messages"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <PortalPageShell testId="portal-messages" title="Messages" subtitle="Chat with your marketing team">
      <Panel title="Conversation">
        {isLoading ? (
          <PanelSkeleton rows={4} />
        ) : isError ? (
          <QueryError onRetry={() => refetch()} />
        ) : !(data || []).length ? (
          <EmptyState
            icon="inbox"
            title="No messages yet"
            description="Send a message to start a conversation with your team."
            className="mb-4"
          />
        ) : (
          <ul className="space-y-3 max-h-[min(24rem,50vh)] overflow-y-auto mb-4 pr-1">
            {(data || []).map((m) => (
              <li
                key={m._id}
                className={cn(
                  "rounded-card px-3 py-2.5 text-sm max-w-[85%]",
                  m.senderType === "client"
                    ? "ml-auto bg-accent-royal/20 text-right"
                    : "bg-navy-deep/60"
                )}
              >
                <p className="text-[10px] text-text-muted mb-0.5">{m.senderName}</p>
                <p className="leading-relaxed">{m.body}</p>
                <p className="text-[9px] text-text-muted mt-1">
                  {new Date(m.createdAt).toLocaleString()}
                </p>
              </li>
            ))}
          </ul>
        )}
        <div className="flex gap-2">
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Type a message…"
            aria-label="Message"
            className="flex-1 rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2.5 text-sm min-h-[44px]"
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && text.trim()) {
                e.preventDefault();
                send.mutate(text.trim());
              }
            }}
            data-testid="portal-message-input"
          />
          <Btn
            disabled={!text.trim() || send.isPending}
            loading={send.isPending}
            onClick={() => send.mutate(text.trim())}
            className="min-h-[44px]"
            data-testid="portal-message-send"
          >
            Send
          </Btn>
        </div>
      </Panel>
    </PortalPageShell>
  );
}
