"""Authenticated chat, SSE streaming, conversation history, and feedback endpoints scoped by user.uid."""

from __future__ import annotations

import asyncio
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.orchestrator import CovachOrchestrator
from app.api.routes_auth import AuthUser, get_current_user
from app.config import get_settings
from app.database.db import get_db
from app.models.entities import Conversation, PolicyDocument
from app.schemas.schemas import (
    ChatRequest,
    ConversationDetailSchema,
    ConversationSummarySchema,
    FeedbackRequest,
    MessageSchema,
    UpdateRequirementsRequest,
    UserRequirements,
)
from app.services.chat_service import (
    add_message,
    conversation_to_detail,
    conversation_to_summary,
    create_conversation,
    get_or_create_conversation,
    save_feedback,
)
from app.services.rate_limit import rate_limiter

router = APIRouter(prefix="/api", tags=["chat"])
orchestrator = CovachOrchestrator()


def _enforce_chat_limits(message: str, user: AuthUser) -> None:
    settings = get_settings()
    if len(message or "") > settings.max_chat_chars:
        raise HTTPException(
            status_code=400,
            detail=f"Message exceeds maximum allowed length of {settings.max_chat_chars} characters.",
        )
    allowed, _remaining = rate_limiter.consume_daily_quota(user.uid, settings.daily_ai_limit_per_user)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Daily AI message quota ({settings.daily_ai_limit_per_user}/day) reached. Please try again tomorrow.",
        )


@router.get("/conversations", response_model=list[ConversationSummarySchema])
def list_conversations(
    q: str | None = Query(default=None),
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Conversation)
        .where(Conversation.owner_id == user.uid)
        .order_by(Conversation.updated_at.desc())
    )
    convs = list(db.scalars(stmt).all())
    if q:
        needle = q.strip().lower()
        convs = [
            c
            for c in convs
            if needle in c.title.lower()
            or any(needle in m.content.lower() for m in c.messages)
        ]
    return [conversation_to_summary(c) for c in convs]


@router.post("/conversations", response_model=ConversationSummarySchema)
def new_conversation(user: AuthUser = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = create_conversation(db, owner_id=user.uid)
    return conversation_to_summary(conv)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailSchema)
