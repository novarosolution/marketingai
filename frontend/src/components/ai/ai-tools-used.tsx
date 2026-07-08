"use client";

import { cn } from "@/lib/cn";

const LABELS: Record<string, string> = {
  list_clients: "Clients",
  list_crm_contacts: "CRM contacts",
  list_crm_deals: "CRM deals",
  get_deals_at_risk: "Deals at risk",
  get_client_metrics: "Metrics",
  get_analytics_overview: "Analytics",
  get_ad_metrics: "Ad metrics",
  get_seo_snapshot: "SEO",
  get_brand_profile: "Brand profile",
  search_brain: "Brain search",
  search_web: "Web search",
  compare_leads_trend: "Leads trend",
  list_pending_approvals: "Approvals",
  propose_email_campaign: "Draft email",
  propose_social_post: "Draft social",
  propose_social_posts: "Draft social",
  propose_task: "Draft task",
  propose_invoice: "Draft invoice",
  propose_whatsapp_broadcast: "Draft WhatsApp",
  propose_funnel: "Draft funnel",
  propose_strategy: "Draft strategy",
  get_my_capabilities: "Capabilities",
  get_brain_status: "Brain status",
  get_memory_summary: "Memory summary",
  get_client_knowledge: "Client knowledge",
  get_training_guidance: "Training guide",
  check_capability: "Capability check",
  data_query: "Data query",
};

type Props = {
  tools: string[];
  className?: string;
};

/** Compact chips showing which AI tools were invoked for an answer. */
export function AiToolsUsed({ tools, className }: Props) {
  if (!tools.length) return null;
  const unique = Array.from(new Set(tools));
  return (
    <div className={cn("flex flex-wrap items-center gap-1", className)} data-testid="ai-tools-used">
      <span className="type-micro uppercase tracking-wide text-text-muted mr-0.5">Tools</span>
      {unique.map((t) => (
        <span
          key={t}
          className="rounded-full border border-accent-cyan/30 bg-accent-cyan/5 px-2 py-0.5 type-micro text-accent-cyan"
          title={t}
        >
          {LABELS[t] || t.replace(/_/g, " ")}
        </span>
      ))}
    </div>
  );
}
