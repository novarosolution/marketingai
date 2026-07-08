import type { ChecklistStepId } from "@/lib/onboarding";
import type { EmptyIcon } from "@/components/ui/empty-state";

export type EmptyPresetId =
  | "no-client"
  | "contacts-empty"
  | "deals-empty"
  | "deals-no-pipeline"
  | "deals-filtered"
  | "content-empty"
  | "memory-empty"
  | "strategist-empty"
  | "approvals-clear"
  | "brain-empty"
  | "campaigns-empty"
  | "forms-empty"
  | "email-empty"
  | "workflows-empty"
  | "tasks-empty"
  | "inbox-empty"
  | "social-no-client"
  | "social-inbox-empty"
  | "social-no-accounts"
  | "integrations-empty"
  | "analytics-empty"
  | "reports-empty"
  | "funnels-empty"
  | "reviews-empty"
  | "seo-empty"
  | "ads-empty"
  | "command-center-clear"
  | "clients-empty"
  | "landing-pages-empty";

export interface EmptyPreset {
  icon: EmptyIcon;
  title: string;
  whatIs: string;
  description: string;
}

export interface ModuleGuide {
  hint: string;
  onboarding?: {
    title: string;
    tips: { title: string; body: string }[];
  };
}

export interface SetupStep {
  id: ChecklistStepId;
  label: string;
  description: string;
  href: string;
}

