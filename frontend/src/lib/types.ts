export type RangeKey = "7d" | "30d" | "90d" | "6m";

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
  pages: number;
}

export interface Client {
  _id: string;
  name: string;
  industry: string;
  type: "service" | "product";
  status: "active" | "onboarding" | "paused";
  brandNotes?: string;
  brandProfile?: BrandProfile;
  subAccountId?: string;
  teamId?: string;
  clonedFromId?: string;
  contact?: { email: string; phone: string; whatsapp: string };
}

export interface Offering {
  name: string;
  description?: string;
  priceMin?: number | null;
  priceMax?: number | null;
  currency?: string;
}

export interface Persona {
  name?: string;
  ageMin?: number | null;
  ageMax?: number | null;
  location?: string;
  income?: string;
  painPoints?: string[];
  description?: string;
}

export interface BrandVoiceProfile {
  tone?: string;
  doSay?: string[];
  dontSay?: string[];
}

export interface MarketingGoals {
  goals?: string[];
  monthlyBudgetInr?: number | null;
  priorityChannels?: string[];
}

export interface BrandProfile {
  legalName?: string;
  brandName?: string;
  city?: string;
  website?: string;
  languages?: string[];
  oneLiner?: string;
  description?: string;
  mission?: string;
  brandStory?: string;
  foundingYear?: number | null;
  teamSize?: string;
  offerings?: Offering[];
  personas?: Persona[];
  usps?: string[];
  competitors?: string[];
  differentiator?: string;
  voice?: BrandVoiceProfile;
  goals?: MarketingGoals;
  primaryLogoAssetId?: string | null;
  featuredAssetIds?: string[];
}

export type SetupWizardStep =
  | "basics"
  | "about"
  | "offerings"
  | "audience"
  | "voice"
  | "visuals"
  | "goals"
  | "connect"
  | "portal"
  | "review";

export interface SetupWizardMeta {
  currentStep: SetupWizardStep;
  completedSteps: SetupWizardStep[];
  mode: "new" | "rerun";
  connectSkipped: boolean;
  portalSkipped: boolean;
  startedAt: string;
  lastSavedAt?: string | null;
  completedAt?: string | null;
}

export interface SetupWizardBasics {
  name: string;
  industry: string;
  type: "service" | "product";
  contact: { email: string; phone: string; whatsapp: string };
  brandName: string;
  city: string;
  website: string;
  languages: string[];
}

export interface SetupWizardRead {
  clientId: string;
  setupWizard: SetupWizardMeta;
  basics?: SetupWizardBasics | null;
  brandProfile: BrandProfile;
  brandNotes: string;
}

export interface SetupWizardInProgressItem {
  clientId: string;
  name: string;
  currentStep: SetupWizardStep;
  lastSavedAt?: string | null;
}

export interface SubAccountBranding {
  brandName: string;
  logoUrl: string;
  accentColor: string;
  secondaryColor: string;
}

export interface UsageLimits {
  maxClients: number;
  maxWorkflows: number;
  maxFunnels: number;
  maxAiCallsMonthly: number;
}

export interface UsageSnapshot {
  clients: number;
  workflows: number;
  funnels: number;
  aiCallsMonth: number;
}

export interface SubAccount {
  _id: string;
  teamId: string;
  name: string;
  slug: string;
  status: "active" | "paused" | "trial";
  branding: SubAccountBranding;
  usageLimits: UsageLimits;
  usage: UsageSnapshot;
  createdAt: string;
}

export interface ClientHealthRow {
  clientId: string;
  name: string;
  status: string;
  spend: number;
  leads: number;
  mrr: number;
  healthScore: number;
  roas: number;
  activeDeals?: number;
  pipelineValue?: number;
  overdueInvoices?: number;
  pendingApprovals?: number;
  lastActivityAt?: string | null;
  subAccountId?: string;
  subAccountName?: string;
  churnRiskPct?: number;
  churnReasons?: string[];
}

export interface FounderDashboard {
  clientCount: number;
  totalActiveDeals: number;
  totalPipelineValue: number;
  totalOverdueInvoices: number;
  totalPendingApprovals: number;
  avgHealthScore: number;
  clients: ClientHealthRow[];
  recentActivity: FounderActivityItem[];
}

export interface FounderActivityItem {
  kind: string;
  at?: string;
  title: string;
  meta: Record<string, string | undefined>;
  clientId?: string;
  clientName?: string;
}

export type ReadinessStatus = "done" | "missing" | "partial";

export interface ReadinessItem {
  id: string;
  label: string;
  status: ReadinessStatus;
  detail: string;
  liveMock?: string | null;
  fixHref?: string | null;
  fixLabel?: string | null;
  dashboardUrl?: string | null;
}

export interface ReadinessSection {
  id: string;
  title: string;
  items: ReadinessItem[];
  scorePct: number;
}

export interface WebhookReadinessItem {
  id: string;
  provider: string;
  label: string;
  method: string;
  url: string;
  verification: string;
  lastReceivedAt: string | null;
  status: ReadinessStatus;
}

export interface ClientReadinessItem {
  clientId: string;
  name: string;
  completenessPct: number;
  status: ReadinessStatus;
  breakdown: Record<string, ReadinessStatus>;
  fixHref: string;
  currentStep?: string | null;
}

export interface ReadinessChecklist {
  generatedAt: string;
  env: string;
  readyPct: number;
  coreConfig: ReadinessSection;
  aiProviders: ReadinessSection;
  marketingProviders: ReadinessSection;
  webhooks: WebhookReadinessItem[];
  clients: ClientReadinessItem[];
  production: ReadinessSection;
  testsPassing?: boolean | null;
  testsMessage?: string | null;
}

export interface AgencyOverview {
  subAccountId: string;
  subAccountName: string;
  totalSpend: number;
  totalLeads: number;
  totalMrr: number;
  clientCount: number;
  avgHealthScore: number;
  clients: ClientHealthRow[];
}

export type TaskStatus = "todo" | "in_progress" | "done" | "cancelled";
export type TaskPriority = "low" | "medium" | "high" | "urgent";

export interface TaskRelatedTo {
  type: string;
  id: string;
}

export interface Task {
  _id: string;
  clientId: string;
  title: string;
  assigneeId: string;
  assigneeName?: string;
  due?: string;
  status: TaskStatus;
  priority: TaskPriority;
  relatedTo: TaskRelatedTo;
  createdBy?: string;
  createdAt: string;
  updatedAt?: string;
}

export interface TeamFeedItem {
  kind: "task" | "comment" | "approval" | "audit";
  at?: string;
  title: string;
  meta: Record<string, string | undefined>;
}

