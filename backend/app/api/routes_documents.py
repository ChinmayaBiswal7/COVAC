"""Policy document upload (magic-byte + page-limit validated, private GCS/local), list, download, delete."""

from __future__ import annotations

import re
import uuid
from urllib.parse import quote
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes_auth import AuthUser, get_current_user
from app.config import get_settings
from app.database.db import get_db
from app.document_processing.pdf_rag import ingest_uploaded_document
from app.models.entities import Conversation, PolicyDocument
from app.schemas.schemas import PolicyDocumentSchema
from app.services.observability import metrics
from app.services.storage_service import delete_private_file, load_private_file, store_private_file
from app.services.upload_security import validate_and_read_upload

router = APIRouter(prefix="/api/documents", tags=["documents"])


def safe_content_disposition(filename: str) -> str:
    cleaned = re.sub(r'[\r\n"\\;]+', "_", (filename or "document").strip())[:180] or "document"
    encoded = quote(cleaned, safe="")
    return f"attachment; filename=\"{cleaned}\"; filename*=UTF-8''{encoded}"


def _public_summary(raw_summary: dict | None) -> dict:
    s = dict(raw_summary or {})
    s.pop("_owner_id", None)
    s.pop("stored_ref", None)
    return s


@router.post("/upload", response_model=PolicyDocumentSchema)
async def upload_policy_pdf(
    request: Request,
    file: UploadFile = File(...),
    conversation_id: str | None = Form(default=None),
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validated = await validate_and_read_upload(file)
    owner_id = user.uid

    if conversation_id:
        conv = db.get(Conversation, conversation_id)
        if conv and conv.owner_id != owner_id:
            raise HTTPException(status_code=403, detail="Access denied: Conversation belongs to another account")

    existing_docs = list(db.scalars(select(PolicyDocument).where(PolicyDocument.owner_id == owner_id)).all())
    dup_match = next(
        (d for d in existing_docs if (d.summary_json or {}).get("sha256") == validated.sha256),
        None,
    )

    settings = get_settings()
    tmp_path = settings.uploads_dir / f"tmp_{uuid.uuid4().hex}{validated.extension}"
    tmp_path.write_bytes(validated.content)
    stored_ref = ""
    try:
        stored_ref = store_private_file(owner_id, validated.stored_filename, validated.content, validated.mime_type)
        doc = await ingest_uploaded_document(
            db,
            tmp_path,
            validated.original_filename,
            conversation_id=conversation_id,
            owner_id=owner_id,
        )
        updated_sum = dict(doc.summary_json or {})
        updated_sum["_owner_id"] = owner_id
        updated_sum["sha256"] = validated.sha256
        updated_sum["stored_ref"] = stored_ref
        if dup_match:
            updated_sum["duplicate_of"] = dup_match.filename
        doc.summary_json = updated_sum
        doc.owner_id = owner_id
        db.commit()
        db.refresh(doc)
    except HTTPException:
        if stored_ref:
            delete_private_file(owner_id, stored_ref)
        raise
    except Exception as exc:
        if stored_ref:
            delete_private_file(owner_id, stored_ref)
        metrics.inc("pdf_processing_errors")
        raise HTTPException(status_code=422, detail="Could not parse the uploaded document cleanly.") from exc
    finally:
        tmp_path.unlink(missing_ok=True)

    return PolicyDocumentSchema(
        id=doc.id,
        conversation_id=doc.conversation_id,
        filename=doc.filename,
        page_count=doc.page_count,
        summary=_public_summary(doc.summary_json),
        uploaded_at=doc.uploaded_at,
    )


@router.get("", response_model=list[PolicyDocumentSchema])
def list_documents(user: AuthUser = Depends(get_current_user), db: Session = Depends(get_db)):
    docs = list(
        db.scalars(
            select(PolicyDocument)
            .where(PolicyDocument.owner_id == user.uid)
            .order_by(PolicyDocument.uploaded_at.desc())
        ).all()
    )
    return [
        PolicyDocumentSchema(
            id=d.id,
            conversation_id=d.conversation_id,
            filename=d.filename,
            page_count=d.page_count,
            summary=_public_summary(d.summary_json),
            uploaded_at=d.uploaded_at,
        )
        for d in docs
    ]


@router.get("/{document_id}/download")
def download_document(document_id: str, user: AuthUser = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.get(PolicyDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.owner_id != user.uid:
        raise HTTPException(status_code=403, detail="Access denied: Document belongs to another account")
    stored_ref = str((doc.summary_json or {}).get("stored_ref") or "")
    raw = load_private_file(user.uid, stored_ref)
    if raw is None:
        raise HTTPException(status_code=404, detail="Stored file not available.")
    return Response(
        content=raw,
        media_type="application/octet-stream",
        headers={"Content-Disposition": safe_content_disposition(doc.filename)},
    )


@router.delete("/{document_id}")
def delete_document(document_id: str, user: AuthUser = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.get(PolicyDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.owner_id != user.uid:
        raise HTTPException(status_code=403, detail="Access denied: Document belongs to another account")
    stored_ref = str((doc.summary_json or {}).get("stored_ref") or "")
    if stored_ref:
        delete_private_file(user.uid, stored_ref)
    db.delete(doc)
    db.commit()
    return {"deleted": True}
