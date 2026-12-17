export type InsuranceCategory = 'health' | 'life' | 'term' | 'vehicle' | 'travel';
export type DataClassification = 'verified' | 'kaggle_reference' | 'synthetic_demo';
export type RecommendationTier = 'Best Match' | 'Budget Friendly' | 'Higher Coverage';
export type ActiveView = 'chat' | 'profile' | 'explore' | 'compare' | 'saved' | 'model';
export type ChatToolId =
  | 'health_check'
  | 'policy_compare'
  | 'policy_analyzer'
  | 'claim_assistant'
  | 'red_flag_scanner'
  | 'what_if_simulator'
  | 'financial_compare'
  | 'value_calculator'
  | 'verified_discovery'
  | 'renewal_grievance'
  | 'family_risk'
  | 'purchase_guide';

export interface RichBlock {
  type:
    | 'upload_prompt'
    | 'health_report'
    | 'policy_diff'
    | 'policy_overview'
    | 'claim_guide'
    | 'red_flags'
    | 'what_if_simulator'
    | 'financial_term'
    | 'financial_terms'
    | 'financial_comparison'
    | 'value_created'
    | 'verified_discovery'
    | 'family_intelligence'
    | 'risk_analysis'
    | 'purchase_guide'
    | 'post_purchase_vault'
    | 'renewal_intelligence'
    | 'grievance_assistant'
    | 'financial_scenario'
    | 'profile_portfolio';
  tool?: string;
  label?: string;
  multiple?: boolean;
  data?: unknown;
}

export interface UserRequirements {
  category: InsuranceCategory | null;
  age: number | null;
  member_ages: number[];
  family_members: number | null;
  covered_relationships: string[];
  location: string | null;
  annual_income: number | null;
  budget_annual: number | null;
  desired_coverage: number | null;
  policy_duration: string | null;
  existing_insurance: string | null;
  existing_coverage_amount?: number | null;
  existing_coverage_type?: string | null;
  existing_coverage_source?: string | null;
  claim_situation?: string | null;
  active_tool?: string | null;
  document_ids?: string[];
  dependents: number | null;
  vehicle_type: string | null;
  vehicle_age: number | null;
  travel_destination: string | null;
  travel_duration_days: number | null;
  pre_existing_conditions: string | null;
  preferences: string[];
  preferred_region?: string;
  preferred_currency?: string;
}

export interface InsurancePlan {
  plan_id: string;
  provider: string;
  plan_name: string;
  category: string;
  premium: number | null;
  coverage: number | null;
  currency: string;
  policy_duration: string;
  benefits: string[];
  exclusions: string[];
  deductible: number | null;
  waiting_period: string;
  source: string;
  is_demo: boolean;
  data_classification: DataClassification;
  age_min: number | null;
  age_max: number | null;
  family_supported: boolean;
  region: string;
  metadata: Record<string, unknown>;
}

export interface RecommendedPlanCard extends InsurancePlan {
  tier: RecommendationTier;
  match_score: number;
  match_explanation: string;
  tradeoffs: string;
  feedback_score: number;
  score_breakdown?: Record<string, number>;
  what_matches?: string[];
  what_does_not_match?: string[];
  missing_info?: string[];
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  recommendations?: RecommendedPlanCard[] | null;
  follow_ups: string[];
  metadata: Record<string, unknown>;
  created_at: string;
  isStreaming?: boolean;
}

export interface ConversationSummary {
  id: string;
  title: string;
  active_category: string | null;
  requirements: UserRequirements;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[];
}

export interface ComparisonDifferenceRow {
  attribute: string;
  values: Record<string, string>;
  highlight: string;
}

export interface ComparisonResult {
  plans: InsurancePlan[];
  differences: ComparisonDifferenceRow[];
  ai_explanation: string;
  data_disclosure: string;
}

export interface SavedPlan {
  id: string;
  plan: InsurancePlan;
  notes: string;
  saved_at: string;
}

