/** Route metadata — breadcrumbs, parent labels for navigation clarity. */

export type BreadcrumbItem = { label: string; href?: string };

type RouteContext = {
  breadcrumbs?: BreadcrumbItem[];
  parentHref?: string;
};

const ROUTE_CONTEXT: Record<string, RouteContext> = {
  "/": { breadcrumbs: [{ label: "Dashboard" }] },
  "/agency": {
    breadcrumbs: [{ label: "Operations", href: "/agency" }, { label: "Agency overview" }],
    parentHref: "/",
  },
  "/strategist": {
    breadcrumbs: [{ label: "Dashboard", href: "/" }, { label: "AI Strategist" }],
    parentHref: "/",
  },
  "/personal": {
    breadcrumbs: [{ label: "AI", href: "/strategist" }, { label: "Personal" }],
    parentHref: "/strategist",
  },
  "/studio": {
    breadcrumbs: [{ label: "AI", href: "/strategist" }, { label: "Studio" }],
    parentHref: "/strategist",
  },
  "/content": {
    breadcrumbs: [{ label: "AI", href: "/strategist" }, { label: "Content Planner" }],
    parentHref: "/strategist",
  },
  "/contacts": {
    breadcrumbs: [{ label: "CRM & Grow", href: "/contacts" }, { label: "CRM" }],
    parentHref: "/",
  },
  "/deals": {
    breadcrumbs: [
      { label: "CRM & Grow", href: "/contacts" },
      { label: "Pipeline" },
    ],
    parentHref: "/contacts",
  },
  "/campaigns": {
    breadcrumbs: [
      { label: "CRM & Grow", href: "/contacts" },
      { label: "Campaigns" },
    ],
    parentHref: "/contacts",
  },
  "/analytics": {
    breadcrumbs: [{ label: "Analyze", href: "/analytics" }, { label: "Analytics" }],
    parentHref: "/",
  },
  "/ads": {
    breadcrumbs: [{ label: "Analyze", href: "/analytics" }, { label: "Ads" }],
    parentHref: "/analytics",
  },
  "/seo": {
    breadcrumbs: [{ label: "Analyze", href: "/analytics" }, { label: "SEO" }],
    parentHref: "/analytics",
  },
  "/dashboards": {
    breadcrumbs: [{ label: "Analyze", href: "/analytics" }, { label: "Dashboard builder" }],
    parentHref: "/analytics",
  },
  "/approvals": {
    breadcrumbs: [{ label: "Operations", href: "/tasks" }, { label: "Approvals" }],
    parentHref: "/",
  },
  "/memory": {
    breadcrumbs: [{ label: "AI", href: "/strategist" }, { label: "Memory" }],
    parentHref: "/strategist",
  },
  "/brain": {
    breadcrumbs: [{ label: "AI", href: "/strategist" }, { label: "Novaro Brain" }],
    parentHref: "/strategist",
  },
  "/brain/analytics": {
    breadcrumbs: [
      { label: "AI", href: "/strategist" },
      { label: "Novaro Brain", href: "/brain" },
      { label: "ROI" },
    ],
    parentHref: "/brain",
  },
  "/clients": {
    breadcrumbs: [{ label: "Operations", href: "/clients" }, { label: "Clients" }],
    parentHref: "/",
  },
  "/clients/setup": {
    breadcrumbs: [
      { label: "Clients", href: "/clients" },
      { label: "Setup" },
    ],
    parentHref: "/clients",
  },
  "/clients/profile": {
    breadcrumbs: [
      { label: "Clients", href: "/clients" },
      { label: "Knowledge base" },
    ],
    parentHref: "/clients",
  },
  "/settings": {
    breadcrumbs: [{ label: "Operations", href: "/settings" }, { label: "Settings" }],
    parentHref: "/",
  },
  "/founder": {
    breadcrumbs: [{ label: "Founder", href: "/founder" }, { label: "Command center" }],
    parentHref: "/",
  },
  "/founder/readiness": {
    breadcrumbs: [
      { label: "Founder", href: "/founder" },
      { label: "Setup checklist" },
    ],
    parentHref: "/founder",
  },
};

export function routeContext(pathname: string): RouteContext {
  if (ROUTE_CONTEXT[pathname]) return ROUTE_CONTEXT[pathname];
  const match = Object.keys(ROUTE_CONTEXT)
    .filter((k) => k !== "/" && pathname.startsWith(`${k}/`))
    .sort((a, b) => b.length - a.length)[0];
  return match ? ROUTE_CONTEXT[match] : {};
}
