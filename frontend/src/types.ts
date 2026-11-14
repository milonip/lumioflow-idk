// Hand-written mirrors of the backend Pydantic models (backend/models/*).
// Nothing infers across the Python boundary — when you change a model, change it here too.

export type Stage =
  | "exploring_idea"
  | "building_startup"
  | "running_business"
  | "exploring_entrepreneurship";

export interface User {
  id: string;
  email: string;
  name: string;
  onboarding_completed: boolean;
  created_at: string;
  is_admin: boolean;
  active_project_id: string | null;
}

export interface AuthOut {
  user: User;
}

export interface MessageOut {
  message: string;
}

// ------------------------------------------------------------- projects --
export interface Project {
  id: string;
  name: string;
  description: string;
  stage: Stage;
  status: string;
  owner_id: string;
  created_at: string;
  updated_at: string;
}

export interface OnboardingAnswer {
  question: string;
  answer: string;
}

export interface OnboardingCompleteIn {
  stage: Stage;
  project_name: string;
  answers: OnboardingAnswer[];
  project_id?: string;
}

export interface OnboardingOut {
  id: string;
  project_id: string;
  stage: Stage;
  answers: OnboardingAnswer[];
  created_at: string;
  updated_at: string;
}

// ------------------------------------------------------- tasks and goals --
export type Priority = "low" | "medium" | "high";
export type Horizon = "daily" | "monthly" | "quarterly";

export interface Task {
  id: string;
  project_id: string;
  title: string;
  notes: string;
  priority: Priority;
  due_date: string | null;
  completed: boolean;
  module: string;
  created_at: string;
  updated_at: string;
}

export interface Goal {
  id: string;
  project_id: string;
  horizon: Horizon;
  title: string;
  target_date: string | null;
  status: "active" | "done";
  created_at: string;
  updated_at: string;
}

// ---------------------------------------------------------------- brain --
export interface BrainDoc {
  id: string;
  project_id: string;
  title: string;
  category: string;
  content: string;
  tags: string[];
  source: string;
  created_at: string;
  updated_at: string;
}

export interface BrainSummary {
  total: number;
  by_category: Record<string, number>;
  recent: BrainDoc[];
}

// ------------------------------------------------------------------- ai --
export interface AiStatus {
  provider: string;
  mode: "connected" | "configured_unverified" | "not_configured" | "error" | "demo";
  base_url: string | null;
  models: { chat: string | null; analysis: string | null; embeddings: string | null };
  setup_instructions: string;
  last_test_at: string | null;
  last_test_results: Record<string, { ok: boolean; model?: string | null; error?: string; latency_ms?: number }> | null;
}

export interface Conversation {
  id: string;
  project_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  provider: string;
  created_at: string;
}

export interface ChatResult {
  conversation: Conversation;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
}

// -------------------------------------------------------------- discover --
export interface DiscoverProblem {
  problem: string;
  verify_by: string;
}

export interface DiscoverOpportunity {
  opportunity: string;
  why: string;
}

export interface DiscoverPersona {
  persona: string;
  profile: string;
  where_to_find: string;
}

export interface DiscoverContent {
  market_overview: string;
  customer_problems: DiscoverProblem[];
  opportunities: DiscoverOpportunity[];
  target_customers: DiscoverPersona[];
  competitor_landscape: { note: string; research_targets: string[]; compare_on: string[] };
  business_models: { model: string; consider: string }[];
  risks_and_limitations: string[];
  open_questions: string[];
  ai_assisted: boolean;
}

export interface DiscoverReport {
  id: string;
  project_id: string;
  topic: string;
  provider: string;
  ai_assisted: boolean;
  created_at: string;
  content: DiscoverContent;
}

// -------------------------------------------------------------- validate --
export interface ValidationContent {
  core_hypothesis: string;
  customer_problem: string;
  proposed_solution: string;
  evidence_available: string[];
  unverified_assumptions: { assumption: string; risk_if_wrong: string; test: string }[];
  risks: string[];
  suggested_experiments: { name: string; method: string; success_criteria: string }[];
  validation_checklist: string[];
  ai_assisted: boolean;
}

export interface ValidationReport {
  id: string;
  project_id: string;
  topic: string;
  provider: string;
  ai_assisted: boolean;
  created_at: string;
  content: ValidationContent;
}

export type ExperimentStatus = "planned" | "running" | "validated" | "invalidated";

export interface Experiment {
  id: string;
  project_id: string;
  title: string;
  hypothesis: string;
  method: string;
  success_criteria: string;
  result: string;
  status: ExperimentStatus;
  created_at: string;
  updated_at: string;
}