export interface Notification {
  _id: string;
  userId: string;
  clientId: string;
  type: string;
  title: string;
  body: string;
  link: string;
  read: boolean;
  emailSent: boolean;
  createdAt: string;
}

export interface RecordComment {
  _id: string;
  clientId: string;
  resourceType: string;
  resourceId: string;
  body: string;
  authorId: string;
  authorName: string;
  mentions: string[];
  createdAt: string;
}

export interface ApprovalRequest {
  _id: string;
  clientId: string;
  resourceType: string;
  resourceId: string;
  resourceLabel: string;
  requestedBy: string;
  requestedByName: string;
  assigneeId: string;
  assigneeName: string;
  status: "pending" | "approved" | "rejected";
  note: string;
  reviewNote: string;
  createdAt: string;
  reviewedAt?: string;
}

export interface FeedItem {
  kind: string;
  at: string;
  title: string;
  meta: Record<string, unknown>;
}

export interface TeamMember {
  _id: string;
  name: string;
  email: string;
  role: string;
}

export interface BriefingPriority {
  rank: number;
  title: string;
  detail: string;
  type: "good" | "warn" | "act";
}

export interface BriefingPlanB {
  trigger: string;
  action: string;
  expectedImpact: string;
}

export interface ContextRetrievalItem {
  kind?: string;
  title?: string;
  snippet?: string;
  relevance?: number;
  sourceId?: string | null;
}

export interface ContextUsedSummary {
  clientId?: string | null;
  brandName?: string;
  oneLiner?: string;
  tone?: string;
  doSay?: string[];
  dontSay?: string[];
  offerings?: string[];
  usps?: string[];
  personas?: string[];
  goals?: string[];
  priorityChannels?: string[];
  assetDescriptions?: string[];
  retrievalItems?: ContextRetrievalItem[];
  recentActivity?: string[];
}

export interface BriefingRead {
  _id: string;
  clientId: string;
  briefingDate: string;
  summary: string;
  priorities: BriefingPriority[];
  planB?: BriefingPlanB;
  insightIds: string[];
  proposalIds: string[];
  contextUsed?: ContextUsedSummary | null;
  createdAt: string;
}

export interface CommandCenterBriefing {
  greeting: string;
  summary: string;
  wins: string[];
  risks: string[];
  topActions: { rank: number; title: string; detail?: string; clientId?: string; clientName?: string; href?: string }[];
  briefingDate?: string;
  generatedAt?: string;
  refreshed?: boolean;
}

export interface AttentionItem {
  id: string;
  kind: string;
  priority: number;
  clientId: string;
  clientName: string;
  title: string;
  reason?: string;
  actionType: string;
  actionHref?: string;
  actionLabel?: string;
  proposalId?: string;
  opportunityId?: string;
  dealId?: string;
  snoozed?: boolean;
  dismissed?: boolean;
}

export interface ProactiveSuggestion {
  id: string;
  clientId: string;
  clientName: string;
  title: string;
  reasoning?: string;
  kind?: string;
  actionLabel?: string;
  opportunityId?: string;
  proposalId?: string;
}

export interface CommandCenterResponse {
  briefing: CommandCenterBriefing;
  attention: AttentionItem[];
  suggestions: ProactiveSuggestion[];
  kpis: { label: string; value: string; delta?: number | null; trend?: string }[];
  clientHealth: { clientId: string; clientName: string; healthScore: number; rag: "green" | "amber" | "red"; leadsDelta?: number | null }[];
  scheduledToday: { clientId: string; clientName: string; title: string; channel?: string; scheduledAt?: string }[];
  layout: { cardOrder?: string[]; hiddenCards?: string[]; dismissedIds?: string[]; snoozedUntil?: Record<string, string> };
  role: string;
  clientCount: number;
  generatedAt?: string;
}

export interface ProposedActionSummary {
  _id: string;
  kind: string;
  label: string;
  risk: "draft" | "send" | "spend";
  status: string;
}

export interface AssistantCommandResponse {
  conversationId: string;
  reply: string;
  proposedActions: ProposedActionSummary[];
  toolsUsed: string[];
}

export type PredictionKind =
  | "lead_score"
  | "deal"
  | "churn"
  | "send_time"
  | "ad_forecast";

export interface DraftActionSuggestion {
  proposalKind: string;
  label: string;
  payload: Record<string, unknown>;
}

export interface PredictionBase {
  kind: PredictionKind;
  isEstimate: boolean;
  confidence: "low" | "medium" | "high";
  score?: number;
  reasons: string[];
  patternSummary?: string;
  recommendation?: string;
  suggestedAction?: DraftActionSuggestion;
  entityId?: string;
  entityLabel?: string;
  clientId?: string;
  meta?: Record<string, unknown>;
}

export interface LeadScorePrediction extends PredictionBase {
  kind: "lead_score";
  currentScore: number;
  predictiveScore: number;
}

export interface DealPredictionItem extends PredictionBase {
  kind: "deal";
  winProbability: number;
  atRisk: boolean;
  dealTitle: string;
  dealValue: number;
  stage: string;
}

export interface DealsPredictionResponse {
  items: DealPredictionItem[];
  isEstimate: boolean;
}

export interface ChurnPrediction extends PredictionBase {
  kind: "churn";
  churnRiskPct: number;
}

export interface SendTimeWindow {
  dayOfWeek: string;
  hourStart: number;
  hourEnd: number;
  score: number;
  audience: string;
}

export interface SendTimePrediction extends PredictionBase {
  kind: "send_time";
  channel: "email" | "social";
  windows: SendTimeWindow[];
  timezone: string;
}

export interface AdForecastItem {
  entityType: string;
  entityId: string;
  name: string;
  pacingStatus: string;
  pacingPct: number;
  forecastSpend7d: number;
  dailyBudget: number;
  reasons: string[];
}

export interface AdForecastPrediction extends PredictionBase {
  kind: "ad_forecast";
  campaigns: AdForecastItem[];
  totalForecastSpend7d: number;
}

export interface DraftActionResponse {
  proposalId: string;
  label: string;
  kind: string;
  status: string;
}

export type GuardrailCheckKind = "fact_check" | "brand_safety" | "hallucination" | "compliance";

export interface GuardrailIssue {
  kind: GuardrailCheckKind;
  severity: "warn" | "block";
  message: string;
  fixHint?: string;
  excerpt?: string;
}

export interface GuardrailReport {
  passed: boolean;
  isEstimate: boolean;
  requiresReview: boolean;
  issues: GuardrailIssue[];
  checksRun: GuardrailCheckKind[];
  summary: string;
}

export interface GuardrailFixResponse {
  text: string;
  guardrails: GuardrailReport;
  approvalNote: string;
}

export interface GuardrailChecksConfig {
  factCheck: boolean;
  brandSafety: boolean;
  hallucination: boolean;
  compliance: boolean;
}

