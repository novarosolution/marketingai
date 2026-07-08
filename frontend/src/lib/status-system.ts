import type { BadgeVariant } from "@/components/ui/badge";
import type { DealStatus, InvoiceStatus, LifecycleStage } from "@/lib/types";

export type StatusIconName =
  | "dot"
  | "diamond"
  | "arrow-up"
  | "check"
  | "x"
  | "circle"
  | "clock"
  | "alert"
  | "send"
  | "pause"
  | "play"
  | "draft";

export interface StatusDefinition {
  variant: BadgeVariant;
  icon: StatusIconName;
  label: string;
  dot?: boolean;
}

export const LEAD_STAGE: Record<LifecycleStage, StatusDefinition> = {
  lead: { variant: "default", icon: "dot", label: "Lead" },
  mql: { variant: "warning", icon: "diamond", label: "MQL" },
  sql: { variant: "info", icon: "arrow-up", label: "SQL" },
  customer: { variant: "success", icon: "check", label: "Customer" },
  lost: { variant: "muted", icon: "x", label: "Lost" },
};

export function getDealStatusDef(
  status: DealStatus,
  opts?: { rotting?: boolean }
): StatusDefinition {
  if (status === "won") {
    return { variant: "success", icon: "check", label: "Won" };
  }
  if (status === "lost") {
    return { variant: "danger", icon: "x", label: "Lost" };
  }
  if (opts?.rotting) {
    return { variant: "warning", icon: "alert", label: "At risk" };
  }
  return { variant: "default", icon: "circle", label: "Open" };
}

export const INVOICE_STATUS: Record<InvoiceStatus, StatusDefinition> = {
  draft: { variant: "muted", icon: "draft", label: "Draft" },
  sent: { variant: "info", icon: "send", label: "Sent" },
  paid: { variant: "success", icon: "check", label: "Paid" },
  overdue: { variant: "danger", icon: "alert", label: "Overdue" },
};

export type ApprovalStatus = "pending" | "approved" | "rejected";

export const APPROVAL_STATUS: Record<ApprovalStatus, StatusDefinition> = {
  pending: { variant: "warning", icon: "clock", label: "Pending" },
  approved: { variant: "success", icon: "check", label: "Approved" },
  rejected: { variant: "danger", icon: "x", label: "Rejected" },
};

export function getCampaignStatusDef(status: string): StatusDefinition {
  const s = status.toLowerCase();
  if (s === "live" || s === "active") {
    return {
      variant: "live",
      icon: "play",
      label: s === "live" ? "Live" : "Active",
      dot: true,
    };
  }
  if (s === "paused") {
    return { variant: "warning", icon: "pause", label: "Paused" };
  }
  if (s === "scheduled") {
    return { variant: "info", icon: "clock", label: "Scheduled" };
  }
  if (s === "sent") {
    return { variant: "success", icon: "check", label: "Sent" };
  }
  return { variant: "muted", icon: "draft", label: "Draft" };
}
