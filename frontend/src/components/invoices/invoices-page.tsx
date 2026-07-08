"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  Contact,
  Estimate,
  Invoice,
  InvoiceLineItem,
  InvoiceStats,
  Paginated,
} from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { AsyncContent } from "@/components/ui/loading-state";
import { InvoiceStatusBadge } from "@/components/ui/status-badge";
import { Table } from "@/components/ui/table";
import { RunPageShell } from "@/components/run/run-page-shell";
import { useConfirm } from "@/components/ui/modal";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { apiUrl } from "@/lib/api-base";
import { authHeaders } from "@/lib/auth-token";
import { cn } from "@/lib/cn";

const TABS = ["Invoices", "Estimates", "Payments"] as const;
const GST_RATES = [0, 5, 12, 18];
const STATUS_COLORS: Record<string, string> = {
  draft: "text-text-muted",
  sent: "text-accent-cyan",
  paid: "text-status-green",
  overdue: "text-status-red",
  converted: "text-accent-cyan",
};

function fmtInr(n: number) {
  return `₹${n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function emptyItem(): InvoiceLineItem {
  return { description: "", quantity: 1, rate: 0, amount: 0 };
}

function computePreview(items: InvoiceLineItem[], taxRate: number) {
  const normalized = items.map((i) => ({
    ...i,
    amount: Math.round(i.quantity * i.rate * 100) / 100,
  }));
  const subtotal = normalized.reduce((s, i) => s + i.amount, 0);
  const tax = Math.round(subtotal * (taxRate / 100) * 100) / 100;
  return { items: normalized, subtotal, tax, amount: subtotal + tax };
}

function LineItemsEditor({
  items,
  taxRate,
  onChange,
}: {
  items: InvoiceLineItem[];
  taxRate: number;
  onChange: (items: InvoiceLineItem[]) => void;
}) {
  const preview = computePreview(items, taxRate);

  return (
    <div className="space-y-3">
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-text-muted border-b border-border-hairline">
              <th className="pb-2 pr-2">Description</th>
              <th className="pb-2 pr-2 w-16">Qty</th>
              <th className="pb-2 pr-2 w-24">Rate (₹)</th>
              <th className="pb-2 w-20 text-right">Amount</th>
              <th className="w-8" />
            </tr>
          </thead>
          <tbody>
            {items.map((item, idx) => (
              <tr key={idx}>
                <td className="py-1 pr-2">
                  <input
                    value={item.description}
                    onChange={(e) => {
                      const next = [...items];
                      next[idx] = { ...next[idx], description: e.target.value };
                      onChange(next);
                    }}
                    placeholder="Service or product"
                    className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-2 py-1.5"
                  />
                </td>
                <td className="py-1 pr-2">
                  <input
                    type="number"
                    min={0}
                    value={item.quantity}
                    onChange={(e) => {
                      const next = [...items];
                      next[idx] = { ...next[idx], quantity: Number(e.target.value) };
                      onChange(next);
                    }}
                    className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-2 py-1.5"
                  />
                </td>
                <td className="py-1 pr-2">
                  <input
                    type="number"
                    min={0}
                    value={item.rate}
                    onChange={(e) => {
                      const next = [...items];
                      next[idx] = { ...next[idx], rate: Number(e.target.value) };
                      onChange(next);
                    }}
                    className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-2 py-1.5"
                  />
                </td>
                <td className="py-1 text-right text-text-secondary">
                  {fmtInr(item.quantity * item.rate)}
                </td>
                <td className="py-1 pl-1">
                  {items.length > 1 && (
                    <button
                      type="button"
                      className="text-status-red text-[10px]"
                      onClick={() => onChange(items.filter((_, i) => i !== idx))}
                    >
                      ✕
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Btn variant="ghost" onClick={() => onChange([...items, emptyItem()])}>
        + Add line item
      </Btn>
      <div className="rounded-card border border-border-hairline bg-navy-deep/40 p-3 text-sm space-y-1 max-w-xs ml-auto">
        <div className="flex justify-between">
          <span className="text-text-muted">Subtotal</span>
          <span>{fmtInr(preview.subtotal)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-text-muted">GST ({taxRate}%)</span>
          <span>{fmtInr(preview.tax)}</span>
        </div>
        <div className="flex justify-between font-medium pt-1 border-t border-border-hairline">
          <span>Total</span>
          <span className="text-accent-cyan">{fmtInr(preview.amount)}</span>
        </div>
      </div>
    </div>
  );
}

export function InvoicesPage() {
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [tab, setTab] = useState<(typeof TABS)[number]>("Invoices");
  const [editing, setEditing] = useState<"invoice" | "estimate" | null>(null);
  const [editId, setEditId] = useState<string | null>(null);
  const [contactId, setContactId] = useState("");
  const [items, setItems] = useState<InvoiceLineItem[]>([emptyItem()]);
  const [taxRate, setTaxRate] = useState(18);
  const [notes, setNotes] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [validUntil, setValidUntil] = useState("");
  const [sendChannels, setSendChannels] = useState<string[]>(["email", "whatsapp"]);
  const [sendTarget, setSendTarget] = useState<{ type: "invoice" | "estimate"; id: string } | null>(
    null
  );

  useEffect(() => {
    const d = new Date();
    d.setDate(d.getDate() + 14);
    setDueDate(d.toISOString().slice(0, 10));
    const v = new Date();
    v.setDate(v.getDate() + 30);
    setValidUntil(v.toISOString().slice(0, 10));
  }, []);

  const { data: contacts } = useQuery({
    queryKey: ["contacts", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Contact>>("/contacts", {
        params: { clientId, pageSize: 100 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const { data: invoices, isLoading: invoicesLoading, isError: invoicesError, refetch: refetchInvoices } = useQuery({
    queryKey: ["invoices", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Invoice>>("/invoices", {
        params: { clientId, pageSize: 100 },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Invoices",
  });

  const { data: estimates, isLoading: estimatesLoading } = useQuery({
    queryKey: ["estimates", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Estimate>>("/estimates", {
        params: { clientId, pageSize: 100 },
      });
      return data.items;
    },
    enabled: !!clientId && tab === "Estimates",
  });

  const { data: stats, isLoading: statsLoading } = useQuery({
    queryKey: ["invoice-stats", clientId],
    queryFn: async () => {
      const { data } = await api.get<InvoiceStats>("/invoices/stats", {
        params: { clientId },
      });
      return data;
    },
    enabled: !!clientId,
  });

  const resetForm = () => {
    setEditing(null);
    setEditId(null);
    setContactId("");
    setItems([emptyItem()]);
    setTaxRate(18);
    setNotes("");
  };

  const saveInvoice = useMutation({
    mutationFn: async () => {
      const payload = {
        clientId,
        contactId,
        items: computePreview(items, taxRate).items,
        taxRate,
        dueDate: new Date(dueDate).toISOString(),
        notes,
        currency: "INR",
      };
      if (editId) {
        const { data } = await api.patch<Invoice>(`/invoices/${editId}`, payload);
        return data;
      }
      const { data } = await api.post<Invoice>("/invoices", payload);
      return data;
    },
    onSuccess: () => {
      toast(editId ? "Invoice updated" : "Invoice created", "success");
      resetForm();
      queryClient.invalidateQueries({ queryKey: ["invoices", clientId] });
      queryClient.invalidateQueries({ queryKey: ["invoice-stats", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const saveEstimate = useMutation({
    mutationFn: async () => {
      const payload = {
        clientId,
        contactId,
        items: computePreview(items, taxRate).items,
        taxRate,
        validUntil: new Date(validUntil).toISOString(),
        notes,
        currency: "INR",
      };
      if (editId) {
        const { data } = await api.patch<Estimate>(`/estimates/${editId}`, payload);
        return data;
      }
      const { data } = await api.post<Estimate>("/estimates", payload);
      return data;
    },
    onSuccess: () => {
      toast(editId ? "Estimate updated" : "Estimate created", "success");
      resetForm();
      queryClient.invalidateQueries({ queryKey: ["estimates", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const sendDoc = useMutation({
    mutationFn: async () => {
      if (!sendTarget) throw new Error("No document selected");
      const path =
        sendTarget.type === "invoice"
          ? `/invoices/${sendTarget.id}/send`
          : `/estimates/${sendTarget.id}/send`;
      const body =
        sendTarget.type === "invoice"
          ? { channels: sendChannels, createPaymentLink: true, paymentProvider: "razorpay" }
          : { channels: sendChannels };
      const { data } = await api.post(path, body);
      return data;
    },
    onSuccess: () => {
      toast("Sent successfully", "success");
      setSendTarget(null);
      queryClient.invalidateQueries({ queryKey: ["invoices", clientId] });
      queryClient.invalidateQueries({ queryKey: ["estimates", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const markPaid = useMutation({
    mutationFn: async (id: string) => {
      const { data } = await api.post<Invoice>(`/invoices/${id}/mark-paid`);
      return data;
    },
    onSuccess: () => {
      toast("Marked as paid", "success");
      queryClient.invalidateQueries({ queryKey: ["invoices", clientId] });
      queryClient.invalidateQueries({ queryKey: ["invoice-stats", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const convertEstimate = useMutation({
    mutationFn: async (id: string) => {
      const { data } = await api.post<Invoice>(`/estimates/${id}/convert`);
      return data;
    },
    onSuccess: () => {
      toast("Converted to invoice", "success");
      queryClient.invalidateQueries({ queryKey: ["invoices", clientId] });
      queryClient.invalidateQueries({ queryKey: ["estimates", clientId] });
      setTab("Invoices");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const startEditInvoice = (inv: Invoice) => {
    setEditing("invoice");
    setEditId(inv._id);
    setContactId(inv.contactId);
    setItems(inv.items.length ? inv.items : [emptyItem()]);
    setTaxRate(inv.taxRate);
    setNotes(inv.notes);
    setDueDate(inv.dueDate.slice(0, 10));
  };

  const startEditEstimate = (est: Estimate) => {
    setEditing("estimate");
    setEditId(est._id);
    setContactId(est.contactId);
    setItems(est.items.length ? est.items : [emptyItem()]);
    setTaxRate(est.taxRate);
    setNotes(est.notes);
    setValidUntil(est.validUntil.slice(0, 10));
  };

  const downloadPdf = async (type: "invoice" | "estimate", id: string, number: string) => {
    try {
      const path = type === "invoice" ? `/api/invoices/${id}/pdf` : `/api/estimates/${id}/pdf`;
      const res = await fetch(apiUrl(path), { credentials: "include", headers: authHeaders() });
      if (!res.ok) throw new Error("PDF download failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${type}-${number}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
      toast("PDF downloaded", "success");
    } catch (e) {
      toast(getErrorMessage(e), "error");
    }
  };

  const createPaymentLink = useMutation({
    mutationFn: async (id: string) => {
      const { data } = await api.post<{ paymentLink: string }>(`/invoices/${id}/payment-link`, {
        paymentProvider: "razorpay",
      });
      return data;
    },
    onSuccess: () => {
      toast("Payment link created", "success");
      queryClient.invalidateQueries({ queryKey: ["invoices", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const handleMarkPaid = async (inv: Invoice) => {
    const ok = await confirm({
      title: "Mark as paid?",
      message: `Mark ${inv.invoiceNumber} as paid manually? Webhook-verified payments auto-update status.`,
      confirmLabel: "Mark paid",
    });
    if (ok) markPaid.mutate(inv._id);
  };

  if (!clientId) {
    return (
      <EmptyState title="Select a client" description="Choose a client to manage invoices." />
    );
  }

  return (
    <RunPageShell
      testId="invoices-page"
      title="Invoices"
      subtitle="Invoices, estimates, premium PDFs, payment links, and webhook-verified status"
      toolbar={
        <div className="inline-flex rounded-full border border-border-hairline bg-navy-deep/60 p-0.5">
          {TABS.map((t) => (
            <button
              key={t}
              type="button"
              data-testid={`invoices-tab-${t.toLowerCase()}`}
              onClick={() => {
                setTab(t);
                resetForm();
              }}
              className={cn(
                "interactive rounded-full px-3 py-1.5 type-caption",
                tab === t ? "bg-accent-royal/20 text-text-primary" : "text-text-muted"
              )}
            >
              {t}
            </button>
          ))}
        </div>
      }
    >
      {(tab === "Invoices" || tab === "Estimates") && stats && (
        <div className="grid gap-4 sm:grid-cols-3">
          <Panel title="Outstanding">
            <p className="font-heading text-2xl text-accent-cyan">{fmtInr(stats.totalOutstanding ?? 0)}</p>
          </Panel>
          <Panel title="Overdue">
            <p className="font-heading text-2xl text-status-red">{stats.overdueCount ?? 0}</p>
          </Panel>
          <Panel title="Paid this month">
            <p className="font-heading text-2xl text-status-green">{fmtInr(stats.totalPaidMonth ?? 0)}</p>
          </Panel>
        </div>
      )}

      {(tab === "Invoices" || tab === "Estimates") && (
        <div className="flex flex-wrap gap-2">
          {!editing && (tab === "Invoices" || tab === "Estimates") && (
            <Btn
              onClick={() => {
                resetForm();
                setEditing(tab === "Invoices" ? "invoice" : "estimate");
              }}
            >
              New {tab === "Invoices" ? "invoice" : "estimate"}
            </Btn>
          )}
          {editing && (
            <Btn variant="ghost" onClick={resetForm}>
              Cancel
            </Btn>
          )}
        </div>
      )}

      {editing && (
        <Panel title={editId ? `Edit ${editing}` : `New ${editing}`}>
          <div className="space-y-4 max-w-2xl">
            <label className="block text-sm">
              <span className="text-text-muted text-xs">Contact</span>
              <select
                value={contactId}
                onChange={(e) => setContactId(e.target.value)}
                className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
              >
                <option value="">Select contact…</option>
                {(contacts || []).map((c) => (
                  <option key={c._id} value={c._id}>
                    {c.name} {c.email ? `(${c.email})` : ""}
                  </option>
                ))}
              </select>
            </label>

            <label className="block text-sm">
              <span className="text-text-muted text-xs">GST rate</span>
              <select
                value={taxRate}
                onChange={(e) => setTaxRate(Number(e.target.value))}
                className="mt-1 rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
              >
                {GST_RATES.map((r) => (
                  <option key={r} value={r}>
                    {r}%
                  </option>
                ))}
              </select>
            </label>

            <LineItemsEditor items={items} taxRate={taxRate} onChange={setItems} />

            <label className="block text-sm">
              <span className="text-text-muted text-xs">
                {editing === "invoice" ? "Due date" : "Valid until"}
              </span>
              <input
                type="date"
                value={editing === "invoice" ? dueDate : validUntil}
                onChange={(e) =>
                  editing === "invoice"
                    ? setDueDate(e.target.value)
                    : setValidUntil(e.target.value)
                }
                className="mt-1 rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
              />
            </label>

            <label className="block text-sm">
              <span className="text-text-muted text-xs">Notes</span>
              <textarea
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                rows={2}
                className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
              />
            </label>

            <Btn
              disabled={
                !contactId ||
                !items.some((i) => i.description && i.rate > 0) ||
                saveInvoice.isPending ||
                saveEstimate.isPending
              }
              loading={saveInvoice.isPending || saveEstimate.isPending}
              onClick={() =>
                editing === "invoice" ? saveInvoice.mutate() : saveEstimate.mutate()
              }
            >
              {saveInvoice.isPending || saveEstimate.isPending ? "Saving…" : "Save"}
            </Btn>
          </div>
        </Panel>
      )}

      {tab === "Invoices" && !editing && (
        <AsyncContent
          isLoading={invoicesLoading}
          isError={!!invoicesError}
          onRetry={() => refetchInvoices()}
          skeletonRows={5}
          isEmpty={!invoices?.length}
          empty={
            <EmptyState title="No invoices" description="Create your first invoice with GST." icon="chart" />
          }
        >
            <Table
              data={invoices ?? []}
              keyFn={(inv) => inv._id}
              stickyHeader
              columns={[
                { key: "num", header: "Invoice", render: (inv) => inv.invoiceNumber },
                { key: "contact", header: "Contact", render: (inv) => inv.contactName ?? "—" },
                { key: "amount", header: "Amount", render: (inv) => fmtInr(inv.amount) },
                {
                  key: "due",
                  header: "Due",
                  render: (inv) => new Date(inv.dueDate).toLocaleDateString(),
                },
                {
                  key: "status",
                  header: "Status",
                  render: (inv) => <InvoiceStatusBadge status={inv.status} />,
                },
                {
                  key: "actions",
                  header: "",
                  render: (inv) => (
                    <div className="flex flex-wrap gap-1 justify-end">
                      <Btn variant="ghost" className="text-xs" onClick={() => startEditInvoice(inv)}>
                        Edit
                      </Btn>
                      <Btn variant="ghost" className="text-xs" onClick={() => downloadPdf("invoice", inv._id, inv.invoiceNumber)}>
                        PDF
                      </Btn>
                      <Btn variant="ghost" className="text-xs" onClick={() => setSendTarget({ type: "invoice", id: inv._id })}>
                        Send
                      </Btn>
                      {!inv.paymentLink && inv.status !== "paid" && (
                        <Btn
                          variant="ghost"
                          className="text-xs"
                          loading={createPaymentLink.isPending && createPaymentLink.variables === inv._id}
                          disabled={createPaymentLink.isPending}
                          onClick={() => createPaymentLink.mutate(inv._id)}
                        >
                          Pay link
                        </Btn>
                      )}
                      {inv.paymentLink && (
                        <a href={inv.paymentLink} target="_blank" rel="noreferrer" className="text-xs text-accent-cyan self-center px-1">
                          Open link
                        </a>
                      )}
                      {inv.status !== "paid" && (
                        <Btn
                          variant="ghost"
                          className="text-xs"
                          loading={markPaid.isPending && markPaid.variables === inv._id}
                          disabled={markPaid.isPending}
                          onClick={() => handleMarkPaid(inv)}
                        >
                          Mark paid
                        </Btn>
                      )}
                    </div>
                  ),
                },
              ]}
            />
        </AsyncContent>
      )}

      {tab === "Estimates" && !editing && (
        <>
          {estimatesLoading ? (
            <PanelSkeleton />
          ) : !estimates?.length ? (
            <EmptyState title="No estimates" description="Create quotes for your clients." />
          ) : (
            <div className="space-y-2">
              {estimates.map((est) => (
                <div
                  key={est._id}
                  className="rounded-card border border-border-hairline bg-navy-deep/40 p-4 flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <p className="font-medium text-sm">{est.estimateNumber}</p>
                    <p className="text-xs text-text-muted">
                      {est.contactName} · {fmtInr(est.amount)} · valid until{" "}
                      {new Date(est.validUntil).toLocaleDateString()}
                    </p>
                    <p className={cn("text-xs capitalize mt-0.5", STATUS_COLORS[est.status])}>
                      {est.status}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Btn variant="ghost" onClick={() => startEditEstimate(est)}>
                      Edit
                    </Btn>
                    <Btn
                      variant="ghost"
                      onClick={() =>
                        setSendTarget({ type: "estimate", id: est._id })
                      }
                    >
                      Send
                    </Btn>
                    {est.status !== "converted" && (
                      <Btn variant="ghost" onClick={() => convertEstimate.mutate(est._id)}>
                        → Invoice
                      </Btn>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {tab === "Payments" && (
        <>
          {statsLoading ? (
            <PanelSkeleton />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <Panel title="Outstanding">
                <p className="text-2xl font-heading text-accent-cyan">
                  {fmtInr(stats?.totalOutstanding ?? 0)}
                </p>
                <p className="text-xs text-text-muted mt-1">
                  {stats?.sentCount ?? 0} sent · {stats?.overdueCount ?? 0} overdue
                </p>
              </Panel>
              <Panel title="Paid this month">
                <p className="text-2xl font-heading text-status-green">
                  {fmtInr(stats?.totalPaidMonth ?? 0)}
                </p>
                <p className="text-xs text-text-muted mt-1">
                  {stats?.paidCount ?? 0} invoices paid
                </p>
              </Panel>
              <Panel title="Drafts">
                <p className="text-2xl font-heading">{stats?.draftCount ?? 0}</p>
                <p className="text-xs text-text-muted mt-1">Awaiting send</p>
              </Panel>
            </div>
          )}
          <p className="text-xs text-text-muted">
            Payments via Razorpay (India) or Stripe · webhooks auto-mark invoices paid
          </p>
        </>
      )}

      {sendTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="rounded-card-lg border border-border-hairline bg-navy-base p-6 max-w-sm w-full space-y-4">
            <h3 className="font-heading font-medium">Send via</h3>
            {["email", "whatsapp", "sms"].map((ch) => (
              <label key={ch} className="flex items-center gap-2 text-sm capitalize">
                <input
                  type="checkbox"
                  checked={sendChannels.includes(ch)}
                  onChange={(e) => {
                    setSendChannels((prev) =>
                      e.target.checked ? [...prev, ch] : prev.filter((c) => c !== ch)
                    );
                  }}
                />
                {ch}
              </label>
            ))}
            {sendTarget.type === "invoice" && (
              <p className="text-xs text-text-muted">
                Creates a Razorpay/Stripe payment link and includes it in the message.
              </p>
            )}
            <div className="flex gap-2">
              <Btn onClick={() => sendDoc.mutate()} disabled={sendDoc.isPending}>
                {sendDoc.isPending ? "Sending…" : "Send"}
              </Btn>
              <Btn variant="ghost" onClick={() => setSendTarget(null)}>
                Cancel
              </Btn>
            </div>
          </div>
        </div>
      )}
    </RunPageShell>
  );
}