export interface GuardrailFeatureConfig {
  enabled: boolean;
  checks: GuardrailChecksConfig;
}

export interface AIProposalAction {
  kind: string;
  label: string;
  risk: "draft" | "send" | "spend";
  payload: Record<string, unknown>;
  requiresConfirm: boolean;
}

export interface AIProposal {
  _id: string;
  clientId: string;
  source: string;
  action: AIProposalAction;
  status: "pending" | "approved" | "rejected" | "executed" | "cancelled";
  createdBy: string;
  createdByName: string;
  createdAt: string;
}

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
  ts?: string;
  contextUsed?: ContextUsedSummary | null;
  memoriesUsed?: MemoryRecallItem[];
  aiTrace?: AITrace | null;
  toolsUsed?: string[];
  proposedActions?: ProposedActionSummary[];
}

export interface Conversation {
  _id: string;
  userId: string;
  title: string;
  messages: ChatMessage[];
  createdAt: string;
  updatedAt: string;
  pinned?: boolean;
  kind?: string;
  clientId?: string;
}

export interface CampaignBrief {
  name: string;
  objective: string;
  audience: string;
  channelsBudget: { channel: string; budgetInr: number; rationale: string }[];
  adAngles: string[];
  offer: string;
  timeline: string;
  keyKpi: string;
}

export interface ContentItem {
  _id: string;
  clientId: string;
  weekOf: string;
  day: "MON" | "TUE" | "WED" | "THU" | "FRI" | "SAT" | "SUN";
  platform: "ig" | "fb" | "wa" | "google";
  idea: string;
  caption: string;
  status: "idea" | "scheduled" | "posted";
  scheduledAt?: string | null;
}

export interface ChannelsResponse {
  clientId: string;
  range: RangeKey;
  channels: { channel: string; spend: number; revenue: number; leads: number; conversions: number; roas: number }[];
}

export interface SourcesResponse {
  clientId: string;
  range: RangeKey;
  sources: { source: string; clicks: number; share: number }[];
}

export interface FunnelResponse {
  clientId: string;
  range: RangeKey;
  funnel: { stage: string; value: number; rate: number }[];
}

export interface AnalyzeResponse {
  clientId: string;
  summary: string;
  actions: { type: "good" | "warn" | "act"; text: string; priority: number }[];
  insightIds: string[];
}

export interface Strategy {
  _id: string;
  clientId: string;
  version: number;
  goal: string;
  planMarkdown: string;
  status: "active" | "archived";
}

export interface OverviewResponse {
  clientId: string;
  range: RangeKey;
  dataSource: "live" | "seeded";
  kpis: {
    roas: number;
    leads: number;
    conversions: number;
    conversionRate: number;
    spend: number;
    revenue: number;
    budget: number;
    spendVsBudget: number;
  };
  deltas: {
    roas: number | null;
    leads: number | null;
    conversionRate: number | null;
    spend: number | null;
    revenue: number | null;
  };
}

export interface CrmSummary {
  clientId: string;
  mqlCount: number;
  sqlCount: number;
  openDeals: number;
  pipelineValue: number;
  pendingApprovals: number;
}

export interface TimeseriesPoint {
  date: string;
  value: number;
}

export interface TimeseriesResponse {
  clientId: string;
  metric: string;
  range: RangeKey;
  series: TimeseriesPoint[];
  priorSeries?: TimeseriesPoint[];
}

export interface Insight {
  _id: string;
  clientId: string;
  type: "good" | "warn" | "act";
  text: string;
  category?: string;
  action?: {
    kind: string;
    targetType: string;
    targetId: string;
    payload?: Record<string, unknown>;
  };
  approval?: {
    status: "none" | "pending" | "approved" | "rejected";
    reviewedBy?: string;
    reviewedAt?: string;
    note?: string;
  };
  execution?: {
    status: "none" | "pending" | "done" | "failed";
    executedAt?: string;
    error?: string;
  };
  createdAt: string;
}

export interface CampaignKPIs {
  leads: number;
  orders: number;
  roas: number;
  conversionRate: number;
  cpl: number;
}

export interface Campaign {
  _id: string;
  clientId: string;
  name: string;
  channel: string;
  objective: string;
  status: "draft" | "live" | "optimizing" | "ended";
  budget: number;
  spend: number;
  kpis: CampaignKPIs;
}

export type LifecycleStage = "lead" | "mql" | "sql" | "customer" | "lost";

export type ActivityType =
  | "note"
  | "call"
  | "email"
  | "whatsapp"
  | "meeting"
  | "status";

export interface Contact {
  _id: string;
  clientId: string;
  name: string;
  email: string;
  phone: string;
  whatsapp: string;
  source: string;
  tags: string[];
  lifecycleStage: LifecycleStage;
  score: number;
  ownerId?: string | null;
  lastActivityAt?: string | null;
  customFields: Record<string, unknown>;
  createdAt: string;
}

export interface Activity {
  _id: string;
  contactId: string;
  type: ActivityType;
  body: string;
  by: string;
  at: string;
}

export interface ContactImportResult {
  imported: number;
  skipped: number;
  updated?: number;
  errors: string[];
  headers?: string[];
  mappingUsed?: Record<string, string>;
}

export type ContactFieldType = "text" | "number" | "date" | "select" | "boolean";

export interface ContactFieldDefinition {
  _id: string;
  clientId: string;
  key: string;
  label: string;
  fieldType: ContactFieldType;
  options: string[];
  required: boolean;
}

export interface DuplicateGroup {
  matchReason: string;
  contacts: Array<{
    id: string;
    name: string;
    email: string;
    phone: string;
    score: number;
    lifecycleStage: string;
  }>;
}

export interface ImportPreview {
  headers: string[];
  sampleRows: Record<string, string>[];
}

export interface ContactSummarizeResponse {
  contactId: string;
  summary: string;
  nextStep: string;
  contextUsed?: ContextUsedSummary | null;
}

export interface DealSummarizeResponse {
  dealId: string;
  summary: string;
  nextStep: string;
  contextUsed?: ContextUsedSummary | null;
}

export interface Pipeline {
  _id: string;
  clientId: string;
  name: string;
  stages: string[];
  rottingDays?: number;
  stageAutomations?: StageAutomation[];
  createdAt: string;
}

export interface StageAutomation {
  stage: string;
  action: "create_task" | "log_activity";
  config: Record<string, string | number>;
}

export type DealStatus = "open" | "won" | "lost";

export const LOST_REASONS = [
  { value: "price", label: "Price / budget" },
  { value: "competitor", label: "Chose competitor" },
  { value: "timing", label: "Bad timing" },
  { value: "no_budget", label: "No budget" },
  { value: "no_response", label: "No response" },
  { value: "scope_mismatch", label: "Scope mismatch" },
  { value: "other", label: "Other" },
] as const;