// -------------------------------------------------------------- strategy --
export interface StrategyCanvas {
  key_partners: string;
  key_activities: string;
  key_resources: string;
  value_proposition: string;
  customer_relationships: string;
  channels: string;
  customer_segments: string;
  cost_structure: string;
  revenue_streams: string;
  [key: string]: string;
}

export interface StrategyContent {
  summary: string;
  canvas: StrategyCanvas;
  revenue_models: { model: string; when: string; watch_out: string }[];
  pricing_strategy: { principles: string[]; next_step: string };
  go_to_market: { phase: string; play: string }[];
  positioning: Record<string, string>;
  acquisition_channels: { channel: string; best_for: string; effort: string }[];
  roadmap: { now: string[]; next: string[]; later: string[] };
  swot: { strengths: string[]; weaknesses: string[]; opportunities: string[]; threats: string[] };
  ai_assisted: boolean;
}

export interface StrategyDoc {
  id: string;
  project_id: string;
  title: string;
  focus: string;
  provider: string;
  ai_assisted: boolean;
  content: StrategyContent;
  created_at: string;
  updated_at: string;
}

// ------------------------------------------------------------ financials --
export type Currency = "INR" | "USD" | "EUR" | "GBP";

export interface LineItem {
  id: string;
  name: string;
  amount: number;
  month: number;
}

export interface RevenueConfig {
  model: "subscription" | "one_time" | "hybrid";
  price: number;
  active_customers: number;
  new_customers_per_month: number;
  churn_pct: number;
  one_time_units: number;
  one_time_price: number;
}

export interface FinancialAssumptions {
  currency: Currency;
  horizon_months: number;
  starting_cash: number;
  cac: number;
  variable_cost_per_customer: number;
  scenario: "pessimistic" | "base" | "optimistic";
  startup_costs: LineItem[];
  monthly_expenses: LineItem[];
  revenue: RevenueConfig;
  project_id: string;
  updated_at: string;
}

export interface ProjectionMonth {
  month: number;
  label: string;
  customers: number;
  revenue: number;
  expenses: number;
  profit: number;
  cumulative_cash: number;
}

export interface Projections {
  scenario: string;
  currency: string;
  horizon_months: number;
  months: ProjectionMonth[];
  totals: Record<string, number>;
  breakeven: { profit_month: number | null; cash_month: number | null };
  unit_economics: Record<string, number | string | null>;
  insights: string[];
  planned_spend_total: number;
}

// ---------------------------------------------------------------- brand --
export interface BrandData {
  name_candidates?: { name: string; rationale: string }[];
  positioning?: string;
  personality?: string[];
  voice?: { we_sound_like?: string[]; we_never?: string[] };
  mission?: string;
  vision?: string;
  tagline_options?: string[];
  messaging?: { pillar: string; message: string }[];
  target_audience?: string;
  [key: string]: unknown;
}

export interface BrandProfile {
  id: string;
  project_id: string;
  data: BrandData;
  provider: string;
  updated_at: string;
}

export interface ProductDoc {
  id: string;
  project_id: string;
  doc_type: string;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
}

// --------------------------------------------------------------- launch --
export interface LaunchChecklistItem {
  id: string;
  label: string;
  group: string;
  done?: boolean;
}

export interface LaunchContent {
  strategy: string;
  phases: { phase: string; window: string; items: string[] }[];
  checklist: LaunchChecklistItem[];
  marketing_channels: { channel: string; tactic: string }[];
  social_content_ideas: string[];
  email_campaigns: { campaign: string; angle: string }[];
  landing_copy: { headline: string; subhead: string; cta: string; sections: string[] };
  acquisition_plan: { step: string; detail: string }[];
  ai_assisted: boolean;
}

export interface LaunchPlan {
  id: string;
  project_id: string;
  goal: string;
  window_weeks: number;
  provider: string;
  ai_assisted: boolean;
  content: LaunchContent;
  created_at: string;
  updated_at: string;
}

// ------------------------------------------------------------- dashboard --
export interface DashboardSummary {
  project: Project;
  tasks: { total: number; open: number; overdue: number; completed: number };
  goals: { total: number; done: number };
  brain_docs: number;
  modules: Record<string, boolean>;
  progress: number;
  milestones: { label: string; done: boolean }[];
  recent_activity: { kind: string; title: string; at: string }[];
}

export const STAGE_LABELS: Record<Stage, string> = {
  exploring_idea: "Exploring an idea",
  building_startup: "Building a startup",
  running_business: "Running a business",
  exploring_entrepreneurship: "Exploring entrepreneurship",
};

// --------------------------------------------------------------- billing --
export interface Plan {
  id: string;
  name: string;
  price_inr: number;
  billing: "monthly" | "one_time";
  kind: "recurring" | "one_time";
  description: string;
  access_days: number | null;
  features: string[];
  purchasable: boolean;
}

