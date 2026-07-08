"use client";

import { usePathname } from "next/navigation";
import { ParticleBackground } from "./particle-background";
import { Sidebar } from "./sidebar";
import { TopBar } from "./top-bar";
import { PageTransition } from "./page-transition";
import { MobileNav } from "./mobile-nav";
import { CommandPaletteProvider } from "./command-palette";
import { SidebarProvider } from "./sidebar-context";
import { MobileMenuProvider } from "./mobile-menu-context";
import { KeyboardShortcutsProvider } from "./keyboard-shortcuts";
import { FirstRunShell } from "@/components/onboarding/first-run-shell";
import { ErrorBoundary } from "@/components/ui/error-boundary";

/** Route titles — one short subtitle each; page shells no longer duplicate headings. */
const PAGE_META: Record<string, { title: string; subtitle: string }> = {
  "/": { title: "Dashboard", subtitle: "Portfolio KPIs and briefing" },
  "/agency": { title: "Agency Overview", subtitle: "Roll-up across clients" },
  "/founder": { title: "Founder Command Center", subtitle: "Ops health and approvals" },
  "/founder/readiness": { title: "Setup & Readiness", subtitle: "Launch checklist" },
  "/strategist": { title: "AI Strategist", subtitle: "Plans, drafts, and recommendations" },
  "/personal": { title: "Personal", subtitle: "Brain-only answers" },
  "/memory": { title: "Memory", subtitle: "Saved context for AI" },
  "/brain": { title: "Novaro Brain", subtitle: "Knowledge base" },
  "/brain/analytics": { title: "Brain ROI", subtitle: "Self-answer rate and savings" },
  "/campaigns": { title: "Campaigns", subtitle: "Paid and organic" },
  "/ads": { title: "Ads Manager", subtitle: "Pacing and optimization" },
  "/content": { title: "Content Planner", subtitle: "Weekly calendar" },
  "/analytics": { title: "Analytics", subtitle: "Metrics and ROI" },
  "/dashboards": { title: "Dashboard Builder", subtitle: "Custom widgets" },
  "/reports": { title: "Reports", subtitle: "PDF delivery and attribution" },
  "/contacts": { title: "Contacts", subtitle: "CRM pipeline" },
  "/deals": { title: "Deals", subtitle: "Pipeline and forecast" },
  "/forms": { title: "Forms", subtitle: "Lead capture" },
  "/landing-pages": { title: "Landing Pages", subtitle: "Publish at /p/slug" },
  "/funnels": { title: "Funnels", subtitle: "Step conversion" },
  "/growth/opportunities": { title: "Opportunities", subtitle: "Growth signals" },
  "/email": { title: "Email", subtitle: "Campaigns and segments" },
  "/inbox": { title: "Inbox", subtitle: "WhatsApp and SMS" },
  "/tasks": { title: "Tasks", subtitle: "Team board" },
  "/approvals": { title: "Approvals", subtitle: "Review before send/spend" },
  "/reviews": { title: "Reviews", subtitle: "Ratings and replies" },
  "/appointments": { title: "Appointments", subtitle: "Calendar and booking" },
  "/invoices": { title: "Invoices & Payments", subtitle: "GST and payments" },
  "/workflows": { title: "Workflows", subtitle: "Automations" },
  "/social": { title: "Social", subtitle: "Schedule and inbox" },
  "/studio": { title: "Studio", subtitle: "Media and AI content" },
  "/seo": { title: "SEO & Local", subtitle: "Ranks and GBP" },
  "/clients": { title: "Clients", subtitle: "Workspaces" },
  "/clients/setup": { title: "Client setup", subtitle: "Onboarding wizard" },
  "/clients/profile": { title: "Client Knowledge Base", subtitle: "Brand profile" },
  "/billing": { title: "Billing", subtitle: "Plan and usage" },
  "/settings": { title: "Settings", subtitle: "Integrations and team" },
  "/design-system": { title: "Design system", subtitle: "UI kit reference" },
};

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const meta = PAGE_META[pathname] ?? {
    title: "Novaro AI",
    subtitle: "Marketing Command Center",
  };

  return (
    <CommandPaletteProvider>
    <SidebarProvider>
    <MobileMenuProvider>
    <KeyboardShortcutsProvider>
    <div className="relative min-h-screen bg-navy-deep">
      <div
        className="pointer-events-none fixed left-0 top-0 z-chrome hidden h-full w-[var(--sidebar-width)] overflow-hidden md:block"
        aria-hidden
      >
        <ParticleBackground />
      </div>
      <Sidebar />
      <div className="relative z-10 ml-0 flex min-h-screen flex-col pb-[calc(4rem+env(safe-area-inset-bottom))] md:ml-[var(--sidebar-width)] md:pb-0">
        <TopBar title={meta.title} subtitle={meta.subtitle} />
        <main className="flex-1 py-[var(--page-padding-y)]" id="main-content">
          <div className="page-content">
            <PageTransition key={pathname}>
              <ErrorBoundary label={meta.title}>
                <FirstRunShell pathname={pathname}>{children}</FirstRunShell>
              </ErrorBoundary>
            </PageTransition>
          </div>
        </main>
      </div>
      <MobileNav />
    </div>
    </KeyboardShortcutsProvider>
    </MobileMenuProvider>
    </SidebarProvider>
    </CommandPaletteProvider>
  );
}
