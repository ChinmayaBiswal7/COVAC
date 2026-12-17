"""Pydantic schemas for API requests, responses, and structured AI state."""

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


InsuranceCategory = Literal["health", "life", "term", "vehicle", "travel"]
DataClassification = Literal["verified", "kaggle_reference", "synthetic_demo"]
RecommendationTier = Literal["Best Match", "Budget Friendly", "Higher Coverage"]


class UserRequirements(BaseModel):
    """Structured user insurance requirements extracted across conversation turns."""

    category: InsuranceCategory | None = None
    age: int | None = None
    member_ages: list[int] = Field(default_factory=list)
    family_members: int | None = None
    covered_relationships: list[str] = Field(default_factory=list)
    location: str | None = None
    annual_income: float | None = None
    budget_annual: float | None = None
    desired_coverage: float | None = None
    policy_duration: str | None = None
    existing_insurance: str | None = None
    existing_coverage_amount: float | None = None
    existing_coverage_type: str | None = None
    existing_coverage_source: str | None = None
    claim_situation: str | None = None
    active_tool: str | None = None
    last_explained_term: str | None = None
    document_ids: list[str] = Field(default_factory=list)
    dependents: int | None = None
    vehicle_type: str | None = None
    vehicle_age: int | None = None
    travel_destination: str | None = None
    travel_duration_days: int | None = None
    pre_existing_conditions: str | None = None
    preferences: list[str] = Field(default_factory=list)
    preferred_region: str = "GLOBAL"
    preferred_currency: str = "INR"


class InsurancePlanSchema(BaseModel):
    plan_id: str
    provider: str
    plan_name: str
    category: str
    premium: float | None = None
    coverage: float | None = None
    currency: str = "INR"
    policy_duration: str = "1 year"
    benefits: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    deductible: float | None = None
    waiting_period: str = "Not specified in dataset"
    source: str
    is_demo: bool = True
    data_classification: DataClassification = "synthetic_demo"
    age_min: int | None = None
    age_max: int | None = None
    family_supported: bool = False
    region: str = "India"
    metadata: dict[str, Any] = Field(default_factory=dict)


class RecommendedPlanCard(InsurancePlanSchema):
    tier: RecommendationTier
    match_score: float
    match_explanation: str
    tradeoffs: str = ""
    feedback_score: int = 0
    score_breakdown: dict[str, float] = Field(default_factory=dict)
    what_matches: list[str] = Field(default_factory=list)
    what_does_not_match: list[str] = Field(default_factory=list)
    missing_info: list[str] = Field(default_factory=list)


class MessageSchema(BaseModel):
    id: str
    conversation_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    recommendations: list[RecommendedPlanCard] | None = None
    follow_ups: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ConversationSummarySchema(BaseModel):
    id: str
    title: str
    active_category: str | None = None
    requirements: UserRequirements = Field(default_factory=UserRequirements)
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ConversationDetailSchema(ConversationSummarySchema):
    messages: list[MessageSchema] = Field(default_factory=list)


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(..., min_length=1, max_length=4000)
    document_id: str | None = None
    document_ids: list[str] = Field(default_factory=list)
    tool: str | None = None
    regenerate: bool = False


class UpdateRequirementsRequest(BaseModel):
    requirements: UserRequirements


class ComparePlansRequest(BaseModel):
    plan_ids: list[str] = Field(..., min_length=1, max_length=6)


class ComparisonDifferenceRow(BaseModel):
    attribute: str
    values: dict[str, str]
    highlight: str = ""


class ComparisonResultSchema(BaseModel):
    plans: list[InsurancePlanSchema]
    differences: list[ComparisonDifferenceRow]
    ai_explanation: str
    data_disclosure: str


class SaveComparisonRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    plan_ids: list[str] = Field(..., min_length=2, max_length=6)
    notes: str = ""
    ai_summary: str = ""


class SavedComparisonSchema(BaseModel):
    id: str
    title: str
    plans: list[InsurancePlanSchema]
    notes: str
    ai_summary: str
    created_at: datetime


class SavePlanRequest(BaseModel):
    plan_id: str
    notes: str = ""