export interface SavedComparison {
  id: string;
  title: string;
  plans: InsurancePlan[];
  notes: string;
  ai_summary: string;
  created_at: string;
}

export interface PolicyDocument {
  id: string;
  conversation_id: string | null;
  filename: string;
  page_count: number;
  summary: {
    coverage_mentions?: string[];
    exclusions_mentions?: string[];
    waiting_period_mentions?: string[];
    deductible_copay_mentions?: string[];
    note?: string;
  };
  uploaded_at: string;
}

export interface DatasetStatus {
  dataset_key: string;
  dataset_name: string;
  source_url: string;
  classification: string;
  status: string;
  records_loaded: number;
  notes: string;
  ingested_at: string;
}

export interface MedicalCostInsights {
  available: boolean;
  dataset?: string;
  total_records: number;
  avg_charges_smoker_usd?: number;
  avg_charges_nonsmoker_usd?: number;
  avg_charges_age_under_30_usd?: number;
  avg_charges_age_50_plus_usd?: number;
}

export interface LLMSettings {
  active_provider: string;
  configured_provider: string;
  active_model: string;
  has_gemini_key: boolean;
  has_groq_key: boolean;
  has_openai_key: boolean;
}

// ---------------- NEW POLICY TOOLS TYPES ----------------

export interface FamilyProfile {
  user_age: number | null;
  spouse_age: number | null;
  parent_ages: number[];
  children_count: number;
  dependents_count: number;
  annual_income: number | null;
  city: string;
  has_vehicle: boolean;
  notes: string;
}

export interface ExtractedPolicyOverview {
  document_id: string;
  filename: string;
  page_count: number;
  detected_category: string;
  covered_members: string[];
  sum_insured_text: string;
  premium_text: string;
  deductible_text: string;
  waiting_period_text: string;
  exclusions_snippets: string[];
  evidence_citations: string[];
}

export interface HealthCheckFinding {
  title: string;
  severity: 'info' | 'attention' | 'gap' | 'overlap';
  reason: string;
  evidence: string;
}

export interface HealthCheckResponse {
  sufficient_data: boolean;
  uncertainty_note: string;
  protection_overview: ExtractedPolicyOverview[];
  family_breakdown: { member: string; age: number | null; status: string }[];
  potential_gaps: HealthCheckFinding[];
  overlapping_benefits: HealthCheckFinding[];
  exclusions_and_limitations: string[];
  suggested_next_steps: string[];
  disclaimer: string;
}

export interface PolicyDiffRow {
  dimension: string;
  policy_a_value: string;
  policy_a_ref: string;
  policy_b_value: string;
  policy_b_ref: string;
  assessment: string;
  plain_explanation: string;
}

export interface PolicyDiffResponse {
  policy_a_name: string;
  policy_b_name: string;
  rows: PolicyDiffRow[];
  only_in_a: string[];
  only_in_b: string[];
  favorable_vs_restrictive: string[];
  attention_clauses: string[];
  disclaimer: string;
}

export interface WhatIfSimulateResponse {
  annual_budget_inr: number;
  monthly_budget_inr: number;
  desired_coverage: number;
  policy_duration: string;
  coverage_scope: string;
  recommendations: RecommendedPlanCard[];
  matching_plans: InsurancePlan[];
  comparison: ComparisonResult | null;
  illustrative_impact_notes: string[];
  data_boundary_note: string;
}

export interface ClaimAssistResponse {
  answer: string;
  extracted_policy_clauses: string[];
  required_documents_checklist: { item: string; source: string }[];
  claim_steps: string[];
  uncertainty_or_limits: string;
  disclaimer: string;
}

export interface RedFlagItem {
  category: string;
  attention_level: 'informational' | 'pay_attention' | 'restrictive';
  page_reference: string;
  original_wording: string;
  simple_explanation: string;
  why_it_matters: string;
  questions_for_insurer: string[];
}

export interface RedFlagResponse {
  document_id: string;
  filename: string;
  page_count: number;
  summary_note: string;
  flags: RedFlagItem[];
  disclaimer: string;
}

