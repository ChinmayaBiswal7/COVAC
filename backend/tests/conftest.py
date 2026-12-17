"""Shared pytest fixtures: Firebase Auth token verification mock & rate limiter isolation."""

from __future__ import annotations

import pytest
from app.services.rate_limit import rate_limiter


@pytest.fixture(autouse=True)
def mock_firebase_and_reset_limits(monkeypatch):
    """Verify deterministic test Bearer tokens and isolate tests from developer .env LLM keys."""
    rate_limiter.reset()

    from app.config import get_settings

    cfg = get_settings()
    monkeypatch.setattr(cfg, "gemini_api_key", "")
    monkeypatch.setattr(cfg, "groq_api_key", "")
    monkeypatch.setattr(cfg, "openai_api_key", "")
    monkeypatch.setattr(cfg, "llm_provider", "auto")

    import firebase_admin
    from firebase_admin import auth as fb_auth

    monkeypatch.setattr(firebase_admin, "_apps", {"default": object()})

    def _fake_verify(token: str, check_revoked: bool = True):
        if token.startswith("tok-admin:"):
            uid = token.split(":", 1)[1]
            return {"uid": uid, "email": f"{uid}@covach.test", "email_verified": True, "admin": True}
        if token.startswith("tok-unverified:"):
            uid = token.split(":", 1)[1]
            return {"uid": uid, "email": f"{uid}@covach.test", "email_verified": False}
        if token.startswith("tok:"):
            uid = token.split(":", 1)[1]
            return {"uid": uid, "email": f"{uid}@covach.test", "email_verified": True}
        raise ValueError("Invalid, expired, or forged Firebase ID token")

    monkeypatch.setattr(fb_auth, "verify_id_token", _fake_verify)
    yield
    rate_limiter.reset()
