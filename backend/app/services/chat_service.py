"""Conversation, message, saved plans, and saved comparisons persistence service scoped by owner_id."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import (
    Conversation,
    InsurancePlan,
    Message,
    RecommendationFeedback,
    SavedComparison,
    SavedPlan,
)
from app.recommendations.engine import plan_to_schema
from app.schemas.schemas import (
    ConversationDetailSchema,
    ConversationSummarySchema,
    MessageSchema,
    RecommendedPlanCard,
    SavedComparisonSchema,
    SavedPlanSchema,
    UserRequirements,
)


def create_conversation(db: Session, title: str = "New Insurance Chat", owner_id: str = "default") -> Conversation:
    conv = Conversation(
        id=f"conv_{uuid.uuid4().hex[:12]}",
        owner_id=owner_id,
        title=title,
        requirements_json=UserRequirements().model_dump(),
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def get_or_create_conversation(
    db: Session, conversation_id: str | None, owner_id: str = "default"
) -> Conversation:
    if conversation_id:
        existing = db.get(Conversation, conversation_id)
        if existing:
            if existing.owner_id != owner_id:
                from fastapi import HTTPException

                raise HTTPException(status_code=403, detail="Access denied: Conversation belongs to another user")
            return existing
    return create_conversation(db, owner_id=owner_id)


def conversation_to_summary(conv: Conversation) -> ConversationSummarySchema:
    req = UserRequirements(**(conv.requirements_json or {}))
    return ConversationSummarySchema(
        id=conv.id,
        title=conv.title,
        active_category=conv.active_category,
        requirements=req,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=len(conv.messages),
    )


def conversation_to_detail(conv: Conversation) -> ConversationDetailSchema:
    req = UserRequirements(**(conv.requirements_json or {}))
    msgs = [
        MessageSchema(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,  # type: ignore[arg-type]
            content=m.content,
            recommendations=[RecommendedPlanCard(**r) for r in (m.recommendations_json or [])] or None,
            follow_ups=list(m.follow_ups_json or []),
            metadata=dict(m.metadata_json or {}),
            created_at=m.created_at,
        )
        for m in conv.messages
    ]
    return ConversationDetailSchema(
        id=conv.id,
        title=conv.title,
        active_category=conv.active_category,
        requirements=req,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=len(msgs),
        messages=msgs,
    )


def add_message(
    db: Session,
    conv: Conversation,
    role: str,
    content: str,
    recommendations: list[RecommendedPlanCard] | None = None,
    follow_ups: list[str] | None = None,
    metadata: dict | None = None,
) -> Message:
    msg = Message(
        id=f"msg_{uuid.uuid4().hex[:12]}",
        conversation_id=conv.id,
        role=role,
        content=content,
        recommendations_json=[r.model_dump() for r in recommendations] if recommendations else None,
        follow_ups_json=follow_ups or [],
        metadata_json=metadata or {},
    )
    db.add(msg)
    conv.updated_at = datetime.now(timezone.utc)
    if conv.title == "New Insurance Chat" and role == "user":
        clean = content.strip().replace("\n", " ")
        conv.title = (clean[:56] + "...") if len(clean) > 56 else clean
    db.commit()
    db.refresh(msg)
    return msg


def list_saved_plans(db: Session, owner_id: str = "default") -> list[SavedPlanSchema]:
    rows = list(
        db.scalars(
            select(SavedPlan).where(SavedPlan.owner_id == owner_id).order_by(SavedPlan.saved_at.desc())
        ).all()
    )
    if not rows:
        return []
    plan_ids = list({sp.plan_id for sp in rows})
    plans = list(db.scalars(select(InsurancePlan).where(InsurancePlan.plan_id.in_(plan_ids))).all())
    pmap = {p.plan_id: plan_to_schema(p) for p in plans}
    return [
        SavedPlanSchema(id=sp.id, plan=pmap[sp.plan_id], notes=sp.notes, saved_at=sp.saved_at)
        for sp in rows
        if sp.plan_id in pmap
    ]


def list_saved_comparisons(db: Session, owner_id: str = "default") -> list[SavedComparisonSchema]:
    rows = list(
        db.scalars(
            select(SavedComparison)
            .where(SavedComparison.owner_id == owner_id)
            .order_by(SavedComparison.created_at.desc())
        ).all()
    )
    if not rows:
        return []
    all_ids = list({pid for sc in rows for pid in (sc.plan_ids_json or [])})
    pmap: dict = {}
    if all_ids:
        plans = list(db.scalars(select(InsurancePlan).where(InsurancePlan.plan_id.in_(all_ids))).all())
        pmap = {p.plan_id: plan_to_schema(p) for p in plans}
    return [
        SavedComparisonSchema(
            id=sc.id,
            title=sc.title,
            plans=[pmap[pid] for pid in (sc.plan_ids_json or []) if pid in pmap],
            notes=sc.notes,
            ai_summary=sc.ai_summary,
            created_at=sc.created_at,
        )
        for sc in rows
    ]


def save_feedback(
    db: Session,
    rating: int,
    owner_id: str = "default",
    conversation_id: str | None = None,
    message_id: str | None = None,
    plan_id: str | None = None,
    comment: str = "",
) -> RecommendationFeedback:
    fb = RecommendationFeedback(
        id=f"fb_{uuid.uuid4().hex[:12]}",
        owner_id=owner_id,
        conversation_id=conversation_id,
        message_id=message_id,
        plan_id=plan_id,
        rating=rating,
        comment=comment,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return fb