export interface FinancialTermCard {
  slug: string;
  term: string;
  full_form: string;
  domain: string;
  difficulty: string;
  simple_definition: string;
  formula: string;
  numerical_example: string;
  common_misconceptions: string[];
  related_terms: string[];
  indian_context: string;
  regulatory_authority: string;
  source_name: string;
  source_url: string;
  jurisdiction: string;
  applicable_period: string;
  last_verified: string;
}

// ---------------- PERSONAL PROFILE & MY INSURANCE ----------------

export type PortfolioCategory =
  | 'health'
  | 'life'
  | 'motor'
  | 'travel'
  | 'personal_accident'
  | 'home'
  | 'other';

export type PolicyStatusType =
  | 'active'
  | 'expiring_soon'
  | 'expired'
  | 'pending_verification'
  | 'renewal_due'
  | 'lapsed'
  | 'inactive';

export type VerificationSourceType =
  | 'user_added'
  | 'extracted_from_document'
  | 'insurer_verified';

export interface UserProfileData {
  id: string;
  full_name: string;
  avatar_url: string;
  date_of_birth: string;
  computed_age: number | null;
  gender: string;
  email: string;
  email_verified: boolean;
  phone: string;
  city: string;
  state: string;
  country: string;
  preferred_currency: string;
  occupation: string;
  employment_type: string;
  annual_income_range: string;
  monthly_income_range: string;
  existing_liabilities: number | null;
  liabilities_notes: string;
  lifestyle_info: string;
  smoking_status: string;
  medical_disclosures: string;
  pre_existing_conditions: string;
  preferred_budget: number | null;
  insurance_priorities: string[];
  share_with_ai: boolean;
  share_sensitive_with_external_llm: boolean;
  completion_percentage: number;
  updated_at?: string;
}

export interface UserPolicyInput {
  policy_name: string;
  insurer: string;
  category: PortfolioCategory;
  policy_number: string;
  policyholder_name: string;
  insured_members: string[];
  coverage_scope: 'individual' | 'family_floater' | 'group';
  sum_insured: number | null;
  currency: string;
  premium_amount: number | null;
  payment_frequency: 'annual' | 'monthly' | 'quarterly' | 'half_yearly' | 'single';
  start_date: string;
  expiry_date: string;
  renewal_date: string;
  policy_duration: string;
  payment_status: 'paid' | 'pending' | 'overdue' | 'unknown';
  status: PolicyStatusType;
  verification_source: VerificationSourceType;
  nominee: string;
  document_id?: string | null;
  benefits: string[];
  exclusions: string[];
  waiting_periods: string;
  deductible: number | null;
  copayment: string;
  sub_limits: string;
  special_conditions: string;
  reminder_enabled: boolean;
  notes: string;
}

export interface UserPolicy extends UserPolicyInput {
  id: string;
  owner_id: string;
  days_until_renewal: number | null;
  annualized_premium: number | null;
  created_at: string;
  updated_at: string;
}

export interface ExtractedPolicyPreview {
  document_id: string;
  filename: string;
  detected_document_kind: 'policy_document' | 'quotation' | 'proposal' | 'brochure' | 'other';
  confidence_note: string;
  suggested_policy: UserPolicyInput;
}

export interface UserFamilyMemberInput {
  name: string;
  relationship: 'spouse' | 'father' | 'mother' | 'son' | 'daughter' | 'other';
  date_of_birth: string;
  age: number | null;
  contact_info: string;
  is_nominee: boolean;
  notes: string;
}

export interface UserFamilyMember extends UserFamilyMemberInput {
  id: string;
  owner_id: string;
  computed_age: number | null;
  linked_policies: {
    policy_id: string;
    policy_name: string;
    insurer: string;
    category: string;
    coverage_scope: string;
    sum_insured: number | null;
    currency: string;
    status: string;
  }[];
  has_identified_health_cover: boolean;
  created_at: string;
}

