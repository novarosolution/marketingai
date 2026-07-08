import type { Notification } from "@/lib/types";

export type NotificationFilter =
  | "all"
  | "approval"
  | "deal_at_risk"
  | "message"
  | "reminder"
  | "system";

export const NOTIFICATION_FILTERS: {
  id: NotificationFilter;
  label: string;
}[] = [
  { id: "all", label: "All" },
  { id: "approval", label: "Approvals" },
  { id: "deal_at_risk", label: "Deals" },
  { id: "message", label: "Messages" },
  { id: "reminder", label: "Reminders" },
  { id: "system", label: "System" },
];

type NotificationMeta = {
  icon: string;
  label: string;
  accent: string;
};

const TYPE_META: Record<string, NotificationMeta> = {
  approval: { icon: "✓", label: "Approval", accent: "text-accent-royal" },
  deal_at_risk: { icon: "⚠", label: "Deal at risk", accent: "text-status-amber" },
  deal_risk: { icon: "⚠", label: "Deal at risk", accent: "text-status-amber" },
  message: { icon: "💬", label: "Message", accent: "text-accent-cyan" },
  reminder: { icon: "⏰", label: "Reminder", accent: "text-status-amber" },
  task_due: { icon: "⏰", label: "Due soon", accent: "text-status-amber" },
  appointment: { icon: "📅", label: "Appointment", accent: "text-status-amber" },
  system: { icon: "⚙", label: "System", accent: "text-text-muted" },
  daily_briefing: { icon: "☀", label: "Briefing", accent: "text-accent-cyan" },
  mention: { icon: "@", label: "Mention", accent: "text-accent-cyan" },
  comment: { icon: "💭", label: "Comment", accent: "text-text-secondary" },
  task_assigned: { icon: "📋", label: "Task", accent: "text-accent-royal" },
  activity: { icon: "•", label: "Activity", accent: "text-text-muted" },
};

export function notificationMeta(type: string): NotificationMeta {
  return TYPE_META[type] ?? { icon: "•", label: "Update", accent: "text-text-muted" };
}

export function notificationHref(n: Notification): string {
  if (n.link) {
    return n.link.startsWith("/") ? n.link : `/${n.link}`;
  }
  switch (n.type) {
    case "approval":
      return "/approvals";
    case "deal_at_risk":
    case "deal_risk":
      return "/deals";
    case "message":
      return "/inbox";
    case "reminder":
    case "task_due":
    case "appointment":
      return "/appointments";
    case "task_assigned":
      return "/tasks";
    default:
      return "/";
  }
}

export function formatNotificationTime(iso: string): string {
  const date = new Date(iso);
  const diffMs = Date.now() - date.getTime();
  const mins = Math.floor(diffMs / 60_000);
  if (mins < 1) return "Just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days}d ago`;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export interface NotificationSyncResponse {
  unreadCount: number;
  newItems: Notification[];
  serverTime: string;
}

/** Map notification types to React Query keys to invalidate on sync. */
export function queryKeysForNotificationType(type: string): string[][] {
  switch (type) {
    case "approval":
      return [["ai-proposals-pending"], ["approvals-pending"], ["approvals"], ["team-feed"]];
    case "message":
      return [["message-threads"], ["messages"]];
    case "deal_at_risk":
    case "deal_risk":
      return [["deals"], ["deals-kanban"]];
    case "task_assigned":
    case "task_due":
      return [["tasks"], ["team-feed"]];
    case "reminder":
    case "appointment":
      return [["appointments"]];
    default:
      return [];
  }
}