export interface Deal {
  _id: string;
  clientId: string;
  contactId?: string | null;
  contactName?: string | null;
  title: string;
  value: number;
  currency: string;
  stage: string;
  pipelineId: string;
  probability: number;
  expectedClose?: string | null;
  status: DealStatus;
  ownerId?: string | null;
  lostReason?: string | null;
  invoiceId?: string | null;
  stageChangedAt?: string | null;
  daysStale?: number;
  isRotting?: boolean;
  createdAt: string;
}

export interface DealStats {
  clientId: string;
  pipelineId?: string | null;
  pipelineValue: number;
  forecast: number;
  weightedForecast: number;
  winRate: number;
  openCount: number;
  wonCount: number;
  lostCount: number;
  rottingCount: number;
}

export interface RottingDeal {
  dealId: string;
  title: string;
  stage: string;
  value: number;
  daysStale: number;
  reason: "stage_stale" | "overdue_close";
}

export interface DealInvoiceHandoff {
  invoiceId: string;
  invoiceNumber: string;
  amount: number;
  dealId: string;
}

export interface AtRiskDeal {
  dealId: string;
  title: string;
  risk: string;
  recommendation: string;
}

export interface DealsAtRiskResponse {
  clientId: string;
  summary: string;
  atRiskDeals: AtRiskDeal[];
  actions: string[];
  contextUsed?: ContextUsedSummary | null;
}

export type FormFieldType =
  | "text"
  | "email"
  | "phone"
  | "textarea"
  | "select"
  | "checkbox"
  | "consent";

export interface FormField {
  id: string;
  type: FormFieldType;
  label: string;
  name: string;
  required: boolean;
  placeholder: string;
  options: string[];
}

export interface FormSettings {
  submitMessage: string;
  redirectUrl?: string | null;
  tags: string[];
  automationRules: { action: string; value: string }[];
  exitIntentEnabled: boolean;
  exitIntentTitle: string;
  exitIntentBody: string;
  consentText: string;
  dpdpConsentRequired: boolean;
  honeypotField: string;
}

export interface LeadForm {
  _id: string;
  clientId: string;
  name: string;
  fields: FormField[];
  settings: FormSettings;
  embedCode: string;
}

export type BlockType = "hero" | "text" | "image" | "form" | "cta";

export interface PageBlock {
  id: string;
  type: BlockType;
  props: Record<string, string>;
}

export interface PageTheme {
  primaryColor: string;
  background: string;
  accent: string;
  font: string;
  abVariant?: "A" | "B" | null;
  abParentId?: string | null;
}

export interface FormStats {
  formId: string;
  submissionCount: number;
  leadsThisMonth: number;
}

export interface LandingPage {
  _id: string;
  clientId: string;
  name: string;
  slug: string;
  blocks: PageBlock[];
  published: boolean;
  theme: PageTheme;
  formId?: string | null;
  createdAt: string;
}

export interface FormCopyResponse {
  headline: string;
  description: string;
  fieldPlaceholders: Record<string, string>;
  submitButton: string;
  consentText: string;
  contextUsed?: ContextUsedSummary | null;
}

export interface LandingPageCopyResponse {
  blocks: { type: BlockType; props: Record<string, string> }[];
  contextUsed?: ContextUsedSummary | null;
}

export interface FormSubmitResponse {
  success: boolean;
  contactId?: string;
  message: string;
}

export type FunnelStepType = "page" | "form" | "email" | "wait" | "condition";

export interface FunnelStep {
  id: string;
  type: FunnelStepType;
  ref: string;
  label: string;
}

export interface MarketingFunnel {
  _id: string;
  clientId: string;
  name: string;
  steps: FunnelStep[];
  createdAt: string;
}

export interface FunnelStepStats {
  index: number;
  type: FunnelStepType;
  ref: string;
  label: string;
  entered: number;
  completed: number;
  conversionFromPrevious: number | null;
  conversionFromStart: number;
}

export interface FunnelStats {
  funnelId: string;
  clientId: string;
  name: string;
  steps: FunnelStepStats[];
  overallConversion: number;
}

export interface FunnelDesignResponse {
  name: string;
  steps: FunnelStep[];
  rationale: string;
}

export type EmailBlockType = "header" | "text" | "button" | "image" | "divider";

export interface EmailBlock {
  id: string;
  type: EmailBlockType;
  props: Record<string, string>;
}

export interface SegmentRule {
  field: string;
  op: "eq" | "neq" | "contains" | "gte" | "lte" | "in";
  value: string;
}

export interface AudienceSegment {
  _id: string;
  clientId: string;
  name: string;
  rules: SegmentRule[];
  createdAt: string;
}

export interface SegmentPreview {
  segmentId: string;
  count: number;
  sampleEmails: string[];
}

export interface EmailTemplate {
  _id: string;
  clientId: string;
  name: string;
  subject: string;
  html: string;
  blocks: EmailBlock[];
  createdAt: string;
}

export type EmailCampaignStatus = "draft" | "scheduled" | "sent";

export interface EmailCampaignStats {
  sent: number;
  opens: number;
  clicks: number;
  unsub: number;
}

export interface EmailCampaign {
  _id: string;
  clientId: string;
  name: string;
  subject: string;
  html: string;
  blocks: EmailBlock[];
  segmentId?: string | null;
  status: EmailCampaignStatus;
  scheduledAt?: string | null;
  stats: EmailCampaignStats;
  createdAt: string;
}

export interface EmailWriteResponse {
  subject: string;
  blocks: EmailBlock[];
  html: string;
  contextUsed?: ContextUsedSummary | null;
  guardrails?: GuardrailReport | null;
}

export interface SubjectLinesResponse {
  variants: string[];
  contextUsed?: ContextUsedSummary | null;
}

export interface EmailCampaignSendResult {
  campaignId: string;
  sent: number;
  skipped: number;
  errors: string[];
}

export type MessageChannel = "sms" | "whatsapp";
export type MessageDirection = "inbound" | "outbound";

export interface Message {
  _id: string;
  clientId: string;
  contactId: string;
  channel: MessageChannel;
  direction: MessageDirection;
  body: string;
  templateId?: string | null;
  status: string;
  createdAt: string;
  contactName?: string | null;
}

export interface MessageThread {
  contactId: string;
  contactName: string;
  phone: string;
  channel: MessageChannel;
  lastBody: string;
  lastAt: string;
  unread: number;
}

export interface WhatsAppTemplate {
  _id: string;
  clientId: string;
  name: string;
  waTemplateName: string;
  language: string;
  category: string;
  status: string;
  body: string;
  variables: string[];
  createdAt: string;
}