class SavedPlanSchema(BaseModel):
    id: str
    plan: InsurancePlanSchema
    notes: str
    saved_at: datetime


class FeedbackRequest(BaseModel):
    conversation_id: str | None = None
    message_id: str | None = None
    plan_id: str | None = None
    rating: Literal[1, -1]
    comment: str = ""


class PolicyDocumentSchema(BaseModel):
    id: str
    conversation_id: str | None = None
    filename: str
    page_count: int
    summary: dict[str, Any]
    uploaded_at: datetime


class DatasetStatusSchema(BaseModel):
    dataset_key: str
    dataset_name: str
    source_url: str
    classification: str
    status: str
    records_loaded: int
    notes: str
    ingested_at: datetime


class LLMSettingsSchema(BaseModel):
    active_provider: str
    configured_provider: str
    active_model: str
    has_gemini_key: bool
    has_groq_key: bool
    has_openai_key: bool


class UpdateLLMSettingsRequest(BaseModel):
    provider: Literal["auto", "gemini", "groq", "openai", "local"] | None = None
    gemini_api_key: str | None = None
    groq_api_key: str | None = None
    openai_api_key: str | None = None
    model: str | None = None


# ---------------- NEW POLICY TOOLS SCHEMAS ----------------


class FamilyProfileSchema(BaseModel):
    user_age: int | None = None
    spouse_age: int | None = None
    parent_ages: list[int] = Field(default_factory=list)
    children_count: int = 0
    dependents_count: int = 0
    annual_income: float | None = None
    city: str = ""
    has_vehicle: bool = False
    notes: str = ""


class HealthCheckRequest(BaseModel):
    profile: FamilyProfileSchema
    document_ids: list[str] = Field(default_factory=list)


class ExtractedPolicyOverview(BaseModel):
    document_id: str
    filename: str
    page_count: int
    detected_category: str
    covered_members: list[str]
    sum_insured_text: str
    premium_text: str
    deductible_text: str
    waiting_period_text: str
    exclusions_snippets: list[str]
    evidence_citations: list[str]


class HealthCheckFinding(BaseModel):
    title: str
    severity: Literal["info", "attention", "gap", "overlap"]
    reason: str
    evidence: str = ""


class HealthCheckResponse(BaseModel):
    sufficient_data: bool
    uncertainty_note: str = ""
    protection_overview: list[ExtractedPolicyOverview]
    family_breakdown: list[dict[str, Any]]
    potential_gaps: list[HealthCheckFinding]
    overlapping_benefits: list[HealthCheckFinding]
    exclusions_and_limitations: list[str]
    suggested_next_steps: list[str]
    disclaimer: str


class PolicyDiffRequest(BaseModel):
    document_a_id: str
    document_b_id: str


class PolicyDiffRow(BaseModel):
    dimension: str
    policy_a_value: str
    policy_a_ref: str
    policy_b_value: str
    policy_b_ref: str
    assessment: str
    plain_explanation: str


class PolicyDiffResponse(BaseModel):
    policy_a_name: str
    policy_b_name: str
    rows: list[PolicyDiffRow]
    only_in_a: list[str]
    only_in_b: list[str]
    favorable_vs_restrictive: list[str]
    attention_clauses: list[str]
    disclaimer: str


class WhatIfSimulateRequest(BaseModel):
    category: InsuranceCategory = "health"
    budget_amount: float = 20000.0
    budget_period: Literal["monthly", "annual"] = "annual"
    desired_coverage: float = 1000000.0
    policy_duration: str = "1 year"
    coverage_scope: Literal["individual", "family"] = "family"
    age: int | None = 28


class WhatIfSimulateResponse(BaseModel):
    annual_budget_inr: float
    monthly_budget_inr: float
    desired_coverage: float
    policy_duration: str
    coverage_scope: str
    recommendations: list[RecommendedPlanCard]
    matching_plans: list[InsurancePlanSchema]
    comparison: ComparisonResultSchema | None = None
    illustrative_impact_notes: list[str]
    data_boundary_note: str


class ClaimAssistRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    document_ids: list[str] = Field(default_factory=list)


class ClaimAssistResponse(BaseModel):
    answer: str
    extracted_policy_clauses: list[str]
    required_documents_checklist: list[dict[str, str]]
    claim_steps: list[str]
    uncertainty_or_limits: str
    disclaimer: str


