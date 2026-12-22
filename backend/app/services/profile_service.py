"""Personal Profile, Insurance Portfolio Analytics, Protection Insights, and Chat Grounding."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import time
import zlib
from datetime import date, datetime
from typing import Any
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.llm_provider import LLMService
from app.config import get_settings
from app.models.entities import (
    PolicyDocument,
    PremiumPayment,
    ProfileSyncMeta,
    UserClaim,
    UserFamilyMember,
    UserPolicy,
    UserPreference,
    UserProfile,
    VaultDocument,
)
from app.recommendations.engine import format_money
from app.schemas.schemas import (
    ExtractedPolicyPreviewSchema,
    PremiumPaymentSchema,
    ProfileOverviewResponse,
    ProtectionInsightItem,
    UserClaimSchema,
    UserFamilyMemberSchema,
    UserPolicyIn,
    UserPolicySchema,
    UserPreferenceSchema,
    UserProfileSchema,
    VaultDocumentSchema,
)

INACTIVE_POLICY_STATUSES = {"expired", "lapsed", "inactive"}
ACTIVE_POLICY_STATUSES = {"active", "expiring_soon", "renewal_due", "pending_verification"}
SENSITIVE_PAYMENT_RE = re.compile(
    r"(\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b|\bcvv\b|\bupi\s*pin\b|\batm\s*pin\b|\botp\b|\bnetbanking\s*password\b)",
    re.IGNORECASE,
)

STORAGE_PERSISTENCE_NOTE = (
    "Documents are stored privately per profile inside COVACH's backend vault (Firebase Hosting spark plan does not include paid Cloud Storage buckets). "
    "Sensitive health disclosures can also be restricted from external LLMs in Personal Info -> Privacy Controls."
)


def assert_no_payment_secrets(*texts: str) -> None:
    """Reject card numbers, CVVs, UPI PINs, OTPs, or banking passwords."""
    for t in texts:
        if t and SENSITIVE_PAYMENT_RE.search(t):
            raise ValueError(
                "For your security, do not store card numbers, CVVs, UPI PINs, OTPs, or banking passwords."
            )


def compute_age_from_dob(dob_str: str | None) -> int | None:
    if not dob_str or not dob_str.strip():
        return None
    raw = dob_str.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            born = datetime.strptime(raw[:10], fmt).date()
            today = date.today()
            age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
            if 0 <= age <= 120:
                return age
        except ValueError:
            continue
    return None


def parse_date_safe(raw: str | None) -> date | None:
    if not raw or not raw.strip():
        return None
    s = raw.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    iso_m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if iso_m:
        try:
            return date(int(iso_m.group(1)), int(iso_m.group(2)), int(iso_m.group(3)))
        except ValueError:
            return None
    return None


def compute_days_until(date_str: str | None) -> int | None:
    dt = parse_date_safe(date_str)
    if not dt:
        return None
    return (dt - date.today()).days


def annualize_premium(amount: float | None, frequency: str | None) -> float | None:
    if amount is None:
        return None
    freq = (frequency or "annual").lower()
    mult = {"annual": 1.0, "half_yearly": 2.0, "quarterly": 4.0, "monthly": 12.0, "single": 1.0}.get(freq, 1.0)
    return round(float(amount) * mult, 2)


def get_or_create_profile(db: Session, owner_id: str) -> UserProfile:
    row = db.get(UserProfile, owner_id)
    if not row:
        row = UserProfile(id=owner_id)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def get_or_create_preferences(db: Session, owner_id: str) -> UserPreference:
    row = db.get(UserPreference, owner_id)
    if not row:
        row = UserPreference(id=owner_id)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def compute_profile_completion(p: UserProfile) -> int:
    tracked_fields = [
        bool(p.full_name.strip()),
        bool(p.date_of_birth.strip()),
        bool(p.email.strip()),
        bool(p.phone.strip()),
        bool(p.city.strip()),
        bool(p.country.strip()),
        bool(p.occupation.strip()),
        bool(p.employment_type.strip()),
        bool(p.annual_income_range.strip()),
        p.preferred_budget is not None,
        bool(p.insurance_priorities_json),
        bool(p.smoking_status.strip()),
    ]
    return int(round((sum(1 for f in tracked_fields if f) / len(tracked_fields)) * 100))


def serialize_profile(p: UserProfile) -> UserProfileSchema:
    return UserProfileSchema(
        id=p.id,
        full_name=p.full_name,
        avatar_url=p.avatar_url,
        date_of_birth=p.date_of_birth,
        computed_age=compute_age_from_dob(p.date_of_birth),
        gender=p.gender,
        email=p.email,
        email_verified=p.email_verified,
        phone=p.phone,
        city=p.city,
        state=p.state,
        country=p.country or "India",
        preferred_currency=p.preferred_currency or "INR",
        occupation=p.occupation,
        employment_type=p.employment_type,
        annual_income_range=p.annual_income_range,
        monthly_income_range=p.monthly_income_range,
        existing_liabilities=p.existing_liabilities,
        liabilities_notes=p.liabilities_notes,
        lifestyle_info=p.lifestyle_info,
        smoking_status=p.smoking_status,
        medical_disclosures=p.medical_disclosures,
        pre_existing_conditions=p.pre_existing_conditions,
        preferred_budget=p.preferred_budget,
        insurance_priorities=list(p.insurance_priorities_json or []),
        share_with_ai=p.share_with_ai,
        share_sensitive_with_external_llm=p.share_sensitive_with_external_llm,
        ai_consent_accepted=getattr(p, "ai_consent_accepted", True),
        ai_consent_at=getattr(p, "ai_consent_at", "") or "",
        completion_percentage=compute_profile_completion(p),
        updated_at=p.updated_at,
    )


def serialize_policy(pol: UserPolicy) -> UserPolicySchema:
    target_dt = pol.renewal_date or pol.expiry_date
    days_left = compute_days_until(target_dt)
    ann_prem = annualize_premium(pol.premium_amount, pol.payment_frequency)
    return UserPolicySchema(
        id=pol.id,
        owner_id=pol.owner_id,
        policy_name=pol.policy_name,
        insurer=pol.insurer,
        category=pol.category,  # type: ignore[arg-type]
        policy_number=pol.policy_number,
        policyholder_name=pol.policyholder_name,
        insured_members=list(pol.insured_members_json or []),
        coverage_scope=pol.coverage_scope,  # type: ignore[arg-type]
        sum_insured=pol.sum_insured,
        currency=pol.currency or "INR",
        premium_amount=pol.premium_amount,
        payment_frequency=pol.payment_frequency,  # type: ignore[arg-type]
        start_date=pol.start_date,
        expiry_date=pol.expiry_date,
        renewal_date=pol.renewal_date,
        policy_duration=pol.policy_duration,
        payment_status=pol.payment_status,  # type: ignore[arg-type]
        status=pol.status,  # type: ignore[arg-type]
        verification_source=pol.verification_source,  # type: ignore[arg-type]
        nominee=pol.nominee,
        document_id=pol.document_id,
        benefits=list(pol.benefits_json or []),
        exclusions=list(pol.exclusions_json or []),
        waiting_periods=pol.waiting_periods,
        deductible=pol.deductible,
        copayment=pol.copayment,
        sub_limits=pol.sub_limits,
        special_conditions=pol.special_conditions,
        reminder_enabled=pol.reminder_enabled,
        notes=pol.notes,
        days_until_renewal=days_left,
        annualized_premium=ann_prem,
        created_at=pol.created_at,
        updated_at=pol.updated_at,
    )


def serialize_preferences(pref: UserPreference) -> UserPreferenceSchema:
    return UserPreferenceSchema(
        id=pref.id,
        preferred_categories=list(pref.preferred_categories_json or []),
        preferred_budget_annual=pref.preferred_budget_annual,
        preferred_coverage_range=pref.preferred_coverage_range,
        preferred_payment_frequency=pref.preferred_payment_frequency,  # type: ignore[arg-type]
        preferred_language=pref.preferred_language,
        risk_preference=pref.risk_preference,  # type: ignore[arg-type]
        preferred_insurer=pref.preferred_insurer,
        notify_renewals=pref.notify_renewals,
        notify_premium_due=pref.notify_premium_due,
        notify_insights=pref.notify_insights,
        updated_at=pref.updated_at,
    )


def _parse_money_token(num_str: str, unit_str: str | None) -> float | None:
    try:
        val = float(num_str.replace(",", "").strip())
    except ValueError:
        return None
    u = (unit_str or "").strip().lower()
    if u in {"cr", "crore", "crores"}:
        val *= 10_000_000
    elif u in {"l", "lac", "lacs", "lakh", "lakhs"}:
        val *= 100_000
    elif u == "k":
        val *= 1_000
    elif u == "m":
        val *= 1_000_000
    return val


def extract_policy_fields_from_document(doc: PolicyDocument) -> ExtractedPolicyPreviewSchema:
    """Extract candidate policy metadata from an uploaded PDF/image document for user review."""
    text = doc.extracted_text or ""
    low = text.lower()
    summary = dict(doc.summary_json or {})

    # 1. Classify document kind conservatively
    doc_kind = "policy_document"
    if any(w in low for w in ["quotation", "premium quote", "benefit illustration", "illustrative quote"]):
        doc_kind = "quotation"
    elif any(w in low for w in ["proposal form", "application form"]):
        doc_kind = "proposal"
    elif any(w in low for w in ["brochure", "product guide", "marketing leaflet", "salient features"]):
        doc_kind = "brochure"

    # 2. Identify insurer
    known_insurers = [
        "HDFC ERGO", "ICICI Lombard", "Star Health", "Niva Bupa", "Care Health",
        "Bajaj Allianz", "Tata AIG", "SBI General", "SBI Life", "HDFC Life",
        "ICICI Prudential", "Max Life", "LIC", "Aditya Birla", "Acko",
        "Digit Insurance", "New India Assurance", "United India", "Oriental Insurance",
        "Bupa", "Aetna", "UnitedHealthcare", "Allianz", "AXA", "Cigna",
    ]
    insurer = ""
    for ins in known_insurers:
        if ins.lower() in low:
            insurer = ins
            break
    if not insurer:
        m_ins = re.search(r"(?:insurer|insurance company|issued by)[:\s-]+([A-Za-z0-9 &.,'-]{3,60})", text, re.IGNORECASE)
        if m_ins:
            insurer = m_ins.group(1).strip().splitlines()[0]

    # 3. Identify category
    category = "health"
    if any(w in low for w in ["motor", "vehicle", "idv", "chassis", "two wheeler", "private car", "od cover"]):
        category = "motor"
    elif any(w in low for w in ["term life", "death benefit", "sum assured", "life cover", "endowment", "ulip"]):
        category = "life"
    elif any(w in low for w in ["travel insurance", "overseas travel", "baggage delay", "schengen", "trip cancellation"]):
        category = "travel"
    elif any(w in low for w in ["personal accident", "accidental death", "permanent disability"]):
        category = "personal_accident"
    elif any(w in low for w in ["home insurance", "burglary", "building structure", "household contents"]):
        category = "home"

    # 4. Policy name & number
    policy_name = ""
    m_pname = re.search(r"(?:plan name|product name|policy name|scheme)[:\s-]+([A-Za-z0-9 &()/-]{3,80})", text, re.IGNORECASE)
    if m_pname:
        policy_name = m_pname.group(1).strip().splitlines()[0]
    if not policy_name:
        policy_name = doc.filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()

    policy_number = ""
    m_pno = re.search(r"(?:policy\s*(?:no\.?|number)|certificate\s*(?:no\.?|number))[:\s#-]*([A-Z0-9/-]{5,32})", text, re.IGNORECASE)
    if m_pno:
        policy_number = m_pno.group(1).strip()

    # 5. Policyholder & Nominee
    policyholder_name = ""
    m_holder = re.search(r"(?:policyholder|proposer name|insured name|name of insured)[:\s-]+([A-Za-z .]{3,60})", text, re.IGNORECASE)
    if m_holder:
        policyholder_name = m_holder.group(1).strip().splitlines()[0]

    nominee = ""
    m_nom = re.search(r"(?:nominee(?:\s*name)?)[:\s-]+([A-Za-z .()/-]{3,60})", text, re.IGNORECASE)
    if m_nom:
        nominee = m_nom.group(1).strip().splitlines()[0]

    # 6. Coverage / Sum Insured & Premium & Deductible
    currency = "USD" if ("$" in text and "₹" not in text) else "GBP" if ("£" in text and "₹" not in text) else "INR"

    sum_insured = None
    m_cov = re.search(
        r"(?:sum\s*(?:insured|assured)|coverage\s*(?:limit|amount)?|cover)[:\s-]*(?:₹|rs\.?|inr|\$|£)?\s*([\d,]+(?:\.\d+)?)\s*(crore|cr|lakh|lakhs|lac|lacs|k|m)?",
        text,
        re.IGNORECASE,
    )
    if m_cov:
        sum_insured = _parse_money_token(m_cov.group(1), m_cov.group(2))

    premium_amount = None
    m_prem = re.search(
        r"(?:total\s*premium|annual\s*premium|gross\s*premium|premium\s*(?:payable|amount)?)[:\s-]*(?:₹|rs\.?|inr|\$|£)?\s*([\d,]+(?:\.\d+)?)\s*(lakh|lakhs|k)?",
        text,
        re.IGNORECASE,
    )
    if m_prem:
        premium_amount = _parse_money_token(m_prem.group(1), m_prem.group(2))

    deductible = None
    m_ded = re.search(
        r"(?:deductible|excess)[:\s-]*(?:₹|rs\.?|inr|\$|£)?\s*([\d,]+(?:\.\d+)?)\s*(k|lakh)?",
        text,
        re.IGNORECASE,
    )
    if m_ded:
        deductible = _parse_money_token(m_ded.group(1), m_ded.group(2))

    copayment = ""
    m_copay = re.search(r"(?:co-?pay(?:ment)?|copay)[^\n.]{0,60}", text, re.IGNORECASE)
    if m_copay:
        copayment = m_copay.group(0).strip()[:115]

    waiting_periods = ""
    m_wait = re.search(r"(?:waiting\s*period|pre-existing\s*disease[^\n.]*\d+\s*(?:months?|years?))[^\n.]{0,90}", text, re.IGNORECASE)
    if m_wait:
        waiting_periods = m_wait.group(0).strip()[:200]
    elif summary.get("waiting_period_mentions"):
        waiting_periods = str(summary["waiting_period_mentions"][0])[:200]

    # 7. Dates
    def _find_date(label_pat: str) -> str:
        m = re.search(
            rf"(?:{label_pat})[:\s-]*(\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[/-]\d{{1,2}}[/-]\d{{2,4}}|\d{{1,2}}\s+[A-Za-z]{{3,9}}\s+\d{{4}})",
            text,
            re.IGNORECASE,
        )
        if not m:
            return ""
        parsed = parse_date_safe(m.group(1))
        return parsed.isoformat() if parsed else m.group(1).strip()

    start_date = _find_date(r"start\s*date|inception\s*date|commencement\s*date|risk\s*start|policy\s*from")
    expiry_date = _find_date(r"expiry\s*date|end\s*date|valid\s*(?:till|upto)|maturity\s*date")
    renewal_date = _find_date(r"renewal\s*(?:date|due)|due\s*date") or expiry_date

    freq = "monthly" if "monthly premium" in low else "quarterly" if "quarterly" in low else "half_yearly" if "half yearly" in low else "annual"
    scope = "family_floater" if any(w in low for w in ["family floater", "floater", "spouse", "parents"]) else "individual"

    benefits = [str(b)[:180] for b in (summary.get("coverage_mentions") or [])[:5]]
    exclusions = [str(e)[:180] for e in (summary.get("exclusions_mentions") or [])[:5]]

    confidence_note = (
        f"Detected as **{doc_kind.replace('_', ' ')}** from `{doc.filename}` ({doc.page_count} page(s)). "
        "Review and confirm every extracted value before saving — uploaded PDFs are marked Pending Verification until confirmed."
    )
    if not text.strip():
        confidence_note = (
            f"`{doc.filename}` contained no readable text layer. Enter key details manually below or configure a Vision API key in Settings for scanned documents."
        )

    suggested = UserPolicyIn(
        policy_name=policy_name,
        insurer=insurer,
        category=category,  # type: ignore[arg-type]
        policy_number=policy_number,
        policyholder_name=policyholder_name,
        insured_members=[],
        coverage_scope=scope,  # type: ignore[arg-type]
        sum_insured=sum_insured,
        currency=currency,
        premium_amount=premium_amount,
        payment_frequency=freq,  # type: ignore[arg-type]
        start_date=start_date,
        expiry_date=expiry_date,
        renewal_date=renewal_date,
        policy_duration="1 year" if freq == "annual" else "",
        payment_status="unknown",
        status="pending_verification" if doc_kind == "policy_document" else "inactive",
        verification_source="extracted_from_document",
        nominee=nominee,
        document_id=doc.id,
        benefits=benefits,
        exclusions=exclusions,
        waiting_periods=waiting_periods,
        deductible=deductible,
        copayment=copayment,
        reminder_enabled=bool(renewal_date),
        notes=f"Extracted from uploaded {doc_kind.replace('_', ' ')}: {doc.filename}",
    )
    return ExtractedPolicyPreviewSchema(
        document_id=doc.id,
        filename=doc.filename,
        detected_document_kind=doc_kind,  # type: ignore[arg-type]
        confidence_note=confidence_note,
        suggested_policy=suggested,
    )


def _member_matches_policy(member: UserFamilyMember, pol: UserPolicy) -> bool:
    listed = [str(x).strip().lower() for x in (pol.insured_members_json or []) if str(x).strip()]
    if not listed:
        return False
    m_name = member.name.strip().lower()
    m_rel = member.relationship.strip().lower()
    return any(m_name in item or item in m_name or (m_rel != "other" and m_rel == item) for item in listed)


def list_family_members_enriched(db: Session, owner_id: str, policies: list[UserPolicy] | None = None) -> list[UserFamilyMemberSchema]:
    members = list(
        db.scalars(select(UserFamilyMember).where(UserFamilyMember.owner_id == owner_id).order_by(UserFamilyMember.created_at)).all()
    )
    if policies is None:
        policies = list(db.scalars(select(UserPolicy).where(UserPolicy.owner_id == owner_id)).all())

    result: list[UserFamilyMemberSchema] = []
    for m in members:
        linked = []
        has_health = False
        for pol in policies:
            if _member_matches_policy(m, pol):
                linked.append(
                    {
                        "policy_id": pol.id,
                        "policy_name": pol.policy_name,
                        "insurer": pol.insurer,
                        "category": pol.category,
                        "coverage_scope": pol.coverage_scope,
                        "sum_insured": pol.sum_insured,
                        "currency": pol.currency,
                        "status": pol.status,
                    }
                )
                if pol.category == "health" and pol.status not in INACTIVE_POLICY_STATUSES:
                    has_health = True
        c_age = compute_age_from_dob(m.date_of_birth) or m.age
        result.append(
            UserFamilyMemberSchema(
                id=m.id,
                owner_id=m.owner_id,
                name=m.name,
                relationship=m.relationship,  # type: ignore[arg-type]
                date_of_birth=m.date_of_birth,
                age=m.age,
                contact_info=m.contact_info,
                is_nominee=m.is_nominee,
                notes=m.notes,
                computed_age=c_age,
                linked_policies=linked,
                has_identified_health_cover=has_health,
                created_at=m.created_at,
            )
        )
    return result


def generate_protection_insights(
    db: Session,
    owner_id: str,
    profile: UserProfile | None = None,
    policies: list[UserPolicy] | None = None,
    family: list[UserFamilyMemberSchema] | None = None,
    payments: list[PremiumPayment] | None = None,
) -> list[ProtectionInsightItem]:
    if profile is None:
        profile = get_or_create_profile(db, owner_id)
    if policies is None:
        policies = list(db.scalars(select(UserPolicy).where(UserPolicy.owner_id == owner_id)).all())
    if family is None:
        family = list_family_members_enriched(db, owner_id, policies)
    if payments is None:
        payments = list(db.scalars(select(PremiumPayment).where(PremiumPayment.owner_id == owner_id)).all())

    insights: list[ProtectionInsightItem] = []
    active_pols = [p for p in policies if p.status not in INACTIVE_POLICY_STATUSES]
    health_pols = [p for p in active_pols if p.category == "health"]
    life_pols = [p for p in active_pols if p.category == "life"]

    if not policies:
        insights.append(
            ProtectionInsightItem(
                id="ins_no_policies",
                title="No policies added to your portfolio yet",
                classification="missing_info",
                what_identified="Your My Insurance portfolio currently contains zero saved policies.",
                why_it_matters="Without policy records, COVACH cannot track your renewal deadlines, coverage adequacy, family protection, or exclusions.",
                related_policy="Portfolio Overview",
                supporting_source="Saved portfolio count: 0",
                recommended_action="Click '+ Add Insurance' to upload a policy PDF or enter details manually.",
                chat_prompt="Help me figure out what insurance policies I should review first based on my profile.",
            )
        )
        return insights

    if not health_pols:
        insights.append(
            ProtectionInsightItem(
                id="ins_no_health",
                title="No active Health Insurance policy identified",
                classification="missing_info",
                what_identified="None of your saved active policies is categorized as Health Insurance.",
                why_it_matters="Unexpected hospitalization expenses can erode savings rapidly without dedicated medical cover (or if covered only through an employer/parents' plan not yet added here).",
                related_policy="Health Coverage",
                supporting_source="Active health policies in portfolio: 0",
                recommended_action="If you already have employer or family health cover, add it here for complete tracking; otherwise explore suitable options.",
                chat_prompt="Find health insurance options suitable for my profile and budget.",
            )
        )

    # Upcoming / overdue renewals
    for pol in policies:
        if pol.status in {"expired", "lapsed"}:
            continue
        target_dt = pol.renewal_date or pol.expiry_date
        days_left = compute_days_until(target_dt)
        if days_left is not None and days_left <= 45:
            when_txt = f"in {days_left} day(s)" if days_left >= 0 else f"overdue by {abs(days_left)} day(s)"
            insights.append(
                ProtectionInsightItem(
                    id=f"ins_ren_{pol.id}",
                    title=f"Renewal approaching: {pol.policy_name} ({when_txt})",
                    classification="confirmed",
                    what_identified=f"{pol.policy_name} ({pol.insurer or 'Insurer not specified'}) has renewal/expiry date {target_dt} ({when_txt}).",
                    why_it_matters="Missing renewal past the insurer's grace period can reset waiting periods and forfeit accrued No Claim Bonus.",
                    related_policy=pol.policy_name,
                    supporting_source=f"Saved policy date: {target_dt}",
                    recommended_action="Verify renewal premium & continuity terms with the insurer before the due date.",
                    chat_prompt=f"My {pol.policy_name} policy renews {when_txt} ({target_dt}). What continuity and grace-period checks should I do?",
                )
            )

    # Overlapping health policies
    if len(health_pols) >= 2:
        names = ", ".join(p.policy_name for p in health_pols)
        insights.append(
            ProtectionInsightItem(
                id="ins_overlap_health",
                title="Multiple active Health policies — check overlap & coordination",
                classification="potential_risk",
                what_identified=f"You have {len(health_pols)} active/pending health policies ({names}).",
                why_it_matters="Holding two similar indemnity plans can lead to duplicate premiums unless one acts as a super top-up or covers separate family members.",
                related_policy=names,
                supporting_source=f"{len(health_pols)} saved health policies",
                recommended_action="Compare waiting periods, deductibles, and covered members across both policies.",
                chat_prompt=f"Compare my saved health policies ({names}) and check if they overlap.",
            )
        )

    # Uncovered family members
    uncovered = [m for m in family if not m.has_identified_health_cover]
    if family and uncovered:
        u_names = ", ".join(f"{m.name} ({m.relationship})" for m in uncovered)
        insights.append(
            ProtectionInsightItem(
                id="ins_family_gap",
                title=f"{len(uncovered)} family member(s) without identified health coverage",
                classification="missing_info",
                what_identified=f"{u_names} are not explicitly listed under Insured Members in any active health policy.",
                why_it_matters="Listing insured members on each policy avoids mistaking an individual plan for a family floater.",
                related_policy="Family & Dependants",
                supporting_source="Matched against saved health policy Insured Members lists",
                recommended_action="Update 'Insured Members' on existing floater policies if they are already covered, or explore cover for them.",
                chat_prompt=f"Check my family insurance coverage — are {u_names} covered under my saved plans?",
            )
        )

    # Life insurance vs disclosed liabilities (only when liabilities disclosed!)
    if profile.existing_liabilities and profile.existing_liabilities > 0:
        total_life = sum((p.sum_insured or 0.0) for p in life_pols)
        if total_life < profile.existing_liabilities:
            insights.append(
                ProtectionInsightItem(
                    id="ins_life_liab",
                    title="Saved Life Cover is below disclosed financial liabilities",
                    classification="ai_estimate",
                    what_identified=(
                        f"Disclosed liabilities are {format_money(profile.existing_liabilities, profile.preferred_currency)}, "
                        f"while saved life insurance sum assured totals {format_money(total_life, profile.preferred_currency)}."
                    ),
                    why_it_matters="Under an income/liability-replacement framework, dependants could face debt obligations if life cover is lower than outstanding loans (excludes any unlisted assets/employer cover).",
                    related_policy="Life Protection vs Liabilities",
                    supporting_source="Profile Liabilities vs Saved Life Policy Sum Assured (illustrative estimate)",
                    recommended_action="Review whether unlisted employer term cover or liquid assets already offset these liabilities before changing cover.",
                    chat_prompt="Am I adequately insured for life cover given my disclosed liabilities and family members?",
                )
            )

    # Waiting periods, co-pays, exclusions
    for pol in active_pols:
        wait_low = (pol.waiting_periods or "").lower()
        if any(tok in wait_low for tok in ["24 month", "36 month", "48 month", "2 year", "3 year", "4 year"]):
            insights.append(
                ProtectionInsightItem(
                    id=f"ins_wait_{pol.id}",
                    title=f"Long waiting period noted in {pol.policy_name}",
                    classification="potential_risk",
                    what_identified=f"Waiting period recorded as: {pol.waiting_periods}",
                    why_it_matters="Claims related to specified procedures or pre-existing conditions are typically excluded until the waiting period completes.",
                    related_policy=pol.policy_name,
                    supporting_source=f"Policy field: Waiting Periods ({pol.verification_source})",
                    recommended_action="Confirm exact PED completion date before porting or upgrading.",
                    chat_prompt=f"Explain the waiting period '{pol.waiting_periods}' in my {pol.policy_name} policy.",
                )
            )
        if pol.copayment:
            insights.append(
                ProtectionInsightItem(
                    id=f"ins_copay_{pol.id}",
                    title=f"Co-payment condition present in {pol.policy_name}",
                    classification="potential_risk",
                    what_identified=f"Co-payment clause: {pol.copayment}",
                    why_it_matters="Co-payment requires paying a fixed percentage of every eligible hospital bill out of pocket.",
                    related_policy=pol.policy_name,
                    supporting_source=f"Policy field: Co-payment ({pol.verification_source})",
                    recommended_action="Factor this out-of-pocket share into your emergency fund.",
                    chat_prompt=f"How does the co-payment ({pol.copayment}) on my {pol.policy_name} affect a claim?",
                )
            )
        if pol.exclusions_json:
            insights.append(
                ProtectionInsightItem(
                    id=f"ins_excl_{pol.id}",
                    title=f"Key exclusions recorded on {pol.policy_name}",
                    classification="confirmed",
                    what_identified=f"{len(pol.exclusions_json)} exclusion(s) recorded, e.g.: {pol.exclusions_json[0]}",
                    why_it_matters="Understanding exclusions upfront prevents surprises during hospitalization or claim settlement.",
                    related_policy=pol.policy_name,
                    supporting_source="Policy field: Important Exclusions",
                    recommended_action="Ask COVACH to explain any unclear exclusion wording in plain English.",
                    chat_prompt=f"Explain the exclusions in my {pol.policy_name} policy in simple language.",
                )
            )

    # Due / Overdue payments
    due_pays = [p for p in payments if p.status in {"due", "overdue"}]
    for pay in due_pays[:3]:
        insights.append(
            ProtectionInsightItem(
                id=f"ins_pay_{pay.id}",
                title=f"Payment {pay.status}: {pay.policy_name_snapshot or 'Insurance Premium'}",
                classification="confirmed",
                what_identified=f"{format_money(pay.amount, pay.currency)} marked '{pay.status}' (due {pay.due_date or 'soon'}).",
                why_it_matters="Timely payment keeps policy coverage active and prevents lapse.",
                related_policy=pay.policy_name_snapshot or "Premium Schedule",
                supporting_source="Recorded in Premiums & Payment History",
                recommended_action="Verify payment status with the insurer and upload the official receipt once paid.",
                chat_prompt="What happens if I miss a premium payment and how does the grace period work?",
            )
        )

    return insights


def compute_dashboard_overview(db: Session, owner_id: str) -> ProfileOverviewResponse:
    profile = get_or_create_profile(db, owner_id)
    prefs = get_or_create_preferences(db, owner_id)
    policies = list(
        db.scalars(select(UserPolicy).where(UserPolicy.owner_id == owner_id).order_by(UserPolicy.created_at.desc())).all()
    )
    claims = list(db.scalars(select(UserClaim).where(UserClaim.owner_id == owner_id)).all())
    payments = list(db.scalars(select(PremiumPayment).where(PremiumPayment.owner_id == owner_id)).all())
    family = list_family_members_enriched(db, owner_id, policies)

    active_pols = [p for p in policies if p.status not in INACTIVE_POLICY_STATUSES]
    health_pols = [p for p in active_pols if p.category == "health"]
    life_pols = [p for p in active_pols if p.category == "life"]

    health_individual = sum((p.sum_insured or 0.0) for p in health_pols if p.coverage_scope == "individual")
    health_floater = sum((p.sum_insured or 0.0) for p in health_pols if p.coverage_scope != "individual")
    total_life = sum((p.sum_insured or 0.0) for p in life_pols)

    total_annual_prem = round(
        sum(annualize_premium(p.premium_amount, p.payment_frequency) or 0.0 for p in active_pols), 2
    )
    confirmed_paid_total = round(
        sum(pay.amount for pay in payments if pay.status == "paid" and not pay.is_estimated), 2
    )

    upcoming_renewals: list[dict[str, Any]] = []
    for p in policies:
        if p.status in {"expired", "lapsed", "inactive"}:
            continue
        target_dt = p.renewal_date or p.expiry_date
        if not target_dt:
            continue
        days_left = compute_days_until(target_dt)
        upcoming_renewals.append(
            {
                "policy_id": p.id,
                "policy_name": p.policy_name,
                "insurer": p.insurer,
                "category": p.category,
                "renewal_date": target_dt,
                "days_until": days_left,
                "countdown_label": (
                    f"Renewal in {days_left} day{'s' if days_left != 1 else ''}"
                    if days_left is not None and days_left >= 0
                    else (f"Overdue by {abs(days_left)} day(s)" if days_left is not None else "Date saved")
                ),
                "reminder_enabled": p.reminder_enabled,
                "premium_amount": p.premium_amount,
                "currency": p.currency,
            }
        )
    upcoming_renewals.sort(key=lambda r: (r["days_until"] is None, r["days_until"] if r["days_until"] is not None else 99999))

    renewals_soon_count = sum(1 for r in upcoming_renewals if r["days_until"] is not None and r["days_until"] <= 60)
    ongoing_claims_count = sum(
        1 for c in claims if c.status in {"draft", "submitted", "under_review", "additional_docs_required", "approved", "partially_approved"}
    )

    cat_order = ["health", "life", "motor", "travel", "personal_accident", "home", "other"]
    cat_summary: list[dict[str, Any]] = []
    for cat in cat_order:
        cat_pols = [p for p in policies if p.category == cat]
        active_c = [p for p in cat_pols if p.status not in INACTIVE_POLICY_STATUSES]
        indiv_cov = sum((p.sum_insured or 0.0) for p in active_c if p.coverage_scope == "individual")
        floater_cov = sum((p.sum_insured or 0.0) for p in active_c if p.coverage_scope != "individual")
        prem_c = sum(annualize_premium(p.premium_amount, p.payment_frequency) or 0.0 for p in active_c)
        cat_summary.append(
            {
                "category": cat,
                "policy_count": len(cat_pols),
                "active_count": len(active_c),
                "individual_coverage": indiv_cov,
                "floater_coverage": floater_cov,
                "annual_premium": round(prem_c, 2),
                "currency": profile.preferred_currency or "INR",
            }
        )

    floater_pols = [p for p in health_pols if p.coverage_scope == "family_floater"]
    indiv_health_pols = [p for p in health_pols if p.coverage_scope == "individual"]
    covered_fam = [m for m in family if m.has_identified_health_cover]
    uncovered_fam = [m for m in family if not m.has_identified_health_cover]

    family_overview = {
        "total_members": len(family),
        "covered_health_count": len(covered_fam),
        "uncovered_count": len(uncovered_fam),
        "floater_policies_count": len(floater_pols),
        "individual_policies_count": len(indiv_health_pols),
        "shared_limit_note": (
            "Family floater coverage is shared across all listed members within a single policy year — individual and floater limits are displayed separately rather than summed together."
        ),
    }

    insights = generate_protection_insights(db, owner_id, profile, policies, family, payments)

    return ProfileOverviewResponse(
        profile=serialize_profile(profile),
        metrics={
            "total_policies": len(policies),
            "total_active_policies": len(active_pols),
            "health_individual_coverage": health_individual,
            "health_floater_coverage": health_floater,
            "total_life_coverage": total_life,
            "total_annual_premium": total_annual_prem,
            "monthly_equivalent_premium": round(total_annual_prem / 12.0, 2) if total_annual_prem else 0.0,
            "confirmed_paid_total": confirmed_paid_total,
            "upcoming_renewals_count": renewals_soon_count,
            "ongoing_claims_count": ongoing_claims_count,
            "currency": profile.preferred_currency or "INR",
        },
        category_summary=cat_summary,
        family_overview=family_overview,
        upcoming_renewals=upcoming_renewals,
        insights=insights,
        preferences=serialize_preferences(prefs),
        storage_note=STORAGE_PERSISTENCE_NOTE,
    )


def get_chat_profile_defaults(db: Session, owner_id: str) -> dict[str, Any]:
    """Fast 2-query lookup of profile defaults for normal chat turns (avoids full 7-table portfolio scans)."""
    profile = db.get(UserProfile, owner_id)
    if profile and not profile.share_with_ai:
        return {"shared": False}
    prefs = db.get(UserPreference, owner_id)
    return {
        "shared": True,
        "computed_age": compute_age_from_dob(profile.date_of_birth) if profile else None,
        "city": (profile.city or "").strip() if profile else "",
        "preferred_currency": (profile.preferred_currency or "INR").strip() if profile else "INR",
        "preferred_budget_annual": prefs.preferred_budget_annual if prefs else None,
    }


def build_profile_context_for_chat(db: Session, owner_id: str) -> dict[str, Any]:
    """Assemble privacy-respecting user portfolio context for chat grounding & personalization."""
    profile = get_or_create_profile(db, owner_id)
    if not profile.share_with_ai:
        return {"shared": False, "summary_text": "", "preferences": serialize_preferences(get_or_create_preferences(db, owner_id))}

    ov = compute_dashboard_overview(db, owner_id)
    policies = list(db.scalars(select(UserPolicy).where(UserPolicy.owner_id == owner_id)).all())
    claims = list(db.scalars(select(UserClaim).where(UserClaim.owner_id == owner_id)).all())
    payments = list(db.scalars(select(PremiumPayment).where(PremiumPayment.owner_id == owner_id)).all())
    family = list_family_members_enriched(db, owner_id, policies)

    cur = ov.metrics["currency"]
    lines = []
    if profile.full_name or profile.city:
        lines.append(f"User: {profile.full_name or 'COVACH User'} ({profile.city or profile.country})")
    if ov.profile.computed_age:
        lines.append(f"Age: {ov.profile.computed_age}")
    if profile.annual_income_range:
        lines.append(f"Income Range: {profile.annual_income_range}")
    if profile.share_sensitive_with_external_llm:
        if profile.smoking_status:
            lines.append(f"Smoking Status: {profile.smoking_status}")
        if profile.pre_existing_conditions:
            lines.append(f"Medical Disclosures: {profile.pre_existing_conditions}")

    lines.append(f"Saved Policies ({len(policies)} total, {ov.metrics['total_active_policies']} active):")
    for p in policies:
        prem = f"{format_money(p.premium_amount, p.currency)}/{p.payment_frequency}" if p.premium_amount is not None else "Premium not entered"
        cov = format_money(p.sum_insured, p.currency) if p.sum_insured is not None else "Cover not entered"
        lines.append(
            f"- {p.policy_name} ({p.insurer or 'Insurer N/A'}, {p.category}, {p.coverage_scope}, status={p.status}, source={p.verification_source}): "
            f"Cover {cov}, Premium {prem}, Renewal {p.renewal_date or p.expiry_date or 'N/A'}, Members: {', '.join(p.insured_members_json or []) or 'None listed'}"
        )
    if family:
        lines.append("Family Members: " + "; ".join(f"{m.name} ({m.relationship}, health_cover={m.has_identified_health_cover})" for m in family))
    if claims:
        lines.append("Claims: " + "; ".join(f"{c.policy_name_snapshot or c.claim_type} ({c.status}, {format_money(c.claim_amount, c.currency)})" for c in claims))
    if payments:
        lines.append(f"Confirmed Paid Records: {format_money(ov.metrics['confirmed_paid_total'], cur)} across {len(payments)} payment entries.")

    return {
        "shared": True,
        "overview": ov,
        "policies": policies,
        "family": family,
        "claims": claims,
        "payments": payments,
        "preferences": ov.preferences,
        "summary_text": "\n".join(lines),
    }


async def answer_profile_chat_query(
    db: Session,
    owner_id: str,
    user_message: str,
    llm: LLMService | None = None,
) -> dict[str, Any]:
    """Answer user chat questions directly from their saved My Profile & My Insurance data."""
    profile = get_or_create_profile(db, owner_id)
    if not profile.share_with_ai:
        return {
            "content": (
                "Your **My Profile -> AI Access** privacy toggle is currently turned **Off**, so I am not reading your saved personal insurance records.\n\n"
                "You can turn **Share portfolio with COVACH AI** back on anytime inside **My Profile -> Personal Info**, or tell me what you'd like to discuss directly here."
            ),
            "rich_blocks": [],
            "follow_ups": ["Find health insurance for my family", "What is a deductible?"],
        }

    ctx = build_profile_context_for_chat(db, owner_id)
    ov: ProfileOverviewResponse = ctx["overview"]
    policies: list[UserPolicy] = ctx["policies"]
    family: list[UserFamilyMemberSchema] = ctx["family"]
    claims: list[UserClaim] = ctx["claims"]
    payments: list[PremiumPayment] = ctx["payments"]
    cur = ov.metrics["currency"]
    q_low = user_message.lower()

    if not policies and not family and not claims and not payments:
        return {
            "content": (
                "I checked your **My Profile / My Insurance** portfolio — you haven't added any policies, family members, or payment records yet.\n\n"
                "You can add your policies from **My Profile -> + Add Insurance** (either by uploading a policy PDF/image or entering details manually), "
                "or upload a policy document right here in chat!"
            ),
            "rich_blocks": [{"type": "upload_prompt", "tool": "policy_analyzer", "label": "Upload your policy PDF or image to inspect it here"}],
            "follow_ups": ["Find health insurance for my family", "What insurance should I consider first?"],
        }

    sections: list[str] = []
    name_prefix = f"Here is what I found in your saved **My Profile** ({profile.full_name})" if profile.full_name else "Here is what I found in your saved **My Insurance** portfolio"

    # Match specific query focus cleanly while giving complete accurate grounded numbers
    wants_money = any(w in q_low for w in ["money", "spend", "spending", "pay", "paying", "cost", "premium", "expense", "how much"])
    wants_family = any(w in q_low for w in ["family", "father", "mother", "spouse", "wife", "husband", "son", "daughter", "parents", "kid", "child", "dependant", "dependent", "covered"])
    wants_renewals = any(w in q_low for w in ["renew", "expir", "due date", "when", "upcoming"])
    wants_claims = any(w in q_low for w in ["claim", "settlement", "reimburse", "cashless"])
    wants_gaps = any(w in q_low for w in ["gap", "adequat", "enough", "sufficient", "insight", "risk", "overlap", "missing"])
    wants_waiting = any(w in q_low for w in ["waiting", "longest waiting", "ped"])
    wants_deductible = any(w in q_low for w in ["deductible", "highest deductible", "co-pay", "copay"])

    # Specific policy lookup if user mentions an insurer or policy name (strict word boundary matching)
    def _has_whole_phrase(phrase: str | None) -> bool:
        if not phrase or len(phrase.strip()) < 2:
            return False
        return bool(re.search(rf"\b{re.escape(phrase.strip().lower())}\b", q_low))

    matched_pols = [
        p for p in policies
        if _has_whole_phrase(p.policy_name)
        or _has_whole_phrase(p.insurer)
        or _has_whole_phrase(p.policy_number)
    ]

    if matched_pols:
        for p in matched_pols:
            prem = f"{format_money(p.premium_amount, p.currency)}/{p.payment_frequency}" if p.premium_amount is not None else "Not recorded"
            cov = format_money(p.sum_insured, p.currency) if p.sum_insured is not None else "Not recorded"
            excl_txt = "; ".join(p.exclusions_json[:3]) if p.exclusions_json else "None recorded"
            ben_txt = "; ".join(p.benefits_json[:3]) if p.benefits_json else "None recorded"
            sections.append(
                f"### {p.policy_name} ({p.insurer or 'Insurer N/A'})\n"
                f"- **Status:** {p.status.replace('_', ' ').title()} · **Source:** {p.verification_source.replace('_', ' ')}\n"
                f"- **Category & Scope:** {p.category.replace('_', ' ').title()} ({p.coverage_scope.replace('_', ' ')})\n"
                f"- **Coverage:** {cov} · **Premium:** {prem}\n"
                f"- **Renewal / Expiry:** {p.renewal_date or p.expiry_date or 'Not set'} · **Nominee:** {p.nominee or 'Not set'}\n"
                f"- **Insured Members:** {', '.join(p.insured_members_json or []) or 'None listed'}\n"
                f"- **Waiting Period / Deductible / Co-pay:** {p.waiting_periods or 'None'} | {format_money(p.deductible, p.currency) if p.deductible is not None else '₹0/Not set'} | {p.copayment or 'None'}\n"
                f"- **Key Benefits:** {ben_txt}\n"
                f"- **Key Exclusions:** {excl_txt}"
            )
    else:
        sections.append(f"### {name_prefix}")

        if wants_money or not (wants_family or wants_renewals or wants_claims or wants_gaps):
            sections.append(
                f"**Annualized Active Premium Spend:** {format_money(ov.metrics['total_annual_premium'], cur)}/yr "
                f"(approx. {format_money(ov.metrics['monthly_equivalent_premium'], cur)}/month across {ov.metrics['total_active_policies']} active/pending policies)."
                + (f"\n**Confirmed Paid Entries Recorded:** {format_money(ov.metrics['confirmed_paid_total'], cur)} across {len(payments)} payment record(s)." if payments else "\n*(No individual paid receipts recorded in Payment History yet — annualized cost is computed from your saved policy premiums.)*")
            )

        if not (wants_money or wants_family or wants_renewals or wants_claims or wants_gaps) or len(policies) <= 6:
            pol_lines = []
            for p in policies:
                prem = f"{format_money(p.premium_amount, p.currency)}/{p.payment_frequency}" if p.premium_amount is not None else "Premium N/A"
                cov = format_money(p.sum_insured, p.currency) if p.sum_insured is not None else "Cover N/A"
                pol_lines.append(
                    f"- **{p.policy_name}** (*{p.insurer or 'Insurer N/A'}*, {p.category.replace('_', ' ')}, {p.coverage_scope.replace('_', ' ')}) — "
                    f"Cover: **{cov}**, Premium: **{prem}**, Status: **{p.status.replace('_', ' ')}**"
                )
            sections.append("**Your Saved Policies:**\n" + "\n".join(pol_lines))

        if wants_family and family:
            fam_lines = []
            for m in family:
                if m.linked_policies:
                    pnames = ", ".join(lp["policy_name"] for lp in m.linked_policies)
                    fam_lines.append(f"- **{m.name}** ({m.relationship.title()}): covered under {pnames}")
                else:
                    fam_lines.append(f"- **{m.name}** ({m.relationship.title()}): **No linked policy identified**")
            sections.append("**Family Coverage Breakdown:**\n" + "\n".join(fam_lines) + f"\n*{ov.family_overview['shared_limit_note']}*")

        if wants_renewals:
            if ov.upcoming_renewals:
                ren_lines = [
                    f"- **{r['policy_name']}** (*{r['insurer'] or 'Insurer N/A'}*): **{r['renewal_date']}** ({r['countdown_label']})"
                    for r in ov.upcoming_renewals
                ]
                sections.append("**Upcoming Renewals:**\n" + "\n".join(ren_lines))
            else:
                sections.append("**Renewals:** No renewal or expiry dates are currently saved on your policies.")

        if wants_claims:
            if claims:
                clm_lines = [
                    f"- **{c.policy_name_snapshot or 'Policy Claim'}** ({c.claim_type}, ref `{c.claim_reference_number or 'N/A'}`): "
                    f"Status **{c.status.replace('_', ' ').title()}**, Amount **{format_money(c.claim_amount, c.currency)}**"
                    + (f", Settled **{format_money(c.settlement_amount, c.currency)}**" if c.settlement_amount is not None else "")
                    for c in claims
                ]
                sections.append("**Your Recorded Claims:**\n" + "\n".join(clm_lines))
            else:
                sections.append("**Claims:** You have no recorded claims in your profile.")

        if wants_waiting:
            def _waiting_months(wt: str) -> int:
                m = re.findall(r"(\d+)\s*(year|years|yr|yrs|month|months|mo)", (wt or "").lower())
                if not m:
                    return -1
                best = -1
                for num, unit in m:
                    months = int(num) * (12 if unit.startswith("y") else 1)
                    if months > best:
                        best = months
                return best

            ranked_w = sorted(policies, key=lambda p: _waiting_months(p.waiting_periods), reverse=True)
            w_lines = [
                f"- **{p.policy_name}** (*{p.insurer or 'Insurer N/A'}*): {p.waiting_periods or 'Not recorded in your saved policy'}"
                for p in ranked_w
            ]
            top_p = ranked_w[0]
            top_months = _waiting_months(top_p.waiting_periods)
            lead_w = (
                f"**Longest Saved Waiting Period:** **{top_p.policy_name}** ({top_p.waiting_periods})."
                if top_months > 0
                else "**Waiting Periods Across Saved Policies:** No numeric waiting period months recorded yet."
            )
            sections.append(f"{lead_w}\n" + "\n".join(w_lines))

        if wants_deductible:
            d_lines = [
                f"- **{p.policy_name}**: Deductible `{format_money(p.deductible, p.currency) if p.deductible is not None else 'Not set'}`, Co-pay `{p.copayment or 'Not set'}`"
                for p in sorted(policies, key=lambda x: x.deductible or -1, reverse=True)
            ]
            sections.append("**Deductibles & Co-Payments Across Your Policies:**\n" + "\n".join(d_lines))

        if wants_gaps:
            if ov.insights:
                ins_lines = [
                    f"- **[{i.classification.replace('_', ' ').upper()}] {i.title}:** {i.what_identified} *({i.recommended_action})*"
                    for i in ov.insights[:5]
                ]
                sections.append("**Protection Insights & Adequacy Analysis:**\n" + "\n".join(ins_lines))
            else:
                sections.append("**Protection Insights:** No obvious gaps or warnings flagged from your current records.")
            missing_ctx = []
            if not profile.annual_income_range and not profile.existing_liabilities:
                missing_ctx.append("annual income / liabilities (needed to check life cover adequacy)")
            if not family:
                missing_ctx.append("family members (needed to confirm who depends on your cover)")
            if missing_ctx:
                sections.append(
                    f"**Missing Info & Assumptions:** To assess full adequacy without guessing, share or add your {' and '.join(missing_ctx)} in **My Profile**."
                )

    # Optional conversational polish via LLM using ONLY verified ctx summary (respecting privacy flags)
    base_markdown = "\n\n".join(sections)
    if llm and profile.share_sensitive_with_external_llm:
        llm_reply = await llm.generate(
            "You are COVACH AI. Summarize ONLY the facts present in the user's saved insurance portfolio below. NEVER invent policies, amounts, dates, or claim outcomes.",
            f"User question: {user_message}\n\nVerified portfolio summary:\n{ctx['summary_text']}\n\nReply concisely and warmly.",
        )
        if llm_reply:
            base_markdown = llm_reply

    portfolio_card = {
        "metrics": ov.metrics,
        "policies": [serialize_policy(p).model_dump(mode="json") for p in policies[:6]],
        "renewals": ov.upcoming_renewals[:4],
        "family_overview": ov.family_overview,
        "insights_count": len(ov.insights),
    }

    return {
        "content": base_markdown,
        "rich_blocks": [{"type": "profile_portfolio", "data": portfolio_card}],
        "follow_ups": [
            "Check my family coverage",
            "What renewals are coming up?",
            "Find gaps in my coverage",
        ],
    }


def bump_owner_sync_rev(db: Session, owner_id: str) -> int:
    """Increment monotonic profile revision for cross-lambda serverless sync."""
    now_ms = int(time.time() * 1000)
    meta = db.get(ProfileSyncMeta, owner_id)
    if not meta:
        meta = ProfileSyncMeta(owner_id=owner_id, rev=now_ms)
        db.add(meta)
    else:
        meta.rev = max(now_ms, int(meta.rev or 0) + 1)
    db.commit()
    return int(meta.rev)


def _sign_snapshot_bytes(b64_payload: str) -> str:
    import os

    secret = (os.getenv("SNAPSHOT_SIGNING_SECRET") or get_settings().firebase_project_id or "covach-local-snapshot").encode("utf-8")
    return hmac.new(secret, b64_payload.encode("utf-8"), hashlib.sha256).hexdigest()


def export_signed_profile_snapshot(db: Session, owner_id: str) -> str:
    """Serialize & HMAC-sign owner's profile portfolio for serverless Lambda persistence."""
    meta = db.get(ProfileSyncMeta, owner_id)
    rev = int(meta.rev) if meta else int(time.time() * 1000)
    profile = db.get(UserProfile, owner_id)
    prefs = db.get(UserPreference, owner_id)
    policies = list(db.scalars(select(UserPolicy).where(UserPolicy.owner_id == owner_id)).all())
    family = list(db.scalars(select(UserFamilyMember).where(UserFamilyMember.owner_id == owner_id)).all())
    claims = list(db.scalars(select(UserClaim).where(UserClaim.owner_id == owner_id)).all())
    payments = list(db.scalars(select(PremiumPayment).where(PremiumPayment.owner_id == owner_id)).all())

    avatar = profile.avatar_url if profile and len(profile.avatar_url or "") < 400 else ""
    payload = {
        "o": owner_id,
        "r": rev,
        "pr": (
            {
                "fn": profile.full_name,
                "av": avatar,
                "dob": profile.date_of_birth,
                "g": profile.gender,
                "em": profile.email,
                "ev": profile.email_verified,
                "ph": profile.phone,
                "ct": profile.city,
                "st": profile.state,
                "co": profile.country,
                "cu": profile.preferred_currency,
                "oc": profile.occupation,
                "et": profile.employment_type,
                "ai": profile.annual_income_range,
                "mi": profile.monthly_income_range,
                "li": profile.existing_liabilities,
                "ln": profile.liabilities_notes,
                "ls": profile.lifestyle_info,
                "sm": profile.smoking_status,
                "md": profile.medical_disclosures,
                "pe": profile.pre_existing_conditions,
                "pb": profile.preferred_budget,
                "ip": list(profile.insurance_priorities_json or []),
                "sa": profile.share_with_ai,
                "ss": profile.share_sensitive_with_external_llm,
            }
            if profile
            else None
        ),
        "pf": (
            {
                "pc": list(prefs.preferred_categories_json or []),
                "pb": prefs.preferred_budget_annual,
                "cr": prefs.preferred_coverage_range,
                "pf": prefs.preferred_payment_frequency,
                "pl": prefs.preferred_language,
                "rp": prefs.risk_preference,
                "pi": prefs.preferred_insurer,
                "nr": prefs.notify_renewals,
                "np": prefs.notify_premium_due,
                "ni": prefs.notify_insights,
            }
            if prefs
            else None
        ),
        "po": [
            {
                "id": p.id,
                "pn": p.policy_name,
                "in": p.insurer,
                "ca": p.category,
                "nu": p.policy_number,
                "hn": p.policyholder_name,
                "im": list(p.insured_members_json or []),
                "cs": p.coverage_scope,
                "si": p.sum_insured,
                "cu": p.currency,
                "pa": p.premium_amount,
                "fq": p.payment_frequency,
                "sd": p.start_date,
                "ed": p.expiry_date,
                "rd": p.renewal_date,
                "pd": p.policy_duration,
                "ps": p.payment_status,
                "st": p.status,
                "vs": p.verification_source,
                "no": p.nominee,
                "di": p.document_id,
                "be": list(p.benefits_json or []),
                "ex": list(p.exclusions_json or []),
                "wp": p.waiting_periods,
                "de": p.deductible,
                "cp": p.copayment,
                "sl": p.sub_limits,
                "sc": p.special_conditions,
                "re": p.reminder_enabled,
                "nt": p.notes,
            }
            for p in policies
        ],
        "fm": [
            {
                "id": m.id,
                "na": m.name,
                "rl": m.relationship,
                "db": m.date_of_birth,
                "ag": m.age,
                "ct": m.contact_info,
                "nm": m.is_nominee,
                "nt": m.notes,
            }
            for m in family
        ],
        "cl": [
            {
                "id": c.id,
                "pi": c.policy_id,
                "pn": c.policy_name_snapshot,
                "in": c.insurer,
                "rf": c.claim_reference_number,
                "ct": c.claim_type,
                "am": c.claim_amount,
                "cu": c.currency,
                "sd": c.submission_date,
                "st": c.status,
                "ds": list(c.documents_submitted_json or []),
                "ic": c.insurer_communication,
                "sa": c.settlement_amount,
                "rr": c.rejection_reason,
                "cd": c.closure_date,
                "nt": c.notes,
            }
            for c in claims
        ],
        "py": [
            {
                "id": pay.id,
                "pi": pay.policy_id,
                "pn": pay.policy_name_snapshot,
                "in": pay.insurer,
                "ca": pay.category,
                "am": pay.amount,
                "cu": pay.currency,
                "pd": pay.payment_date,
                "dd": pay.due_date,
                "st": pay.status,
                "ie": pay.is_estimated,
                "rd": pay.receipt_document_id,
                "nt": pay.notes,
            }
            for pay in payments
        ],
    }
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    compressed = zlib.compress(raw, level=6)
    b64 = base64.urlsafe_b64encode(compressed).decode("ascii")
    return f"{b64}.{_sign_snapshot_bytes(b64)}"


