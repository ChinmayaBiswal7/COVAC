"""Private object storage abstraction: Google Cloud Storage (prod) + local private folder (dev)."""

from __future__ import annotations

import logging
from pathlib import Path

from app.config import get_settings

logger = logging.getLogger(__name__)


def _gcs_client_and_bucket():
    settings = get_settings()
    if not settings.gcs_bucket_name:
        return None, None
    try:
        from google.cloud import storage  # type: ignore

        client = storage.Client(project=settings.gcp_project_id or None)
        return client, client.bucket(settings.gcs_bucket_name)
    except Exception as exc:
        logger.warning("GCS client unavailable (%s), using local private fallback", type(exc).__name__)
        return None, None


def store_private_file(owner_id: str, stored_filename: str, content: bytes, content_type: str) -> str:
    """Persist bytes privately to GCS (`users/{uid}/vault/{uuid}`) or local private uploads dir."""
    safe_name = Path(stored_filename).name
    object_key = f"users/{owner_id}/vault/{safe_name}"

    _, bucket = _gcs_client_and_bucket()
    if bucket is not None:
        blob = bucket.blob(object_key)
        blob.upload_from_string(content, content_type=content_type)
        return f"gcs://{object_key}"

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
        if ("/" not in stored_ref and "\\" not in stored_ref) or candidate.parent == (uploads_root / owner_id).resolve():
            candidate.unlink(missing_ok=True)
