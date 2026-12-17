"""SQLAlchemy ORM models for COVACH."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(128), default="default", index=True)
    title: Mapped[str] = mapped_column(String(200), default="New Insurance Chat")
    active_category: Mapped[str | None] = mapped_column(String(40), nullable=True)
    requirements_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    messages: Mapped[list["Message"]] = relationship(
        "Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at"
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))  # user | assistant | system
    content: Mapped[str] = mapped_column(Text)
    recommendations_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    follow_ups_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    conversation: Mapped["Conversation"] = relationship("Conversation", back_populates="messages")


class InsurancePlan(Base):
    """Normalized insurance plan catalog (distinguishes synthetic_demo, kaggle_reference, verified)."""

    __tablename__ = "insurance_plans"

    plan_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    provider: Mapped[str] = mapped_column(String(160), index=True)
    plan_name: Mapped[str] = mapped_column(String(240), index=True)
    category: Mapped[str] = mapped_column(String(40), index=True)  # health | life | term | vehicle | travel
    premium: Mapped[float | None] = mapped_column(Float, nullable=True)  # Annual premium
    coverage: Mapped[float | None] = mapped_column(Float, nullable=True)  # Sum insured / coverage limit
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    policy_duration: Mapped[str] = mapped_column(String(80), default="1 year")
    benefits_json: Mapped[list] = mapped_column(JSON, default=list)
    exclusions_json: Mapped[list] = mapped_column(JSON, default=list)
    deductible: Mapped[float | None] = mapped_column(Float, nullable=True)
    waiting_period: Mapped[str] = mapped_column(String(120), default="Not specified in dataset")
    source: Mapped[str] = mapped_column(String(120), index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    data_classification: Mapped[str] = mapped_column(
        String(40), default="synthetic_demo", index=True
    )  # verified | kaggle_reference | synthetic_demo
    age_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    age_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    family_supported: Mapped[bool] = mapped_column(Boolean, default=False)
    region: Mapped[str] = mapped_column(String(80), default="India")
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)


class KaggleMedicalRecord(Base):
    """Cleaned rows from mirichoi0218/insurance (US Medical Cost reference dataset)."""

    __tablename__ = "kaggle_medical_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    age: Mapped[int] = mapped_column(Integer, index=True)
    sex: Mapped[str] = mapped_column(String(20))
    bmi: Mapped[float] = mapped_column(Float)
    children: Mapped[int] = mapped_column(Integer)
    smoker: Mapped[bool] = mapped_column(Boolean, index=True)
    region: Mapped[str] = mapped_column(String(40), index=True)
    charges_usd: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(120), default="kaggle:mirichoi0218/insurance")


class KaggleMarketplacePlan(Base):
    """Cleaned rows from hhs/health-insurance-marketplace PlanAttributes.csv."""

    __tablename__ = "kaggle_marketplace_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[str] = mapped_column(String(64), index=True)
    business_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    state_code: Mapped[str] = mapped_column(String(10), index=True)
    issuer_id: Mapped[str] = mapped_column(String(32))
    plan_marketing_name: Mapped[str] = mapped_column(String(240))
    metal_level: Mapped[str] = mapped_column(String(40), index=True)
    plan_type: Mapped[str] = mapped_column(String(40), index=True)
    market_coverage: Mapped[str] = mapped_column(String(60))
    dental_only: Mapped[bool] = mapped_column(Boolean, default=False)
    deductible_individual_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    deductible_family_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    moop_individual_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    out_of_country_coverage: Mapped[str | None] = mapped_column(String(20), nullable=True)
    disease_management_programs: Mapped[str | None] = mapped_column(Text, nullable=True)
    plan_level_exclusions: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(120), default="kaggle:hhs/health-insurance-marketplace")


class DatasetIngestionLog(Base):
    __tablename__ = "dataset_ingestion_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_key: Mapped[str] = mapped_column(String(80), unique=True)
    dataset_name: Mapped[str] = mapped_column(String(180))
    source_url: Mapped[str] = mapped_column(String(300))
    classification: Mapped[str] = mapped_column(String(40))  # kaggle_reference | synthetic_demo | verified
    status: Mapped[str] = mapped_column(String(40))  # ingested | awaiting_auth | failed
    records_loaded: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PolicyDocument(Base):
    __tablename__ = "policy_documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(128), default="default", index=True)
    conversation_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    filename: Mapped[str] = mapped_column(String(240))
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    summary_json: Mapped[dict] = mapped_column(JSON, default=dict)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    chunks: Mapped[list["DocumentChunk"]] = relationship(
        "DocumentChunk", back_populates="document", cascade="all, delete-orphan"
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("policy_documents.id", ondelete="CASCADE"), index=True)
    chunk_index: Mapped[int] = mapped_column(Integer)
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    text: Mapped[str] = mapped_column(Text)

    document: Mapped["PolicyDocument"] = relationship("PolicyDocument", back_populates="chunks")


class SavedPlan(Base):
    __tablename__ = "saved_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(128), default="default", index=True)
    plan_id: Mapped[str] = mapped_column(String(80), index=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SavedComparison(Base):
    __tablename__ = "saved_comparisons"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(128), default="default", index=True)
    title: Mapped[str] = mapped_column(String(200))
    plan_ids_json: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str] = mapped_column(Text, default="")
    ai_summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RecommendationFeedback(Base):
    __tablename__ = "recommendation_feedback"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(128), default="default", index=True)
    conversation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    plan_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    rating: Mapped[int] = mapped_column(Integer)  # 1 (useful) or -1 (not useful)
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FamilyProfile(Base):
    """Persisted user & family details for Insurance Health Check."""

    __tablename__ = "family_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default="default")
    user_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spouse_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    parent_ages_json: Mapped[list] = mapped_column(JSON, default=list)
    children_count: Mapped[int] = mapped_column(Integer, default=0)
    dependents_count: Mapped[int] = mapped_column(Integer, default=0)
    annual_income: Mapped[float | None] = mapped_column(Float, nullable=True)
    city: Mapped[str] = mapped_column(String(80), default="")
    has_vehicle: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class FinancialTerm(Base):
    """Structured financial & insurance literacy knowledge base record with source attribution."""

    __tablename__ = "financial_terms"

    slug: Mapped[str] = mapped_column(String(120), primary_key=True)
    term: Mapped[str] = mapped_column(String(180), index=True)
    full_form: Mapped[str] = mapped_column(String(240), default="")
    aliases_json: Mapped[list] = mapped_column(JSON, default=list)
    domain: Mapped[str] = mapped_column(String(60), index=True)
    difficulty: Mapped[str] = mapped_column(String(30), default="Beginner")
    simple_definition: Mapped[str] = mapped_column(Text)
    detailed_explanation: Mapped[str] = mapped_column(Text, default="")
    why_it_matters: Mapped[str] = mapped_column(Text, default="")
    real_life_example: Mapped[str] = mapped_column(Text, default="")
    numerical_example: Mapped[str] = mapped_column(Text, default="")
    formula: Mapped[str] = mapped_column(Text, default="")
    step_by_step_calculation: Mapped[str] = mapped_column(Text, default="")
    related_terms_json: Mapped[list] = mapped_column(JSON, default=list)
    common_misconceptions_json: Mapped[list] = mapped_column(JSON, default=list)
    advantages_disadvantages_json: Mapped[dict] = mapped_column(JSON, default=dict)
    risks_limitations: Mapped[str] = mapped_column(Text, default="")
    indian_context: Mapped[str] = mapped_column(Text, default="")
    regulatory_authority: Mapped[str] = mapped_column(String(120), default="")
    source_name: Mapped[str] = mapped_column(String(180), default="")
    source_url: Mapped[str] = mapped_column(String(300), default="")
    publisher: Mapped[str] = mapped_column(String(180), default="")
    jurisdiction: Mapped[str] = mapped_column(String(80), default="India / General")
    applicable_period: Mapped[str] = mapped_column(String(80), default="Current Educational Reference")
    verification_status: Mapped[str] = mapped_column(String(60), default="Authoritative Reference")
    last_verified: Mapped[str] = mapped_column(String(40), default="2026-12")


class TrackedPolicy(Base):
    """Post-purchase policy tracker for renewals, coverage schedules, and user-requested reminders."""

    __tablename__ = "tracked_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id: Mapped[str] = mapped_column(String(128), default="default", index=True)
    insurer: Mapped[str] = mapped_column(String(120), default="")
    policy_name: Mapped[str] = mapped_column(String(200), default="")
    category: Mapped[str] = mapped_column(String(60), default="health")
    document_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    renewal_date_text: Mapped[str] = mapped_column(String(140), default="")
    premium_schedule: Mapped[str] = mapped_column(String(140), default="")
    coverage_summary: Mapped[str] = mapped_column(String(140), default="")
    reminder_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserProfile(Base):
    """Personal profile & voluntary financial/insurance disclosures scoped per owner_id."""

    __tablename__ = "user_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default="default")
    full_name: Mapped[str] = mapped_column(String(160), default="")
    avatar_url: Mapped[str] = mapped_column(Text, default="")
    date_of_birth: Mapped[str] = mapped_column(String(20), default="")  # YYYY-MM-DD
    gender: Mapped[str] = mapped_column(String(40), default="")
    email: Mapped[str] = mapped_column(String(180), default="")
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    phone: Mapped[str] = mapped_column(String(40), default="")
    city: Mapped[str] = mapped_column(String(100), default="")
    state: Mapped[str] = mapped_column(String(100), default="")
    country: Mapped[str] = mapped_column(String(80), default="India")
    preferred_currency: Mapped[str] = mapped_column(String(10), default="INR")
    occupation: Mapped[str] = mapped_column(String(120), default="")
    employment_type: Mapped[str] = mapped_column(String(80), default="")
    annual_income_range: Mapped[str] = mapped_column(String(80), default="")
    monthly_income_range: Mapped[str] = mapped_column(String(80), default="")
    existing_liabilities: Mapped[float | None] = mapped_column(Float, nullable=True)
    liabilities_notes: Mapped[str] = mapped_column(Text, default="")
    lifestyle_info: Mapped[str] = mapped_column(Text, default="")
    smoking_status: Mapped[str] = mapped_column(String(40), default="")
    medical_disclosures: Mapped[str] = mapped_column(Text, default="")
    pre_existing_conditions: Mapped[str] = mapped_column(Text, default="")
    preferred_budget: Mapped[float | None] = mapped_column(Float, nullable=True)
    insurance_priorities_json: Mapped[list] = mapped_column(JSON, default=list)
    share_with_ai: Mapped[bool] = mapped_column(Boolean, default=True)
    share_sensitive_with_external_llm: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_consent_accepted: Mapped[bool] = mapped_column(Boolean, default=True)
    ai_consent_at: Mapped[str] = mapped_column(String(40), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class UserPolicy(Base):
    """User's saved insurance portfolio records with explicit verification provenance."""

    __tablename__ = "user_policies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"upol_{uuid.uuid4().hex[:12]}")
    owner_id: Mapped[str] = mapped_column(String(64), default="default", index=True)
    policy_name: Mapped[str] = mapped_column(String(240), default="")
    insurer: Mapped[str] = mapped_column(String(180), default="")
    category: Mapped[str] = mapped_column(String(40), default="health", index=True)
    policy_number: Mapped[str] = mapped_column(String(120), default="")
    policyholder_name: Mapped[str] = mapped_column(String(160), default="")
    insured_members_json: Mapped[list] = mapped_column(JSON, default=list)
    coverage_scope: Mapped[str] = mapped_column(String(40), default="individual")  # individual | family_floater | group
    sum_insured: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    premium_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    payment_frequency: Mapped[str] = mapped_column(String(30), default="annual")  # annual | monthly | quarterly | half_yearly | single
    start_date: Mapped[str] = mapped_column(String(20), default="")
    expiry_date: Mapped[str] = mapped_column(String(20), default="")
    renewal_date: Mapped[str] = mapped_column(String(20), default="")
    policy_duration: Mapped[str] = mapped_column(String(80), default="")
    payment_status: Mapped[str] = mapped_column(String(30), default="unknown")  # paid | pending | overdue | unknown
    status: Mapped[str] = mapped_column(String(40), default="active")  # active | expiring_soon | expired | pending_verification | renewal_due | lapsed | inactive
    verification_source: Mapped[str] = mapped_column(String(40), default="user_added")  # user_added | extracted_from_document | insurer_verified
    nominee: Mapped[str] = mapped_column(String(160), default="")
    document_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    benefits_json: Mapped[list] = mapped_column(JSON, default=list)
    exclusions_json: Mapped[list] = mapped_column(JSON, default=list)
    waiting_periods: Mapped[str] = mapped_column(Text, default="")
    deductible: Mapped[float | None] = mapped_column(Float, nullable=True)
    copayment: Mapped[str] = mapped_column(String(120), default="")
    sub_limits: Mapped[str] = mapped_column(Text, default="")
    special_conditions: Mapped[str] = mapped_column(Text, default="")
    reminder_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class UserFamilyMember(Base):
    """Family members & dependants with relationship & coverage tracking."""

    __tablename__ = "user_family_members"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"fam_{uuid.uuid4().hex[:10]}")
    owner_id: Mapped[str] = mapped_column(String(64), default="default", index=True)
    name: Mapped[str] = mapped_column(String(160))
    relationship: Mapped[str] = mapped_column(String(60), default="other")  # spouse | father | mother | son | daughter | other
    date_of_birth: Mapped[str] = mapped_column(String(20), default="")
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    contact_info: Mapped[str] = mapped_column(String(180), default="")
    is_nominee: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserClaim(Base):
    """Claims & claim status history tracked by the user."""

    __tablename__ = "user_claims"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"clm_{uuid.uuid4().hex[:10]}")
    owner_id: Mapped[str] = mapped_column(String(64), default="default", index=True)
    policy_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    policy_name_snapshot: Mapped[str] = mapped_column(String(200), default="")
    insurer: Mapped[str] = mapped_column(String(160), default="")
    claim_reference_number: Mapped[str] = mapped_column(String(120), default="")
    claim_type: Mapped[str] = mapped_column(String(60), default="reimbursement")
    claim_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    submission_date: Mapped[str] = mapped_column(String(20), default="")
    status: Mapped[str] = mapped_column(String(40), default="draft")
    documents_submitted_json: Mapped[list] = mapped_column(JSON, default=list)
    insurer_communication: Mapped[str] = mapped_column(Text, default="")
    settlement_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    rejection_reason: Mapped[str] = mapped_column(Text, default="")
    closure_date: Mapped[str] = mapped_column(String(20), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PremiumPayment(Base):
    """Premium payment & expenditure log (strictly excluding card/PIN/OTP credentials)."""

    __tablename__ = "premium_payments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"pay_{uuid.uuid4().hex[:10]}")
    owner_id: Mapped[str] = mapped_column(String(64), default="default", index=True)
    policy_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    policy_name_snapshot: Mapped[str] = mapped_column(String(200), default="")
    insurer: Mapped[str] = mapped_column(String(160), default="")
    category: Mapped[str] = mapped_column(String(40), default="health")
    amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    payment_date: Mapped[str] = mapped_column(String(20), default="")
    due_date: Mapped[str] = mapped_column(String(20), default="")
    status: Mapped[str] = mapped_column(String(30), default="paid")  # paid | due | upcoming | overdue
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=False)
    receipt_document_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VaultDocument(Base):
    """Private categorized document vault linked to PolicyDocument RAG and UserPolicy."""

    __tablename__ = "vault_documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"vlt_{uuid.uuid4().hex[:10]}")
    owner_id: Mapped[str] = mapped_column(String(64), default="default", index=True)
    document_id: Mapped[str] = mapped_column(String(64), index=True)
    filename: Mapped[str] = mapped_column(String(240))
    stored_filename: Mapped[str] = mapped_column(String(260), default="")
    file_type: Mapped[str] = mapped_column(String(40), default="application/pdf")
    category: Mapped[str] = mapped_column(String(40), default="policy")  # policy | receipt | claim | medical | identity | other
    document_kind: Mapped[str] = mapped_column(String(40), default="policy_document")  # policy_document | quotation | proposal | brochure | receipt | claim_doc | other
    policy_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    processing_status: Mapped[str] = mapped_column(String(30), default="processed")
    extraction_status: Mapped[str] = mapped_column(String(30), default="extracted")
    notes: Mapped[str] = mapped_column(Text, default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserPreference(Base):
    """Financial & insurance preferences connected to recommendation engine & reminders."""

    __tablename__ = "user_preferences"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default="default")
    preferred_categories_json: Mapped[list] = mapped_column(JSON, default=list)
    preferred_budget_annual: Mapped[float | None] = mapped_column(Float, nullable=True)
    preferred_coverage_range: Mapped[str] = mapped_column(String(120), default="")
    preferred_payment_frequency: Mapped[str] = mapped_column(String(30), default="annual")
    preferred_language: Mapped[str] = mapped_column(String(20), default="en")
    risk_preference: Mapped[str] = mapped_column(String(40), default="balanced")
    preferred_insurer: Mapped[str] = mapped_column(String(160), default="")
    notify_renewals: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_premium_due: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_insights: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ProfileSyncMeta(Base):
    """Monotonic revision counter per owner_id for serverless multi-instance snapshot sync."""

    __tablename__ = "profile_sync_meta"

    owner_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="default")
    rev: Mapped[int] = mapped_column(BigInteger, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PrivateFileBlob(Base):
    """Durable owner-isolated binary storage in Postgres for serverless deployments."""

    __tablename__ = "private_file_blobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"blob_{uuid.uuid4().hex[:12]}")
    owner_id: Mapped[str] = mapped_column(String(128), index=True)
    stored_ref: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    content_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream")
    content_bytes: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