def get_conversation(
    conversation_id: str,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv.owner_id != user.uid:
        raise HTTPException(status_code=403, detail="Access denied: Conversation belongs to another user")
    return conversation_to_detail(conv)


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv.owner_id != user.uid:
        raise HTTPException(status_code=403, detail="Access denied: Conversation belongs to another user")
    db.delete(conv)
    db.commit()
    return {"deleted": True, "id": conversation_id}


@router.patch("/conversations/{conversation_id}/requirements", response_model=ConversationSummarySchema)
def update_requirements(
    conversation_id: str,
    payload: UpdateRequirementsRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv.owner_id != user.uid:
        raise HTTPException(status_code=403, detail="Access denied: Conversation belongs to another user")
    conv.requirements_json = payload.requirements.model_dump()
    conv.active_category = payload.requirements.category
    db.commit()
    db.refresh(conv)
    return conversation_to_summary(conv)


def _resolve_documents(db: Session, payload: ChatRequest, owner_id: str) -> list[PolicyDocument]:
    ids = list(dict.fromkeys(([payload.document_id] if payload.document_id else []) + list(payload.document_ids or [])))
    if not ids:
        return []
    found = list(db.scalars(select(PolicyDocument).where(PolicyDocument.id.in_(ids))).all())
    by_id = {d.id: d for d in found}
    for doc_id in ids:
        d = by_id.get(doc_id)
        if d and d.owner_id != owner_id:
            raise HTTPException(status_code=403, detail="Access denied: Document belongs to another user")
    return [by_id[i] for i in ids if i in by_id]


def _display_user_message(raw: str, docs: list[PolicyDocument], tool: str | None) -> str:
    if raw.startswith("__AUTO_UPLOAD__"):
        names = ", ".join(d.filename for d in docs) if docs else "document"
        return f"Uploaded {names}"
    if raw.startswith("__TOOL_START__"):
        labels = {
            "health_check": "Run Insurance Health Check",
            "policy_compare": "Compare Policies",
            "policy_analyzer": "Analyze a Policy",
            "claim_assistant": "Open Claim Assistant",
            "red_flag_scanner": "Scan Policy for Red Flags",
            "what_if_simulator": "Run What-If Simulator",
            "financial_compare": "Compare Financial Returns & Outcomes",
            "value_calculator": "Calculate Value Created (10% Fee Model)",
            "verified_discovery": "Check Verified Insurer Directory",
            "renewal_grievance": "Renewal & Grievance Assistance",
            "family_risk": "Audit Policy & Financial Risks",
            "purchase_guide": "Purchase & Onboarding Checklist",
        }
        return labels.get(tool or "", "Start Insurance Tool")
    return raw


@router.post("/chat")
async def chat_turn(
    payload: ChatRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _enforce_chat_limits(payload.message, user)
    owner_id = user.uid
    conv = get_or_create_conversation(db, payload.conversation_id, owner_id=owner_id)
    current_req = UserRequirements(**(conv.requirements_json or {}))
    docs = _resolve_documents(db, payload, owner_id)

    if not payload.regenerate:
        add_message(
            db,
            conv,
            role="user",
            content=_display_user_message(payload.message, docs, payload.tool),
            metadata={"document_ids": [d.id for d in docs], "document_names": [d.filename for d in docs]} if docs else {},
        )

    history = [{"role": m.role, "content": m.content} for m in conv.messages[-6:]]
    last_asked = []
    for m in reversed(conv.messages):
        if m.role == "assistant":
            last_asked = list((m.metadata_json or {}).get("asked_slots", []))
            break
    result = await orchestrator.process_turn(
        db,
        payload.message,
        current_req,
        documents=docs,
        recent_history=history,
        last_asked_slots=last_asked,
        explicit_tool=payload.tool,
        owner_id=owner_id,
    )

    updated_req: UserRequirements = result["requirements"]
    conv.requirements_json = updated_req.model_dump()
    conv.active_category = updated_req.category
    db.commit()

    meta_payload = {
        "intent": result["intent"],
        "asked_slots": result.get("asked_slots", []),
        "rich_blocks": result.get("rich_blocks", []),
    }
    assistant_msg = add_message(
        db,
        conv,
        role="assistant",
        content=result["content"],
        recommendations=result["recommendations"],
        follow_ups=result["follow_ups"],
        metadata=meta_payload,
    )

    return {
        "conversation": conversation_to_summary(conv).model_dump(mode="json"),
        "message": MessageSchema(
            id=assistant_msg.id,
            conversation_id=assistant_msg.conversation_id,
            role="assistant",
            content=assistant_msg.content,
            recommendations=result["recommendations"] or None,
            follow_ups=result["follow_ups"],
            metadata=meta_payload,
            created_at=assistant_msg.created_at,
        ).model_dump(mode="json"),
    }


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Stream AI response over Server-Sent Events (SSE) followed by structured recommendations & rich blocks."""
    _enforce_chat_limits(payload.message, user)
    owner_id = user.uid
    conv = get_or_create_conversation(db, payload.conversation_id, owner_id=owner_id)
    current_req = UserRequirements(**(conv.requirements_json or {}))
    docs = _resolve_documents(db, payload, owner_id)

    user_msg = None
    if not payload.regenerate:
        user_msg = add_message(
            db,
            conv,
            role="user",
            content=_display_user_message(payload.message, docs, payload.tool),
            metadata={"document_ids": [d.id for d in docs], "document_names": [d.filename for d in docs]} if docs else {},
        )

    history = [{"role": m.role, "content": m.content} for m in conv.messages[-6:]]
    last_asked = []
    for m in reversed(conv.messages):
        if m.role == "assistant":
            last_asked = list((m.metadata_json or {}).get("asked_slots", []))
            break
    result = await orchestrator.process_turn(
        db,
        payload.message,
        current_req,
        documents=docs,
        recent_history=history,
        last_asked_slots=last_asked,
        explicit_tool=payload.tool,
        owner_id=owner_id,
    )

    updated_req: UserRequirements = result["requirements"]
    conv.requirements_json = updated_req.model_dump()
    conv.active_category = updated_req.category
    db.commit()

    meta_payload = {
        "intent": result["intent"],
        "asked_slots": result.get("asked_slots", []),
        "rich_blocks": result.get("rich_blocks", []),
    }
    assistant_msg = add_message(
        db,
        conv,
        role="assistant",
        content=result["content"],
        recommendations=result["recommendations"],
        follow_ups=result["follow_ups"],
        metadata=meta_payload,
    )

    conv_summary = conversation_to_summary(conv).model_dump(mode="json")
    msg_payload = MessageSchema(
        id=assistant_msg.id,
        conversation_id=assistant_msg.conversation_id,
        role="assistant",
        content=assistant_msg.content,
        recommendations=result["recommendations"] or None,
        follow_ups=result["follow_ups"],
        metadata=meta_payload,
        created_at=assistant_msg.created_at,
    ).model_dump(mode="json")

    user_msg_payload = (
        MessageSchema(
            id=user_msg.id,
            conversation_id=user_msg.conversation_id,
            role="user",
            content=user_msg.content,
            recommendations=None,
            follow_ups=[],
            metadata=dict(user_msg.metadata_json or {}),
            created_at=user_msg.created_at,
        ).model_dump(mode="json")
        if user_msg
        else None
    )

    async def event_generator():
        yield f"event: meta\ndata: {json.dumps({'conversation': conv_summary, 'user_message': user_msg_payload})}\n\n"
        async for chunk in orchestrator.llm.stream_text(result["content"], chunk_size=22):
            yield f"event: token\ndata: {json.dumps({'delta': chunk})}\n\n"
            await asyncio.sleep(0.015)
        yield f"event: done\ndata: {json.dumps({'conversation': conv_summary, 'message': msg_payload})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/feedback")
def submit_feedback(
    payload: FeedbackRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fb = save_feedback(
        db,
        rating=payload.rating,
        owner_id=user.uid,
        conversation_id=payload.conversation_id,
        message_id=payload.message_id,
        plan_id=payload.plan_id,
        comment=payload.comment,
    )
    return {"id": fb.id, "saved": True}