export interface DraftReplyResponse {
  reply: string;
}

export interface WriteBroadcastResponse {
  body: string;
  templateName?: string;
  variables?: string[];
}

export type WorkflowTriggerType =
  | "form_submit"
  | "tag_added"
  | "stage_change"
  | "new_contact"
  | "datetime"
  | "webhook";

export type WorkflowStepType = "action" | "delay" | "condition" | "branch";

export interface WorkflowStep {
  id: string;
  type: WorkflowStepType;
  label: string;
  config: Record<string, string | number | boolean>;
}

export interface MarketingWorkflow {
  _id: string;
  clientId: string;
  name: string;
  trigger: { type: WorkflowTriggerType; config: Record<string, string> };
  steps: WorkflowStep[];
  active: boolean;
  createdAt: string;
  enrollmentCount?: number;
  activeEnrollments?: number;
}

export interface WorkflowEnrollment {
  _id: string;
  workflowId: string;
  clientId: string;
  contactId?: string | null;
  status: string;
  currentStepIndex: number;
  resumeAt?: string | null;
  startedAt: string;
  updatedAt: string;
  completedAt?: string | null;
  logs: string[];
}

export interface WorkflowBuildResponse {
  name: string;
  trigger: { type: WorkflowTriggerType; config: Record<string, string> };
  steps: WorkflowStep[];
  rationale: string;
}

export type SocialPlatform = "ig" | "fb" | "linkedin" | "google";

export interface SocialAccount {
  _id: string;
  clientId: string;
  platform: SocialPlatform;
  displayName: string;
  externalId?: string;
  pageId?: string;
  igBusinessId?: string;
  status: string;
  avatarUrl?: string;
  connectedAt: string;
}

export interface SocialMediaItem {
  url: string;
  type: string;
  alt?: string;
}

export interface SocialPostStats {
  likes: number;
  comments: number;
  shares: number;
  impressions: number;
  reach: number;
}

export interface SocialPost {
  _id: string;
  clientId: string;
  accountIds: string[];
  content: string;
  media: SocialMediaItem[];
  scheduledAt?: string | null;
  status: string;
  stats: SocialPostStats;
  approval?: { status: string; note?: string };
  createdAt: string;
  publishedAt?: string | null;
  externalIds?: Record<string, string>;
  publishError?: string | null;
  accountNames?: string[];
}

export interface SocialInteraction {
  _id: string;
  clientId: string;
  accountId: string;
  platform: string;
  type: "comment" | "dm";
  externalId?: string;
  postId?: string | null;
  authorName: string;
  authorHandle?: string;
  body: string;
  direction: string;
  status: string;
  createdAt: string;
  accountName?: string | null;
}

export interface SocialWeekPostsResponse {
  posts: { day: string; platform: string; content: string; scheduledAt?: string }[];
  savedCount: number;
  contextUsed?: ContextUsedSummary | null;
}

export interface SocialReplyCommentResponse {
  reply: string;
  contextUsed?: ContextUsedSummary | null;
}

export type AssetType = "image" | "video" | "doc";

export interface Asset {
  _id: string;
  clientId: string;
  type: AssetType;
  url: string;
  thumbnailUrl?: string;
  name: string;
  tags: string[];
  folder: string;
  mimeType?: string;
  sizeBytes?: number;
  visionDescription?: string;
  visionAnalyzedAt?: string | null;
  createdAt: string;
}

export interface FolderSummary {
  folder: string;
  count: number;
}

export interface BrandLogo {
  url: string;
  label: string;
  variant: string;
}

export interface BrandColor {
  name: string;
  hex: string;
}

export interface BrandFont {
  name: string;
  family: string;
  role: string;
}

export interface BrandKit {
  _id: string;
  clientId: string;
  logos: BrandLogo[];
  colors: BrandColor[];
  fonts: BrandFont[];
  voice: string;
  updatedAt: string;
}

export interface ImageProviderAttempt {
  provider: string;
  ok: boolean;
  skipped?: boolean;
  error?: string;
  model?: string;
}

export interface StudioGenerateResponse {
  kind: string;
  output: string;
  variants: string[];
  contextUsed?: ContextUsedSummary | null;
  modelProvider?: string;
  model?: string;
  historyId?: string;
  aiTrace?: AITrace;
  recommendedLabel?: string;
  recommendedReason?: string;
}

export interface StudioQuickEditResponse {
  output: string;
  variants: string[];
  modelProvider?: string;
  model?: string;
  action?: string;
}

export interface StudioEnhancePromptResponse {
  prompt: string;
  negativePrompt?: string;
  modelProvider?: string;
  model?: string;
}

export interface StudioImageItem {
  assetId: string;
  url: string;
  thumbnailUrl?: string;
  caption?: string;
  altText?: string;
  seed?: number | null;
}

export interface StudioImageGenerateResponse {
  assetId: string;
  url: string;
  thumbnailUrl?: string;
  caption: string;
  altText: string;
  imagePrompt: string;
  negativePrompt?: string;
  imageProvider: string;
  providerAttempts?: ImageProviderAttempt[];
  images?: StudioImageItem[];
  historyId?: string;
  trace?: AITrace | null;
  contextUsed?: ContextUsedSummary | null;
}

export interface StudioVideoGenerateResponse {
  assetId: string;
  url: string;
  thumbnailUrl?: string;
  videoProvider: string;
  providerAttempts?: ImageProviderAttempt[];
  historyId?: string;
}

export interface StudioHistoryItem {
  _id: string;
  clientId: string;
  kind: string;
  contentType: string;
  favorite?: boolean;
  outputData: Record<string, unknown>;
  inputData: Record<string, unknown>;
  createdAt: string;
}

export interface RankHistoryPoint {
  date: string;
  rank: number;
}

export interface SeoKeyword {
  _id: string;
  clientId: string;
  keyword: string;
  rank: number;
  change: number;
  volume: number;
  url?: string;
  history: RankHistoryPoint[];
  updatedAt: string;
}

export interface SeoAuditIssue {
  severity: string;
  message: string;
}

export interface SeoAuditResult {
  url: string;
  score: number;
  title: string;
  metaDescription: string;
  h1Count: number;
  issues: SeoAuditIssue[];
  checks: Record<string, unknown>;
}

export interface GbpPost {
  id: string;
  summary: string;
  callToAction?: string;
  state: string;
  createdAt?: string;
}

export interface GbpReview {
  id: string;
  author: string;
  rating: number;
  comment: string;
  reply?: string;
  createTime?: string;
}

export interface GbpInsights {
  views: number;
  searches: number;
  actions: number;
  period: string;
}

