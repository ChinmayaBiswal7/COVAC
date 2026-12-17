"""Application configuration with strict dev/prod separation and Secret Manager lookup."""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent
IS_SERVERLESS = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
DATA_ROOT = Path("/tmp/covach_data") if IS_SERVERLESS else (BASE_DIR / "data")


class Settings(BaseSettings):
    """Typed runtime settings for COVACH backend."""

    app_name: str = "COVACH"
    app_tagline: str = "Covering you, not confusing you."
    app_env: str = "development"  # development | staging | production

    database_url: str = (
        os.getenv("DATABASE_URL")
        or os.getenv("POSTGRES_URL")
        or (
            "sqlite:////tmp/covach.db"
            if IS_SERVERLESS
            else f"sqlite:///{(BASE_DIR / 'covach.db').as_posix()}"
        )
    )
    redis_url: str = os.getenv("REDIS_URL") or os.getenv("KV_URL") or ""
    upstash_redis_rest_url: str = os.getenv("UPSTASH_REDIS_REST_URL") or os.getenv("KV_REST_API_URL") or ""
    upstash_redis_rest_token: str = os.getenv("UPSTASH_REDIS_REST_TOKEN") or os.getenv("KV_REST_API_TOKEN") or ""

    # Cloud & Secret Manager
    gcp_project_id: str = ""
    gcs_bucket_name: str = ""
    use_secret_manager: bool = False

    # Firebase Auth & App Check
    firebase_project_id: str = "covach-ai-app"
    firebase_enforce_app_check: bool = False
    require_verified_email: bool = True
    admin_emails: str = ""

    # LLM configuration
    llm_provider: str = "auto"  # auto | gemini | groq | openai | local
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    # Security limits & CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,https://covach-ai-app.web.app,https://covach-ai-app.firebaseapp.com"
    max_upload_mb: int = 15
    max_pdf_pages: int = 120
    ocr_timeout_seconds: int = 25
    max_chat_chars: int = 4000
    daily_ai_limit_per_user: int = 100

    kaggle_username: str = ""
    kaggle_key: str = ""

    # Paths
    raw_data_dir: Path = DATA_ROOT / "raw"
    uploads_dir: Path = DATA_ROOT / "uploads"

    model_config = SettingsConfigDict(
        env_file=[str(ROOT_DIR / ".env"), str(BASE_DIR / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        return self.app_env.lower().strip() in {"production", "prod", "staging"}

    @property
    def is_testing(self) -> bool:
        return "pytest" in sys.modules or os.getenv("COVACH_TEST_MODE") == "1"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    def resolved_llm_provider(self) -> str:
        pref = (self.llm_provider or "auto").lower().strip()
        if pref == "local":
            return "local"
        if pref == "gemini" and self.gemini_api_key:
            return "gemini"
        if pref == "groq" and self.groq_api_key:
            return "groq"
        if pref == "openai" and self.openai_api_key:
            return "openai"
        if pref == "auto":
            if self.gemini_api_key:
                return "gemini"
            if self.groq_api_key:
                return "groq"
            if self.openai_api_key:
                return "openai"
        return "local"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.use_secret_manager and settings.gcp_project_id:
        from app.services.secret_manager import hydrate_settings_from_secret_manager

        hydrate_settings_from_secret_manager(settings)
    settings.raw_data_dir.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    return settings
