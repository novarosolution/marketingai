/** Shared navigation — sidebar groups, command palette, mobile nav. */

export type NavItem = {
  href: string;
  label: string;
  /** Shorter label for mobile tab bar */
  shortLabel?: string;
};

export type NavGroup = {
  id: string;
  label: string;
  items: NavItem[];
};

/** Always visible at top of sidebar */
export const NAV_PRIMARY: NavItem[] = [
  { href: "/", label: "Dashboard", shortLabel: "Home" },
  { href: "/strategist", label: "AI Strategist", shortLabel: "AI" },
  { href: "/agency", label: "Agency", shortLabel: "Agency" },
];

export const NAV_GROUPS: NavGroup[] = [
  {
    id: "grow",
    label: "Grow",
    items: [
      { href: "/contacts", label: "CRM" },
      { href: "/deals", label: "Pipeline" },
      { href: "/funnels", label: "Funnels" },
      { href: "/forms", label: "Forms" },
    ],
  },
  {
    id: "engage",
    label: "Engage",
    items: [
      { href: "/email", label: "Email" },
      { href: "/inbox", label: "SMS / WhatsApp", shortLabel: "Inbox" },
      { href: "/social", label: "Social" },
      { href: "/workflows", label: "Automation" },
    ],
  },
  {
    id: "analyze",
    label: "Analyze",
    items: [
      { href: "/analytics", label: "Analytics", shortLabel: "Stats" },
      { href: "/seo", label: "SEO" },
      { href: "/ads", label: "Ads" },
      { href: "/reviews", label: "Reviews" },
    ],
  },
  {
    id: "run",
    label: "Run",
    items: [
      { href: "/appointments", label: "Calendar" },
      { href: "/invoices", label: "Invoicing" },
      { href: "/tasks", label: "Tasks" },
      { href: "/clients", label: "Clients" },
      { href: "/settings", label: "Settings" },
    ],
  },
];

/** Secondary routes — command palette only (keeps sidebar uncluttered) */
export const NAV_SECONDARY: NavItem[] = [
  { href: "/campaigns", label: "Campaigns" },
  { href: "/content", label: "Content Planner" },
  { href: "/studio", label: "Studio" },
  { href: "/landing-pages", label: "Landing Pages" },
  { href: "/dashboards", label: "Dashboard Builder" },
  { href: "/reports", label: "Reports" },
  { href: "/billing", label: "Billing" },
];

export function allNavItems(): NavItem[] {
  return [
    ...NAV_PRIMARY,
    ...NAV_GROUPS.flatMap((g) => g.items),
    ...NAV_SECONDARY,
  ];
}

export function isNavActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

/** Mobile bottom bar — 4 destinations + More (opens command palette) */
export const NAV_MOBILE: NavItem[] = [
  { href: "/", label: "Dashboard", shortLabel: "Home" },
  { href: "/strategist", label: "AI Strategist", shortLabel: "AI" },
  { href: "/inbox", label: "Inbox", shortLabel: "Inbox" },
  { href: "/tasks", label: "Tasks", shortLabel: "Tasks" },
];
