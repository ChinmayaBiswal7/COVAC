"""Firebase Authentication ID Token & App Check verification (no shared password or header spoofing)."""

from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from collections import OrderedDict
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.config import get_settings
from app.services.observability import metrics
from app.services.rate_limit import rate_limiter

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])

_FIREBASE_APP_INIT = False
_TOKEN_CACHE_LOCK = threading.Lock()
_VERIFIED_TOKEN_CACHE: OrderedDict[str, tuple[float, "AuthUser"]] = OrderedDict()
_MAX_TOKEN_CACHE_ENTRIES = 512


class AuthUser(BaseModel):
    uid: str
    email: str = ""
    email_verified: bool = False
    is_admin: bool = False


def _ensure_firebase_app() -> None:
    global _FIREBASE_APP_INIT
    if _FIREBASE_APP_INIT:
        return
    import firebase_admin  # type: ignore

    if not firebase_admin._apps:
        settings = get_settings()
        firebase_admin.initialize_app(options={"projectId": settings.firebase_project_id})
    _FIREBASE_APP_INIT = True


def _extract_bearer_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        tok = auth[7:].strip()
        return tok or None
    return None


def _verify_firebase_token_with_public_certs(token: str, project_id: str) -> dict:
    """Cryptographically verify a Firebase ID JWT using Google's public X.509 certs without GCP ADC."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token as google_id_token

    req = getattr(_verify_firebase_token_with_public_certs, "_request_adapter", None)
    if req is None:
        req = google_requests.Request()
        setattr(_verify_firebase_token_with_public_certs, "_request_adapter", req)

    decoded = google_id_token.verify_firebase_token(
        token,
        req,
        audience=project_id,
        clock_skew_in_seconds=5,
    )
    if not isinstance(decoded, dict):
        raise ValueError("Decoded Firebase token payload is not a dict.")
    expected_issuer = f"https://securetoken.google.com/{project_id}"
    if decoded.get("iss") != expected_issuer:
        raise ValueError("Invalid Firebase token issuer.")
    return decoded


def verify_firebase_id_token(token: str) -> AuthUser:
    """Verify a Firebase ID token strictly with Firebase Admin SDK or Google public certs fallback."""
    settings = get_settings()
    now = time.time()
    token_hash = ""
    if not settings.is_testing:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with _TOKEN_CACHE_LOCK:
            cached = _VERIFIED_TOKEN_CACHE.get(token_hash)
            if cached:
                expires_at, cached_user = cached
                if now < expires_at:
                    _VERIFIED_TOKEN_CACHE.move_to_end(token_hash)
                    return cached_user
                _VERIFIED_TOKEN_CACHE.pop(token_hash, None)

    try:
        from google.auth.exceptions import DefaultCredentialsError

        has_admin_creds = bool(os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or settings.gcp_project_id)
        if has_admin_creds or settings.is_testing:
            _ensure_firebase_app()
            from firebase_admin import auth as fb_auth  # type: ignore

            try:
                decoded = fb_auth.verify_id_token(token, check_revoked=has_admin_creds)
            except DefaultCredentialsError:
                decoded = _verify_firebase_token_with_public_certs(token, settings.firebase_project_id)
        else:
            # Skip slow GCE metadata/ADC probe (~1s) when no service account is configured
            decoded = _verify_firebase_token_with_public_certs(token, settings.firebase_project_id)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Firebase ID token verification failed (%s)", type(exc).__name__)
        raise HTTPException(status_code=401, detail="Invalid or expired authentication token.") from exc

    uid = str(decoded.get("uid") or decoded.get("sub") or "").strip()
    if not uid:
        raise HTTPException(status_code=401, detail="Token is missing subject identity.")

    email = str(decoded.get("email") or "").strip()
    email_verified = bool(decoded.get("email_verified", False))
    if settings.require_verified_email and not email_verified:
        raise HTTPException(
            status_code=403,
            detail="Email verification required. Check your inbox and verify your email before continuing.",
        )

    is_admin = bool(decoded.get("admin") is True) or (email_verified and email.lower() in settings.admin_email_set)
    auth_user = AuthUser(uid=uid, email=email, email_verified=email_verified, is_admin=is_admin)

    if not settings.is_testing and token_hash:
        raw_exp = decoded.get("exp")
        exp_ts = float(raw_exp) if isinstance(raw_exp, (int, float)) else (now + 60.0)
        ttl_until = min(now + 60.0, exp_ts - 10.0)
        if ttl_until > now:
            with _TOKEN_CACHE_LOCK:
                _VERIFIED_TOKEN_CACHE[token_hash] = (ttl_until, auth_user)
                _VERIFIED_TOKEN_CACHE.move_to_end(token_hash)
                while len(_VERIFIED_TOKEN_CACHE) > _MAX_TOKEN_CACHE_ENTRIES:
                    _VERIFIED_TOKEN_CACHE.popitem(last=False)

    return auth_user


def _verify_app_check_if_enabled(request: Request) -> None:
    settings = get_settings()
    if not settings.firebase_enforce_app_check:
        return
    ac_token = (request.headers.get("X-Firebase-AppCheck") or "").strip()
    if not ac_token:
        raise HTTPException(status_code=401, detail="App Check token required.")
    try:
        _ensure_firebase_app()
        from firebase_admin import app_check  # type: ignore

        app_check.verify_token(ac_token)
    except Exception as exc:
        logger.warning("Firebase App Check failed (%s)", type(exc).__name__)
        raise HTTPException(status_code=401, detail="Invalid App Check token.") from exc


def get_current_user(request: Request) -> AuthUser:
    """Authenticate caller from verified Firebase Bearer token; NEVER trusts client profile headers."""
    existing = getattr(request.state, "auth_user", None)
    if isinstance(existing, AuthUser):
        return existing

    _verify_app_check_if_enabled(request)
    token = _extract_bearer_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required. Sign in to continue.")

    user = verify_firebase_id_token(token)
    if not rate_limiter.allow(f"user:{user.uid}", max_requests=120, window_seconds=60):
        metrics.inc("rate_limit_blocked_user")
        raise HTTPException(status_code=429, detail="Rate limit exceeded for your account. Please slow down.")

    request.state.auth_user = user
    return user


def require_admin(user: AuthUser = Depends(get_current_user)) -> AuthUser:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Administrator privileges required.")
    return user


def get_current_owner_id(request: Request) -> str:
    """Return verified UID ONLY from Firebase-verified AuthUser (never from request headers)."""
    user = getattr(request.state, "auth_user", None)
    if not isinstance(user, AuthUser):
        user = get_current_user(request)
    return user.uid


@router.get("/status")
def auth_status(request: Request):
    """Public auth metadata telling the frontend which Firebase project/policies are active."""
    settings = get_settings()
    token = _extract_bearer_token(request)
    authenticated = False
    user_info = None
    if token:
        try:
            u = verify_firebase_id_token(token)
            authenticated = True
            user_info = u.model_dump()
        except HTTPException:
            authenticated = False
    return {
        "auth_provider": "firebase",
        "firebase_project_id": settings.firebase_project_id,
        "require_verified_email": settings.require_verified_email,
        "app_check_required": settings.firebase_enforce_app_check,
        "authenticated": authenticated,
        "user": user_info,
    }


@router.get("/session")
def get_session(user: AuthUser = Depends(get_current_user)):
    """Verify current user's Bearer ID token and return authenticated identity."""
    return {
        "authenticated": True,
        "user": user.model_dump(),
    }