export interface GbpProfile {
  _id: string;
  clientId: string;
  gbpAccountId: string;
  locationName: string;
  posts: GbpPost[];
  reviews: GbpReview[];
  insights: GbpInsights;
  updatedAt: string;
}

export interface SuggestKeywordItem {
  keyword: string;
  volume?: number;
  difficulty?: string;
  intent?: string;
}

export interface SuggestKeywordsResponse {
  keywords: SuggestKeywordItem[];
  contextUsed?: ContextUsedSummary | null;
}

export interface GbpPostWriteResponse {
  summary: string;
  callToAction: string;
  variants: string[];
  contextUsed?: ContextUsedSummary | null;
}

export interface AdAccount {
  _id: string;
  clientId: string;
  provider: "meta" | "google";
  externalAccountId: string;
  name: string;
  currency: string;
  lastSyncedAt?: string;
}

export interface AdCampaign {
  _id: string;
  clientId: string;
  adAccountId: string;
  provider: "meta" | "google";
  externalId: string;
  name: string;
  objective: string;
  status: "active" | "paused" | "ended" | "draft";
  dailyBudget: number;
  lifetimeBudget: number;
  spend: number;
  impressions: number;
  clicks: number;
  conversions: number;
  revenue: number;
  roas: number;
  startDate?: string;
  endDate?: string;
  syncedAt: string;
}

export interface AdSet {
  _id: string;
  clientId: string;
  adCampaignId: string;
  externalId: string;
  name: string;
  status: "active" | "paused" | "ended";
  dailyBudget: number;
  spend: number;
  impressions: number;
  clicks: number;
  conversions: number;
  cpa: number;
  roas: number;
  targetingSummary: string;
}

export interface PacingAlert {
  entityType: string;
  entityId: string;
  name: string;
  severity: string;
  message: string;
  pacing: {
    expectedSpend: number;
    actualSpend: number;
    pacingPct: number;
    status: string;
    dailyBudget: number;
  };
}

export interface AdsOptimizeResponse {
  summary: string;
  proposals: {
    kind: string;
    targetType: string;
    targetId: string;
    text: string;
    payload?: Record<string, unknown>;
  }[];
  insightIds: string[];
  contextUsed?: ContextUsedSummary | null;
}

export interface AttributionCredit {
  channel: string;
  source: string;
  credit: number;
  conversions: number;
  revenue: number;
}

export interface AttributionResult {
  clientId: string;
  model: "first" | "last" | "linear";
  range: string;
  credits: AttributionCredit[];
  totalConversions: number;
  totalRevenue: number;
}

export type DashboardWidgetType = "kpi" | "chart" | "table" | "funnel";

export interface DashboardWidget {
  id: string;
  type: DashboardWidgetType;
  title: string;
  config: Record<string, unknown>;
}

