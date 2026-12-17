"""Private object storage abstraction: GCS (if configured), durable Postgres blobs (serverless), or local private folder (dev)."""

from __future__ import annotations

import logging
from pathlib import Path
from sqlalchemy import delete, select

from app.config import get_settings

logger = logging.getLogger(__name__)


def _use_postgres_blob_store() -> bool:
    settings = get_settings()
    url = (settings.database_url or "").strip().lower()
    return (not settings.is_testing) and bool(url) and (not url.startswith("sqlite"))


def _gcs_client_and_bucket():
    settings = get_settings()
    if not settings.gcs_bucket_name:
        return None, None
    try:
        from google.cloud import storage  # type: ignore

        client = storage.Client(project=settings.gcp_project_id or None)
        return client, client.bucket(settings.gcs_bucket_name)
    except Exception as exc:
        logger.warning("GCS client unavailable (%s), falling back", type(exc).__name__)
        return None, None


def store_private_file(owner_id: str, stored_filename: str, content: bytes, content_type: str) -> str:
    """Persist bytes privately to GCS, durable Postgres `private_file_blobs` (serverless), or local private dir."""
    safe_name = Path(stored_filename).name
    object_key = f"users/{owner_id}/vault/{safe_name}"

    _, bucket = _gcs_client_and_bucket()
    if bucket is not None:
        blob = bucket.blob(object_key)
        blob.upload_from_string(content, content_type=content_type)
        return f"gcs://{object_key}"

    if _use_postgres_blob_store():
        from app.database.db import SessionLocal
        from app.models.entities import PrivateFileBlob

        db_ref = f"db://{object_key}"
        with SessionLocal() as db:
            row = PrivateFileBlob(
                owner_id=owner_id,
                stored_ref=db_ref,
                content_type=content_type or "application/octet-stream",
                content_bytes=content,
            )
            db.add(row)
            db.commit()
        return db_ref

    settings = get_settings()
    user_dir = (settings.uploads_dir / owner_id).resolve()
    user_dir.mkdir(parents=True, exist_ok=True)
    target = (user_dir / safe_name).resolve()
    if target.parent != user_dir:
        raise ValueError("Invalid storage target path")
    target.write_bytes(content)
    return f"{owner_id}/{safe_name}"


def load_private_file(owner_id: str, stored_ref: str) -> bytes | None:
    """Retrieve bytes ONLY if stored_ref belongs strictly to owner_id."""
    if not stored_ref:
        return None

    if stored_ref.startswith("db://"):
        expected_prefix = f"db://users/{owner_id}/vault/"
        if not stored_ref.startswith(expected_prefix):
            return None
        from app.database.db import SessionLocal
        from app.models.entities import PrivateFileBlob

        with SessionLocal() as db:
            blob_row = db.scalar(
                select(PrivateFileBlob).where(
                    PrivateFileBlob.stored_ref == stored_ref,
                    PrivateFileBlob.owner_id == owner_id,
                )
            )
            return bytes(blob_row.content_bytes) if blob_row else None

    if stored_ref.startswith("gcs://"):
        object_key = stored_ref[len("gcs://") :]
        expected_prefix = f"users/{owner_id}/vault/"
        if not object_key.startswith(expected_prefix):
            return None
        _, bucket = _gcs_client_and_bucket()
        if bucket is None:
            return None
        blob = bucket.blob(object_key)
        if not blob.exists():
            return None
        return blob.download_as_bytes()

    settings = get_settings()
    uploads_root = settings.uploads_dir.resolve()
    candidate = (uploads_root / stored_ref).resolve()
    # Prevent traversal and verify either user-scoped subfolder or exact filename inside uploads_root
    if not str(candidate).startswith(str(uploads_root)) or not candidate.is_file():
        return None
    if "/" in stored_ref or "\\" in stored_ref:
        user_dir = (uploads_root / owner_id).resolve()
        if candidate.parent != user_dir:
            return None
    return candidate.read_bytes()


def delete_private_file(owner_id: str, stored_ref: str) -> None:
    if not stored_ref:
        return
    if stored_ref.startswith("db://"):
        if not stored_ref.startswith(f"db://users/{owner_id}/vault/"):
            return
        from app.database.db import SessionLocal
        from app.models.entities import PrivateFileBlob

        with SessionLocal() as db:
            db.execute(
                delete(PrivateFileBlob).where(
                    PrivateFileBlob.stored_ref == stored_ref,
                    PrivateFileBlob.owner_id == owner_id,
                )
            )
            db.commit()
        return

    if stored_ref.startswith("gcs://"):
        object_key = stored_ref[len("gcs://") :]
        if not object_key.startswith(f"users/{owner_id}/vault/"):
            return
        _, bucket = _gcs_client_and_bucket()
        if bucket is not None:
            blob = bucket.blob(object_key)
            if blob.exists():
                blob.delete()
        return

    settings = get_settings()
    uploads_root = settings.uploads_dir.resolve()
    candidate = (uploads_root / stored_ref).resolve()
    if str(candidate).startswith(str(uploads_root)) and candidate.is_file():
        if "/" in stored_ref or "\\" in stored_ref:
            user_dir = (uploads_root / owner_id).resolve()
            if candidate.parent != user_dir:
                return
        candidate.unlink(missing_ok=True)
        return

    settings = get_settings()
    uploads_root = settings.uploads_dir.resolve()
    candidate = (uploads_root / stored_ref).resolve()
    if str(candidate).startswith(str(uploads_root)) and candidate.is_file():
        if ("/" not in stored_ref and "\\" not in stored_ref) or candidate.parent == (uploads_root / owner_id).resolve():
            candidate.unlink(missing_ok=True)
