"""Authenticated routes for Insurance Health Check, Policy Diff, What-If Simulator, Claim Assistant, and Red Flag Scanner."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes_auth import AuthUser, get_current_user
from app.database.db import get_db
from app.document_processing.policy_intel import (
    run_claim_assistant,
    run_insurance_health_check,
    run_policy_diff,
    run_red_flag_scanner,
    run_what_if_simulation,
)
from app.models.entities import FamilyProfile, PolicyDocument
from app.schemas.schemas import (
    ClaimAssistRequest,
    ClaimAssistResponse,
    FamilyProfileSchema,
    HealthCheckRequest,
    HealthCheckResponse,
    PolicyDiffRequest,
    PolicyDiffResponse,
    RedFlagRequest,
    RedFlagResponse,
    WhatIfSimulateRequest,
    WhatIfSimulateResponse,
)

router = APIRouter(prefix="/api/tools", tags=["policy-tools"])


def _verify_owned_docs(db: Session, doc_ids: list[str], owner_id: str) -> list[PolicyDocument]:
    if not doc_ids:
        return []
    docs = list(db.scalars(select(PolicyDocument).where(PolicyDocument.id.in_(doc_ids))).all())
    for d in docs:
        if d.owner_id != owner_id:
            raise HTTPException(status_code=403, detail="Access denied: Document belongs to another account.")
    return docs


@router.get("/family-profile", response_model=FamilyProfileSchema)
def get_family_profile(user: AuthUser = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(FamilyProfile, user.uid)
    if not row:
        return FamilyProfileSchema()
    return FamilyProfileSchema(
        user_age=row.user_age,
        spouse_age=row.spouse_age,
        parent_ages=list(row.parent_ages_json or []),
        children_count=row.children_count,
        dependents_count=row.dependents_count,
        annual_income=row.annual_income,
        city=row.city,
        has_vehicle=row.has_vehicle,
        notes=row.notes,
    )


@router.post("/family-profile", response_model=FamilyProfileSchema)
def save_family_profile(
    payload: FamilyProfileSchema,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(FamilyProfile, user.uid)
    if not row:
        row = FamilyProfile(id=user.uid)
        db.add(row)
    row.user_age = payload.user_age
    row.spouse_age = payload.spouse_age
    row.parent_ages_json = payload.parent_ages
    row.children_count = payload.children_count
    row.dependents_count = payload.dependents_count
    row.annual_income = payload.annual_income
    row.city = payload.city
    row.has_vehicle = payload.has_vehicle
    row.notes = payload.notes
    db.commit()
    return payload


@router.post("/health-check", response_model=HealthCheckResponse)
def health_check(
    payload: HealthCheckRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _verify_owned_docs(db, payload.document_ids, user.uid)
    save_family_profile(payload.profile, user=user, db=db)
    return run_insurance_health_check(db, payload.profile, payload.document_ids, strict_doc_ids=True, owner_id=user.uid)


@router.post("/policy-diff", response_model=PolicyDiffResponse)
def policy_diff(
    payload: PolicyDiffRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.document_a_id == payload.document_b_id:
        raise HTTPException(status_code=400, detail="Please select two different policy PDFs to compare.")
    doc_a = db.get(PolicyDocument, payload.document_a_id)
    doc_b = db.get(PolicyDocument, payload.document_b_id)
    if not doc_a or not doc_b:
        raise HTTPException(status_code=404, detail="One or both selected policy PDFs were not found.")
    if doc_a.owner_id != user.uid or doc_b.owner_id != user.uid:
        raise HTTPException(status_code=403, detail="Access denied: One or more documents belong to another account.")
    return run_policy_diff(db, doc_a, doc_b)


@router.post("/simulate", response_model=WhatIfSimulateResponse)
def simulate_what_if(
    payload: WhatIfSimulateRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_what_if_simulation(db, payload)


@router.post("/claim-assist", response_model=ClaimAssistResponse)
async def claim_assist(
    payload: ClaimAssistRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _verify_owned_docs(db, payload.document_ids, user.uid)
    return await run_claim_assistant(db, payload.question, payload.document_ids, owner_id=user.uid)


@router.post("/red-flags", response_model=RedFlagResponse)
def scan_red_flags(
    payload: RedFlagRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(PolicyDocument, payload.document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Policy PDF not found.")
    if doc.owner_id != user.uid:
        raise HTTPException(status_code=403, detail="Access denied: Document belongs to another account.")
    return run_red_flag_scanner(doc)
