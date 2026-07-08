/** Quick actions surfaced in ⌘K and the Create menu. */

export type QuickAction = {
  id: string;
  label: string;
  hint: string;
  href: string;
  icon?: string;
  keywords?: string[];
  requiresClient?: boolean;
};

export const QUICK_ACTIONS: QuickAction[] = [
  {
    id: "contact",
    label: "Create contact",
    hint: "CRM",
    href: "/contacts?create=contact",
    icon: "contacts",
    keywords: ["new contact", "lead", "crm"],
    requiresClient: true,
  },
  {
    id: "deal",
    label: "Create deal",
    hint: "Pipeline",
    href: "/deals?create=deal",
    icon: "deals",
    keywords: ["new deal", "opportunity"],
    requiresClient: true,
  },
  {
    id: "content",
    label: "New content post",
    hint: "Planner",
    href: "/content?create=content",
    icon: "content",
    keywords: ["post", "social", "content"],
    requiresClient: true,
  },
  {
    id: "campaign",
    label: "New campaign",
    hint: "Campaigns",
    href: "/campaigns",
    icon: "campaigns",
    keywords: ["ads", "campaign"],
    requiresClient: true,
  },
  {
    id: "strategist",
    label: "Ask AI Strategist",
    hint: "Chat",
    href: "/strategist",
    icon: "strategist",
    keywords: ["ai", "ask", "chat"],
    requiresClient: false,
  },
];

export const SUGGESTED_PAGES = [
  { href: "/", label: "Dashboard", hint: "Command center" },
  { href: "/strategist", label: "AI Strategist", hint: "Chat & plans" },
  { href: "/contacts", label: "CRM", hint: "Contacts" },
  { href: "/analytics", label: "Analytics", hint: "Performance" },
  { href: "/content", label: "Content Planner", hint: "Calendar" },
] as const;
