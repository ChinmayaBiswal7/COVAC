"""Plan comparison, saved plans, and saved comparisons endpoints scoped by user.uid."""

from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes_auth import AuthUser, get_current_user
from app.database.db import get_db
from app.models.entities import InsurancePlan, SavedComparison, SavedPlan
from app.recommendations.engine import compare_plans
from app.schemas.schemas import (
    ComparePlansRequest,
    ComparisonResultSchema,
    SaveComparisonRequest,
    SavePlanRequest,
    SavedComparisonSchema,
    SavedPlanSchema,
)
from app.services.chat_service import list_saved_comparisons, list_saved_plans

router = APIRouter(prefix="/api", tags=["comparisons"])


@router.post("/compare", response_model=ComparisonResultSchema)
def compare_selected_plans(
    payload: ComparePlansRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return compare_plans(db, payload.plan_ids)


@router.get("/saved/plans", response_model=list[SavedPlanSchema])
def get_saved_plans(user: AuthUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return list_saved_plans(db, owner_id=user.uid)


@router.post("/saved/plans")
def save_plan(
    payload: SavePlanRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.get(InsurancePlan, payload.plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    existing = db.scalar(
        select(SavedPlan).where(SavedPlan.owner_id == user.uid, SavedPlan.plan_id == payload.plan_id)
    )
    if existing:
        existing.notes = payload.notes or existing.notes
        db.commit()
        return {"id": existing.id, "saved": True}
    sp = SavedPlan(
        id=f"sp_{uuid.uuid4().hex[:10]}",
        owner_id=user.uid,
        plan_id=payload.plan_id,
        notes=payload.notes,
    )
    db.add(sp)
    db.commit()
    return {"id": sp.id, "saved": True}


@router.delete("/saved/plans/{plan_id}")
def remove_saved_plan(
    plan_id: str,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(SavedPlan).where(SavedPlan.owner_id == user.uid, SavedPlan.plan_id == plan_id)
    )
    if not existing:
        raise HTTPException(status_code=404, detail="Saved plan not found")
    db.delete(existing)
    db.commit()
    return {"deleted": True}


@router.get("/saved/comparisons", response_model=list[SavedComparisonSchema])
def get_saved_comparisons(user: AuthUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return list_saved_comparisons(db, owner_id=user.uid)


@router.post("/saved/comparisons")
def create_saved_comparison(
    payload: SaveComparisonRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    summary = payload.ai_summary
    if not summary:
        comp = compare_plans(db, payload.plan_ids)
        summary = comp.ai_summary if hasattr(comp, "ai_summary") else comp.ai_explanation
    sc = SavedComparison(
        id=f"cmp_{uuid.uuid4().hex[:10]}",
        owner_id=user.uid,
        title=payload.title,
        plan_ids_json=payload.plan_ids,
        notes=payload.notes,
        ai_summary=summary,
    )
    db.add(sc)
    db.commit()
    return {"id": sc.id, "saved": True}


@router.delete("/saved/comparisons/{comparison_id}")
def delete_saved_comparison(
    comparison_id: str,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sc = db.get(SavedComparison, comparison_id)
    if not sc:
        raise HTTPException(status_code=404, detail="Saved comparison not found")
    if sc.owner_id != user.uid:
        raise HTTPException(status_code=403, detail="Access denied: Comparison belongs to another account")
    db.delete(sc)
    db.commit()
    return {"deleted": True}