export interface PaymentRecord {
  id: string;
  plan_id: string;
  amount_inr: number;
  kind: string;
  status: string;
  razorpay_payment_id: string | null;
  total_paise: number | null;
  created_at: string;
}

export type SubscriptionStatus = "trialing" | "active" | "expired" | "payment_pending" | "cancelled" | "suspended";

export interface BillingStatus {
  plan_id: string;
  subscription_status: SubscriptionStatus;
  trial_start_date: string;
  trial_end_date: string;
  subscription_start_date: string | null;
  subscription_end_date: string | null;
  cancel_at_period_end: boolean;
  payment_status: string | null;
  has_access: boolean;
  days_left: number | null;
  payments_configured: boolean;
  razorpay_key_id: string | null;
  payments: PaymentRecord[];
  plan_name: string | null;
  renewal: "auto_renew" | "cancelled" | "manual" | "none";
  next_billing_date: string | null;
  next_payment_paise: number | null;
  access_until: string | null;
  trial_cancelled: boolean;
  billing_profile: BillingProfile | null;
  gst_note: string;
}

export interface BillingProfile {
  name: string;
  company_name: string;
  address: string;
  city: string;
  pin: string;
  state_code: string;
  gstin: string;
}

export interface InvoiceRecord {
  id: string;
  number: string;
  type: "invoice" | "receipt" | "credit_note";
  mode: "test" | "live";
  issued_at: string;
  plan_id: string;
  description: string;
  taxable_paise: number;
  cgst_paise: number;
  sgst_paise: number;
  igst_paise: number;
  total_paise: number;
  razorpay_payment_id: string;
  original_invoice: string | null;
}

export interface TaxConfig {
  supplier_legal_name: string;
  supplier_trade_name: string;
  supplier_address: string;
  supplier_state_code: string;
  supplier_gstin: string;
  supplier_email: string;
  sac_code: string;
  gst_rate: number | null;
  prices_exclusive_of_gst: boolean;
  verified: boolean;
  verified_by: string;
  verified_at: string | null;
}

export interface CheckoutOut {
  key_id: string;
  plan_id: string;
  amount_paise: number;
  taxable_paise: number;
  gst_paise: number;
  order_id: string | null;
  subscription_id: string | null;
  name: string;
  email: string;
}

export interface BrainSearchOut {
  method: "semantic" | "keyword";
  results: BrainDoc[];
}

// ---- Notifications + Monday Founder Digest (mirror backend/models/digest.py) ----
export interface NotificationPrefs {
  weekly_digest: boolean;
  trial_reminders: boolean;
  timezone: string;
}

export interface DigestTask {
  title: string;
  due_date: string | null;
  priority: string;
  overdue: boolean;
}

export interface GoalProgress {
  horizon: string;
  active: number;
  done: number;
}

export interface DigestOut {
  generated_at: string;
  week_key: string;
  project_id: string | null;
  project_name: string | null;
  stage: string | null;
  progress: number;
  outstanding: DigestTask[];
  completed: DigestTask[];
  goals: GoalProgress[];
  milestones: string[];
  upcoming: DigestTask[];
  risks: string[];
  next_actions: string[];
  ai_insight: string | null;
  ai_status: "generated" | "not_configured" | "unavailable";
}

export interface DigestSendOut {
  status: string;
  message: string;
}

// ---- Admin integrations (mirror backend/models/billing.py) ----
export interface IntegrationCheck {
  key: string;
  label: string;
  ok: boolean;
  detail: string;
}

export interface IntegrationsOut {
  checks: IntegrationCheck[];
}

export interface AdminActionOut {
  status: string;
  message: string;
}

// ---- Login activity (mirror backend/models/auth.py) ----
export interface SessionInfo {
  id: string;
  created_at: string;
  last_seen_at: string;
  ip: string;
  user_agent: string;
  current: boolean;
}

export interface SignInInfo {
  at: string;
  ip: string;
  user_agent: string;
  method: string;
}

export interface LoginActivity {
  sessions: SessionInfo[];
  recent_sign_ins: SignInInfo[];
}

// ---- AI usage (mirror backend/models/ai.py) ----
export interface AiUsageRow {
  key: string;
  calls: number;
  tokens: number;
  est_cost_usd: number;
  errors: number;
}

export interface AiUsage {
  days: number;
  by_feature: AiUsageRow[];
  by_model: AiUsageRow[];
  by_user: AiUsageRow[];
  month_tokens: number;
  user_monthly_token_limit: number;
  daily_budget_usd: number;
  today_cost_usd: number;
}