class RedFlagRequest(BaseModel):
    document_id: str


class RedFlagItem(BaseModel):
    category: str
    attention_level: Literal["informational", "pay_attention", "restrictive"]
    page_reference: str
    original_wording: str
    simple_explanation: str
    why_it_matters: str
    questions_for_insurer: list[str]


class RedFlagResponse(BaseModel):
    document_id: str
    filename: str
    page_count: int
    summary_note: str
    flags: list[RedFlagItem]
    disclaimer: str


# ---------------- PERSONAL PROFILE & MY INSURANCE SCHEMAS ----------------

PortfolioCategory = Literal[
    "health",
    "life",
    "motor",
    "travel",
    "personal_accident",
    "home",
    "other",
]
PolicyStatusType = Literal[
    "active",
    "expiring_soon",
    "expired",
    "pending_verification",
    "renewal_due",
    "lapsed",
    "inactive",
]
VerificationSourceType = Literal[
    "user_added",
    "extracted_from_document",
    "insurer_verified",
]


class UserProfileSchema(BaseModel):
    id: str = "default"
    full_name: str = ""
    avatar_url: str = ""
    date_of_birth: str = ""
    computed_age: int | None = None
    gender: str = ""
    email: str = ""
    email_verified: bool = False
    phone: str = ""
    city: str = ""
    state: str = ""
    country: str = "India"
    preferred_currency: str = "INR"
    occupation: str = ""
    employment_type: str = ""
    annual_income_range: str = ""
    monthly_income_range: str = ""
    existing_liabilities: float | None = None
    liabilities_notes: str = ""
    lifestyle_info: str = ""
    smoking_status: str = ""
    medical_disclosures: str = ""
    pre_existing_conditions: str = ""
    preferred_budget: float | None = None
    insurance_priorities: list[str] = Field(default_factory=list)
    share_with_ai: bool = True
    share_sensitive_with_external_llm: bool = False
    ai_consent_accepted: bool = True
    ai_consent_at: str = ""
    completion_percentage: int = 0
    updated_at: datetime | None = None


class UserPolicyIn(BaseModel):
    policy_name: str = Field(..., min_length=1, max_length=240)
    insurer: str = Field(default="", max_length=180)
    category: PortfolioCategory = "health"
    policy_number: str = ""
    policyholder_name: str = ""
    insured_members: list[str] = Field(default_factory=list)
    coverage_scope: Literal["individual", "family_floater", "group"] = "individual"
    sum_insured: float | None = Field(default=None, ge=0)
    currency: str = "INR"
    premium_amount: float | None = Field(default=None, ge=0)
    payment_frequency: Literal["annual", "monthly", "quarterly", "half_yearly", "single"] = "annual"
    start_date: str = ""
    expiry_date: str = ""
    renewal_date: str = ""
    policy_duration: str = ""
    payment_status: Literal["paid", "pending", "overdue", "unknown"] = "unknown"
    status: PolicyStatusType = "active"
    verification_source: VerificationSourceType = "user_added"
    nominee: str = ""
    document_id: str | None = None
    benefits: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    waiting_periods: str = ""
    deductible: float | None = Field(default=None, ge=0)
    copayment: str = ""
    sub_limits: str = ""
    special_conditions: str = ""
    reminder_enabled: bool = True
    notes: str = ""


class UserPolicySchema(UserPolicyIn):
    id: str
    owner_id: str
    days_until_renewal: int | None = None
    annualized_premium: float | None = None
    created_at: datetime
    updated_at: datetime


class ExtractedPolicyPreviewSchema(BaseModel):
    document_id: str
    filename: str
    detected_document_kind: Literal["policy_document", "quotation", "proposal", "brochure", "other"] = "policy_document"
    confidence_note: str
    suggested_policy: UserPolicyIn


class UserFamilyMemberIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    relationship: Literal["spouse", "father", "mother", "son", "daughter", "other"] = "other"
    date_of_birth: str = ""
    age: int | None = Field(default=None, ge=0, le=120)
    contact_info: str = ""
    is_nominee: bool = False
    notes: str = ""