export const EMPTY_PRESETS: Record<EmptyPresetId, EmptyPreset> = {
  "no-client": {
    icon: "users",
    title: "Pick a client to begin",
    whatIs: "Novaro works per client — select one to see their data.",
    description: "Use the client switcher in the top bar, or add a new client account.",
  },
  "contacts-empty": {
    icon: "users",
    title: "Your CRM starts here",
    whatIs: "Contacts are leads and customers — track stage, activity, and AI scores.",
    description: "Add your first contact manually or import a CSV to populate the pipeline.",
  },
  "deals-empty": {
    icon: "pipeline",
    title: "Track revenue in the pipeline",
    whatIs: "Deals move through stages — drag cards on the kanban to update progress.",
    description: "Create your first deal and assign it to a stage to start forecasting.",
  },
  "deals-no-pipeline": {
    icon: "pipeline",
    title: "Set up a sales pipeline",
    whatIs: "Pipelines define the stages deals move through.",
    description: "Create a pipeline for this client, then add deals to each stage.",
  },
  "deals-filtered": {
    icon: "search",
    title: "No deals match",
    whatIs: "Filters are hiding results — widen your search or add a new deal.",
    description: "Try clearing filters or create a deal that matches your criteria.",
  },
  "content-empty": {
    icon: "calendar",
    title: "Plan your content week",
    whatIs: "The calendar holds posts across platforms — draft, schedule, or publish.",
    description: "Generate a full week with AI or add posts one at a time.",
  },
  "memory-empty": {
    icon: "brain",
    title: "Build long-term context",
    whatIs: "Memory stores facts Strategist reuses across every conversation.",
    description: "Say “remember that …” in chat or teach preferences here.",
  },
  "strategist-empty": {
    icon: "spark",
    title: "Your AI marketing strategist",
    whatIs: "Ask questions, get plans — Brain answers first, then AI cascade.",
    description: "Try a suggested prompt or type your own question below.",
  },
  "approvals-clear": {
    icon: "check",
    title: "Nothing waiting on you",
    whatIs: "Approvals gate sends and spend — drafts land here for review.",
    description: "When AI or your team creates drafts, they'll appear here for sign-off.",
  },
  "brain-empty": {
    icon: "brain",
    title: "Teach Novaro Brain",
    whatIs: "Brain is your agency knowledge base — reused by every AI feature.",
    description: "Add entries manually or let AI features populate the library.",
  },
  "campaigns-empty": {
    icon: "megaphone",
    title: "Launch your first campaign",
    whatIs: "Campaigns group paid and organic efforts with unified tracking.",
    description: "Create a campaign to connect ads, content, and results.",
  },
  "forms-empty": {
    icon: "form",
    title: "Capture leads with forms",
    whatIs: "Drag-and-drop forms with DPDP consent — embed on any site.",
    description: "Build your first form and publish the embed code.",
  },
  "email-empty": {
    icon: "mail",
    title: "Send your first email",
    whatIs: "Email campaigns with segments, scheduling, and open/click tracking.",
    description: "Create a campaign, pick a segment, and schedule a send.",
  },
  "workflows-empty": {
    icon: "workflow",
    title: "Automate repetitive work",
    whatIs: "Workflows trigger actions when contacts move stages or events fire.",
    description: "Create your first automation from a template or scratch.",
  },
  "tasks-empty": {
    icon: "tasks",
    title: "No activity yet",
    whatIs: "Tasks and comments from your team show up in this feed.",
    description: "Create a task or comment on a deal to start the timeline.",
  },
  "inbox-empty": {
    icon: "inbox",
    title: "Unified inbox",
    whatIs: "WhatsApp and SMS replies from leads appear here.",
    description: "Connect messaging in Settings, then inbound chats land here.",
  },
  "social-no-client": {
    icon: "social",
    title: "Social publishing",
    whatIs: "Schedule and reply across Instagram, Facebook, and LinkedIn.",
    description: "Select a client, then connect social accounts in Settings.",
  },
  "social-inbox-empty": {
    icon: "inbox",
    title: "Social inbox is clear",
    whatIs: "Comments and DMs from connected accounts sync here.",
    description: "Hit Sync to pull the latest comments and messages.",
  },
  "social-no-accounts": {
    icon: "social",
    title: "Connect social accounts",
    whatIs: "Link platforms to publish and reply from Novaro.",
    description: "Connect Instagram, Facebook, or LinkedIn in Settings → Integrations.",
  },
  "integrations-empty": {
    icon: "plug",
    title: "Connect your stack",
    whatIs: "Integrations pull ad spend, analytics, email, and social into one place.",
    description: "Connect Meta, Google, or your email provider to get started.",
  },
  "analytics-empty": {
    icon: "chart",
    title: "Analytics need data",
    whatIs: "Channel ROI, funnels, and attribution live here once data flows in.",
    description: "Connect integrations or run campaigns to populate metrics.",
  },
  "reports-empty": {
    icon: "chart",
    title: "Automate client reports",
    whatIs: "Scheduled PDFs with attribution and AI summaries.",
    description: "Create a monthly schedule to auto-deliver to clients.",
  },
  "funnels-empty": {
    icon: "funnel",
    title: "Map conversion funnels",
    whatIs: "Visual step flows show where leads drop off.",
    description: "Create a funnel and attach tracking to each step.",
  },
  "reviews-empty": {
    icon: "star",
    title: "Monitor reputation",
    whatIs: "Google and Facebook reviews sync here for response tracking.",
    description: "Connect review sources in Settings, then sync.",
  },
  "seo-empty": {
    icon: "search",
    title: "Track keyword ranks",
    whatIs: "SEO monitors position changes for target keywords.",
    description: "Add keywords to start rank tracking for this client.",
  },
  "ads-empty": {
    icon: "megaphone",
    title: "Manage ad spend",
    whatIs: "Platform campaigns, pacing alerts, and AI optimization queue.",
    description: "Connect Meta or Google Ads to see live campaigns.",
  },
  "command-center-clear": {
    icon: "check",
    title: "All clear",
    whatIs: "Urgent items from across modules surface here first.",
    description: "No urgent actions right now — check back from the dashboard.",
  },
  "clients-empty": {
    icon: "users",
    title: "Add your first client",
    whatIs: "Clients are workspaces — each has its own CRM, content, and analytics.",
    description: "Create a client account to unlock the full command center.",
  },
  "landing-pages-empty": {
    icon: "form",
    title: "Build landing pages",
    whatIs: "Block builder pages publish at /p/your-slug with forms built in.",
    description: "Create a page with hero, form, and CTA blocks.",
  },
};