export interface DashboardLayoutItem {
  i: string;
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface CustomDashboard {
  _id: string;
  clientId: string;
  name: string;
  widgets: DashboardWidget[];
  layout: DashboardLayoutItem[];
  defaultRange: RangeKey;
  createdAt: string;
  updatedAt: string;
}

export interface ScheduledReport {
  _id: string;
  clientId: string;
  name: string;
  frequency: "weekly" | "monthly";
  dayOfWeek: number;
  dayOfMonth: number;
  recipients: string[];
  range: RangeKey;
  enabled: boolean;
  whiteLabel: { brandName: string; logoUrl: string; accentColor: string };
  lastSentAt?: string;
  nextRunAt?: string;
  createdAt: string;
}

export interface ReportShare {
  _id: string;
  clientId: string;
  token: string;
  range: RangeKey;
  url: string;
  expiresAt: string;
  viewCount: number;
}

export interface MonthlySummaryResponse {
  summary: string;
  highlights: string[];
  recommendations: string[];
}

export interface Review {
  _id: string;
  clientId: string;
  source: "google" | "fb";
  rating: number;
  text: string;
  author: string;
  repliedAt?: string | null;
  replyText?: string;
  externalId?: string;
  createdAt: string;
}

export interface ReviewTrendPoint {
  date: string;
  avgRating: number;
  count: number;
}

export interface ReviewStats {
  clientId: string;
  avgRating: number;
  total: number;
  unreplied: number;
  bySource: Record<string, number>;
  trend: ReviewTrendPoint[];
}

export interface ReviewReplyDraftResponse {
  reply: string;
}

export interface Appointment {
  _id: string;
  clientId: string;
  contactId: string;
  service: string;
  start: string;
  end: string;
  status: "scheduled" | "confirmed" | "cancelled" | "completed" | "no_show";
  reminderSent: boolean;
  googleEventId?: string;
  contactName?: string;
}

export interface ServiceOption {
  name: string;
  durationMinutes: number;
}

export interface TimeRange {
  start: string;
  end: string;
}

export interface AvailabilitySettings {
  _id: string;
  clientId: string;
  bookingSlug: string;
  timezone: string;
  slotDurationMinutes: number;
  bufferMinutes: number;
  reminderHoursBefore: number;
  reminderChannels: string[];
  services: ServiceOption[];
  weeklyHours: Record<string, TimeRange[]>;
  enabled: boolean;
  googleCalendarId: string;
  updatedAt: string;
}

export interface PublicBookingInfo {
  slug: string;
  businessName: string;
  timezone: string;
  services: ServiceOption[];
  slotDurationMinutes: number;
  branding?: import("@/lib/public-branding").PublicBrandingBundle | null;
}

export interface PublicReportInfo {
  brandName: string;
  title: string;
  range: string;
  logoUrl?: string;
  primaryColor?: string;
  accentColor?: string;
  hideVendorBranding?: boolean;
  expiresAt?: string;
}

export interface InvoiceLineItem {
  description: string;
  quantity: number;
  rate: number;
  amount: number;
}

export type InvoiceStatus = "draft" | "sent" | "paid" | "overdue";
export type EstimateStatus =
  | "draft"
  | "sent"
  | "accepted"
  | "declined"
  | "expired"
  | "converted";

export interface Invoice {
  _id: string;
  clientId: string;
  contactId: string;
  invoiceNumber: string;
  items: InvoiceLineItem[];
  subtotal: number;
  tax: number;
  taxRate: number;
  amount: number;
  currency: string;
  status: InvoiceStatus;
  dueDate: string;
  paymentLink: string;
  paymentProvider: string;
  contactName?: string;
  notes: string;
  sentAt?: string;
  paidAt?: string;
  createdAt: string;
}

export interface Estimate {
  _id: string;
  clientId: string;
  contactId: string;
  estimateNumber: string;
  items: InvoiceLineItem[];
  subtotal: number;
  tax: number;
  taxRate: number;
  amount: number;
  currency: string;
  status: EstimateStatus;
  validUntil: string;
  contactName?: string;
  notes: string;
  invoiceId?: string;
  sentAt?: string;
  createdAt: string;
}

export interface InvoiceStats {
  totalOutstanding: number;
  totalPaidMonth: number;
  overdueCount: number;
  draftCount: number;
  sentCount: number;
  paidCount: number;
  currency: string;
}

export interface User {
  _id: string;
  name: string;
  email: string;
  role: "founder" | "manager" | "member" | "client";
}

export interface IntegrationHubItem {
  kind: string;
  label: string;
  status: "connected" | "disconnected" | "error" | "configured" | "pending";
  clientId?: string;
  accountId?: string;
  integrationId?: string;
  lastSyncedAt?: string;
  detail?: string;
  connectUrl?: string;
  disconnectUrl?: string;
}

export interface NotificationPrefs {
  emailMentions: boolean;
  emailTasks: boolean;
  emailBriefing: boolean;
  emailApprovals: boolean;
  inAppAll: boolean;
  inAppApprovals?: boolean;
  inAppDealsAtRisk?: boolean;
  inAppMessages?: boolean;
  inAppReminders?: boolean;
  inAppSystem?: boolean;
  inAppMentions?: boolean;
  inAppTasks?: boolean;
  digestDaily: boolean;
  pushEnabled?: boolean;
  pushApprovals?: boolean;
  pushDealsAtRisk?: boolean;
  pushMessages?: boolean;
  pushAppointments?: boolean;
  pushBriefing?: boolean;
}

export type CascadeMode = "draft+finalize" | "claude-only" | "free-only";

export type AITonePreset = "balanced" | "sharp" | "warm" | "formal";

export interface AISettings {
  monthlyClaudeTokenBudget: number;
  budgetPrefersFreeThresholdPct: number;
  featureModes: Record<string, CascadeMode>;
  freeTextProviderOrder: string[];
  featureProviderOverrides?: Record<string, string>;
  guardrailsEnabled?: boolean;
  guardrailFeatures?: Record<string, GuardrailFeatureConfig>;
  aiTone?: AITonePreset;
}

export interface PromptVersionStats {
  total: number;
  accepted: number;
  edited: number;
  rejected: number;
  acceptanceRate: number;
  editRate: number;
}

export interface AIPromptVersion {
  id: string;
  _id?: string;
  feature: string;
  version: number;
  label: string;
  template: string;
  status: string;
  stats: PromptVersionStats;
  parentVersionId?: string;
  improvementNotes?: string;
  createdAt?: string;
}

export interface AIPromptABTest {
  id: string;
  _id?: string;
  feature: string;
  status: string;
  controlVersionId: string;
  challengerVersionId: string;
  controlStats: PromptVersionStats;
  challengerStats: PromptVersionStats;
  winner?: string | null;
  startedAt?: string;
  endedAt?: string | null;
}

export interface AIPromptFeatureSummary {
  feature: string;
  featureLabel: string;
  liveVersion?: AIPromptVersion | null;
  versions: AIPromptVersion[];
  activeAbTest?: AIPromptABTest | null;
}

export interface AIPromptDashboard {
  features: AIPromptFeatureSummary[];
  lowAcceptanceThreshold: number;
}

export interface AITrace {
  feature?: string;
  mode?: string;
  draftProvider?: string;
  draftModel?: string;
  finalProvider?: string;
  finalModel?: string;
  latencyMs?: number;
  chain?: { provider: string; ok?: boolean; error?: string; skipped?: boolean; model?: string }[];
  substitutions?: string[];
  forcedProvider?: string;
  recommendedLabel?: string;
  recommendedReason?: string;
  cached?: boolean;
  budgetUsedPct?: number;
  /** Novaro Brain — confidence when answered from stored knowledge */
  brainConfidence?: number;
  brainSources?: { entryId?: string; type?: string; title?: string; url?: string }[];
  brainRoute?: string;
  brainInteractionId?: string;
  brainKnowledgeId?: string;
  brainStored?: boolean;
  externalCall?: boolean;
  webResearchUsed?: boolean;
  /** Personal Novaro-only chat */
  novaroOnly?: boolean;
  unknown?: boolean;
  offers?: ("teach" | "research")[];
  researchOptIn?: boolean;
  composed?: boolean;
  localCompose?: boolean;
  /** Unified orchestrator path */
  orchestrator?: boolean;
  orchestratorPath?: string;
  orchestratorSteps?: OrchestratorStep[];
  intent?: string;
  /** Reasoning router — simple (fast) vs complex (plan + verify) */
  reasoningPath?: string;
  complexity?: string;
  planStepCount?: number;
  selfCheckFlags?: string[];
  guardrailsPassed?: boolean;
  webSources?: { title?: string; url?: string; date?: string; type?: string }[];
  webFromCache?: boolean;
  webQueriesRun?: string[];
  timeSensitive?: boolean;
  freshUntil?: string;
}

export interface OrchestratorStep {
  step: string;
  status?: string;
  detail?: string;
  intent?: string;
  confidence?: number;
  draftProvider?: string;
  finalProvider?: string;
  provider?: string;
  web?: boolean;
  image?: boolean;
  tools?: string[];
  stored?: boolean;
  knowledgeId?: string;
  issues?: number;
}

export interface BrainStats {
  totalInteractions: number;
  brainAnswered: number;
  brainPct: number;
  externalCallsSaved: number;
  knowledgeEntries: number;
  avgConfidence?: number;
  externalCalls?: number;
  feedbackCount?: number;
  avgAcceptanceRate?: number;
}

export interface BrainDashboardStats extends BrainStats {
  trend: { date: string; brainPct: number; total: number }[];
  coverageByTask: { taskType: string; count: number }[];
  lowConfidenceGaps: { feature: string; escalations: number }[];
  staleWebEntries: number;
  needsReview: number;
  estimatedSavingsInr: number;
  acceptanceRates?: BrainAcceptanceRate[];
  avgAcceptanceRate?: number;
  feedbackCount?: number;
}

export interface MemoryRecallItem {
  _id: string;
  content: string;
  scope: "user" | "client" | "agency";
  source?: "chat" | "explicit" | "inferred" | "action";
  importance?: number;
  pinned?: boolean;
  clientId?: string | null;
}

export interface MemoryEntry {
  _id: string;
  content: string;
  scope: "user" | "client" | "agency";
  source: "chat" | "explicit" | "inferred" | "action";
  importance: number;
  confidence: number;
  pinned: boolean;
  status: "active" | "archived" | "deleted";
  clientId?: string | null;
  userId?: string | null;
  useCount: number;
  lastUsedAt?: string | null;
  conflictWith?: string | null;
  createdAt?: string;
  updatedAt?: string;
}

export interface MemoryListResponse {
  items: MemoryEntry[];
  total: number;
  page: number;
  pageSize: number;
  conflicts?: { memoryA: MemoryEntry; memoryB: MemoryEntry }[];
}

export interface BrainKnowledgeEntry {
  _id: string;
  question: string;
  answer?: string;
  answerPreview?: string;
  kind: string;
  kindLabel?: string;
  taskType?: string;
  clientId?: string | null;
  clientName?: string;
  sourceProvider?: string;
  sourceModel?: string;
  sourceMode?: string;
  quality: string;
  qualityLabel?: string;
  status: string;
  confidence?: number;
  reuseCount?: number;
  rating?: number;
  pinned?: boolean;
  verified?: boolean;
  excludeFromAuto?: boolean;
  needsReview?: boolean;
  stale?: boolean;
  freshUntil?: string | null;
  sources?: { type?: string; title?: string; url?: string }[];
  tags?: string[];
  lastUsedAt?: string | null;
  createdAt?: string;
  updatedAt?: string;
  editHistory?: { previousAnswer?: string; editedAt?: string; note?: string }[];
  reuses?: { interactionId: string; feature: string; prompt: string; route: string; createdAt?: string }[];
}

export interface BrainSettings {
  confidenceThreshold: number;
  autoAnswerFeatures: string[];
  brainEnabled: boolean;
}

export interface BrainDocument {
  id: string;
  _id?: string;
  filename: string;
  mimeType?: string;
  fileSize?: number;
  sourceType: string;
  scope: "global" | "client";
  clientId?: string | null;
  chunkCount: number;
  documentDate?: string | null;
  status: string;
  excludeFromRag?: boolean;
  ingestedAt?: string | null;
  reindexedAt?: string | null;
}

export interface BrainConflictPair {
  score: number;
  entryA: BrainKnowledgeEntry;
  entryB: BrainKnowledgeEntry;
}

export type UserAction = "accepted" | "edited" | "rejected" | "discarded" | "variant_chosen" | "none";

export interface BrainAcceptanceRate {
  feature: string;
  provider: string;
  model: string;
  accepted: number;
  rejected: number;
  edited: number;
  total: number;
  acceptanceRate: number;
}

export interface BrainAnalyticsSummary {
  knowledgeEntries: number;
  brainPct: number;
  escalatedPct: number;
  brainAnswered: number;
  externalEscalated: number;
  externalCallsSaved: number;
  externalCalls: number;
  estimatedSavingsInr: number;
  avgAcceptanceRate: number;
  totalInteractions: number;
  feedbackCount: number;
}

export interface BrainAnalyticsTrendPoint {
  date: string;
  knowledgeEntries: number;
  brainPct: number;
  brainAnswered: number;
  externalEscalated: number;
  externalCallsSaved: number;
  totalInteractions: number;
  estimatedSavingsInr: number;
}

export interface BrainAnalyticsLatencyRow {
  source: string;
  route: string;
  avgLatencyMs: number;
  count: number;
}

export interface BrainAnalyticsGap {
  feature: string;
  escalations: number;
  escalationPct: number;
}

export interface BrainAnalyticsClientRow {
  clientId: string | null;
  clientName: string;
  interactions: number;
  brainPct: number;
  knowledgeEntries: number;
  estimatedSavingsInr: number;
}

export interface BrainAnalyticsResponse {
  range: RangeKey;
  dateFrom: string;
  dateTo: string;
  clientId: string | null;
  summary: BrainAnalyticsSummary;
  trend: BrainAnalyticsTrendPoint[];
  acceptanceByFeature: BrainAcceptanceRate[];
  acceptanceByModel: BrainAcceptanceRate[];
  latencyBySource: BrainAnalyticsLatencyRow[];
  knowledgeGaps: BrainAnalyticsGap[];
  byClient: BrainAnalyticsClientRow[];
}

export interface AICompareResult {
  provider: string;
  model?: string;
  providerLabel?: string;
  output: string;
  latencyMs?: number;
  ok: boolean;
  error?: string | null;
  imageBase64?: string;
  mimeType?: string;
}

export interface AIProviderStatus {
  provider: string;
  type: string;
  status: string;
}

export interface AIUsageSummary {
  month: string;
  totalCalls: number;
  claudeTokens: number;
  freeTokens: number;
  estimatedSavingsInr: number;
  byProvider: { provider: string; calls: number; tokens: number }[];
  byFeature: { feature: string; calls: number; tokens: number }[];
  budgetUsedPct: number;
  monthlyClaudeTokenBudget: number;
}

export interface AIFeatureModeEntry {
  key: string;
  label: string;
  category: string;
  defaultMode: CascadeMode;
  assignedMode: CascadeMode;
  modeLabel: string;
  endpoint: string;
  description: string;
  recommendedLabel?: string;
  recommendedReason?: string;
  assignedProvider?: string;
}

export interface CascadeTrace extends AITrace {
  feature: string;
  mode: CascadeMode;
}

export interface AIDemoResult {
  output: string;
  trace: CascadeTrace;
  contextUsed?: ContextUsedSummary | null;
  safetyNote: string;
}

export interface GrowthOpportunity {
  _id: string;
  clientId: string;
  weekOf: string;
  kind: string;
  title: string;
  reasoning: string;
  recommendation: string;
  priority: number;
  status: "open" | "drafted" | "dismissed";
  signals: string[];
  proposalId?: string | null;
  scanId?: string;
  createdAt?: string;
}

export interface AuditLogEntry {
  _id: string;
  userId: string;
  userName?: string;
  action: string;
  resource: string;
  resourceId: string;
  clientId?: string;
  at: string;
}

export interface PlanLimits {
  maxClients: number;
  maxWorkflows: number;
  maxFunnels: number;
  maxAiCallsMonthly: number;
  maxTeamMembers: number;
}

export interface Subscription {
  teamId: string;
  plan: string;
  status: string;
  currentPeriodStart: string;
  currentPeriodEnd: string;
  limits: PlanLimits;
  amountInr: number;
  currency: string;
}

export interface ClientUsageRow {
  clientId: string;
  clientName: string;
  workflows: number;
  funnels: number;
  aiCallsMonth: number;
  integrationsConnected: number;
  limits?: {
    maxWorkflows: number;
    maxFunnels: number;
    maxAiCallsMonthly: number;
  };
  overLimit?: {
    workflows: boolean;
    funnels: boolean;
    ai: boolean;
  };
}

export interface BillingUsage {
  teamUsage: {
    clients: number;
    workflows: number;
    funnels: number;
    aiCallsMonth: number;
  };
  limits: PlanLimits;
  clients: ClientUsageRow[];
}
