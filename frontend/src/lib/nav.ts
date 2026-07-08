/** Shared navigation — sidebar groups, command palette, mobile nav. */

export type NavItem = {
  href: string;
  label: string;
  /** Shorter label for mobile tab bar */
  shortLabel?: string;
  /** Icon key for sidebar (see nav-icons.tsx) */
  icon?: string;
};

export type NavGroup = {
  id: string;
  label: string;
  items: NavItem[];
  /** When set, group is only shown for these roles */
  roles?: Array<"founder" | "manager" | "member">;
  /** Initial expanded state in sidebar */
  defaultOpen?: boolean;
};

/** Always visible at top of sidebar */
export const NAV_PRIMARY: NavItem[] = [
  { href: "/", label: "Dashboard", shortLabel: "Home", icon: "dashboard" },
];

/** All modules grouped for sidebar — nothing palette-only */
export const NAV_GROUPS: NavGroup[] = [
  {
    id: "ai",
    label: "AI",
    defaultOpen: true,
    items: [
      { href: "/strategist", label: "AI Strategist", shortLabel: "AI", icon: "strategist" },
      { href: "/personal", label: "Personal", shortLabel: "Personal", icon: "strategist" },
      { href: "/memory", label: "Memory", icon: "strategist" },
      { href: "/brain", label: "Novaro Brain", icon: "strategist" },
      { href: "/brain/analytics", label: "Brain ROI", icon: "analytics" },
      { href: "/studio", label: "Studio", icon: "studio" },
      { href: "/content", label: "Content Planner", icon: "content" },
    ],
  },
  {
    id: "grow",
    label: "CRM & Grow",
    defaultOpen: true,
    items: [
      { href: "/contacts", label: "CRM", icon: "contacts" },
      { href: "/deals", label: "Pipeline", icon: "deals" },
      { href: "/campaigns", label: "Campaigns", icon: "campaigns" },
      { href: "/funnels", label: "Funnels", icon: "funnels" },
      { href: "/forms", label: "Forms", icon: "forms" },
      { href: "/landing-pages", label: "Landing Pages", icon: "landing" },
      { href: "/growth/opportunities", label: "Opportunities", icon: "opportunities" },
    ],
  },
  {
    id: "engage",
    label: "Engage",
    defaultOpen: true,
    items: [
      { href: "/email", label: "Email", icon: "email" },
      { href: "/inbox", label: "SMS / WhatsApp", shortLabel: "Inbox", icon: "inbox" },
      { href: "/social", label: "Social", icon: "social" },
      { href: "/workflows", label: "Automation", icon: "workflows" },
    ],
  },
  {
    id: "analyze",
    label: "Analyze",
    items: [
      { href: "/analytics", label: "Analytics", shortLabel: "Stats", icon: "analytics" },
      { href: "/seo", label: "SEO", icon: "seo" },
      { href: "/ads", label: "Ads", icon: "ads" },
      { href: "/reviews", label: "Reviews", icon: "reviews" },
      { href: "/dashboards", label: "Dashboard Builder", icon: "dashboards" },
      { href: "/reports", label: "Reports", icon: "reports" },
    ],
  },
  {
    id: "run",
    label: "Operations",
    defaultOpen: false,
    items: [
      { href: "/clients", label: "Clients", icon: "clients" },
      { href: "/clients/profile", label: "Client profile", icon: "profile" },
      { href: "/clients/setup", label: "Client setup", icon: "setup" },
      { href: "/tasks", label: "Tasks", icon: "tasks" },
      { href: "/appointments", label: "Calendar", icon: "appointments" },
      { href: "/invoices", label: "Invoicing", icon: "invoices" },
      { href: "/approvals", label: "Approvals", icon: "tasks" },
      { href: "/agency", label: "Agency", shortLabel: "Agency", icon: "agency" },
      { href: "/billing", label: "Billing", icon: "billing" },
      { href: "/settings", label: "Settings", icon: "settings" },
    ],
  },
  {
    id: "founder",
    label: "Founder",
    roles: ["founder"],
    defaultOpen: true,
    items: [
      { href: "/founder", label: "Founder dashboard", icon: "founder" },
      { href: "/founder/readiness", label: "Setup checklist", icon: "checklist" },
    ],
  },
];

/** @deprecated All routes are in NAV_GROUPS — kept for palette filter compat */
export const NAV_SECONDARY: NavItem[] = [];

export function navGroupsForRole(role?: string): NavGroup[] {
  return NAV_GROUPS.filter((g) => !g.roles || (role && g.roles.includes(role as "founder")));
}

export function allNavItems(): NavItem[] {
  return [...NAV_PRIMARY, ...NAV_GROUPS.flatMap((g) => g.items)];
}

export function isNavActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  if (pathname === href) return true;
  /** Dedicated nav entries — don't highlight parent /clients when on setup/profile */
  const exactOnly: Record<string, string[]> = {
    "/clients": ["/clients/setup", "/clients/profile"],
  };
  const exclusions = exactOnly[href];
  if (exclusions?.some((p) => pathname === p || pathname.startsWith(`${p}/`))) {
    return false;
  }
  return pathname.startsWith(`${href}/`);
}

/** Mobile bottom bar — Home, Chat, Approvals, Clients + More menu */
export const NAV_MOBILE: NavItem[] = [
  { href: "/", label: "Dashboard", shortLabel: "Home", icon: "dashboard" },
  { href: "/strategist", label: "AI Strategist", shortLabel: "Chat", icon: "strategist" },
  { href: "/approvals", label: "Approvals", shortLabel: "Approve", icon: "tasks" },
  { href: "/clients", label: "Clients", shortLabel: "Clients", icon: "clients" },
];