export const MODULE_GUIDES: Record<string, ModuleGuide> = {
  dashboard: {
    hint: "The dashboard is your command center — KPIs, charts, and AI briefing update live for the selected client.",
    onboarding: {
      title: "Welcome to your command center",
      tips: [
        { title: "Quick actions", body: "Use Create (+) or the cards below to add contacts, deals, or content in one click." },
        { title: "Date range", body: "Toggle 7D–6M to compare performance across periods — your choice is remembered." },
        { title: "AI briefing", body: "Scroll to the briefing panel for a daily summary and recommended next steps." },
      ],
    },
  },
  contacts: {
    hint: "Contacts are your CRM — filter by lifecycle stage, import CSV, or use AI scoring from the detail drawer.",
    onboarding: {
      title: "CRM contacts",
      tips: [
        { title: "Add or import", body: "Click Add contact or More → Import CSV to populate your pipeline fast." },
        { title: "Lifecycle stages", body: "Move leads from Lead → MQL → SQL as they qualify — filters help you focus." },
        { title: "Activity timeline", body: "Open a contact to see calls, emails, and AI summaries in one place." },
      ],
    },
  },
  deals: {
    hint: "Drag deal cards between columns to change stage. Switch to List view for bulk sorting and filters.",
    onboarding: {
      title: "Sales pipeline",
      tips: [
        { title: "Kanban view", body: "Drag cards across stages — changes save instantly and update forecast KPIs." },
        { title: "At-risk AI", body: "Click At-risk AI to flag deals that need attention based on pipeline data." },
        { title: "Win / lose", body: "Open a deal drawer to mark won, lost (with reason), or edit value and close date." },
      ],
    },
  },
  content: {
    hint: "Generate a full week with AI or click + on any day to add a single post. Edit status to move draft → scheduled → published.",
    onboarding: {
      title: "Content planner",
      tips: [
        { title: "AI generate", body: "Empty week? Hit Generate week — AI fills all seven days with platform-specific ideas." },
        { title: "Per-day posts", body: "Click + on a day column to add one post manually with platform and copy." },
        { title: "Approval flow", body: "Drafts can route to Approvals before publishing — check Run → Approvals." },
      ],
    },
  },
  strategist: {
    hint: "Brain answers from your knowledge base first. Use suggested prompts or ask anything about the selected client.",
    onboarding: {
      title: "AI Strategist",
      tips: [
        { title: "Client context", body: "Select a client first — answers use their Brain entries and CRM data." },
        { title: "Remember facts", body: "Say “remember that …” in chat to save preferences to long-term Memory." },
        { title: "Model picker", body: "Force a specific AI provider from the dropdown if you want consistent style." },
      ],
    },
  },
  memory: {
    hint: "Memories persist across chats — pin important ones and resolve conflicts when duplicates appear.",
  },
  brain: {
    hint: "Brain entries power every AI feature. Higher confidence and reuse scores mean better answers.",
  },
  campaigns: {
    hint: "Group ads and organic under one campaign to track unified ROI.",
  },
  ads: {
    hint: "Pacing alerts flag overspend. Queue AI optimizations from the recommendations panel.",
  },
  analytics: {
    hint: "Deep-dive metrics — switch date range to compare channel performance and funnel drop-off.",
  },
  forms: {
    hint: "Drag field types into the builder. DPDP consent and exit-intent blocks are built in.",
  },
  email: {
    hint: "Build with blocks, pick a segment, schedule sends — opens and clicks track automatically.",
  },
  funnels: {
    hint: "Each step tracks conversion — attach URLs or events to measure drop-off.",
  },
  workflows: {
    hint: "Triggers fire on stage changes, form submits, or schedules — chain actions without code.",
  },
  tasks: {
    hint: "Tasks due this week surface on the dashboard. Assign owners and link to deals or contacts.",
  },
  approvals: {
    hint: "Nothing publishes or spends until approved here — review AI drafts before they go live.",
  },
  inbox: {
    hint: "Reply to WhatsApp and SMS from one thread view — templates speed up common responses.",
  },
  social: {
    hint: "Connect accounts in Settings, then schedule posts and reply to comments from the inbox tab.",
  },
  reviews: {
    hint: "Sync Google and Facebook reviews — respond and track rating trends over time.",
  },
  seo: {
    hint: "Add target keywords per client — rank changes appear after the next crawl sync.",
  },
  reports: {
    hint: "Schedule monthly PDFs with attribution — clients receive branded reports automatically.",
  },
  settings: {
    hint: "Integrations hub connects Meta, Google, email, and webhooks. Team RBAC lives under Team.",
  },
  clients: {
    hint: "Each client is an isolated workspace — switch clients from the top bar without losing context.",
  },
};

export const SETUP_STEPS: SetupStep[] = [
  {
    id: "client",
    label: "Add a client",
    description: "Create or select a client workspace",
    href: "/clients",
  },
  {
    id: "integrations",
    label: "Connect integrations",
    description: "Meta, Google, email, messaging",
    href: "/settings",
  },
  {
    id: "contacts",
    label: "Import contacts",
    description: "Populate your CRM pipeline",
    href: "/contacts",
  },
  {
    id: "deal",
    label: "Create a deal",
    description: "Track an opportunity in kanban",
    href: "/deals?create=deal",
  },
  {
    id: "content",
    label: "Plan content",
    description: "Fill the weekly calendar",
    href: "/content",
  },
  {
    id: "strategist",
    label: "Ask Strategist",
    description: "Get AI recommendations",
    href: "/strategist",
  },
  {
    id: "approvals",
    label: "Review approvals",
    description: "Sign off drafts before publish",
    href: "/approvals",
  },
];
