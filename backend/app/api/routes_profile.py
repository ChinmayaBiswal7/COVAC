"""FastAPI routes for COVACH Personal Profile, My Insurance Portfolio, Family, Claims, Payments, Vault, and Insights."""

from __future__ import annotations

import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.routes_auth import get_current_owner_id, get_current_user
from app.config import get_settings
from app.database.db import get_db
from app.document_processing.pdf_rag import ingest_uploaded_document
from app.models.entities import (
    Conversation,
    FamilyProfile,
    PolicyDocument,
    PremiumPayment,
    RecommendationFeedback,
    SavedComparison,
    SavedPlan,
    TrackedPolicy,
    UserClaim,
    UserFamilyMember,
    UserPolicy,
    VaultDocument,
)
from app.services.storage_service import delete_private_file, load_private_file, store_private_file
from app.services.upload_security import validate_and_read_upload
from app.schemas.schemas import (
    ExtractedPolicyPreviewSchema,
    PremiumPaymentIn,
    PremiumPaymentSchema,
    ProfileOverviewResponse,
    ProtectionInsightItem,
    UpdateVaultDocumentRequest,
    UserClaimIn,
    UserClaimSchema,
    UserFamilyMemberIn,
    UserFamilyMemberSchema,
    UserPolicyIn,
    UserPolicySchema,
    UserPreferenceSchema,
    UserProfileSchema,
    VaultDocumentSchema,
)
from app.services.profile_service import (
    assert_no_payment_secrets,
    compute_dashboard_overview,
    extract_policy_fields_from_document,
    generate_protection_insights,
    get_or_create_preferences,
    get_or_create_profile,
    list_family_members_enriched,
    serialize_policy,
    serialize_preferences,
    serialize_profile,
)

router = APIRouter(prefix="/api/profile", tags=["profile"], dependencies=[Depends(get_current_user)])


def _require_owned(record: object | None, owner_id: str, label: str = "Record"):
    if not record:
        raise HTTPException(status_code=404, detail=f"{label} not found")
    rec_owner = getattr(record, "owner_id", None)
    if rec_owner != owner_id:
        raise HTTPException(status_code=403, detail=f"Access denied: {label} belongs to another profile")
    return record


# ---------------- OVERVIEW & INSIGHTS ----------------


