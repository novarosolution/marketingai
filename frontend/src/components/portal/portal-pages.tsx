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
import { cn } from "@/lib/cn";

function fmtInr(n: number) {
  return `₹${n.toLocaleString("en-IN", { minimumFractionDigits: 0 })}`;
}

export function PortalDashboardPage() {
  const branding = usePortalBranding();
  const { data, isLoading } = useQuery({
    queryKey: ["portal-dashboard"],
    queryFn: async () => {
      const { data } = await api.get("/portal/dashboard", { params: { range: "30d" } });
      return data as {
        overview: { kpis: Record<string, number>; deltas: Record<string, number> };
        dashboards: { name: string; widgets: { title: string; type: string }[] }[];
      };
    },
  });

  if (isLoading) return <PanelSkeleton />;

  const kpis = data?.overview?.kpis || {};
  const cards = [
    { label: "Revenue", value: fmtInr(kpis.revenue || 0) },
    { label: "Leads", value: String(kpis.leads || 0) },
    { label: "ROAS", value: `${(kpis.roas || 0).toFixed(1)}x` },
    { label: "Spend", value: fmtInr(kpis.spend || 0) },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold">
          Welcome{branding?.brandName ? ` to ${branding.brandName}` : ""}
        </h1>
        <p className="text-sm text-text-muted mt-1">
          Your marketing performance at a glance (read-only)
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((c) => (
          <Panel key={c.label} title={c.label}>
            <p className="text-2xl font-heading">{c.value}</p>
          </Panel>
        ))}
      </div>
      {(data?.dashboards || []).map((d) => (
        <Panel key={d.name} title={d.name}>
          <ul className="flex flex-wrap gap-2">
            {d.widgets.map((w) => (
              <li
                key={w.title}
                className="rounded-card border border-border-hairline px-3 py-2 text-xs text-text-secondary"
              >
                {w.title} · {w.type}
              </li>
            ))}
          </ul>
        </Panel>
      ))}
    </div>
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
    <div className="space-y-4">
      <h1 className="font-heading text-2xl font-bold">Reports</h1>
      <Panel title="Performance report">
        <p className="text-sm text-text-muted mb-4">
          Download your branded PDF report for the last 30 days.
        </p>
        <Btn onClick={() => download.mutate()} disabled={download.isPending}>
          {download.isPending ? "Generating…" : "Download PDF"}
        </Btn>
      </Panel>
    </div>
  );
}

export function PortalApprovalsPage() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const { data, isLoading } = useQuery({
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
    onSuccess: () => {
      toast("Updated", "success");
      queryClient.invalidateQueries({ queryKey: ["portal-approvals"] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <div className="space-y-4">
      <h1 className="font-heading text-2xl font-bold">Content approvals</h1>
      <p className="text-sm text-text-muted">Review posts before they go live.</p>
      {isLoading ? (
        <PanelSkeleton />
      ) : !data?.length ? (
        <Panel title="All caught up">No posts pending your approval.</Panel>
      ) : (
        data.map((post) => (
          <div
            key={post._id}
            className="rounded-card border border-border-hairline bg-navy-deep/40 p-4 space-y-3"
          >
            <p className="text-sm whitespace-pre-wrap">{post.content}</p>
            <p className="text-xs text-text-muted">
              Scheduled:{" "}
              {post.scheduledAt
                ? new Date(post.scheduledAt).toLocaleString()
                : "Not scheduled"}
            </p>
            <div className="flex gap-2">
              <Btn onClick={() => act.mutate({ id: post._id, action: "approve" })}>
                Approve
              </Btn>
              <Btn variant="ghost" onClick={() => act.mutate({ id: post._id, action: "reject" })}>
                Request changes
              </Btn>
            </div>
          </div>
        ))
      )}
    </div>
  );
}

export function PortalInvoicesPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["portal-invoices"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Invoice>>("/portal/invoices");
      return data.items;
    },
  });

  return (
    <div className="space-y-4">
      <h1 className="font-heading text-2xl font-bold">Invoices</h1>
      {isLoading ? (
        <PanelSkeleton />
      ) : !data?.length ? (
        <Panel title="No invoices">Nothing to show yet.</Panel>
      ) : (
        data.map((inv) => (
          <div
            key={inv._id}
            className="rounded-card border border-border-hairline bg-navy-deep/40 p-4 flex flex-wrap justify-between gap-3"
          >
            <div>
              <p className="font-medium text-sm">{inv.invoiceNumber}</p>
              <p className="text-xs text-text-muted">
                {fmtInr(inv.amount)} · due {new Date(inv.dueDate).toLocaleDateString()}
              </p>
              <p className={cn("text-xs capitalize mt-1", inv.status === "paid" ? "text-status-green" : "text-accent-cyan")}>
                {inv.status}
              </p>
            </div>
            {inv.paymentLink && inv.status !== "paid" && (
              <a
                href={inv.paymentLink}
                target="_blank"
                rel="noreferrer"
                className="text-sm self-center px-4 py-2 rounded-card bg-accent-gradient text-navy-deep font-medium"
              >
                Pay now
              </a>
            )}
          </div>
        ))
      )}
    </div>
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

  const { data, isLoading } = useQuery({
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
    <div className="space-y-4">
      <h1 className="font-heading text-2xl font-bold">Messages</h1>
      <Panel title="Chat with your team">
        {isLoading ? (
          <PanelSkeleton />
        ) : (
          <ul className="space-y-3 max-h-96 overflow-y-auto mb-4">
            {(data || []).map((m) => (
              <li
                key={m._id}
                className={cn(
                  "rounded-card px-3 py-2 text-sm max-w-[85%]",
                  m.senderType === "client"
                    ? "ml-auto bg-accent-royal/20 text-right"
                    : "bg-navy-deep/60"
                )}
              >
                <p className="text-[10px] text-text-muted mb-0.5">{m.senderName}</p>
                <p>{m.body}</p>
              </li>
            ))}
          </ul>
        )}
        <div className="flex gap-2">
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Type a message…"
            className="flex-1 rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
            onKeyDown={(e) => {
              if (e.key === "Enter" && text.trim()) send.mutate(text.trim());
            }}
          />
          <Btn
            disabled={!text.trim() || send.isPending}
            onClick={() => send.mutate(text.trim())}
          >
            Send
          </Btn>
        </div>
      </Panel>
    </div>
  );
}
