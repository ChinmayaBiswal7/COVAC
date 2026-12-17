"""Google Cloud Secret Manager loader with safe environment fallback (never logs secret values)."""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

_SECRET_FIELD_MAP = {
    "GEMINI_API_KEY": "gemini_api_key",
    "GROQ_API_KEY": "groq_api_key",
    "OPENAI_API_KEY": "openai_api_key",
    "DATABASE_URL": "database_url",
    "REDIS_URL": "redis_url",
}


def fetch_secret(project_id: str, secret_id: str, version_id: str = "latest") -> str | None:
    """Fetch a single secret version from Google Cloud Secret Manager if available."""
    if not project_id or not secret_id:
        return None
    try:
        from google.cloud import secretmanager  # type: ignore

        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{project_id}/secrets/{secret_id}/versions/{version_id}"
        response = client.access_secret_version(request={"name": name})
        return response.payload.data.decode("UTF-8").strip()
    except Exception as exc:
        logger.warning("Secret Manager lookup skipped for %s (%s)", secret_id, type(exc).__name__)
        return None


def hydrate_settings_from_secret_manager(settings: object) -> None:
    """Populate missing runtime secrets from Google Secret Manager without exposing values."""
    project_id = getattr(settings, "gcp_project_id", "")
    if not project_id:
        return
    for env_key, attr in _SECRET_FIELD_MAP.items():
        current = getattr(settings, attr, "")
        if current and not str(current).startswith("sqlite:///"):
            continue
        val = fetch_secret(project_id, env_key)
        if val:
            setattr(settings, attr, val)
            os.environ.setdefault(env_key, val)