class UserFamilyMemberSchema(UserFamilyMemberIn):
    id: str
    owner_id: str
    computed_age: int | None = None
    linked_policies: list[dict[str, Any]] = Field(default_factory=list)
    has_identified_health_cover: bool = False
    created_at: datetime


ClaimStatusType = Literal[
    "draft",
    "submitted",
    "under_review",
    "additional_docs_required",
    "approved",
    "partially_approved",
    "rejected",
    "settled",
    "closed",
]


class UserClaimIn(BaseModel):
    policy_id: str | None = None
    policy_name_snapshot: str = ""
    insurer: str = ""
    claim_reference_number: str = ""
    claim_type: Literal["cashless", "reimbursement", "motor", "life", "travel", "other"] = "reimbursement"
    claim_amount: float | None = Field(default=None, ge=0)
    currency: str = "INR"
    submission_date: str = ""
    status: ClaimStatusType = "draft"
    documents_submitted: list[str] = Field(default_factory=list)
    insurer_communication: str = ""
    settlement_amount: float | None = Field(default=None, ge=0)
    rejection_reason: str = ""
    closure_date: str = ""
    notes: str = ""


class UserClaimSchema(UserClaimIn):
    id: str
    owner_id: str
    created_at: datetime
    updated_at: datetime


class PremiumPaymentIn(BaseModel):
    policy_id: str | None = None
    policy_name_snapshot: str = ""
    insurer: str = ""
    category: PortfolioCategory = "health"
    amount: float = Field(..., ge=0)
    currency: str = "INR"
    payment_date: str = ""
    due_date: str = ""
    status: Literal["paid", "due", "upcoming", "overdue"] = "paid"
    is_estimated: bool = False
    receipt_document_id: str | None = None
    notes: str = ""


class PremiumPaymentSchema(PremiumPaymentIn):
    id: str
    owner_id: str
    created_at: datetime


class VaultDocumentSchema(BaseModel):
    id: str
    owner_id: str
    document_id: str
    filename: str
    file_type: str
    category: Literal["policy", "receipt", "claim", "medical", "identity", "other"]
    document_kind: Literal["policy_document", "quotation", "proposal", "brochure", "receipt", "claim_doc", "other"]
    policy_id: str | None = None
    policy_name: str | None = None
    processing_status: str
    extraction_status: str
    notes: str = ""
    summary: dict[str, Any] = Field(default_factory=dict)
    uploaded_at: datetime


class UpdateVaultDocumentRequest(BaseModel):
    filename: str | None = Field(default=None, min_length=1, max_length=240)
    category: Literal["policy", "receipt", "claim", "medical", "identity", "other"] | None = None
    document_kind: Literal["policy_document", "quotation", "proposal", "brochure", "receipt", "claim_doc", "other"] | None = None
    policy_id: str | None = None
    notes: str | None = None


class UserPreferenceSchema(BaseModel):
    id: str = "default"
    preferred_categories: list[str] = Field(default_factory=list)
    preferred_budget_annual: float | None = Field(default=None, ge=0)
    preferred_coverage_range: str = ""
    preferred_payment_frequency: Literal["annual", "monthly", "quarterly", "half_yearly"] = "annual"
    preferred_language: str = "en"
    risk_preference: Literal["conservative", "balanced", "comprehensive"] = "balanced"
    preferred_insurer: str = ""
    notify_renewals: bool = True
    notify_premium_due: bool = True
    notify_insights: bool = True
    updated_at: datetime | None = None


class ProtectionInsightItem(BaseModel):
    id: str
    title: str
    classification: Literal["confirmed", "potential_risk", "missing_info", "ai_estimate"]
    what_identified: str
    why_it_matters: str
    related_policy: str = ""
    supporting_source: str = ""
    recommended_action: str
    chat_prompt: str


class ProfileOverviewResponse(BaseModel):
    profile: UserProfileSchema
    metrics: dict[str, Any]
    category_summary: list[dict[str, Any]]
    family_overview: dict[str, Any]
    upcoming_renewals: list[dict[str, Any]]
    insights: list[ProtectionInsightItem]
    preferences: UserPreferenceSchema
    storage_note: str