@router.get("/overview", response_model=ProfileOverviewResponse)
def get_overview(request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    return compute_dashboard_overview(db, owner_id)


@router.get("/insights", response_model=list[ProtectionInsightItem])
def get_insights(request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    return generate_protection_insights(db, owner_id)


# ---------------- PERSONAL INFORMATION ----------------


@router.get("/personal", response_model=UserProfileSchema)
def get_personal_profile(request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    return serialize_profile(get_or_create_profile(db, owner_id))


def _safe_avatar_url(raw: str) -> str:
    val = (raw or "").strip()[:250000]
    if not val:
        return ""
    low = val.lower()
    if low.startswith("https://") or low.startswith("data:image/png;base64,") or low.startswith("data:image/jpeg;base64,") or low.startswith("data:image/webp;base64,"):
        return val
    raise HTTPException(
        status_code=400,
        detail="Avatar must be an https:// URL or a PNG/JPEG/WebP image data URI.",
    )


@router.put("/personal", response_model=UserProfileSchema)
def update_personal_profile(payload: UserProfileSchema, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    try:
        assert_no_payment_secrets(payload.liabilities_notes, payload.medical_disclosures)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    row = get_or_create_profile(db, owner_id)
    row.full_name = payload.full_name.strip()
    row.avatar_url = _safe_avatar_url(payload.avatar_url)
    row.date_of_birth = payload.date_of_birth.strip()
    row.gender = payload.gender.strip()
    # Keep verified flag intact unless email changed (never falsely claim verified email!)
    if payload.email.strip() != row.email:
        row.email_verified = False
    row.email = payload.email.strip()
    row.phone = payload.phone.strip()
    row.city = payload.city.strip()
    row.state = payload.state.strip()
    row.country = payload.country.strip() or "India"
    row.preferred_currency = payload.preferred_currency.strip() or "INR"
    row.occupation = payload.occupation.strip()
    row.employment_type = payload.employment_type.strip()
    row.annual_income_range = payload.annual_income_range.strip()
    row.monthly_income_range = payload.monthly_income_range.strip()
    row.existing_liabilities = payload.existing_liabilities
    row.liabilities_notes = payload.liabilities_notes.strip()
    row.lifestyle_info = payload.lifestyle_info.strip()
    row.smoking_status = payload.smoking_status.strip()
    row.medical_disclosures = payload.medical_disclosures.strip()
    row.pre_existing_conditions = payload.pre_existing_conditions.strip()
    row.preferred_budget = payload.preferred_budget
    row.insurance_priorities_json = list(payload.insurance_priorities or [])
    row.share_with_ai = payload.share_with_ai
    row.share_sensitive_with_external_llm = payload.share_sensitive_with_external_llm
    row.ai_consent_accepted = payload.ai_consent_accepted
    if payload.ai_consent_accepted and not row.ai_consent_at:
        from datetime import datetime, timezone

        row.ai_consent_at = datetime.now(timezone.utc).isoformat()
    elif not payload.ai_consent_accepted:
        row.ai_consent_at = ""
    db.commit()
    db.refresh(row)
    return serialize_profile(row)


# ---------------- POLICIES PORTFOLIO ----------------


@router.get("/policies", response_model=list[UserPolicySchema])
def list_policies(
    request: Request,
    category: str | None = None,
    status: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
):
    owner_id = get_current_owner_id(request)
    rows = list(
        db.scalars(select(UserPolicy).where(UserPolicy.owner_id == owner_id).order_by(UserPolicy.created_at.desc())).all()
    )
    if category and category != "all":
        rows = [r for r in rows if r.category == category]
    if status and status != "all":
        rows = [r for r in rows if r.status == status]
    if q and q.strip():
        needle = q.strip().lower()
        rows = [
            r
            for r in rows
            if needle in r.policy_name.lower()
            or needle in r.insurer.lower()
            or needle in r.policy_number.lower()
            or needle in r.nominee.lower()
        ]
    return [serialize_policy(r) for r in rows]


@router.post("/policies", response_model=UserPolicySchema)
def create_policy(payload: UserPolicyIn, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    if payload.document_id:
        _require_owned(db.get(PolicyDocument, payload.document_id), owner_id, "Linked document")
    # Never allow client to assert insurer_verified without authorized source
    ver_source = payload.verification_source
    if ver_source == "insurer_verified":
        ver_source = "user_added"

    row = UserPolicy(
        owner_id=owner_id,
        policy_name=payload.policy_name.strip(),
        insurer=payload.insurer.strip(),
        category=payload.category,
        policy_number=payload.policy_number.strip(),
        policyholder_name=payload.policyholder_name.strip(),
        insured_members_json=list(payload.insured_members or []),
        coverage_scope=payload.coverage_scope,
        sum_insured=payload.sum_insured,
        currency=payload.currency or "INR",
        premium_amount=payload.premium_amount,
        payment_frequency=payload.payment_frequency,
        start_date=payload.start_date.strip(),
        expiry_date=payload.expiry_date.strip(),
        renewal_date=payload.renewal_date.strip(),
        policy_duration=payload.policy_duration.strip(),
        payment_status=payload.payment_status,
        status=payload.status,
        verification_source=ver_source,
        nominee=payload.nominee.strip(),
        document_id=payload.document_id,
        benefits_json=list(payload.benefits or []),
        exclusions_json=list(payload.exclusions or []),
        waiting_periods=payload.waiting_periods.strip(),
        deductible=payload.deductible,
        copayment=payload.copayment.strip(),
        sub_limits=payload.sub_limits.strip(),
        special_conditions=payload.special_conditions.strip(),
        reminder_enabled=payload.reminder_enabled,
        notes=payload.notes.strip(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    # Link matching vault document automatically if document_id attached
    if payload.document_id:
        vdoc = db.scalar(
            select(VaultDocument).where(
                VaultDocument.owner_id == owner_id,
                VaultDocument.document_id == payload.document_id,
            )
        )
        if vdoc:
            vdoc.policy_id = row.id
            db.commit()

    return serialize_policy(row)


@router.patch("/policies/{policy_id}", response_model=UserPolicySchema)
def update_policy(policy_id: str, payload: UserPolicyIn, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = _require_owned(db.get(UserPolicy, policy_id), owner_id, "Policy")
    if payload.document_id:
        _require_owned(db.get(PolicyDocument, payload.document_id), owner_id, "Linked document")
    ver_source = row.verification_source if payload.verification_source == "insurer_verified" else payload.verification_source

    row.policy_name = payload.policy_name.strip()
    row.insurer = payload.insurer.strip()
    row.category = payload.category
    row.policy_number = payload.policy_number.strip()
    row.policyholder_name = payload.policyholder_name.strip()
    row.insured_members_json = list(payload.insured_members or [])
    row.coverage_scope = payload.coverage_scope
    row.sum_insured = payload.sum_insured
    row.currency = payload.currency or "INR"
    row.premium_amount = payload.premium_amount
    row.payment_frequency = payload.payment_frequency
    row.start_date = payload.start_date.strip()
    row.expiry_date = payload.expiry_date.strip()
    row.renewal_date = payload.renewal_date.strip()
    row.policy_duration = payload.policy_duration.strip()
    row.payment_status = payload.payment_status
    row.status = payload.status
    row.verification_source = ver_source
    row.nominee = payload.nominee.strip()
    row.document_id = payload.document_id
    row.benefits_json = list(payload.benefits or [])
    row.exclusions_json = list(payload.exclusions or [])
    row.waiting_periods = payload.waiting_periods.strip()
    row.deductible = payload.deductible
    row.copayment = payload.copayment.strip()
    row.sub_limits = payload.sub_limits.strip()
    row.special_conditions = payload.special_conditions.strip()
    row.reminder_enabled = payload.reminder_enabled
    row.notes = payload.notes.strip()
    db.commit()
    db.refresh(row)
    return serialize_policy(row)


@router.delete("/policies/{policy_id}")
def delete_policy(policy_id: str, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = _require_owned(db.get(UserPolicy, policy_id), owner_id, "Policy")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": policy_id}


@router.post("/policies/extract-from-document", response_model=ExtractedPolicyPreviewSchema)
async def extract_policy_preview(
    request: Request,
    file: UploadFile | None = File(default=None),
    document_id: str | None = Form(default=None),
    db: Session = Depends(get_db),
):
    """Upload a PDF/image or pass an existing vault document_id and extract candidate policy fields for user confirmation."""
    owner_id = get_current_owner_id(request)
    if file is not None:
        validated = await validate_and_read_upload(file)
        settings = get_settings()
        tmp_path = settings.uploads_dir / f"tmp_{uuid.uuid4().hex}{validated.extension}"
        tmp_path.write_bytes(validated.content)
        stored_ref = ""
        try:
            stored_ref = store_private_file(owner_id, validated.stored_filename, validated.content, validated.mime_type)
            doc = await ingest_uploaded_document(
                db, tmp_path, validated.original_filename, conversation_id=None, owner_id=owner_id
            )
            updated_sum = dict(doc.summary_json or {})
            updated_sum["_owner_id"] = owner_id
            updated_sum["sha256"] = validated.sha256
            updated_sum["stored_ref"] = stored_ref
            doc.summary_json = updated_sum
            doc.owner_id = owner_id
            preview = extract_policy_fields_from_document(doc)
            vault = VaultDocument(
                owner_id=owner_id,
                document_id=doc.id,
                filename=validated.original_filename,
                stored_filename=stored_ref,
                file_type=validated.mime_type,
                category="policy",
                document_kind=preview.detected_document_kind,
                processing_status="processed" if (doc.extracted_text or "").strip() else "needs_ocr",
                extraction_status="extracted" if (doc.extracted_text or "").strip() else "unverified",
                notes=preview.confidence_note,
            )
            db.add(vault)
            db.commit()
            return preview
        except HTTPException:
            if stored_ref:
                delete_private_file(owner_id, stored_ref)
            raise
        except Exception as exc:
            db.rollback()
            if stored_ref:
                delete_private_file(owner_id, stored_ref)
            raise HTTPException(status_code=422, detail="Could not extract policy fields from this document.") from exc
        finally:
            tmp_path.unlink(missing_ok=True)

    if document_id:
        doc = _require_owned(db.get(PolicyDocument, document_id), owner_id, "Document")
        return extract_policy_fields_from_document(doc)

    raise HTTPException(status_code=400, detail="Provide a file upload or document_id")


# ---------------- FAMILY & DEPENDANTS ----------------


@router.get("/family", response_model=list[UserFamilyMemberSchema])
def list_family(request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    return list_family_members_enriched(db, owner_id)


@router.post("/family", response_model=UserFamilyMemberSchema)
def add_family_member(payload: UserFamilyMemberIn, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = UserFamilyMember(
        owner_id=owner_id,
        name=payload.name.strip(),
        relationship=payload.relationship,
        date_of_birth=payload.date_of_birth.strip(),
        age=payload.age,
        contact_info=payload.contact_info.strip(),
        is_nominee=payload.is_nominee,
        notes=payload.notes.strip(),
    )
    db.add(row)
    db.commit()
    enriched = [m for m in list_family_members_enriched(db, owner_id) if m.id == row.id]
    return enriched[0]


@router.patch("/family/{member_id}", response_model=UserFamilyMemberSchema)
def update_family_member(member_id: str, payload: UserFamilyMemberIn, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = _require_owned(db.get(UserFamilyMember, member_id), owner_id, "Family member")
    row.name = payload.name.strip()
    row.relationship = payload.relationship
    row.date_of_birth = payload.date_of_birth.strip()
    row.age = payload.age
    row.contact_info = payload.contact_info.strip()
    row.is_nominee = payload.is_nominee
    row.notes = payload.notes.strip()
    db.commit()
    enriched = [m for m in list_family_members_enriched(db, owner_id) if m.id == row.id]
    return enriched[0]


@router.delete("/family/{member_id}")
def delete_family_member(member_id: str, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = _require_owned(db.get(UserFamilyMember, member_id), owner_id, "Family member")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": member_id}


# ---------------- CLAIMS HISTORY ----------------


def _serialize_claim(c: UserClaim) -> UserClaimSchema:
    return UserClaimSchema(
        id=c.id,
        owner_id=c.owner_id,
        policy_id=c.policy_id,
        policy_name_snapshot=c.policy_name_snapshot,
        insurer=c.insurer,
        claim_reference_number=c.claim_reference_number,
        claim_type=c.claim_type,  # type: ignore[arg-type]
        claim_amount=c.claim_amount,
        currency=c.currency or "INR",
        submission_date=c.submission_date,
        status=c.status,  # type: ignore[arg-type]
        documents_submitted=list(c.documents_submitted_json or []),
        insurer_communication=c.insurer_communication,
        settlement_amount=c.settlement_amount,
        rejection_reason=c.rejection_reason,
        closure_date=c.closure_date,
        notes=c.notes,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


@router.get("/claims", response_model=list[UserClaimSchema])
def list_claims(request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    rows = list(db.scalars(select(UserClaim).where(UserClaim.owner_id == owner_id).order_by(UserClaim.created_at.desc())).all())
    return [_serialize_claim(r) for r in rows]


@router.post("/claims", response_model=UserClaimSchema)
def add_claim(payload: UserClaimIn, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    pname = payload.policy_name_snapshot.strip()
    insurer = payload.insurer.strip()
    if payload.policy_id:
        pol = _require_owned(db.get(UserPolicy, payload.policy_id), owner_id, "Linked policy")
        pname = pname or pol.policy_name
        insurer = insurer or pol.insurer

    row = UserClaim(
        owner_id=owner_id,
        policy_id=payload.policy_id,
        policy_name_snapshot=pname,
        insurer=insurer,
        claim_reference_number=payload.claim_reference_number.strip(),
        claim_type=payload.claim_type,
        claim_amount=payload.claim_amount,
        currency=payload.currency or "INR",
        submission_date=payload.submission_date.strip(),
        status=payload.status,
        documents_submitted_json=list(payload.documents_submitted or []),
        insurer_communication=payload.insurer_communication.strip(),
        settlement_amount=payload.settlement_amount,
        rejection_reason=payload.rejection_reason.strip(),
        closure_date=payload.closure_date.strip(),
        notes=payload.notes.strip(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_claim(row)


@router.patch("/claims/{claim_id}", response_model=UserClaimSchema)
def update_claim(claim_id: str, payload: UserClaimIn, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = _require_owned(db.get(UserClaim, claim_id), owner_id, "Claim")
    if payload.policy_id:
        _require_owned(db.get(UserPolicy, payload.policy_id), owner_id, "Linked policy")
    row.policy_id = payload.policy_id
    row.policy_name_snapshot = payload.policy_name_snapshot.strip()
    row.insurer = payload.insurer.strip()
    row.claim_reference_number = payload.claim_reference_number.strip()
    row.claim_type = payload.claim_type
    row.claim_amount = payload.claim_amount
    row.currency = payload.currency or "INR"
    row.submission_date = payload.submission_date.strip()
    row.status = payload.status
    row.documents_submitted_json = list(payload.documents_submitted or [])
    row.insurer_communication = payload.insurer_communication.strip()
    row.settlement_amount = payload.settlement_amount
    row.rejection_reason = payload.rejection_reason.strip()
    row.closure_date = payload.closure_date.strip()
    row.notes = payload.notes.strip()
    db.commit()
    db.refresh(row)
    return _serialize_claim(row)


@router.delete("/claims/{claim_id}")
def delete_claim(claim_id: str, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = _require_owned(db.get(UserClaim, claim_id), owner_id, "Claim")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": claim_id}


# ---------------- PREMIUM PAYMENTS ----------------


def _serialize_payment(p: PremiumPayment) -> PremiumPaymentSchema:
    return PremiumPaymentSchema(
        id=p.id,
        owner_id=p.owner_id,
        policy_id=p.policy_id,
        policy_name_snapshot=p.policy_name_snapshot,
        insurer=p.insurer,
        category=p.category,  # type: ignore[arg-type]
        amount=p.amount,
        currency=p.currency or "INR",
        payment_date=p.payment_date,
        due_date=p.due_date,
        status=p.status,  # type: ignore[arg-type]
        is_estimated=p.is_estimated,
        receipt_document_id=p.receipt_document_id,
        notes=p.notes,
        created_at=p.created_at,
    )


@router.get("/payments", response_model=list[PremiumPaymentSchema])
def list_payments(
    request: Request,
    category: str | None = None,
    insurer: str | None = None,
    year: str | None = None,
    month: str | None = None,
    db: Session = Depends(get_db),
):
    owner_id = get_current_owner_id(request)
    rows = list(
        db.scalars(select(PremiumPayment).where(PremiumPayment.owner_id == owner_id).order_by(PremiumPayment.created_at.desc())).all()
    )
    if category and category != "all":
        rows = [r for r in rows if r.category == category]
    if insurer and insurer != "all":
        rows = [r for r in rows if r.insurer.lower() == insurer.lower()]
    if year and year != "all":
        rows = [r for r in rows if (r.payment_date or r.due_date).startswith(year)]
    if month and month != "all":
        m_pad = month.zfill(2)
        rows = [
            r
            for r in rows
            if len(r.payment_date or r.due_date) >= 7 and (r.payment_date or r.due_date)[5:7] == m_pad
        ]
    return [_serialize_payment(r) for r in rows]


@router.post("/payments", response_model=PremiumPaymentSchema)
def add_payment(payload: PremiumPaymentIn, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    try:
        assert_no_payment_secrets(payload.notes, payload.policy_name_snapshot)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    pname = payload.policy_name_snapshot.strip()
    insurer = payload.insurer.strip()
    cat = payload.category
    if payload.policy_id:
        pol = _require_owned(db.get(UserPolicy, payload.policy_id), owner_id, "Linked policy")
        pname = pname or pol.policy_name
        insurer = insurer or pol.insurer
        cat = pol.category  # type: ignore[assignment]
    if payload.receipt_document_id:
        _require_owned(db.get(PolicyDocument, payload.receipt_document_id), owner_id, "Receipt document")

    row = PremiumPayment(
        owner_id=owner_id,
        policy_id=payload.policy_id,
        policy_name_snapshot=pname,
        insurer=insurer,
        category=cat,
        amount=payload.amount,
        currency=payload.currency or "INR",
        payment_date=payload.payment_date.strip(),
        due_date=payload.due_date.strip(),
        status=payload.status,
        is_estimated=payload.is_estimated,
        receipt_document_id=payload.receipt_document_id,
        notes=payload.notes.strip(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_payment(row)


@router.delete("/payments/{payment_id}")
def delete_payment(payment_id: str, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = _require_owned(db.get(PremiumPayment, payment_id), owner_id, "Payment record")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": payment_id}


# ---------------- DOCUMENT VAULT (PRIVATE ACCESS CONTROLLED) ----------------


def _serialize_vault_doc(v: VaultDocument, db: Session) -> VaultDocumentSchema:
    from app.api.routes_documents import _public_summary

    pol = db.get(UserPolicy, v.policy_id) if v.policy_id else None
    pdoc = db.get(PolicyDocument, v.document_id)
    return VaultDocumentSchema(
        id=v.id,
        owner_id=v.owner_id,
        document_id=v.document_id,
        filename=v.filename,
        file_type=v.file_type,
        category=v.category,  # type: ignore[arg-type]
        document_kind=v.document_kind,  # type: ignore[arg-type]
        policy_id=v.policy_id,
        policy_name=pol.policy_name if pol else None,
        processing_status=v.processing_status,
        extraction_status=v.extraction_status,
        notes=v.notes,
        summary=_public_summary(pdoc.summary_json) if pdoc else {},
        uploaded_at=v.uploaded_at,
    )


@router.get("/documents", response_model=list[VaultDocumentSchema])
def list_vault_documents(request: Request, category: str | None = None, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    rows = list(
        db.scalars(select(VaultDocument).where(VaultDocument.owner_id == owner_id).order_by(VaultDocument.uploaded_at.desc())).all()
    )
    if category and category != "all":
        rows = [r for r in rows if r.category == category]
    return [_serialize_vault_doc(r, db) for r in rows]


@router.post("/documents/upload", response_model=VaultDocumentSchema)
async def upload_vault_document(
    request: Request,
    file: UploadFile = File(...),
    category: str = Form(default="policy"),
    document_kind: str = Form(default="policy_document"),
    policy_id: str | None = Form(default=None),
    notes: str = Form(default=""),
    db: Session = Depends(get_db),
):
    owner_id = get_current_owner_id(request)
    if policy_id:
        _require_owned(db.get(UserPolicy, policy_id), owner_id, "Linked policy")

    validated = await validate_and_read_upload(file)
    settings = get_settings()
    tmp_path = settings.uploads_dir / f"tmp_{uuid.uuid4().hex}{validated.extension}"
    tmp_path.write_bytes(validated.content)
    stored_ref = ""
    try:
        stored_ref = store_private_file(owner_id, validated.stored_filename, validated.content, validated.mime_type)
        doc = await ingest_uploaded_document(
            db, tmp_path, validated.original_filename, conversation_id=None, owner_id=owner_id
        )
        updated_sum = dict(doc.summary_json or {})
        updated_sum["_owner_id"] = owner_id
        updated_sum["sha256"] = validated.sha256
        updated_sum["stored_ref"] = stored_ref
        doc.summary_json = updated_sum
        doc.owner_id = owner_id
        has_text = bool((doc.extracted_text or "").strip())
        vault = VaultDocument(
            owner_id=owner_id,
            document_id=doc.id,
            filename=validated.original_filename,
            stored_filename=stored_ref,
            file_type=validated.mime_type,
            category=category if category in {"policy", "receipt", "claim", "medical", "identity", "other"} else "other",
            document_kind=document_kind if document_kind in {"policy_document", "quotation", "proposal", "brochure", "receipt", "claim_doc", "other"} else "other",
            policy_id=policy_id or None,
            processing_status="processed" if has_text else "needs_ocr",
            extraction_status="extracted" if has_text else "unverified",
            notes=notes.strip(),
        )
        db.add(vault)
        db.commit()
        db.refresh(vault)
        return _serialize_vault_doc(vault, db)
    except HTTPException:
        if stored_ref:
            delete_private_file(owner_id, stored_ref)
        raise
    except Exception as exc:
        db.rollback()
        if stored_ref:
            delete_private_file(owner_id, stored_ref)
        raise HTTPException(status_code=422, detail="Could not parse the uploaded vault document.") from exc
    finally:
        tmp_path.unlink(missing_ok=True)


@router.patch("/documents/{vault_id}", response_model=VaultDocumentSchema)
def update_vault_document(vault_id: str, payload: UpdateVaultDocumentRequest, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = _require_owned(db.get(VaultDocument, vault_id), owner_id, "Document")
    if payload.filename is not None:
        row.filename = payload.filename.strip()
    if payload.category is not None:
        row.category = payload.category
    if payload.document_kind is not None:
        row.document_kind = payload.document_kind
    if payload.policy_id is not None:
        if payload.policy_id:
            _require_owned(db.get(UserPolicy, payload.policy_id), owner_id, "Linked policy")
        row.policy_id = payload.policy_id or None
    if payload.notes is not None:
        row.notes = payload.notes.strip()
    db.commit()
    db.refresh(row)
    return _serialize_vault_doc(row, db)


@router.get("/documents/{vault_id}/download")
def download_vault_document(vault_id: str, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = _require_owned(db.get(VaultDocument, vault_id), owner_id, "Document")
    if not row.stored_filename:
        raise HTTPException(status_code=404, detail="Original binary file is no longer available on this server.")
    raw = load_private_file(owner_id, row.stored_filename)
    if raw is None:
        raise HTTPException(status_code=404, detail="Stored file not found.")
    from app.api.routes_documents import safe_content_disposition

    return Response(
        content=raw,
        media_type=row.file_type or "application/octet-stream",
        headers={"Content-Disposition": safe_content_disposition(row.filename)},
    )


@router.delete("/documents/{vault_id}")
def delete_vault_document(vault_id: str, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = _require_owned(db.get(VaultDocument, vault_id), owner_id, "Document")
    if row.stored_filename:
        delete_private_file(owner_id, row.stored_filename)
    doc_id = row.document_id
    db.delete(row)
    # Remove underlying extracted PolicyDocument PII if owned and not referenced by any other vault row
    if doc_id:
        remaining = db.scalar(
            select(VaultDocument).where(VaultDocument.document_id == doc_id, VaultDocument.id != vault_id)
        )
        if not remaining:
            pdoc = db.get(PolicyDocument, doc_id)
            if pdoc and pdoc.owner_id == owner_id:
                pdoc_ref = str((pdoc.summary_json or {}).get("stored_ref") or "")
                if pdoc_ref and pdoc_ref != row.stored_filename:
                    delete_private_file(owner_id, pdoc_ref)
                db.delete(pdoc)
    db.commit()
    return {"deleted": True, "id": vault_id}


# ---------------- PREFERENCES ----------------


@router.get("/preferences", response_model=UserPreferenceSchema)
def get_preferences(request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    return serialize_preferences(get_or_create_preferences(db, owner_id))


@router.put("/preferences", response_model=UserPreferenceSchema)
def update_preferences(payload: UserPreferenceSchema, request: Request, db: Session = Depends(get_db)):
    owner_id = get_current_owner_id(request)
    row = get_or_create_preferences(db, owner_id)
    row.preferred_categories_json = list(payload.preferred_categories or [])
    row.preferred_budget_annual = payload.preferred_budget_annual
    row.preferred_coverage_range = payload.preferred_coverage_range.strip()
    row.preferred_payment_frequency = payload.preferred_payment_frequency
    row.preferred_language = payload.preferred_language.strip() or "en"
    row.risk_preference = payload.risk_preference
    row.preferred_insurer = payload.preferred_insurer.strip()
    row.notify_renewals = payload.notify_renewals
    row.notify_premium_due = payload.notify_premium_due
    row.notify_insights = payload.notify_insights
    db.commit()
    db.refresh(row)
    return serialize_preferences(row)


@router.get("/export")
def export_my_data(request: Request, db: Session = Depends(get_db)):
    """Export all user-owned profile, policies, family, claims, payments, conversations, and vault metadata."""
    owner_id = get_current_owner_id(request)
    profile = serialize_profile(get_or_create_profile(db, owner_id)).model_dump(mode="json")
    policies = [serialize_policy(p).model_dump(mode="json") for p in db.scalars(select(UserPolicy).where(UserPolicy.owner_id == owner_id)).all()]
    family = [m.model_dump(mode="json") for m in list_family_members_enriched(db, owner_id)]
    claims = [
        {
            "id": c.id,
            "policy_id": c.policy_id,
            "insurer": c.insurer,
            "claim_type": c.claim_type,
            "claim_amount": c.claim_amount,
            "status": c.status,
            "submission_date": c.submission_date,
        }
        for c in db.scalars(select(UserClaim).where(UserClaim.owner_id == owner_id)).all()
    ]
    payments = [
        {
            "id": p.id,
            "policy_id": p.policy_id,
            "amount": p.amount,
            "currency": p.currency,
            "payment_date": p.payment_date,
            "status": p.status,
        }
        for p in db.scalars(select(PremiumPayment).where(PremiumPayment.owner_id == owner_id)).all()
    ]
    documents = [
        {"id": v.id, "document_id": v.document_id, "filename": v.filename, "category": v.category}
        for v in db.scalars(select(VaultDocument).where(VaultDocument.owner_id == owner_id)).all()
    ]
    conversations = [
        {"id": cv.id, "title": cv.title, "message_count": len(cv.messages)}
        for cv in db.scalars(select(Conversation).where(Conversation.owner_id == owner_id)).all()
    ]
    return {
        "owner_id": owner_id,
        "profile": profile,
        "policies": policies,
        "family": family,
        "claims": claims,
        "payments": payments,
        "documents": documents,
        "conversations": conversations,
    }


@router.delete("/account")
def delete_all_profile_data(request: Request, db: Session = Depends(get_db)):
    """Erase all saved personal profile, policies, family, claims, payments, conversations, and vault files for this owner."""
    owner_id = get_current_owner_id(request)
    vault_rows = list(db.scalars(select(VaultDocument).where(VaultDocument.owner_id == owner_id)).all())
    for vr in vault_rows:
        if vr.stored_filename:
            delete_private_file(owner_id, vr.stored_filename)

    doc_rows = list(db.scalars(select(PolicyDocument).where(PolicyDocument.owner_id == owner_id)).all())
    for dr in doc_rows:
        ref = str((dr.summary_json or {}).get("stored_ref") or "")
        if ref:
            delete_private_file(owner_id, ref)
        db.delete(dr)

    db.execute(delete(VaultDocument).where(VaultDocument.owner_id == owner_id))
    db.execute(delete(PremiumPayment).where(PremiumPayment.owner_id == owner_id))
    db.execute(delete(UserClaim).where(UserClaim.owner_id == owner_id))
    db.execute(delete(UserFamilyMember).where(UserFamilyMember.owner_id == owner_id))
    db.execute(delete(UserPolicy).where(UserPolicy.owner_id == owner_id))
    db.execute(delete(Conversation).where(Conversation.owner_id == owner_id))
    db.execute(delete(SavedPlan).where(SavedPlan.owner_id == owner_id))
    db.execute(delete(SavedComparison).where(SavedComparison.owner_id == owner_id))
    db.execute(delete(RecommendationFeedback).where(RecommendationFeedback.owner_id == owner_id))
    db.execute(delete(TrackedPolicy).where(TrackedPolicy.owner_id == owner_id))
    db.execute(delete(FamilyProfile).where(FamilyProfile.id == owner_id))
    from app.models.entities import PrivateFileBlob, ProfileSyncMeta, UserPreference, UserProfile

    db.execute(delete(PrivateFileBlob).where(PrivateFileBlob.owner_id == owner_id))
    db.execute(delete(UserPreference).where(UserPreference.id == owner_id))
    db.execute(delete(UserProfile).where(UserProfile.id == owner_id))
    db.execute(delete(ProfileSyncMeta).where(ProfileSyncMeta.owner_id == owner_id))
    db.commit()
    return {"deleted": True, "owner_id": owner_id}
