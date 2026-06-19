"use client";

import { usePathname } from "next/navigation";
import { ParticleBackground } from "./particle-background";
import { Sidebar } from "./sidebar";
import { TopBar } from "./top-bar";
import { PageTransition } from "./page-transition";
import { MobileNav } from "./mobile-nav";
import { CommandPaletteProvider } from "./command-palette";

const PAGE_META: Record<string, { title: string; subtitle: string }> = {
  "/": {
    title: "Dashboard",
    subtitle: "Performance overview across your client portfolio",
  },
  "/agency": {
    title: "Agency Overview",
    subtitle: "Roll-up spend, leads, MRR, and health scores across all clients",
  },
  "/founder": {
    title: "Founder Command Center",
    subtitle: "Operational health — deals, invoices, approvals, and activity across all clients",
  },
  "/founder/readiness": {
    title: "Setup & Readiness",
    subtitle: "Live checklist of what's missing before full production launch",
  },
  "/strategist": {
    title: "AI Strategist",
    subtitle: "Chat with Novaro Strategist for plans and recommendations",
  },
  "/campaigns": {
    title: "Campaigns",
    subtitle: "Manage paid and organic campaigns",
  },
  "/ads": {
    title: "Ads Manager",
    subtitle: "Platform campaigns, pacing alerts, and AI optimization queue",
  },
  "/content": {
    title: "Content Planner",
    subtitle: "Weekly content calendar and publishing queue",
  },
  "/analytics": {
    title: "Analytics",
    subtitle: "Deep-dive metrics, funnels, and channel ROI",
  },
  "/dashboards": {
    title: "Dashboard Builder",
    subtitle: "Drag KPI, chart, table, and funnel widgets — saved per client",
  },
  "/reports": {
    title: "Reports",
    subtitle: "Scheduled PDF delivery, attribution, and AI summaries",
  },
  "/contacts": {
    title: "Contacts",
    subtitle: "CRM pipeline, activity timeline, and lead scoring",
  },
  "/deals": {
    title: "Deals",
    subtitle: "Kanban pipeline, forecast, and win-rate tracking",
  },
  "/forms": {
    title: "Forms",
    subtitle: "Drag-and-drop lead forms with DPDP consent",
  },
  "/landing-pages": {
    title: "Landing Pages",
    subtitle: "Block builder — hero, form, CTA — publish at /p/slug",
  },
  "/funnels": {
    title: "Funnels",
    subtitle: "Visual step flows with conversion tracking",
  },
  "/email": {
    title: "Email",
    subtitle: "Campaign builder, segments, scheduling, and results",
  },
  "/inbox": {
    title: "Inbox",
    subtitle: "Unified WhatsApp + SMS threads, broadcasts, and AI replies",
  },
  "/tasks": {
    title: "Tasks",
    subtitle: "Kanban board, approvals, @mentions, and team activity feed",
  },
  "/reviews": {
    title: "Reviews",
    subtitle: "Google and Facebook inbox, rating trends, and AI-drafted replies",
  },
  "/appointments": {
    title: "Appointments",
    subtitle: "Calendar, public booking page, reminders, and Google Calendar sync",
  },
  "/invoices": {
    title: "Invoices & Payments",
    subtitle: "GST invoices, estimates, Razorpay/Stripe links, and payment dashboard",
  },
  "/workflows": {
    title: "Workflows",
    subtitle: "Visual automations — triggers, delays, actions, and AI builder",
  },
  "/social": {
    title: "Social",
    subtitle: "Content calendar, composer, approvals, and social inbox",
  },
  "/studio": {
    title: "Studio",
    subtitle: "Media library, brand kit, and AI content studio",
  },
  "/seo": {
    title: "SEO & Local",
    subtitle: "Rank tracking, on-page audits, and Google Business Profile",
  },
  "/clients": {
    title: "Clients",
    subtitle: "Client profiles, integrations, and brand notes",
  },
  "/clients/profile": {
    title: "Client Knowledge Base",
    subtitle: "Brand profile, visuals, and context that powers every AI feature",
  },
  "/billing": {
    title: "Billing",
    subtitle: "Agency plan, usage limits, and per-client consumption",
  },
  "/settings": {
    title: "Settings",
    subtitle: "Integrations hub, team RBAC, notifications, API keys, and audit log",
  },
};

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const meta = PAGE_META[pathname] ?? {
    title: "Novaro AI",
    subtitle: "Marketing Command Center",
  };

  return (
    <CommandPaletteProvider>
    <div className="relative min-h-screen bg-navy-deep">
      <div
        className="pointer-events-none fixed left-0 top-0 z-chrome hidden h-full w-[var(--sidebar-width)] overflow-hidden md:block"
        aria-hidden
      >
        <ParticleBackground />
      </div>
      <Sidebar />
      <div className="relative z-10 ml-0 flex min-h-screen flex-col bg-surface-bg pb-[calc(4rem+env(safe-area-inset-bottom))] md:ml-[var(--sidebar-width)] md:pb-0">
        <TopBar title={meta.title} subtitle={meta.subtitle} />
        <main className="flex-1 py-[var(--page-padding-y)]" id="main-content">
          <div className="page-content">
            <PageTransition key={pathname}>{children}</PageTransition>
          </div>
        </main>
      </div>
      <MobileNav />
    </div>
    </CommandPaletteProvider>
  );
}
