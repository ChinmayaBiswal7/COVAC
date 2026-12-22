"""COVACH FastAPI application entrypoint with strict auth, security headers, CORS, and PII-redacted logging."""

from __future__ import annotations

import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select

from app.api import (
    routes_auth,
    routes_chat,
    routes_comparisons,
    routes_documents,
    routes_insurance,
    routes_profile,
    routes_settings,
    routes_tools,
    routes_video,
)
from app.api.routes_auth import AuthUser, require_admin
from app.ai.dialogue_model import dialogue_model
from app.config import get_settings
from app.data.ingest import run_full_ingestion
from app.database.db import SessionLocal, init_db
from app.financial_kb.ingest_kb import ingest_financial_kb
from app.models.entities import FinancialTerm, InsurancePlan
from app.services.observability import metrics
from app.services.privacy_logging import install_pii_log_redaction
from app.services.rate_limit import rate_limiter

install_pii_log_redaction()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        has_global = db.scalar(select(InsurancePlan.plan_id).where(InsurancePlan.plan_id == "DEMO_GLB_HLTH_001").limit(1)) is not None
        if not has_global:
            run_full_ingestion(db, force=False)
        has_kb = db.scalar(select(FinancialTerm.term).limit(1)) is not None
        if not has_kb:
            ingest_financial_kb(db, force=False)
    dialogue_model.ensure_trained()
    yield


settings = get_settings()

app = FastAPI(
    title="COVACH API",
    description="AI-Powered Conversational Insurance Discovery & Comparison Platform",
    version="2.0.0",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    lifespan=lifespan,
)


@app.exception_handler(Exception)
async def safe_unhandled_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled internal error on %s (%s)", request.url.path, type(exc).__name__)
    return JSONResponse(
        {"detail": "An internal server error occurred. Please try again shortly."},
        status_code=500,
    )


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    t0 = time.perf_counter()
    path = request.url.path
    cfg = get_settings()

    if request.method != "OPTIONS" and path.startswith("/api/"):
        forwarded = (request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        client_ip = forwarded or (request.client.host if request.client else "unknown") or "unknown"
        if not rate_limiter.allow(f"ip:{client_ip}", max_requests=240, window_seconds=60):
            metrics.record_latency((time.perf_counter() - t0) * 1000.0, 429)
            return JSONResponse({"detail": "Too many requests from this IP. Please slow down."}, status_code=429)

        # Reject oversized non-multipart bodies (> 2 MB JSON) before parsing
        content_type = (request.headers.get("content-type") or "").lower()
        content_len = request.headers.get("content-length")
        if content_len and content_len.isdigit() and "multipart/form-data" not in content_type:
            if int(content_len) > 2 * 1024 * 1024:
                metrics.record_latency((time.perf_counter() - t0) * 1000.0, 413)
                return JSONResponse({"detail": "Request payload exceeds 2 MB limit."}, status_code=413)

    response = await call_next(request)

    # Strict Security Headers + Content-Security-Policy
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), geolocation=(), microphone=(self)"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' https://accounts.google.com https://apis.google.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' data: blob: https:; "
        "media-src 'self' blob: https://covach-ai-app.web.app https://covach-ai-app.firebaseapp.com; "
        "frame-src 'self' https://accounts.google.com https://covach-ai-app.firebaseapp.com https://covach-ai-app.web.app; "
        "connect-src 'self' https://identitytoolkit.googleapis.com https://securetoken.googleapis.com "
        "https://accounts.google.com https://www.googleapis.com https://covach-ai.vercel.app; "
        "object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    if cfg.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    metrics.record_latency((time.perf_counter() - t0) * 1000.0, response.status_code)
    return response


# Strict domain allowlist (no wildcard vercel.app/web.app regex)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Firebase-AppCheck"],
    expose_headers=["Content-Disposition"],
)

app.include_router(routes_auth.router)
app.include_router(routes_chat.router)
app.include_router(routes_insurance.router)
app.include_router(routes_comparisons.router)
app.include_router(routes_documents.router)
app.include_router(routes_settings.router)
app.include_router(routes_video.router)
app.include_router(routes_tools.router)
app.include_router(routes_profile.router)


@app.get("/api/health")
def health():
    snap = metrics.snapshot()
    return {
        "status": "ok",
        "product": settings.app_name,
        "tagline": settings.app_tagline,
        "uptime_seconds": snap["uptime_seconds"],
    }


@app.get("/api/observability/metrics")
def observability_metrics(_admin: AuthUser = Depends(require_admin)):
    return metrics.snapshot()


_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if (_FRONTEND_DIST / "index.html").exists():
    if (_FRONTEND_DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(_FRONTEND_DIST / "assets")), name="frontend-assets")
    if (_FRONTEND_DIST / "brand").exists():
        app.mount("/brand", StaticFiles(directory=str(_FRONTEND_DIST / "brand")), name="frontend-brand")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        dist_root = _FRONTEND_DIST.resolve()
        candidate = (dist_root / full_path).resolve()
        if full_path and candidate.is_relative_to(dist_root) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(dist_root / "index.html")
elif os.getenv("VERCEL"):
    @app.get("/")
    @app.get("/index.html")
    def redirect_to_frontend():
        return RedirectResponse("https://covach-ai-app.web.app", status_code=307)