export type ClaimStatusType =
  | 'draft'
  | 'submitted'
  | 'under_review'
  | 'additional_docs_required'
  | 'approved'
  | 'partially_approved'
  | 'rejected'
  | 'settled'
  | 'closed';

export interface UserClaimInput {
  policy_id?: string | null;
  policy_name_snapshot: string;
  insurer: string;
  claim_reference_number: string;
  claim_type: 'cashless' | 'reimbursement' | 'motor' | 'life' | 'travel' | 'other';
  claim_amount: number | null;
  currency: string;
  submission_date: string;
  status: ClaimStatusType;
  documents_submitted: string[];
  insurer_communication: string;
  settlement_amount: number | null;
  rejection_reason: string;
  closure_date: string;
  notes: string;
}

export interface UserClaim extends UserClaimInput {
  id: string;
  owner_id: string;
  created_at: string;
  updated_at: string;
}

export interface PremiumPaymentInput {
  policy_id?: string | null;
  policy_name_snapshot: string;
  insurer: string;
  category: PortfolioCategory;
  amount: number;
  currency: string;
  payment_date: string;
  due_date: string;
  status: 'paid' | 'due' | 'upcoming' | 'overdue';
  is_estimated: boolean;
  receipt_document_id?: string | null;
  notes: string;
}

export interface PremiumPayment extends PremiumPaymentInput {
  id: string;
  owner_id: string;
  created_at: string;
}

export interface VaultDocument {
  id: string;
  owner_id: string;
  document_id: string;
  filename: string;
  file_type: string;
  category: 'policy' | 'receipt' | 'claim' | 'medical' | 'identity' | 'other';
  document_kind: 'policy_document' | 'quotation' | 'proposal' | 'brochure' | 'receipt' | 'claim_doc' | 'other';
  policy_id: string | null;
  policy_name?: string | null;
  processing_status: string;
  extraction_status: string;
  notes: string;
  summary: Record<string, unknown>;
  uploaded_at: string;
}

export interface UserPreferenceData {
  id: string;
  preferred_categories: string[];
  preferred_budget_annual: number | null;
  preferred_coverage_range: string;
  preferred_payment_frequency: 'annual' | 'monthly' | 'quarterly' | 'half_yearly';
  preferred_language: string;
  risk_preference: 'conservative' | 'balanced' | 'comprehensive';
  preferred_insurer: string;
  notify_renewals: boolean;
  notify_premium_due: boolean;
  notify_insights: boolean;
  updated_at?: string;
}

export interface ProtectionInsight {
  id: string;
  title: string;
  classification: 'confirmed' | 'potential_risk' | 'missing_info' | 'ai_estimate';
  what_identified: string;
  why_it_matters: string;
  related_policy: string;
  supporting_source: string;
  recommended_action: string;
  chat_prompt: string;
}

export interface ProfileOverview {
  profile: UserProfileData;
  metrics: {
    total_policies: number;
    total_active_policies: number;
    health_individual_coverage: number;
    health_floater_coverage: number;
    total_life_coverage: number;
    total_annual_premium: number;
    monthly_equivalent_premium: number;
    confirmed_paid_total: number;
    upcoming_renewals_count: number;
    ongoing_claims_count: number;
    currency: string;
  };
  category_summary: {
    category: PortfolioCategory;
    policy_count: number;
    active_count: number;
    individual_coverage: number;
    floater_coverage: number;
    annual_premium: number;
    currency: string;
  }[];
  family_overview: {
    total_members: number;
    covered_health_count: number;
    uncovered_count: number;
    floater_policies_count: number;
    individual_policies_count: number;
    shared_limit_note: string;
  };
  upcoming_renewals: {
    policy_id: string;
    policy_name: string;
    insurer: string;
    category: string;
    renewal_date: string;
    days_until: number | null;
    countdown_label: string;
    reminder_enabled: boolean;
    premium_amount: number | null;
    currency: string;
  }[];
  insights: ProtectionInsight[];
  preferences: UserPreferenceData;
  storage_note: string;
}