def maybe_hydrate_from_signed_snapshot(db: Session, owner_id: str, token: str | None) -> bool:
    """Verify HMAC-signed snapshot header and hydrate missing/newer state into SQLite."""
    if not token or "." not in token:
        return False
    try:
        b64, sig = token.strip().split(".", 1)
        if not hmac.compare_digest(sig, _sign_snapshot_bytes(b64)):
            return False
        raw_compressed = base64.urlsafe_b64decode(b64.encode("ascii"))
        decomp = zlib.decompressobj()
        decompressed = decomp.decompress(raw_compressed, max_length=2 * 1024 * 1024)
        if decomp.unconsumed_tail:
            return False
        data = json.loads(decompressed.decode("utf-8"))
    except Exception:
        return False

    if data.get("o") != owner_id:
        return False
    snap_rev = int(data.get("r") or 0)
    meta = db.get(ProfileSyncMeta, owner_id)
    local_rev = int(meta.rev) if meta else 0
    if snap_rev <= local_rev:
        return False

    # Reconcile SQLite state for owner_id to match authoritative signed snapshot
    pr = data.get("pr")
    if pr is not None:
        row = get_or_create_profile(db, owner_id)
        row.full_name = pr.get("fn", "")
        if pr.get("av"):
            row.avatar_url = pr["av"]
        row.date_of_birth = pr.get("dob", "")
        row.gender = pr.get("g", "")
        row.email = pr.get("em", "")
        row.email_verified = bool(pr.get("ev", False))
        row.phone = pr.get("ph", "")
        row.city = pr.get("ct", "")
        row.state = pr.get("st", "")
        row.country = pr.get("co", "India")
        row.preferred_currency = pr.get("cu", "INR")
        row.occupation = pr.get("oc", "")
        row.employment_type = pr.get("et", "")
        row.annual_income_range = pr.get("ai", "")
        row.monthly_income_range = pr.get("mi", "")
        row.existing_liabilities = pr.get("li")
        row.liabilities_notes = pr.get("ln", "")
        row.lifestyle_info = pr.get("ls", "")
        row.smoking_status = pr.get("sm", "")
        row.medical_disclosures = pr.get("md", "")
        row.pre_existing_conditions = pr.get("pe", "")
        row.preferred_budget = pr.get("pb")
        row.insurance_priorities_json = list(pr.get("ip") or [])
        row.share_with_ai = bool(pr.get("sa", True))
        row.share_sensitive_with_external_llm = bool(pr.get("ss", False))

    pf = data.get("pf")
    if pf is not None:
        prow = get_or_create_preferences(db, owner_id)
        prow.preferred_categories_json = list(pf.get("pc") or [])
        prow.preferred_budget_annual = pf.get("pb")
        prow.preferred_coverage_range = pf.get("cr", "")
        prow.preferred_payment_frequency = pf.get("pf", "annual")
        prow.preferred_language = pf.get("pl", "en")
        prow.risk_preference = pf.get("rp", "balanced")
        prow.preferred_insurer = pf.get("pi", "")
        prow.notify_renewals = bool(pf.get("nr", True))
        prow.notify_premium_due = bool(pf.get("np", True))
        prow.notify_insights = bool(pf.get("ni", True))

    db.execute(delete(UserPolicy).where(UserPolicy.owner_id == owner_id))
    for p in data.get("po") or []:
        db.add(
            UserPolicy(
                id=p["id"],
                owner_id=owner_id,
                policy_name=p.get("pn", ""),
                insurer=p.get("in", ""),
                category=p.get("ca", "health"),
                policy_number=p.get("nu", ""),
                policyholder_name=p.get("hn", ""),
                insured_members_json=list(p.get("im") or []),
                coverage_scope=p.get("cs", "individual"),
                sum_insured=p.get("si"),
                currency=p.get("cu", "INR"),
                premium_amount=p.get("pa"),
                payment_frequency=p.get("fq", "annual"),
                start_date=p.get("sd", ""),
                expiry_date=p.get("ed", ""),
                renewal_date=p.get("rd", ""),
                policy_duration=p.get("pd", ""),
                payment_status=p.get("ps", "unknown"),
                status=p.get("st", "active"),
                verification_source=p.get("vs", "user_added"),
                nominee=p.get("no", ""),
                document_id=p.get("di"),
                benefits_json=list(p.get("be") or []),
                exclusions_json=list(p.get("ex") or []),
                waiting_periods=p.get("wp", ""),
                deductible=p.get("de"),
                copayment=p.get("cp", ""),
                sub_limits=p.get("sl", ""),
                special_conditions=p.get("sc", ""),
                reminder_enabled=bool(p.get("re", True)),
                notes=p.get("nt", ""),
            )
        )

    db.execute(delete(UserFamilyMember).where(UserFamilyMember.owner_id == owner_id))
    for m in data.get("fm") or []:
        db.add(
            UserFamilyMember(
                id=m["id"],
                owner_id=owner_id,
                name=m.get("na", ""),
                relationship=m.get("rl", "other"),
                date_of_birth=m.get("db", ""),
                age=m.get("ag"),
                contact_info=m.get("ct", ""),
                is_nominee=bool(m.get("nm", False)),
                notes=m.get("nt", ""),
            )
        )

    db.execute(delete(UserClaim).where(UserClaim.owner_id == owner_id))
    for c in data.get("cl") or []:
        db.add(
            UserClaim(
                id=c["id"],
                owner_id=owner_id,
                policy_id=c.get("pi"),
                policy_name_snapshot=c.get("pn", ""),
                insurer=c.get("in", ""),
                claim_reference_number=c.get("rf", ""),
                claim_type=c.get("ct", "reimbursement"),
                claim_amount=c.get("am"),
                currency=c.get("cu", "INR"),
                submission_date=c.get("sd", ""),
                status=c.get("st", "draft"),
                documents_submitted_json=list(c.get("ds") or []),
                insurer_communication=c.get("ic", ""),
                settlement_amount=c.get("sa"),
                rejection_reason=c.get("rr", ""),
                closure_date=c.get("cd", ""),
                notes=c.get("nt", ""),
            )
        )

    db.execute(delete(PremiumPayment).where(PremiumPayment.owner_id == owner_id))
    for pay in data.get("py") or []:
        db.add(
            PremiumPayment(
                id=pay["id"],
                owner_id=owner_id,
                policy_id=pay.get("pi"),
                policy_name_snapshot=pay.get("pn", ""),
                insurer=pay.get("in", ""),
                category=pay.get("ca", "health"),
                amount=float(pay.get("am") or 0),
                currency=pay.get("cu", "INR"),
                payment_date=pay.get("pd", ""),
                due_date=pay.get("dd", ""),
                status=pay.get("st", "paid"),
                is_estimated=bool(pay.get("ie", False)),
                receipt_document_id=pay.get("rd"),
                notes=pay.get("nt", ""),
            )
        )

    if not meta:
        db.add(ProfileSyncMeta(owner_id=owner_id, rev=snap_rev))
    else:
        meta.rev = snap_rev
    db.commit()
    return True
